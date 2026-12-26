"""Fixed step lists built only from the five tools. From Milestone 3 the model writes such lists itself."""
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path

from .documents import IMAGES, SUPPORTED, FieldSpec, Found
from .safety import ToolError, clean_name

REPORTS = "SOVA reports"


def load_preset(name):
    path = Path(__file__).parent / "presets" / f"{name}.toml"
    if clean_name(name) != name or not path.is_file():
        raise ToolError(f"No such preset. Available: {', '.join(p.stem for p in path.parent.glob('*.toml'))}")
    preset = tomllib.loads(path.read_text(encoding="utf-8"))
    preset["fields"] = [FieldSpec(**f) for f in preset["fields"]]
    return preset


def parse_month(text, today=None):
    """'2026-12' as given, or '12' for the most recent December that has started."""
    today = today or date.today()
    year, _, month = text.rpartition("-")
    try:
        month = int(month)
        year = int(year) if year else today.year - (month > today.month)
        date(year, month, 1)
    except ValueError:
        raise ToolError("Write the month as 2026-12 or 12") from None
    return f"{year:04}-{month:02}"


def free_name(folder, name, taken):
    """`name`, or `name (2)` and so on if it is already used. Remembers the answer in `taken`."""
    stem, suffix = Path(name).stem, Path(name).suffix
    path, n = folder / name, 2
    while str(path).casefold() in taken:
        path, n = folder / f"{stem} ({n}){suffix}", n + 1
    taken.add(str(path).casefold())
    return path


def run_all(session, actions, ask):
    """Approve the exact list once, then do each action. Returns the ones that failed, or None if refused."""
    approval = session.approve(actions, ask)
    if approval is None:
        return None
    failed, batch = [], session.store.batch()
    for tool, args in actions:
        try:
            proof = session.proof(tool, **args)
            session.call(tool, approval, **args)
            session.store.remember(batch, args, proof)  # so that "undo" can put it back
        except ToolError as e:
            failed.append((tool, args, str(e)))
    return failed


def sort_documents(session, folder, preset, month, review, ask):
    """Read every document, keep those dated in `month`, sort them into one folder per group and write a report.

    `review(path, found)` returns the user's corrected fields as {name: Found}, or None to leave the file alone.
    """
    folder = session.folders.check(folder)
    specs, group, day = preset["fields"], preset["group"], preset["date"]
    files = [Path(f["path"]) for f in session.call("search_files", folder=str(folder))]
    files = [f for f in files if f.relative_to(folder).parts[0] != REPORTS]
    taken = {str(f).casefold() for f in files}
    left, rows, moves = [], [], []
    for path in (f for f in files if f.suffix.lower() in SUPPORTED):
        try:
            found = {f.name: f for f in session.call("extract_fields", path=str(path), fields=[s.model_dump() for s in specs])}
        except ToolError as e:
            left.append((path, str(e)))
            continue
        if not any(f.value or f.review != "not found" for f in found.values()):
            left.append((path, "none of the fields were found"))
            continue
        when = found[day]
        if when.value and not when.review and when.value[:7] != month:
            continue
        if any(f.review for f in found.values()):
            found = review(path, found)
            if found is None:
                left.append((path, "not confirmed"))
                continue
        if found[day].value[:7] != month:
            continue
        name = clean_name(found[group].value)
        if name is None or name.casefold() == REPORTS.casefold():
            left.append((path, f"{group} cannot be used as a folder name"))
            continue
        if path.parent != folder / name and str(path.parent).casefold() != str(folder / name).casefold():
            target = free_name(folder / name, path.name, taken)
            moves.append(("move_file", {"source": str(path), "destination": str(target)}))
            path = target
        rows.append((path, found))
    result = {"month": month, "matched": len(rows), "left": left, "moves": len(moves), "report": None, "failed": []}
    if not rows:
        return result
    header = ["file"]
    for s in specs:
        header += [s.name, f"{s.name} currency"] if s.type == "money" else [s.name]
    table = [header]
    for path, found in sorted(rows, key=lambda r: (r[1][group].value.casefold(), r[1][day].value, r[0].name)):
        line = [path.name]
        for s in specs:
            f = found[s.name]
            line += {"money": lambda: [Decimal(f.value), f.currency], "date": lambda: [date.fromisoformat(f.value)], "text": lambda: [f.value]}[s.type]()
        table.append(line)
    report = folder / REPORTS / f"{preset['title']} {month}.xlsx"
    result["report"] = report
    actions = moves + [("write_spreadsheet", {"path": str(report), "rows": table, "replace": report.exists()})]
    if not moves and report.exists() and _unchanged(report, table):
        result["done"] = "nothing to change"
        return result
    result["failed"] = run_all(session, actions, ask)
    return result


def _unchanged(report, table):
    from .tools import _same, read_rows, tidy_rows
    try:
        return read_rows(report) == [[_same(c) for c in r] for r in tidy_rows(table)]
    except Exception:  # an unreadable old report is simply replaced, with approval
        return False


def rename_photos(session, folder, ask):
    """Name photos after the moment they were taken. Photos that do not say are left alone."""
    files = [Path(f["path"]) for f in session.call("search_files", folder=str(folder))]
    taken, moves, left = {str(f).casefold() for f in files}, [], []
    for path in (f for f in files if f.suffix.lower() in IMAGES):
        try:
            when = session.call("read_document", path=str(path), text=False).taken
        except ToolError as e:
            left.append((path, str(e)))
            continue
        if when is None:
            left.append((path, "does not say when it was taken"))
        elif not path.name.startswith(name := when.replace("T", " ").replace(":", ".")):
            moves.append(("move_file", {"source": str(path), "destination": str(free_name(path.parent, name + path.suffix.lower(), taken))}))
    return {"left": left, "moves": len(moves), "failed": run_all(session, moves, ask) if moves else []}


def largest_files(session, folder, count=10):
    return sorted(session.call("search_files", folder=str(folder)), key=lambda f: -f["size"])[:count]
