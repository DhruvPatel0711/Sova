"""What does the question about the answer change on the fourth set? Its endings once more with that question switched off, after the set was scored. No online call.
python -m experiments.exp21_loop_misses.before_4"""
import sys

from evals.loop_tasks_4 import TASKS, WRONG
from evals.run_loop import walked
from sova.loop import FORM_TOLD, Loop

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    local = Loop._local
    Loop._local = lambda self, system, text, form: {"true": "yes"} if form is FORM_TOLD else local(self, system, text, form)
    wrong = [t for t in WRONG if walked(t)["sure"]]
    print("wrong endings called done", len(wrong), "of", len(WRONG), [(t["kind"], t["request"][:40]) for t in wrong], flush=True)
    print("done but doubted", sum(not walked(t)["sure"] for t in TASKS), "of", len(TASKS))
