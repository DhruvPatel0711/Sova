"""The parts of sova/real_window.py that need no real program. The rest is tried on the hidden desktop by experiments/exp23_real_apps/selfcheck.py."""
import os

from sova.loop import Part
from sova.real_window import Folder, apart, cell, tidy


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
