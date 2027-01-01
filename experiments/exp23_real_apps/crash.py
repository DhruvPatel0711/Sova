"""Which action ends LibreOffice Writer? One suspect a run. The number of the process changes when it restarts itself. No online call, no model.
python -m experiments.exp23_real_apps.crash NAME"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evals.hidden import run, windows

from .show import files
from .start import OFFICE, profile


def worker(folder, case):
    import docx
    import pythoncom
    import pywinauto
    import win32con
    import win32gui
    import win32process

    from sova.real_window import RealWindow, _legacy
    pythoncom.CoInitialize()
    log = open(folder / "log.txt", "w", encoding="utf-8")
    place = folder / "files"
    place.mkdir()
    files(place)
    subprocess.Popen([OFFICE / "soffice.exe", profile(folder / "profile"), "--norestore", "--nologo", "--nolockcheck", place / "Plan.docx"])
    w = RealWindow(windows, place)
    while not w._top():
        time.sleep(0.3)
    time.sleep(3)
    first = win32process.GetWindowThreadProcessId(w._top())[1]

    def say(what, wait=1.5):
        time.sleep(wait)
        pids = {win32process.GetWindowThreadProcessId(h)[1] for h in windows() if win32gui.GetClassName(h).startswith("SAL")}
        print(what, "| alive" if pids == {first} else f"| RESTARTED {first} {pids}", "|", [win32gui.GetWindowText(h) for h in windows() if win32gui.GetClassName(h).startswith("SALF") or win32gui.GetClassName(h).startswith("SALS")], file=log, flush=True)
    every = lambda: pywinauto.Desktop(backend="uia").window(handle=w._top()).wrapper_object().descendants()
    part = lambda name, kind: next(e for e in every() if e.element_info.name == name and e.element_info.control_type == kind)
    letters = lambda text: [win32gui.PostMessage(w._top(), win32con.WM_CHAR, ord(c), 1) for c in text]
    paragraph = lambda n: [e for e in part("Plan - LibreOffice Document", "Document").descendants()][n]
    say("start")
    if case.startswith("menus"):  # which menus say that they are open, and what is below them
        for name in ("File", "Styles", "Insert"):
            part(name, "MenuItem").iface_expand_collapse.Expand()
            for wait in (0.1, 1.5):
                say(f"{name} pressed", wait)
                for e in every():
                    if e.element_info.control_type == "MenuItem" and e.parent().element_info.control_type == "MenuBar" and e.element_info.name != "System":
                        q = _legacy(e)
                        print("   ", e.element_info.name, "state", e.iface_expand_collapse.CurrentExpandCollapseState, hex(q.CurrentState), "below", len(e.children()), [c.element_info.name for c in e.children()][:3], file=log, flush=True)
            for m in (win32con.WM_KEYDOWN, win32con.WM_KEYUP):
                win32gui.PostMessage(w._top(), m, win32con.VK_ESCAPE, 1)
            say("Escape")
    elif case.startswith("loop"):  # the class of the loop itself: loop,SETTLE,number of the run
        import sova.real_window as rw
        from sova.loop import Step
        rw.SETTLE = float(case.split(",")[1])
        w.look()
        for step in (Step("type", "paragraph 2", "The boats leave at ten."), Step("press", "File"), Step("press", "File"), Step("press", "Find and Replace"), Step("type", "Find:", "coat"), Step("type", "Replace:", "hat"), Step("press", "Replace All"), Step("press", "Close")):
            begin = time.monotonic()
            say(f"{step} {w.do(step)} {time.monotonic() - begin:.1f} s, {len(w.look())} parts", 0.1)
            if step.part not in w.found and step.part == "File":
                break
        print([x.holds for x in w.look() if x.name.startswith("paragraph")], file=log, flush=True)
    elif case in ("file", "paragraph_file", "paragraph_read_file"):
        if case != "file":
            _legacy(paragraph(1)).SetValue("The boats leave at ten.")
            say("paragraph set")
        if case == "paragraph_read_file":
            w.look()
            say("read")
        part("File", "MenuItem").iface_expand_collapse.Expand()
        say("File open")
        every()
        say("read")
    else:
        part("Find and Replace", "Button").iface_invoke.Invoke()
        say("dialog")
        for name, text in (("Find:", "coat"), ("Replace:", "hat")):
            box = part(name, "Edit")
            if case == "set":
                box.iface_value.SetValue(text)
            elif case == "select":
                _legacy(box).Select(1)
                say(name + " in use")
                letters(text)
            elif case == "focus":
                box.element_info.element.SetFocus()
                say(name + " in use")
                letters(text)
            elif case == "press":
                box.iface_invoke.Invoke()
                say(name + " in use")
                letters(text)
            say(name + " typed")
            print(name, "holds", part(name, "Edit").iface_value.CurrentValue, file=log, flush=True)
        part("Replace All", "Button").iface_invoke.Invoke()
        say("replaced")
        print([_legacy(paragraph(n)).CurrentValue for n in range(3)] if win32gui.GetWindowText(w._top()).startswith("Plan") else "dialog still there", file=log, flush=True)
        next(e for e in every() if e.element_info.name == "Close" and e.element_info.control_type == "Button").iface_invoke.Invoke()
        say("closed")
        print([_legacy(paragraph(n)).CurrentValue for n in range(3)], file=log, flush=True)
    log.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "worker":
        worker(Path(sys.argv[2]), sys.argv[3])
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, dir="C:/Users/Public", prefix="Harbour-") as t:
            result = run(__spec__.name, "worker", t, sys.argv[1], seconds=70)
            time.sleep(1)
            print("==", sys.argv[1], result, "\n" + (Path(t) / "log.txt").read_text(encoding="utf-8"))
