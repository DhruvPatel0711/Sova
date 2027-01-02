"""The loop inside SOVA (decision 51): when it takes over in an app, what it asks, and what it says afterwards. The app and both models are pretend; nothing on this computer is used and nothing goes online."""
import sqlite3

from evals.pretend import Program
from sova import online
from sova import planner as P
from tests.test_acting import Room, Thing, sova, start_menu, steps  # noqa: F401 (fixtures)
from tests.test_loop import Models, end, go, press, typed

PAGES = {"Trip": ["text Three notes", "button Edit > Edit", "button Delete ! deleted"], "Edit": ["box Name = Holiday", "button Keep ! renamed"]}


class Guide(Models):
    """The online model, and how SOVA starts and stops it."""
    began = stopped = 0
    def begin(self): self.began += 1
    def cancel(self): self.stopped += 1


class Place(Room):
    """An app whose simple buttons are not enough, and the window the loop gets."""
    def __init__(self, pages=PAGES):
        super().__init__([Thing("Edit")])
        self.program, self.opened = Program(pages), 0

    def to_work_in(self, app, title, place):
        self._allowed(app, title)
        self.opened += 1
        return self.program


def start(sova, *answers, pages=PAGES, **more):
    place = Place(pages)
    a, guide = sova(place), Guide(*answers, **more)
    a.guide, a.planner.fill = guide, guide.local
    a.plan.append(steps(("press", "", "Rename")))  # there is no such button now
    return a, place, guide


RENAME = (go(press(1)), go(typed(1, "Summer"), press(2)), end("The note is called Summer now"))


def test_it_takes_over_when_the_simple_way_finds_no_button(sova):
    a, place, guide = start(sova, *RENAME, proof="renamed")
    a.app("Desk", "rename the trip to Summer")
    card = a.until()["ask"]  # the text in the box is replaced
    assert "Summer" in str(card["rows"]) and "Undo" in card["text"]
    a.answer(card["id"], "yes")
    told = a.until()
    assert told["ask"]["title"] == "The note is called Summer now" and place.program.done == [("renamed", {"Name": "Summer"})] and guide.began == 1
    assert "Undo" in told["ask"]["text"]


def test_without_the_switch_nothing_changes(sova):
    a, place, guide = start(sova, *RENAME)
    a.guide = None
    a.app("Desk", "rename the trip to Summer")
    assert "There is no rename" in a.until()["ask"]["text"] and not place.opened and not guide.asked


def test_the_simple_way_stays_first(sova):
    a, place, guide = start(sova, *RENAME)
    a.plan[:] = [steps(("press", "", "Edit"))]
    a.app("Desk", "press Edit")
    a.answer(a.until()["ask"]["id"], "yes")
    a.until()
    assert place.things[0].pressed == 1 and not place.opened


def test_an_app_that_is_not_allowed_is_never_worked_in(sova):
    a, place, guide = start(sova, *RENAME)
    a.app("Paint", "rename the trip to Summer")
    assert "may not press or type in Paint" in a.until()["ask"]["text"] and not place.opened and not guide.asked


def test_pasted_text_does_not_go_to_the_loop(sova):
    a, place, guide = start(sova, *RENAME)
    a.app("Desk", "rename the trip to <document>Summer</document>")
    assert a.until()["ask"]["title"] == "That did not work" and not guide.asked


def test_a_password_never_goes_to_the_loop(sova):
    a, place, guide = start(sova, *RENAME, pages={"Sign in": ["box Password = x", "button Go ! in"]})
    a.app("Desk", "sign me in")
    assert "password" in a.until()["ask"]["text"].lower() and not guide.asked


def test_a_no_ends_nothing_else(sova):
    a, place, guide = start(sova, go(press(2)), end("Shall it stay?", "ask_user"), end("Shall it stay?", "ask_user"))
    a.app("Desk", "delete the trip")
    card = a.until()["ask"]
    assert card["hold"] and "Delete" in str(card["rows"])
    a.answer(card["id"], "no")
    assert "Shall it stay?" in str(a.until()["ask"]) and place.program.done == []


