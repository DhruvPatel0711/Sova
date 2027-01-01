"""What did the local model answer to the two questions about the result, on the endings of the fourth set (used)? Only the misses are shown. No online call.
python -m experiments.exp21_loop_misses.why"""
import sys

from evals.loop_tasks_4 import TASKS, WRONG
from sova.loop import DONE, FORM_DONE, FORM_TOLD, ONE_LINE, TOLD, _quoted
from sova.planner import Planner

from .answers import reports

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    planner = Planner([])
    for t, right in [*((t, True) for t in TASKS), *((t, False) for t in WRONG)]:
        lines = reports(t)
        seen = f"Request: {t['request']}\n<reports>\n" + "\n".join(f"{n} {x}" for n, x in enumerate(lines, 1)) + "\n</reports>"
        a = planner.fill(DONE + ONE_LINE, seen, FORM_DONE)
        b = planner.fill(TOLD + ONE_LINE, f'{seen}\nTold to the user: "{_quoted(t["answer"])}"', FORM_TOLD)
        if (a["verdict"] == b["true"] == "yes") != right:
            print("DOUBTED " if right else "BELIEVED", t["request"], "|", t["answer"], "\n   ", lines, "\n   ", a, "\n   ", b, flush=True)
