"""Ask again and Put files back in the real windows: python -m evals.again_check. About 30 seconds.
It never moves the mouse: it presses buttons directly, as SOVA does. Keys go only to SOVA's own pill. Made-up files. No model, microphone, speech or online call."""
import ctypes
import queue
import sys
import threading
import time
from ctypes import wintypes

ctypes.windll.shcore.SetProcessDpiAwareness(2)
import win32gui
import win32process
from pywinauto import Desktop
from pywinauto.uia_defines import NoPatternInterfaceError

from sova import app as APP
from sova import assistant as A
from sova import desk as M
from sova.config import save
from sova.safety import Folders
from sova.store import Store
from sova.tools import Session
from sova.window.build import ready
from tests.test_assistant import FakePlanner, move

from .helpers import temp_folder

tmp = temp_folder(); docs, home, bad = tmp / "Documents", tmp / "home", []
(docs / "Flat").mkdir(parents=True); home.mkdir(); (docs / "lease.txt").write_text("x"); (docs / "gas.txt").write_text("y")
save(home, shortcut="ctrl+shift+f9", online="off", folders=[str(docs)])
u = ctypes.windll.user32


def check(good, name):
    print("PASS" if good else "FAIL", name, flush=True)
    good or bad.append(name)


def until(test, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if found := test():
            return found
        time.sleep(.05)


# Two finished moves, so that the history has something to act on.
views, planner = queue.Queue(), FakePlanner()
before = A.Assistant(lambda: Session(Folders([docs], [home]), Store(home / "log.db")), planner, views.put); before.start()
for name in ("lease", "gas"):
    planner.next.append(move(name, "flat")); before.say(f"move the {name} to flat", "typed")
    while not (v := views.get(timeout=20)) or not v.get("ask"): pass
    before.answer(v["ask"]["id"], "yes")
    before._words.join()
before.quit(); before.wait()


class Deaf:
    device, on, level = "none", False, 0
    def __init__(self, *a): pass
    def stop(self): pass
    prepare = start = close = stop


APP.Microphone, APP.App._load_speech, APP.Planner.warm = Deaf, lambda self: None, lambda self: None
sent = []
APP.Assistant.say = lambda self, text, *a: (sent.append(text), self._show(None))
ready()
desks, real = [], M.Desk.__init__
M.Desk.__init__ = lambda self, home: (desks.append(self), real(self, home))[1]
main = threading.Thread(target=lambda: M.Desk(home).work(), daemon=True); main.start()


def window(title, program):
    """Only the windows of this check: another SOVA may be open."""
    found = []
    win32gui.EnumWindows(lambda h, _: win32gui.GetWindowText(h) == title and win32process.GetWindowThreadProcessId(h)[1] == program._program.pid and found.append(h) or True, None)
    return found and found[0]


def click(h, name):
    """Press the button with this name directly. The user's mouse stays where it is."""
    parts = lambda: [p for p in Desktop(backend="uia").window(handle=h).descendants() if p.window_text() == name and p.rectangle().width()]
    part = until(parts)
    if not part:
        return check(False, f"“{name}” is there")
    for p in part:  # the words on a button have the same name, but cannot be pressed
        try:
            return p.iface_invoke.Invoke()
        except NoPatternInterfaceError:
            continue
    check(False, f"“{name}” can be pressed")


def typed(pill, word, name):
    """The user types at once, without a click on the pill. Nothing is typed when another window has the keyboard.
    Windows may give the pill the keyboard only after a real click, so without it this part is not checked, and that is no failure."""
    time.sleep(.8)
    if win32gui.GetForegroundWindow() != pill:
        return print("NOT CHECKED", f"{name}: Windows did not give the pill the keyboard without a real click", flush=True)
    sent.clear()
    for c in (*word.upper().encode(), 13):
        u.keybd_event(c, 0, 0, 0); u.keybd_event(c, 0, 2, 0); time.sleep(.02)
    until(lambda: sent, 2)
    check(sent == [word], f"{name}: the typed word arrives {sent}")
    return sent == [word]


try:
    until(lambda: desks and hasattr(desks[0], "window") and hasattr(desks[0].window, "_program"))
    desk = until(lambda: window("SOVA", desks[0].window)); time.sleep(3)
    desks[0].line('page {"run": true}'); check(until(lambda: desks[0].status == "on", 40), "SOVA is on")
    pill = until(lambda: window("SOVA pill", desks[0].app.window)); time.sleep(1)
    click(desk, "History"); time.sleep(.5)
    entry = next(p for p in Desktop(backend="uia").window(handle=desk).descendants(control_type="Button") if "move the lease to flat" in p.window_text())
    click(desk, entry.window_text())
    click(desk, "Ask again")
    if not typed(pill, "one", "pill closed"):
        desks[0].app.assistant.stop(); time.sleep(.6)
    click(desk, "Ask again"); time.sleep(.8)
    for _ in range(2):
        click(desk, "Ask again"); time.sleep(.8)
    if not typed(pill, "two", "pill open already"):
        desks[0].app.assistant.stop(); time.sleep(.6)
    click(desk, "Put files back"); click(pill, "Put 1 file back")
    check(until(lambda: (docs / "lease.txt").exists()) and (docs / "Flat" / "gas.txt").exists(), "the older file goes back, the newer one stays")
finally:
    desks[0].line("quit"); main.join(30)
    check(not main.is_alive(), "Quit ends everything")
sys.exit(bool(bad))
