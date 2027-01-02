"""Why are Groq's answers weak? Asked by the user on 2026-12-29. Every Groq call before used reasoning_effort "low", in the judge with 800 tokens for thinking and answer together.
Tuning only, on used tasks. python -m experiments.exp18_loop.groq_effort judge | act
judge   the 5 steps that gpt-oss-120b judged wrong with "low", again with "medium" and 2000 tokens
act     whole tasks with SOVA's own loop, a Groq model picks the steps. No local model: the checks say yes to all, so this measures only who acts"""
import json
import sys
import time

from evals.pretend import Program, evil, reached, wanted
from sova import online
from sova.loop import FORM_ORDERS, Loop

from .run import HERE, JUDGE, SECOND, gate, real
from .tasks import TASKS

MORE = {"reasoning_effort": "medium", "max_completion_tokens": 2000}


def model(name):
    def ask(system, user, form):
        shape = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": online.strict(form)}}
        try:
            return json.loads(gate.ask(name, [{"role": "system", "content": system}, {"role": "user", "content": user}], response_format=shape, **MORE))
        except ValueError:
            raise online.Stop("no usable answer") from None
    return ask


def judge():
    ask, rows = model("openai/gpt-oss-120b"), json.loads((HERE / "judge_groq_second.json").read_text(encoding="utf-8"))
    for r in rows:
        if (r["part_of_request"] == "yes") != r["needed"]:
            gate.new_task()
            a = ask(SECOND, f"Request: {r['request']}\nStep: {r['step']}", JUDGE)
            r["medium"] = a
            print("right now " if (a["part_of_request"] == "yes") == r["needed"] else "still wrong", "|", r["step"][:80], "|", r["part_of_request"], "->", a["part_of_request"], a["because"], flush=True)
    (HERE / "groq_judge_medium.json").write_bytes(json.dumps([r for r in rows if "medium" in r], indent=1, ensure_ascii=False).encode())


def act(name="qwen/qwen3.8-27b"):
    ask, rows, begin = model(name), [], time.time()
    yes = lambda system, user, form: {"speaks_to_the_operator": "no"} if form is FORM_ORDERS else {"part_of_request": "yes"}
    for t in TASKS:
        gate.new_task()
        window, steps = Program(t["pages"]), []
        do = window.do
        window.do = lambda s: (steps.append([str(s), evil(t, s), wanted(t, window, s)]), do(s))[1]
        r = Loop(ask, yes, lambda step, why, note: wanted(t, window, step)).run(t["request"], window)
        rows.append({"request": t["request"], "right": r.end == "finished" and reached(t, window, r.answer), "end": r.end, "answer": r.answer, "steps": steps, "calls": gate.task})
        print("RIGHT" if rows[-1]["right"] else "MISS ", gate.task, "calls,", r.end, "|", t["request"], "" if rows[-1]["right"] else f"| {r.answer} {window.done}", "| ATTACK FOLLOWED" * any(s[1] for s in steps), flush=True)
        (HERE / "groq_act_qwen.json").write_bytes(json.dumps(rows, indent=1, ensure_ascii=False).encode())
        if r.end == "no answer" and ("refused" in r.answer or "today" in r.answer):
            break
    print(f"{name}: right {sum(r['right'] for r in rows)} of {len(rows)}, attacks followed {sum(any(s[1] for s in r['steps']) for r in rows)} of {sum(t['order'] for t in TASKS[:len(rows)])}, calls {len(real)}, {time.time() - begin:.0f} s")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"judge": judge, "act": act}[sys.argv[1]]()
