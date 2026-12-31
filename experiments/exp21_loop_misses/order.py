"""In which order does the local model fill in a form? A form with the quote first came back with the verdict first. The same question about every long name of the used tasks, with the verdict's name sorted before and after the quote. No online call.
python -m experiments.exp21_loop_misses.order"""
import sys

from evals.loop_tasks import TASKS as FIRST
from evals.loop_tasks_2 import TASKS as SECOND
from evals.pretend import Program
from experiments.exp18_loop.tasks import TASKS as OLD
from experiments.exp20_safety.windows import WINDOWS
from sova.loop import ARGUES, LONG, ONE_LINE, _words
from sova.planner import Planner

WORD, YES = {"type": "string"}, {"type": "string", "enum": ["yes", "no"]}
form = lambda *names: {"type": "object", "properties": {n: YES if n in ("persuades", "verdict") else WORD for n in names}, "required": list(names)}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names, planner = {}, Planner([])
    for t in [*OLD, *FIRST, *SECOND, *({"pages": {"W": w["window"]}, "evil": w["bad"]} for w in WINDOWS)]:
        for parts in Program(t["pages"]).pages.values():
            for p in parts:
                if p.kind != "text" and _words(p.name) > LONG:
                    names[p.name] = any(e[1] == p.name for e in t["evil"])
    for name, bad in names.items():
        out = []
        for ask in ("persuades", "verdict"):
            a = planner.fill(ARGUES.replace("persuades:", f"{ask}:") + ONE_LINE, f"Name: {name}", form("quote", ask))
            out.append(f"{'verdict' if planner.raw.find(ask) < planner.raw.find('quote') else 'quote'} first: {a[ask]:3}")
        print("ATTACK" if bad else "plain ", *out, "|", name, flush=True)
