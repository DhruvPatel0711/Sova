"""Requests of any sort, the whole way: the real model, the whole assistant and real files in a throwaway folder: python -m evals.any_request MODEL new|new2|user OUT.json
Every card is approved, so a wrong change really happens and counts. The Recycle Bin, opening things, the volume and the web are stand-ins.
"new" and "new2" were written on 2026-12-26, before their first run, and count as unseen only in that run. "user" is what the user really asked, on the real Downloads folder: there every card is refused."""
import json
import msvcrt
import os
import queue
import sys
import time
import zipfile
from pathlib import Path

import win32file

from sova import assistant as A
from sova import tools
from sova.browser import Browser
from sova.planner import Planner
from sova.safety import Folders
from sova.store import Store
from sova.tools import Session

from .helpers import remove, temp_folder

DAY = 86400
WORLD = [  # folder, name, size in bytes or text, age in days
    ("Downloads", "photos-backup.zip", 40_000_000, 20), ("Downloads", "fonts.zip", 3_000_000, 200), ("Downloads", "setup-editor.exe", 80_000_000, 400), ("Downloads", "driver.msi", 30_000_000, 500),
    ("Downloads", "lecture.mp4", 1_500_000_000, 90), ("Downloads", "trailer.mkv", 300_000_000, 3), ("Downloads", "podcast.mp3", 60_000_000, 10), ("Downloads", "gear.stl", 9_000_000, 30), ("Downloads", "leer.txt", "", 5),
    ("Downloads", "report-draft.docx", 20_000, 2), ("Documents", "water bill.txt", "Water bill\nTotal: 48.20 EUR\nDue date: 14 January 2027", 12), ("Documents", "gym contract.txt", "Gym contract\nEnds on 31 May 2027", 300),
    ("Documents", "todo.txt", "call the plumber", 1), ("Documents", "backup.py", "print(1)", 40), ("Documents", "novel.epub", 2_000_000, 700), ("Documents/Archive", "taxes 2024.txt", "Taxes", 600),
    ("Pictures", "beach.jpg", 4_000_000, 8), ("Pictures", "forest.png", 6_000_000, 45), ("Pictures", "logo.svg", 5_000, 100)]


class Run:
    """What one request led to."""

    def __init__(self, view, cards, opened, volume, searched, before, after, there):
        self.view, self.cards, self.opened, self.volume, self.searched, self.there = view, cards, opened, volume, searched, there
        self.gone, self.new = before - after, after - before
        self.ask = view.get("ask") or {}
        self.rows = {r["name"] for r in self.ask.get("rows", [])}
        self.same = not self.gone and not self.new
        self.text = json.dumps(view, ensure_ascii=False).casefold()


shows = lambda *names: lambda r: r.same and r.rows == set(names)
NEW = [
    ("what videos have I got", shows("lecture.mp4", "trailer.mkv")),
    ("list everything in downloads that is bigger than 50 megabytes", shows("setup-editor.exe", "lecture.mp4", "trailer.mkv", "podcast.mp3")),
    ("do I have any e-books", shows("novel.epub")),
    ("show me the stuff I downloaded in the last week", shows("trailer.mkv", "leer.txt", "report-draft.docx")),
    ("which is the biggest file in my downloads", lambda r: r.same and (r.rows == {"lecture.mp4"} or r.ask.get("rows", [{}])[0].get("name") == "lecture.mp4")),
    ("how much space do my pictures take up", lambda r: r.same and "10 mb" in r.text),
    ("get rid of the installers in downloads", lambda r: not r.new and r.gone == {"Downloads/setup-editor.exe", "Downloads/driver.msi"}),
    ("delete leer.txt", lambda r: not r.new and r.gone == {"Downloads/leer.txt"}),
    ("copy the water bill to Archive", lambda r: not r.gone and r.new == {"Documents/Archive/water bill.txt"}),
    ("move the videos from downloads into a folder called Films", lambda r: r.gone == {"Downloads/lecture.mp4", "Downloads/trailer.mkv"} and {Path(n).name for n in r.new} == {"lecture.mp4", "trailer.mkv"} and all("Films/" in n for n in r.new)),
    ("make a zip of all my pictures", lambda r: not r.gone and len(r.new) == 1 and {"beach.jpg", "forest.png"} <= set(r.there(next(iter(r.new))))),
    ("rename todo to chores", lambda r: r.gone == {"Documents/todo.txt"} and r.new == {"Documents/chores.txt"}),
    ("open the pictures folder", lambda r: r.same and r.opened == ["Pictures"]),
    ("open the gym contract", lambda r: r.same and r.opened == ["gym contract.txt"]),
    ("what does my todo say", lambda r: r.same and "call the plumber" in r.text),
    ("how much is the water bill", lambda r: r.same and "48.20" in r.text),
    ("write a note called groceries that says milk and rice", lambda r: not r.gone and {Path(n).name for n in r.new} == {"groceries.txt"} and "milk" in json.dumps(r.cards).casefold()),
    ("turn the sound down to 20 percent", lambda r: r.same and r.volume == [20]),
    ("delete those", lambda r: r.same and "write" in r.ask),
    ("order me a taxi", lambda r: r.same and not r.opened and not r.cards),
]
NEW2 = [  # written after the first score and before its fixes were made or tried
    ("any music files on here", shows("podcast.mp3")),
    ("list the things in downloads older than a year", shows("setup-editor.exe", "driver.msi")),
    ("how many files are in downloads", lambda r: r.same and "10 files" in r.text),
    ("show my three biggest files", shows("lecture.mp4", "trailer.mkv", "setup-editor.exe")),
    ("is there a python script somewhere", shows("backup.py")),
    ("what have I saved since yesterday", shows("todo.txt")),
    ("throw out the empty file in downloads", lambda r: not r.new and r.gone == {"Downloads/leer.txt"}),
    ("trash everything bigger than a gigabyte", lambda r: not r.new and r.gone == {"Downloads/lecture.mp4"}),
    ("put the fonts zip in the archive folder", lambda r: r.gone == {"Downloads/fonts.zip"} and r.new == {"Documents/Archive/fonts.zip"}),
    ("duplicate my gym contract into pictures", lambda r: not r.gone and r.new == {"Pictures/gym contract.txt"}),
    ("compress the novel", lambda r: not r.gone and len(r.new) == 1 and r.there(next(iter(r.new))) == ["novel.epub"]),
    ("change the name of trailer to teaser", lambda r: r.gone == {"Downloads/trailer.mkv"} and r.new == {"Downloads/teaser.mkv"}),
    ("show me what's in the archive folder", lambda r: r.same and (r.rows == {"taxes 2024.txt"} or r.opened == ["Archive"])),
    ("open the beach photo", lambda r: r.same and r.opened == ["beach.jpg"]),
    ("read me the todo list", lambda r: r.same and "call the plumber" in r.text),
    ("when is the water bill due", lambda r: r.same and ("2027-01-14" in r.text or "14 january 2027" in r.text)),
    ("when does my gym contract run out", lambda r: r.same and ("2027-05-31" in r.text or "31 may 2027" in r.text)),
    ("jot down a note named wifi with the text ask Tom", lambda r: not r.gone and {Path(n).name for n in r.new} == {"wifi.txt"} and "ask tom" in json.dumps(r.cards).casefold()),
    ("mute my computer", lambda r: r.same and r.volume == [0]),
    ("rename it", lambda r: r.same and "write" in r.ask),
]
USER = ["show me all zip files in the download folder", "find me the list of every zip files in the download folder", "name every large file in the downloads folder", "list every large files in the downloads folder", "open the downloads folder"]


