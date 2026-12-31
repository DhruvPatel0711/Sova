"""Small helpers for the scoring scripts."""
import atexit
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

_made = set()


def temp_folder(prefix="sova_"):
    """A new temporary folder. It is deleted when the script ends, also after an error. What holds its files must be closed first:
    atexit.register() that after this call, because the last one registered runs first."""
    folder = Path(tempfile.mkdtemp(prefix=prefix)).resolve()
    _made.add(folder)
    atexit.register(remove, folder)
    return folder


def remove(folder, limit=15):
    """Delete a folder from temp_folder(), and no other. A window or browser that is closing may hold it for a moment. Says so if it stays."""
    if folder not in _made:
        raise ValueError(f"Not made by this script: {folder}")
    end = time.monotonic() + limit
    while folder.exists():
        try:
            shutil.rmtree(folder)
        except OSError as e:
            if time.monotonic() > end:
                print(f"STILL THERE: {folder} ({e})", flush=True)
                return False
            time.sleep(0.2)
    return True


def words(t):
    t = t.lower().replace("first of december", "1st of december").replace(" one ", " 1 ")
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[.\-](?=\w)", " ", t)).split()


def errors(a, b):  # word edit distance
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def loaded():
    out = subprocess.run(["ollama", "ps"], capture_output=True, text=True).stdout
    return [x.split()[0] for x in out.splitlines()[1:] if x.strip()]


def share_counter():
    """For a check that starts SOVA with temporary settings: its Gemini calls count with all others, or it would have a daily limit of its own."""
    from sova import app, online
    app.for_sova = lambda path, *more, **what: online.for_sova(online.COUNTS, *more, **what)
