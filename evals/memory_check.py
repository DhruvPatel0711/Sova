"""The history in the real windows, with the real model and a temporary settings folder: python -m evals.memory_check OUT_DIR. About a minute.
No keys and no mouse: the SOVA window is clicked through its own page (WebView2's debugging port), the pill's cards through the message a click sends."""
import atexit
import json
import os
import sys
import threading
import time
from pathlib import Path

os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--remote-debugging-port=9377"  # only for this check, and only the first window gets it
from playwright.sync_api import sync_playwright

from sova import desk as M
from sova.config import PAGE, save

from .helpers import share_counter, temp_folder

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
tmp = temp_folder(); home, docs = tmp / "home", tmp / "Papers"
for name in ("Lease agreement.txt", "A/budget.txt", "B/budget.txt", "Old/keep.txt"):
    (docs / name).parent.mkdir(parents=True, exist_ok=True); (docs / name).write_text(name)
home.mkdir(); save(home, folders=[str(docs)], shortcut="ctrl+shift+f9", theme="light", agreed=f"{PAGE} made-up")
share_counter()
desks, real = [], M.Desk.__init__
M.Desk.__init__ = lambda self, home: (desks.append(self), real(self, home))[1]
main = threading.Thread(target=lambda: M.Desk(home).work(), daemon=True); main.start()
atexit.register(lambda: main.is_alive() and (desks and desks[0].line("quit"), main.join(30)))  # it holds files in tmp
failed = 0


def check(name, right, more=""):
    global failed
    failed += not right
    print("PASS" if right else "FAIL", name, "" if right else more, flush=True)


def until(test, limit=60):
    end = time.time() + limit
    while time.time() < end:
        try:
            if got := test(): return got
        except (IndexError, AttributeError, KeyError, TypeError):
            pass
        time.sleep(.05)


def ask(text, *answers):
    """Type a request and answer its cards. Returns the last view."""
    app = desks[0].app; app.view = None; app.assistant.say(text)
    for a in answers:
        card = until(lambda: app.view["ask"]["id"] and app.view["ask"])
        picks = card.get("pick"); cards.append(card)
        app.lines.put("page " + json.dumps({"id": card["id"], "answer": a if a == "yes" or not picks else next(p for p in picks if a in p)}))
        until(lambda: app.view["ask"]["id"] != card["id"] if app.view and app.view.get("ask") else True)
    end = until(lambda: app.view and (app.view.get("gone") or app.view.get("ask", {}).get("id") == "") and app.view)
    app.assistant._words.join()
    return end


cards = []
until(lambda: desks[0].window._program.poll() is None)
with sync_playwright() as p:
    def connect():
        try: return p.chromium.connect_over_cdp("http://127.0.0.1:9377", timeout=2000)
        except Exception: time.sleep(.3)
    page = until(connect, 20).contexts[0].pages[0]; page.set_default_timeout(10000)
    page.get_by_role("button", name="Run").click()
    check("Run starts SOVA", until(lambda: desks[0].status == "on"), desks[0].problem)
    ask("move the lease agreement to Old", "yes")
    check("a file was moved", (docs / "Old/Lease agreement.txt").exists())
    ask("rename the budget to budget 2027", "B", "no"); ask("rename the budget to budget 2027", "B", "no")
    picks = [c for c in cards if c.get("pick")]
    check("the last choice comes first and is still asked", len(picks) == 2 and "\\B\\" in picks[1]["pick"][0] and "last time" in picks[1].get("text", ""), picks)
    ask("find the file zanzibarquokka"); ask("find my password zanzibarsecret")
    view = ask("when did I move the lease?")
    check("a question about the history is answered in the pill", view["ask"]["rows"][0]["name"] == "move the lease agreement to Old", view)
    page.get_by_text("History", exact=True).first.click()
    page.locator(".mem-open").first.wait_for(); titles = page.locator(".mem-open > span").all_inner_texts()
    check("the window shows every entry and not the secret one", titles == ["find the file zanzibarquokka", "rename the budget to budget 2027", "rename the budget to budget 2027", "move the lease agreement to Old"], titles)
    page.locator(".mem-open").last.click(); page.screenshot(path=out / "memory_light.png")
    page.get_by_label("Search the history").fill("zanzibarquoka"); time.sleep(.8)
    check("search finds a misspelt word", page.locator(".mem-open > span").all_inner_texts() == ["find the file zanzibarquokka"])
    here = lambda word: any(word in f.read_bytes().lower() for f in home.glob("log.db*"))
    check("the word is in the file before", here(b"zanzibarquokka") and not here(b"zanzibarsecret"))
    page.locator(".mem-open").click(); page.get_by_role("button", name="Delete", exact=True).click(); page.screenshot(path=out / "memory_sure.png")
    page.get_by_role("button", name="Delete", exact=True).click(); page.locator(".mem-none").wait_for()
    check("deleted while SOVA is on, and gone from the file", not here(b"zanzibarquokka") and not here(b"quokka"))
    page.get_by_role("button", name="Clear the search").click(); page.locator(".mem-open").first.wait_for()
    desks[0].line('page {"theme":"dark"}'); time.sleep(.5); page.screenshot(path=out / "memory_dark.png", full_page=True)
    page.get_by_role("button", name="Delete all").click(); page.get_by_role("button", name="Delete everything").click(); page.get_by_text("Nothing here yet").wait_for()
    check("Delete all leaves nothing", not here(b"lease agreement") and not here(b"budget"))
    view = ask("undo")
    check("nothing is left to undo, and the file stays", view["ask"]["title"] == "Nothing to undo" and (docs / "Old/Lease agreement.txt").exists(), view)
    page.get_by_role("button", name="Stop").click(); check("Stop ends it", until(lambda: desks[0].status == "off"))
desks[0].line("quit"); main.join(30)
check("Quit ends everything", not main.is_alive())
sys.exit(bool(failed))
