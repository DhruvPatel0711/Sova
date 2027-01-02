"""What must be gone from the history file: the values of a task that ended, and a password in a request about files."""
import random
import sqlite3

import pytest

from sova.store import Store
from tests.test_assistant import desk, find, move  # noqa: F401  the whole assistant over a real folder

ASK = ("ask_user", {"file_words": "", "missing": "other", "question": "To what name?"})


def raw(path):
    return b"".join(p.read_bytes() for p in path.parent.glob(path.name + "*"))


# --- a task that ended -------------------------------------------------------

def crowd(path, seed):
    """Many tasks wait while others end. SQLite then moves rows between pages, and copies can stay behind. Returns (store, values of the tasks that ended)."""
    r, s, gone, waiting = random.Random(seed), Store(path), [], []
    s.db.execute("pragma synchronous = off")  # only saves waiting for the disk
    most, few, tasks = r.choice([30, 120, 600, 2500]), r.choice([1, 3, 12]), r.choice([10, 30, 60])
    for t in range(tasks):
        value = lambda: f"Q{t:03}VALUE" + "x" * r.randint(0, most)
        task = s.begin({"v": value()})
        for _ in range(r.randint(0, 3)):
            s.update(task, {"v": [value() for _ in range(r.randint(1, 4))]})
        s.plan(task, [("write_text", {"text": value()}) for _ in range(r.randint(1, few))])
        s.mark(task, 0, "started", "9" * 64); s.mark(task, 0, "failed"); waiting.append((task, f"Q{t:03}VALUE"))
        if r.random() < .5:
            task, name = waiting.pop(r.randrange(len(waiting))); s.forget(task); gone.append(name)
    return s, gone


@pytest.mark.parametrize("seed", ["crowdB8", "crowdA13", "crowdA76"])  # the ones of 491 that left something, before the file was written again
def test_nothing_of_an_ended_task_stays_in_the_file(tmp_path, seed):
    path = tmp_path / "log.db"; s, gone = crowd(path, seed)
    assert [g for g in gone if g.encode() in raw(path)], "this seed no longer shows the problem, so the test proves nothing"
    s.tidy()
    assert not [g for g in gone if g.encode() in raw(path)] and len(s.unfinished()) + len(gone) in (10, 30, 60)
    s.close()


def test_a_busy_file_is_written_again_later(tmp_path):
    path = tmp_path / "log.db"; s, gone = crowd(path, "crowdA13"); s.db.execute("pragma busy_timeout = 50")
    other = sqlite3.connect(path, isolation_level=None); other.execute("begin immediate")  # the window is writing
    s.tidy()  # must not raise: this runs at the end of each request
    other.execute("rollback"); other.close(); s.close()
    s = Store(path); s.close_entries()  # the next start
    assert not [g for g in gone if g.encode() in raw(path)]; s.close()


def test_every_request_with_a_change_ends_with_a_rewrite(desk, monkeypatch):
    done = []; real = Store.clean
    monkeypatch.setattr(Store, "clean", lambda self: (done.append(self.unfinished()), real(self)))
    desk.plan += [move(to="archive"), find("lease")]
    desk.say("move my notes to the archive"); desk.answer(desk.until()["ask"]["id"], "yes"); desk.until(); desk._words.join()
    assert done == [[]]
    desk.say("find the lease"); desk.until(); desk._words.join()
    assert done == [[]]  # nothing was erased, so nothing is written again


# --- a password in a request about files -------------------------------------

def look(desk):
    """Where the password still is: the tables, and whether it is anywhere in the file."""
    desk._words.join(); path = desk.folder.parent / "home" / "log.db"; s = Store(path)
    tables = {t for t in ("entries", "log", "history", "requests", "picks", "tasks", "actions") if "hunter2" in repr(s.db.execute(f"select * from {t}").fetchall())}
    s.close()
    return tables, b"hunter2" in raw(path)


def rename(desk, said, name="hunter2", file="notes"):
    desk.plan.append(move(file, name=name)); desk.say(said)
    desk.answer(desk.until(lambda v: v and "yes" in v.get("ask", {}))["ask"]["id"], "yes"); desk.until(lambda v: v and v.get("gone"))


def test_undo_of_a_private_rename_is_private_too(desk):
    rename(desk, "rename notes to my password hunter2"); assert look(desk) == ({"history"}, True)  # undo needs the name
    desk.say("undo"); desk.answer(desk.until()["ask"]["id"], "yes"); desk.until()
    assert look(desk) == (set(), False) and "notes.txt" in desk.files()


