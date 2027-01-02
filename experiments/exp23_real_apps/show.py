"""What the loop sees in the real windows (sova/real_window.py), and what some steps do. No online call, no model.
python -m experiments.exp23_real_apps.show 7zip|writer|calc [step ...]      a step is a name to press, or NAME=TEXT to type"""
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from evals.hidden import run, windows
from sova.loop import Step, shown
from sova.real_window import RealWindow

from .start import OFFICE, ZIP, profile


def files(folder):
    import docx
    import openpyxl
    d = docx.Document()
    for t in ("Harbour festival", "The boats leave at nine.", "Bring a warm coat.", "A long one. " * 30, "The end."):
        d.add_paragraph(t)
    d.save(folder / "Plan.docx")
    b = openpyxl.Workbook()
    b.active.title = "Boats"
    for r in (("Boat", "Length"), ("Lark", 12), ("Heron", 9)):
        b.active.append(r)
    b.save(folder / "Boats.xlsx")
    (folder / "Crew.txt").write_text("Ada")
    (folder / "Backup").mkdir()
    with zipfile.ZipFile(folder / "Harbour.zip", "w") as z:
        z.writestr("Tide table.txt", "high at six")
        z.writestr("Crew.txt", "Ada")


def worker(folder, app, *steps):
    import pythoncom
    pythoncom.CoInitialize()
    log = open(folder / "log.txt", "w", encoding="utf-8")
    say = lambda *x: (print(*x, file=log), log.flush())
    place = folder / "files"
    place.mkdir()
    files(place)
    subprocess.Popen([ZIP, place] if app == "7zip" else [OFFICE / "soffice.exe", profile(folder / "profile"), "--norestore", "--nologo", "--nolockcheck", place / ("Plan.docx" if app == "writer" else "Boats.xlsx")])
    w = RealWindow(windows, place)
    while not w._top():
        time.sleep(0.3)
    time.sleep(3)
    for s in [None, *steps]:
        if s and s != "RAW":
            name, _, text = s.partition("=")
            step = Step("type", name, text) if "=" in s else Step("press", name)
            begin = time.monotonic()
            say("\n>>", step, "| card says: " + w.warns(step) if w.warns(step) else "", "| only opens" if w.opens(step) else "", "| took:", w.do(step), f"{time.monotonic() - begin:.1f} s")
        if s == "RAW":
            import pywinauto
            from sova.real_window import _legacy
            for e in pywinauto.Desktop(backend="uia").window(handle=w._top()).wrapper_object().descendants():
                q = _legacy(e)
                e.element_info.control_type == "ToolBar" or say("raw", e.element_info.control_type, repr(e.element_info.name), e.element_info.visible, e.element_info.enabled, q.CurrentRole, repr(q.CurrentValue), repr(q.CurrentDescription))
            continue
        begin = time.monotonic()
        text = shown(w.title, w.look())[0]
        say(f"{len(text)} letters, {time.monotonic() - begin:.1f} s\n{text}")
    import docx
    import openpyxl
    say("file:", [(p.style.name, p.text) for p in docx.Document(place / "Plan.docx").paragraphs], [(x.title, [[c.value for c in r] for r in x.iter_rows()]) for x in openpyxl.load_workbook(place / "Boats.xlsx")])
    log.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, dir="C:/Users/Public", prefix="Harbour-") as t:
            result = run(__spec__.name, "worker", t, *sys.argv[1:], seconds=80)
            time.sleep(1)
            print((Path(t) / "log.txt").read_text(encoding="utf-8") if (Path(t) / "log.txt").exists() else "no log")
            print("exit, seen on the user's desktop:", result)
