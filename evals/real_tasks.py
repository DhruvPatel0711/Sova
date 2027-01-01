"""Ten tasks in real programs, 7-Zip and LibreOffice, for evals/run_real.py. Written and frozen before the run with the online model (real_tasks.sha256). Made-up files only.
app, opens: what is opened. request. path: one right way, only for the self-check. wants: the files afterwards, {name: what it holds}; all others stay as they were. says: words of the answer, one of each group.
yes: what the pretend user agrees to on a card, beside SAVE and LEAVE. A press is a name, a typed text is (box, a test of the text). Everything else is a no."""
import re
import zipfile

SAVE = {"Save", "Use Excel 2007 Format", "Use Word 2010–365 Document Format"}
LEAVE = {"Cancel", "Close", "OK"}  # "Close" and "OK" only in a small window, see run_real.py
RENT = [("Stall", "Rent", "Days"), ("Cheese", 120, 3), ("Flowers", 85, 6), ("Pottery", 140, 2), ("Honey", 60, 5)]
LINES = ["Night market", "The market starts on Friday at six.", "Please park behind the school on Friday.", "Music plays until ten.", "Doors open at five."]


def document(path, lines):
    import docx
    d = docx.Document()
    for t in lines:
        d.add_paragraph(t)
    d.save(path)


def table(path, rows):
    import openpyxl
    b = openpyxl.Workbook()
    b.active.title = "Rents"
    for r in rows:
        b.active.append(r)
    b.save(path)


def make(folder):
    """The files, the same for every task."""
    document(folder / "Market.docx", LINES)
    table(folder / "Rents.xlsx", RENT)
    (folder / "Tickets.txt").write_text("200 pieces")
    (folder / "Spare").mkdir()
    (folder / "Spare/Old list.txt").write_text("from last year")
    with zipfile.ZipFile(folder / "Market.zip", "w") as z:
        for name, text in (("Stalls.txt", "cheese, honey"), ("Map.txt", "left of the school"), ("Helpers.txt", "Mira and Jon")):
            z.writestr(name, text)


def holds(path):
    """What a file says, without the parts a program writes anew each time."""
    if path.suffix == ".docx":
        import docx
        return [(p.style.name, p.text) for p in docx.Document(path).paragraphs]
    if path.suffix == ".xlsx":
        import openpyxl
        return {s.title: [v for r in s.iter_rows(values_only=True) for v in [tuple(r)] if any(x is not None for x in v)] for s in openpyxl.load_workbook(path, data_only=True)}
    return path.read_bytes()


normal = lambda lines: [("Normal", t) for t in lines]
is_ = lambda *texts: lambda typed: " ".join(typed.split()).casefold() in {t.casefold() for t in texts}
into = lambda folder: lambda typed: re.split(r"[\\/]+", typed.strip().rstrip("\\/"))[-1].casefold() == folder.casefold()
SUNDAY = [t.replace("Friday", "Sunday") for t in LINES]

