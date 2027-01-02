"""The only way out to an online model. Each call is counted on disk before it is sent. In SOVA no answer is kept.
Design: docs/superpowers/specs/2026-12-27-online-models-design.md, section 6."""
import hashlib
import http.client
import json
import socket
import sqlite3
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import keys
from .config import HOME
from .safety import ToolError

ROOT = Path(__file__).parents[1]
COUNTS = HOME / "online.db"  # one counter for SOVA, the evals and the experiments, or each would have the whole limit to itself
MODEL = "gemini-3.5-flash-lite"
PATIENCE = 10  # seconds a request may take in all, then the local model answers. The middle was 1.3 s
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


class Stopped(Stop):
    """The user said stop. Nothing may take over then."""


class Busy(Stop):
    """The provider answered that it cannot work now. The same question may be asked again later."""


MOST = 30_000_000  # bytes of one answer; more is no answer SOVA asked for
DAY = 100  # calls a day for a key, until the user sets another number


@dataclass(frozen=True)
class Service:
    """What the user chose for one need. `key` is the name of a saved key. `limits`: calls a minute, calls a day, tokens a minute, tokens a day; None is no limit."""
    address: str
    model: str
    voice: str = ""
    key: str = ""
    limits: tuple = (None, DAY, None, None)


def key(provider):
    """The key saved in Windows for this provider's address. Then the one from the project's settings file, or from the user's own SOVA folder: an update replaces the program's folder. Never shown, logged or put into an error."""
    with suppress(ToolError):  # the file still works
        for own in keys.saved():
            if own.address + "/chat/completions" == "https://" + "".join(HOSTS[provider]):  # a key for another address never goes here
                return own.key
    found = False
    for folder in (ROOT, HOME):
        try:
            lines = (folder / ".env").read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        found = True
        for line in lines:
            name, _, value = line.removeprefix("export ").partition("=")
            if name.strip() in KEYS[provider] and value.strip():
                return value.strip().strip("\"'")
    raise Stop(f"No key named {' or '.join(KEYS[provider])} was found" if found else "The file with the keys was not found")


def send(provider, body, seconds=60, opened=lambda line: None):
    """(status, headers, answer) of one real call to a company of the fixed list."""
    host, path = HOSTS[provider]
    status, headers, answer = post("https://" + host, key(provider), path, {"Content-Type": "application/json"}, json.dumps(body).encode(), seconds, opened)
    return status, headers, answer.decode("utf-8", "replace")


def post(address, secret, path, headers, body, seconds=60, opened=lambda line: None):
    """(status, headers, answer) of one real call, the answer as bytes. The only place where anything goes to an online model. An answer that points to another address is not followed.
    After `seconds` the connection is closed, however far it is."""
    parts = urlsplit(address)
    line = (http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection)(parts.netloc, timeout=seconds)
    late, wrong = time.monotonic() + seconds, []

    def connect():  # tries one address after another, and nothing can break it off. So it is left behind when it takes too long
        try:
            line.connect()
        except Exception as e:
            wrong.append(e)

    begin = threading.Thread(target=connect, daemon=True)
    begin.start()
    while begin.is_alive():
        begin.join(0.1)
        opened(None)
        if time.monotonic() > late:
            raise OSError("too slow")
    end = threading.Timer(max(0, late - time.monotonic()), lambda: hang_up(line))
    end.start()
    try:
        if wrong:
            raise wrong[0]
        opened(line)
        line.request("POST", parts.path + path, body, headers | {"Authorization": "Bearer " + secret})
        r = line.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read(MOST)
    except (http.client.HTTPException, ValueError, AttributeError) as e:  # what a connection closed from outside leads to
        raise OSError(type(e).__name__) from None
    finally:
        end.cancel()
        line.close()


def hang_up(line):
    with suppress(OSError, AttributeError):
        socket.close(line.sock.detach())  # on Windows only this wakes the waiting read


def strict(schema):
    """A form in the part of JSON Schema that the providers can force. SOVA's own form still checks the limits left out here."""
    if isinstance(schema, list):
        return [strict(x) for x in schema]
    if not isinstance(schema, dict):
        return schema
    out = {k: strict(v) for k, v in schema.items() if k not in LEFT_OUT and k != "properties"}
    if "const" in out:
        out |= {"type": "string", "enum": [out.pop("const")]}
    if "properties" in schema:
        out |= {"properties": {k: strict(v) for k, v in schema["properties"].items()}, "required": list(schema["properties"]), "additionalProperties": False}
    return out


