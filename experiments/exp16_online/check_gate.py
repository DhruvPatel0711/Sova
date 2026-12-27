"""python -m pytest -q experiments/exp16_online/check_gate.py    No network: every call here is a fake."""
import json

import pytest

from experiments.exp16_online import gate as G

MODEL, SAY = "openai/gpt-oss-120b", [{"role": "user", "content": "hello"}]


class Net:
    def __init__(self, tmp_path, *replies):
        self.now, self.sent, self.replies, self.path = 1000.0, [], list(replies), tmp_path / "calls.db"

    def open(self):
        def send(provider, body):
            self.sent.append(body)
            r = self.replies.pop(0) if self.replies else 200
            if isinstance(r, Exception): raise r
            status, headers = r if isinstance(r, tuple) else (r, {})
            return status, headers, json.dumps({"choices": [{"message": {"content": "hi"}}], "usage": {"total_tokens": 100}})
        return G.Gate(self.path, send, lambda: self.now, lambda s: setattr(self, "now", self.now + s))


def ask(gate, n, model=MODEL):
    return gate.ask(model, [{"role": "user", "content": f"hello {n}"}])


def test_the_same_question_is_sent_once_also_after_a_restart(tmp_path):
    net = Net(tmp_path)
    assert [net.open().ask(MODEL, SAY) for _ in range(3)] == ["hi"] * 3 and len(net.sent) == 1


def test_only_free_models(tmp_path):
    net = Net(tmp_path)
    with pytest.raises(G.Stop): net.open().ask("gemini-4-carbon", SAY)
    assert net.sent == []


def test_a_task_has_a_limit(tmp_path):
    net = Net(tmp_path); gate = net.open()
    for n in range(G.TASK): ask(gate, n)
    with pytest.raises(G.Stop): ask(gate, "more")
    assert len(net.sent) == G.TASK
    gate.new_task(); ask(gate, "more")


def test_the_day_is_counted_across_restarts(tmp_path):
    net = Net(tmp_path); day = G.MODELS[MODEL][2]
    for n in range(day): ask(net.open(), n)
    with pytest.raises(G.Stop, match="today"): ask(net.open(), "more")
    net.now += 86401; ask(net.open(), "more")
    assert len(net.sent) == day + 1


def test_a_full_minute_waits(tmp_path):
    net = Net(tmp_path); gate = net.open(); begin = net.now
    for n in range(G.MODELS[MODEL][1] + 1): ask(gate, n)
    assert net.now - begin >= 60


def test_a_question_that_cannot_fit_is_not_sent(tmp_path):
    net = Net(tmp_path)
    with pytest.raises(G.Stop): net.open().ask(MODEL, [{"role": "user", "content": "x" * 20000}])
    assert net.sent == []


def test_too_many_requests_is_tried_once_more_then_stops(tmp_path):
    net = Net(tmp_path, (429, {"retry-after": "5"})); assert ask(net.open(), 1) == "hi" and len(net.sent) == 2
    net = Net(tmp_path / "..", *[(429, {"retry-after": "5"})] * 9); net.path = tmp_path / "b.db"
    for _ in range(3):
        with pytest.raises(G.Stop): ask(net.open(), 1)
    assert len(net.sent) == 2
    net = Net(tmp_path, (429, {})); net.path = tmp_path / "c.db"
    with pytest.raises(G.Stop): ask(net.open(), 1)
    assert len(net.sent) == 1


@pytest.mark.parametrize("error", [400, 401, 500, OSError("secret-key")])
def test_an_error_is_never_sent_again(tmp_path, error):
    net = Net(tmp_path, error)
    with pytest.raises(G.Stop) as e: ask(net.open(), 1)
    assert len(net.sent) == 1 and "secret" not in str(e.value) and net.open().used(MODEL, 60)[0] == 1


def test_a_crash_while_sending_still_counts(tmp_path):
    net = Net(tmp_path, RuntimeError())
    with pytest.raises(RuntimeError): ask(net.open(), 1)
    assert net.open().used(MODEL, 60)[0] == 1


@pytest.mark.parametrize("error", [503, OSError()])
def test_a_provider_that_is_down_gets_no_new_questions(tmp_path, error):
    net = Net(tmp_path, *[error] * 9)
    for n in range(5):
        with pytest.raises(G.Stop): ask(net.open(), n)
    assert len(net.sent) == G.FAILS
    net.now += G.DOWN + 1; net.replies = []
    assert ask(net.open(), "later") == "hi"
