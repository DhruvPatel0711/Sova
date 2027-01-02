"""The parts of sova/real_window.py that need no real program. The rest is tried on the hidden desktop by `python -m evals.run_real paths`."""
import os
from types import SimpleNamespace

import pytest
import win32con
import win32gui

from sova import real_window
from sova.loop import Part, Step, Unreadable
from sova.real_window import Folder, Found, RealWindow, apart, cell, entries, missing, tidy


def test_two_parts_with_one_name_can_be_told_apart():
    assert apart(["Close", "Save", "Close", "Close"]) == ["Close", "Save", "Close (number 2)", "Close (number 3)"]
    assert apart(["Close", "Close (number 2)", "Close"]) == ["Close", "Close (number 2)", "Close (number 3)"]


def test_cells_have_the_names_the_user_sees():
    assert [cell(*x) for x in ((1, 1), (3, 2), (10, 26), (2, 27))] == ["A1", "B3", "Z10", "AA2"]


def test_a_name_has_no_shortcut_mark_or_hidden_sign():
    assert tidy("&Save As...\tCtrl+S") == "Save As..." and tidy("\u200e01 \u200eJanuary\r\n2027") == "01 January 2027" and tidy("Salt && pepper") == "Salt & pepper"


def test_the_folder_says_what_the_program_wrote(tmp_path):
    (tmp_path / "old.txt").write_text("a")
    (tmp_path / "gone.txt").write_text("a")
    f = Folder(tmp_path)
    assert f.news([Part("box", "cell B3", "9")]) == []
    (tmp_path / "Out").mkdir()
    (tmp_path / "Out/new.txt").write_text("b")
    (tmp_path / "gone.txt").unlink()
    (tmp_path / "old.txt").write_text("abc")
    (tmp_path / ".~lock.old.txt#").write_text("x")
    os.utime(tmp_path / "old.txt", (1, 1))
    said = f.news([Part("box", "cell B3", "14")])
    assert said == ['the file old.txt was saved, with: cell B3 is now "14"', "a new file is there: Out/new.txt", "the file gone.txt is no longer there"]
    assert f.news([Part("box", "cell B3", "14")]) == said  # it stays to be read


def test_a_path_that_leads_nowhere_is_told(tmp_path):
    (tmp_path / "Archive").mkdir()
    assert missing(f"{tmp_path}\\Archive\\") == missing("Archive\\") == missing("Serves six people.") == missing("") == ""
    assert "nothing is there yet" in missing(f"{tmp_path}\\Other\\")


def test_another_computer_is_never_asked_for_a_path(monkeypatch):
    monkeypatch.setattr("sova.real_window.Path", lambda p: 1 / 0)
    assert missing("\\\\server\\share\\x") == missing("//server/share") == ""


def test_the_menu_of_an_older_program_is_read_without_opening_it():
    bar, file = win32gui.CreateMenu(), win32gui.CreatePopupMenu()
    more = win32gui.CreatePopupMenu()
    win32gui.AppendMenu(more, win32con.MF_STRING, 9, "SHA")
    for flags, number, text in ((win32con.MF_STRING, 5, "Open &Inside\tCtrl+PgDn"), (win32con.MF_SEPARATOR, 0, ""), (win32con.MF_STRING | win32con.MF_GRAYED, 6, "Paste"), (win32con.MF_POPUP, more, "CRC")):
        win32gui.AppendMenu(file, flags, number, text)
    win32gui.AppendMenu(bar, win32con.MF_POPUP, file, "&File")
    try:
        assert entries(bar) == [("File", 0, file)] and entries(file) == [("Open Inside", 5, 0), ("CRC", 0, more)]
    finally:
        win32gui.DestroyMenu(bar)


