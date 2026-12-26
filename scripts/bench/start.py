"""From starting Python until SOVA has dealt with its first request: python scripts/bench/start.py [--runs 5] [--out FILE.json]
Typed: "undo", which needs no language model. Spoken: one second of faint noise, until the speech model has listened to it.
The real speech model is used. The window and the microphone are stand-ins, so the time the window itself needs is not in here."""
import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from bench import ENV, ROOT, load, quiet

LIFE = """
import sys, time
from pathlib import Path
import numpy as np
from sova import app as M, apps, planner
apps.installed = lambda: {}
planner.Planner.warm = lambda self: None
planner.Planner.memory = lambda self: {}
planner.Planner.decide = lambda self, messages: planner.Choice(tool="cannot_do", args={"reason": ""})  # the noise is heard as "Uh"
class Window:
    def __init__(self, *a): self.sent = []
    def do(self, line): pass
    def page(self, view=None, **more):
        line = (view or {}).get("line", "")
        if view and (view.get("gone") or "ask" in view) and not line.startswith("Hold "):
            print("done", flush=True)
            app.lines.put("closed")
    def close(self): pass
class Microphone:
    on, level, device = False, 0, "bench"
    def __init__(self, name=""): pass
    def prepare(self): pass
    def start(self): self.on = True
    def stop(self): self.on = False; return np.random.default_rng(1).normal(0, .004, 16000).astype(np.float32)
    def close(self): pass
M.Window, M.Microphone = Window, Microphone
app = M.App(Path(sys.argv[1]))
for line in ["ready", *(['page {"text": "undo"}'] if sys.argv[2] == "typed" else ["key down", "key up 1000"])]:
    app.lines.put(line)
app.run()
"""


def life(home, how):
    begin = time.perf_counter()
    p = subprocess.Popen([sys.executable, "-W", "ignore", "-c", LIFE, str(home), how], cwd=ROOT, env=ENV, stdout=subprocess.PIPE, text=True)
    stuck = threading.Timer(30, p.kill)
    stuck.start()
    line = p.stdout.readline()
    stuck.cancel()
    took = time.perf_counter() - begin
    p.communicate(timeout=30)
    assert line == "done\n" and p.returncode == 0, (line, p.returncode)
    return took


a = argparse.ArgumentParser(description=__doc__)
a.add_argument("--runs", type=int, default=5)
a.add_argument("--out", type=Path)
a = a.parse_args()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    (Path(t) / "docs").mkdir(); (Path(t) / "home").mkdir()
    (Path(t) / "home/config.toml").write_text(f"folders = ['{Path(t) / 'docs'}']\n", encoding="utf-8")
    before = quiet()
    rows = [{how: life(Path(t) / "home", how) for how in ("typed", "spoken")} for _ in range(a.runs + 1)][1:]
result = {"what": "start", "code": str(ROOT), "when": time.strftime("%Y-%m-%d %H:%M"), "busy before, %": before, "busy after, %": load(), "times": {f"first {how} request": [r[how] for r in rows] for how in rows[0]}}
if a.out:
    a.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
for name, s in result["times"].items():
    print(f"  {name:45} median {statistics.median(s):7.3f} s   {min(s):.3f} to {max(s):.3f}   ({len(s)} runs, {before}% busy before)")
