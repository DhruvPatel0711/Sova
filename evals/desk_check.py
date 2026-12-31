"""Look at the SOVA window with a temporary settings folder: python -m evals.desk_check OUT_DIR. About 40 seconds, and it does not use keys or the mouse.
Runs and stops the real SOVA with the messages the buttons send, hides the window, and opens it again by starting SOVA a second time."""
import atexit
import ctypes
import json
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import ImageGrab

from sova import desk as M
from sova.config import save, settings

from .helpers import temp_folder

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
tmp = temp_folder(); home, u = tmp / "home", ctypes.windll.user32
u.FindWindowW.restype = u.GetForegroundWindow.restype = wintypes.HWND
(tmp / "Invoices").mkdir(); home.mkdir(); save(home, shortcut="ctrl+shift+f9")
main = threading.Thread(target=lambda: M.Desk(home).work(), daemon=True)
real, desks = M.Desk.__init__, []
M.Desk.__init__ = lambda self, home: (desks.append(self), real(self, home))[1]
main.start()
atexit.register(lambda: main.is_alive() and (desks and desks[0].line("quit"), main.join(30)))  # it holds files in tmp


def until(test, name, limit=40):
    end = time.time() + limit
    while time.time() < end:
        if desks and test(desks[0]):
            print("PASS", name)
            return True
        time.sleep(.05)
    print("FAIL", name, desks[0].status, desks[0].problem)


def handle():
    """Only the window of this check: another SOVA may be open."""
    pid, mine = desks[0].window._program.pid, []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        owner, text = wintypes.DWORD(), ctypes.create_unicode_buffer(50)
        u.GetWindowThreadProcessId(h, ctypes.byref(owner)); u.GetWindowTextW(h, text, 50)
        if owner.value == pid and text.value == "SOVA": mine.append(h)
        return True
    u.EnumWindows(each, 0)
    return mine[0]


def shot(name, wait=.7):
    time.sleep(wait)
    r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    ImageGrab.grab((r.left, r.top, r.right, r.bottom)).save(out / f"desk_{name}.png")


press = lambda **m: desks[0].line("page " + json.dumps(m))
until(lambda d: (home / "desk").exists() and d.window._program.poll() is None, "the window program runs")
time.sleep(3); h = handle()
shot("privacy"); press(agree=False)
print("PASS" if settings(home)["agreed"].startswith("no ") else "FAIL", "the answer to the privacy page is kept"); shot("empty")
desks[0].line("folder " + str(tmp / "Invoices")); shot("off")
for theme, colour in (("light", "grey"), ("dark", "titan"), ("light", "sierra")):
    press(theme=theme); press(colour=colour); shot(f"{theme}_{colour}")
press(run=True); shot("starting", .2)
until(lambda d: d.status == "on", "Run starts SOVA"); shot("on")
r = wintypes.RECT(); pill = u.FindWindowW(None, "SOVA pill"); u.GetWindowRect(pill, ctypes.byref(r)); ImageGrab.grab((r.left, r.top, r.right, r.bottom)).save(out / "desk_pill.png")
u.PostMessageW(h, 0x112, 0xF060, 0); time.sleep(.6)  # what the X sends
print("PASS" if not u.IsWindowVisible(h) and desks[0].status == "on" else "FAIL", "X hides the window and SOVA stays on")
name = M.call_sign(home); u.AllowSetForegroundWindow(-1); u.PostMessageW(0xFFFF, u.RegisterWindowMessageW(name), 0, 0); time.sleep(.6)
print("PASS" if u.IsWindowVisible(h) else "FAIL", "a second start opens the same window")
press(stop=True); until(lambda d: d.status == "off", "Stop ends it")
press(run=True); until(lambda d: d.status == "on", "Run works again")
programs = [desks[0].window._program, desks[0].app.window._program]
desks[0].line("quit"); main.join(30); time.sleep(1)
print("PASS" if not main.is_alive() and all(p.poll() is not None for p in programs) else "FAIL", "Quit ends everything")
print("PASS" if settings(home)["colour"] == "sierra" else "FAIL", "the style was saved")