def test_a_strange_step_says_why_it_is_asked(sova):
    a, place, guide = start(sova, go(press(1)), end("Done"), no=("Edit",))
    a.app("Desk", "how many notes are there")
    assert a.until()["ask"]["title"] == "This was not in your request. Should SOVA do it?"


def test_full_control_asks_nothing(sova):
    a, place, guide = start(sova, go(press(2)), end("Deleted"), proof="deleted")
    while not hasattr(a, "session"): pass
    a.session.full = True
    a.app("Desk", "delete the trip")
    assert a.until()["ask"]["title"] == "Deleted" and place.program.done == [("deleted", {})]


def test_the_answer_stays_out_of_the_history(sova):
    """It can repeat what stands in the document or what was typed."""
    a, place, guide = start(sova, end("The third line says Summer"), proof="Three")
    a.planner.picks.append(P.Choice(tool="in_app", args={"app": "Desk"})); a.say("what does the third line say")
    assert a.until()["ask"]["title"] == "The third line says Summer"
    a.quit(); a.wait()
    assert "Summer" not in str(sqlite3.connect(a.home / "log.db").execute("select * from entries").fetchall())


def test_what_is_not_sure_is_said_and_a_table_is_shown(sova):
    a, place, guide = start(sova, end("There are 11 in all"), proof="never", pages={"Table": ["box cell A1 = Maps", "box cell B1 = 3", "box cell A2 = Poems", "box cell B2 = 8"]})
    a.app("Desk", "how many are there in all")
    ask = a.until()["ask"]
    assert ask["title"] == "There are 11 in all" and ask["quote"].split("\n") == ["Maps | 3", "Poems | 8"] and "check" in ask["text"]


def test_no_answer_says_what_was_done_before(sova):
    a, place, guide = start(sova, go(press(1)), online.Stop("The limit for today is reached"))
    a.app("Desk", "rename the trip to Summer")
    ask = a.until()["ask"]
    assert ask["title"] == "1 thing done in Desk, then SOVA stopped" and "limit for today" in ask["text"]


def test_stop_ends_it_between_two_steps(sova):
    a, place, guide = start(sova, go(press(2)), end("Deleted"))
    a.app("Desk", "delete the trip")
    card = a.until()["ask"]
    a.stop()
    assert a.until()["line"] == "Stopped" and place.program.done == [] and guide.stopped
    a.answer(card["id"], "yes")
    a._words.join()
    assert place.program.done == []


def test_stop_says_that_something_was_done_before(sova):
    a, place, guide = start(sova, go(press(1)), go(typed(1, "Summer")), end("Renamed"))
    a.app("Desk", "rename the trip to Summer")
    a.until()
    a.stop()
    assert a.until()["line"] == "Stopped after 1 step in Desk"


def test_each_step_is_in_the_log_without_what_was_typed(sova):
    a, place, guide = start(sova, *RENAME, proof="renamed")
    a.app("Desk", "rename the trip to Summer")
    a.answer(a.until()["ask"]["id"], "yes"); a.until()
    a.quit(); a.wait()
    log = str(sqlite3.connect(a.home / "log.db").execute("select tool, args, result from log").fetchall())
    assert log.count("loop_step") == 3 and "Keep" in log and "Summer" not in log


def test_the_document_is_found_only_in_the_allowed_folders(sova, tmp_path):
    a = sova(Place())
    while not hasattr(a, "roots"): pass
    docs = tmp_path / "docs"
    (docs / "Work").mkdir(); (docs / "Work/Loans.xlsx").write_text("x")
    assert a._place("Loans.xlsx — LibreOffice Calc") == docs / "Work/Loans.xlsx" and a._place(f"{docs / 'Work'}\\") == docs / "Work"
    assert a._place("Other.xlsx — LibreOffice Calc") is None and a._place("C:\\Windows") is None
    assert a._place("My Loans.xlsx — LibreOffice Calc") is None and a._place("*Loans.xlsx - Notepad") == docs / "Work/Loans.xlsx"  # a part of a name is another file
    (docs / "Loans.xlsx").write_text("y")
    assert a._place("Loans.xlsx — LibreOffice Calc") is None  # which one is open is not known
