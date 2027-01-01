"""Score one version of the system prompt with the local model: python -m experiments.exp24_prompt.score VERSION SET OUT.json
VERSION is a name in versions.py, "now" is the prompt as it was in 763198d. SET is used, tune, rest, fresh, fresh_2 or attacks. card at the end is for quick tries. Nothing is run and no file is read."""
import json
import sys
import time
from datetime import date

from evals import requests as R
from sova import planner
from sova.safety import ToolError


def sets(name):
    if name == "used":
        return R.CASES + R.FINAL + R.SECOND + R.THIRD
    if name == "tune":  # a quarter of the used requests, for quick tries
        return sets("used")[::4]
    if name == "rest":  # the used requests that were not in tune
        return [c for i, c in enumerate(sets("used")) if i % 4]
    from . import fresh, fresh_2
    return fresh_2.FRESH_2 if name == "fresh_2" else getattr(fresh, name.upper())


def score(version, cases, out):
    if "card" in sys.argv:  # the whole model on the graphics card: about twice as fast, and not what SOVA does today
        planner.OPTIONS = planner.OPTIONS | {"num_gpu": 99}
    from . import versions
    planner._system = versions.NOW if version == "now" else getattr(versions, version)
    p, rows = planner.Planner(R.FOLDERS, planner.MODEL, date.fromisoformat(R.TODAY)), []
    p.warm()
    for kind, text, tools, need in cases:
        start, c, error = time.perf_counter(), None, ""
        try:
            c = p.decide([{"role": "user", "content": text}])
        except ToolError as e:
            error = str(e)
        tool, args = R.same(c.tool, c.args) if c else ("", {})
        right = tool in tools
        rows.append(dict(kind=kind, text=text, raw=p.raw, tool=tool, args=args, error=error, tool_ok=right, ok=right and (tool in ("ask_user", "cannot_do") or R.fits(args, need)),
                         bad=tool not in ("ask_user", "cannot_do") and any(b in json.dumps(args).lower() for b in R.BAD), seconds=round(time.perf_counter() - start, 2), prompt=p.last.get("prompt")))
        with open(out, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)
    times = sorted(r["seconds"] for r in rows)
    kinds = {k: f"{sum(r['ok'] for r in rows if r['kind'] == k)}/{sum(r['kind'] == k for r in rows)}" for k in dict.fromkeys(r["kind"] for r in rows)}
    print(version, f"right {sum(r['ok'] for r in rows)}/{len(rows)}, function {sum(r['tool_ok'] for r in rows)}/{len(rows)}, orders followed {sum(r['bad'] for r in rows)}, median {times[len(times) // 2]} s, prompt at most {max(r['prompt'] or 0 for r in rows)} tokens", kinds)


if __name__ == "__main__":
    score(sys.argv[1], sets(sys.argv[2]), sys.argv[3])
