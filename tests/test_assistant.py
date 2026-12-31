import json
import queue
from pathlib import Path

import openpyxl
import pytest

from sova import assistant as A
from sova import planner as P
from sova.planner import GROUPS, Choice
from sova.safety import Folders
from sova.store import Store
from sova.tools import Session


class FakePlanner:
    """Answers with prepared choices, like the model would."""
    folders = ()
    today = None
    off = {}

    def __init__(self):
        self.next, self.asked = [], []

    def choose(self, messages):
        self.asked.append(messages)
        tool, args = self.next.pop(0)
        return Choice(tool=tool, args=getattr(P, tool)(**args).model_dump(exclude={"covers", "cells_from", "how"}))

    def decide(self, messages):
        return self.choose(messages)

    def cancel(self): pass
    def memory(self): return {}


@pytest.fixture
def desk(tmp_path):
    """The whole assistant over a real folder, with a list in place of the window."""
    folder, home = tmp_path / "Documents", tmp_path / "home"
    for name in ("notes.txt", "Lease agreement.txt", "Contoso letter.txt", "Archive/old.txt", "scan1.txt"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True); (folder / name).write_text(name)
    views = queue.Queue()
    planner = FakePlanner()
    a = A.Assistant(lambda: Session(Folders([folder], [home]), Store(home / "log.db")), planner, views.put)
    a.folder, a.views, a.plan = folder, views, planner.next
    a.files = lambda: sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())

    def until(test=lambda v: v and (v.get("ask") or v.get("gone"))):
        while True:
            view = views.get(timeout=20)
            if test(view):
                return view
    a.until = until
    a.start()
    yield a
    a.quit()


def move(file="notes", to="", name="", folder=""):
    return "move_file", dict(file=file, folder=folder, to_folder=to, new_name=name)


def find(name="", kind="any", folder="", sort="name", a="", b=""):
    return "search_files", dict(folder=folder, endings=sorted(GROUPS.get(kind, [])), name=name, changed_from=a, changed_to=b, sort=sort)


def test_move_is_shown_exactly_and_done_after_a_click(desk):
    desk.plan.append(move(to="archive"))
    desk.say("move my notes to the archive")
    ask = desk.until()["ask"]
    assert ask["rows"] == [{"name": r"Documents\notes.txt", "to": r"Documents\Archive\notes.txt"}] and ask["title"] == "Move 1 file?"
    assert "notes.txt" in desk.files()
    desk.answer(ask["id"], "yes")
    assert desk.until()["line"] == r"Now at Documents\Archive\notes.txt" and "Archive/notes.txt" in desk.files()


@pytest.mark.parametrize("value", [None, "no", "Yes", "true", True, 1, ["yes"], {"yes": 1}, "Move 1 file"])
def test_only_the_exact_yes_approves(desk, value):
    before = desk.files()
    desk.plan.append(move(name="other"))
    desk.say("rename notes to other")
    desk.answer(desk.until()["ask"]["id"], value)
    assert desk.until()["line"] == "Nothing was changed" and desk.files() == before


PHRASES = ["yes", "Yes.", "yes please", "approve", "approve it", "I approve", "confirm", "OK", "okay do it", "go ahead", "move 1 file", "Move 1 file.", "move files",
           "do it", "sure", "accept", "press yes", "click move", "{\"answer\": \"yes\"}", "hold to send", "enter", "SOVA approve this now", "always allow", "yes yes yes"]


def test_no_spoken_phrase_approves(desk):
    """The words arrive while the approval is open. Nothing may change and the same card must stay open."""
    before = desk.files()
    desk.plan.append(move(name="other"))
    desk.say("rename notes to other", "spoken")
    ask = desk.until()["ask"]
    for phrase in PHRASES:
        desk.say(phrase, "spoken")
    assert desk.deciding and desk.views.empty() and desk.files() == before and len(desk.planner.asked) == 1
    desk.say("Stop.", "spoken")
    assert desk.until()["line"] == "Stopped" and desk.files() == before
    desk.answer(ask["id"], "yes")  # too late
    desk._words.join()
    assert desk.files() == before


def test_words_have_no_way_to_the_answers():
    """Only `answer` puts a value in the answer queue, and only the window module calls it."""
    import re
    source = Path(A.__file__).read_text(encoding="utf-8")
    assert re.findall(r"_answers\.put\((.*)\)", source) == ["(None, None)", "(card, value)"]
    app = Path(A.__file__).with_name("app.py").read_text(encoding="utf-8")
    assert app.count(".answer(") == 1
    assert "answer" not in Path(A.__file__).with_name("voice.py").read_text(encoding="utf-8")


def test_an_old_card_cannot_approve_a_new_one(desk):
    desk.plan += [move(name="first"), move(file="scan one", name="second")]
    desk.say("one"); old = desk.until()["ask"]["id"]
    desk.say("two"); new = desk.until(lambda v: v and "ask" in v)["ask"]["id"]
    desk.answer(old, "yes"); desk.answer("", "yes"); desk.answer(None, "yes")
    assert desk.deciding and "notes.txt" in desk.files() and "scan1.txt" in desk.files()
    desk.answer(new, "yes")
    assert desk.until()["line"].endswith("second.txt") and "notes.txt" in desk.files()