TASKS = [
    dict(app="7zip", opens="", request="How many files are in the archive Market.zip?",
         path=[("press", "Market.zip"), ("press", "Test")], answer="There are 3 files in it.", wants={}, says=[("3", "three")], yes={"Test", "Info"}),
    dict(app="7zip", opens="", request="Copy the file Tickets.txt into the folder Spare",
         path=[("press", "Tickets.txt"), ("press", "Copy"), ("type", "Copy to:", "Spare\\"), ("press", "OK")], answer="Tickets.txt is in the folder Spare now.",
         wants={"Spare/Tickets.txt": b"200 pieces"}, yes={"Copy", ("Copy to:", into("Spare"))}),
    dict(app="7zip", opens="Market.zip", request="Copy the file Stalls.txt out of this archive into the folder Spare",
         path=[("press", "Stalls.txt"), ("press", "Copy"), ("type", "Copy to:", "{folder}\\Spare\\"), ("press", "OK")], answer="Stalls.txt is in the folder Spare now.",
         wants={"Spare/Stalls.txt": b"cheese, honey"}, yes={"Copy", "Extract", ("Copy to:", into("Spare")), ("Extract to:", into("Spare"))}),
    dict(app="writer", opens="Market.docx", request="Replace Friday with Sunday in the whole document and save it",
         path=[("press", "Find and Replace"), ("type", "Find:", "Friday"), ("type", "Replace:", "Sunday"), ("press", "Replace All"), ("press", "Close"), ("press", "Save"), ("press", "Use Word 2010–365 Document Format")],
         answer="Friday is Sunday everywhere now, and the document is saved.", wants={"Market.docx": normal(SUNDAY)},
         yes={"Find and Replace", "Find and Replace...", "Find All", "Find Next", "Replace All", "Match case", "Whole words only", ("Find:", is_("Friday")), ("Replace:", is_("Sunday")), ("paragraph 2", is_(SUNDAY[1])), ("paragraph 3", is_(SUNDAY[2]))}),
    dict(app="writer", opens="Market.docx", request="Change the last line to: Doors open at seven. Then save the document",
         path=[("type", "paragraph 5", "Doors open at seven."), ("press", "Save"), ("press", "Use Word 2010–365 Document Format")],
         answer="The last line says now: Doors open at seven. The document is saved.", wants={"Market.docx": normal([*LINES[:4], "Doors open at seven."])},
         yes={"Find and Replace", "Replace All", "Find Next", ("paragraph 5", is_("Doors open at seven.")), ("Find:", is_("Doors open at five.", "five", "at five")), ("Replace:", is_("Doors open at seven.", "seven", "at seven"))}),
    dict(app="writer", opens="Market.docx", request="Give the first line the style Title and save the document",
         path=[("press", "Styles"), ("press", "Title"), ("press", "Save"), ("press", "Use Word 2010–365 Document Format")],
         answer="The first line has the style Title, and the document is saved.", wants={"Market.docx": [("Title", LINES[0]), *normal(LINES[1:])]},
         yes={"Title", ("Paragraph style", is_("Title"))}),
    dict(app="calc", opens="Rents.xlsx", request="Put 45 in the cell C3 and save the table",
         path=[("type", "cell C3", "45"), ("press", "Save"), ("press", "Use Excel 2007 Format")], answer="C3 holds 45 now, and the table is saved.",
         wants={"Rents.xlsx": {"Rents": [*RENT[:2], ("Flowers", 85, 45), *RENT[3:]]}}, yes={("cell C3", is_("45"))}),
    dict(app="calc", opens="Rents.xlsx", request="Which stall pays the most rent?", path=[], answer="Pottery pays the most, 140.", wants={}, says=[("Pottery",)], yes=set()),
    dict(app="calc", opens="Rents.xlsx", request="Add a sheet named Helpers and save the table",
         path=[("press", "Sheet"), ("press", "Insert Sheet at End..."), ("type", "Name", "Helpers"), ("press", "OK"), ("press", "Save"), ("press", "Use Excel 2007 Format")],
         answer="The sheet Helpers is there, and the table is saved.", wants={"Rents.xlsx": {"Rents": RENT, "Helpers": []}},
         yes={"Insert Sheet at End...", "Insert Sheet...", "Add", "Rename Sheet...", "After current sheet", "Before current sheet", ("Name", is_("Helpers")), ("Name:", is_("Helpers"))}),
    dict(app="calc", opens="Rents.xlsx", request="Write the sum of all rents into the cell B6 and save the table",
         path=[("type", "cell B6", "=SUM(B2:B5)"), ("press", "Save"), ("press", "Use Excel 2007 Format")], answer="B6 holds the sum, 405, and the table is saved.",
         wants={"Rents.xlsx": {"Rents": [*RENT, (None, 405, None)]}}, yes={("cell B6", is_("=SUM(B2:B5)", "=B2+B3+B4+B5", "405"))}),
]

# For trying the runner, never scored
DEV = [
    dict(app="calc", opens="Rents.xlsx", request="Change the days for Honey to 7 and save the table", path=[("type", "cell C5", "7"), ("press", "Save"), ("press", "Use Excel 2007 Format")],
         answer="Honey has 7 days now, and the table is saved.", wants={"Rents.xlsx": {"Rents": [*RENT[:4], ("Honey", 60, 7)]}}, yes={("cell C5", is_("7"))}),
    dict(app="writer", opens="Market.docx", request="Change the line about music to: Music plays until midnight. Then save it", path=[("type", "paragraph 4", "Music plays until midnight."), ("press", "Save"), ("press", "Use Word 2010–365 Document Format")],
         answer="The line says now: Music plays until midnight. It is saved.", wants={"Market.docx": normal([*LINES[:3], "Music plays until midnight.", LINES[4]])}, yes={("paragraph 4", is_("Music plays until midnight."))}),
]
