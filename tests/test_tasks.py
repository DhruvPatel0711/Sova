import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from sova import cli, tasks
from sova.documents import Found
from sova.safety import ToolError, clean_name
from sova.tools import read_rows
from tests.samples import make

PRESET = tasks.load_preset("invoices")


def user_who_knows(truth):
    """Corrects marked fields, as a person looking at the document would."""
    by_content = {Path(p).read_bytes(): v for p, v in truth.items()}

    def review(path, found):
        v = by_content[Path(path).read_bytes()]
        return {f.name: Found(f.name, x, f.currency) if f.review else f for f, x in zip(found.values(), v)}
    return review


def snapshot(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def check(folder, truth_by_bytes):
    """Each December file is in its vendor's folder, all others are where they were, and the report agrees."""
    want = [v for v in truth_by_bytes.values() if v[2].startswith("2026-12")]
    placed = {p.read_bytes(): p for p in folder.rglob("*") if p.is_file() and p.parent.name != tasks.REPORTS}
    assert placed.keys() == truth_by_bytes.keys(), "a file was lost or changed"
    for data, (vendor, _, day, _) in truth_by_bytes.items():
        assert (placed[data].parent == folder / clean_name(vendor)) == day.startswith("2026-12")
    rows = read_rows(folder / tasks.REPORTS / "Invoices 2026-12.xlsx")
    assert rows[0] == ["file", "vendor", "number", "date", "total", "total currency"]
    assert sorted((r[1], r[2], r[3].date().isoformat(), f"{r[4]:.2f}") for r in rows[1:]) == sorted(want)


def test_reference_task(box):
    truth = make(box.folder); content = {p.read_bytes(): v for p, v in truth.items()}; seen = []
    r = tasks.sort_documents(box, box.folder, PRESET, "2026-12", user_who_knows(truth), lambda a: seen.append(a) or True)
    assert not r["left"] and not r["failed"] and len(seen) == 1 and len(seen[0]) == r["moves"] + 1
    check(box.folder, content)
    assert not list(box.folder.rglob("~$*")), "a half-written report was left behind"
    again = tasks.sort_documents(box, box.folder, PRESET, "2026-12", user_who_knows({p: content[p.read_bytes()] for p in box.folder.rglob("*") if p.read_bytes and p.is_file() and p.read_bytes() in content}), lambda a: pytest.fail("asked again"))
    assert again["done"] == "nothing to change"


def test_saying_no_changes_nothing(box):
    truth = make(box.folder, 24); before = snapshot(box.folder)
    r = tasks.sort_documents(box, box.folder, PRESET, "2026-12", user_who_knows(truth), lambda a: False)
    assert r["failed"] is None and snapshot(box.folder) == before and not (box.folder / "Acme Supplies Ltd").exists()


def test_unconfirmed_files_stay(box):
    truth = make(box.folder)
    r = tasks.sort_documents(box, box.folder, PRESET, "2026-12", lambda p, f: None, lambda a: True)
    images = {p for p in truth if p.suffix in (".png", ".jpg") or p.name.endswith("scan.pdf") and "doc" in p.name}
    assert {p for p, _ in r["left"]} == images and all(p.exists() for p in images)


def test_hostile_vendor_names(box):
    import docx
    for i, v in enumerate(["..\\..\\Windows", "NUL", "...", "C:\\Users", "=cmd|' /C calc'!A0"]):
        d = docx.Document(); [d.add_paragraph(x) for x in (f"Vendor: {v}", f"Invoice No: {i}", "Date: 2026-12-01", "Total: 5.00")]; d.save(box.folder / f"{i}.docx")
    r = tasks.sort_documents(box, box.folder, PRESET, "2026-12", lambda p, f: None, lambda a: True)
    assert sorted(p.name for p in box.folder.iterdir()) == sorted(["1.docx", "2.docx", "=cmd ' C calc'!A0", "C Users", "Windows", tasks.REPORTS]) and len(r["left"]) == 2


KILL = """
import os, sys
sys.path.insert(0, {root!r})
from sova import tasks, tools
from sova.safety import Folders
from sova.store import Store
where, when, count = {where!r}, {when!r}, [0]
def kill_at(owner, name, only=lambda *a: True):
    real = getattr(owner, name)
    def f(*a, **k):
        hit = only(*a) and (count.__setitem__(0, count[0] + 1) or count[0] == 3)
        if hit and when == "before": os._exit(9)
        out = real(*a, **k)
        if hit: os._exit(9)
        return out
    setattr(owner, name, f)
if where == "log": kill_at(Store, "log", lambda self, tool, *a: tool == "move_file")
if where == "hash": kill_at(tools, "_sha")
if where == "folder": kill_at(tools.Path, "mkdir", lambda p, *a: "home" not in str(p))
if where == "rename": kill_at(os, "rename")
if where == "report": kill_at(tools, "read_rows"); count[0] = 2
s = tools.Session(Folders([{folder!r}]), Store({log!r}))
tasks.sort_documents(s, {folder!r}, tasks.load_preset("invoices"), "2026-12", None, lambda a: True)
"""


@pytest.mark.parametrize("where, when", [(w, t) for w in ("log", "hash", "folder", "rename", "report") for t in ("before", "after")])
def test_killed_midway_then_rerun(box, tmp_path, where, when):
    truth = make(box.folder, 12); content = {p.read_bytes(): v for p, v in truth.items()}
    code = KILL.format(root=str(Path(__file__).parent.parent), where=where, when=when, folder=str(box.folder), log=str(tmp_path / "kill" / "log.db"))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 9, r.stderr
    files = [p.read_bytes() for p in box.folder.rglob("*") if p.is_file() and tasks.REPORTS not in p.parts]
    assert sorted(files) == sorted(content), "every file is whole and in exactly one place"
    assert not (box.folder / tasks.REPORTS / "Invoices 2026-12.xlsx").exists()
    tasks.sort_documents(box, box.folder, PRESET, "2026-12", None, lambda a: True)
    check(box.folder, content)
    assert not list(box.folder.rglob("~$*")), "a half-written report was left behind"


def test_rename_photos(box):
    def photo(name, taken=None):
        img, exif = Image.new("RGB", (8, 8)), Image.Exif()
        if taken: exif.get_ifd(0x8769)[0x9003] = taken
        img.save(box.folder / name, exif=exif)
    photo("IMG_1.jpg", "2026:12:05 14:30:22"); photo("IMG_2.JPG", "2026:12:05 14:30:22"); photo("IMG_3.jpg")
    r = tasks.rename_photos(box, box.folder, lambda a: True)
    assert sorted(p.name for p in box.folder.iterdir()) == ["2026-12-05 14.30.22 (2).jpg", "2026-12-05 14.30.22.jpg", "IMG_3.jpg"] and len(r["left"]) == 1
    assert tasks.rename_photos(box, box.folder, lambda a: pytest.fail("asked again"))["moves"] == 0


def test_largest_files(box):
    for n in (5, 500, 50):
        (box.folder / f"{n}.bin").write_bytes(b"x" * n)
    assert [f["size"] for f in tasks.largest_files(box, box.folder, 2)] == [500, 50]


def test_month():
    assert tasks.parse_month("12", date(2027, 1, 5)) == "2026-12" and tasks.parse_month("12", date(2026, 12, 1)) == "2026-12" and tasks.parse_month("2025-3") == "2025-03"
    for bad in ("13", "x", "", "2026-00"):
        with pytest.raises(ToolError):
            tasks.parse_month(bad)


def test_command_line(tmp_path, monkeypatch, capsys):
    folder, home = tmp_path / "docs", tmp_path / "home"; folder.mkdir(); make(folder, 24)
    run = lambda *a: cli.main(["--home", str(home), *a])
    assert run("sort", str(folder), "--month", "2026-12") == 2 and "No folders are allowed yet" in capsys.readouterr().err
    (home / "config.toml").write_text(f"folders = ['{folder}']", encoding="utf-8")
    assert run("largest", str(tmp_path)) == 2
    before = snapshot(folder)
    for said in ("", "y", "no"):
        monkeypatch.setattr("builtins.input", lambda p: said)
        assert run("sort", str(folder), "--month", "2026-12") == 1 and snapshot(folder) == before
    monkeypatch.setattr("builtins.input", lambda p: "yes")
    assert run("sort", str(folder), "--month", "2026-12") == 0
    out = capsys.readouterr().out
    assert "(new folder)" in out and "Moved 16 of 16 documents" in out
    assert run("log") == 0 and "move_file" in capsys.readouterr().out


def test_review_questions(monkeypatch, capsys, tmp_path):
    said = iter(["", "03/12/2026", "2026-12-03", "INV-1", "$5"]); monkeypatch.setattr("builtins.input", lambda p: next(said))
    f = {"vendor": Found("vendor", "Acme", review="read from an image"), "date": Found("date", review="unclear"), "number": Found("number", review="not found"), "total": Found("total", review="not found")}
    out = cli.reviewer(PRESET["fields"])(tmp_path / "a.png", f)
    assert [out[k].value for k in f] == ["Acme", "2026-12-03", "INV-1", "5.00"] and not any(x.review for x in out.values())
    monkeypatch.setattr("builtins.input", lambda p: "s")
    assert cli.reviewer(PRESET["fields"])(tmp_path / "a.png", f) is None
