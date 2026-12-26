"""Drive Calculator through UI Automation patterns, without moving the user's mouse."""
import ctypes, json, subprocess, sys, time
from ctypes import wintypes
from pywinauto import Desktop

def windows():
    return Desktop(backend="uia").windows(title="Calculator", visible_only=True)

def mouse():
    p = wintypes.POINT(); ctypes.windll.user32.GetCursorPos(ctypes.byref(p)); return p.x, p.y

if windows():
    sys.exit("Calculator is already open; not touching the user's window")

runs = []
for a, b in [(7, 8), (12, 34), (99, 9)]:
    t = time.perf_counter()
    subprocess.Popen(["calc.exe"])
    win = Desktop(backend="uia").window(title="Calculator", top_level_only=True)
    win.wait("visible", timeout=15)
    opened = time.perf_counter() - t
    before = mouse()
    t = time.perf_counter()
    try:
        press = lambda i: win.child_window(auto_id=i, control_type="Button").invoke()
        for d in str(a): press(f"num{d}Button")
        press("multiplyButton")
        for d in str(b): press(f"num{d}Button")
        press("equalButton")
        time.sleep(.2)
        text = win.child_window(auto_id="CalculatorResults").window_text()
        got = int("".join(c for c in text if c.isdigit()))
        runs.append(dict(expr=f"{a}*{b}", got=got, ok=got == a * b, open_s=round(opened, 2),
                         act_s=round(time.perf_counter() - t, 2), mouse_unmoved=mouse() == before))
    finally:
        win.close()
        time.sleep(1)
print(json.dumps(runs, indent=1))
sys.exit(not all(r["ok"] for r in runs))