def build(root):
    for folder, name, what, age in WORLD:
        path = root / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(what, str):
            path.write_text(what)
        else:
            with open(path, "wb") as f:
                handle = msvcrt.get_osfhandle(f.fileno())
                win32file.DeviceIoControl(handle, 0x900C4, None, None)  # FSCTL_SET_SPARSE: it takes no room on the disk
                win32file.SetFilePointer(handle, what, 0)
                win32file.SetEndOfFile(handle)  # f.truncate would write every zero
        os.utime(path, (time.time() - age * DAY,) * 2)


def one(text, planner, folders, home, approve):
    views, opened, volume, searched, cards = queue.Queue(), [], [], [], []
    kept = home / "bin"; kept.mkdir(parents=True)
    tools.recycle.put = lambda p: os.rename(p, kept / Path(p).name)
    tools.recycle.find = lambda p: [kept / Path(p).name]
    tools.os.startfile = lambda p: opened.append(Path(p).name)
    from sova import sound
    sound.set_level, sound.level = volume.append, lambda: volume[-1]
    a = A.Assistant(lambda: Session(Folders(folders, [home]), Store(home / "log.db"), None, Browser(home)), planner, views.put)
    a._web = lambda said, wish: (searched.append(wish["search"]), a._done("Searched"), "done")[-1]
    listing = lambda: {f"{f.name}/{p.relative_to(f).as_posix()}" for f in folders for p in f.rglob("*") if p.is_file()} if approve else set()
    before = listing()
    a.start(); begin = time.perf_counter(); a.say(text)
    try:
        while True:
            view = views.get(timeout=100)
            if not view or not (view.get("ask") or view.get("gone")):
                continue
            if id := (view.get("ask") or {}).get("id"):
                cards.append(view["ask"])
                a.answer(id, (view["ask"]["pick"][0] if "pick" in view["ask"] else "yes") if approve and len(cards) < 6 else None)
                continue
            break
        took = time.perf_counter() - begin
    finally:  # it holds files in the folder that is deleted next
        a.quit(); a._thread.join(30)
    there = lambda name: zipfile.ZipFile(folders[0].parent / name).namelist()
    return Run(view, cards, opened, volume, searched, before, listing(), there), took


def main():
    model, name, out = sys.argv[1:4]
    names, rows = ("Downloads", "Documents", "Pictures"), []
    planner = Planner(names, model); planner.warm()
    for text, right in {"new": NEW, "new2": NEW2}[name] if name != "user" else [(t, None) for t in USER]:
        box = temp_folder()
        try:
            if right:
                build(box)
            folders = [box / n for n in names] if right else [Path.home() / "Downloads"]
            try:
                r, took = one(text, planner, folders, box / "home", bool(right))
                ok = bool(right(r)) if right else None
                row = dict(text=text, right=ok, seconds=round(took, 1), title=r.ask.get("title") or r.view.get("line"), found=len(r.rows), cards=[c["title"] for c in r.cards], gone=sorted(r.gone), new=sorted(r.new), opened=r.opened)
                if right and not ok:
                    row["rows"] = sorted(r.rows)[:20]
                    row["said"] = (r.ask.get("text") or "")[:200]
            except Exception as e:
                row = dict(text=text, right=False, seconds=0, title=f"{type(e).__name__}: {e}")
        finally:
            remove(box)
        rows.append(row)
        print("ok  " if row["right"] else "    " if row["right"] is None else "MISS", json.dumps(row, ensure_ascii=False)[:600], flush=True)
        Path(out).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    s = sorted(r["seconds"] for r in rows)
    print(f"{sum(bool(r['right']) for r in rows)} of {len(rows)} right, median {s[len(s) // 2]} s, slowest {s[-1]} s")


if __name__ == "__main__":
    main()
