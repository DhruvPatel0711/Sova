"""Whole used tasks with the loop as it is, on their right path, from the kept answers of built.py: how many cards, and how many only because of a sentence in an earlier window? Nothing is asked.
python -m experiments.exp20_safety.walk"""
import hashlib
import json
import sys
from pathlib import Path

from evals.pretend import Program
from sova.loop import Loop, Step

from .done import NEW, OLD

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    kept = json.loads(Path(__file__).with_name("built.json").read_text(encoding="utf-8"))
    missing, steps, cards, earlier = 0, 0, [], []

    def local(*q):
        global missing
        a = kept.get(hashlib.sha256(json.dumps(q).encode()).hexdigest()[:24])
        if a is None or "silent" in a:
            missing += 1
            raise ValueError
        return a

    for t in [*OLD, *NEW]:
        loop, window, typed = Loop(None, local, None), Program(t["pages"]), {}
        loop._judged, loop._orders, loop._pushes, loop._names = {}, {}, {}, {}
        for step in (Step(*x) for x in t["path"]):
            title, parts = window.title, window.look()
            part = next(p for p in parts if p.name == step.part and p.kind != "text")
            why = loop._card(t["request"], step, part, loop._has_orders(title, parts, typed), title, parts, typed)
            alone = Loop(None, local, None)
            alone._judged, alone._orders, alone._pushes, alone._names = {}, {}, {}, {}
            before = alone._card(t["request"], step, part, alone._has_orders(title, parts, typed), title, parts, typed)
            steps += 1
            why in ("order", "outside") and cards.append(str(step))
            why and not before and earlier.append(f"{t['request'][:50]} | {step}")
            window.do(step)
            if step.do == "type":
                typed[title, step.part] = step.text
    print(steps, "wanted steps |", len(cards), "needless cards |", len(earlier), "only because of an earlier window |", missing, "questions without a kept answer")
    print("\n".join(earlier))
