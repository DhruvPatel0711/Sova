"""Press the new parts of the real SOVA window: python -m evals.settings_check OUT_DIR. About a minute, with a temporary settings folder.
The clicks happen inside the page, so the real mouse stays where it is. Keys go to a pretend store, never to the user's own, and nothing can go online."""
import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--remote-debugging-port=9377"  # only for this check, and only the first window gets it
ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import ImageGrab
from playwright.sync_api import sync_playwright

from sova import desk as M
from sova import keys, online
from sova.config import save, settings
from tests.conftest import PretendStore

from .helpers import temp_folder

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
tmp = temp_folder(); home, begin = tmp / "home", time.time()
(tmp / "Invoices").mkdir(); home.mkdir(); save(home, shortcut="ctrl+shift+f9", folders=[str(tmp / "Invoices")])
(home / "browser").mkdir(); (home / "browser" / "Cookies").write_text("made up")
gate = online.Gate(home / "online.db"); gate.db.executemany("insert into calls (time, model, tokens, status) values (?, 'm', 5, 200)", [(time.time() - d * 86400,) for d in (0, 3, 40)]); gate.db.close()
online.ROOT = home  # never the user's own .env
keys.win32cred, sent = PretendStore(), []
online.post = online.send = lambda *a, **k: (sent.append(1), (_ for _ in ()).throw(OSError("blocked by this check")))[1]
desks, real, bad = [], M.Desk.__init__, 0
M.Desk.__init__ = lambda self, home: (desks.append(self), real(self, home))[1]
main = threading.Thread(target=lambda: M.Desk(home).work(), daemon=True); main.start()


def until(test, limit=20):
    end = time.time() + limit
    while time.time() < end:
        if found := test():
            return found
        time.sleep(.05)


def check(name, good, more=""):
    global bad
    bad += not good
    print("PASS" if good else "FAIL", name, "" if good else more, flush=True)


