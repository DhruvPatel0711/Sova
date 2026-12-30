"""Apps, web pages and the cursor in the real window: python -m evals.acting_check OUT_DIR
About a minute. The real pill, cursor, language model, Clock, Calculator and Edge, with temporary settings and a web site on this computer.
It uses no keys, no mouse and no online model: a click is replaced by the message a click sends. Pictures of the screen around SOVA go to OUT_DIR."""
import atexit
import ctypes
import json
import sys
import threading
import time
from pathlib import Path

import win32con
import win32gui

from sova import apps, cli
from sova.app import App
from sova.browser import Browser
from sova.config import save

from .helpers import loaded, share_counter, temp_folder
from .site import Site

from PIL import ImageGrab  # after sova.app, which makes places on the screen real pixels

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
CLOCK, CALCULATOR = apps.ALLOWED[2], apps.ALLOWED[1]
eyes, bad = apps.Desktop(), []


def said(name, ok, more=""):
    print("PASS" if ok else "FAIL", name, more, flush=True)
    ok or bad.append(name)


def close(app):
    for n in range(75):
        if not (hwnd := eyes._window(app)):
            return
        if n % 15 == 0:
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        time.sleep(0.2)


def main():
    if set(loaded()) - {"qwen3:4b-instruct"}:
        raise SystemExit("Another model is in use. Try later")
    if eyes._window(CLOCK) or eyes._window(CALCULATOR):
        raise SystemExit("Close Clock and Calculator first")
    tmp, site = temp_folder(), Site()
    (tmp / "docs").mkdir(); (tmp / "home").mkdir()
    save(tmp / "home", folders=[str(tmp / "docs")], shortcut="ctrl+alt+shift+f10", colour="sierra", online="off")
    cli.Browser = lambda home: Browser(home, [site.rules], "https://search.test/?q=")
    share_counter()
    app, views, places = App(tmp / "home"), [], []
    draw, point = app._draw, app.point
    app._draw = lambda v: (views.append((time.perf_counter(), v)), draw(v))[1]
    cursor = lambda: win32gui.FindWindow(None, "SOVA cursor")

    def watched(box, press=False, button=False):
        point(box, press, button)
        if box and not press:
            time.sleep(0.25)
            places.append((tuple(box), win32gui.GetWindowRect(cursor()), button))
            if len(places) == 2 or not button and all(b for _, _, b in places[:-1]):
                shot(f"cursor_{'button' if button else 'field'}", (box[0] - 250, box[1] - 200, box[2] + 250, box[3] + 200))
    app.assistant._point = watched

    def shot(name, box=None):
        wide = ImageGrab.grab().size
        ImageGrab.grab(tuple(int(x) for x in box or (wide[0] // 2 - 480, 0, wide[0] // 2 + 480, 900)), all_screens=True).save(out / f"acting_{name}.png")

    def until(test, since, limit=60):
        end = time.perf_counter() + limit
        while time.perf_counter() < end:
            for t, v in list(views):
                if t >= since and v and test(v):
                    return v
            time.sleep(0.02)
        raise SystemExit(f"Timed out. Last views: {json.dumps([v and {k: x for k, x in v.items() if k != 'ask'} | {'title': (v.get('ask') or {}).get('title')} for _, v in views[-4:]])}")

    def click(**message):
        app._line("page " + json.dumps(message))

    def ask(text, name=None):
        since = time.perf_counter()
        click(text=text)
        v = until(lambda v: "ask" in v or v.get("gone"), since)
        if name:
            time.sleep(0.8); shot(name)
        return v

    def answer(v, value, name=None):
        since = time.perf_counter()
        click(id=v["ask"]["id"], answer=value)
        v = until(lambda v: "ask" in v or v.get("gone"), since)
        if name:
            time.sleep(0.8); shot(name)
        return v

    running = threading.Thread(target=app.run, daemon=True); running.start()
    atexit.register(lambda: running.is_alive() and (app.lines.put("closed"), running.join(30)))  # it holds files in tmp
    until(lambda v: "talk" in v["line"], 0)
    try:
        time.sleep(1)
        said("the cursor is there and clicks pass through it", win32gui.IsWindowVisible(cursor()) and win32gui.GetWindowLong(cursor(), -20) & 0x20)
        front = win32gui.GetForegroundWindow()
        v = ask("In Clock, go to Timer and press Edit timer", "app_card")
        said("one card for the whole list", v.get("ask", {}).get("title", "").endswith("in Clock?"), str(v.get("ask", {}).get("rows")))
        v = answer(v, "yes", "app_done")
        said("the list was done", v["line"].startswith("Done in Clock"), v["line"])
        v = answer(ask("Use Calculator to add 15 and 27"), "yes", "calculator")
        said("the sum is shown as the app's text", "42" in v["ask"]["quote"] and v["ask"]["from"] == "app", v["ask"]["quote"].replace("\n", " | "))
        edge = 24 * ctypes.windll.user32.GetDpiForWindow(cursor()) / 96  # Pad in Cursor.cs: the tip of the arrow is this far inside its window
        near = [b[0] <= c[0] + edge <= b[2] and b[1] <= c[1] + edge <= b[3] for b, c, button in places if button]
        said("the arrow pointed at every button SOVA pressed", near and all(near), f"{sum(near)} of {len(near)}")
        at = len(places)
        v = ask("On table.test fill in the name Ada and 4 guests and press Book now", "fill_card")
        v = answer(v, {"values": ["Ada", "4"]}, "send_card")
        said("the form is filled in, and nothing is sent", v["ask"].get("hold") and v["ask"]["picture"] and not site.sent, v["ask"]["title"])
        v = answer(v, "yes", "sent")
        said("held once, sent once", len(site.sent) == 1 and v["ask"]["from"] == "page", v["ask"]["title"])
        said("the cursor was used on the page", len(places) - at == 3 and all(b[0] < c[2] and c[0] < b[2] and b[1] < c[3] and c[1] < b[3] for b, c, _ in places[at:]) and [b for _, _, b in places[at:]] == [False, False, True], str(places[at:]))
        v = ask("undo")
        said("undo says that this has no way back", "undo" in json.dumps(v).casefold(), json.dumps(v)[:200])
        app.window.do("cursor off"); time.sleep(0.4)
        said("the cursor can be switched off", not win32gui.IsWindowVisible(cursor()))
        print("the front window changed" if win32gui.GetForegroundWindow() != front else "the front window is still the same")
    finally:
        app.lines.put("closed"); time.sleep(1); close(CLOCK); close(CALCULATOR); site.close()
    print("all good" if not bad else f"failed: {bad}")


if __name__ == "__main__":
    main()