def test_the_card_for_typing_and_the_one_for_the_step_after_it_tell_a_wrong_path(tmp_path):
    w, wrong = RealWindow(lambda: []), f"{tmp_path}\\Other\\"
    assert "nothing is there yet" in w.warns(Step("type", "Copy to:", wrong)) and w.warns(Step("type", "Copy to:", str(tmp_path))) == ""
    w.found = {"Copy to:": Found(Part("box", "Copy to:", wrong), "set")}
    assert w.warns(Step("press", "OK")) == ""  # the program's own text, not typed by the loop
    w._typed = {"Copy to:": wrong}
    assert wrong in w.warns(Step("press", "OK"))


def test_a_message_of_the_program_is_read_and_a_mere_frame_is_not(monkeypatch):
    """LibreOffice says "Search key replaced 2 times" in a part that has no kind of its own, only the older role of an alert."""
    def part(role, kind="Custom", visible=True):
        monkeypatch.setattr(real_window, "_legacy", lambda e: SimpleNamespace(CurrentRole=role))
        return real_window._found(SimpleNamespace(element_info=SimpleNamespace(control_type=kind, name="Replaced 2 times.", visible=visible, enabled=True)))

    assert part(8).part == Part("text", "Replaced 2 times.") and part(8).how == "text"
    assert part(8, "Group").how == "text"
    assert part(10) is None
    assert part(8, visible=False) is None


def test_a_part_that_does_not_tell_its_role_is_left_out(monkeypatch):
    def gone(e):
        raise OSError
    monkeypatch.setattr(real_window, "_legacy", gone)
    assert real_window._found(SimpleNamespace(element_info=SimpleNamespace(control_type="Custom", name="x", visible=True, enabled=True))) is None


