"""SOVA is killed at 20 points of a task and by another program at 6 random moments. It must finish the job in its next life without doing anything twice."""
import hashlib
import json
import random
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pytest

from sova.store import Store
from sova.tools import read_rows
from tests.kill_child import POINTS
from tests.samples import LAYOUTS, VENDORS, save

ROOT = Path(__file__).parent.parent
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def life(box, point, *more):
    return subprocess.Popen([sys.executable, "-m", "tests.kill_child", str(box / "docs"), str(box / "home"), str(box / "effects"), point, *more], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")


def fill(box):
    """Seven invoices from December, one of them a picture, and two others."""
    (box / "docs").mkdir(parents=True)
    for i, (kind, day) in enumerate([("docx", 1), ("xlsx", 2), ("docx", 3), ("pdf", 4), ("png", 5), ("docx", 6), ("pdf", 7), ("docx", None), ("xlsx", None)]):
        d = date(2026, 12, day) if day else date(2026, 11, 20)
        save(box / "docs" / f"doc{i}.{kind}", kind, LAYOUTS[0](VENDORS[i % 3], f"INV-{i}", d, 100.5 + i), d, 100.5 + i)


ONE = threading.Lock()  # python-docx once failed while seven threads made documents at the same time


def story(box, point):
    """Kill it at `point`, then start it again. Returns everything needed to judge what happened."""
    with ONE:
        fill(box)
    start = {p.name: sha(p) for p in (box / "docs").iterdir()}
    lives = []
    if isinstance(point, str):
        for p in [point, point] if point == "changing again" else [point]:
            child = life(box, p)
            out, err = child.communicate(timeout=90)
            lives.append((child.returncode, out, err))
    else:  # another program ends it, at a moment nobody chose
        child, lines = life(box, "", "slow"), []
        for line in child.stdout:
            lines.append(line)
            if '"card": "Move' in line:
                time.sleep(point)
                child.kill()
        child.wait()
        lives.append((9 if child.returncode else 0, "".join(lines), ""))
    at_kill = {str(p.relative_to(box / "docs")): p.stat().st_ino for p in (box / "docs").rglob("*.xlsx") if "~$" not in p.name}
    there = sorted(str(p.relative_to(box / "docs")) for p in (box / "docs").rglob("*") if p.is_file() and not p.name.startswith("~$"))
    waiting = Store(box / "home" / "log.db")
    left = len(waiting.unfinished())
    waiting.close()
    child = life(box, "")
    out, err = child.communicate(timeout=90)
    return start, lives, at_kill, there, left, (child.returncode, out, err)


MOMENTS = [round(random.Random(5).uniform(0.02, 0.6) + i * 0.08, 3) for i in range(6)]


@pytest.fixture(scope="module")
def stories(tmp_path_factory):
    where = {p: tmp_path_factory.mktemp("kill") for p in [*POINTS, *MOMENTS]}
    with ThreadPoolExecutor(7) as pool:
        jobs = {p: pool.submit(story, box, p) for p, box in where.items()}
        return {p: (where[p], j.result()) for p, j in jobs.items()}


@pytest.mark.parametrize("point", [*POINTS, *MOMENTS])
def test_killed_then_finished_without_repeating(stories, point):
    box, (start, lives, at_kill, there, left, (code, out, err)) = stories[point]
    docs = box / "docs"
    assert all(c == 9 for c, _, _ in lives), f"it was not killed: {lives}"
    assert left == 1, "the task was not saved"
    assert code == 0, err
    cards = [json.loads(line) for line in out.splitlines()]
    # the second life asks before it changes anything
    files = {str(p.relative_to(docs)) for p in docs.rglob("*") if p.is_file()}
    first = cards[0]
    assert first.get("card", "").endswith("interrupted?") or first.get("end", "").startswith("Finished"), first
    assert first.get("files", there) == there, "something changed before the click"
    assert cards[-1]["end"] in ("Done: 8 changes made and checked", "Finished: 8 changes made"), "it must not call a finished change failed"
    # each change happened exactly once over all lives
    effects = [json.loads(line) for line in (box / "effects").read_text(encoding="utf-8").splitlines()]
    want = Counter([*(f"doc{i}.{k}" for i, k in enumerate("docx xlsx docx pdf png docx pdf".split())), "~$sova Invoice 2026-12.xlsx"])
    got = Counter(name for name, _ in effects)
    assert not got - want, f"done twice: {effects}"
    missing = want - got
    if missing:  # a kill from outside can land between the real change and this test's own note of it. Then SOVA must have found it done
        store = Store(box / "home" / "log.db")
        found = [x for x in store.lines(500) if x["result"] == "found done after a crash"]
        store.close()
        assert not isinstance(point, str) and missing.total() == 1 == len(found), effects
    assert len({target for _, target in effects}) == 8 - missing.total()
    # and the result is what an undisturbed run gives
    for i, kind in enumerate("docx xlsx docx pdf png docx pdf docx xlsx".split()):
        name = f"doc{i}.{kind}"
        assert sha(docs / (VENDORS[i % 3] if i < 7 else "") / name) == start[name]
    report = docs / "SOVA reports" / "Invoice 2026-12.xlsx"
    assert len(files) == 10 and [r[2] for r in read_rows(report)[1:]] == [100.5, 103.5, 106.5, 102.5, 105.5, 101.5, 104.5]
    for name, number in at_kill.items():
        if "reports" in name:
            assert report.stat().st_ino == number, "the finished report was written again"
    store = Store(box / "home" / "log.db")
    assert store.unfinished() == [] and store.measures()[-1]["tool"] == "resume"
    store.close()


def test_nothing_from_documents_stays_after_the_task(stories):
    """Amounts and typed values are erased with the task. File and folder names stay in the action log, as before."""
    for box, _ in stories.values():
        store = Store(box / "home" / "log.db")  # open, so that a side file of the database would be seen too
        kept = b"".join(p.read_bytes() for p in (box / "home").glob("log.db*"))
        store.close()
        assert kept and not any(word in kept for word in (b"100.5", b"text_has", b"keep_only"))
