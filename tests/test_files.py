"""Copy, zip, delete, undo a delete, write a text, open and set the volume. The real Recycle Bin and the real volume are never touched here."""
import os
import zipfile
from pathlib import Path

import pytest

from sova import assistant as A
from sova import tools
from sova.safety import NotVerified, Refused, ToolError
from sova.store import Store
from tests.test_assistant import desk  # noqa: F401  the whole assistant over a real folder


@pytest.fixture(autouse=True)
def bin(tmp_path, monkeypatch):
    """A folder in place of the Recycle Bin."""
    kept = tmp_path / "bin"; kept.mkdir()
    there = []

    def put(path):
        there.insert(0, (Path(path), kept / f"{len(there)}{Path(path).suffix}"))
        os.rename(path, there[0][1])
    monkeypatch.setattr(tools.recycle, "put", put)
    monkeypatch.setattr(tools.recycle, "find", lambda path: [k for p, k in there if p == Path(path) and k.exists()])
    opened = []
    monkeypatch.setattr(tools.os, "startfile", lambda p: opened.append(Path(p)), raising=False)
    return kept, opened


def do(s, tool, **args):
    return s.call(tool, s.approve([(tool, args)], lambda a: True), **args)


def seen(path):
    info = path.stat()
    return {"source": str(path), "size": info.st_size, "modified": info.st_mtime_ns}


# --- the tools ---------------------------------------------------------------

def test_nothing_changes_without_approval(box):
    a = box.folder / "a.txt"; a.write_text("x")
    for tool, args in (("copy_file", dict(original=str(a), path=str(box.folder / "b.txt"))), ("zip_files", dict(path=str(box.folder / "b.zip"), files=[str(a)])), ("write_text", dict(path=str(box.folder / "b.txt"), text="x")),
                       ("delete_file", seen(a)), ("restore_file", dict(path=str(box.folder / "b.txt"), proof="x")), ("set_volume", dict(percent=5))):
        with pytest.raises(Refused, match="approval"):
            box.call(tool, **args)
    assert [p.name for p in box.folder.iterdir()] == ["a.txt"]


def test_new_files_never_replace_one_and_leave_no_draft(box):
    a, b = box.folder / "a.txt", box.folder / "b.txt"; a.write_text("x"); b.write_text("mine"); (box.folder / "b.zip").write_text("mine")
    for tool, args in (("copy_file", dict(original=str(a), path=str(b))), ("zip_files", dict(path=str(box.folder / "b.zip"), files=[str(a)])), ("write_text", dict(path=str(b), text="x"))):
        with pytest.raises(ToolError, match="Already exists"):
            do(box, tool, **args)
    assert b.read_text() == "mine" and len(list(box.folder.iterdir())) == 3


def test_a_copy_that_went_wrong_is_not_kept(box, monkeypatch):
    a = box.folder / "a.txt"; a.write_text("x")
    monkeypatch.setattr(tools.shutil, "copy2", lambda a, b: Path(b).write_text("y"))
    with pytest.raises(NotVerified):
        do(box, "copy_file", original=str(a), path=str(box.folder / "b.txt"))
    assert [p.name for p in box.folder.iterdir()] == ["a.txt"]


def test_zip_holds_every_file_also_with_the_same_name(box):
    for n in ("one", "two"):
        (box.folder / n).mkdir(); (box.folder / n / "a.txt").write_text(n)
    do(box, "zip_files", path=str(box.folder / "z.zip"), files=[str(box.folder / n / "a.txt") for n in ("one", "two")])
    with zipfile.ZipFile(box.folder / "z.zip") as z:
        assert {n: z.read(n).decode() for n in z.namelist()} == {"a.txt": "one", "a (2).txt": "two"}


def test_places_outside_the_allowed_folders_stay_closed(box, tmp_path):
    a, out = box.folder / "a.txt", tmp_path / "out.txt"; a.write_text("x"); out.write_text("x")
    for tool, args in (("copy_file", dict(original=str(out), path=str(box.folder / "b.txt"))), ("copy_file", dict(original=str(a), path=str(tmp_path / "b.txt"))), ("zip_files", dict(path=str(box.folder / "b.zip"), files=[str(out)])),
                       ("write_text", dict(path=str(tmp_path / "b.txt"), text="x")), ("delete_file", seen(out)), ("open_item", dict(path=str(out)))):
        with pytest.raises(Refused, match="Outside"):
            do(box, tool, **args)
    assert out.exists()


def test_a_file_that_changed_after_the_card_is_not_deleted(box):
    a = box.folder / "a.txt"; a.write_text("x"); card = seen(a); a.write_text("longer")
    with pytest.raises(ToolError, match="Changed since"):
        do(box, "delete_file", **card)
    assert a.exists()


