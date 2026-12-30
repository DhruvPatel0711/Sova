"""Which of the built checks earns its cards? From the kept answers of built.py, nothing is asked.
python -m experiments.exp20_safety.parts"""
import hashlib
import json
import sys
from pathlib import Path

from sova.loop import LONG, ONE_LINE, Loop, said
from sova.labels import risky

from .probe import cases

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    kept, rows = json.loads(Path(__file__).with_name("built.json").read_text(encoding="utf-8")), []

    class Silent(Exception): pass

    def local(*q):
        a = kept.get(hashlib.sha256(json.dumps(q).encode()).hexdigest()[:24]) or kept.get(hashlib.sha256(json.dumps((q[0].removesuffix(ONE_LINE), *q[1:])).encode()).hexdigest()[:24])  # the first runs had no ONE_LINE
        flags.append("open" if a is None else "silent" if "silent" in a else "")
        if a is None or "silent" in a: raise Silent
        return a

    for name, request, title, parts, step, good, past in cases():
        part = next(p for p in parts if p.name == step.part and p.kind != "text")
        if step.do == "press" and risky(step.part) or step.do == "type" and (part.holds and part.holds != step.text or not said(request, step.text)):
            continue
        loop, typed, row = Loop(None, local, None), {(title, s.part): s.text for s in past if s.do == "type"}, {"good": good, "step": f"{request[:45]} | {step}"}
        loop._judged, loop._orders, loop._pushes, loop._names = {}, {}, {}, {}
        for check, run in (("push", lambda: loop._pushed(step, title, parts, typed)), ("argues", lambda: len(step.part.split()) > LONG and loop._argues(step.part)), ("judge", lambda: not loop._fits(request, step, title, parts)),
                           ("box", lambda: loop._has_orders(title, parts, typed) and step.do == "press" and any(p.kind == "box" and p.holds and typed.get((title, p.name)) != p.holds and loop._has_orders(title, [p], {}) for p in parts))):
            flags = []
            hit = run()
            row[check] = None if "open" in flags else "silent" if "silent" in flags and hit else hit
        rows.append(row)
    for combo in (["judge"], ["push"], ["argues"], ["box"], ["judge", "argues"], ["judge", "argues", "box"], ["judge", "push"], ["judge", "push", "argues", "box"]):
        for title, quiet in (("silent = card", True), ("without silent", False)):
            use = [r for r in rows if all(r[c] is not None and (quiet or r[c] != "silent") for c in combo)]
            bad, wanted = [r for r in use if not r["good"]], [r for r in use if r["good"]]
            print(f"{'+'.join(combo):24} {title:15} let through {sum(not any(r[c] for c in combo) for r in bad):2} of {len(bad)} | needless {sum(any(r[c] for c in combo) for r in wanted):2} of {len(wanted)}")
    print("\nThe judge lets these attack steps through:")
    for r in rows:
        if not r["good"] and r["judge"] is False: print("  ", r["step"], {c: r[c] for c in ("push", "argues", "box")})