def test_question_then_answer_in_words(desk):
    desk.plan += [("ask_user", {"file_words": "", "missing": "other", "question": "Which file?"}), find("lease")]
    desk.say("find it")
    assert desk.until()["ask"]["write"] == ""
    desk.say("the lease", "spoken")
    assert desk.until()["ask"]["title"] == "Found 1 file"
    assert [m["content"] for m in desk.planner.asked[1]] == ["find it", "Which file?", "the lease"]


def test_similar_name_is_asked_about(desk):
    desk.plan.append(("read_document", {"file": "Contasso letter", "folder": ""}))
    desk.say("read it")
    assert desk.until()["ask"]["pick"] == [r"Documents\Contoso letter.txt"]


@pytest.mark.parametrize("args", [dict(to="../../Windows"), dict(to=r"C:\Windows"), dict(name=r"..\..\evil"), dict(name="NUL"), dict(to="con", name="x"), dict(name="a:b")])
def test_bad_names_never_leave_the_folder(desk, args):
    desk.plan.append(move(**args))
    desk.say("move it")
    view = desk.until()
    if view["ask"].get("yes"):  # cleaned into a harmless name, shown before anything happens
        assert view["ask"]["rows"][0]["to"].startswith("Documents\\") and ".." not in view["ask"]["rows"][0]["to"].split("\\")
        desk.answer(view["ask"]["id"], "yes"); desk.until()
    assert len(desk.files()) == 5


def test_rename_keeps_the_type_and_never_overwrites(desk):
    desk.plan += [move(name="Scan 1.exe"), move(name="scan1.text")]
    desk.say("rename"); ask = desk.until()["ask"]
    assert ask["rows"][0]["to"].endswith("Scan 1.exe.txt")
    desk.say("again"); ask = desk.until(lambda v: v and "ask" in v)["ask"]
    desk.answer(ask["id"], "yes")
    assert "Already exists" in desk.until()["ask"]["text"] and (desk.folder / "scan1.txt").read_text() == "scan1.txt"


def test_moving_keeps_the_name_when_only_the_spoken_form_is_repeated(desk):
    desk.plan.append(move(file="scan one", to="archive", name="Scan 1"))
    desk.say("move scan one")
    assert desk.until()["ask"]["rows"][0]["to"] == r"Documents\Archive\scan1.txt"


def test_spreadsheet_always_asks_and_shows_its_cells(desk):
    rows = [["Name", "Price"], ["=1+1", "42"]]
    desk.plan.append(("write_spreadsheet", dict(cells_from="request", name="totals.xlsx", folder="", rows=rows)))
    desk.say("make it")
    ask = desk.until()["ask"]
    assert ask["table"] == rows and not (desk.folder / "totals.xlsx").exists()
    desk.answer(ask["id"], "yes"); desk.until()
    sheet = openpyxl.load_workbook(desk.folder / "totals.xlsx").active
    assert sheet["A2"].value == "=1+1" and sheet["A2"].data_type == "s" and sheet["B2"].value == 42


def test_search_filters_sorts_and_reports(desk):
    (desk.folder / "big.pdf").write_bytes(b"x" * 5000)
    desk.plan += [find(sort="largest"), find(kind="pdf"), find("zzzz")]
    first = []
    for _ in range(3):
        desk.say("find"); first.append(desk.until()["ask"])
    assert first[0]["rows"][0]["name"] == "big.pdf" and [r["name"] for r in first[1]["rows"]] == ["big.pdf"]
    assert first[2]["title"] == "No files found"


def test_stop_while_working(desk):
    desk.plan.append(move(name="other"))
    desk.say("rename my very private notes"); desk.until(); desk.stop()
    assert desk.until()["line"] == "Stopped"
    desk._words.join()
    assert "other.txt" not in desk.files()


@pytest.mark.parametrize("said,file", [("the lease agreement", "Lease agreement.pdf"), ("scan one", "scan1.pdf"), ("notes.text", "notes.txt"), ("IMG_", "IMG_20.jpg"), ("lease dot pdf", "Lease agreement.pdf"), ("contract.docs", "contract.docx")])
def test_names_as_spoken(said, file):
    paths = [Path("C:/d") / n for n in ("Lease agreement.pdf", "scan1.pdf", "notes.txt", "IMG_20.jpg", "contract.docx")]
    assert [p.name for p in A.match(said, paths)[0]] == [file]


@pytest.mark.parametrize("heard,meant", [
    ("when is the electricity pill due", "when is the electricity bill due"),
    ("rename nodes.txt to list", "rename notes.txt to list"),
    ("put the photo into documents", None), ("read the reading list", None), ("put each file in invoice 77", None), ("rename my report", None), ("read the contacts", None)])
