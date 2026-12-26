"""The tools, and the one door they are called through: checked, approved, verified and logged."""
import hashlib
import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple

import openpyxl
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import apps, documents
from .browser import host
from .safety import Approval, NotVerified, Refused, ToolError, Unknown, plain

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
Value = str | int | float | Decimal | datetime | date | None


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchFiles(Args):
    folder: str
    pattern: str = "*"
    modified_from: datetime | None = None
    modified_to: datetime | None = None


class ReadDocument(Args):
    path: str
    text: bool = True
    picture: bool = False


class ExtractFields(Args):
    path: str
    fields: list[documents.FieldSpec] = Field(min_length=1)


class MoveFile(Args):
    source: str
    destination: str


class OpenApp(Args):
    app: str  # its id in the Start menu
    title: str


class PressButton(Args):
    app: str
    title: str
    button: str


class TypeText(Args):
    app: str
    title: str
    box: str  # empty for the main one
    text: str = Field(min_length=1, max_length=5000)
    replaces: str = ""  # what is in the box now, as the card showed it
    fresh: bool = False  # right after a new tab was asked for


class OpenPage(Args):
    address: str


class ReadPage(Args):
    pass


class InBox(Args):
    n: int
    box: str
    value: str = Field(max_length=2000)


class FillForm(Args):
    address: str
    boxes: list[InBox] = Field(min_length=1, max_length=30)


class SendForm(Args):
    address: str
    button: str
    n: int
    to: str
    state: str


class SearchHistory(Args):
    query: str = Field(max_length=2000)
    limit: int = Field(5, ge=1, le=50)


class WriteSpreadsheet(Args):
    path: str
    rows: list[list[Value]] = Field(min_length=1)
    replace: bool = False


def search_files(folders, a):
    """Files in a folder and its subfolders. Links to other places are not followed."""
    root, out = folders.check(a.folder), []
    if not root.is_dir():
        raise ToolError(f"Not a folder: {plain(root)}")
    after, before = (t and t.astimezone() for t in (a.modified_from, a.modified_to))
    for here, inner, names in os.walk(root):
        inner[:] = [d for d in inner if not os.path.isjunction(os.path.join(here, d))]
        for name in names:
            if name.startswith("~$") or not fnmatch(name, a.pattern):  # ~$ files are Office's own locks
                continue
            try:
                path = folders.check(os.path.join(here, name))
                info = path.stat()
            except (Refused, OSError):
                continue
            modified = EPOCH + timedelta(seconds=info.st_mtime)  # fromtimestamp fails for very old dates
            if (after is None or modified >= after) and (before is None or modified <= before):
                out.append({"path": str(path), "size": info.st_size, "modified": modified})
    return sorted(out, key=lambda f: f["path"].casefold())


def _file(folders, path):
    real = folders.check(path)
    if not real.is_file():
        raise ToolError(f"File not found: {plain(real)}")
    return real


def read_document(folders, a):
    path = _file(folders, a.path)
    found = documents.read(path, a.text)
    if a.picture:
        found.picture = documents.picture(path)
    return found