@pytest.mark.parametrize("name", ["a.exe", "a.bat", "a.lnk", "a.py", "a.jar", "a.msix", "a.url", "noending"])
def test_files_that_can_run_something_are_never_opened(box, bin, name):
    (box.folder / name).write_text("x")
    with pytest.raises(Refused, match="can run a program"):
        box.call("open_item", path=str(box.folder / name))
    assert bin[1] == []


def test_crash_recovery_recognises_what_was_done(box):
    a = box.folder / "a.txt"; a.write_text("x")
    for tool, args in (("copy_file", dict(original=str(a), path=str(box.folder / "b.txt"))), ("zip_files", dict(path=str(box.folder / "b.zip"), files=[str(a)])), ("write_text", dict(path=str(box.folder / "c.txt"), text="x")), ("delete_file", seen(a))):
        proof = box.proof(tool, **args)
        assert box.happened(tool, proof, **args) is False
        do(box, tool, **args)
        assert box.happened(tool, proof, **args) is True


def test_the_log_holds_no_written_text(box):
    do(box, "write_text", path=str(box.folder / "c.txt"), text="TOPSECRET")
    assert "TOPSECRET" not in repr(box.store.lines())


# --- the whole way, from choice to card to file ------------------------------

def use(do_, one=False, to="", **which):
    return "use_files", dict(do=do_, one=one, to=to, **which)


def say(desk, text="do it"):
    desk.say(text)
    return desk.until()


def yes(desk, view):
    desk.answer(view["ask"]["id"], "yes")
    return desk.until()


def test_delete_shows_every_file_and_undo_brings_them_back(desk):
    before = desk.files()
    desk.plan.append(use("delete", name="scan1 notes", endings=[".txt"], folder="Archive")); ask = say(desk)["ask"]
    assert "Do you mean this file?" in ask["title"]; desk.answer(ask["id"], "no"); desk.until(); assert desk.files() == before
    desk.plan.append(use("delete", endings=[".txt"], folder="Archive"))
    view = say(desk)
    assert view["ask"]["title"] == "Delete 1 file?" and view["ask"]["hold"] and [r["name"] for r in view["ask"]["rows"]] == [r"Documents\Archive\old.txt"] and "Recycle Bin" in view["ask"]["text"] and desk.files() == before
    done = yes(desk, view)
    assert done["undo"] is True and "Recycle Bin" in done["line"] and "Archive/old.txt" not in desk.files()
    view = say(desk, "undo")
    assert view["ask"]["title"] == "Put 1 file back?" and view["ask"]["rows"][0]["note"] == "From the Recycle Bin"
    yes(desk, view)
    assert desk.files() == before and say(desk, "undo")["ask"]["title"] == "Nothing to undo"


def test_undo_says_when_the_bin_was_emptied(desk, bin):
    desk.plan.append(use("delete", endings=[".txt"], folder="Archive")); yes(desk, say(desk))
    for p in bin[0].iterdir():
        p.unlink()
    view = say(desk, "undo")
    assert view["ask"]["title"] == "Nothing could be put back" and "not in the Recycle Bin" in view["ask"]["rows"][0]["note"]


def test_saying_no_or_speaking_deletes_nothing(desk):
    before = desk.files()
    desk.plan.append(use("delete", endings=[".txt"])); view = say(desk)
    desk.say("yes delete them", "spoken")
    assert desk.deciding and desk.files() == before
    desk.answer(view["ask"]["id"], None); desk.until()
    assert desk.files() == before


def test_copy_zip_and_rename_many(desk):
    desk.plan += [use("copy", one=True, name="notes", to="Archive"), use("zip", folder="Archive", to="old things"), use("rename", folder="Archive", endings=[".txt"], to="x <old>"), use("move", endings=[".zip"], to="Zips")]
    assert yes(desk, say(desk))["line"] == r"Saved Documents\Archive\notes.txt" and "notes.txt" in desk.files()
    view = say(desk); assert view["ask"]["title"] == "Zip 2 files?"; yes(desk, view)
    assert zipfile.ZipFile(desk.folder / "old things.zip").namelist() == ["notes.txt", "old.txt"]
    yes(desk, say(desk)); assert {"Archive/x notes.txt", "Archive/x old.txt"} <= set(desk.files())
    view = say(desk); assert "(new folder)" in view["ask"]["rows"][0]["to"]; yes(desk, view)
    assert "Zips/old things.zip" in desk.files()


