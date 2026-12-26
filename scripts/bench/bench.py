"""Repeatable timings: python scripts/bench/bench.py files|sort|startup|model|plan [--runs 5] [--out FILE.json]
Everything happens in a temporary folder with made-up files. Nothing reads or writes the real settings, history or documents.
`model` and `plan` need Ollama. They load SOVA's model and unload it again. Do not change this file after a baseline is recorded (see PERF.md)."""
import argparse
import ctypes
import json
import os
import queue
import random
import statistics
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # this copy of SOVA, so that an old and a new copy can be compared
ENV = os.environ | {"PYTHONPATH": str(ROOT)}
BUSY = 25  # percent of the processor in use by others above which nothing is measured
clock = time.perf_counter


def load(seconds=2.0):
    """How busy the whole computer is, in percent."""
    def times():
        out = [ctypes.c_uint64() for _ in range(3)]
        ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, out))
        return [t.value for t in out]  # idle, kernel (with idle), user
    a = times()
    time.sleep(seconds)
    idle, kernel, user = (y - x for x, y in zip(a, times()))
    return round(100 * (1 - idle / (kernel + user)), 1)


def quiet(patience=600):
    end = time.monotonic() + patience
    while (now := load()) > BUSY:
        if time.monotonic() > end:
            sys.exit(f"The computer is busy ({now}%). Nothing was measured.")
        time.sleep(5)
    return now


def repeat(work, runs):
    """One run to warm up, then the measured ones. `work` returns {name: seconds}."""
    work()
    rows = [work() for _ in range(runs)]
    return {name: [r[name] for r in rows] for name in rows[0]}


@contextmanager
def session(where):
    from sova.safety import Folders
    from sova.store import Store
    from sova.tools import Session
    folder, home = where / "Documents", where / "home"
    folder.mkdir(exist_ok=True)
    s = Session(Folders([folder], [home]), Store(home / "log.db"))
    s.folder = folder.resolve()
    try:
        yield s
    finally:
        s.store.close()


# --- a request that finds a file, without the model ------------------------

WORDS = "budget lease letter photo report ticket recipe minutes survey poster manual roster".split()


def tree(folder, count):
    """`count` small files, 25 in a folder, folders two deep."""
    rnd = random.Random(3)
    for i in range(count):
        d = folder / f"Area {i // 250}" / f"Part {i // 25}"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{rnd.choice(WORDS)} {i:05}.{rnd.choice(('pdf', 'docx', 'txt', 'jpg'))}").write_bytes(b"x")


def files(runs):
    from sova import apps, assistant
    from sova.planner import SHAPES, Choice
    from sova.safety import Folders
    from sova.store import Store
    from sova.tools import Session
    apps.installed = lambda *a, **k: {}  # it asks Windows for the apps in the background, which has nothing to do with files

    class Planner:
        folders, today, folder = (), None, ""
        def decide(self, messages): return Choice(tool="search_files", args=SHAPES["search_files"](folder=self.folder, kind="any", name="lease 00", changed_from="", changed_to="", sort="name").model_dump())
        def cancel(self): pass
        def memory(self): return {}

    out, scans = {}, {}
    for count in (600, 3000):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            folder, home, views, planner = Path(t) / "Documents", Path(t) / "home", queue.Queue(), Planner()
            tree(folder, count)

            def start():
                a = assistant.Assistant(lambda: Session(Folders([folder], [home]), Store(home / "log.db")), planner, views.put)
                begin = clock()
                a.start()
                a._words.put((-1,)); a._words.join()  # taken off the list once the names are listed
                return a, clock() - begin

            def once():
                a, took = start()
                a.quit(); a.wait()
                return {f"{count} files, listing at the start": took}
            out |= repeat(once, runs)
            a, _ = start()
            calls, call = [0], a.session.call
            a.session.call = lambda name, *x, **k: (calls.__setitem__(0, calls[0] + (name == "search_files")), call(name, *x, **k))[1]

            def ask(words, how="typed", where=""):
                planner.folder, calls[0] = where, 0
                begin = clock()
                a.say(words, how)
                while not ((view := views.get(timeout=120)) and (view.get("ask") or view.get("gone"))):
                    pass
                took = clock() - begin
                assert view["ask"]["title"].startswith("Found"), view
                a._words.join()
                return took

            def work():
                row = {}
                for name, args in (("typed", ()), ("typed, folder named", ("typed", "Part 7")), ("spoken", ("spoken",))):
                    row[f"{count} files, {name}"] = ask("find the lease 00", *args)
                    scans[f"{count} files, {name}"] = calls[0]
                return row
            out |= repeat(work, runs)
            a.quit()
            a.wait()
    return out, {"scans of the folder in one request": scans}


# --- 30 invoices sorted by month -------------------------------------------

