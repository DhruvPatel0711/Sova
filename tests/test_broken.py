"""The tools look at what they really made: the contents of a zip, and each new file once more under its final name."""
import hashlib
import os
import zipfile
from pathlib import Path

import openpyxl
import pytest

from evals import broken, run_broken
from sova.safety import NotVerified

ROOT = Path(__file__).parent.parent


def do(s, tool, **args):
    return s.call(tool, s.approve([(tool, args)], lambda a: True), **args)


@pytest.fixture
def made(box):
    """{tool: arguments} for every tool that makes a file."""
    a = box.folder / "a.txt"; a.write_text("hello world")
    at = lambda name: str(box.folder / name)
    return {"copy_file": dict(original=str(a), path=at("b.txt")), "zip_files": dict(path=at("b.zip"), files=[str(a)]), "write_text": dict(path=at("c.txt"), text="hello"), "write_spreadsheet": dict(path=at("r.xlsx"), rows=[["a", 1]])}


def test_a_zip_with_other_contents_is_not_kept(box, made, monkeypatch):
    monkeypatch.setattr(zipfile.ZipFile, "write", lambda z, path, name: z.writestr(name, "HELLO WORLD"))  # same name, same size
    with pytest.raises(NotVerified):
        do(box, "zip_files", **made["zip_files"])
    assert [p.name for p in box.folder.iterdir()] == ["a.txt"]


@pytest.mark.parametrize("tool", ["copy_file", "zip_files", "write_text", "write_spreadsheet"])
def test_a_new_file_is_looked_at_again_under_its_name(box, made, monkeypatch, tool):
    real = os.rename
    def rename(a, b):
        real(a, b); Path(b).write_bytes(Path(b).read_bytes()[:-3])
    monkeypatch.setattr(os, "rename", rename)
    with pytest.raises(NotVerified):
        do(box, tool, **made[tool])
    assert box.store.lines()[-1]["verified"] == "failed"


@pytest.mark.parametrize("tool,owner,name", [("zip_files", zipfile.ZipFile, "close"), ("write_spreadsheet", openpyxl.Workbook, "save")])
def test_a_new_file_that_cannot_be_read_back_is_not_kept(box, made, monkeypatch, tool, owner, name):
    real = getattr(owner, name)
    def step(it, *a):
        out = real(it, *a)
        for draft in box.folder.glob("~$*"):
            if draft.read_bytes()[-22:-18] == b"PK\5\6":  # the end of a whole zip
                draft.write_bytes(b"not a zip")
        return out
    monkeypatch.setattr(owner, name, step)
    with pytest.raises(NotVerified):
        do(box, tool, **made[tool])
    assert [p.name for p in box.folder.iterdir()] == ["a.txt"]


def test_the_broken_results_are_the_ones_that_were_frozen():
    for line in (ROOT / "evals/broken.sha256").read_text().splitlines():
        sha, name = line.split(" *")
        assert hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == sha
    assert len(broken.CHANGES) + len(broken.DOCUMENTS) == 60 and run_broken.change("copy_file", None)[:2] == (True, None)
