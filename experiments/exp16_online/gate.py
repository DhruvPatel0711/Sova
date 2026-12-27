"""The only way out to an online model. Each call is counted on disk before it is sent, and nothing is asked twice.
Used by the experiment beside it. Design: docs/superpowers/specs/2026-12-27-online-models-design.md, section 6."""
import hashlib
import http.client
import json
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).parents[2]
HOSTS = {"groq": ("api.groq.com", "/openai/v1/chat/completions"), "gemini": ("generativelanguage.googleapis.com", "/v1beta/openai/chat/completions")}
KEYS = {"groq": ("GROQ_API_KEY",), "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
# (provider, calls a minute, calls a day, tokens a minute, tokens a day): 80% of what Groq's page lists. Gemini shows its limits only in the account, so these are low guesses
MODELS = {"openai/gpt-oss-120b": ("groq", 8, 80, 6400, 160_000), "qwen/qwen3.8-27b": ("groq", 8, 80, 6400, 160_000),
          "gemini-3.8-flash": ("gemini", 4, 60, 40_000, 200_000), "gemini-3.5-flash-lite": ("gemini", 4, 60, 40_000, 200_000),
          "gemini-4-hydrogen": ("gemini", 4, 60, 40_000, 200_000), "gemini-helium": ("gemini", 4, 60, 40_000, 200_000), "gemini-3.6-flash": ("gemini", 4, 60, 40_000, 200_000)}  # free ones only, by Google's price page of 2026-12-27
TASK = 20  # calls for one task
FAILS, DOWN = 2, 900  # after two failures in a row the model is left alone for 15 minutes
WAIT = 60  # seconds: the longest wait for a free minute


class Stop(Exception):
    """No call was made, or no further one may be."""


def key(provider):
    """The key from the project's settings file. Never shown, logged or put into an error."""
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.removeprefix("export ").partition("=")
        if name.strip() in KEYS[provider] and value.strip():
            return value.strip().strip("\"'")
    raise Stop(f"No key named {' or '.join(KEYS[provider])} was found")


def send(provider, body):
    """(status, headers, answer) of one real call."""
    host, path = HOSTS[provider]
    line = http.client.HTTPSConnection(host, timeout=60)
    try:
        line.request("POST", path, json.dumps(body), {"Content-Type": "application/json", "Authorization": "Bearer " + key(provider)})
        r = line.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read().decode("utf-8", "replace")
    finally:
        line.close()


class Gate:
    def __init__(self, path, send=send, clock=time.time, sleep=time.sleep):
        self.send, self.clock, self.sleep, self.task = send, clock, sleep, 0
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("create table if not exists calls (id integer primary key, time real, model text, tokens integer, status integer)")
        self.db.execute("create table if not exists answers (question text primary key, answer text)")
        self.db.execute("create table if not exists blocked (model text primary key, until real, why text)")

    def new_task(self):
        self.task = 0

    def used(self, model, seconds):
        """(calls, tokens) in the last so many seconds."""
        return self.db.execute("select count(*), coalesce(sum(tokens), 0) from calls where model = ? and time > ?", (model, self.clock() - seconds)).fetchone()

    def _room(self, model, tokens):
        _, minute, day, tokens_minute, tokens_day = MODELS[model]
        if tokens > tokens_minute:
            raise Stop("This question is too long for the free limit")
        calls, spent = self.used(model, 86400)
        if calls >= day or spent + tokens > tokens_day:
            raise Stop("The limit for today is reached")
        begin = self.clock()
        while (now := self.used(model, 60))[0] >= minute or now[1] + tokens > tokens_minute:
            if self.clock() - begin > WAIT:
                raise Stop("The limit for this minute stays full")
            self.sleep(2)

    def ask(self, model, messages, **options):
        """The answer as text. The same question to the same model costs nothing the second time."""
        if model not in MODELS:
            raise Stop(f"{model} is not on the list of free models")
        provider = MODELS[model][0]
        body = {"model": model, "messages": messages, "temperature": 0, "max_completion_tokens": 1500} | options
        question = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        if hit := self.db.execute("select answer from answers where question = ?", (question,)).fetchone():
            return hit[0]
        for second in (False, True):
            if block := self.db.execute("select until, why from blocked where model = ? and until > ?", (model, self.clock())).fetchone():
                raise Stop(block[1])
            if self.task >= TASK:
                raise Stop("This task has used all its calls")
            guess = len(json.dumps(messages)) // 3 + body["max_completion_tokens"]  # corrected when the answer says what it cost
            self._room(model, guess)
            self.task += 1
            call = self.db.execute("insert into calls (time, model, tokens, status) values (?,?,?,0)", (self.clock(), model, guess)).lastrowid  # before sending, so a crash cannot hide it
            try:
                status, headers, answer = self.send(provider, body)
            except OSError:
                self._down(model, provider)
                raise Stop(f"{provider} cannot be reached") from None  # it may have arrived, so it is not sent again
            self.db.execute("update calls set status = ? where id = ?", (status, call))
            if status == 200:
                data = json.loads(answer)
                self.db.execute("update calls set tokens = ? where id = ?", (data.get("usage", {}).get("total_tokens", guess), call))
                text = data["choices"][0]["message"].get("content") or ""
                self.db.execute("insert or replace into answers values (?,?)", (question, text))
                self.limits = {k: v for k, v in headers.items() if k.startswith("x-ratelimit-limit")}
                return text
            if status == 429:
                pause = _seconds(headers.get("retry-after"))
                if not second and pause <= WAIT:
                    self.sleep(pause)
                    continue
                self._block(model, max(pause, 3600), f"{provider} said: too many requests")
            if status in (400, 401, 403, 404, 413, 422):
                self._block(model, 600, f"{provider} refused the request ({status})")
            self._down(model, provider)
            raise Stop(f"{provider} answered with an error ({status})")

    def _down(self, model, provider):
        last = self.db.execute("select status from calls where model = ? and time > ? order by id desc limit ?", (model, self.clock() - DOWN, FAILS)).fetchall()
        if len(last) == FAILS and all(status == 0 or status >= 500 for status, in last):
            self._block(model, DOWN, f"{provider} is not working now")

    def _block(self, model, seconds, why):
        self.db.execute("insert or replace into blocked values (?,?,?)", (model, self.clock() + seconds, why))
        raise Stop(why)


def _seconds(text):
    try:
        return max(1.0, float(text))
    except (TypeError, ValueError):
        return 3600.0  # it did not say how long, so SOVA stops
