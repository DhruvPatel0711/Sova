"""Look at the real window: python -m evals.window_check OUT_DIR. Covers the top middle of the screen for about 20 seconds.
Saves pictures over white, black and coloured backgrounds, and measures the opening movement and focus."""
import atexit, ctypes, json, queue, subprocess, sys, time
from pathlib import Path
ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import Image, ImageGrab
from sova.app import Window
from .helpers import temp_folder

BACK = "import ctypes,sys,tkinter as t;ctypes.windll.shcore.SetProcessDpiAwareness(2);r=t.Tk();r.overrideredirect(1);r.geometry('900x800+%d+0'%((r.winfo_screenwidth()-900)//2));r.attributes('-topmost',1);\nimport threading\ndef f():\n  for l in sys.stdin: r.after(0,lambda c=l.strip():(r.configure(bg=c),r.update_idletasks()))\n  r.after(0,r.destroy)\nthreading.Thread(target=f,daemon=True).start();r.mainloop()"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
lines, sizes = queue.Queue(), []
front = lambda: ctypes.windll.user32.GetForegroundWindow()
PILL = {"mark": "thinking", "line": "Move my scan into the Archive folder", "stop": True, "edit": True}
CARD = PILL | {"mark": "idle", "ask": {"id": "t", "title": "Move 5 files?", "yes": "Move 5 files", "rows": [{"name": rf"Documents\scan{i}.pdf", "to": rf"Documents\Archive\scan{i}.pdf (new folder)"} for i in range(5)]}}
QUOTE = PILL | {"mark": "idle", "ask": {"id": "", "title": "Lease agreement.pdf", "quote": "Rent is due on the 5th of each month.\n" * 40, "text": "Read from an image, so letters may be wrong."}}
TABLE = PILL | {"mark": "idle", "ask": {"id": "t2", "title": "Create 1 file?", "yes": "Create 1 file", "rows": [{"name": r"Reports\scores.xlsx", "note": "New file"}], "table": [["Name", "Score"]] + [[f"Person {i}", str(i)] for i in range(9)]}}
FACTS = PILL | {"mark": "idle", "ask": {"id": "", "title": "From lease.pdf", "facts": True, "rows": [{"name": "Landlord", "to": "Contoso Homes"}, {"name": "Due date", "to": "2026-12-05", "note": "Check this: read from an image"}]}}
LONG = PILL | {"mark": "error", "line": "a_file_with_an_extremely_long_name_that_never_seems_to_end_and_has_no_spaces_v12_final.docx", "ask": {"id": "", "title": "That did not work", "text": "No file called " + "x" * 90 + " was found"}}

back = subprocess.Popen([sys.executable, "-c", BACK], stdin=subprocess.PIPE, text=True)
colour = lambda c: (back.stdin.write(c + "\n"), back.stdin.flush(), time.sleep(.25))
t = time.perf_counter(); w = Window(temp_folder(), "ctrl+alt+shift+f9", lines.put); atexit.register(w.close)
while (x := lines.get(timeout=20)) != "ready": print("window says", x)
print("ready after", round(time.perf_counter() - t, 2), "s")
wide = ctypes.windll.user32.GetSystemMetrics(0)
def shot(name, wait=.6, box=None):
    time.sleep(wait); im = ImageGrab.grab((wide // 2 - 380, 0, wide // 2 + 380, 760)); im.save(out / f"{name}.png"); return im
colour("white"); time.sleep(.5); focus = front()
for c in ("white", "black", "#c03030"):
    colour(c); w.page(view=PILL); shot(f"pill_{c.strip('#')}"); w.page(view=CARD); shot(f"card_{c.strip('#')}"); w.page(view=None); time.sleep(.2)
print("focus kept", focus == front())
colour("#6080a0")
for name, v in dict(quote=QUOTE, table=TABLE, facts=FACTS, long=LONG).items(): w.page(view=v); shot(name)
w.do("theme light")
for c in ("white", "black"): colour(c); w.page(view=PILL); shot("light_pill_" + c); w.page(view=CARD); shot("light_card_" + c)
w.page(view=TABLE); w.do("solid on"); shot("light_solid"); w.do("solid auto"); w.do("theme auto"); colour("#6080a0")
w.do("solid on"); w.page(view=CARD); im = shot("solid"); print("solid pixel", im.getpixel((380, 60)), "one colour over the panel edge", len({im.getpixel((x, 120)) for x in range(560, 575)})); w.do("solid auto")
w.page(view={"mark": "idle", "line": "", "typing": "find my notes"}); time.sleep(.3); w.do("focus"); shot("typing"); print("typing has focus", front() != focus); w.do("unfocus"); time.sleep(.2); print("focus given back", front() == focus)
# opening movement: where the bottom edge is in each captured frame
colour("white"); w.page(view=PILL); time.sleep(.6); w.page(view=CARD); t = time.perf_counter(); seen = []
while time.perf_counter() - t < .6:
    im = ImageGrab.grab((wide // 2, 0, wide // 2 + 1, 700)); px = im.load(); seen.append((round((time.perf_counter() - t) * 1000), next((y for y in range(699, 30, -1) if sum(px[0, y][:3]) < 330), 0)))
moves = [s for i, s in enumerate(seen) if i == 0 or s[1] != seen[i - 1][1]]
print("bottom edge (ms, pixel):", moves, "frames", len(seen))
w.page(view=None); time.sleep(.2); im = shot("hidden", 0); print("hidden leaves nothing", im.getcolors(4) is not None)
while not lines.empty(): print("window says", lines.get())
w.close(); back.stdin.close()
