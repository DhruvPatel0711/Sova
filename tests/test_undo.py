"""Undo puts the files of the last task back. It never touches a file that changed, and a crash cannot make it lose track."""
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pytest

from sova import assistant as A
from sova.safety import Folders
from sova.store import KEEP, Store
from sova.tools import Session
from tests.kill_child import POINTS
from tests.test_assistant import desk, find, move  # noqa: F401 (desk is a fixture)
from tests.test_resume import fill, life
from tests.test_steps import find as find_step, go

BIN = {"do": "move_files", "to_folder": "Bin", "folder_per": ""}


def say(desk, text, how="typed"):
    desk.say(text, how)
    return desk.until()


def yes(desk, view):
    desk.answer(view["ask"]["id"], "yes")
    return desk.until()


def test_one_move_goes_back(desk):
    before = desk.files()
    desk.plan.append(move(to="archive", name="plan"))
    done = yes(desk, say(desk, "move my notes"))
    assert done["undo"] is True and "Archive/plan.txt" in desk.files()
    view = say(desk, "Undo")
    assert view["ask"]["title"] == "Put 1 file back?" and view["ask"]["rows"] == [{"name": r"Documents\Archive\plan.txt", "to": r"Documents\notes.txt"}]
    assert desk.files() != before  # nothing moves before the click
    end = yes(desk, view)
    assert end["line"] == r"Now at Documents\notes.txt" and end["undo"] is False and desk.files() == before
    assert say(desk, "undo")["ask"]["title"] == "Nothing to undo"


def test_saying_no_keeps_the_undo(desk):
    desk.plan.append(move(to="archive")); yes(desk, say(desk, "move my notes"))
    after = desk.files()
    view = say(desk, "undo that")
    desk.answer(view["ask"]["id"], None)
    assert desk.until()["line"] == "Nothing was changed" and desk.files() == after
    assert say(desk, "put it back")["ask"]["title"] == "Put 1 file back?"


def test_voice_can_ask_for_undo_but_not_approve_it(desk):
    desk.plan.append(move(to="archive")); yes(desk, say(desk, "move my notes"))
    after = desk.files()
    view = say(desk, "Undo that.", "spoken")
    assert view["ask"]["title"] == "Put 1 file back?"
    for words in ("yes", "undo", "put 1 file back"):
        desk.say(words, "spoken")
    assert desk.deciding and desk.files() == after


def test_each_undo_goes_one_task_further_back(desk):
    before = desk.files()
    for to, name in (("archive", ""), ("", "first"), ("", "second")):
        desk.plan.append(move("notes" if to else "first" if name == "second" else "notes", to, name)); yes(desk, say(desk, "x"))
    for _ in range(3):
        yes(desk, say(desk, "undo"))
    assert desk.files() == before


def entry_of(desk, said):
    if desk._thread.is_alive():
        desk._words.join()
    s = Store(desk.folder.parent / "home" / "log.db"); hit = next(e for e in s.entries()[1] if e["said"] == said); s.close()
    return hit


def test_the_window_can_put_back_a_task_that_is_not_the_last(desk):
    desk.plan += [move(to="archive"), move("lease", "archive")]
    yes(desk, say(desk, "move my notes")); yes(desk, say(desk, "move the lease"))
    old = entry_of(desk, "move my notes")
    desk.put_back(old["id"])
    view = desk.until()
    assert view["ask"]["rows"] == [{"name": r"Documents\Archive\notes.txt", "to": r"Documents\notes.txt"}] and "Archive/notes.txt" in desk.files()
    yes(desk, view)
    assert "notes.txt" in desk.files() and "Archive/Lease agreement.txt" in desk.files()
    assert not entry_of(desk, "move my notes")["undo"] and entry_of(desk, "move the lease")["undo"]
    assert entry_of(desk, "")["did"].startswith("Now at")  # shown by how it ended. Without words it cannot be asked again
    desk.put_back(old["id"])
    assert desk.until()["ask"]["title"] == "Nothing to undo"  # and not the task after it
    assert say(desk, "undo")["ask"]["rows"][0]["to"] == r"Documents\Lease agreement.txt"


