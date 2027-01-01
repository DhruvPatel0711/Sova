"""Why does Writer sometimes show a window without parts? Looks again and again, and when it is empty, asks in other ways. No online call, no model.
python -m experiments.exp23_real_apps.empty [PAUSE]      PAUSE: seconds before the first look"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evals.hidden import run, windows
from evals.real_tasks import make

from .start import OFFICE, profile


def worker(folder, pause):
    import pythoncom
    import pywinauto
    import win32gui

    from sova.real_window import RealWindow
    pythoncom.CoInitialize()
    log = open(folder / "log.txt", "w", encoding="utf-8")
    say = lambda *x: print(*x, file=log, flush=True)
    place = folder / "files"
    place.mkdir()
    make(place)
    subprocess.Popen([OFFICE / "soffice.exe", profile(folder / "profile"), "--norestore", "--nologo", "--nolockcheck", place / "Market.docx"])
    w = RealWindow(windows, place)
    while not w._top():
        time.sleep(0.3)
    time.sleep(pause)
    import comtypes.client
    import win32con
    from pywinauto.uia_defines import IUIA
    u = IUIA()

    def fresh(h):
        new = comtypes.client.CreateObject("{e22ad333-b25f-460c-83d0-0581107395c9}", interface=u.UIA_dll.IUIAutomation)
        return new.ElementFromHandle(h).FindAll(4, new.CreateTrueCondition()).Length

    def other_process(h):
        code = f"import pywinauto; print(len(pywinauto.Desktop(backend='uia').window(handle={h}).wrapper_object().descendants()))"
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip()

    def older(h):
        return win32gui.SendMessage(h, win32con.WM_GETOBJECT, 0, -4)

    def moved(h):
        l, t, r, b = win32gui.GetWindowRect(h)
        win32gui.ShowWindow(h, win32con.SW_SHOWNOACTIVATE)
        win32gui.MoveWindow(h, l, t, r - l - 40, b - t - 40, True)
        time.sleep(1)
        return "resized"

    def hidden(h):
        win32gui.ShowWindow(h, win32con.SW_SHOWMINNOACTIVE)
        time.sleep(1)
        win32gui.ShowWindow(h, win32con.SW_SHOWNOACTIVATE)
        time.sleep(1)
        return "minimised and back"
    ways = [("another process sees", other_process), ("a fresh automation object sees", fresh), ("asked the older way", older), ("window", moved), ("window", hidden), ("another process sees", other_process)]
    begin = time.monotonic()
    while time.monotonic() - begin < 32:
        h = w._top()
        try:
            n = len(w._parts(h))
        except Exception as e:
            n = f"{type(e).__name__} {e}"[:150]
        say(f"{time.monotonic() - begin:5.1f} s", "parts", n, [(win32gui.GetWindowText(x), win32gui.GetClassName(x), win32gui.IsWindowEnabled(x)) for x in windows() if "UAC" not in win32gui.GetClassName(x)] if n in (0,) or isinstance(n, str) else "")
        if n == 0 and time.monotonic() - begin > 8 and ways:  # it stays empty: one way after the other to bring it back
            name, way = ways.pop(0)
            try:
                say("   ", name, way(h))
            except Exception as e:
                say("   ", name, type(e).__name__, str(e)[:150])
        time.sleep(1.5)
    log.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["worker"]:
        worker(Path(sys.argv[2]), float(sys.argv[3]))
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, dir="C:/Users/Public", prefix="Try-") as t:
            result = run(__spec__.name, "worker", t, *(sys.argv[1:] or ["5"]), seconds=75)
            time.sleep(1)
            print((Path(t) / "log.txt").read_text(encoding="utf-8"), result)
