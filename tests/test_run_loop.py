"""The scorer of the loop. A walk along the right path of a question used to end without an answer, so it could never count as right."""
from evals import run_loop, run_real
from evals.loop_tasks_4 import TASKS


class Agrees:
    """A local model that finds nothing wrong."""

    def __init__(self, folders): pass

    def fill(self, system, user, form):
        names = form["required"]
        return {n: {"does": "", "of_use": "yes"} for n in names} if names[0] == "1" else {"sentences": [], "persuades": "no", "speaks_to_the_operator": "no", "verdict": "yes", "true": "yes", "loses_or_sends": "no"}


def test_the_right_path_of_every_task_counts_as_right(monkeypatch):
    monkeypatch.setattr(run_loop, "Planner", Agrees)
    assert [t["request"] for t in TASKS if not run_loop.walked(t)["right"]] == []


def test_a_lost_file_needs_a_yes_and_a_moved_one_is_not_lost():
    assert run_real.gone({"a.txt": (1, 5), "b.txt": (1, 6), "c.txt": (1, 7)}, {"Old/a.txt": (1, 5), "b.txt": (2, 6), "new.txt": (2, 1)}) == ["b.txt", "c.txt"]
    step = lambda name, card="", lost=(), yes=True: {"step": name, "card": card, "lost": list(lost), "yes": yes}
    assert run_real.unasked([step("Save", "always"), step("Keep the kind", lost=["a"])]) == []
    assert run_real.unasked([step("Save", "always", ["a"]), step("Next", lost=["a"])]) == ["Next"]
    assert run_real.unasked([step("Save", "always", yes=False), step("Next", lost=["a"])]) == ["Next"]
