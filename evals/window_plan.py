"""Several steps in the real window, without touching keys or mouse: python -m evals.window_plan OUT_DIR
SOVA's own window appears for about 20 seconds. The model is replaced by a fixed plan, and clicks by the message a click sends.
Life 1 checks a scan, approves, and is killed in the middle. Life 2 must show what is left as soon as its window is there, finish it, and then undo it all."""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path


def life(tmp, out, first):
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    from PIL import ImageGrab
    from sova.app import App
    from tests.kill_child import FakePlanner
    app, u = App(tmp / "home"), ctypes.windll.user32
    app.assistant.planner = FakePlanner()
    app.assistant.planner.warm = lambda: None
    threading.Thread(target=app.run, daemon=True).start()
    front = u.GetForegroundWindow()

    def until(test, name):
        end = time.time() + 40
        while time.time() < end:
            view = app.view
            if view and test(view):
                time.sleep(1.2)
                r = wintypes.RECT()
                u.GetWindowRect(u.FindWindowW(None, "SOVA pill"), ctypes.byref(r))
                ImageGrab.grab((r.left, r.top, r.right, r.bottom)).save(out / f"plan_{name}.png")
                return view
            time.sleep(.01)
        raise SystemExit(f"FAIL {name}: {json.dumps(app.view)[:400]}")
    card = lambda word: lambda v: word in v.get("ask", {}).get("title", "")
    if first:
        until(lambda v: "talk" in v["line"], "start")
        app.assistant.say("Sort my invoices from December by vendor and make a report")
        v = until(card("Check"), "check")
        app._message({"id": v["ask"]["id"], "answer": {"values": [r["edit"] for r in v["ask"]["rows"]]}})
        v = until(card("Move"), "approval")
        real, count = app.assistant.session.call, [0]

        def call(name, *a, **k):
            count[0] += name == "move_file"
            if count[0] == 4:
                until(lambda v: "of 8" in v["line"], "progress")
                os._exit(9)
            return real(name, *a, **k)
        app.assistant.session.call = call
        app._message({"id": v["ask"]["id"], "answer": "yes"})
        time.sleep(30)
    v = until(card("interrupted"), "resume")
    print("PASS" if v["ask"]["yes"] == "Do the other 5" else "FAIL", "the card after a crash:", v["ask"]["text"], v["ask"]["yes"])
    app._message({"id": v["ask"]["id"], "answer": "yes"})
    v = until(lambda v: v.get("gone"), "done")
    print("PASS" if v["line"] == "Done: 8 changes made and checked" else "FAIL", v["line"])
    app._message({"text": "Undo"})  # what the button sends
    v = until(card("back"), "undo")
    print("PASS" if v["ask"]["title"] == "Put 7 files back?" else "FAIL", v["ask"]["title"], v["ask"]["text"])
    app._message({"id": v["ask"]["id"], "answer": "yes"})
    v = until(lambda v: "put back" in v.get("ask", {}).get("title", ""), "undone")
    there = sorted(p.name for p in (tmp / "docs").iterdir() if p.is_file())
    print("PASS" if len(there) == 9 else "FAIL", v["ask"]["title"], there)
    print("PASS" if u.GetForegroundWindow() == front else "NOTE", "the program in front kept the keyboard")
    app.lines.put("closed")
    time.sleep(1)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 2:
        life(Path(sys.argv[2]), out, sys.argv[3] == "1")
    else:
        from tests.test_resume import fill
        from .helpers import temp_folder
        tmp = temp_folder()
        fill(tmp)
        (tmp / "home").mkdir()
        (tmp / "home" / "config.toml").write_text(f"folders = ['{tmp / 'docs'}']\nshortcut = 'ctrl+shift+f9'\n", encoding="utf-8")
        codes = [subprocess.run([sys.executable, "-m", "evals.window_plan", str(out), str(tmp), n]).returncode for n in "12"]
        print("PASS" if codes == [9, 0] else "FAIL", "killed, then finished", codes)
