"""The reference task, start to finish: python -m evals.reference OUT.json [RUNS] [MODEL]
The real model and the whole assistant. Only the window is replaced, by a user who corrects marked values and clicks.
The sentence is always the same. The invoices, vendors, amounts, allowed folders and the other files differ in each run.
A run counts only if every December invoice is in its vendor's folder, the report is right, and nothing else has changed."""
import atexit
import hashlib
import json
import queue
import random
import sys
import time
from contextlib import closing
from datetime import date
from pathlib import Path

import docx

from sova.assistant import Assistant
from sova.planner import MODEL, Planner
from sova.safety import Folders, clean_name
from sova.store import Store
from sova.tasks import REPORTS
from sova.tools import Session, read_rows
from tests.samples import LAYOUTS, VENDORS, make, save

from .helpers import remove, temp_folder

SENTENCE = "Find all invoices from December, extract vendor names and amounts, organize them by vendor and generate an Excel report."
TODAY = date(2026, 12, 25)
MORE = VENDORS + ["Fabrikam Inc", "Tailspin Toys", "Wide World Importers", "Adventure Works", "Litware GmbH", "Proseware & Co", "O'Neil Partners", "Zürich Druck AG"]
PLACES = ["Documents", "Downloads", "Finance", "Work", "Paperwork", "Projects", "Office"]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def page(path, *lines):
    d = docx.Document()
    for line in lines:
        d.add_paragraph(line)
    d.save(path)


def others(folder, rnd):
    """Files that are not December invoices, though some come close."""
    page(folder / "receipt.docx", "RECEIPT", f"Shop: {rnd.choice(MORE)}", "Date: 2026-12-04", "Total: $12.00")
    page(folder / "lease.docx", "Lease agreement", "Landlord: Contoso Homes", "Date: 2026-12-01", "The tenant pays each invoice within thirty days of the day on which it was sent.")
    page(folder / "letter.docx", "Dear Sam,", "Thank you for your letter of 3 December 2026.", "We will send the invoice for the repair at the end of next week, as we agreed on the phone.")
    (folder / "december notes.txt").write_text("ask about the invoice")
    (folder / "broken.pdf").write_bytes(b"%PDF-1.4 not really")


def run(seed, model=MODEL):
    rnd, tmp = random.Random(seed), temp_folder("sova_ref_")
    roots = [tmp / n for n in rnd.sample(PLACES, rnd.randint(1, 4))]
    for r in roots:
        r.mkdir()
    base = roots[0]
    truth = make(base, rnd.choice([18, 24, 30]), seed, rnd.sample(MORE, rnd.randint(3, 6)))
    others(base, rnd)
    content = {sha(p): v for p, v in truth.items()}
    before = {p: sha(p) for r in roots for p in r.rglob("*") if p.is_file()}
    views, log = queue.Queue(), {"seed": seed, "files": len(before), "cards": 0, "corrected": 0, "problem": None}
    a = Assistant(lambda: Session(Folders(roots, [tmp / "home"]), Store(tmp / "home" / "log.db")), Planner([], model, TODAY), views.put)
    a.start()
    atexit.register(lambda: (a.quit(), a._thread.join(30)))  # it holds files in tmp
    begin = time.perf_counter()
    a.say(SENTENCE)
    try:
        while True:
            view = views.get(timeout=120)
            ask = view and view.get("ask")
            if not ask:
                if view and view.get("gone"):
                    log["end"] = view["line"]
                    break
                continue
            if "Check " in ask["title"]:  # the person looks at the page and corrects what is marked
                log["cards"] += 1
                name = ask["title"].removeprefix("Check ").split(" (")[0]
                known = next((v for p, v in truth.items() if p.name == name and any(r["edit"] and r["edit"].split()[-1] in " ".join(v) for r in ask["rows"])), None) or next((v for p, v in truth.items() if p.name == name), None)
                if known is None:
                    a.answer(ask["id"], None)
                    continue
                right = {"vendor": known[0], "name": known[0], "seller": known[0], "date": known[2], "amount": known[3], "total": known[3]}
                values = []
                for r in ask["rows"]:
                    want = next((v for k, v in right.items() if k in r["name"].casefold()), r["edit"])
                    values.append(want if r.get("note") or ask.get("text") else r["edit"])
                    log["corrected"] += values[-1] != r["edit"]
                a.answer(ask["id"], {"values": values})
            elif ask.get("yes"):
                log["approval"] = [ask["title"], ask.get("text")]
                a.answer(ask["id"], "yes")
            elif ask["id"]:
                raise AssertionError(f"unexpected question: {ask}")
            else:
                log["end"] = ask["title"]
                log["listed"] = [r["name"] + ": " + r.get("note", "") for r in ask.get("rows", [])]
                break
        a._words.join()
        december = {h: v for h, v in content.items() if v[2].startswith("2026-12")}
        now = {p: sha(p) for r in roots for p in r.rglob("*") if p.is_file()}
        made = [p for p in now if p.parent.name == REPORTS]
        assert len(made) == 1, f"reports: {made}"
        assert sorted(h for p, h in now.items() if p not in made) == sorted(before.values()), "a file was lost or changed"
        for p, h in now.items():
            if h in december:
                assert p.parent == base / clean_name(december[h][0]), f"in the wrong place: {p.relative_to(tmp)}"
            elif p not in made:
                assert before.get(p) == h, f"moved without a reason: {p.relative_to(tmp)}"
        head, *rows = read_rows(made[0])
        assert len(head) == 4 and head[0] == "file" and "vendor" in head[1] and head[3].endswith("currency"), f"columns {head}"
        names = {p.name: h for p, h in now.items() if h in december}
        assert sorted((r[1], f"{r[2]:.2f}") for r in rows) == sorted((v[0], v[3]) for v in december.values()), "the report does not match"
        assert all(r[0] in names for r in rows) and [r[1].casefold() for r in rows] == sorted(r[1].casefold() for r in rows), "names or order in the report"
        assert not list(tmp.rglob("~$*"))
        log["december"] = len(december)
    except (AssertionError, queue.Empty) as e:
        log["problem"] = f"{type(e).__name__} {e}"
    log["seconds"] = round(time.perf_counter() - begin, 1)
    with closing(Store(tmp / "home" / "log.db")) as s:
        log["measure"], log["saved_left"] = s.measures(1), len(s.unfinished())
    a.quit()
    time.sleep(.3)
    remove(tmp)
    return log


if __name__ == "__main__":
    out, runs = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 100
    logs = []
    for seed in range(first, first + runs):
        logs.append(run(seed, sys.argv[3] if len(sys.argv) > 3 else MODEL))
        print("ok  " if not logs[-1]["problem"] else "MISS", json.dumps({k: v for k, v in logs[-1].items() if k != "measure"}, ensure_ascii=True)[:900], flush=True)
        Path(out).write_text(json.dumps(logs, indent=1), encoding="utf-8")
    print(f"{sum(not x['problem'] for x in logs)} of {len(logs)} complete")
