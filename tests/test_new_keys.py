"""The saved keys in the run with real programs. The provider is a fake, nothing goes online."""
import json

import pytest

from evals import new_keys
from sova import keys, online
from sova.loop import MODELS


def test_each_model_gets_its_own_new_key_the_same_question_and_its_own_count(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(keys, "get", lambda name: keys.Saved(name, new_keys.service(model).address, "secret of " + name))
    gate = online.Gate(tmp_path / "counts.db")
    gate.post = lambda address, key, path, headers, body: sent.append((address + path, key, json.loads(body))) or (200, {}, b'{"choices": [{"message": {"content": "yes"}}], "usage": {"total_tokens": 7}}')
    for model, options in MODELS:
        assert new_keys.asker(gate)(model, [{"role": "user", "content": "x"}], wait=3, **options) == "yes"
    assert [s[:2] for s in sent] == [("https://api.groq.com/openai/v1/chat/completions", "secret of Groq 2"), ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "secret of Google Gemini 2")]
    assert [s[2]["model"] for s in sent] == [m for m, _ in MODELS] and sent[0][2]["reasoning_effort"] == "medium"
    assert gate.used("Groq 2 | ", 60) == (1, 7) and gate.used(MODELS[0][0], 60) == (0, 0)


def test_a_refused_key_is_an_error_the_loop_knows(tmp_path, monkeypatch):
    monkeypatch.setattr(keys, "get", lambda name: keys.Saved(name, new_keys.service(model).address, "secret"))
    gate, model = online.Gate(tmp_path / "counts.db"), MODELS[0][0]
    gate.post = lambda *a: (400, {}, b"{}")
    with pytest.raises(online.Stop, match="Groq 2 refused the request"):
        new_keys.asker(gate)(model, [])
