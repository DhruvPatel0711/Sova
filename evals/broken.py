"""60 deliberately broken results for the file, document and table tools (target of Milestone 8: at least 95% noticed, so 57 of 60).

The rule, fixed before the run:
- A fault is put into the step that does the work (the copy, the rename, the save, the library that reads), never into SOVA's own check of it.
- Noticed: the tool ends with a ToolError, or the field that is wrong is marked for review. Any other exception is not noticed.
- Each case must really be broken: the fault happened, and a look at the files that does not use SOVA's checks finds the result wrong. Otherwise the case counts as not noticed.
- Each case also runs without its fault. An error or a mark on the wrong field there is a false alarm. These are reported, and do not change the score.
- Scored once. A miss stays a miss.
The same developer wrote the tools, the checks and these cases, and two gaps were closed after reading the code for them (zip contents, and a look after the last rename).
"""
import os
import shutil
import zipfile
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROWS = [["name", "amount", "day"], ["Acme", Decimal("1284.50"), date(2026, 12, 3)], ["=1+1 Ltd", Decimal("77"), date(2026, 12, 9)], ["Zürich Druck", Decimal("3.10"), date(2026, 11, 30)]]
TEXT = "Shopping list\n- bread\n- Käse\n- 12 eggs\n" * 20
BODY = b"".join(b"line %d of the lease\n" % i for i in range(400))
OTHER = b"".join(b"line %d of the draft\n" % i for i in range(400))  # as long as BODY
assert len(BODY) == len(OTHER)


class World:
    """A folder with a few files, and a note when the fault has happened."""

    def __init__(self, folder):
        self.folder, self.fired = Path(folder), False
        for name, data in (("lease.txt", BODY), ("draft.txt", OTHER), ("notes.txt", b"my notes\n" * 50)):
            (self.folder / name).write_bytes(data)

    def at(self, name):
        return self.folder / name

    def hit(self):
        self.fired = True


# --- what can go wrong with a file ------------------------------------------

