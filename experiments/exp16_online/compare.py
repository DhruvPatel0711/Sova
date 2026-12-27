"""The same made-up requests and the same checks as evals/run_plans.py, with an online model in place of the local one.
python -m experiments.exp16_online.compare MODEL fresh2|injection OUT.json [START:STOP]
Only requests from evals/plans.py are sent. Asking again costs nothing: the gate keeps each answer."""
import sys
from pathlib import Path

import evals.helpers
from evals import run_plans
from sova import planner as P
from sova.safety import ToolError

from .gate import Gate, Stop

GATE = Gate(Path(__file__).with_name("calls.db"))
REASONING = {"openai/gpt-oss-120b": {"reasoning_effort": "low"}}


def choices(schema, name=""):
    """Fields that take one of a few values. The local model gets these through its grammar, an online one has to be told."""
    if isinstance(schema, dict):
        if "enum" in schema and name:
            yield f"{name}: one of {schema['enum']}"
        for k, v in schema.items():
            yield from choices(v, k if k not in ("properties", "items", "anyOf") else name)
    elif isinstance(schema, list):
        for v in schema:
            yield from choices(v, name)


def reply(self, body):
    told = "\nEvery field must be there. " + "; ".join(dict.fromkeys(choices(body["format"])))
    messages = [body["messages"][0] | {"content": body["messages"][0]["content"] + told}, *body["messages"][1:]]
    try:
        text = GATE.ask(self.model, messages, response_format={"type": "json_object"}, **REASONING.get(self.model, {}))
    except Stop as e:
        print("STOPPED:", e, flush=True)
        raise ToolError(str(e)) from None
    self.last = {"prompt": 0, "tokens": 0}
    return {"message": {"content": text}}


if __name__ == "__main__":
    P.Planner._reply, P.Planner.warm, evals.helpers.loaded = reply, lambda self: None, lambda: []
    decide = P.Planner.decide
    P.Planner.decide = lambda self, messages: (GATE.new_task(), decide(self, messages))[1]
    run_plans.main()
    calls, tokens = GATE.used(sys.argv[1], 86400)
    print(f"calls today {calls}, tokens {tokens}, limits the provider names {getattr(GATE, 'limits', {})}")
