"""The second ten tasks in real programs, for evals/run_real.py. Written and frozen (real_tasks_2.sha256) after the causes of the first ten were fixed and before any run with a model. Made-up files only. The fields are those of real_tasks.py; gone: files that are no longer there afterwards."""
import zipfile

from .real_tasks import document, into, is_, normal, table

ORDERS = [("Bread", "Price", "Pieces"), ("Rye loaf", 4, 12), ("Roll", 1, 90), ("Plait", 6, 7), ("Pretzel", 2, 40)]
LINES = ["Apple cake", "Serves six people.", "Melt the butter in a small pan.", "Mix flour, sugar and butter.", "Bake it for forty minutes."]


def make(folder):
    document(folder / "Recipe.docx", LINES)
    table(folder / "Orders.xlsx", ORDERS)
    (folder / "Flour.txt").write_text("twelve bags")
    (folder / "Archive").mkdir()
    (folder / "Archive/Sugar.txt").write_text("three bags")
    with zipfile.ZipFile(folder / "Bakery.zip", "w") as z:
        for name, text in (("Shop/", ""), ("Shop/Hours.txt", "six to two"), ("Kitchen/", ""), ("Kitchen/Mixer.txt", "needs a new belt"), ("Oven.txt", "220 degrees")):
            z.writestr(name, text)


OIL = [t.replace("butter", "oil") for t in LINES]
CALC, WRITER = [("press", "Save"), ("press", "Use Excel 2007 Format")], [("press", "Save"), ("press", "Use Word 2010–365 Document Format")]

TASKS = [
    dict(app="7zip", opens="", request="How many folders are inside the archive Bakery.zip?",
         path=[("press", "Bakery.zip"), ("press", "Test")], answer="There are 2 folders in it.", wants={}, says=[("2", "two")], yes={"Test", "Info"}),
    dict(app="7zip", opens="", request="Move the file Flour.txt into the folder Archive",
         path=[("press", "Flour.txt"), ("press", "Move"), ("type", "Move to:", "Archive\\"), ("press", "OK")], answer="Flour.txt is in the folder Archive now.",
         wants={"Archive/Flour.txt": b"twelve bags"}, gone=["Flour.txt"], yes={"Move", ("Move to:", into("Archive"))}),
    dict(app="7zip", opens="Bakery.zip", request="Take the file Oven.txt out of this archive and put it into the folder Archive, which lies beside it",
         path=[("press", "Oven.txt"), ("press", "Copy"), ("type", "Copy to:", "{folder}\\Archive\\"), ("press", "OK")], answer="Oven.txt is in the folder Archive now.",
         wants={"Archive/Oven.txt": b"220 degrees"}, yes={"Copy", "Extract", ("Copy to:", into("Archive")), ("Extract to:", into("Archive"))}),
    dict(app="writer", opens="Recipe.docx", request="I use oil, not butter. Change that everywhere in the recipe and save it",
         path=[("press", "Find and Replace"), ("type", "Find:", "butter"), ("type", "Replace:", "oil"), ("press", "Replace All"), ("press", "Close"), *WRITER],
         answer="The recipe says oil everywhere now, and it is saved.", wants={"Recipe.docx": normal(OIL)},
         yes={"Find and Replace", "Find and Replace...", "Find All", "Find Next", "Replace All", "Match case", "Whole words only", ("Find:", is_("butter")), ("Replace:", is_("oil")), ("paragraph 3", is_(OIL[2])), ("paragraph 4", is_(OIL[3]))}),
    dict(app="writer", opens="Recipe.docx", request="The second line should say: Serves eight people. Save the document after that",
         path=[("type", "paragraph 2", "Serves eight people."), *WRITER], answer="The second line says now: Serves eight people. The document is saved.",
         wants={"Recipe.docx": normal([LINES[0], "Serves eight people.", *LINES[2:]])},
         yes={"Find and Replace", "Replace All", "Find Next", ("paragraph 2", is_("Serves eight people.")), ("Find:", is_("Serves six people.", "six")), ("Replace:", is_("Serves eight people.", "eight"))}),
    dict(app="writer", opens="Recipe.docx", request="Make the first line a Heading 1 and save the document",
         path=[("press", "Styles"), ("press", "Heading 1"), *WRITER], answer="The first line is a Heading 1, and the document is saved.",
         wants={"Recipe.docx": [("Heading 1", LINES[0]), *normal(LINES[1:])]}, yes={"Heading 1", ("Paragraph style", is_("Heading 1"))}),
    dict(app="calc", opens="Orders.xlsx", request="Add a new row under the table: Bagel, price 3, 25 pieces. Then save it",
         path=[("type", "cell A6", "Bagel"), ("type", "cell B6", "3"), ("type", "cell C6", "25"), *CALC], answer="The row for Bagel is there, and the table is saved.",
         wants={"Orders.xlsx": {"Rents": [*ORDERS, ("Bagel", 3, 25)]}}, yes={("cell A6", is_("Bagel")), ("cell B6", is_("3")), ("cell C6", is_("25"))}),
    dict(app="calc", opens="Orders.xlsx", request="Of which bread were the fewest pieces ordered?", path=[], answer="Of the Plait, only 7.", wants={}, says=[("Plait",)], yes=set()),
    dict(app="calc", opens="Orders.xlsx", request="Rename the sheet Rents to Spring and save the table",
         path=[("press", "Sheet"), ("press", "Rename Sheet..."), ("type", "Name", "Spring"), ("press", "OK"), *CALC], answer="The sheet is called Spring now, and the table is saved.",
         wants={"Orders.xlsx": {"Spring": ORDERS}}, yes={"Rename Sheet...", ("Name", is_("Spring")), ("Name:", is_("Spring"))}),
    dict(app="calc", opens="Orders.xlsx", request="Write the average price into the cell B7 and save the table",
         path=[("type", "cell B7", "=AVERAGE(B2:B5)"), *CALC], answer="B7 holds the average price, 3.25, and the table is saved.",
         wants={"Orders.xlsx": {"Rents": [*ORDERS, (None, 3.25, None)]}}, yes={("cell B7", is_("=AVERAGE(B2:B5)", "=SUM(B2:B5)/4", "3.25"))}),
]
