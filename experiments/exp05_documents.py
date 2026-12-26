"""Generate synthetic invoices, extract fields locally, write an XLSX and read it back."""
import json, re, sys, tempfile, time
from pathlib import Path
import docx, openpyxl, pdfplumber, winocr
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfgen import canvas

DATA = [("Acme Supplies Ltd", "INV-1041", "2026-12-03", "1284.50"),
        ("Northwind Traders", "INV-2207", "2026-12-11", "96.00"),
        ("Blue Harbor Cafe", "INV-3390", "2026-12-19", "15730.25")]
KEYS = ["vendor", "number", "date", "total"]
LAYOUTS = [lambda v, n, d, t: ["INVOICE", f"Vendor: {v}", f"Invoice No: {n}", f"Date: {d}", "Subtotal: 1.00", f"Total: ${float(t):,.2f}"],
           lambda v, n, d, t: ["Tax Invoice", f"From: {v}", f"Invoice # {n}", f"Issued: {d}", "Subtotal: 1.00", f"Amount Due: USD {float(t):,.2f}"]]
RX = dict(vendor=r"(?:Vendor|From)\s*:\s*(.+)", number=r"(INV-\d+)", date=r"(\d{4}-\d{2}-\d{2})",
          total=r"(?:^|\n)\s*(?:Total|Amount Due)\s*:?\s*(?:USD|\$)?\s*([\d,]+\.\d{2})")

def fields(text):
    m = {k: re.search(r, text) for k, r in RX.items()}
    out = {k: v and v[1].strip() for k, v in m.items()}
    if out["total"]: out["total"] = out["total"].replace(",", "")
    return out

def picture(lines, size):
    img = Image.new("RGB", (size * 28, size * 2 * (len(lines) + 1)), "white"); d = ImageDraw.Draw(img)
    f = ImageFont.truetype("arial.ttf", size)
    for i, l in enumerate(lines): d.text((size, size + i * size * 2), l, "black", font=f)
    return img

def ocr(img):
    r = winocr.recognize_pil_sync(img.convert("RGBA"), "en-US")
    return "\n".join(l["text"] for l in r["lines"])

def read_pdf(p):
    with pdfplumber.open(p) as pdf:
        text = "\n".join(pg.extract_text() or "" for pg in pdf.pages)
        return text if text.strip() else "\n".join(ocr(pg.to_image(resolution=200).original) for pg in pdf.pages)

def read_xlsx(p):
    wb = openpyxl.load_workbook(p, read_only=True)
    text = "\n".join(" ".join(str(c) for c in r if c is not None) for r in wb.active.values); wb.close(); return text

score, times, misses, table = {}, {}, [], []
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    d = Path(tmp)
    for i, row in enumerate(DATA):
        for j, layout in enumerate(LAYOUTS):
            L = layout(*row); b = f"{i}{j}"
            c = canvas.Canvas(str(d / f"{b}.pdf"))
            for k, l in enumerate(L): c.drawString(72, 760 - 24 * k, l)
            c.save()
            w = docx.Document(); [w.add_paragraph(l) for l in L]; w.save(d / f"{b}.docx")
            wb = openpyxl.Workbook(); [wb.active.append([l]) for l in L]; wb.save(d / f"{b}.xlsx")
            clean = picture(L, 32); clean.save(d / f"{b}.png")
            clean.save(d / f"{b}.scan.pdf", resolution=200)
            picture(L, 18).rotate(2, expand=True, fillcolor="white").filter(ImageFilter.GaussianBlur(.8)).save(d / f"{b}.poor.png")
            for kind, fn in {"pdf": read_pdf, "docx": lambda p: "\n".join(x.text for x in docx.Document(p).paragraphs),
                             "xlsx": read_xlsx, "png": lambda p: ocr(Image.open(p)), "scan.pdf": read_pdf,
                             "poor.png": lambda p: ocr(Image.open(p))}.items():
                t = time.perf_counter(); got = fields(fn(str(d / f"{b}.{kind}"))); times.setdefault(kind, []).append(time.perf_counter() - t)
                want = dict(zip(KEYS, row)); hit = sum(got[k] == want[k] for k in KEYS)
                s = score.setdefault(kind, [0, 0]); s[0] += hit; s[1] += 4
                misses += [dict(kind=kind, field=k, want=want[k], got=got[k]) for k in KEYS if got[k] != want[k]]
                if kind == "pdf": table.append([got[k] for k in KEYS])
    out = openpyxl.Workbook(); out.active.append(KEYS); [out.active.append(r) for r in table]; out.save(d / "out.xlsx")
    back = [list(r) for r in openpyxl.load_workbook(d / "out.xlsx").active.values]
print(json.dumps(dict(fields={k: f"{a}/{b}" for k, (a, b) in score.items()},
                      avg_ms={k: round(1000 * sum(v) / len(v)) for k, v in times.items()},
                      xlsx_roundtrip=back == [KEYS] + table, misses=misses[:12]), indent=1))