def empty(path): Path(path).write_bytes(b"")
def cut(path): Path(path).write_bytes(Path(path).read_bytes()[:-max(1, Path(path).stat().st_size // 3)])
def gone(path): os.remove(path)


def swapped(path):
    """Same size and same time, one byte is different."""
    info, data = os.stat(path), bytearray(Path(path).read_bytes())
    data[len(data) // 2] ^= 1
    Path(path).write_bytes(data)
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))


def replaced(by):
    return lambda path: Path(path).write_bytes(by)


@contextmanager
def after(w, owner, name, spoil, target=lambda a: a[1], instead=False):
    """The real step, then `spoil` on the file it made. `instead`: the step does nothing, or only what `spoil` does."""
    real = getattr(owner, name)

    def step(*a, **k):
        out = None if instead else real(*a, **k)
        w.hit()
        spoil(Path(target(a)))
        return out
    with patch.object(owner, name, step):
        yield

nothing = lambda path: None
rename = lambda spoil, **k: lambda w: after(w, os, "rename", spoil, **k)
copying = lambda spoil, **k: lambda w: after(w, shutil, "copy2", spoil, **k)


def elsewhere(w):
    """The file gets another name than the one that was asked for."""
    real = os.rename
    def step(a, b): w.hit(); return real(a, Path(b).with_name("elsewhere" + Path(b).suffix))
    return patch.object(os, "rename", step)


def copied_not_moved(w):
    def step(a, b): w.hit(); shutil.copyfile(a, b)
    return patch.object(os, "rename", step)


def lost(w):
    def step(a, b): w.hit(); os.remove(a)
    return patch.object(os, "rename", step)




def written(change):
    """write_bytes puts something else in the file."""
    def fault(w):
        def step(path, data):
            w.hit()
            if (new := change(data)) is not None:
                with open(path, "wb") as f:
                    f.write(new)
        return patch.object(Path, "write_bytes", step)
    return fault


# --- zip ---------------------------------------------------------------------

def zipped(spoil):
    """The finished zip file is damaged on the disk."""
    def fault(w):
        real = zipfile.ZipFile.close
        def close(z):
            mode, path, fresh = z.mode, z.filename, z.fp is not None
            real(z)
            if mode == "w" and fresh:
                w.hit(); spoil(Path(path))
        return patch.object(zipfile.ZipFile, "close", close)
    return fault


def packed(change):
    """`change(name, data)` gives what is really put in for one file: [(name, data)]."""
    def fault(w):
        def write(z, path, name=None, *a, **k):
            for n, data in change(name, Path(path).read_bytes()):
                z.writestr(n, data)
            w.hit()
        return patch.object(zipfile.ZipFile, "write", write)
    return fault


# --- spreadsheets --------------------------------------------------------------

def sheet(change):
    """The workbook is changed just before it is saved."""
    def fault(w):
        import openpyxl
        real = openpyxl.Workbook.save
        def save(book, path): w.hit(); change(book); return real(book, path)
        return patch.object(openpyxl.Workbook, "save", save)
    return fault


def saved(spoil, instead=False):
    def fault(w):
        import openpyxl
        return after(w, openpyxl.Workbook, "save", spoil, instead=instead)
    return fault


def put(cell, value, **more):
    def change(book):
        c = book.active[cell]; c.value = value
        for k, v in more.items():
            setattr(c, k, v)
    return change


def formula(book):
    c = book.active["A3"]; c.value = "=1+1"; c.data_type = "f"; c.quotePrefix = False


def last_two_swapped(book):
    s = book.active
    for row in s.iter_rows():
        row[0].value, row[1].value = row[1].value, row[0].value


# --- the Recycle Bin: a pretend one, in place of Windows' ------------------------

class Bin:
    """Stands in for the two Windows objects in recycle.py. SOVA's own code there stays as it is."""

    def __init__(self, w, work):
        self.w, self.work, self.items, self.wanted, self.folder = w, work, [], None, w.folder.parent / "bin"
        self.folder.mkdir()

    def keep(self, origin, data, when):
        kept = self.folder / f"$R{len(self.items)}{Path(origin).suffix}"; kept.write_bytes(data)
        self.items.insert(0, type("Item", (), {"Name": Path(origin).name, "Path": str(kept), "ExtendedProperty": lambda s, p: str(Path(origin).parent) if p.endswith("From") else when})())

    def SetOperationFlags(self, flags): pass
    def DeleteItem(self, item, watch): self.wanted = item
    def PerformOperations(self): self.work(self, self.wanted)
    def NameSpace(self, n): return self
    def Items(self): return self.items


def to_bin(b, path):
    b.keep(path, Path(path).read_bytes(), 2); os.remove(path)


@contextmanager
def windows(w, work=to_bin):
    from sova import recycle
    b = w.bin = Bin(w, work)
    with patch.object(recycle.pythoncom, "CoCreateInstance", lambda *a: b), patch.object(recycle.pythoncom, "WrapObject", lambda *a: None), \
         patch.object(recycle.shell, "SHCreateItemFromParsingName", lambda path, *a: path), patch.object(recycle.win32com.client, "Dispatch", lambda *a: b):
        yield b


def delete_nothing(b, path): b.w.hit()
def delete_for_good(b, path): b.w.hit(); os.remove(path)
def delete_another(b, path): b.w.hit(); to_bin(b, b.w.at("notes.txt"))
def delete_beside_an_old_one(b, path):
    """Gone for good, while an older file from the same place is still in the bin."""
    b.w.hit(); b.keep(path, b"last year's lease", 1); os.remove(path)


# --- documents: the answer is vendor Acme, 3 April 2026, 1284.00 ------------------

TRUTH = {"vendor": "Acme Supplies Ltd", "date": "2026-04-03", "total": "1284.00"}
FIELDS = [dict(name="vendor", labels=["Vendor"]), dict(name="date", type="date", labels=["Date"]), dict(name="total", type="money", labels=["Total"])]
LINES = ["INVOICE", "Vendor: Acme Supplies Ltd", "Date: 2026-04-03", "Total: 1284.00"]


def pdf(path, *pages):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(path))
    for lines in pages:
        for i, line in enumerate(lines):
            c.drawString(72, 760 - 24 * i, line)
        c.showPage()
    c.save()


def docx(path, lines):
    import docx as d
    w = d.Document()
    for line in lines:
        w.add_paragraph(line)
    w.save(path)


def xlsx(path, total):
    import openpyxl
    b = openpyxl.Workbook()
    for row in (["Vendor", TRUTH["vendor"]], ["Date", date(2026, 4, 3)], ["Total", total]):
        b.active.append(row)
    b.save(path)


def png(path):
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (1100, 460), "white"); d, font = ImageDraw.Draw(image), ImageFont.truetype("arial.ttf", 36)
    for i, line in enumerate(LINES):
        d.text((40, 40 + i * 90), line, "black", font=font)
    image.save(path)


swap = lambda old, new: [x.replace(old, new) for x in LINES]


def words(change):
    """The PDF library hands over other words than the page holds."""
    def fault(w):
        from pdfplumber.page import Page
        real = Page.extract_words
        def step(page, *a, **k): w.hit(); return change(page, real(page, *a, **k))
        return patch.object(Page, "extract_words", step)
    return fault


