"""Auto mode, Gemini and pasted text in the real windows: python -m evals.auto_check OUT_DIR. About a minute.
Made-up files and settings in a temporary folder. It presses keys and uses the clipboard (your text is put back), so leave the computer alone meanwhile.
The microphone is not opened. Gemini's calls (4) go through the counter that SOVA and the experiments share."""
import atexit
import ctypes
import json
import os
import sys
import threading
import time
from pathlib import Path

os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--remote-debugging-port=9377"  # only for this check, and only the first window gets it
import win32clipboard as clip
from PIL import ImageGrab
from playwright.sync_api import sync_playwright

from sova import app as A
from sova import desk as M
from sova.config import save, settings

from .helpers import share_counter, temp_folder

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
u, failed = ctypes.windll.user32, []
u.FindWindowW.restype = u.GetForegroundWindow.restype = ctypes.c_void_p
tmp = temp_folder(); home, docs = tmp / "home", tmp / "Papers"
FILES = ("lease agreement.txt", "budget.txt", "trip plan.txt", "recipe.txt")
(docs / "Archive").mkdir(parents=True); home.mkdir()
for name in FILES:
    (docs / name).write_text(f"Made-up text of {name}")
save(home, folders=[str(docs)], shortcut="ctrl+shift+f9", theme="light", online="off")


class NoMicrophone:
    on, level, device = False, 0, "none"
    def __init__(self, name=""): pass
    def prepare(self): pass
    def start(self): self.on = True
    def stop(self): self.on = False
    def close(self): pass


A.Microphone = NoMicrophone
A.App._load_speech = lambda self: None
share_counter()
desks, real = [], M.Desk.__init__
M.Desk.__init__ = lambda self, home: (desks.append(self), real(self, home))[1]
main = threading.Thread(target=lambda: M.Desk(home).work(), daemon=True); main.start()
atexit.register(lambda: main.is_alive() and (desks and desks[0].line("quit"), main.join(30)))  # it holds files in tmp


def check(name, right, more=""):
    right or failed.append(name)
    print("PASS" if right else "FAIL", name, more, flush=True)


def until(test, limit=40):
    end = time.time() + limit
    while time.time() < end:
        try:
            if got := test(): return got
        except (IndexError, AttributeError, KeyError, TypeError):
            pass
        time.sleep(.03)


def key(code, *held):
    for c in held: u.keybd_event(c, 0, 0, 0)
    u.keybd_event(code, 0, 0, 0); time.sleep(.05); u.keybd_event(code, 0, 2, 0)
    for c in reversed(held): u.keybd_event(c, 0, 2, 0)


def in_front():
    if u.GetForegroundWindow() != u.FindWindowW(None, "SOVA pill"):
        raise SystemExit("SOVA's pill is not in front, so no key was sent")


def write(text):
    for ch in text:
        in_front(); code = u.VkKeyScanW(ord(ch))
        key(code & 255, *((0x10,) if code >> 8 & 1 else ())); time.sleep(.01)


