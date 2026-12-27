"""Which open programs show their buttons and boxes through UI Automation? python -m experiments.exp16_online.readable OUT.json [NAME ...]
Without names it looks at the windows that are open now. With names from the Start menu it opens each program, counts, and asks only the windows it opened to close. Ask the user first.
Nothing is pressed or typed. Saves program names and counts, never a title or a label.
Open programs SOVA never controls (games, terminals, password managers) are left out."""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import win32gui

from sova.apps import PRESS, TYPE, _hidden, _hint, _program, forbidden, installed, target

LIMIT = 25  # seconds for one window


def count(hwnd):
    """[parts, buttons and boxes, those with a name] for the first and the second look: some programs build the tree only after they were asked."""
    import comtypes.client
    from pywinauto.uia_defines import IUIA
    uia, kinds = IUIA(), PRESS | TYPE
    ids = {v: k for k, v in uia.known_control_types.items()}
    ask = uia.iuia.CreateCacheRequest()
    for p in (30003, 30005):  # kind and name, fetched together
        ask.AddProperty(p)
    looks = []
    for wait in (0, 2):
        time.sleep(wait)
        begin = time.perf_counter()
        found = uia.iuia.ElementFromHandle(hwnd).FindAllBuildCache(4, uia.iuia.CreateTrueCondition(), ask)  # 4: everything below
        parts = [found.GetElement(n) for n in range(found.Length)]
        use = [e for e in parts if ids.get(e.CachedControlType) in kinds]
        looks.append([len(parts), len(use), sum(bool((e.CachedName or "").strip()) for e in use), round(time.perf_counter() - begin, 2)])
    return looks


def one(item):
    hwnd, row = item
    try:
        r = subprocess.run([sys.executable, "-m", "experiments.exp16_online.readable", "--window", str(hwnd)], capture_output=True, text=True, timeout=LIMIT)
        return row | (dict(zip(("first", "second"), json.loads(r.stdout))) if r.returncode == 0 else {"error": r.stderr.strip().splitlines()[-1].split(":")[0]})
    except subprocess.TimeoutExpired:
        return row | {"error": f"no answer in {LIMIT} s"}


def shown():
    """{window: (program file, Store app id)} of what is open."""
    found = {}

    def look(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd) and not _hidden(hwnd) and not _hint(hwnd):
            found[hwnd] = _program(hwnd)
    win32gui.EnumWindows(look, None)
    return found


def opened(name):
    """Open one program, count what its window shows, and ask the windows that came with it to close."""
    before, ids = set(shown()), [i for i, n in installed().items() if n == name]
    if not ids:
        return {"program": name, "error": "not in the Start menu"}
    exe = (target(ids[0]) or "").casefold()
    if exe.startswith("::"):  # File Explorer is part of Windows and has no program file in the Start menu
        exe = os.path.join(os.environ["SystemRoot"], "explorer.exe").casefold()

    def new():
        """Windows of this program only. Another program may open one at the same moment, and that one is left alone."""
        return {h: e for h, (e, store) in shown().items() if h not in before and e and (e.casefold() == exe or (store or "").casefold() == ids[0].casefold())}
    os.startfile("shell:AppsFolder\\" + ids[0])
    end = time.monotonic() + 15
    while time.monotonic() < end and not new():
        time.sleep(0.5)
    time.sleep(3)  # a start screen gives way to the real window
    if not (mine := new()):
        return {"program": name, "error": "no new window of its own in 18 s"}
    main_window = max(mine, key=lambda h: (lambda r: (r[2] - r[0]) * (r[3] - r[1]))(win32gui.GetWindowRect(h)))
    row = one((main_window, {"program": name, "file": Path(mine[main_window]).name, "never_controlled": bool(forbidden(mine[main_window]))}))
    mine = new()
    for h in mine:
        win32gui.PostMessage(h, 0x0010, 0, 0)  # the same as a click on its X. A program may still ask to save, and then stays open
    time.sleep(1.5)
    return row | {"still_open": sum(h in shown() for h in mine)}


def main(out, names):
    if names:
        rows = [opened(n) for n in names]
        Path(out).write_text(json.dumps({"windows": rows}, indent=1), encoding="utf-8")
        return print(*rows, sep="\n")
    windows, left_out = [], 0
    for hwnd, (exe, _) in shown().items():
        if forbidden(exe):
            left_out += 1
        else:
            windows.append((hwnd, {"program": Path(exe).name, "minimised": bool(win32gui.IsIconic(hwnd))}))
    with ThreadPoolExecutor(3) as pool:
        rows = sorted(pool.map(one, windows), key=lambda r: r["program"].casefold())
    Path(out).write_text(json.dumps({"windows": rows, "left_out": left_out}, indent=1), encoding="utf-8")
    for r in rows:
        print(r)
    print(f"{len(rows)} windows of {len({r['program'] for r in rows})} programs, {left_out} left out")


if __name__ == "__main__":
    print(json.dumps(count(int(sys.argv[2])))) if sys.argv[1] == "--window" else main(sys.argv[1], sys.argv[2:])
