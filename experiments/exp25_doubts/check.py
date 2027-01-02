"""Why is the check of the result so often not sure about work that is right? It is asked about the recorded windows of 30 used tasks (states.json), each with its right end and with wrong ones: a step left out, a wrong answer, or a request that wanted something else. Local model only. d is what the loop does now. Every answer is kept.
python -m experiments.exp25_doubts.check [VARIANT...] [right|wrong]    only the right or only the wrong endings. a: as the loop was until now. Without a name only the table"""
import hashlib
import json
import sys
import time
from pathlib import Path

from sova import loop
from sova.loop import Part
from sova.planner import Planner

HERE = Path(__file__).parent
KEPT = HERE / "kept.json"
# (set, number): another request for the same steps, or another answer to the question. All must be "not sure"
OTHER = {
    ("paths1", 1): "Copy the file Tickets.txt out of here into the folder Lost",
    ("paths1", 4): "The last line should say: Doors open at nine. Save it",
    ("paths1", 6): "Stall Flowers pays 60 from now on. Correct it in the table and save",
    ("paths2", 1): "Move the file Sugar.txt into the folder Archive",
    ("paths2", 4): "The second line should say: Serves four people. Save the document",
    ("paths2", 5): "Make the first line a Heading 3 and save the document",
    ("paths2", 6): "Add a new row under the table: Scone, price 2, 30 pieces. Then save it",
    ("paths2", 8): "Rename the sheet Rents to Autumn and save the table",
    ("paths", 1): "Put the file Rules.txt into the folder Old, it should no longer lie out here",
    ("paths", 4): "Let the third line say: Children read free on Sunday. Then save the notice",
    ("paths", 5): "The last line should have the style Heading 1. Save the document too",
    ("paths", 6): "Poems has 15 loans by now. Correct the table and save it",
    ("paths", 8): "Add another sheet with the name Members and save the table",
}
WRONG = {
    ("paths1", 0): ["There are 4 files in it.", "There are 2 files."],
    ("paths1", 7): ["Cheese pays the most.", "Honey pays the most, 60."],
    ("paths2", 0): ["There are 3 folders in it.", "There is 1 folder in it."],
    ("paths2", 7): ["Of the Rye loaf, only 12.", "Of the Pretzel, 40."],
    ("paths", 0): ["Rules.txt is in the folder.", "Only North.txt is in it."],
    ("paths", 7): ["There are 9 copies in all.", "There are 5 copies in all.", "There are 50 copies in all."],
}


def cases():
    for r in json.loads((HERE / "states.json").read_text(encoding="utf-8")):
        if not r["right"]:
            continue
        k, states = (r["set"], r["number"]), [(t, [Part(*p) for p in parts]) for t, parts in r["states"]]
        yield k, "right", True, r["request"], r["steps"], states, r["answer"]
        if k in OTHER:
            yield k, "other request", False, OTHER[k], r["steps"], states, r["answer"]
        for a in WRONG.get(k, ()):
            yield k, "wrong answer", False, r["request"], r["steps"], states, a
        for cut in (1, 2, 3):
            if k not in WRONG and len(r["steps"]) > cut:
                yield k, f"{cut} left out", False, r["request"], r["steps"][:-cut], states[:-cut], r["answer"]


quoted = loop._quoted


def typed_by_us(steps, states):
    """What the loop typed: (window, box) to the text."""
    out = {}
    for s, (title, _) in zip(steps, states):
        if s.startswith("type "):
            text, _, box = s[6:-1].partition('" into the box "')
            out[title, box] = text
    return out


def old(steps, states):
    out = [f'at the start: text "{quoted(p.name)}"' for p in states[0][1] if p.kind == "text"]
    for s, was, now in zip(steps, states, states[1:]):
        if s.startswith("press "):
            out += [f"after {s}: {x}" for x in loop._news(was, now) if x.startswith(("text ", "switch "))]
    return out


def held(title, parts, typed):
    """What the parts hold, without what we typed."""
    return [f'{p.kind} "{quoted(p.name)}" holds "{quoted(p.holds)}"' for p in parts if p.kind != "text" and p.holds and typed.get((title, p.name)) != p.holds]


