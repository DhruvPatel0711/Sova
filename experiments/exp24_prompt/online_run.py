"""Both prompts with one online model, choice only: python -m experiments.exp24_prompt.online_run gemini|groq OUT.json [check]
Made-up requests only, through the gate in sova/online.py, with a key the user saved in SOVA's Settings. At most 40 calls. The local model never takes over. "check" sends nothing.

Rule set before the run, for each company apart: six wins if it has at least as many right as today's prompt and is no worse at asking.
A request that one of the two prompts got no answer to is left out for both. An answer in the wrong form counts as wrong: SOVA cannot use it. That was set after the first one, for "zip it" with today's prompt.
The gate's pauses after an error are waited for, until END."""
import json
import sys
import time
from datetime import date
from pathlib import Path

from evals import requests as R
from sova import online, planner, services
from sova.keys import COMPANIES
from sova.safety import ToolError

from . import versions
from .fresh_4 import FRESH_4

MOST = 40
END = "17:30"
WITH = {"gemini": ("Google Gemini", "Google Gemini 2", online.MODEL), "groq": ("Groq", "Groq 2", "openai/gpt-oss-120b")}  # company, name of the saved key, model
BEFORE = {"gemini": 24, "groq": 12}  # calls of the first try, which ended early: they count too
PROMPTS = {"now": versions.NOW, "six": versions.six}


def whole(form):
    """Groq takes an object without fields ("properties": {}) for one where they are missing, and refuses the whole form. SOVA's form has one: open_windows_now.
    Here it gets a field that is always empty, and `plain` takes it out of the answer. sova/online.py is not changed."""
    if isinstance(form, list):
        return [whole(x) for x in form]
    if not isinstance(form, dict):
        return form
    if form.get("properties") == {}:
        return form | {"properties": {"nothing": {"type": "string", "enum": [""]}}, "required": ["nothing"]}
    return {k: whole(v) for k, v in form.items()}


def plain(written):
    try:
        said = json.loads(written)
        said["details"].pop("nothing", None)
        return json.dumps(said)
    except (ValueError, KeyError, TypeError, AttributeError):
        return written  # SOVA's own check says what is wrong with it


def no_local(*_, **__):
    raise online.Stop("the local model is closed in this test")


def wait_out(model):
    """Until the gate lets this model be asked again. False if that is too late."""
    for name, until in online.Gate(online.COUNTS).db.execute("select model, until from blocked where until > ?", (time.time(),)).fetchall():
        if name == model:
            if time.strftime("%H:%M", time.localtime(until)) >= END:
                return False
            print(f"  waiting {until - time.time():.0f} s", flush=True)
            time.sleep(max(0, until - time.time()) + 2)
    return time.strftime("%H:%M") < END


def ask(p, version, text, refused):
    refused.clear()
    planner._system, wrote = PROMPTS[version], []
    def online_only(messages):
        wrote.append(plain(planner.Planner._online(p, messages)))
        return wrote[-1]
    p._online, c, error = online_only, None, ""
    try:
        c = p.decide([{"role": "user", "content": text}])
    except (online.Stop, ToolError) as e:
        error = p.why_local or str(e)
    tool, args = R.same(c.tool, c.args) if c else ("", {})
    form = next((x for x in refused if "json_validate_failed" in x), "")
    return dict(answered=bool(wrote or form), tool=tool, args=args, error="wrong form" if form else error, wrote=wrote[-1] if wrote else form)


def main(company, out, check):
    name, key, model = WITH[company]
    if company == "groq":
        services.strict = lambda form: whole(online.strict(form))
    p = planner.Planner(R.FOLDERS, today=date.fromisoformat(R.TODAY))
    p._local = no_local
    p.service = online.Service(COMPANIES[name], model, key=key, limits=online.MODELS[model][1:])
    refused = []
    p.gate, sent, rows = online.Gate(online.COUNTS, wait=130, what="prompt test"), [], []

    def post(address, secret, path, headers, body):
        if len(sent) >= MOST - BEFORE[company]:
            raise OSError("all calls of this test are used")
        sent.append(len(body))
        if check:
            raise OSError("check only")
        status, more, answer = online.post(address, secret, path, headers, body)
        if status != 200:  # SOVA shows only the number; the reason is in the answer
            refused.append(answer.decode("utf-8", "replace"))
            print("  refused:", status, answer[:900].decode("utf-8", "replace"), flush=True)
        return status, more, answer
    p.gate.post = post
    if check:  # no key, no count, nothing sent
        sizes = []
        p.gate.call = lambda service, path, headers, body: (sizes.append((len(body), versions.six(R.FOLDERS, p.today)[:0] + str(b"sort = largest for the biggest" in body))), no_local())
        for version in PROMPTS:
            ask(p, version, "Hello", refused)
        return print(company, model, "bytes and new sentence:", sizes, "guess in tokens", sizes[0][0] // 3, "limits", p.service.limits)
    old = {r["text"]: r for r in json.loads(Path(out).read_text(encoding="utf-8"))} if Path(out).exists() else {}  # an answer is never asked for twice
    for i, (kind, text, tools, need) in enumerate(sorted(FRESH_4, key=lambda c: (c[1] not in old, c[0] != "ask"))):  # must ask goes first, because the calls may not last
        row = dict(kind=kind, text=text)
        for version in ("now", "six") if i % 2 else ("six", "now"):
            r = old.get(text, {}).get(version, {})
            if not r.get("answered"):
                r = ask(p, version, text, refused) if len(sent) < MOST - BEFORE[company] and wait_out(f"{key} | {model} | prompt test") else dict(answered=False, tool="", args={}, error="no call or time left", wrote="")
            r["right"] = r["tool"] in tools and (r["tool"] in ("ask_user", "cannot_do") or R.fits(r["args"], need))
            row[version] = r
        rows.append(row)
        Path(out).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
        print(text, {v: "no answer: " + row[v]["error"] if not row[v]["answered"] else "ok" if row[v]["right"] else f"MISS {row[v]['tool']} {json.dumps(row[v]['args'])} {row[v]['error']}" for v in PROMPTS}, flush=True)
    both = [r for r in rows if r["now"]["answered"] and r["six"]["answered"]]
    for v in PROMPTS:
        print(company, model, v, f"{sum(r[v]['right'] for r in both)} of {len(both)} right;", {k: f"{sum(r[v]['right'] for r in both if r['kind'] == k)}/{sum(r['kind'] == k for r in both)}" for k in ("sort", "other", "ask")})
    print("calls sent", len(sent))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "check" in sys.argv)
