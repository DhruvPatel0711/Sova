"""python -m pytest -q experiments/exp16_online/check_requests.py    No model: a right plan, written by hand, must pass SOVA's checks and be scored as right."""
from datetime import date

import pytest

from evals.plans import TODAY
from evals.run_plans import wrong
from experiments.exp16_online import compare
from experiments.exp16_online.requests import NEW
from sova import planner as P
from sova.steps import period

G, DAY = P._group, date.fromisoformat(TODAY)
K = lambda fact, test, value: dict(fact=fact, test=test, value=value)
PHOTOS, SLIDES = [".jpg", ".png"], [".pptx", ".ppt"]
PLANS = [
    [G(about="plumbing bills", keep=[K("date", "date_in", "August")], look_up=["address", "total"], sheet="yes", sheet_name="repairs")],
    [G(a_kind="music", a_kind_endings=[".mp3", ".flac"], in_folder="Downloads", one_folder_per="album")],
    [G(about="travel insurance policies", keep=[K("end date", "date_before", "April 2027")], look_up=["insurer", "policy number"])],
    [G(a_kind="presentation", a_kind_endings=SLIDES, in_folder="Reports", goes_to="Projects", pick="largest", take=1)],
    [G(about="boarding passes", new_name="<airline> <destination>")],
    [G(about="guest list", new_name="wedding guests"), G(about="seating chart", goes_to="Documents")],
    [G(about="prescriptions", keep=[K("clinic", "text_has", "Linden Clinic")], look_up=["patient", "medicine", "dose"], sheet="yes")],
    [G(about="parking fines", keep=[K("amount", "amount_under", "40 euros")], look_up=["street", "date"])],
    [G(a_kind="text files", a_kind_endings=[".txt"], in_folder="Projects", goes_to="Drafts", saved="this month")],
    [G(about="school letters", goes_to="Documents", one_folder_per="teacher")],
    [G(about="leasing contracts", look_up=["car", "monthly rate", "end date"], sheet="yes", sheet_name="overview", sheet_sort="end date")],
    [G(about="orders", keep=[K("vendor", "text_has", "Globex"), K("total", "amount_over", "300")], goes_to="Big orders")],
    [G(a_kind="PDFs", a_kind_endings=[".pdf"], in_folder="Projects", goes_to="Reports"), G(a_kind="photos", a_kind_endings=PHOTOS, in_folder="Documents", goes_to="Pictures")],
    [G(a_kind="pictures", a_kind_endings=PHOTOS, in_folder="Projects", new_name="garden <number>", pick="newest")],
    [G(about="booking confirmations", keep=[K("date", "date_in", "March")], look_up=["hotel", "city"], goes_to="Spring trip")],
    [G(about="meeting protocol", in_folder="Reports", new_name="<date> <old>")],
    [G(about="job offers", keep=[K("city", "text_has", "Vienna")], look_up=["employer", "salary"])],
]


@pytest.mark.parametrize("n", range(len(PLANS)))
def test_a_right_plan_is_scored_as_right(n):
    text, want = NEW[n]
    steps = P._whole(P.Plan(because="", cannot="", parts=PLANS[n]).parts, text, P._key(text))
    assert isinstance(steps, list), steps
    assert wrong(steps, want, lambda t: period(t, DAY)) is None


def test_the_set_is_new_and_whole():
    from evals import plans as D
    old = {t.casefold() for s in (D.PLANS, D.TUNE, D.FRESH, D.FRESH2) for t, _ in s} | {t.casefold() for t, _ in P.EXAMPLES}
    assert len(NEW) == 20 and all(isinstance(w, str) for _, w in NEW[len(PLANS):]) and not old & {t.casefold() for t, _ in NEW}


def test_the_form_follows_groqs_rules():
    def look(s):
        if isinstance(s, dict):
            assert not {"pattern", "const", "maxLength", "minItems", "maxItems", "$ref"} & set(s)
            if s.get("type") == "object":
                assert s["additionalProperties"] is False and s["required"] == list(s["properties"])
            for v in s.values(): look(v)
        elif isinstance(s, list):
            for v in s: look(v)
    look(compare.FORM["json_schema"]["schema"])
