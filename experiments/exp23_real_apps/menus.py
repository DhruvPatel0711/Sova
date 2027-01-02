"""Can the menus of an older Windows program be read and used without opening them on a screen? 7-Zip, hidden, made-up files, no model.
python -m experiments.exp23_real_apps.menus"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evals.hidden import run, windows
from evals.real_tasks_2 import make

from .start import ZIP


def worker(folder):
    import ctypes

    import pythoncom
    import win32con
    import win32gui

    from sova.loop import Step
    from sova.real_window import RealWindow
    pythoncom.CoInitialize()
    log = open(folder / "log.txt", "w", encoding="utf-8")
    say = lambda *x: print(*x, file=log, flush=True)
    place = folder / "files"
    place.mkdir()
    make(place)
    subprocess.Popen([ZIP, place])
    w = RealWindow(windows, place)
    while not w._top():
        time.sleep(0.3)
    time.sleep(3)
    w.look()
    say("chosen:", w.do(Step("press", "Bakery.zip")))
    h = w._top()
    u = ctypes.windll.user32
    u.GetMenu.restype = u.GetSubMenu.restype = ctypes.c_void_p
    u.GetSubMenu.argtypes = u.GetMenuItemID.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    u.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]
    u.GetMenuState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]

    def name(m, n):
        b = ctypes.create_unicode_buffer(300)
        u.GetMenuStringW(m, n, b, 300, 0x400)
        return b.value
    bar = u.GetMenu(h)
    say("bar", bar, [name(bar, n) for n in range(u.GetMenuItemCount(bar))])
    inside = None
    for n in range(u.GetMenuItemCount(bar)):
        m = u.GetSubMenu(bar, n)
        win32gui.SendMessage(h, win32con.WM_INITMENUPOPUP, m, n)
        items = [(name(m, i), u.GetMenuItemID(m, i), u.GetMenuState(m, i, 0x400)) for i in range(u.GetMenuItemCount(m))]
        say(name(bar, n), items)
        inside = inside or next((i[1] for i in items if "Inside" in i[0]), None)
    win32gui.PostMessage(h, win32con.WM_COMMAND, inside, 0)
    time.sleep(2)
    w._at = 0
    say("after Open Inside", inside, w.title, [tuple(p) for p in w.look()])
    log.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["worker"]:
        worker(Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, dir="C:/Users/Public", prefix="Try-") as t:
            result = run(__spec__.name, "worker", t, seconds=40)
            time.sleep(1)
            print((Path(t) / "log.txt").read_text(encoding="utf-8"), result)