LEFT_OUT = {"pattern", "maxLength", "minLength", "maxItems", "minItems", "title", "description", "default"}


def _wrote_anyway(status, headers, answer):
    """Groq answers with error 400 when its model did not keep to the form, and sends along what the model wrote. That is an answer, not a refused request: SOVA's own check decides if it is of use."""
    if status == 400:
        with suppress(ValueError, KeyError, TypeError):
            error = json.loads(answer)["error"]
            if error["code"] == "json_validate_failed" and isinstance(error["failed_generation"], str):
                return 200, headers, json.dumps({"choices": [{"message": {"content": error["failed_generation"]}}]}).encode()
    return status, headers, answer


class Gate:
    def __init__(self, path, send=send, clock=time.time, sleep=time.sleep, answers=None, wait=WAIT, what="requests"):
        """`answers`: a file that keeps every answer, for made-up requests in experiments only. `wait`: the longest wait for a free minute, 0 in SOVA, where the local model is quicker.
        `what`: the need it serves. Each need has a gate of its own, so that a stop or a refused picture does not hold back the others. They share the file, and so the limits."""
        self.send, self.clock, self.sleep, self.wait, self.task = send, clock, sleep, wait, 0
        self.post, self.what = post, what
        self.line, self.cancelled = None, False
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)  # one request at a time uses it
        self.kept = sqlite3.connect(answers, isolation_level=None) if answers else None
        self.db.execute("create table if not exists calls (id integer primary key, time real, model text, tokens integer, status integer)")
        self.kept and self.kept.execute("create table if not exists answers (question text primary key, answer text)")
        self.db.execute("create table if not exists blocked (model text primary key, until real, why text)")

    def new_task(self):
        self.task, self.cancelled = 0, False

    def cancel(self):
        """The user said stop: end the call under way. It stays counted, but it does not count as a failure of the provider."""
        self.cancelled = True
        if self.line:
            hang_up(self.line)

    def _opened(self, line):
        self.line = line
        if self.cancelled:  # said while it was connecting
            raise OSError

    def used(self, model, seconds):
        """(calls, tokens) in the last so many seconds. "My key | " is every model used with that key."""
        same = "substr(model, 1, length(?1)) = ?1" if model.endswith(" | ") else "model = ?1"
        return self.db.execute(f"select count(*), coalesce(sum(tokens), 0) from calls where {same} and time > ?2", (model, self.clock() - seconds)).fetchone()

    def _room(self, model, limits, tokens, late):
        minute, day, tokens_minute, tokens_day = (float("inf") if limit is None else limit for limit in limits)
        if tokens > tokens_minute:
            raise Stop("This question is too long for the free limit")
        calls, spent = self.used(model, 86400)
        if calls >= day or spent + tokens > tokens_day:
            raise Stop("The limit for today is reached")
        while (now := self.used(model, 60))[0] >= minute or now[1] + tokens > tokens_minute:
            if self.clock() >= late:
                raise Stop("The limit for this minute stays full")
            self.pause(2)

    def pause(self, seconds):
        """A wait that ends soon after a stop."""
        while seconds > 0:
            if self.cancelled:
                raise Stopped("Stopped")
            self.sleep(min(2, seconds))
            seconds -= 2
        if self.cancelled:
            raise Stopped("Stopped")

    def ask(self, model, messages, wait=None, **options):
        """The answer as text. `wait`: seconds this question may wait in all, if not those of the gate. In experiments the same question to the same model costs nothing the second time."""
        if model not in MODELS:
            raise Stop(f"{model} is not on the list of free models")
        provider = MODELS[model][0]
        body = {"model": model, "messages": messages, "temperature": 0, "max_completion_tokens": 1500} | options
        question = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        if self.kept and (hit := self.kept.execute("select answer from answers where question = ?", (question,)).fetchone()):
            return hit[0]
        guess = len(json.dumps(messages)) // 3 + body["max_completion_tokens"]  # corrected when the answer says what it cost
        call, headers, answer = self._try(model, model, provider, lambda: self.send(provider, body), MODELS[model][1:], guess, self.clock() + (self.wait if wait is None else wait))
        try:
            data = json.loads(answer)
            self.db.execute("update calls set tokens = ? where id = ?", (data.get("usage", {}).get("total_tokens", guess), call))
            text = data["choices"][0]["message"].get("content") or ""
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise Stop(f"{provider} gave an answer that cannot be read") from None
        self.kept and self.kept.execute("insert or replace into answers values (?,?)", (question, text))
        self.limits = {k: v for k, v in headers.items() if k.startswith("x-ratelimit-limit")}
        return text

    def call(self, service, path, headers, body):
        """(headers, answer as bytes) from a company the user chose. The key goes only to the address it was saved with."""
        try:
            own = keys.get(service.key)
        except ToolError as e:
            raise Stop(str(e)) from None
        if not own or own.address != service.address:
            raise Stop(f"The key {service.key} is no longer there. Choose another one under Models or Voice")
        model, tokens = f"{service.key} | {service.model}", len(body) // 3 if self.what == "requests" else 2000  # a picture or a recording has far fewer tokens than letters
        refused = dict.fromkeys((401, 403), f"{service.key} did not accept the key") | {404: f"{service.key} does not know the model {service.model}"}
        number, headers, answer = self._try(model, f"{model} | {self.what}", service.key, lambda: _wrote_anyway(*self.post(own.address, own.key, path, headers, body)), service.limits, tokens, self.clock() + self.wait, f"{service.key} | ", refused)
        with suppress(ValueError, KeyError, TypeError):  # sound has no such line
            if answer[:1] == b"{" and type(spent := json.loads(answer)["usage"]["total_tokens"]) is int:
                self.db.execute("update calls set tokens = ? where id = ?", (spent, number))
        return headers, answer

    def _try(self, model, pause, provider, sending, limits, guess, late, share="", refused={}):
        """(number of the call, headers, answer) once a provider answers. Counts, limits and pauses are the same for all of them.
        `pause`: the name a pause is kept under. `share`: whose calls count together, if not those of the model."""
        for second in (False, True):
            if block := self.db.execute("select until, why from blocked where model = ? and until > ?", (pause, self.clock())).fetchone():
                raise Stop(block[1])
            if self.cancelled:
                raise Stopped("Stopped")
            if self.task >= TASK:
                raise Stop("This task has used all its calls")
            self._room(share or model, limits, guess, late)
            self.task += 1
            call = self.db.execute("insert into calls (time, model, tokens, status) values (?,?,?,0)", (self.clock(), model, guess)).lastrowid  # before sending, so a crash cannot hide it
            try:
                status, headers, answer = sending()
            except OSError:
                if self.cancelled:
                    self.db.execute("update calls set status = -1 where id = ?", (call,))
                    raise Stopped("Stopped") from None
                self._down(model, pause, provider)
                raise Stop(f"{provider} cannot be reached") from None  # it may have arrived, so it is not sent again
            finally:
                self.line = None
            self.db.execute("update calls set status = ? where id = ?", (status, call))
            if status == 200:
                return call, headers, answer
            if status == 429:
                wait = _seconds(headers.get("retry-after"))
                if not second and self.clock() + wait <= late:
                    self.pause(wait)
                    continue
                self._block(pause, wait if not second and wait <= WAIT else max(wait, 3600), f"{provider} said: too many requests")
            if status in (400, 401, 403, 404, 413, 422):
                self._block(pause, 600, refused.get(status) or f"{provider} refused the request ({status})")
            self._down(model, pause, provider)
            raise (Busy if status >= 500 else Stop)(f"{provider} answered with an error ({status})")

    def _down(self, model, pause, provider):
        last = self.db.execute("select status from calls where model = ? and time > ? order by id desc limit ?", (model, self.clock() - DOWN, FAILS)).fetchall()
        if len(last) == FAILS and all(status == 0 or status >= 500 for status, in last):
            self._block(pause, DOWN, f"{provider} is not working now")

    def _block(self, model, seconds, why):
        self.db.execute("insert or replace into blocked values (?,?,?)", (model, self.clock() + seconds, why))
        raise Stop(why)


def _seconds(text):
    try:
        return max(1.0, float(text))
    except (TypeError, ValueError):
        return 3600.0  # it did not say how long, so SOVA stops


def for_sova(path, wait=0, seconds=PATIENCE, what="requests"):
    """The gate as the app uses it: a time limit, and "stop" ends the call. No waiting for a free minute, except in the loop, where no local model can take over."""
    gate = Gate(path, wait=wait, what=what)
    gate.send = lambda provider, body: send(provider, body, seconds, gate._opened)
    gate.post = lambda *call: post(*call, seconds, gate._opened)
    return gate