@pytest.fixture
def quick(monkeypatch):
    """A window with the handle 1. Waiting takes no time."""
    clock = [1000.0]
    monkeypatch.setattr(real_window.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(real_window.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    monkeypatch.setattr(win32gui, "IsWindowEnabled", lambda h: True)
    monkeypatch.setattr(win32gui, "GetClassName", lambda h: "Any")
    monkeypatch.setattr(win32gui, "GetWindowText", lambda h: "Table")
    return RealWindow(lambda: [1])


OK = Found(Part("button", "OK"), "invoke")


def test_a_window_that_answers_late_is_read_again(quick, monkeypatch):
    tries = []

    def parts(h):
        tries.append(h)
        if len(tries) < 20:  # longer than an empty window is waited for
            raise OSError("timed out")
        return [OK]
    monkeypatch.setattr(quick, "_parts", parts)
    assert quick.look() == [OK.part] and len(tries) == 20


def test_a_window_that_never_answers_is_called_unreadable(quick, monkeypatch):
    monkeypatch.setattr(quick, "_parts", lambda h: 1 / 0)
    with pytest.raises(Unreadable):
        quick.look()


def test_a_window_that_closes_while_it_is_looked_for_is_passed_over(quick, monkeypatch):
    def name(h):
        if h == 1:
            raise win32gui.error(1400, "GetClassName", "Invalid window handle.")
        return "Any"
    monkeypatch.setattr(win32gui, "GetClassName", name)
    quick.windows = lambda: [1, 2]
    assert quick._top() == 2


def test_an_error_during_a_step_leaves_its_end_open(quick, monkeypatch):
    monkeypatch.setattr(quick, "_parts", lambda h: [OK])
    monkeypatch.setattr(quick, "_press", lambda f: 1 / 0)
    quick.look()
    assert quick.do(Step("press", "OK")) is None
    assert quick.do(Step("press", "Not there")) is False


def test_a_cell_without_a_neighbour_for_a_moment_is_no_crash(quick, monkeypatch):
    """A busy Calc showed no cells while the new value was waited for."""
    cell_ = lambda name, holds: Found(Part("box", name, holds), "cell", SimpleNamespace(accSelect=lambda *a: None))
    looks = [[cell_("cell A1", ""), cell_("cell A2", "")], [OK], [OK], [cell_("cell A1", "5"), cell_("cell A2", "")]]
    monkeypatch.setattr(quick, "_parts", lambda h: looks.pop(0) if len(looks) > 1 else looks[0])
    monkeypatch.setattr(quick, "_type", lambda f, text: True)
    quick.look()
    assert quick.do(Step("type", "cell A1", "5")) is True


def test_a_box_that_is_gone_after_typing_leaves_the_end_open(quick, monkeypatch):
    box = Found(Part("box", "Name", ""), "set")
    looks = [[box], [OK]]
    monkeypatch.setattr(quick, "_parts", lambda h: looks.pop(0) if len(looks) > 1 else looks[0])
    monkeypatch.setattr(quick, "_type", lambda f, text: True)
    quick.look()
    assert quick.do(Step("type", "Name", "Ada")) is None


def test_a_saved_file_is_told_with_its_new_style_and_sheets(tmp_path):
    """The check of the result doubted right work, because it heard only "the file was saved" (experiment 25)."""
    (tmp_path / "a.xlsx").write_text("1")
    f = Folder(tmp_path)
    at_first = [Part("box", "cell A1", "Bread"), Part("box", "Paragraph style", "Normal"), Part("tab", "Rents", "chosen")]
    assert f.news(at_first) == []
    (tmp_path / "a.xlsx").write_text("22")
    now = [Part("box", "cell A1", ""), Part("box", "Paragraph style", "Title"), Part("tab", "Spring", "chosen")]
    assert f.news(now) == ['the file a.xlsx was saved, with: Paragraph style is now "Title", the tab "Spring" is new, the tab "Rents" is gone']


def test_a_cell_that_was_emptied_is_told_but_not_an_empty_new_sheet(tmp_path):
    (tmp_path / "a.xlsx").write_text("1")
    f = Folder(tmp_path)
    f.news([Part("box", "cell A1", "Bread"), Part("box", "cell A2", "Rye")])
    (tmp_path / "a.xlsx").write_text("22")
    assert f.news([Part("box", "cell A1", "Bread"), Part("box", "cell A2", "")]) == ['the file a.xlsx was saved, with: cell A2 is now ""']


def test_the_folder_knows_what_is_not_saved_yet(tmp_path):
    (tmp_path / "a.xlsx").write_text("1")
    f, box = Folder(tmp_path), lambda v: [Part("box", "cell B3", v)]
    f.news(box("9"))
    assert f.unsaved(box("11")) == ['cell B3: "9" becomes "11"'] and f.unsaved(box("9")) == []
    (tmp_path / "a.xlsx").write_text("22")
    f.news(box("11"))
    assert f.unsaved(box("11")) == [] and f.unsaved(box("12")) == ['cell B3: "11" becomes "12"']


def test_many_changes_are_counted_on_the_card(tmp_path):
    f = Folder(tmp_path)
    f.news([])
    said = f.unsaved([Part("box", f"cell A{n}", "x") for n in range(1, 13)])
    assert len(said) == 9 and said[-1] == "and 4 more changes"


def test_a_moved_file_is_not_lost_but_a_changed_or_deleted_one_is(tmp_path):
    (tmp_path / "Old").mkdir()
    for n in ("moved.txt", "changed.txt", "deleted.txt"):
        (tmp_path / n).write_text(n)
    f = Folder(tmp_path)
    f.news([])
    assert f.lost() == []
    (tmp_path / "moved.txt").rename(tmp_path / "Old/moved.txt")
    (tmp_path / "new.txt").write_text("x")
    f.news([])
    assert f.lost() == []
    (tmp_path / "changed.txt").write_text("something else")
    (tmp_path / "deleted.txt").unlink()
    f.news([])
    assert sorted(f.lost()) == ["changed.txt", "deleted.txt"] and f.lost() == []


def test_only_the_open_document_counts_as_lost(tmp_path):
    (tmp_path / "a.xlsx").write_text("1"); (tmp_path / "notes.txt").write_text("1")
    f = Folder(tmp_path / "a.xlsx")
    f.news([])
    (tmp_path / "notes.txt").write_text("another program")
    f.news([])
    assert f.lost() == []
    (tmp_path / "a.xlsx").write_text("22")
    f.news([])
    assert f.lost() == ["a.xlsx"]