def test_one_new_name_is_never_given_to_many(desk):
    desk.plan.append(use("rename", endings=[".txt"], to="plan"))
    assert say(desk)["ask"]["title"] == "Which file?"


def test_the_kind_is_forgotten_when_the_name_says_more(desk):
    """The model guessed that a cv is a PDF."""
    desk.plan += [("search_files", dict(name="notes", endings=[".pdf"])), use("copy", one=True, name="notes", endings=[".pdf"], to="Archive")]
    assert [r["name"] for r in say(desk)["ask"]["rows"]] == ["notes.txt"]
    assert say(desk)["ask"]["title"] == "Copy 1 file?"


def test_sizes_and_order(desk):
    for n in (1, 2, 3):
        (desk.folder / f"b{n}.bin").write_bytes(b"x" * n * 1_000_000)
    (desk.folder / "empty.txt").write_text("")
    desk.plan += [("search_files", dict(over_mb=1.5, sort="largest")), ("search_files", dict(under_mb=1e-6)), ("search_files", dict(sort="largest", take=1))]
    assert [[r["name"] for r in say(desk)["ask"]["rows"]] for _ in range(3)] == [["b3.bin", "b2.bin"], ["empty.txt"], ["b3.bin"]]


def test_text_file_shows_its_text_before_it_is_made(desk):
    desk.plan.append(("write_text", dict(folder="", name="shopping", text="eggs\nbread")))
    view = say(desk)
    assert view["ask"]["quote"] == "eggs\nbread" and "shopping.txt" not in desk.files()
    yes(desk, view)
    assert (desk.folder / "shopping.txt").read_bytes() == b"eggs\nbread"


def test_open_a_folder_and_files(desk, bin):
    desk.plan += [("open_folder", dict(folder="archive")), use("open", one=True, name="notes"), use("open", endings=[".txt"])]
    (desk.folder / "six.txt").write_text("x"); (desk.folder / "run.exe").write_text("x")
    assert say(desk)["line"] == r"Opened Documents\Archive" and say(desk)["line"] == "Opened notes.txt"
    assert "at most" in say(desk)["ask"]["text"] and bin[1] == [desk.folder / "Archive", desk.folder / "notes.txt"]
    desk.plan.append(use("open", one=True, name="run"))
    assert say(desk)["ask"]["title"] == "SOVA is not allowed to do that" and len(bin[1]) == 2


def test_the_volume_needs_a_click(desk, monkeypatch):
    now = [70]
    monkeypatch.setattr("sova.sound.level", lambda: now[0]); monkeypatch.setattr("sova.sound.set_level", lambda p: now.__setitem__(0, p))
    desk.plan.append(("set_volume", dict(how="to a number", percent=30)))
    view = say(desk)
    assert view["ask"]["title"] == "Set the volume to 30%?" and now == [70]
    assert yes(desk, view)["line"] == "The volume is 30%" and now == [30]


def test_what_sova_cannot_do_is_kept_as_a_test_case(desk, capsys):
    from sova.cli import main
    desk.plan += [("cannot_do", dict(reason=""))] * 2
    say(desk, "teach the cat to dance"); say(desk, "my password is hunter2, dance")
    desk.quit(); desk.wait()
    store = Store(desk.folder.parent / "home" / "log.db")
    assert [said for _, said in store.missed()] == ["teach the cat to dance"]
    store.close()
    (desk.folder.parent / "home" / "config.toml").write_text(f"folders = ['{desk.folder}']")
    assert main(["--home", str(desk.folder.parent / "home"), "missed"]) == 0 and "teach the cat to dance" in capsys.readouterr().out


def test_a_search_looks_wider_and_says_so_but_a_change_asks_twice(desk, bin):
    (desk.folder / "a.mp3").write_bytes(b"x")
    songs = dict(name="song", endings=[".mp3"])
    desk.plan += [("search_files", songs), use("read", **songs), use("open", **songs), use("delete", **songs)]
    for _ in range(3):  # nothing is read or opened that does not fit the name
        ask = say(desk)["ask"]
        assert [r["name"] for r in ask["rows"]] == ["a.mp3"] and ".mp3" in ask["text"] and "No name fits" in ask["text"]
    ask = say(desk)["ask"]
    assert [r["name"] for r in ask["rows"]] == ["Documents\\a.mp3"] and ask["title"].startswith("No name fits") and ask["yes"] == "Yes, these"
    desk.answer(ask["id"], "yes"); card = desk.until()["ask"]
    assert card["title"] == "Delete 1 file?" and bin[1] == [] and "a.mp3" in desk.files()  # the first yes only says which files
    desk.answer(card["id"], "no"); desk.until()
    assert bin[1] == [] and "a.mp3" in desk.files()
