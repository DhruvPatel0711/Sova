"""The start of the paused run: when it may not begin. Nothing is started and nothing goes online."""
from evals import go_on

LIMITS = (4, 60, 40_000, 200_000)


def test_the_calls_of_a_task_that_was_cut_off_count():
    assert go_on.spent([{"calls": ["a"] * 27}], "PAUSE ... Its 0 calls count\nPAUSE ... Its 3 calls count") == go_on.BEFORE + 30


def test_a_model_is_free_only_with_calls_left_and_no_pause():
    now = 1_800_000_000
    assert go_on.free("m", [(now - 100, 10)] * 20, LIMITS, 0, now) == ""
    assert "paused" in go_on.free("m", [], LIMITS, now + 60, now)
    assert "0 tokens left" in go_on.free("m", [(now - 100, 200_001)], LIMITS, 0, now)
    assert "0 calls left" in go_on.free("m", [(now - 100, 10)] * 60, LIMITS, 0, now)


def test_nothing_starts_when_something_is_in_the_way(monkeypatch):
    monkeypatch.setattr(go_on, "problems", lambda: (["Wait"], 0))
    monkeypatch.setattr(go_on.subprocess, "run", lambda *a, **k: 1 / 0)
    assert go_on.main(False) == 1