def test_a_put_back_that_was_cut_off_goes_on_with_the_same_task(desk):
    desk.plan += [move(to="archive"), move("lease", "archive")]
    yes(desk, say(desk, "move my notes")); yes(desk, say(desk, "move the lease"))
    old = entry_of(desk, "move my notes")
    s = Store(desk.folder.parent / "home" / "log.db"); batch, rows = s.last_task(old["id"])
    task = s.begin({"undo": batch}); s.plan(task, [("move_file", {"source": rows[0][3], "destination": rows[0][2]})]); s.close()
    desk.quit(); desk._thread.join(20)
    again = A.Assistant(lambda: Session(Folders([desk.folder], [desk.folder.parent / "home"]), Store(desk.folder.parent / "home" / "log.db")), desk.planner, desk.views.put)
    again.start()
    card = desk.until()
    assert card["ask"]["title"] == "Finish what was interrupted?"
    again.answer(card["ask"]["id"], "yes"); desk.until()
    again.quit(); again._thread.join(20)
    assert "notes.txt" in desk.files() and "Archive/Lease agreement.txt" in desk.files()
    assert not entry_of(desk, "move my notes")["undo"] and entry_of(desk, "move the lease")["undo"]


def test_putting_back_does_not_disturb_an_open_card(desk):
    desk.plan += [move(to="archive"), move("lease", "archive")]
    yes(desk, say(desk, "move my notes")); old = entry_of(desk, "move my notes")
    card = say(desk, "move the lease")
    desk.put_back(old["id"])
    assert yes(desk, card)["line"].endswith("Lease agreement.txt") and desk._words.empty()


def test_changed_missing_and_blocked_files_are_left_alone(desk):
    yes(desk, go(desk, find_step(kind="text"), BIN))
    (desk.folder / "Bin" / "notes.txt").write_text("edited since")
    (desk.folder / "Bin" / "old.txt").unlink()
    (desk.folder / "scan1.txt").write_text("a new file in the old place")
    view = say(desk, "undo")
    assert view["ask"]["title"] == "Put 2 files back?" and "3 files left alone" in view["ask"]["text"]
    assert {r["name"].split("\\")[-1]: r["note"] for r in view["ask"]["rows"] if "note" in r} == {
        "notes.txt": "Left alone: it was changed since then", "old.txt": "Left alone: it is not there any more", "scan1.txt": "Left alone: its old place is taken"}
    assert yes(desk, view)["ask"]["title"] == "2 files put back"
    assert (desk.folder / "Bin" / "notes.txt").read_text() == "edited since" and (desk.folder / "scan1.txt").read_text() == "a new file in the old place"
    assert say(desk, "undo")["ask"]["title"] == "Nothing to undo"


def test_a_locked_file_can_be_undone_later(desk, monkeypatch):
    before = desk.files()
    desk.plan.append(move(to="archive")); yes(desk, say(desk, "move my notes"))
    real = desk.session.proof
    monkeypatch.setattr(desk.session, "proof", lambda *a, **k: (_ for _ in ()).throw(A.ToolError("open in another app")))
    assert say(desk, "undo")["ask"]["rows"][0]["note"] == A.LOCKED
    monkeypatch.setattr(desk.session, "proof", real)
    yes(desk, say(desk, "undo"))
    assert desk.files() == before


def test_a_new_spreadsheet_stays_and_is_named(desk):
    desk.plan.append(("write_spreadsheet", dict(cells_from="request", name="scores", folder="", rows=[["a"], ["1"]])))
    assert yes(desk, say(desk, "make it"))["undo"] is False
    view = say(desk, "undo")
    assert view["ask"]["title"] == "Nothing could be put back" and "it made stays" in view["ask"]["text"] and "scores.xlsx" in desk.files()
    assert say(desk, "undo")["ask"]["title"] == "Nothing to undo"


def test_files_that_swapped_names_go_back(desk):
    """The later move used the place that the earlier one had left."""
    store = Store(desk.folder.parent / "home" / "log.db")
    a, b, c = (desk.folder / n for n in ("notes.txt", "aside.txt", "scan1.txt"))
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    one, two = sha(a), sha(c)
    a.rename(b); c.rename(a)
    store.open_entry(); n = store.batch(); store.remember(n, {"source": str(a), "destination": str(b)}, one); store.remember(n, {"source": str(c), "destination": str(a)}, two); store.close()
    yes(desk, say(desk, "undo"))
    assert sha(a) == one and sha(c) == two and not b.exists()