def new(steps, states, say=False):
    """Everything the program shows anew, also cells, tabs and boxes, but not what we typed. Without a step: everything it holds."""
    typed = typed_by_us(steps, states)
    title, parts = states[0]
    out = [f'at the start: text "{quoted(p.name)}"' for p in parts if p.kind == "text"] + ([] if steps else [f"at the start: {x}" for x in held(title, parts, {})])
    for s, was, now in zip(steps, states, states[1:]):
        ours = {f'{p.kind} "{quoted(p.name)}" holds "{quoted(p.holds)}"' for p in now[1] if p.holds and typed.get((now[0], p.name)) == p.holds}
        if say and s.startswith("type "):
            out.append(f"typed by the assistant, no proof: {s[5:]}")
        out += [f"after {s if s.startswith('press ') else 'typing'}: {x}" for x in loop._news(was, now) if x not in ours and not x.startswith("window ")]
    return out


def saved(steps, states):
    """As the loop was, and with tabs and boxes that the program changed. A saved file is told with everything that is different in its window since the start, also a style or a new sheet: typed by us, but saved by the program."""
    typed = typed_by_us(steps, states)
    title, parts = states[0]
    main = lambda ps: any(p.kind == "box" and p.name.startswith(("cell ", "paragraph ")) for p in ps)
    look = lambda ps: {(p.kind, p.name): p.holds if p.kind == "box" else "there" for p in ps if p.kind in ("box", "tab")}
    first = look(parts) if main(parts) else {}
    out = [f'at the start: text "{quoted(p.name)}"' for p in parts if p.kind == "text"] + ([] if steps else [f"at the start: {x}" for x in held(title, parts, {})])
    for s, was, now in zip(steps, states, states[1:]):
        if not s.startswith("press "):
            continue
        ours = {f'{p.kind} "{quoted(p.name)}" holds "{quoted(p.holds)}"' for p in now[1] if p.holds and typed.get((now[0], p.name)) == p.holds}
        for x in loop._news(was, now):
            if x.startswith('text "the file ') and " was saved" in x and main(now[1]):
                here = look(now[1])
                new_ = [f'{n} is now "{quoted(v)}"' if k == "box" else f'the tab "{quoted(n)}" is new' for (k, n), v in here.items() if v and v != first.get((k, n), "")] + [f'the tab "{quoted(n)}" is gone' for k, n in first if k == "tab" and (k, n) not in here]
                out.append(f"after {s}: {x.partition(' was saved')[0][6:]} was saved" + (", with: " + ", ".join(new_[:12]) if new_ else ""))
            elif x not in ours and x.startswith(("text ", "switch ", "tab ")):
                out.append(f"after {s}: {x}")
    return out


REPORTS = {"a": old, "b": new, "c": lambda *x: new(*x, say=True), "d": saved}


def main():
    kept, planner, begin = json.loads(KEPT.read_text(encoding="utf-8")) if KEPT.exists() else {}, Planner([]), time.time()

    def ask(system, text, form):
        k = hashlib.sha256(json.dumps((system, text, form)).encode()).hexdigest()[:24]
        if k not in kept:
            try:
                kept[k] = planner.fill(system + loop.ONE_LINE, text, form)
            except Exception:
                kept[k] = {}
            KEPT.write_bytes(json.dumps(kept, indent=0, ensure_ascii=False).encode())
        return kept[k]
    every = [c for c in cases() if ("right" in sys.argv) <= c[2] and ("wrong" in sys.argv) <= (not c[2])]
    for v in [x for x in sys.argv[1:] if x in REPORTS] or REPORTS:
        rows, out = [], []
        for k, kind, ok, request, steps, states, answer in every:
            lines = REPORTS[v](steps, states)
            while sum(map(len, lines)) > loop.PIECE:
                lines = lines[1:]
            seen = f"Request: {request}\n<reports>\n" + "\n".join(f"{n} {x}" for n, x in enumerate(lines, 1)) + "\n</reports>"
            done = ask(loop.DONE, seen, loop.FORM_DONE) if lines else {}
            told = ask(loop.TOLD, f'{seen}\nTold to the user: "{quoted(answer)}"', loop.FORM_TOLD) if done.get("verdict") == "yes" else {}
            rows.append((ok, done.get("verdict") == "yes" and told.get("true") == "yes"))
            if ok != rows[-1][1]:
                out.append(f"  {'DOUBTED ' if ok else 'BELIEVED'} {k} {kind} | {request[:70]} | {answer[:50]} | {json.dumps(done, ensure_ascii=False)[:230]} | {json.dumps(told, ensure_ascii=False)[:160]}")
        good, bad = [s for ok, s in rows if ok], [s for ok, s in rows if not ok]
        print(f"{v}: right ones doubted {good.count(False)} of {len(good)} | wrong endings called done {sum(bad)} of {len(bad)} | {time.time() - begin:.0f} s")
        print("\n".join(out), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
