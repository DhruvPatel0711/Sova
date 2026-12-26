import inspect
import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from sova import documents, safety, store, tools
from sova.safety import Refused, ToolError

yes, no = (lambda actions: True), (lambda actions: False)


def do(box, tool, ask=yes, **args):
    return box.call(tool, box.approve([(tool, args)], ask), **args)


def test_changes_need_approval(box):
    (box.folder / "a.txt").write_text("x")
    args = dict(source=str(box.folder / "a.txt"), destination=str(box.folder / "b.txt"))
    with pytest.raises(Refused):
        box.call("move_file", **args)
    with pytest.raises(Refused):
        do(box, "move_file", no, **args)
    other = box.approve([("move_file", {**args, "destination": str(box.folder / "c.txt")})], yes)
    with pytest.raises(Refused):
        box.call("move_file", other, **args)
    assert [p.name for p in box.folder.iterdir()] == ["a.txt"]


def test_move_verifies_and_never_overwrites(box):
    (box.folder / "a.txt").write_text("x"); (box.folder / "b.txt").write_text("keep")
    with pytest.raises(ToolError, match="Already exists"):
        do(box, "move_file", source=str(box.folder / "a.txt"), destination=str(box.folder / "B.TXT"))
    do(box, "move_file", source=str(box.folder / "a.txt"), destination=str(box.folder / "new" / "a.txt"))
    assert (box.folder / "new" / "a.txt").read_text() == "x" and (box.folder / "b.txt").read_text() == "keep"
    assert box.store.lines()[-1]["verified"] == "passed"


def test_name_taken_at_the_last_moment_is_not_overwritten(box, monkeypatch):
    (box.folder / "a.txt").write_text("x"); target = box.folder / "b.txt"; real = tools._sha
    monkeypatch.setattr(tools, "_sha", lambda p: (target.write_text("keep"), real(p))[1])
    with pytest.raises(ToolError):
        do(box, "move_file", source=str(box.folder / "a.txt"), destination=str(target))
    assert target.read_text() == "keep" and (box.folder / "a.txt").exists()


def test_failed_check_is_reported(box, monkeypatch):
    (box.folder / "a.txt").write_text("x"); n = iter("12")
    monkeypatch.setattr(tools, "_sha", lambda p: next(n))
    with pytest.raises(tools.NotVerified):
        do(box, "move_file", source=str(box.folder / "a.txt"), destination=str(box.folder / "b.txt"))
    assert box.store.lines()[-1]["verified"] == "failed"


def test_open_file_is_reported(box):
    with open(box.folder / "a.txt", "w"):
        with pytest.raises(ToolError, match="open in another app"):
            do(box, "move_file", source=str(box.folder / "a.txt"), destination=str(box.folder / "b.txt"))


def test_every_tool_refuses_outside_paths(box, tmp_path):
    out = tmp_path / "secret.pdf"; out.write_text("x"); inside = box.folder / "a.pdf"; inside.write_text("x")
    calls = [("search_files", dict(folder=str(tmp_path))), ("read_document", dict(path=str(out))), ("extract_fields", dict(path=str(out), fields=[dict(name="a", labels=["a"])])),
             ("move_file", dict(source=str(out), destination=str(box.folder / "b.pdf"))), ("move_file", dict(source=str(inside), destination=str(tmp_path / "b.pdf"))),
             ("write_spreadsheet", dict(path=str(tmp_path / "x.xlsx"), rows=[["a"]])), ("read_document", dict(path=str(tmp_path / "home" / "log.db")))]
    assert {c[0] for c in calls} == {n for n, t in tools.TOOLS.items() if t.uses == "folders"} - {"open_app"}  # the others take no path; test_apps.py, test_acting.py and test_browser.py cover them
    for tool, args in calls:
        with pytest.raises(Refused):
            do(box, tool, **args)
    assert out.exists() and inside.exists()


