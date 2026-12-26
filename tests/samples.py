"""30 made-up invoices in four formats and eight layouts. File dates are misleading on purpose."""
import os
import random
from datetime import date

import docx
import openpyxl
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas

VENDORS = ["Acme Supplies Ltd", "Northwind Traders", "Blue Harbor Cafe", "Contoso: Print/Copy", "Müller & Söhne GmbH"]
money = lambda t: f"{t:,.2f}"
LAYOUTS = [  # each gives rows of cells
    lambda v, n, d, t: [["INVOICE"], [f"Vendor: {v}"], [f"Invoice No: {n}"], [f"Date: {d.isoformat()}"], ["Subtotal: 1.00"], [f"Total: ${money(t)}"]],
    lambda v, n, d, t: [["Tax Invoice"], [f"From: {v}"], [f"Invoice # {n}"], [f"Issued: {d.day} {d:%B %Y}"], ["Due Date: 2027-01-31"], [f"Amount Due: USD {money(t)}"]],
    lambda v, n, d, t: [["Supplier", v], ["Invoice Number", n], ["Invoice Date", f"{d:%B} {d.day}, {d.year}"], ["Tax", "1.00"], ["Grand Total", f"{money(t)} EUR"]],
    lambda v, n, d, t: [[f"Seller: {v}"], [f"Invoice ID: {n}"], [f"Date of issue: {d:%d.%m.%Y}"], ["Sub Total: 1.00"], [f"Total (EUR): {money(t).translate(str.maketrans(',.', '.,'))}"]],
]
KINDS = ["pdf"] * 8 + ["docx"] * 8 + ["xlsx"] * 8 + ["png"] * 3 + ["jpg"] * 1 + ["scan.pdf"] * 2


def picture(rows):
    img = Image.new("RGB", (1100, 90 * (len(rows) + 1)), "white"); d = ImageDraw.Draw(img); f = ImageFont.truetype("arial.ttf", 34)
    for i, r in enumerate(rows):
        d.text((40, 40 + i * 80), "    ".join(r), "black", font=f)
    return img


def save(path, kind, rows, d, t):
    if kind == "pdf":
        c = canvas.Canvas(str(path))
        for i, r in enumerate(rows):
            for j, cell in enumerate(r):
                c.drawString(72 + 200 * j, 760 - 24 * i, cell)
        c.save()
    elif kind == "docx":
        w = docx.Document()
        if len(rows[0]) == 2:
            table = w.add_table(0, 2)
            for r in rows:
                for cell, text in zip(table.add_row().cells, r):
                    cell.text = text
        else:
            for r in rows:
                w.add_paragraph(r[0])
        w.save(path)
    elif kind == "xlsx":  # real spreadsheets hold real dates and numbers
        b = openpyxl.Workbook()
        for r in rows:
            b.active.append(r if len(r) == 1 else [r[0], d if "Date" in r[0] else t if "Total" in r[0] else r[1]])
        b.save(path)
    elif kind == "scan.pdf":
        picture(rows).save(path, resolution=130)
    else:
        picture(rows).save(path, quality=92)


def make(folder, count=30, seed=7, vendors=VENDORS):
    """Returns {path: (vendor, number, date, total)}."""
    rnd, truth = random.Random(seed), {}
    for i, kind in enumerate(KINDS[:count]):
        d = date(2026, 12, rnd.randint(1, 31)) if i % 3 else rnd.choice([date(2026, 11, 30), date(2027, 1, 1), date(2025, 12, 15)])
        v, n, t = vendors[i % len(vendors)], f"INV-{1000 + i * 37}", round(rnd.uniform(20, 90000), 2)
        layout = i % 4
        if kind in ("png", "jpg", "scan.pdf") and layout == 2:
            layout = 0
        where = folder / ("" if i % 2 else f"in {i % 4}"); where.mkdir(exist_ok=True)
        path = where / (f"scan.{kind}" if i in (4, 14) else f"doc{i:02}.{kind}")
        save(path, kind, LAYOUTS[layout](v, n, d, t), d, t)
        stamp = date(2026, 6, 1).toordinal() if d.month == 12 else date(2026, 12, 10).toordinal()
        os.utime(path, ((stamp - 719163) * 86400,) * 2)
        truth[path] = (v, n, d.isoformat(), f"{t:.2f}")
    return truth