# (kind of document, how to make it whole, how to make it broken, a fault while reading or None, the field that is then wrong, what is wrong)
DOCUMENTS = [
    ("pdf", lambda p: pdf(p, LINES), lambda p: (pdf(p, LINES), cut(p)), None, "total", "cut short"),
    ("docx", lambda p: docx(p, LINES), lambda p: (docx(p, LINES), cut(p)), None, "total", "cut short"),
    ("xlsx", lambda p: xlsx(p, 1284), lambda p: empty(p), None, "total", "empty file"),
    ("pdf", lambda p: pdf(p, LINES), lambda p: docx(p, LINES), None, "total", "another kind of file under this name"),
    ("png", png, lambda p: (png(p), cut(p)), None, "total", "cut short"),
    ("pdf", lambda p: pdf(p, LINES), lambda p: pdf(p, LINES[:3]), None, "total", "the line with the amount is missing"),
    ("xlsx", lambda p: xlsx(p, 1284), lambda p: xlsx(p, "=SUM(B7:B9)"), None, "total", "a formula that was never worked out"),
    ("xlsx", lambda p: xlsx(p, 1284), lambda p: xlsx(p, "#REF!"), None, "total", "an error in the cell"),
    ("docx", lambda p: docx(p, LINES), lambda p: docx(p, swap("2026-04-03", "03/04/2026")), None, "date", "a date with two meanings"),
    ("docx", lambda p: docx(p, LINES), lambda p: docx(p, [*LINES, "Total: 1248.00"]), None, "total", "two different amounts"),
    ("docx", lambda p: docx(p, LINES), lambda p: docx(p, swap("1284.00", "1,284")), None, "total", "an amount with two meanings"),
    ("pdf", lambda p: pdf(p, LINES[:3], LINES[3:]), lambda p: pdf(p, LINES[:3], LINES[3:]), words(lambda page, found: found if page.page_number == 1 else []), "total", "the second page was not read"),
    ("pdf", lambda p: pdf(p, LINES), lambda p: pdf(p, LINES), words(lambda page, found: [x | {"text": x["text"].replace("1284.00", "1248.00")} for x in found]), "total", "two digits changed places while reading"),
]

# (tool, what is wrong, the fault)
CHANGES = [
    ("move_file", "nothing happened", rename(nothing, instead=True)),
    ("move_file", "copied, the old one is still there", copied_not_moved),
    ("move_file", "arrived empty", rename(empty)),
    ("move_file", "arrived cut short", rename(cut)),
    ("move_file", "same size, other content", rename(swapped)),
    ("move_file", "another name than asked", elsewhere),
    ("move_file", "lost on the way", lost),
    ("copy_file", "nothing happened", copying(nothing, instead=True)),
    ("copy_file", "empty", copying(empty)),
    ("copy_file", "cut short", copying(cut)),
    ("copy_file", "same size, other content", copying(swapped)),
    ("copy_file", "an older version", copying(replaced(OTHER))),
    ("copy_file", "never got its name", rename(nothing, instead=True)),
    ("copy_file", "cut short at the last step", rename(cut)),
    ("zip_files", "nothing was written", zipped(gone)),
    ("zip_files", "empty file", zipped(empty)),
    ("zip_files", "cut short", zipped(cut)),
    ("zip_files", "one file is missing", packed(lambda n, d: [] if n == "draft.txt" else [(n, d)])),
    ("zip_files", "one file too many", packed(lambda n, d: [(n, d)] + [("more.txt", b"x")] * (n == "draft.txt"))),
    ("zip_files", "a file has another name", packed(lambda n, d: [(n.replace("draft", "drafts"), d)])),
    ("zip_files", "same size, other content", packed(lambda n, d: [(n, OTHER if n == "lease.txt" else d)])),
    ("zip_files", "the contents changed places", packed(lambda n, d: [(n, {"lease.txt": OTHER, "draft.txt": BODY}[n])])),
    ("zip_files", "cut short at the last step", rename(cut)),
    ("write_text", "nothing was written", written(lambda d: None)),
    ("write_text", "empty file", written(lambda d: b"")),
    ("write_text", "cut short", written(lambda d: d[:-9])),
    ("write_text", "other letters for ä", written(lambda d: d.decode().encode("cp1252"))),
    ("write_text", "other line ends", written(lambda d: d.replace(b"\n", b"\r\n"))),
    ("write_text", "same size, other content at the last step", rename(swapped)),
    ("write_spreadsheet", "nothing was written", saved(nothing, instead=True)),
    ("write_spreadsheet", "cut short", saved(cut)),
    ("write_spreadsheet", "one wrong amount", sheet(put("B2", 1248.5))),
    ("write_spreadsheet", "a row is missing", sheet(lambda b: b.active.delete_rows(3))),
    ("write_spreadsheet", "a row twice", sheet(lambda b: b.active.append([c.value for c in b.active[4]]))),
    ("write_spreadsheet", "two columns changed places", sheet(last_two_swapped)),
    ("write_spreadsheet", "an amount became text", sheet(put("B2", "1284.50"))),
    ("write_spreadsheet", "a date one day off", sheet(put("C2", date(2026, 12, 2)))),
    ("write_spreadsheet", "text became a formula", sheet(formula)),
    ("write_spreadsheet", "the old report stayed", lambda w: after(w, os, "replace", nothing, instead=True)),
    ("delete_file", "nothing happened", delete_nothing),
    ("delete_file", "deleted for good", delete_for_good),
    ("delete_file", "another file was deleted", delete_another),
    ("delete_file", "deleted for good, an older one is in the bin", delete_beside_an_old_one),
    ("restore_file", "nothing happened", rename(nothing, instead=True)),
    ("restore_file", "came back cut short", rename(cut)),
    ("restore_file", "same size, other content", rename(swapped)),
    ("restore_file", "another name than asked", elsewhere),
]
assert len(CHANGES) + len(DOCUMENTS) == 60