@pytest.mark.parametrize("first,answer", [("rename notes to my password", "hunter2"), ("rename notes", "my password hunter2")])
def test_an_answer_is_private_if_any_part_of_the_request_is(desk, first, answer):
    desk.plan.append(ASK); desk.say(first); desk.until()
    rename(desk, answer)
    assert look(desk) == ({"history"}, True) and "hunter2.txt" in desk.files()


def test_the_next_change_of_a_file_ends_a_private_undo(desk):
    rename(desk, "rename notes to my password hunter2")
    desk.plan.append(find("lease")); desk.say("find the lease"); desk.until(); assert look(desk) == ({"history"}, True)  # nothing was changed
    rename(desk, "rename the lease to contract", "contract", "lease")
    assert look(desk) == (set(), False)
    desk.say("undo"); desk.answer(desk.until()["ask"]["id"], "yes"); desk.until()
    assert "Lease agreement.txt" in desk.files() and "hunter2.txt" in desk.files()


def test_a_change_in_an_app_does_not_end_it(tmp_path):
    s = Store(tmp_path / "log.db"); s.remember(1, {"source": "a", "destination": "hunter2"}, "x")
    s.open_entry(); s.remember(2, {"title": "Notepad"}, ""); assert b"hunter2" in raw(tmp_path / "log.db") and s.last_task()[0] == 2
    s.remember(3, {"source": "b", "destination": "c"}, "x"); s.tidy()
    assert b"hunter2" not in raw(tmp_path / "log.db"); s.close()


def test_the_next_start_ends_a_private_undo_but_not_an_unfinished_task(tmp_path):
    path = tmp_path / "log.db"; s = Store(path)
    s.remember(s.batch(), {"source": "a", "destination": "hunter2"}, "x")
    s.open_entry(); s.remember(s.batch(), {"source": "c", "destination": "ordinary"}, "x"); s.entry = None
    task = s.begin({}); s.plan(task, [("move_file", {"source": "d", "destination": "waiting1"}), ("move_file", {"source": "e", "destination": "f"})])
    s.mark(task, 0, "started", "x"); s.mark(task, 0, "done"); s.close()
    s = Store(path); s.close_entries()
    assert b"hunter2" not in raw(path) and [r[3] for r in s.last_task()[1]] == ["waiting1"] and len(s.unfinished()) == 1
    s.close()


@pytest.mark.parametrize("then", ["start", "change"])
def test_undo_does_not_reach_past_a_forgotten_change_by_itself(desk, then):
    """In Auto mode there is no card, so the older move would go back without a word."""
    rename(desk, "rename the lease to contract", "contract", "lease"); rename(desk, "rename notes to my password hunter2"); desk._words.join()
    desk.session.auto = True
    again = Store(desk.folder.parent / "home" / "log.db"); again.close_entries(); again.close()  # what the next start does
    if then == "change":
        desk.plan.append(move("scan one", to="archive")); desk.say("move scan one to the archive"); desk.until(lambda v: v and v.get("gone"))
        desk.say("undo"); desk.until(lambda v: v and v.get("gone"))  # that one goes back
    desk.say("undo"); ask = desk.until()["ask"]
    assert ask["title"] == "That cannot be undone" and "password" in ask["text"] and "before it" in ask["text"] and "contract.txt" in desk.files()
    desk.say("undo"); desk.until(lambda v: v and v.get("gone")); assert "Lease agreement.txt" in desk.files() and look(desk) == (set(), False)


def test_a_private_task_that_waits_keeps_its_undo(tmp_path):
    s = Store(tmp_path / "log.db"); task = s.begin({}); s.plan(task, [("move_file", {"source": "d", "destination": "waiting1"}), ("move_file", {"source": "e", "destination": "f"})])
    s.mark(task, 0, "started", "x"); s.mark(task, 0, "done"); s.open_entry(); s.remember(s.batch(), {"source": "a", "destination": "b"}, "x")
    assert s.db.execute("select destination from history where entry is null").fetchall() == [("waiting1",)]; s.close()


def test_what_undo_lets_go_is_erased_too(tmp_path):
    s = Store(tmp_path / "log.db"); s.open_entry(); s.remember(1, {"source": "a", "destination": "b"}, "x")
    s.drop([]); assert s.db.execute("pragma user_version").fetchone()[0] == 0
    s.drop([1]); assert s.db.execute("pragma user_version").fetchone()[0] == 1; s.close()


def test_a_forgotten_change_is_forgotten_once(tmp_path):
    s = Store(tmp_path / "log.db"); s.remember(1, {"source": "a", "destination": "hunter2"}, "x"); s.close_entries()
    s.open_entry(); s.remember(2, {"source": "b", "destination": "c"}, "x")
    assert s.db.execute("pragma user_version").fetchone()[0] == 0; s.close()  # or every change would write the whole file again
