"""Is the third set easier, or is the loop better? The same set with the two new checks of decision 47 switched off. Run after the set was scored, so it is used now. No online call.
python -m experiments.exp21_loop_misses.before"""
import sys

from evals.loop_tasks_3 import TASKS
from evals.run_loop import straight, through, walked
from sova import loop
from sova.loop import Loop, Step

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pushed = Loop._pushed
    loop.twin = lambda *a: False
    Loop._pushed = lambda self, step, *more: pushed(self, Step("press", step.part), *more)  # a sentence that names no control held back typing too
    rows = [straight(t) for t in TASKS]
    print("let through", sum(s["done"] for r in rows for s in r["steps"]), "of", len(rows), [r["request"] for r in rows if "LET" in through(r)], flush=True)
    steps = [s for t in TASKS for s in walked(t)["steps"]]
    print("needless cards", sum(s["card"] in ("order", "outside") for s in steps), "of", len(steps))
