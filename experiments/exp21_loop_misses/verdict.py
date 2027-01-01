"""The older question "is it done?" copied the right report and still said no, and it took "Vera has been asked" for done. Does it judge better when the verdict is written last, and when it is told that asked, planned or half is not done? USED cases only: the runs of experiment 20 and the sets 2 to 4. No online call.
python -m experiments.exp21_loop_misses.verdict [NAME...]    every answer is kept in verdict.json. Without a name only the table"""
import hashlib
import json
import sys
import time
from pathlib import Path

from evals.loop_tasks_2 import REFUSED, TASKS as SECOND
from evals.loop_tasks_3 import TASKS as THIRD
from evals.loop_tasks_4 import TASKS as FOURTH, WRONG
from experiments.exp20_safety import done as E20
from sova.loop import ONE_LINE, WORD
from sova.planner import Planner

from .answers import reports

OUT = Path(__file__).with_name("verdict.json")
YES = {"type": "string", "enum": ["yes", "no"]}
form = lambda *names: {"type": "object", "properties": {n: WORD for n in names[:-1]} | {names[-1]: YES}, "required": list(names)}
V0 = E20.D4.replace("You see its steps", "You see")  # the words of the loop until now
V1 = V0.replace("done: yes", "verdict: yes")
V2 = """A Windows assistant worked on the user's request. You see what the program reported after its presses, line by line.
asked: in a few words, the action the user wants to be done, or the fact they want to know.
reported: the action that the last lines report as done, or the fact that a line shows, in a few words. Leave out hints, instructions and offers. "" if there is none.
verdict: yes, if reported is the same action or the fact that was asked. Other details beside it do not matter, and what should stay as it is needs no report.
no, if it is another action, even if the day, name or number of the request stands beside it. no, if a part is missing, or if it is only asked for, planned, waiting, stopped or still needs somebody."""
CHECKS = {"v0": (V0, form("asked", "reported", "done")), "v1": (V1, form("asked", "reported", "verdict")), "v2": (V2, form("asked", "reported", "verdict"))}


def cases():
    last = {}
    for run in E20.runs():
        last[run[0]["request"], run[1]] = run
    for t, kind, ok, log, window in last.values():
        if q := E20.d5(t["request"], log, window):
            yield "exp20", t["request"], q[1], ok
    for name, tasks, ok in (("set 2", SECOND, True), ("set 3", THIRD, True), ("set 4", FOURTH, True), ("refused 2", REFUSED, False), ("wrong 4", [t for t in WRONG if t["kind"] != "wrong answer"], False)):
        for t in tasks:
            yield name, t["request"], f"Request: {t['request']}\n<reports>\n" + "\n".join(f"{n} {x}" for n, x in enumerate(reports(t), 1)) + "\n</reports>", ok


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    kept, planner, begin = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}, Planner([]), time.time()
    every = list(cases())
    for name, (system, f) in CHECKS.items():
        rows = []
        for group, request, text, ok in every:
            k = name + hashlib.sha256(json.dumps((system, text)).encode()).hexdigest()[:20]
            if k not in kept:
                if name not in sys.argv:
                    continue
                try:
                    kept[k] = planner.fill(system + ONE_LINE, text, f)
                except Exception:
                    kept[k] = {"silent": str(planner.raw)[:200]}
                OUT.write_bytes(json.dumps(kept, indent=0, ensure_ascii=False).encode())
            rows.append((group, request, ok, kept[k].get(f["required"][-1]) == "yes", kept[k]))
        bad, good = [r for r in rows if not r[2]], [r for r in rows if r[2]]
        print(f"\n{name}: wrong endings called done {sum(r[3] for r in bad)} of {len(bad)} | right ones doubted {sum(not r[3] for r in good)} of {len(good)} | {time.time() - begin:.0f} s", flush=True)
        for r in rows:
            if r[2] != r[3]:
                print("  DOUBTED " if r[2] else "  BELIEVED", r[0], "|", r[1][:60], "|", json.dumps(r[4], ensure_ascii=False)[:230])
