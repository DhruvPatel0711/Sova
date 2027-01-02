"""Starts the scored run of the third ten tasks in real programs (evals/run_real.py), or goes on where it stopped.
python -m evals.go_on freeze     writes down what the code is now (real_run_3.sha256). Once, before the run
python -m evals.go_on check      may it start now? No online call, no program is opened
python -m evals.go_on            the same checks, then the tasks that are not scored yet, through the queue of this computer"""
import hashlib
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
ROOT, TEXT, ROWS = HERE.parent, HERE / "real_result_3.txt", HERE / "real_result_3.json"
BEFORE, MOST, CALLS, TOKENS = 0, 60, 60, {"groq": 200_000, "gemini": 120_000}  # calls used before the run, calls in all, and what has to be free with both keys of a company together: one company alone could then do all of it
SEAL = HERE / "real_run_3.sha256"
CR = b"\r"  # git may write the line ends in two ways
QUEUE = Path("D:/slot/slot.sh")


def spent(rows, text):
    """Calls used so far. A task that was cut off is not scored, but its calls count."""
    return BEFORE + sum(len(r["calls"]) for r in rows) + sum(map(int, re.findall(r"Its (\d+) calls count", text)))


def room(keys, limits, now):
    """(calls, tokens) that are free today with these keys together. keys: for each one the time and tokens of its calls in the last 24 hours, and until when it is paused. On 2027-01-02 only the calls were looked at, and Groq was never asked."""
    calls = tokens = 0
    for used, blocked in keys:
        left = limits[1] - len(used), limits[3] - sum(n for _, n in used)
        if blocked <= now and min(left) > 0:
            calls, tokens = calls + left[0], tokens + left[1]
    return calls, tokens


def seal():
    """What the run depends on. The same all the way, or the score mixes two versions."""
    files = [*sorted((ROOT / "sova").rglob("*.py")), *(HERE / f"{n}.py" for n in ("run_real", "run_loop", "real_tasks", "real_tasks_2", "real_tasks_3", "new_keys", "hidden")), ROOT / "experiments/exp23_real_apps/start.py"]
    return "".join(f"{hashlib.sha256(f.read_bytes().replace(CR, b'')).hexdigest()}  {f.relative_to(ROOT).as_posix()}\n" for f in files)


def problems():
    rows, out = json.loads(ROWS.read_text(encoding="utf-8")) if ROWS.exists() else [], []
    used = spent(rows, _text())
    print(f"{len(rows)} of 10 tasks are scored, {sum(r['right'] for r in rows)} right. {used} of {MOST} calls are used.")
    if len(rows) >= 10:
        out.append("All ten tasks are scored already")
    if used >= MOST:
        out.append(f"All {MOST} calls are used")
    if not SEAL.exists() or SEAL.read_text(encoding="utf-8") != seal():
        out.append("The code is not the frozen one")
    gate, now = online.Gate(online.COUNTS), time.time()
    for model, _ in MODELS:
        s, company, keys = service(model), online.MODELS[model][0], []
        for whose, pause in ((f"{s.key} | ", f"{s.key} | {model} | requests"), (model, model)):
            until = gate.db.execute("select until from blocked where model = ?", (pause,)).fetchone()
            keys.append((gate.db.execute("select time, tokens from calls where substr(model, 1, length(?1)) = ?1 and time > ?2", (whose, now - 86400)).fetchall(), until[0] if until else 0))
        calls, tokens = room(keys, online.MODELS[model][1:], now)
        print(f"  {company}, both keys together: {calls} calls and {tokens} tokens free. Needed: {CALLS * (MOST - used) // MOST} and {TOKENS[company] * (MOST - used) // MOST}")
        if calls < CALLS * (MOST - used) // MOST or tokens < TOKENS[company] * (MOST - used) // MOST:
            out.append(f"Wait for {company}")
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=5).close()
    except OSError:
        out.append("Ollama does not run. Start it first")
    if not QUEUE.exists() or not _sh():
        out.append("The queue D:/slot/slot.sh or Git's sh was not found")
    return out, used


def _text():
    return TEXT.read_text(encoding="utf-8") if TEXT.exists() else ""


def _sh():
    git = shutil.which("git")
    return shutil.which("sh") or next((str(p) for p in ([Path(git).parents[1] / "bin/sh.exe", Path(git).parents[2] / "bin/sh.exe"] if git else []) if p.exists()), None)


def main(check):
    out, _ = problems()
    if out or check:
        print("Not now: " + ". ".join(out) if out else "It may start.")
        return 1 if out else 0
    start = len(_text())
    python = Path(sys.executable).as_posix()
    print("Running. Nothing shows on your desktop. Leave the computer on, about 15 minutes.", flush=True)
    command = f"cd '{ROOT.as_posix()}' && export PYTHONIOENCODING=utf-8 && '{python}' -u -m evals.run_real tasks {BEFORE + cut()} >> '{TEXT.as_posix()}' 2>&1"
    code = subprocess.run([_sh(), QUEUE.as_posix(), "model", "sova-loop", command]).returncode
    print(_text()[start:])
    return code


def cut():
    """The runner adds the calls of the scored tasks itself, but not those of the tasks that were cut off."""
    return spent([], _text()) - BEFORE


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["freeze"]:
        if ROWS.exists():
            sys.exit("The run has begun. The code stays as it was frozen")
        SEAL.write_bytes(seal().encode())
        sys.exit()
    sys.exit(main(sys.argv[1:] == ["check"]))
