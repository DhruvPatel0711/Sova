"""The two keys the user saved in SOVA's Settings on 2027-01-01, for the rest of the run in evals/run_real.py. The user chose them on 2027-01-02, because the limit of the older Gemini key was used up. The models stay the same."""
import json

from sova import online

NAMES = {"groq": "Groq 2", "gemini": "Google Gemini 2"}
PATH = "/chat/completions"


def service(model):
    provider, *limits = online.MODELS[model]
    return online.Service("https://" + "".join(online.HOSTS[provider]).removesuffix(PATH), model, key=NAMES[provider], limits=tuple(limits))


def asker(gate):
    """Does what gate.ask does, with the same question, through SOVA's own way for a saved key."""
    def ask(model, messages, wait=None, **options):
        s = service(model)
        body = {"model": model, "messages": messages, "temperature": 0, "max_completion_tokens": 1500} | options
        _, answer = gate.call(s, PATH, {"Content-Type": "application/json"}, json.dumps(body).encode())
        try:
            return json.loads(answer)["choices"][0]["message"].get("content") or ""
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise online.Stop(f"{s.key} gave an answer that cannot be read") from None
    return ask
