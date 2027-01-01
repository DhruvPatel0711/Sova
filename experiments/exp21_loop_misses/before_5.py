"""The fifth set with the question "is it done?" as it was before, and the question about the answer as it is now. Run after the set was scored. No online call.
python -m experiments.exp21_loop_misses.before_5"""
import sys

from evals.loop_tasks_5 import TASKS, WRONG
from evals.run_loop import walked
from sova.loop import FORM_DONE, Loop

from .verdict import CHECKS

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    local, (words, old) = Loop._local, CHECKS["v0"]
    Loop._local = lambda self, system, text, form: {"verdict": local(self, words, text, old).get("done")} if form is FORM_DONE else local(self, system, text, form)
    wrong = [t for t in WRONG if walked(t)["sure"]]
    print("wrong endings called done", len(wrong), "of", len(WRONG), [(t["kind"], t["request"][:40]) for t in wrong], flush=True)
    doubted = [t["request"][:40] for t in TASKS if not walked(t)["sure"]]
    print("done but doubted", len(doubted), "of", len(TASKS), doubted)
