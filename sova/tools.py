"""The tools, and the one door they are called through: checked, approved, verified and logged."""
import ctypes
import hashlib
import os
import shutil
import zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import apps, documents, recycle
from .browser import host
from .labels import risky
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


class LookAtPicture(Args):
    path: str


class LookAtScreen(Args):
    pass


class ExtractFields(Args):
    path: str
    fields: list[documents.FieldSpec] = Field(min_length=1)


class MoveFile(Args):
    source: str
    destination: str


class CopyFile(Args):
    original: str
    path: str


class DeleteFile(Args):
    source: str
    size: int  # as the card showed it. A file that changed since then is left alone
    modified: int


class RestoreFile(Args):
    path: str
    proof: str


class ZipFiles(Args):
    path: str
    files: list[str] = Field(min_length=1)


class WriteText(Args):
    path: str
    text: str = Field(min_length=1, max_length=5000)


class OpenItem(Args):
    path: str


class SetVolume(Args):
    percent: int = Field(ge=0, le=100)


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
        names = [n for n in names if not n.startswith("~$") and fnmatch(n, a.pattern)]  # ~$ files are Office's own locks
        for path, info in folders.check_each(here, names):
            modified = EPOCH + timedelta(seconds=info.st_mtime)  # fromtimestamp fails for very old dates
            if (after is None or modified >= after) and (before is None or modified <= before):
                out.append({"path": path, "size": info.st_size, "modified": modified})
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


def look_at_picture(folders, a):
    return documents.look(_file(folders, a.path))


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


def _is(same, path):
    """Does this file hold what it should? A damaged one cannot be read, and that is a no."""
    try:
        return same(path)
    except OSError:  # not there, or open in another app
        raise
    except Exception:  # the libraries raise almost anything
        return False


def _confirm(same, target):
    """Once more under its own name, after the last step."""
    try:
        good = _is(same, target)
    except OSError:
        good = False
    if not good:
        raise NotVerified(f"The new file could not be confirmed: {plain(target)}")
    return str(target)


def read_rows(path):
    import openpyxl  # slow to load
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
    import openpyxl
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
        same = lambda path: read_rows(path) == [[_same(c) for c in r] for r in rows]
        if not _is(same, draft):
            raise NotVerified(f"Spreadsheet did not match its data: {plain(target)}")
        folders.check(a.path)
        (os.replace if a.replace else os.rename)(draft, target)
    finally:
        draft.unlink(missing_ok=True)
    return _confirm(same, target)


def _written(folders, a, proof=None):
    """After a crash: is this spreadsheet already there?"""
    target = folders.check(a.path)
    try:
        return target.is_file() and read_rows(target) == [[_same(c) for c in r] for r in tidy_rows(a.rows)]
    except Exception:  # not a readable spreadsheet, so not the one SOVA would write
        return False


def _new(folders, path, make, same):
    """Make a new file beside its place, check it, then give it its name. Windows refuses the name if it is taken, and a crash leaves no half file under it."""
    target = folders.check(path)
    if target.exists():
        raise ToolError(f"Already exists: {plain(target)}")
    target.parent.mkdir(parents=True, exist_ok=True)
    draft = folders.check(target.with_name(f"~$sova {target.name}"))
    try:
        make(draft)
        if not _is(same, draft):
            raise NotVerified(f"The new file did not come out right: {plain(target)}")
        folders.check(path)
        os.rename(draft, target)
    finally:
        draft.unlink(missing_ok=True)
    return _confirm(same, target)


def copy_file(folders, a):
    original = _file(folders, a.original)
    before = _sha(original)
    return _new(folders, a.path, lambda draft: shutil.copy2(original, draft), lambda draft: _sha(draft) == before)


def _copied(folders, a, proof):
    target = folders.check(a.path)
    return target.is_file() and _sha(target) == proof


def _packed(folders, a):
    """[(file, its name inside the zip)]. Files with the same name get a number."""
    out, taken = [], set()
    for path in a.files:
        real = _file(folders, path)
        name, n = real.name, 2
        while name.casefold() in taken:
            name, n = f"{real.stem} ({n}){real.suffix}", n + 1
        taken.add(name.casefold())
        out.append((real, name))
    return out


