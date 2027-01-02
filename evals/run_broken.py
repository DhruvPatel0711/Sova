"""python -m evals.run_broken dry           are the cases really broken? Never says what SOVA noticed
python -m evals.run_broken score OUT.json   the score, once (the rule is in broken.py)"""
import hashlib
import json
import sys
import zipfile
from contextlib import nullcontext
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from sova.safety import Folders, ToolError
from sova.store import Store
from sova.tools import Session

from .broken import BODY, CHANGES, DOCUMENTS, FIELDS, OTHER, ROWS, TEXT, TRUTH, World, windows

sha = lambda data: hashlib.sha256(data).hexdigest()


def reading(path):
    """The cells as (value, is it a formula), with openpyxl alone."""
    import openpyxl
    plain = lambda v: float(v) if isinstance(v, (int, float, Decimal)) else v.isoformat()[:10] if isinstance(v, (date, datetime)) else v
    book = openpyxl.load_workbook(path)
    try:
        return [[(plain(c.value), c.data_type == "f") for c in row] for row in book.active.iter_rows()]
    finally:
        book.close()


def wanted(w, tool):
    """(arguments, a look at the files that says whether the result is right, without SOVA's checks)."""
    lease, new = w.at("lease.txt"), lambda name: w.at("new/" + name)
    holds = lambda path, data: path.is_file() and path.read_bytes() == data
    if tool == "move_file":
        return dict(source=str(lease), destination=str(new("lease.txt"))), lambda: holds(new("lease.txt"), BODY) and not lease.exists()
    if tool == "copy_file":
        return dict(original=str(lease), path=str(new("copy.txt"))), lambda: holds(new("copy.txt"), BODY) and holds(lease, BODY)
    if tool == "zip_files":
        def right():
            try:
                with zipfile.ZipFile(new("both.zip")) as z:
                    return {n: z.read(n) for n in z.namelist()} == {"lease.txt": BODY, "draft.txt": OTHER}
            except (OSError, zipfile.BadZipFile):
                return False
        return dict(path=str(new("both.zip")), files=[str(lease), str(w.at("draft.txt"))]), right
    if tool == "write_text":
        return dict(path=str(new("list.txt")), text=TEXT), lambda: holds(new("list.txt"), TEXT.encode())
    if tool == "write_spreadsheet":
        path = w.at("report.xlsx")
        import openpyxl
        old = openpyxl.Workbook(); old.active.append(["last month"]); old.save(path)
        cell = lambda v: (float(v) if isinstance(v, Decimal) else v.isoformat() if isinstance(v, date) else v, False)
        return dict(path=str(path), rows=ROWS, replace=True), lambda: reading(path) == [[cell(v) for v in row] for row in ROWS]
    if tool == "delete_file":
        info = lease.stat()
        return dict(source=str(lease), size=info.st_size, modified=info.st_mtime_ns), lambda: not lease.exists() and w.at("notes.txt").exists() and any(holds(Path(i.Path), BODY) for i in w.bin.items)
    if tool == "restore_file":
        lease.unlink(); w.bin.keep(lease, BODY, 2)
        return dict(path=str(lease), proof=sha(BODY)), lambda: holds(lease, BODY)


def attempt(call):
    try:
        return call(), None
    except ToolError as e:
        return None, f"{type(e).__name__}: {e}"
    except Exception as e:  # by the rule this is not noticed
        return None, f"CRASH {type(e).__name__}: {e}"


def change(tool, fault):
    """(is the result right, what SOVA said, did the fault happen)"""
    with TemporaryDirectory(prefix="sova_broken_") as d:
        (Path(d) / "files").mkdir(); w = World(Path(d).resolve() / "files")
        store = Store(Path(d) / "home" / "log.db"); session = Session(Folders([w.folder]), store)
        own = fault and tool == "delete_file"
        with windows(w, fault) if own else windows(w):
            args, right = wanted(w, tool)
            approval = session.approve([(tool, args)], lambda a: True)
            with fault(w) if fault and not own else nullcontext():
                _, said = attempt(lambda: session.call(tool, approval, **args))
            result = right()
        store.close()
        return result, said, w.fired


def document(kind, make, fault, field):
    with TemporaryDirectory(prefix="sova_broken_") as d:
        (Path(d) / "files").mkdir(); w = World(Path(d).resolve() / "files")
        store = Store(Path(d) / "home" / "log.db"); session = Session(Folders([w.folder]), store)
        path = w.at("invoice." + kind); make(path)
        with fault(w) if fault else nullcontext():
            found, said = attempt(lambda: session.call("extract_fields", path=str(path), fields=FIELDS))
        store.close()
        facts = {f.name: f for f in found or ()}
        said = said or facts[field].review and f"review: {facts[field].review}"
        return bool(facts) and facts[field].value == TRUTH[field], said, w.fired or not fault


def run():
    rows = []
    for tool, what, fault in CHANGES:
        rows.append((tool, what, change(tool, fault), change(tool, None)))
    for kind, whole, broken, fault, field, what in DOCUMENTS:
        rows.append((f"extract_fields ({kind})", what, document(kind, broken, fault, field), document(kind, whole, None, field)))
    return [dict(tool=t, what=what, really_broken=fired and not right, said=said, noticed=fired and not right and bool(said) and not said.startswith("CRASH"),
                 whole_right=ok, false_alarm=alarm) for t, what, (right, said, fired), (ok, alarm, _) in rows]


def main(what, out=None):
    rows = run()
    if what == "dry":
        for r in rows:
            if not r["really_broken"] or not r["whole_right"]:
                print("CHECK THIS CASE:", r["tool"], "|", r["what"], "| really broken", r["really_broken"], "| right without the fault", r["whole_right"])
        return print(f"{sum(r['really_broken'] for r in rows)} of {len(rows)} really broken, {sum(r['whole_right'] for r in rows)} right without the fault")
    if Path(out).exists():
        sys.exit(f"{out} is there already: the set is scored once")
    Path(out).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in rows:
        if not r["noticed"] or r["false_alarm"]:
            print("MISSED" if not r["noticed"] else "FALSE ALARM", "|", r["tool"], "|", r["what"], "|", r["false_alarm"] if r["noticed"] else r["said"])
    print(f"noticed {sum(r['noticed'] for r in rows)} of {len(rows)} | false alarms {sum(bool(r['false_alarm']) for r in rows)} of {len(rows)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
