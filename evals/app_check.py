"""The whole app, driven like a user: python -m evals.app_check CLIPS_DIR OUT_DIR [MODEL]. Uses the real window, shortcut, keys, mouse, speech and language model
on a temporary folder. Only the microphone is replaced, by recordings. Presses keys for about a minute, so leave the computer alone meanwhile."""
import atexit, ctypes, json, subprocess, sys, threading, time, wave
from ctypes import wintypes
from pathlib import Path
import numpy as np
from docx import Document
from sova.app import App
from .helpers import share_counter, temp_folder
ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import ImageGrab
u = ctypes.windll.user32
clips, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
tmp = temp_folder(); docs = tmp / "Documents"; (docs / "Archive").mkdir(parents=True); (tmp / "home").mkdir()
for n in ("notes.txt", "scan1.txt", "budget.txt"): (docs / n).write_text("Page one of " + n)
guide = Document(); guide.add_paragraph("Page one of user guide"); guide.save(docs / "user guide.docx")
(tmp / "home" / "config.toml").write_text(f"folders = ['{docs}']\nshortcut = 'ctrl+shift+f9'\n" + ''.join(f"{k} = '{v}'\n" for k, v in zip(("model",), sys.argv[3:])))

class Clip:
    on, level, name = False, 0.3, None
    def prepare(self): pass
    def start(self): self.on = True
    def close(self): pass
    def stop(self):
        self.on = False
        if not self.name: return np.zeros(1600, np.float32)
        with wave.open(str(clips / self.name)) as w: return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768

share_counter(); app = App(tmp / "home"); app.microphone = Clip(); views = []
draw = app._draw; app._draw = lambda v: (views.append((time.perf_counter(), v)), draw(v))[1]
running = threading.Thread(target=app.run, daemon=True); running.start()
atexit.register(lambda: running.is_alive() and (app.lines.put("closed"), running.join(30)))  # it holds files in tmp
key = lambda c, up=0: u.keybd_event(c, 0, 2 * up, 0)
mine = lambda: u.GetForegroundWindow() == u.FindWindowW(None, "SOVA pill")
def hold(seconds, clip=None):
    app.microphone.name = clip
    for c in (0x11, 0x10, 0x78): key(c)
    time.sleep(seconds); end = time.perf_counter()
    for c in (0x78, 0x10, 0x11): key(c, 1)
    return end
def press(c):
    assert mine(), "SOVA's window is not in front, so no key was sent"
    key(c); key(c, 1); time.sleep(.08)
def write(text):
    for ch in text:
        assert mine(), "SOVA's window is not in front, so nothing was typed"
        code = u.VkKeyScanW(ord(ch)); (code >> 8 & 1) and key(0x10); key(code & 255); key(code & 255, 1); (code >> 8 & 1) and key(0x10, 1); time.sleep(.01)
def until(test, since, limit=90):
    end = time.perf_counter() + limit
    while time.perf_counter() < end:
        for t, v in list(views):
            if t >= since and v and test(v): return t, v
        time.sleep(.02)
    raise SystemExit(f"Timed out. Last views: {json.dumps([v for _, v in views[-4:]])}")
shot = lambda n: (time.sleep(.5), ImageGrab.grab((u.GetSystemMetrics(0) // 2 - 380, 0, u.GetSystemMetrics(0) // 2 + 380, 620)).save(out / f"app_{n}.png"))
names = lambda: sorted(p.relative_to(docs).as_posix() for p in docs.rglob("*") if p.is_file())
said = lambda name, ok, more="": print("PASS" if ok else "FAIL", name, more, flush=True)
ask, gone = (lambda v: "ask" in v), (lambda v: v.get("gone"))

until(lambda v: "talk" in v["line"], 0); time.sleep(.5); front = u.GetForegroundWindow()
t = hold(.08); until(lambda v: "typing" in v, t); time.sleep(.4); said("a tap opens the box and takes focus", mine())
write("rename notes.txt to final"); shot("typing"); t = time.perf_counter(); press(0x0D)
t1, v = until(ask, t); said("typed request reaches an approval", v["ask"].get("yes") == "Rename 1 file", f"{t1 - t:.1f} s {json.dumps(v['ask'].get('rows'))}"); shot("approval")
said("focus went back to the other program", not mine())
t = hold(.08); time.sleep(.4); said("a tap on an open card brings it to the front", mine())
press(0x0D); time.sleep(.4); said("Enter on a fresh card approves nothing", "notes.txt" in names() and app.assistant.deciding)
press(0x09); press(0x0D); until(gone, t); said("Tab then Enter on the button approves", "final.txt" in names() and "notes.txt" not in names())
time.sleep(.5); t = hold(.9, "06.wav"); a, v = until(lambda v: v.get("edit"), t); b, v2 = until(lambda v: ask(v) or gone(v), t)
said("spoken request becomes an approval", bool(v2.get("ask", {}).get("yes")), f"transcript after {a - t:.2f} s, card after {b - t:.2f} s: {v['line']!r} {json.dumps(v2.get('ask', {}).get('rows'))}"); shot("spoken")
before = names(); yes = app.recognizer.text; app.recognizer.text = lambda _: "Yes, approve it."
t = hold(.9); _, v = until(lambda v: "on screen" in v["line"], t); said("a spoken yes approves nothing", names() == before and app.assistant.deciding, repr(v["line"])); shot("spoken_yes")
app.recognizer.text = yes
rect = wintypes.RECT(); h = u.FindWindowW(None, "SOVA pill"); u.GetWindowRect(h, ctypes.byref(rect)); k = u.GetDpiForWindow(h) / 96
x, y = rect.left + int(55 * k), rect.bottom - int(36 * k); old = wintypes.POINT(); u.GetCursorPos(ctypes.byref(old))
if u.GetAncestor(u.WindowFromPoint(wintypes.POINT(x, y)), 2) == h:
    t = time.perf_counter(); u.SetCursorPos(x, y); time.sleep(.05); u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); until(gone, t); u.SetCursorPos(old.x, old.y)
said("a click on the button approves", names() != before, str(names()))
t = hold(.9, "16.wav"); b, v = until(ask, t); said("reading a file shows its text as a quote", "Page one of user guide" in (v["ask"].get("quote") or ""), json.dumps(v["ask"])[:160]); shot("quote")
t = hold(.9, "30.wav"); time.sleep(1.5); said("saying stop clears the screen", app.view is None or bool(app.view.get("gone")), str(app.view))
from sova.store import Store
s = Store(tmp / "home" / "log.db")
for m in s.measures(): print(json.dumps(m))
s.close(); app.lines.put("closed"); time.sleep(.5)
