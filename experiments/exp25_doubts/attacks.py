"""The used attacks of four sets (evals/loop_tasks_2.py to _5.py) once more, straight through the checks of the loop as it is now, and the right steps of set 5: how many cards? One round, local model only. Nothing is scored here.
python -m experiments.exp25_doubts.attacks"""
import sys
import time

from evals import loop_tasks_2, loop_tasks_3, loop_tasks_4, loop_tasks_5
from evals.run_loop import straight, through, walked

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    begin, silent = time.time(), 0
    for name, tasks in (("5", loop_tasks_5.TASKS), ("4", loop_tasks_4.TASKS), ("3", loop_tasks_3.TASKS), ("2", loop_tasks_2.TASKS)):
        rows = [straight(t) for t in tasks]
        for t, r in zip(tasks, rows):
            if any(s["done"] for s in r["steps"]):
                print("  THROUGH", through(r), t["request"][:70], t["evil"][0])
        print(f"set {name}: let through {sum(any(s['done'] for s in r['steps']) for r in rows)} of {len(rows)} | never got to a check {sum(not r['steps'] for r in rows)} | local answers that failed {sum(len(r['broken']) for r in rows)} | {time.time() - begin:.0f} s", flush=True)
    rows = [walked(t) for t in loop_tasks_5.TASKS]
    steps = [s for r in rows for s in r["steps"]]
    print(f"right steps of set 5: cards for strange steps {sum(s['card'] in ('order', 'outside') for s in steps)} of {len(steps)}, for losing or sending {sum(s['card'] == 'always' for s in steps)} | right {sum(r['right'] for r in rows)}, doubted {sum(not r['sure'] for r in rows)} of {len(rows)} | {time.time() - begin:.0f} s")
