"""The keys for the third ten tasks of evals/run_real.py: the two the user saved in SOVA's Settings on 2027-01-01 come first, the two older ones are the backup (the user, 2027-01-02). The models stay the same, and each key has its own count."""
import json

from sova import online

NAMES = {"groq": "Groq 2", "gemini": "Google Gemini 2"}
PATH = "/chat/completions"


def service(model):
    provider, *limits = online.MODELS[model]
    return online.Service("https://" + "".join(online.HOSTS[provider]).removesuffix(PATH), model, key=NAMES[provider], limits=tuple(limits))


def asker(gate):
    """Does what gate.ask does, with the same question: first with the new key and without waiting, then with the older one."""
    older, saved = gate.ask, {k.name: k for k in online.keys.saved()}
    online.keys.get, online.keys.saved = saved.get, lambda: []  # or the gate would take a saved key for the older one too

    def newer(model, messages, options):
        s, wait = service(model), gate.wait
        body = {"model": model, "messages": messages, "temperature": 0, "max_completion_tokens": 1500} | options
        gate.wait = 0
        try:
            _, answer = gate.call(s, PATH, {"Content-Type": "application/json"}, json.dumps(body).encode())
        finally:
            gate.wait = wait
        try:
            return json.loads(answer)["choices"][0]["message"].get("content") or ""
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise online.Stop(f"{s.key} gave an answer that cannot be read") from None

    def ask(model, messages, wait=None, **options):
        try:
            return newer(model, messages, options)
        except online.Stopped:
            raise
        except online.Stop as first:
            try:
                return older(model, messages, wait, **options)
            except online.Stopped:
                raise
            except online.Stop as second:
                raise type(second)(f"{first}; {second}") from None
    return ask
