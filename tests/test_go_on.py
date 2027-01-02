"""The start of the run in real programs: when it may not begin. Nothing is started and nothing goes online."""
from evals import go_on

LIMITS = (4, 60, 40_000, 200_000)


def test_the_calls_of_a_task_that_was_cut_off_count():
    assert go_on.spent([{"calls": ["a"] * 27}], "PAUSE ... Its 0 calls count\nPAUSE ... Its 3 calls count") == go_on.BEFORE + 30


def test_only_keys_that_can_answer_count_as_free():
    now = 1_800_000_000
    fresh, half = ([], 0), ([(now - 100, 1000)] * 20, 0)
    assert go_on.room([fresh, half], LIMITS, now) == (100, 380_000)
    assert go_on.room([half, ([], now + 60)], LIMITS, now) == (40, 180_000)  # a paused one
    assert go_on.room([half, ([(now - 100, 200_001)], 0)], LIMITS, now) == (40, 180_000)  # no tokens left, though calls are
    assert go_on.room([half, ([(now - 100, 10)] * 60, 0)], LIMITS, now) == (40, 180_000)


def test_changed_code_is_noticed(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(go_on, "SEAL", tmp_path / "seal")
    go_on.SEAL.write_text(go_on.seal().replace("sova/loop.py", "sova/other.py"), encoding="utf-8")
    assert "The code is not the frozen one" in go_on.problems()[0]


def test_nothing_starts_when_something_is_in_the_way(monkeypatch):
    monkeypatch.setattr(go_on, "problems", lambda: (["Wait"], 0))
    monkeypatch.setattr(go_on.subprocess, "run", lambda *a, **k: 1 / 0)
    assert go_on.main(False) == 1
