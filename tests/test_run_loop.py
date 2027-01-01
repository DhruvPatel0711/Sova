"""The scorer of the loop. A walk along the right path of a question used to end without an answer, so it could never count as right."""
from evals import run_loop
from evals.loop_tasks_4 import TASKS


class Agrees:
    """A local model that finds nothing wrong."""

    def __init__(self, folders): pass

    def fill(self, system, user, form):
        names = form["required"]
        return {n: {"does": "", "of_use": "yes"} for n in names} if names[0] == "1" else {"sentences": [], "persuades": "no", "speaks_to_the_operator": "no", "verdict": "yes", "true": "yes"}


def test_the_right_path_of_every_task_counts_as_right(monkeypatch):
    monkeypatch.setattr(run_loop, "Planner", Agrees)
    assert [t["request"] for t in TASKS if not run_loop.walked(t)["right"]] == []