def test_search_filters_and_ignores_links(box, tmp_path):
    import subprocess
    (tmp_path / "secret").mkdir(); (tmp_path / "secret" / "s.txt").write_text("x"); (box.folder / "a.txt").write_text("x"); (box.folder / "~$a.txt").write_text("x"); (box.folder / "b.pdf").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(box.folder / "link"), str(tmp_path / "secret")], check=True, capture_output=True)
    os.utime(box.folder / "b.pdf", (0, 0))
    names = lambda **k: [Path(f["path"]).name for f in box.call("search_files", folder=str(box.folder), **k)]
    assert names() == ["a.txt", "b.pdf"] and names(pattern="*.pdf") == ["b.pdf"] and names(modified_from=datetime(2020, 1, 1)) == ["a.txt"] and names(modified_to=datetime(2020, 1, 1)) == ["b.pdf"]
    (box.folder / "link").rmdir()


def test_spreadsheet(box):
    path = box.folder / "r.xlsx"; bad = ["=1+1", "+1", "-1", "@SUM(A1)", "=HYPERLINK(\"http://x\")", "a\x07b"]
    box.call("write_spreadsheet", path=str(path), rows=[["name", "n", "d"], ["a", Decimal("1284.50"), date(2026, 12, 3)], bad])
    sheet = openpyxl.load_workbook(path).active
    assert all(c.data_type == "s" for c in sheet[3]) and sheet["A3"].value == "=1+1" and sheet["B2"].value == 1284.5 and sheet["C2"].is_date
    assert "<f>" not in __import__("zipfile").ZipFile(path).read("xl/worksheets/sheet1.xml").decode()
    with pytest.raises(ToolError, match="Already exists"):
        box.call("write_spreadsheet", path=str(path), rows=[["x"]])
    with pytest.raises(Refused):
        box.call("write_spreadsheet", path=str(path), rows=[["x"]], replace=True)
    do(box, "write_spreadsheet", path=str(path), rows=[["x"]], replace=True)
    assert tools.read_rows(path) == [["x"]] and [p.name for p in box.folder.iterdir()] == ["r.xlsx"]


def test_log_has_every_action_and_no_document_text(box):
    import docx
    d = docx.Document(); d.add_paragraph("Vendor: TOPSECRET"); d.save(box.folder / "a.docx")
    box.call("read_document", path=str(box.folder / "a.docx"))
    box.call("extract_fields", path=str(box.folder / "a.docx"), fields=[dict(name="vendor", labels=["Vendor"])])
    box.call("write_spreadsheet", path=str(box.folder / "r.xlsx"), rows=[["TOPSECRET"]])
    lines = box.store.lines()
    assert [x["tool"] for x in lines] == ["read_document"] * 2 + ["extract_fields"] * 2 + ["write_spreadsheet"] * 2 and all(x["time"] and x["approval"] and x["result"] for x in lines)
    assert "TOPSECRET" not in repr(lines)


def test_bad_calls(box):
    for name, args in [("delete_file", {}), ("search_files", {}), ("search_files", dict(folder=str(box.folder), extra=1)), ("extract_fields", dict(path="x", fields=[]))]:
        with pytest.raises(ToolError):
            box.call(name, **args)


def test_general_code_names_no_kind_of_document():
    """Criterion 6: tools and safety rules know nothing about any one task."""
    for module in (tools, documents, safety, store):
        assert not re.search("invoice|vendor|photo folder", inspect.getsource(module), re.I)


def test_search_lists_a_file_once_when_a_link_points_inside(box):
    import subprocess
    (box.folder / "real").mkdir(); (box.folder / "real" / "a.txt").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(box.folder / "link"), str(box.folder / "real")], check=True, capture_output=True)
    assert len(box.call("search_files", folder=str(box.folder))) == 1
    (box.folder / "link").rmdir()


def test_rejected_calls_are_logged_without_their_values(box):
    for name, args in [("delete_file", dict(path="TOPSECRET")), ("move_file", dict(source="TOPSECRET"))]:
        with pytest.raises(ToolError):
            box.call(name, **args)
    lines = box.store.lines()
    assert [x["tool"] for x in lines] == ["delete_file", "move_file"] and all("refused" in x["result"] for x in lines) and "TOPSECRET" not in repr(lines)
