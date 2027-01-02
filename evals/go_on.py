"""Starts the paused run of the second ten tasks in real programs (evals/run_real.py) where it stopped. The user starts it.
python -m evals.go_on check      may it start now? No online call, no program is opened
python -m evals.go_on            the same checks, then the tasks that are left, through the queue of this computer"""
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from sova import online
from sova.loop import MODELS

from .new_keys import service

HERE = Path(__file__).parent
ROOT, TEXT, ROWS = HERE.parent, HERE / "real_result_2.txt", HERE / "real_result_2.json"
CODE, BEFORE, MOST, NEED, TOKENS = "bac1d0f", 7, 60, 20, 30_000  # the code of the first four tasks, calls used before them, calls in all, and the free calls and tokens each model must have
SAME = ["sova", "evals/real_tasks.py", "evals/real_tasks_2.py", "evals/hidden.py", "experiments/exp23_real_apps/start.py"]
QUEUE = Path("D:/slot/slot.sh")


def spent(rows, text):
    """Calls used so far. A task that was cut off is not scored, but its calls count."""
    return BEFORE + sum(len(r["calls"]) for r in rows) + sum(map(int, re.findall(r"Its (\d+) calls count", text)))


def free(name, used, limits, blocked, now):
    """Why this model cannot do the tasks now, or "". used: (time, tokens) of each call of the last 24 hours."""
    if blocked > now:
        return f"{name} is paused until {time.strftime('%d %b %H:%M', time.localtime(blocked))}"
    if (left := limits[3] - sum(n for _, n in used)) < TOKENS:  # on 2027-01-02 only the calls were looked at, and Groq was never asked
        return f"{name} has {max(0, left)} tokens left for today"
    left = limits[1] - len(used)
    if left < NEED:
        again = sorted(t for t, _ in used)[NEED - left - 1] + 86400
        return f"{name} has {left} calls left for today, more from {time.strftime('%d %b %H:%M', time.localtime(again))}"
    return ""


def problems():
    rows, out = json.loads(ROWS.read_text(encoding="utf-8")), []
    used = spent(rows, TEXT.read_text(encoding="utf-8"))
    print(f"{len(rows)} of 10 tasks are scored, {sum(r['right'] for r in rows)} right. {used} of {MOST} calls are used.")
    if len(rows) >= 10:
        out.append("All ten tasks are scored already")
    if used >= MOST:
        out.append(f"All {MOST} calls are used")
    if subprocess.run(["git", "diff", "--quiet", CODE, "--", *SAME], cwd=ROOT).returncode:
        out.append("The code changed since the first four tasks, so the score would mix two versions")
    gate, now, busy = online.Gate(online.COUNTS), time.time(), []
    for model, _ in MODELS:
        s = service(model)
        until = gate.db.execute("select until from blocked where model = ?", (f"{s.key} | {model} | requests",)).fetchone()
        calls = gate.db.execute("select time, tokens from calls where substr(model, 1, length(?1)) = ?1 and time > ?2", (f"{s.key} | ", now - 86400)).fetchall()
        why = free(s.key, calls, online.MODELS[model][1:], until[0] if until else 0, now)
        print(" ", why or f"{s.key} is free for {model}, {online.MODELS[model][2] - len(calls)} calls left for today")
        busy += [why] if why else []
    if busy:  # both are needed: one alone ran into its limit on 2027-01-01
        out.append("Wait until both models are free")
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=5).close()
    except OSError:
        out.append("Ollama does not run. Start it first")
    if not QUEUE.exists() or not _sh():
        out.append("The queue D:/slot/slot.sh or Git's sh was not found")
    return out, used


def _sh():
    git = shutil.which("git")
    return shutil.which("sh") or next((str(p) for p in ([Path(git).parents[1] / "bin/sh.exe", Path(git).parents[2] / "bin/sh.exe"] if git else []) if p.exists()), None)


def main(check):
    out, _ = problems()
    if out or check:
        print("Not now: " + ". ".join(out) if out else "It may start.")
        return 1 if out else 0
    start = len(TEXT.read_text(encoding="utf-8"))
    python = Path(sys.executable).as_posix()
    print("Running. Nothing shows on your desktop. Leave the computer on, about 15 minutes.", flush=True)
    command = f"cd '{ROOT.as_posix()}' && export PYTHONIOENCODING=utf-8 && '{python}' -u -m evals.run_real tasks {BEFORE + cut()} >> '{TEXT.as_posix()}' 2>&1"
    code = subprocess.run([_sh(), QUEUE.as_posix(), "model", "sova-loop", command]).returncode
    print(TEXT.read_text(encoding="utf-8")[start:])
    return code


def cut():
    """The runner adds the calls of the scored tasks itself, but not those of the tasks that were cut off."""
    return spent([], TEXT.read_text(encoding="utf-8")) - BEFORE


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:] == ["check"]))