def sort(runs):
    from sova import tasks
    from tests.samples import make
    from tests.test_tasks import PRESET, user_who_knows

    def work():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t, session(Path(t)) as s:
            review, asked = user_who_knows(make(s.folder)), []
            begin = clock()
            r = tasks.sort_documents(s, s.folder, PRESET, "2026-12", review, lambda a: asked.append(clock()) or True)
            end = clock()
            assert r["moves"] and not r["left"] and not r["failed"], r
            return {"read 30 documents": asked[0] - begin, "move and write the report": end - asked[0], "whole task": end - begin}
    return repeat(work, runs), {}


# --- starting ----------------------------------------------------------------

SPEECH = "import time; b=time.perf_counter(); from sova.voice import Recognizer; Recognizer(); print(time.perf_counter()-b)"


def startup(runs):
    def python(*args):
        begin = clock()
        done = subprocess.run([sys.executable, *args], cwd=ROOT, env=ENV, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return clock() - begin
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        (Path(t) / "docs").mkdir(); (Path(t) / "home").mkdir()
        (Path(t) / "home/config.toml").write_text(f"folders = ['{Path(t) / 'docs'}']\n", encoding="utf-8")
        return repeat(lambda: {"python alone": python("-c", "pass"), "sova log": python("-m", "sova.cli", "--home", f"{t}/home", "log"), "load the SOVA window's code": python("-c", "import sova.desk"),
                               "load the assistant's code": python("-c", "import sova.app"), "load the speech model": python("-c", SPEECH)}, runs), {}


# --- the model ---------------------------------------------------------------

CHOOSE = ["Find all PDF files in Documents", "Read contract.docx", "Move scan1.pdf into the folder Archive", "What is the invoice number in march.pdf?", "Phone my dentist and book an appointment"]
PLANS = ["Sort the photos in Pictures into folders by month", "Make a spreadsheet of all my payslips with the month, gross pay and net pay, sorted by month"]
FOLDERS = ["Documents", "Downloads", "Pictures", "Reports", "Projects", "Finance"]


def _planner():
    from sova.planner import Planner
    return Planner(FOLDERS, today=date(2026, 12, 24))


def _timed(p, how, text, parts):
    begin = clock()
    getattr(p, how)([{"role": "user", "content": text}])
    took = clock() - begin
    parts.setdefault(how, []).append({k: round(v, 3) for k, v in p.last.items()})
    return took


def _unload(p):
    p._ask("POST", "/api/generate", {"model": p.model, "keep_alive": 0})
    time.sleep(2)


def model(runs):
    """Different requests one after another, so that only the fixed part of the prompt can be remembered."""
    p, parts, cold = _planner(), {}, []
    for _ in range(3):
        _unload(p)
        begin = clock()
        p.warm()
        cold.append(clock() - begin)
    out = repeat(lambda: {"choose a tool": statistics.median(_timed(p, "choose", text, parts) for text in CHOOSE)}, runs)
    _unload(p)
    return out | {"load the model": cold}, {"parts": parts["choose"][len(CHOOSE):]}


def plan(runs):
    """As in the app: `warm` has prepared the prompt for one tool, then the request turns out to need a plan."""
    p, parts, notes = _planner(), {}, {}

    def work():
        row = {"after warm": [], "after another plan": []}
        for i, text in enumerate(PLANS):
            p.warm()
            row["after warm"].append(_timed(p, "plan", text, parts))
            row["after another plan"].append(_timed(p, "plan", PLANS[1 - i], parts))
        p.warm()
        return {f"plan several steps, {k}": statistics.mean(v) for k, v in row.items()}
    out = repeat(work, runs)
    _unload(p)
    return out, {"parts": parts["plan"][2 * len(PLANS):]}


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("what", choices=("files", "sort", "startup", "model", "plan"))
    a.add_argument("--runs", type=int, default=5)
    a.add_argument("--out", type=Path)
    a = a.parse_args()
    import sova
    assert Path(sova.__file__).is_relative_to(ROOT), sova.__file__
    before = quiet()
    times, notes = globals()[a.what](a.runs)
    result = {"what": a.what, "code": str(ROOT), "when": time.strftime("%Y-%m-%d %H:%M"), "busy before, %": before, "busy after, %": load(), "times": times, "notes": notes}
    if a.out:
        a.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"{a.what}: computer {before}% busy before and {result['busy after, %']}% after")
    for name, seconds in times.items():
        print(f"  {name:45} median {statistics.median(seconds):7.3f} s   {min(seconds):.3f} to {max(seconds):.3f}   ({len(seconds)} runs)")
    for name, note in notes.items():
        if name != "parts":
            print(f"  {name}: {note}")


if __name__ == "__main__":
    main()