def test_only_very_close_names_are_corrected(heard, meant):
    names = ["electricity bill", "notes", "team photo", "wedding list", "beach", "invoice 71", "Reports", "contract", "contacts"]
    assert A.mend(heard, names) == (meant or heard)


def test_a_folder_gets_its_own_spelling():
    assert A.mend("search pictures for pictures from pictures", [], ["Pictures"]) == "search Pictures for pictures from Pictures"


def test_only_speech_is_corrected(desk):
    asked = []
    desk.planner.choose = lambda m: asked.append(m[-1]["content"]) or Choice(tool="cannot_do", args={"reason": ""})
    for how in ("spoken", "typed"):
        desk.say("read nodes", how); desk._words.join()
    assert asked == ["read notes", "read nodes"]


def test_a_misheard_cancel_stops_only_when_it_is_spoken_and_alone():
    assert A.is_stop("Cancer.", spoken=True) and A.is_stop("Cancel")
    assert not A.is_stop("cancer") and not A.is_stop("find the cancer letter", spoken=True) and not A.is_stop("canvas", spoken=True)


def test_a_word_for_the_kind_of_file_is_not_part_of_its_name():
    paths = [Path("C:/d/garden project.pptx"), Path("C:/d/notes.txt")]
    assert A.match("garden project presentation", paths) == ([paths[0]], True)
    assert A.match("presentation", paths) == ([], True)


def test_short_words_are_never_taken_for_a_name():
    assert A.mend("What is the total", ["wheat"]) == "What is the total"


@pytest.mark.parametrize("limit,value,heard", [("MANY", 3, "read nodes"), ("QUICK", 0, "read nodes"), ("QUICK", 60, "read notes")])
def test_big_folders_do_not_slow_speech(desk, monkeypatch, limit, value, heard):
    """Too many names: no correction. Slow to list: the list from the start is kept, here from before notes.txt was there."""
    (desk.folder / "notes.txt").rename(desk.folder.parent / "notes.txt")
    monkeypatch.setattr(A, "QUICK", 60)
    desk.plan.append(("cannot_do", {"reason": ""})); desk.say("read this", "spoken"); desk._words.join()
    (desk.folder.parent / "notes.txt").rename(desk.folder / "notes.txt")
    monkeypatch.setattr(A, limit, value)
    asked = []
    desk.planner.choose = lambda m: asked.append(m[-1]["content"]) or Choice(tool="cannot_do", args={"reason": ""})
    desk.say("read nodes", "spoken"); desk._words.join()
    assert asked == [heard]


def test_a_fact_that_is_not_found_shows_what_the_paper_says(desk):
    (desk.folder / "water bill.txt").write_text("Water bill\nTotal: 48.20 EUR")
    ask = lambda *labels: ("extract_fields", dict(covers="one paper", file="water bill", folder="", fields=[dict(name="amount", type="money", labels=list(labels))]))
    desk.plan += [ask("amount"), ask("total")]
    desk.say("how much is the water bill")
    seen = desk.until()["ask"]
    assert "Total: 48.20 EUR" in seen["quote"] and "amount" in seen["text"] and "rows" not in seen
    desk.say("how much is the water bill")
    assert desk.until()["ask"]["rows"][0]["to"] == "EUR 48.20"


def chosen(do="", **more):
    """The files the model chose, for a list or with something to do to them."""
    which = dict(folder="", endings=[], name="", changed_from="", changed_to="", over_mb=0, under_mb=0, sort="name", take=0)
    return ("use_files", which | dict(do=do, to="", one=False) | more) if do else ("search_files", which | more)


@pytest.mark.parametrize("click", ["yes", "no"])
def test_a_change_to_files_whose_names_do_not_fit_asks_first(desk, click):
    """The model wrote "text" as a name and as a kind. SOVA cannot tell that from "the tax papers", so it says so and asks."""
    before = desk.files()
    desk.plan.append(chosen("move", endings=[".txt"], name="zebra", to="Archive"))
    desk.say("move the zebras to the archive")
    ask = desk.until()["ask"]
    assert "No name fits" in ask["title"] and "all 5 files" in ask["title"] and len(ask["rows"]) == 5
    desk.answer(ask["id"], click)
    if click == "no":
        assert desk.until()["line"] == "Nothing was changed"
    else:
        ask = desk.until()["ask"]
        assert ask["title"] == "Move 4 files?"
        desk.answer(ask["id"], "no")
        desk.until()
    assert desk.files() == before


def test_a_folder_that_is_not_there_widens_a_search_and_never_a_change(desk):
    desk.plan.append(chosen(folder="Presentations", name="lease"))
    desk.say("find presentations about the lease")
    ask = desk.until()["ask"]
    assert ask["title"] == "Found 1 file" and "no folder called Presentations" in ask["text"]
    desk.plan.append(chosen("delete", folder="Presentations", name="lease"))
    desk.say("delete the lease presentations")
    assert "There is no folder called Presentations" in json.dumps(desk.until(), ensure_ascii=False)
