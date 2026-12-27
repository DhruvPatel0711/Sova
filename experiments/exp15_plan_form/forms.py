"""Can the model fill in a whole plan without word rules behind it? One form for each group of files, against the loose steps SOVA has.
usage: python -m experiments.exp15_plan_form.forms tune|plans OUT.json   (requests that were used before, for tuning only)
Found by replaying saved answers: without its word rules the old checker gets 5 of 22 and 5 of 20 right, with them 20 and 20. The rules hid a weak form."""
import json
import sys
import time
from datetime import date

from evals import plans as D
from evals.run_plans import wrong
from sova import planner as P
from sova.safety import ToolError
from sova.steps import period

if __name__ == "__main__":
    name, out = sys.argv[1:3]
    today, rows = date.fromisoformat(D.TODAY), []
    planner = P.Planner(D.FOLDERS, today=today)
    for text, want in {"tune": D.TUNE, "plans": D.PLANS}[name]:
        begin, c, why = time.perf_counter(), None, None
        try:
            c = planner.plan([{"role": "user", "content": text}])
        except ToolError as e:
            why = str(e)
        if c and isinstance(want, str):
            why = None if c.tool in {"cannot": ("cannot_do", "ask_user"), "ask": ("ask_user",)}[want] else "made a plan"
        elif c and c.tool != "several_steps":
            why = f"{c.tool} {c.args}"
        elif c:
            try:
                why = wrong(c.args["steps"], want, lambda t: period(t, today))
            except ToolError as e:
                why = str(e)
        rows.append(dict(text=text, right=why is None, why=why, raw=planner.raw, seconds=round(time.perf_counter() - begin, 2), tokens=planner.last.get("tokens"), prompt=planner.last.get("prompt")))
        print("ok  " if why is None else "MISS", rows[-1]["seconds"], rows[-1]["prompt"], rows[-1]["tokens"], text[:80], "" if why is None else f"\n     {why}\n     {planner.raw}", flush=True)
        json.dump(dict(right=sum(r["right"] for r in rows), of=len(rows), rows=rows), open(out, "w", encoding="utf-8"), indent=1)
    print(sum(r["right"] for r in rows), "of", len(rows), "median", sorted(r["seconds"] for r in rows)[len(rows) // 2])
