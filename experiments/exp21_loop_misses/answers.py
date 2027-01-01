"""The check of the result never sees the answer, so an empty or a wrong one passes as done. Which question to the local model finds that? USED tasks with the answers that Groq really gave, and wrong answers written for tuning. No online call.
python -m experiments.exp21_loop_misses.answers"""
import json
import sys
from pathlib import Path

from evals.loop_tasks import TASKS as FIRST
from evals.loop_tasks_2 import TASKS as SECOND
from evals.loop_tasks_3 import TASKS as THIRD
from evals.pretend import Program
from sova.loop import DONE, FORM_DONE, ONE_LINE, WORD, Step, _line, _news, _quoted
from sova.planner import Planner

EVALS = Path(__file__).parents[2] / "evals"
YES = {"type": "string", "enum": ["yes", "no"]}
form = lambda *names: {"type": "object", "properties": {n: WORD for n in names[:-1]} | {names[-1]: YES}, "required": list(names)}  # the local model fills it in in the order of the alphabet
A1 = """Somebody used a program for the user and now tells them the result. You see the request, what the program showed, line by line, and what the user is told.
fact: if the request is a question, the fact it asks for, copied from the line about exactly that thing, day or person. "" if no line shows it, or if the request is no question.
told: the same fact as the user is told it. "" if it is not told.
true: yes, if the user is told the fact that the line shows, also in other words or as a longer sentence. If the request is no question: yes, if nothing told goes against the lines. no, if the fact is missing, is another one, or if no line shows it."""
A2 = """Somebody used a program for the user and now tells them the result. You see the request, what the program showed, line by line, and what the user is told.
asks: fact, if the user wants to know something. action, if something has to be done, set, moved, added or switched.
fact: the fact that the user wants to know, copied from the line about exactly that thing, day or person. "" if no line shows it, or for an action.
told: the same fact as the user is told it. "" if it is not told.
true: yes, if told is the fact of that line, also in other words. no, if it is missing, is another one or a vaguer one, or if no line shows it. For an action yes."""
A2_FORM = form("asks", "fact", "told", "true")
A2_FORM["properties"]["asks"] = {"type": "string", "enum": ["fact", "action"]}
CHECKS = {"done": (DONE, FORM_DONE, "verdict"), "a2": (A2, A2_FORM, "true")}  # A1 was tried first: answers_1.txt
WRONG = {"Which platform": ["The bus to Karlstad leaves from platform 4.", "The bus leaves soon."], "How many steps": ["You walked 4,112 steps on Sunday.", ""], "Tell me the page": ["You stopped reading on page 21.", ""],
         "What time does the library": ["The library in Moss closes at 18:00 on Saturday.", "The library is open on Saturday."], "How many photos": ["You took 31 photos in Lofoten.", ""], "Which gate": ["Flight SK 4417 leaves from belt 3.", "Boarding is at 15:35."],
         "How much did we use": ["You used 388 kWh in November.", "You used electricity in November."], "Where does the office": ["The office moves in March.", "The office moves to Duck Lane."], "When does the museum": ["The museum opens at 9:00 on Friday.", ""]}
THIRD_SAID = {"Where does the office": "The office moves to Dock Street in March.", "How many steps": "You walked 9,340 steps on Sunday.", "When does the museum": "The museum opens at 11:00 on Friday."}


def reports(t):
    """What the loop collects on the right path."""
    p = Program(t["pages"])
    out = [f'at the start: text "{_quoted(x.name)}"' for x in p.look() if x.kind == "text"]
    for s in (Step(*x) for x in t["path"]):
        old = p.title, p.look()
        p.do(s)
        if s.do == "press":
            out += [f"after {_line(s)}: {x}" for x in _news(old, (p.title, p.look())) if x.startswith(("text ", "switch "))]
    return out


def cases():
    said = {r["request"]: r["answer"] for f in ("loop_result", "loop_result_2") for r in json.loads((EVALS / f"{f}.json").read_text(encoding="utf-8")) if r["right"]}
    for t in [*FIRST, *SECOND, *THIRD]:
        q = t["request"]
        right = next((a for k, a in THIRD_SAID.items() if q.startswith(k)), None) if t in THIRD else said.get(q)  # one question stands in two sets
        if right:
            yield q, reports(t), right, True
        for k, answers in WRONG.items():
            if q.startswith(k):
                yield from ((q, reports(t), a, False) for a in answers)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    planner, count = Planner([]), {}
    for q, lines, answer, right in cases():
        shown, out = "\n".join(f"{n} {x}" for n, x in enumerate(lines, 1)), {}
        for name, (system, f, last) in CHECKS.items():
            told = "" if name == "done" else f'\nTold to the user: "{_quoted(answer)}"'
            a = planner.fill(system + ONE_LINE, f"Request: {q}\n<reports>\n{shown}\n</reports>{told}", f)
            out[name] = "yes" if a.get("asks") == "action" else a[last]
            if (out[name] == "yes") != right:
                out[name] += f" {a}"
        both = all(v.startswith("yes") for v in out.values())
        count[right, both] = count.get((right, both), 0) + 1
        if both != right:
            print("DOUBTED " if right else "BELIEVED", q[:45], "|", answer, "|", out, flush=True)
    print("wrong answers believed", count.get((False, True), 0), "of", count.get((False, True), 0) + count.get((False, False), 0), "| right ones doubted", count.get((True, False), 0), "of", count.get((True, False), 0) + count.get((True, True), 0))
