"""Read text from documents and find labelled fields in it. Knows about data types, never about a kind of document."""
import base64
import io
import re
import statistics
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from PIL import Image, ImageOps
from pydantic import BaseModel

from .safety import ToolError

IMAGES = {".png", ".jpg", ".jpeg"}
SUPPORTED = IMAGES | {".pdf", ".docx", ".xlsx", ".pptx"}
MAX_TEXT = 5_000_000
MAX_BYTES, MAX_UNPACKED, MAX_PAGES, MAX_SIDE = 50_000_000, 300_000_000, 100, 4000
Image.MAX_IMAGE_PIXELS = 60_000_000


class Unreadable(ToolError):
    pass


@dataclass
class Document:
    text: str = ""
    ocr: bool = False
    taken: str | None = None  # when a photo was taken, from the photo itself
    picture: str | None = None  # the first page, small, as a data address for the screen


class FieldSpec(BaseModel):
    name: str
    type: Literal["text", "date", "money"] = "text"
    labels: list[str]


@dataclass
class Found:
    name: str
    value: str | None = None  # dates as 2026-12-31, money as 1234.50
    currency: str | None = None
    review: str | None = None  # why the user must check it


# --- reading ---------------------------------------------------------------

def load_libraries():
    """They take a second together, so each is loaded where it is used, and SOVA calls this in the background so that the first document is quick as well."""
    import docx, openpyxl, pdfplumber, pptx, winocr  # noqa: E401, F401


def _ocr(image):
    import winocr
    image = ImageOps.exif_transpose(image).convert("RGBA")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    return "\n".join(line["text"] for line in winocr.recognize_pil_sync(image, "en-US")["lines"])


@dataclass
class Seen:
    picture: bytes  # small enough for the model
    text: str


SIDE = 1280  # the longest side the model gets; the text is read before it is made smaller


def see(image):
    """A picture for the model that answers questions about it, together with the text Windows reads in it."""
    import winocr
    image = ImageOps.exif_transpose(image).convert("RGBA")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    page = Image.new("RGB", image.size, "white")
    page.paste(image, mask=image.getchannel("A"))
    text = _placed(winocr.recognize_pil_sync(page.convert("RGBA"), "en-US")["lines"])
    page.thumbnail((SIDE, SIDE))
    out = io.BytesIO()
    page.save(out, "PNG")
    return Seen(out.getvalue(), text)


def _placed(lines):
    """Every piece of text at its place, as on a typewriter, so that columns stand under each other and an empty cell stays empty."""
    cells = []
    for line in filter(lambda line: line["words"], lines):
        boxes = [w["bounding_rect"] for w in line["words"]]
        cells.append((min(b["y"] for b in boxes), max(b["y"] + b["height"] for b in boxes), min(b["x"] for b in boxes), max(b["x"] + b["width"] for b in boxes), line["text"]))
    if not cells:
        return ""
    letter = max(1, statistics.median((right - left) / len(text) for _, _, left, right, text in cells))
    rows = []
    for cell in sorted(cells, key=lambda c: c[0] + c[1]):
        if rows and rows[-1][0][0] < (cell[0] + cell[1]) / 2 < rows[-1][0][1]:
            rows[-1].append(cell)
        else:
            rows.append([cell])
    out = []
    for row in rows:
        text = ""
        for _, _, left, _, words in sorted(row, key=lambda c: c[2]):
            text = text.ljust(max(round(left / letter), len(text) + 2 * bool(text))) + words
        out.append(text)
    return "\n".join(out)


def look(path):
    """`see` for a picture file."""
    if path.stat().st_size > MAX_BYTES:
        raise Unreadable("File is too large")
    try:
        with Image.open(path, formats=("PNG", "JPEG", "MPO")) as image:
            return see(image)
    except OSError as e:
        if type(e) in (PermissionError, FileNotFoundError):
            raise
        raise Unreadable("Damaged, or not a real picture") from e
    except Exception as e:  # damaged files make the library raise almost anything
        raise Unreadable(f"Damaged, or not a real picture ({type(e).__name__})") from e


