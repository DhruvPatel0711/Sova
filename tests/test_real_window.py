"""The parts of sova/real_window.py that need no real program. The rest is tried on the hidden desktop by `python -m evals.run_real paths`."""
import os
from types import SimpleNamespace

import win32con
import win32gui

from sova import real_window
from sova.loop import Part, Step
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