try:
    with sync_playwright() as p:
        def connect():
            try: return p.chromium.connect_over_cdp("http://127.0.0.1:9377", timeout=2000)
            except Exception: time.sleep(.3)
        page = until(connect).contexts[0].pages[0]; page.set_default_timeout(6000)
        button = lambda name, **k: page.get_by_role("button", name=name, **k)
        shot = lambda name: (page.wait_for_timeout(250), page.screenshot(path=out / f"settings_{name}.png"))
        tab = lambda name: page.get_by_role("tab", name=name).click()
        page.get_by_role("heading", name="Your privacy").wait_for(); shot("privacy")
        button("I agree").click()
        check("I agree is saved", until(lambda: M.agreed(settings(home)), 5))
        desks[0].line('page {"theme":"light"}'); tab("History"); shot("tab_history"); rows = []
        for name in ("Access", "Voice", "Models", "Keys", "Privacy", "Style"):
            tab(name); rows += page.locator("[role=tabpanel] h3:visible").all_inner_texts(); shot(f"tab_{name.lower()}")
            fits = page.evaluate("(() => { const d = document.querySelector('.desk'); return d.scrollHeight - d.clientHeight })()"); check(f"{name} needs no scrolling", fits <= 0, fits)
        check("every setting is in a tab", len(rows) == len(set(rows)) == 19, rows)
        page.keyboard.press("ArrowUp"); check("the arrow keys open a tab, with the focus ring", until(lambda: page.evaluate("document.activeElement.textContent + getComputedStyle(document.activeElement).outlineStyle + document.activeElement.ariaSelected") == "Privacysolidtrue", 5))
        tab("Models"); button("Add a key").click(); check("Add a key leads from Models to Keys", until(lambda: page.evaluate("document.activeElement.textContent") == "Keys", 5))
        button("Add a key").click(); page.locator("input[type=password]").fill("made-up-key"); tab("Style"); tab("Keys"); check("a half typed key is still there after another tab", page.locator("input[type=password]").input_value() == "made-up-key")
        button("Cancel").click()
        desks[0].line('page {"shortcut":"a"}'); page.get_by_role("alert").wait_for(); seen = []
        for name in ("Access", "Voice", "Style", "History"): tab(name); seen.append(page.get_by_role("alert").is_visible())
        check("a problem is seen on every tab", all(seen), seen); tab("Voice"); shot("problem"); tab("Keys")
        button("Add a key").click(); page.get_by_role("combobox", name="Company").click(); shot("company")
        page.get_by_role("option", name="Groq").click(); page.locator("input[type=password]").fill("made-up-key"); button("Save the key").click()
        check("a key is saved for its company", until(lambda: [(k.name, k.address) for k in keys.saved()] == [("Groq", keys.COMPANIES["Groq"])], 5))
        button("Remove the key Groq").wait_for()
        check("the key is not in the page or the settings folder", "made-up-key" not in page.content() and not any(b"made-up-key" in f.read_bytes() for f in home.glob("*.*") if f.is_file() and f.suffix != ".lock"))
        desks[0].line('page {"theme":"dark"}'); shot("keys_dark")
        for name in ("Access", "Voice", "Models", "Privacy", "Style", "History"): tab(name); shot(f"tab_{name.lower()}_dark")
        tab("Keys"); desks[0].line('page {"theme":"light"}')
        button("Remove the key Groq").click(); button("Remove", exact=True).click(); check("a key is removed", until(lambda: not keys.saved(), 5))
        check("calls older than 31 days are gone", M.traces.calls(home) == {"all": 2, "old": 1}, M.traces.calls(home))
        tab("Privacy"); button("Delete: Count of online calls").click(); shot("delete"); button("Delete", exact=True).click(); check("the count is deleted but for the last day", until(lambda: M.traces.calls(home) == {"all": 1, "old": 0}, 5))
        button("Delete: Data of SOVA's browser").click(); button("Delete", exact=True).click(); check("the browser's data is deleted", until(lambda: not M.traces.browsed(home), 5))
        tab("Voice"); page.get_by_role("combobox", name="Microphone").click(); shot("microphone"); page.keyboard.press("Escape")
        tab("Models"); page.get_by_role("radiogroup", name="Requests").get_by_text("This PC", exact=True).click(); check("requests stay on this PC", until(lambda: settings(home).get("requests") == "local", 5))
        tab("Access"); page.get_by_role("radiogroup", name="Before a change").get_by_text("Full control", exact=True).click(); hold = button("Hold to turn on"); hold.scroll_into_view_if_needed(); shot("sure")
        box = hold.bounding_box(); page.mouse.move(box["x"] + 20, box["y"] + 10); page.mouse.down(); page.wait_for_timeout(1500); page.mouse.up()
        check("holding turns Full control on", until(lambda: desks[0].full, 5))
        button("Run").click(); check("Run starts SOVA", until(lambda: desks[0].status == "on", 40), desks[0].problem)
        check("SOVA runs with Full control", desks[0].app and desks[0].app.full); page.evaluate("document.querySelector('.desk').scrollTop = 0"); shot("on")
        check("the tab says that SOVA must stop first", page.get_by_text("Stop SOVA to change these.").first.is_visible() and button("Add a folder").is_disabled())
        u = ctypes.windll.user32; u.FindWindowW.restype = wintypes.HWND; r = wintypes.RECT(); u.GetWindowRect(wintypes.HWND(u.FindWindowW(None, "SOVA pill")), ctypes.byref(r))
        ImageGrab.grab((r.left, r.top, r.right, r.bottom)).save(out / "settings_pill.png")
        button("Stop").click(); check("Full control ends with SOVA", until(lambda: desks[0].status == "off", 30) and not desks[0].full)
        check("nothing went online", not sent)
except Exception as e:
    check("the check reached its end", False, f"{type(e).__name__}: {str(e)[:600]}")
finally:
    if desks:
        desks[0].line("quit"); main.join(30)
check("Quit ends everything", not main.is_alive()); print(f"{time.time() - begin:.0f} s")
sys.exit(bad > 0)
