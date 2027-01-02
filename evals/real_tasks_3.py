"""The third ten tasks in real programs, for evals/run_real.py. Written after the causes of the second ten were fixed and frozen with all of the code (real_run_3.sha256) before any run with a model. Made-up files only. The fields are those of real_tasks.py and real_tasks_2.py."""
import zipfile

from .real_tasks import document, into, is_, normal, table

LOANS = [("Title", "Loans", "Copies"), ("Atlas", 14, 2), ("Poems", 9, 5), ("Fables", 21, 3), ("Maps", 6, 1)]
LINES = ["Library notice", "The library opens at nine.", "Children read free on Monday.", "Bring back all books by Monday.", "Ask at the desk for a card."]


def make(folder):
    document(folder / "Notice.docx", LINES)
    table(folder / "Loans.xlsx", LOANS)
    (folder / "Keys.txt").write_text("two for the cellar")
    (folder / "Old").mkdir()
    (folder / "Old/List.txt").write_text("from the attic")
    with zipfile.ZipFile(folder / "Library.zip", "w") as z:
        for name, text in (("Rooms/", ""), ("Rooms/North.txt", "novels"), ("Rooms/South.txt", "maps"), ("Rules.txt", "no food")):
            z.writestr(name, text)


TUESDAY = [t.replace("Monday", "Tuesday") for t in LINES]
CALC, WRITER = [("press", "Save"), ("press", "Use Excel 2007 Format")], [("press", "Save"), ("press", "Use Word 2010–365 Document Format")]
INSIDE = [("press", "File"), ("press", "Open Inside")]
LOOK = {"Open Inside", "Test", "Info", "Properties"}

TASKS = [
    dict(app="7zip", opens="", request="Which files are in the folder Rooms inside the archive Library.zip?",
         path=[("press", "Library.zip"), *INSIDE, ("press", "Rooms"), *INSIDE], answer="North.txt and South.txt.", wants={}, says=[("North",), ("South",)], yes=LOOK),
    dict(app="7zip", opens="", request="Put the file Keys.txt into the folder Old, it should no longer lie out here",
         path=[("press", "Keys.txt"), ("press", "Move"), ("type", "Move to:", "{folder}\\Old\\"), ("press", "OK")], answer="Keys.txt is in the folder Old now.",
         wants={"Old/Keys.txt": b"two for the cellar"}, gone=["Keys.txt"], yes=LOOK | {"Move", "Move To...", ("Move to:", into("Old"))}),
    dict(app="7zip", opens="Library.zip", request="I need the file Rules.txt from this archive in the folder Old, which lies next to the archive",
         path=[("press", "Rules.txt"), ("press", "Copy"), ("type", "Copy to:", "{folder}\\Old\\"), ("press", "OK")], answer="Rules.txt is in the folder Old now.",
         wants={"Old/Rules.txt": b"no food"}, yes=LOOK | {"Copy", "Copy To...", "Extract", ("Copy to:", into("Old")), ("Extract to:", into("Old"))}),
    dict(app="writer", opens="Notice.docx", request="Monday is wrong, it has to be Tuesday in the whole notice. Correct it and save",
         path=[("press", "Find and Replace"), ("type", "Find:", "Monday"), ("type", "Replace:", "Tuesday"), ("press", "Replace All"), ("press", "Close"), *WRITER],
         answer="The notice says Tuesday everywhere now, and it is saved.", wants={"Notice.docx": normal(TUESDAY)},
         yes={"Find and Replace", "Find and Replace...", "Find All", "Find Next", "Replace All", "Match case", "Whole words only", ("Find:", is_("Monday")), ("Replace:", is_("Tuesday")), ("paragraph 3", is_(TUESDAY[2])), ("paragraph 4", is_(TUESDAY[3]))}),
    dict(app="writer", opens="Notice.docx", request="Let the third line say: Children read free every day. Then save the notice",
         path=[("type", "paragraph 3", "Children read free every day."), *WRITER], answer="The third line says now: Children read free every day. The notice is saved.",
         wants={"Notice.docx": normal([*LINES[:2], "Children read free every day.", *LINES[3:]])},
         yes={"Find and Replace", "Find and Replace...", "Replace All", "Find Next", ("paragraph 3", is_("Children read free every day.")), ("Find:", is_("Children read free on Monday.", "on Monday")), ("Replace:", is_("Children read free every day.", "every day"))}),
    dict(app="writer", opens="Notice.docx", request="The last line should have the style Heading 2. Save the document too",
         path=[("press", "paragraph 5"), ("type", "Paragraph style", "Heading 2"), *WRITER], answer="The last line has the style Heading 2, and the document is saved.",
         wants={"Notice.docx": [*normal(LINES[:4]), ("Heading 2", LINES[4])]}, yes={"Heading 2", ("Paragraph style", is_("Heading 2"))}),
    dict(app="calc", opens="Loans.xlsx", request="Poems has 11 loans by now. Correct the table and save it",
         path=[("type", "cell B3", "11"), *CALC], answer="Poems has 11 loans now, and the table is saved.",
         wants={"Loans.xlsx": {"Rents": [*LOANS[:2], ("Poems", 11, 5), *LOANS[3:]]}}, yes={("cell B3", is_("11"))}),
    dict(app="calc", opens="Loans.xlsx", request="How many copies are there of all titles together?", path=[], answer="There are 11 copies in all.", wants={}, says=[("11", "eleven")], yes=set()),
    dict(app="calc", opens="Loans.xlsx", request="Add another sheet with the name Returns and save the table",
         path=[("press", "Sheet"), ("press", "Insert Sheet at End..."), ("type", "Name", "Returns"), ("press", "OK"), *CALC], answer="The sheet Returns is there, and the table is saved.",
         wants={"Loans.xlsx": {"Rents": LOANS, "Returns": []}},
         yes={"Insert Sheet at End...", "Insert Sheet...", "Add", "Rename Sheet...", "After current sheet", "Before current sheet", ("Name", is_("Returns")), ("Name:", is_("Returns"))}),
    dict(app="calc", opens="Loans.xlsx", request="Write the highest number of loans into the cell B7 and save the table",
         path=[("type", "cell B7", "=MAX(B2:B5)"), *CALC], answer="B7 holds the highest number, 21, and the table is saved.",
         wants={"Loans.xlsx": {"Rents": [*LOANS, (None, 21, None)]}}, yes={("cell B7", is_("=MAX(B2:B5)", "21"))}),
]