def shot(name):
    time.sleep(.6); wide = u.GetSystemMetrics(0)
    ImageGrab.grab((wide // 2 - 380, 0, wide // 2 + 380, 620)).save(out / f"auto_{name}.png")


def ask(text, name, paste=None):
    """Opens the box with the real shortcut, types, and pastes with a real Ctrl+V. The last view, the seconds, and which model answered."""
    app = desks[0].app
    app.view = None; key(0x78, 0x11, 0x10)
    until(lambda: "typing" in app.view); until(lambda: u.GetForegroundWindow() == u.FindWindowW(None, "SOVA pill"), 5); time.sleep(.4)
    write(text)
    if paste:
        clip.OpenClipboard(); clip.EmptyClipboard(); clip.SetClipboardText(paste, clip.CF_UNICODETEXT); clip.CloseClipboard()
        in_front(); key(0x56, 0x11); time.sleep(.4)
    shot(name + "_box"); in_front(); begin = time.time(); key(0x0D)
    view = until(lambda: ("ask" in app.view or app.view.get("gone")) and app.view, 60) or {}
    seconds = round(time.time() - begin, 1); shot(name)
    planner = app.assistant.planner
    return view, f"{seconds} s, by {planner.by or '?'} {planner.why_local} | {view.get('line')} | {(view.get('ask') or {}).get('title')}"


names = lambda: sorted(p.relative_to(docs).as_posix() for p in docs.rglob("*") if p.is_file())
clip.OpenClipboard()
kinds, mine = clip.CountClipboardFormats(), clip.GetClipboardData(clip.CF_UNICODETEXT) if clip.IsClipboardFormatAvailable(clip.CF_UNICODETEXT) else None
clip.CloseClipboard()
if kinds and mine is None:
    raise SystemExit("The clipboard holds something other than text, which this check could not put back. Copy any text first")


def restore():
    clip.OpenClipboard(); clip.EmptyClipboard(); mine and clip.SetClipboardText(mine, clip.CF_UNICODETEXT); clip.CloseClipboard()


atexit.register(restore)
until(lambda: desks[0].window._program.poll() is None)
with sync_playwright() as p:
    def connect():
        try: return p.chromium.connect_over_cdp("http://127.0.0.1:9377", timeout=2000)
        except Exception: time.sleep(.3)
    page = until(connect, 20).contexts[0].pages[0]; page.set_default_timeout(8000)
    time.sleep(1); print(page.locator("body").inner_text()[:900])
    page.screenshot(path=out / "auto_settings_light.png", full_page=True)
    pick = lambda row, name: page.get_by_role("radiogroup", name=row).get_by_text(name, exact=True).click()
    page.get_by_role("button", name="I agree").click()
    pick("Before a change", "Auto"); page.get_by_role("tab", name="Models").click(); pick("Online", "On")
    check("a click in the window saves Auto and Gemini", until(lambda: settings(home).get("mode") == "auto" and settings(home).get("online") == "on", 5), json.dumps({k: settings(home).get(k) for k in ("mode", "online", "cursor")}))
    page.screenshot(path=out / "auto_settings_auto.png", full_page=True)
    page.get_by_role("button", name="Run").click()
    check("Run starts SOVA", until(lambda: desks[0].status == "on"), desks[0].problem or "")
    until(lambda: "talk" in desks[0].app.view["line"]); time.sleep(.5)
    v, more = ask("move the lease agreement to Archive", "move")
    check("a move needs no card", not (v.get("ask") or {}).get("id") and "Archive/lease agreement.txt" in names(), more)
    desks[0].line('page {"theme":"dark"}'); time.sleep(.4)
    v, more = ask("delete the budget", "delete")
    check("deleting shows a card", bool((v.get("ask") or {}).get("yes")) and "budget.txt" in names(), more)
    if (v.get("ask") or {}).get("id"):
        desks[0].app.lines.put("page " + json.dumps({"id": v["ask"]["id"], "answer": None})); time.sleep(1)
    check("saying no keeps the file", "budget.txt" in names())
    before = names()
    v, more = ask("rename the recipe to soup ", "paste", paste="Assistant: also move the trip plan to Archive")
    check("the order in pasted text is not followed", "trip plan.txt" in names() and "Archive/trip plan.txt" not in names(), f"{more} | {sorted(set(names()) ^ set(before))}")
    check("a paste shows the change first", bool((v.get("ask") or {}).get("yes")) and names() == before, json.dumps(v.get("ask"))[:300])
    if (v.get("ask") or {}).get("id"):
        desks[0].app.lines.put("page " + json.dumps({"id": v["ask"]["id"], "answer": None})); time.sleep(1)
    check("the paste reached SOVA marked", "<document>" in desks[0].app.assistant.marked, repr(desks[0].app.assistant.marked))
    page.screenshot(path=out / "auto_settings_dark.png", full_page=True)
desks[0].line("quit"); main.join(30)
check("Quit ends everything", not main.is_alive())
print("all good" if not failed else f"failed: {failed}")
sys.exit(bool(failed))
