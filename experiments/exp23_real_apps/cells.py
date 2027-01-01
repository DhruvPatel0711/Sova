"""How can a cell of Calc be read and filled, without a key? No online call, no model.
python -m experiments.exp23_real_apps.cells       on the hidden desktop, a made-up file in a temporary folder"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evals.hidden import run, windows

from .start import OFFICE, profile


def worker(folder):
    import openpyxl
    import pythoncom
    import pywinauto
    import pywinauto.uia_defines as d
    import win32con
    import win32gui
    from comtypes import automation
    pythoncom.CoInitialize()
    log = open(folder / "log.txt", "w", encoding="utf-8")
    say = lambda *x: (print(*x, file=log), log.flush())
    b = openpyxl.Workbook()
    b.active.title = "Boats"
    for r in (("Boat", "Length"), ("Lark", 12), ("Heron", 9)):
        b.active.append(r)
    b.save(folder / "Harbour.xlsx")
    subprocess.Popen([OFFICE / "soffice.exe", profile(folder / "profile"), "--norestore", "--nologo", "--nolockcheck", folder / "Harbour.xlsx"])
    main = lambda: next((h for h in windows() if "Calc" in win32gui.GetWindowText(h)), None)
    while not main():
        time.sleep(0.3)
    time.sleep(3)
    w = lambda: pywinauto.Desktop(backend="uia").window(handle=main()).wrapper_object()
    legacy = lambda e: d.get_elem_interface(e.element_info.element, "LegacyIAccessible")

    def attempt(name, work):
        begin = time.monotonic()
        try:
            out = work()
        except Exception as x:
            out = f"{type(x).__name__} {x}"[:250]
        say(f"{name}: {out!r} ({(time.monotonic() - begin) * 1000:.0f} ms)")

    table = next(e for e in w().descendants(control_type="Table"))
    acc = legacy(table).GetIAccessible()
    say("IAccessible", acc)
    attempt("children", lambda: acc.accChildCount)
    attempt("selection", lambda: [(s.GetElement(i).CurrentName, s.GetElement(i).CurrentControlType) for s in [legacy(table).GetCurrentSelection()] for i in range(s.Length)])

    def child(n):
        c = acc.accChild(n)
        from comtypes.gen.Accessibility import IAccessible
        c = c.QueryInterface(IAccessible)
        return c.accName(0), c.accValue(0), c.accDescription(0)
    for n in (1, 2, 3, 1025, 16385):
        attempt(f"accChild({n})", lambda: child(n))
    r = table.rectangle()
    from pywinauto.uia_defines import IUIA
    from ctypes.wintypes import tagPOINT
    attempt("rectangle", lambda: (r.left, r.top, r.right, r.bottom))
    for x, y in ((60, 30), (150, 45), (60, 45)):
        def at():
            e = IUIA().iuia.ElementFromPoint(tagPOINT(r.left + x, r.top + y))
            q = e.GetCurrentPattern(10018).QueryInterface(IUIA().UIA_dll.IUIAutomationLegacyIAccessiblePattern)
            return e.CurrentName, e.CurrentControlType, q.CurrentValue, q.CurrentDescription
        attempt(f"from the point {x},{y}", at)

    def bar():
        return [(e.element_info.control_type, e.element_info.name, legacy(e).CurrentValue, legacy(e).CurrentRole) for e in next(e for e in w().descendants(control_type="ToolBar") if e.element_info.name == "Formula Tool Bar").descendants()]
    attempt("formula bar", bar)

    from comtypes.gen.Accessibility import IAccessible
    cell = lambda row, col: acc.accChild((row - 1) * 16384 + col).QueryInterface(IAccessible)

    def put(row, col, text):
        c = cell(row, col)
        c._IAccessible__com__set_accValue(0, text) if hasattr(c, "_IAccessible__com__set_accValue") else c.accValue.__setitem__(0, text)
        time.sleep(0.3)
        return cell(row, col).accName(0), cell(row, col).accValue(0)
    attempt("value into B3", lambda: put(3, 2, "77"))

    def select(row, col, text):
        cell(row, col).accSelect(3, 0)  # take the focus and the selection
        time.sleep(0.3)
        here = bar()[5][2]
        for c in text + "\r":
            win32gui.PostMessage(main(), win32con.WM_CHAR, ord(c), 1)
        time.sleep(0.5)
        return here, cell(row, col).accValue(0)
    attempt("choose A4 and send letters", lambda: select(4, 1, "Wren"))
    attempt("save", lambda: next(e for e in w().descendants(control_type="SplitButton") if e.element_info.name == "Save").iface_invoke.Invoke())
    time.sleep(2)
    for h in windows():
        say("window", win32gui.GetWindowText(h), win32gui.GetClassName(h))
        if win32gui.GetClassName(h) == "SALSUBFRAME":
            for e in pywinauto.Desktop(backend="uia").window(handle=h).wrapper_object().descendants():
                e.element_info.name and say("   ", e.element_info.control_type, e.element_info.name)
            attempt("keep the format", lambda: next(e for e in pywinauto.Desktop(backend="uia").window(handle=h).wrapper_object().descendants(control_type="Button") if "Excel" in e.element_info.name).iface_invoke.Invoke())
    time.sleep(2)
    say("file", [[c.value for c in r] for r in openpyxl.load_workbook(folder / "Harbour.xlsx").active.iter_rows()])
    log.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["worker"]:
        worker(Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            result = run(__spec__.name, "worker", t, seconds=75, name="SovaCells")
            time.sleep(1)
            print((Path(t) / "log.txt").read_text(encoding="utf-8"), "\nexit, seen on the user's desktop:", result)