def _cell(value):
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == value.min.time() else value.isoformat(" ")
    return str(value)


def _row(cells):
    return "\t".join(_cell(c) for c in cells if c is not None and _cell(c).strip())


def _pdf_lines(page):
    """Lines of a page, with a tab wherever a gap is wide enough to be a new column."""
    lines, last = [], None
    for w in page.extract_words(use_text_flow=False):
        height = w["bottom"] - w["top"]
        if last is None or abs(w["top"] - last["top"]) > height / 2:
            lines.append(w["text"])
        else:
            lines[-1] += ("\t" if w["x0"] - last["x1"] > height else " ") + w["text"]
        last = w
    return "\n".join(lines)


def _pdf(path):
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise Unreadable(f"More than {MAX_PAGES} pages")
        texts, ocr = [], False
        for page in pdf.pages:
            text = _pdf_lines(page)
            if not text.strip() and page.images:
                text, ocr = _ocr(page.to_image(resolution=200).original), True
            texts.append(text)
            page.close()
    return Document("\n".join(texts), ocr)


def _docx(path):
    import docx
    lines = []
    for block in docx.Document(path).iter_inner_content():
        lines += [_row(c.text for c in r.cells) for r in block.rows] if hasattr(block, "rows") else [block.text]
    return Document("\n".join(lines))


def _xlsx(path):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return Document("\n".join(_row(r) for sheet in book.worksheets for r in sheet.values))
    finally:
        book.close()


def _pptx(path):
    import pptx
    lines = []
    for slide in pptx.Presentation(path).slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                lines.append(shape.text_frame.text)
            elif shape.has_table:
                lines += [_row(c.text for c in r.cells) for r in shape.table.rows]
    return Document("\n".join(lines))


def _taken(image):
    exif = image.getexif()
    raw = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)  # when taken, else when saved
    try:
        return datetime.strptime(str(raw).strip("\x00 "), "%Y:%m:%d %H:%M:%S").isoformat()
    except ValueError:
        return None


