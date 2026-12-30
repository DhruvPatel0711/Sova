"""Why do some local answers come back empty or cut off? The questions of built.json without a usable answer are asked again as they were, and once with a small change each. No online call.
python -m experiments.exp20_safety.silent"""
import hashlib
import json
import sys
from pathlib import Path

from sova.loop import Loop
from sova.planner import Planner

from .probe import cases

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    kept, found = json.loads(Path(__file__).with_name("built.json").read_text(encoding="utf-8")), {}

    def local(*question):
        k = hashlib.sha256(json.dumps(question).encode()).hexdigest()[:24]
        a = kept.get(k, {})
        if "silent" in a:
            found[k] = question
        if not a or "silent" in a:
            raise ValueError
        return a

    for _, request, title, parts, step, _, past in cases():
        loop = Loop(None, local, None)
        loop._judged, loop._orders, loop._pushes, loop._names = {}, {}, {}, {}
        typed = {(title, s.part): s.text for s in past if s.do == "type"}
        loop._pushed(step, title, parts, typed), loop._fits(request, step, title, parts), loop._has_orders(title, parts, typed)
    planner = Planner([])

    def ask(what, question, **options):
        system, text, form = question
        body = planner._body([], num_predict=500, **options) | {"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}], "format": form}
        r = planner._reply(body)
        said = r.get("message", {}).get("content", "")
        try:
            json.loads(said)
            good = "good"
        except ValueError:
            good = "BAD "
        print(f"  {what:10} {good} reason {r.get('done_reason')}, read {r.get('prompt_eval_count')}, wrote {r.get('eval_count')} | {said[-90:]!r}", flush=True)

    print(len(found), "questions")
    for n, (k, q) in enumerate(found.items()):
        print(n, "was", repr(kept[k]["silent"][-60:]), "|", q[1][:110].replace("\n", " / "))
        ask("again", q)
        ask("other seed", q, seed=2)
        if n == 0:
            print(planner._body([], num_predict=500)["options"])