def extract_fields(folders, a):
    return documents.extract(documents.read(_file(folders, a.path)), a.fields)


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def move_file(folders, a):
    """Move or rename. Never overwrites: Windows refuses the rename if the name is taken."""
    source, target = _file(folders, a.source), folders.check(a.destination)
    if source.drive.casefold() != target.drive.casefold():
        # shortcut: one drive only, because only then is a move a single step that a crash cannot split
        raise ToolError("Moving between drives is not supported yet")
    if target.exists():
        raise ToolError(f"Already exists: {plain(target)}")
    before = _sha(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    folders.check(a.source), folders.check(a.destination)  # nothing may have been swapped meanwhile
    os.rename(source, target)
    if source.exists() or _sha(target) != before:
        raise NotVerified(f"Move could not be confirmed: {plain(target)}")
    return str(target)


def _moved(folders, a, proof):
    """After a crash: did this move already happen? The file is gone from its old place and the same content is at the new one."""
    source, target = folders.check(a.source), folders.check(a.destination)
    return not source.exists() and target.is_file() and _sha(target) == proof


def _same(value):
    """How a value looks after a trip through a spreadsheet."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    return value or None


def read_rows(path):
    book = openpyxl.load_workbook(path)
    try:
        return [[_same(c) for c in row] for row in book.active.values]
    finally:
        book.close()


def tidy_rows(rows):
    rows = [[plain(c) if isinstance(c, str) else c.replace(tzinfo=None) if isinstance(c, datetime) else c for c in r] for r in rows]
    width = max(map(len, rows))
    return [r + [None] * (width - len(r)) for r in rows]


def write_spreadsheet(folders, a):
    """Write beside the target, check the copy, then swap it in. After a crash the next run replaces the leftover copy."""
    target, rows = folders.check(a.path), tidy_rows(a.rows)
    if target.suffix.lower() != ".xlsx":
        raise ToolError("Spreadsheets must end in .xlsx")
    if target.exists() and not a.replace:
        raise ToolError(f"Already exists: {plain(target)}")
    book = openpyxl.Workbook()
    for r, row in enumerate(rows, 1):
        for c, value in enumerate(row, 1):
            cell = book.active.cell(r, c, value)
            if isinstance(value, str):  # text stays text, so =HYPERLINK(...) from a document never runs
                cell.data_type = "s"
                cell.quotePrefix = value[:1] in ("=", "+", "-", "@")
    for column in book.active.columns:
        book.active.column_dimensions[column[0].column_letter].width = min(max(len(str(c.value or "")) for c in column) + 2, 60)
    target.parent.mkdir(parents=True, exist_ok=True)
    draft = folders.check(target.with_name(f"~$sova {target.stem}.xlsx"))
    try:
        book.save(draft)
        if read_rows(draft) != [[_same(c) for c in r] for r in rows]:
            raise NotVerified(f"Spreadsheet did not match its data: {plain(target)}")
        folders.check(a.path)
        (os.replace if a.replace else os.rename)(draft, target)
    finally:
        draft.unlink(missing_ok=True)
    return str(target)


def _written(folders, a, proof=None):
    """After a crash: is this spreadsheet already there?"""
    target = folders.check(a.path)
    try:
        return target.is_file() and read_rows(target) == [[_same(c) for c in r] for r in tidy_rows(a.rows)]
    except Exception:  # not a readable spreadsheet, so not the one SOVA would write
        return False


class Risk(Enum):
    READ = "read"
    OPEN = "open"  # starts or shows something and changes nothing in it: no approval
    CREATE = "create"
    CHANGE = "change"
    SEND = "send"  # reaches other people: always approved alone


class Tool(NamedTuple):
    run: object
    args: type[Args]
    risk: Risk
    proof: object = None  # what to remember before a change, to recognise it afterwards
    happened: object = None  # every tool that changes a file needs this, or a crash could make it happen twice. In apps and web pages nobody can know, so those are never done again
    uses: str = "folders"  # what of the session the tool works with
    checked: bool = True  # does it look at the result itself


TOOLS = {
    "search_files": Tool(search_files, SearchFiles, Risk.READ),
    "read_document": Tool(read_document, ReadDocument, Risk.READ),
    "extract_fields": Tool(extract_fields, ExtractFields, Risk.READ),
    "move_file": Tool(move_file, MoveFile, Risk.CHANGE, lambda folders, a: _sha(_file(folders, a.source)), _moved),
    "open_app": Tool(apps.open_app, OpenApp, Risk.OPEN),
    "press_button": Tool(apps.Desktop.press, PressButton, Risk.CHANGE, uses="desktop", checked=False),
    "type_text": Tool(apps.Desktop.type, TypeText, Risk.CHANGE, uses="desktop"),
    "open_page": Tool(lambda web, a: web.go(a.address), OpenPage, Risk.OPEN, uses="web"),
    "read_page": Tool(lambda web, a: web.text(), ReadPage, Risk.READ, uses="web"),
    "fill_form": Tool(lambda web, a: web.fill(a), FillForm, Risk.CHANGE, uses="web"),
    "send_form": Tool(lambda web, a: web.send(a), SendForm, Risk.SEND, uses="web"),
    "search_history": Tool(lambda store, a: store.entries(a.query, a.limit), SearchHistory, Risk.READ, uses="store"),
    "write_spreadsheet": Tool(write_spreadsheet, WriteSpreadsheet, Risk.CREATE, lambda folders, a: "", _written),
}


def _loggable(args):
    """Arguments without document content or what the user typed: rows are only counted, fields only named, text only measured, and of an address only the site is kept."""
    short = {"rows": len, "fields": lambda fields: [f.name for f in fields], "text": lambda t: t if isinstance(t, bool) else len(t), "replaces": len, "query": len, "address": host, "boxes": lambda boxes: [len(b.value) for b in boxes], "state": lambda s: s[:12]}
    return {k: short[k](v) if k in short else v for k, v in args if v is not None}


def _without_values(actions):
    return [(tool, {**a, "boxes": [{**b, "value": None} for b in a["boxes"]]} if tool == "fill_form" else a) for tool, a in actions]


class Session:
    def __init__(self, folders, store, desktop=None, web=None):
        self.folders, self.store, self.desktop, self.web = folders, store, desktop or apps.Desktop(), web

    def approve(self, actions, ask):
        """Show the user an exact list of (tool, arguments). Returns an Approval, or None if they say no.
        On a card with boxes to correct, `ask` returns the list with the values as the user left them. The approval is for that list, and only for it."""
        said = ask(actions)
        if isinstance(said, list):
            if _without_values(said) != _without_values(actions):
                raise Refused("Only the values may change on a card")
            actions, said = said, True
        approval, said = Approval(actions), said is True
        self.store.log("approval", {"actions": len(actions)}, approval.id, "approved" if said else "refused", "")
        return approval if said else None

    def proof(self, name, **args):
        """Taken before a change and saved with it, so that `happened` can recognise the change after a crash."""
        return self._look(name, "proof", args)

    def happened(self, name, proof, **args):
        done = self._look(name, "happened", args, proof)
        self.store.log(name, _loggable(TOOLS[name].args(**args)), "none", "found done after a crash" if done else "found not done after a crash", "")
        return done

    def _look(self, name, what, args, *more):
        tool = TOOLS[name]
        if getattr(tool, what) is None:
            return "" if what == "proof" else None
        try:
            return getattr(tool, what)(self.folders, tool.args(**args), *more)
        except OSError as e:
            raise ToolError("Windows would not allow it, or the file is open in another app" if isinstance(e, PermissionError) else e.strerror or type(e).__name__) from e

    def call(self, name, approval=None, **args):
        tool = TOOLS.get(name)
        if tool is None:
            self.store.log(plain(name)[:40], {}, "none", "refused: no such tool", "")
            raise Refused(f"No such tool: {plain(name)}")
        try:
            a = tool.args(**args)
        except ValidationError as e:
            self.store.log(name, {}, "none", "refused: wrong arguments", "")
            raise ToolError(f"Wrong arguments for {name}: " + "; ".join(f"{'.'.join(map(str, x['loc']))} {x['msg']}" for x in e.errors())) from None
        shown, code = _loggable(a), approval.id if approval else "none"
        log = lambda result, verified="": self.store.log(name, shown, code, result, verified)
        try:
            if tool.risk in (Risk.CHANGE, Risk.SEND) or tool.risk is Risk.CREATE and (approval or a.replace):
                if approval is None:
                    raise Refused(f"{name} needs your approval")
                approval.use(name, args)
            log("started")
            work = getattr(self, tool.uses)
            if work is None:
                raise ToolError("SOVA has no browser here")
            result = tool.run(work, a)
        except Unknown as e:
            log(str(e), "unknown")
            raise
        except NotVerified as e:
            log(str(e), "failed")
            raise
        except ToolError as e:
            log(("refused: " if isinstance(e, Refused) else "failed: ") + str(e))
            raise
        except OSError as e:
            message = "Windows would not allow it, or the file is open in another app" if isinstance(e, PermissionError) else e.strerror or type(e).__name__
            log(f"failed: {message}")
            raise ToolError(message) from e
        log("done", "not needed" if tool.risk in (Risk.READ, Risk.OPEN) else "passed" if tool.checked else "not checked")
        return result
