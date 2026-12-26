"""One life of the assistant for the kill tests, in its own process: python -m tests.kill_child FOLDER HOME EFFECTS POINT [slow] [WORDS]
It carries out PLAN, clicks yes on every card, and dies without any cleanup when it reaches POINT ("" for never).
Every real rename is written to EFFECTS, outside SOVA's own records."""
import json
import os
import queue
import sys
import time
from datetime import date
from pathlib import Path

from sova import assistant, tools
from sova.planner import Choice
from sova.safety import Folders
from sova.store import Store

TODAY = date(2026, 12, 25)
PLAN = [{"do": "find_files", "words": "invoice", "changed": "", "folder": "", "kind": "any", "order": "name", "take": 0, "look": "all"},
        {"do": "keep_only", "fact": "date", "test": "date_in", "value": "December"},
        {"do": "read_facts", "facts": [{"name": "vendor", "type": "text"}, {"name": "amount", "type": "money"}]},
        {"do": "move_files", "to_folder": "", "folder_per": "vendor"},
        {"do": "make_spreadsheet", "name": "", "folder": "", "columns": ["vendor", "amount"], "sort_by": ""}]
POINTS = {  # name: (what is replaced, its name, before or after the real call, which call)
    "plan saved": (Store, "begin", "after", 1), "while reading": (tools.documents, "read", "after", 4), "a value was checked": (Store, "update", "after", 1),
    "checking card open": (assistant.Assistant, "_wait", "before", 1), "approval card open": (assistant.Assistant, "_wait", "before", 2), "clicked, not saved": (Store, "plan", "before", 1), "changes saved": (Store, "plan", "after", 1),
    "before the intent": (Store, "mark", "before", 5), "after the intent": (Store, "mark", "after", 5), "folder made": (tools.Path, "mkdir", "after", 3), "first rename next": (os, "rename", "before", 1),
    "first renamed": (os, "rename", "after", 1), "middle rename next": (os, "rename", "before", 4), "middle renamed": (os, "rename", "after", 4), "before the record": (Store, "mark", "before", 6), "after the record": (Store, "mark", "after", 6),
    "sheet draft written": (tools, "read_rows", "after", 1), "sheet in place": (os, "rename", "after", 8), "all done": (Store, "forget", "before", 1), "changing again": (os, "rename", "after", 2)}


class FakePlanner:
    folders, today = (), TODAY
    def decide(self, messages): return Choice(tool="several_steps", args={"steps": PLAN})
    def cancel(self): pass
    def memory(self): return {}


def main(folder, home, effects, point, slow="", words="sort my invoices"):
    real = os.rename

    def rename(a, b):
        real(a, b)
        with open(effects, "a", encoding="utf-8") as f:
            f.write(json.dumps([Path(a).name, str(b)]) + "\n")
    os.rename = rename
    if slow:  # leaves time for a kill from outside at any moment
        mark = Store.mark
        Store.mark = lambda *a, **k: (time.sleep(.02), mark(*a, **k), time.sleep(.02))
    if point:
        owner, name, when, nth = POINTS[point]
        call, count = getattr(owner, name), [0]

        def deadly(*a, **k):
            count[0] += not (name == "mkdir" and str(home) in str(a[0]))
            hit = count[0] == nth
            if hit and when == "before":
                os._exit(9)
            out = call(*a, **k)
            if hit:
                os._exit(9)
            return out
        setattr(owner, name, deadly)
    views = queue.Queue()
    a = assistant.Assistant(lambda: tools.Session(Folders([folder], [home]), Store(Path(home) / "log.db")), FakePlanner(), views.put)
    look = Store(Path(home) / "log.db")
    resumed = bool(look.unfinished())
    look.close()
    a.start()
    if not resumed:
        a.say(words)
    while True:
        view = views.get(timeout=60)
        ask = view and view.get("ask")
        if ask and ask["id"]:
            there = sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*") if p.is_file() and not p.name.startswith("~$"))
            print(json.dumps({"card": ask["title"], "text": ask.get("text"), "rows": len(ask["rows"]), "files": there}), flush=True)
            a.answer(ask["id"], {"values": [r["edit"] for r in ask["rows"]]} if ask["title"].startswith("Check") else "yes")
        elif view and (view.get("gone") or ask):
            a._words.put((-1,))  # for an old turn, so it is only taken off the list, once the task before it is completely finished
            a._words.join()
            print(json.dumps({"end": view["line"] if view.get("gone") else ask["title"]}), flush=True)
            a.quit()
            time.sleep(.2)
            return


if __name__ == "__main__":
    main(*sys.argv[1:])
