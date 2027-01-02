"""The keys in the run with real programs. The providers are fakes, nothing goes online."""
import json

import pytest

from evals import new_keys
from sova import keys, online
from sova.loop import MODELS

ANSWER = '{"choices": [{"message": {"content": "yes"}}], "usage": {"total_tokens": 7}}'


@pytest.fixture
def gate(tmp_path, monkeypatch):
    own = [keys.Saved(new_keys.NAMES[online.MODELS[m][0]], new_keys.service(m).address, "secret of " + new_keys.NAMES[online.MODELS[m][0]]) for m, _ in MODELS]
    monkeypatch.setattr(keys, "saved", lambda: own)
    monkeypatch.setattr(keys, "get", keys.get)  # asker() replaces both, and this puts them back
    g = online.Gate(tmp_path / "counts.db", send=lambda provider, body: g.older.append(body["model"]) or (200, {}, ANSWER))
    g.older, g.newer = [], []
    g.post = lambda address, key, path, headers, body: g.newer.append((address + path, key, json.loads(body))) or (200, {}, ANSWER.encode())
    return g


def test_each_model_gets_its_own_new_key_the_same_question_and_its_own_count(gate):
    ask = new_keys.asker(gate)
    for model, options in MODELS:
        assert ask(model, [{"role": "user", "content": "x"}], wait=3, **options) == "yes"
    assert [s[:2] for s in gate.newer] == [("https://api.groq.com/openai/v1/chat/completions", "secret of Groq 2"), ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "secret of Google Gemini 2")]
    assert [s[2]["model"] for s in gate.newer] == [m for m, _ in MODELS] and gate.newer[0][2]["reasoning_effort"] == "medium" and gate.older == []
    assert gate.used("Groq 2 | ", 60) == (1, 7) and gate.used(MODELS[0][0], 60) == (0, 0) and gate.wait == online.WAIT


def test_the_older_key_takes_over_when_the_new_one_is_refused(gate):
    gate.post = lambda *a: (400, {}, b"{}")
    assert new_keys.asker(gate)(MODELS[0][0], []) == "yes" and gate.older == [MODELS[0][0]] and keys.saved() == []


def test_when_both_keys_fail_the_error_names_both_reasons(gate):
    gate.post = gate.send = lambda *a: (429, {}, b"{}")
    with pytest.raises(online.Stop, match="Groq 2 said: too many requests; groq said: too many requests"):
        new_keys.asker(gate)(MODELS[0][0], [])


def test_a_stop_by_the_user_is_not_answered_by_the_other_key(gate):
    ask = new_keys.asker(gate)
    gate.cancel()
    with pytest.raises(online.Stopped):
        ask(MODELS[0][0], [])
    assert gate.older == []