def test_stopping_an_undo_leaves_the_rest_for_the_next(desk, monkeypatch):
    before = desk.files()
    yes(desk, go(desk, find_step(kind="text"), BIN))
    view, call, count = say(desk, "undo"), desk.session.call, []

    def slow(name, *a, **k):
        out = call(name, *a, **k)
        count.append(name)
        if count.count("move_file") == 2:
            desk.stop()
        return out
    monkeypatch.setattr(desk.session, "call", slow)
    assert yes(desk, view)["line"] == "Stopped after 2 of 5"
    monkeypatch.setattr(desk.session, "call", call)
    view = say(desk, "undo")
    assert view["ask"]["title"] == "Put 3 files back?"
    yes(desk, view)
    assert desk.files() == before


@pytest.mark.parametrize("text, is_undo", [("undo", 1), ("Undo.", 1), ("please undo that", 1), ("undo the last move", 1), ("put them back please", 1), ("Move it back.", 1),
                                           ("move the notes back to archive", 0), ("find the undo notes", 0), ("put it back in Documents", 0), ("undone tasks", 0)])
def test_which_words_mean_undo(text, is_undo):
    assert bool(A.UNDO.fullmatch(text)) == bool(is_undo)


def test_undo_and_more_is_not_half_done(desk):
    desk.plan.append(move(to="archive")); yes(desk, say(desk, "move my notes"))
    after = desk.files()
    assert "one task at a time" in say(desk, "undo that and rename the lease")["ask"]["text"] and desk.files() == after


def test_only_the_last_tasks_are_kept(tmp_path):
    store = Store(tmp_path / "log.db")
    store.open_entry()
    for i in range(KEEP + 5):
        store.remember(store.batch(), {"source": f"a{i}", "destination": f"b{i}"}, "x")
    assert store.db.execute("select count(*), min(source) from history").fetchone() == (KEEP, "a10") and store.last_task()[1][0][2] == f"a{KEEP + 4}"
    store.close()


# --- crashes ---------------------------------------------------------------

DEATHS = ["first rename next", "first renamed", "middle rename next", "middle renamed", "before the record", "after the record", "changes saved", "changing again"]


def killed(box, point):
    """Sort, undo until it is killed, then start again and finish."""
    fill(box)
    start = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (box / "docs").iterdir()}
    codes, outs = [], []
    for p, words in (("", "sort my invoices"), (point, "undo"), ("", "undo")):
        child = life(box, p, "", words)
        out, err = child.communicate(timeout=90)
        codes.append(child.returncode); outs.append(out + err)
    return start, codes, outs


@pytest.fixture(scope="module")
def deaths(tmp_path_factory):
    where = {p: tmp_path_factory.mktemp("undo") for p in DEATHS}
    with ThreadPoolExecutor(4) as pool:
        jobs = {p: pool.submit(killed, box, p) for p, box in where.items()}
        return {p: (where[p], j.result()) for p, j in jobs.items()}


@pytest.mark.parametrize("point", DEATHS)
def test_an_undo_that_was_killed_is_finished(deaths, point):
    assert point in POINTS
    box, (start, codes, outs) = deaths[point]
    assert codes == [0, 9, 0], outs
    first = json.loads(outs[2].splitlines()[0])
    assert first["card"] == "Finish what was interrupted?", outs[2]
    docs = box / "docs"
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in docs.iterdir() if p.is_file()} == start
    effects = Counter(json.loads(line)[0] for line in (box / "effects").read_text(encoding="utf-8").splitlines())
    assert {n: c for n, c in effects.items() if n.startswith("doc")} == {n: 2 for n in list(effects) if n.startswith("doc")} and len(effects) == 8  # once there, once back
    store = Store(box / "home" / "log.db")
    assert store.unfinished() == [] and all(not r[2] for r in store.last_task()[1])  # at most the spreadsheet, which stays
    store.close()


def test_a_sort_from_the_terminal_can_be_undone(tmp_path):
    from sova.safety import Folders
    from sova.tasks import run_all
    from sova.tools import Session
    folder = tmp_path / "docs"; folder.mkdir(); (folder / "a.txt").write_text("x")
    store = Store(tmp_path / "home" / "log.db")
    move_a = {"source": str(folder / "a.txt"), "destination": str(folder / "b" / "a.txt")}
    assert run_all(Session(Folders([folder]), store), [("move_file", move_a)], lambda _: True) == []
    assert [r[2:4] for r in store.last_task()[1]] == [(move_a["source"], move_a["destination"])]
    store.close()