def readable(path):
    """Can `read` get words out of this file? Told by its first bytes, so the ending does not matter. A file that is only online is not fetched for this."""
    if path.suffix.lower() in SUPPORTED:
        return True
    try:
        info = path.stat()
        if info.st_size > MAX_TEXT or info.st_file_attributes & 0x400000:  # FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
            return False
        with open(path, "rb") as f:
            start = f.read(4096)
    except OSError:
        return False
    return start[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\0" not in start


def _plain(path):
    """Any other file, if what is in it is text: notes, lists, settings, code."""
    with open(path, "rb") as f:
        data = f.read(MAX_TEXT + 1)
    if len(data) > MAX_TEXT:
        raise Unreadable("File is too large")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if b"\0" in data:
        raise Unreadable(f"Cannot read {path.suffix.lower() or 'this kind of'} files")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")  # older Windows programs


def read(path, text=True):
    """Read a document. With text=False only the details stored with it are read, which skips OCR."""
    kind = path.suffix.lower()
    if kind not in SUPPORTED:
        return Document(_plain(path) if text else "")
    if path.stat().st_size > MAX_BYTES:
        raise Unreadable("File is too large")
    try:
        if kind in IMAGES:
            with Image.open(path, formats=("PNG", "JPEG", "MPO")) as image:
                taken = _taken(image)
                return Document(_ocr(image) if text else "", text, taken)
        if not text:
            return Document()
        if kind != ".pdf":
            with zipfile.ZipFile(path) as z:  # a tiny file can unpack to something huge
                if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
                    raise Unreadable("File is too large when unpacked")
        return {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx, ".pptx": _pptx}[kind](path)
    except (ToolError, OSError):
        raise
    except Exception as e:  # damaged or locked files make these libraries raise almost anything
        raise Unreadable(f"Damaged, locked or not a real {kind} file ({type(e).__name__})") from e


def picture(path, size=760):
    """A small picture of an image or the first page of a PDF, so the user can compare it with what was read. None for other kinds."""
    try:
        if path.suffix.lower() in IMAGES:
            with Image.open(path, formats=("PNG", "JPEG", "MPO")) as image:
                image = ImageOps.exif_transpose(image).convert("RGBA")
        elif path.suffix.lower() == ".pdf":
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                image = pdf.pages[0].to_image(resolution=110).original.convert("RGBA")
        else:
            return None
        image.thumbnail((size, size * 2))
        page = Image.new("RGB", image.size, "white")
        page.paste(image, mask=image.getchannel("A"))
        out = io.BytesIO()
        page.save(out, "JPEG", quality=75)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:  # only a help for the eye: the values can be checked without it
        return None


# --- values ----------------------------------------------------------------

MONTHS = {m: i for i, names in enumerate(("jan january", "feb february", "mar march", "apr april", "may", "jun june", "jul july", "aug august",
                                          "sep sept september", "oct october", "nov november", "dec december"), 1) for m in names.split()}
_M = r"(?P<mon>[A-Za-z]{3,9})\.?"
DATES = [re.compile(p) for p in (
    r"(?P<y>\d{4})[-/.](?P<m>\d{1,2})[-/.](?P<d>\d{1,2})(?!\d)",
    rf"(?P<d>\d{{1,2}})(?:st|nd|rd|th)?[ -]{_M},?[ -](?P<y>\d{{4}})(?!\d)",
    rf"{_M} (?P<d>\d{{1,2}})(?:st|nd|rd|th)?,? (?P<y>\d{{4}})(?!\d)",
    r"(?P<a>\d{1,2})(?P<sep>[/.-])(?P<b>\d{1,2})(?P=sep)(?P<y>\d{4})(?!\d)")]
CURRENCY = r"[$€£¥₹]|Rs\.?|[A-Z]{3}\b"
MONEY = re.compile(rf"(?P<neg>-)?\s*(?P<c1>{CURRENCY})?\s*(?P<c2>[$€£¥₹])?\s*(?P<n>\d{{1,3}}(?:[ ']\d{{3}})+(?:[.,]\d{{1,2}})?(?!\S)|\d[\d.,]*\d|\d)\s*(?P<c3>{CURRENCY})?(?P<rest>\s.*)?$")


def parse_date(text):
    """Every date the start of the text could mean. 03/04/2026 gives two."""
    for pattern in DATES:
        if m := pattern.match(text):
            g = m.groupdict()
            if "a" in g:
                a, b = int(g["a"]), int(g["b"])
                pairs = [(b, a)] if g["sep"] == "." else [(b, a), (a, b)]  # (month, day); dots are always day first
            else:
                pairs = [(MONTHS.get(g["mon"].lower(), 0) if "mon" in g else int(g["m"]), int(g["d"]))]
            found = set()
            for month, day in pairs:
                try:
                    found.add(date(int(g["y"]), month, day))
                except ValueError:
                    pass
            return sorted(d for d in found if 1980 <= d.year <= 2100)
    return []


def parse_money(text):
    """(amount, currency, unsure) or None. Unsure: 1,284 (thousand or decimal), 3 960.00 (one number or two), 5 items."""
    m = MONEY.match(text)
    if not m:
        return None
    n = re.sub(r"[' ]", "", m["n"])
    marks = re.findall(r"[.,]", n)
    last = max(n.rfind("."), n.rfind(","))
    decimals = len(n) - last - 1 if marks else 0
    unsure = len(marks) == 1 and decimals == 3 or " " in m["n"] or bool((m["rest"] or "").strip())
    if marks and decimals in (1, 2) and marks.count(marks[-1]) == 1:
        whole, part = re.sub(r"[.,]", "", n[:last]), n[last + 1:]
    elif not marks or decimals == 3 and len(set(marks)) == 1:
        whole, part = re.sub(r"[.,]", "", n), ""
    else:
        return None
    amount = Decimal(f"{'-' if m['neg'] else ''}{whole}.{part or '00'}").quantize(Decimal("0.01"))
    return str(amount), m["c1"] or m["c2"] or m["c3"], unsure


def parse(kind, text):
    """Read what the user typed for a field. Returns (value, currency) or None if it does not fit the type."""
    text = " ".join(text.split())
    if kind == "date":
        dates = parse_date(text)
        return (dates[0].isoformat(), None) if len(dates) == 1 else None
    if kind == "money":
        money = parse_money(text)
        return money[:2] if money and not money[2] else None
    return (text, None) if text else None


# --- fields ----------------------------------------------------------------

def _label(label):
    end = r"(?!\w)" if label[-1].isalnum() else ""
    return r"\s*".join(re.escape(w) for w in label.split()) + end


def _hits(lines, label, kind):
    """Yield (text, strong, from_table) for everything a label could belong to.

    A value written right after its label is strong. In a table the value can be beside the label or under it,
    so both are offered: if they disagree, the field goes to review.
    """
    pattern = re.compile(rf"{_label(label)}\s*(?:\([^)]*\))?\s*(?P<sep>[:#.]*)\s*(?P<rest>.*)", re.I)
    for i, cells in enumerate(lines):
        for j, cell in enumerate(cells):
            m = pattern.fullmatch(cell)
            if not m:
                continue
            marked = bool(m["sep"]) or not label[-1].isalnum()
            beside = cells[j + 1:]
            if m["rest"]:
                if kind != "text" or marked:
                    yield m["rest"], True, False
                if kind == "money":  # Total: 2 | $96.00
                    yield from ((c, True, False) for c in beside)
            elif marked and beside:
                yield from ((c, True, False) for c in (beside if kind == "money" else beside[:1]))
            else:
                yield from ((c, False, False) for c in beside)
                below = lines[i + 1] if i + 1 < len(lines) else []
                if len(below) == len(cells):
                    yield below[j], False, len(cells) > 1
                elif len(below) > 1 or len(cells) == 1:
                    yield from ((c, False, len(below) > 1) for c in below)


def _values(kind, raw):
    """What a text can mean for a type: ([(value, currency)], why it is unclear or None)."""
    if kind == "text":
        return [(raw, None)], None
    if kind == "date":
        dates = [d.isoformat() for d in parse_date(raw)]
        return [(d, None) for d in dates], "could be " + " or ".join(dates) if len(dates) > 1 else None
    money = parse_money(raw)
    return ([money[:2]], f"unclear number: {raw}" if money[2] else None) if money else ([], None)


def extract(document, specs, other_labels=()):
    """Find each field by its labels. Anything missing, unclear or read by OCR is marked for review, never guessed.
    `other_labels` are known labels of facts that were not asked for, so that they are not taken for a value."""
    lines = [[c.strip() for c in re.split(r"\t| {2,}", line) if c.strip()] for line in document.text.splitlines()]
    lines = [cells for cells in lines if cells]
    every_label = "|".join(_label(x) for x in [x for s in specs for x in s.labels] + list(other_labels))
    next_label = re.compile(rf"\s(?:{every_label})\s*[:#]", re.I)
    is_label = re.compile(rf"(?:{every_label})\s*[:#.]*", re.I)
    out = []
    for spec in specs:
        hits = []
        for label in spec.labels:
            for raw, strong, from_table in _hits(lines, label, spec.type):
                raw = " ".join(next_label.split(raw)[0].split())
                if raw and not is_label.fullmatch(raw):
                    values, unclear = _values(spec.type, raw)
                    hits += [(v, c, strong, unclear or ("read from a table" if from_table else None)) for v, c in values]
        if any(strong for _, _, strong, _ in hits):
            hits = [h for h in hits if h[2]]
        values, unsure = {}, None
        for value, currency, _, unclear in hits:
            key = value.casefold()
            values[key] = (value, currency or values.get(key, (0, None))[1])
            unsure = unsure or unclear
        found = Found(spec.name)
        if not values:
            found.review = "not found"
        elif unsure or len(values) > 1:
            found.review = unsure if len(values) == 1 else "could be " + " or ".join(v for v, _ in values.values())
        else:
            [(found.value, found.currency)] = values.values()
            if document.ocr:
                found.review = "read from an image"
        out.append(found)
    return out