def zip_files(folders, a):
    packed = _packed(folders, a)

    def make(draft):
        with zipfile.ZipFile(draft, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
            for real, name in packed:
                z.write(real, name)

    def packed_sha(z, name):
        with z.open(name) as f:
            return hashlib.file_digest(f, "sha256").hexdigest()

    def same(made):
        with zipfile.ZipFile(made) as z:
            return z.namelist() == [name for _, name in packed] and all(packed_sha(z, name) == _sha(real) for real, name in packed)
    return _new(folders, a.path, make, same)


def _zipped(folders, a, proof):
    """After a crash: a zip gets its name only when it is complete, so the names in it are enough."""
    target = folders.check(a.path)
    try:
        with zipfile.ZipFile(target) as z:
            return len(z.namelist()) == len(a.files)
    except (OSError, zipfile.BadZipFile):
        return False


def write_text(folders, a):
    if folders.check(a.path).suffix.lower() not in (".txt", ".md"):
        raise ToolError("Text files must end in .txt or .md")
    data = a.text.encode()
    return _new(folders, a.path, lambda draft: draft.write_bytes(data), lambda draft: draft.read_bytes() == data)


def _is_written(folders, a, proof):
    target = folders.check(a.path)
    return target.is_file() and target.read_bytes() == a.text.encode()


def delete_file(folders, a):
    """To the Recycle Bin, never for good."""
    source = _file(folders, a.source)
    info = source.stat()
    if (info.st_size, info.st_mtime_ns) != (a.size, a.modified):
        raise ToolError(f"Changed since you saw the list: {plain(source.name)}")
    recycle.put(source)
    return str(source)


def in_bin(path, proof):
    return next((kept for kept in recycle.find(path) if kept.is_file() and _sha(kept) == proof), None)


def restore_file(folders, a):
    """Undo of a delete: the file with the same content, back in its old place."""
    target = folders.check(a.path)
    if target.exists():
        raise ToolError(f"Already exists: {plain(target)}")
    kept = in_bin(target, a.proof)
    if kept is None:
        raise ToolError(f"Not in the Recycle Bin any more: {plain(target.name)}")
    recycle.take_back(kept, target)
    if not target.is_file() or _sha(target) != a.proof:
        raise NotVerified(f"Could not confirm that it is back: {plain(target)}")
    return str(target)


PROGRAMS = {".py", ".pyw", ".pyz", ".jar", ".sh", ".rb", ".appx", ".appxbundle", ".msix", ".msixbundle", ".application", ".appinstaller", ".search-ms"}  # can run code too, but Windows does not call them dangerous


def runs(path):
    """Could opening this file run a program?"""
    end = Path(path).suffix.lower()
    return end in PROGRAMS or bool(ctypes.windll.shlwapi.AssocIsDangerous(ctypes.c_wchar_p(end or ".")))


def open_item(folders, a):
    """Show a file in its usual app, or a folder in Explorer, as a double click does. Never a file that could run something."""
    path = folders.check(a.path)
    if not path.is_dir():
        _file(folders, path)
        if runs(path):
            raise Refused(f"{plain(path.name)} can run a program. SOVA opens no such files")
    os.startfile(path)
    return str(path)


def _level():
    from . import sound  # loading it claims Windows' COM mode for the thread, so never on the main one at the start
    return sound.level()


def set_volume(_, a):
    from . import sound
    sound.set_level(a.percent)
    if abs(_level() - a.percent) > 1:
        raise NotVerified("The volume did not change")
    return a.percent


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
    "look_at_picture": Tool(look_at_picture, LookAtPicture, Risk.READ),
    "look_at_screen": Tool(lambda screen, a: documents.see(screen()), LookAtScreen, Risk.READ, uses="screen"),
    "extract_fields": Tool(extract_fields, ExtractFields, Risk.READ),
    "move_file": Tool(move_file, MoveFile, Risk.CHANGE, lambda folders, a: _sha(_file(folders, a.source)), _moved),
    "copy_file": Tool(copy_file, CopyFile, Risk.CHANGE, lambda folders, a: _sha(_file(folders, a.original)), _copied),
    "zip_files": Tool(zip_files, ZipFiles, Risk.CHANGE, lambda folders, a: "", _zipped),
    "write_text": Tool(write_text, WriteText, Risk.CHANGE, lambda folders, a: "", _is_written),
    "delete_file": Tool(delete_file, DeleteFile, Risk.CHANGE, lambda folders, a: _sha(_file(folders, a.source)), lambda folders, a, proof: not folders.check(a.source).exists()),
    "restore_file": Tool(restore_file, RestoreFile, Risk.CHANGE, lambda folders, a: a.proof, _copied),
    "open_item": Tool(open_item, OpenItem, Risk.OPEN),
    "set_volume": Tool(set_volume, SetVolume, Risk.CHANGE, lambda folders, a: "", lambda folders, a, proof: abs(_level() - a.percent) <= 1),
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
    short = {"rows": len, "files": len, "fields": lambda fields: [f.name for f in fields], "text": lambda t: t if isinstance(t, bool) else len(t), "replaces": len, "query": len, "address": host, "boxes": lambda boxes: [len(b.value) for b in boxes], "state": lambda s: s[:12]}
    return {k: short[k](v) if k in short else v for k, v in args if v is not None}


def _without_values(actions):
    return [(tool, {**a, "boxes": [{**b, "value": None} for b in a["boxes"]]} if tool == "fill_form" else a) for tool, a in actions]


# What Auto mode may do without a card. Every other tool, and every new one, still gets a card.
FREE = {"move_file", "copy_file", "zip_files", "write_text", "write_spreadsheet", "restore_file", "set_volume", "press_button", "type_text", "fill_form"}


def needs_card(tool, a):
    """Deleting, overwriting, and what reaches other people or cannot be taken back. In doubt: yes."""
    if tool not in FREE or a.get("replace") or a.get("replaces"):
        return True
    return tool == "press_button" and risky(a["button"])


class Session:
    def __init__(self, folders, store, desktop=None, web=None, auto=False, full=False):
        self.folders, self.store, self.desktop, self.web, self.auto, self.full = folders, store, desktop or apps.Desktop(), web, auto or full, full
        self.screen = None  # a way to take a picture of the screen. Only the running app gives one

    def approve(self, actions, ask, sure=True):
        """Show the user an exact list of (tool, arguments). Returns an Approval, or None if they say no.
        On a card with boxes to correct, `ask` returns the list with the values as the user left them. The approval is for that list, and only for it.
        In Auto mode nobody is asked, unless one of the actions needs a card or SOVA is not `sure` of the values.
        With Full control no action needs a card. The allowed folders and every other limit in `call` stay."""
        if sure and actions and (self.full or self.auto and not any(needs_card(tool, a) for tool, a in actions)):
            approval = Approval(actions)
            self.store.log("approval", {"actions": len(actions)}, approval.id, f"approved by {'Full control' if self.full else 'Auto mode'}", "")
            return approval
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
                raise ToolError("SOVA cannot see the screen here" if tool.uses == "screen" else "SOVA has no browser here")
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
