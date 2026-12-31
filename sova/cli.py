"""Command line: sova app | start | sort | photos | largest | log | missed | icons"""
import argparse
import os
import sys
from pathlib import Path

from . import tasks
from .apps import ALLOWED, Desktop
from .browser import Browser
from .config import HOME, settings
from .documents import Found, parse
from .safety import Folders, ToolError, plain
from .store import Store
from .tools import Session


def open_session(home, full=False):
    """`full` is Full control. It comes only from a click in the SOVA window, never from the settings file."""
    config = settings(home)
    folders = config.get("folders", [])
    if not folders:
        raise ToolError(f"No folders are allowed yet. Add one to {home / 'config.toml'}")
    return Session(Folders(folders, protected=[home]), Store(home / "log.db"), Desktop(config.get("apps", ALLOWED)), Browser(home), auto=config.get("mode") == "auto", full=full)


def answer(prompt):
    try:
        return input(prompt).strip()
    except EOFError:  # nobody is there to answer
        return None


def asker(root):
    def short(path):
        path = Path(path)
        return plain(path.relative_to(root) if path.is_relative_to(root) else path)

    def ask(actions):
        print(f"\nSOVA wants to do {len(actions)} thing{'s' * (len(actions) != 1)} in {plain(root)}:")
        new = set()
        for tool, a in actions:
            if tool == "move_file":
                parent = Path(a["destination"]).parent
                note = "" if parent.exists() or parent in new else "  (new folder)"
                new.add(parent)
                print(f"  Move     {short(a['source'])}  ->  {short(a['destination'])}{note}")
            elif tool == "write_spreadsheet":
                print(f"  {'Replace ' if a['replace'] else 'Create  '} {short(a['path'])}  ({len(a['rows']) - 1} rows)")
            else:
                print(f"  {tool}  {plain(a)}")
        return (answer("\nType yes to do exactly this: ") or "").casefold() == "yes"
    return ask


def reviewer(specs):
    kinds = {s.name: s.type for s in specs}

    def review(path, found):
        print(f"\nPlease check {plain(path.name)}. Enter keeps a value, s skips this file.")
        out = dict(found)
        for name, f in found.items():
            if not f.review:
                print(f"  {name}: {plain(f.value)}")
                continue
            while True:
                said = answer(f"  {name} [{plain(f.value or '')}] ({plain(f.review)}): ")
                if said is None or said.casefold() == "s":
                    return None
                if not said and f.value:
                    out[name] = Found(name, f.value, f.currency)
                    break
                if value := parse(kinds[name], said):
                    out[name] = Found(name, value[0], value[1] or f.currency)
                    break
                print("    " + {"date": "Write the date as 2026-12-31.", "money": "Write the amount as 1234.50.", "text": "A value is needed."}[kinds[name]])
        return out
    return review


def report(result, what):
    for path, why in result["left"]:
        print(f"  Left alone: {plain(path.name)} ({plain(why)})")
    if result["failed"] is None:
        print("Nothing was changed.")
        return 1
    for tool, a, why in result["failed"]:
        print(f"  FAILED: {plain(a.get('source') or a.get('path'))}: {plain(why)}")
    print(what if not result["failed"] else f"Finished with {len(result['failed'])} problem(s).")
    return 1 if result["failed"] else 0


def main(argv=None):
    for stream in filter(None, (sys.stdout, sys.stderr)):  # started from an icon there are none
        stream.reconfigure(errors="replace")
    p = argparse.ArgumentParser(prog="sova", description="Safe file tasks. Changes always ask first.")
    p.add_argument("--home", type=Path, default=HOME, help="where settings and the log are kept")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("app", help="open the SOVA window: run, settings and style")
    sub.add_parser("icons", help="put SOVA on the desktop and in the Start menu")
    sub.add_parser("start", help="speak or type, and approve on screen")
    s = sub.add_parser("sort", help="sort a month of documents into folders and write a report")
    s.add_argument("folder"); s.add_argument("--month", required=True, help="2026-12, or 12 for the latest December"); s.add_argument("--preset", default="invoices")
    s = sub.add_parser("photos", help="rename photos by the date they were taken"); s.add_argument("folder")
    s = sub.add_parser("largest", help="list the largest files"); s.add_argument("folder"); s.add_argument("--count", type=int, default=10)
    s = sub.add_parser("log", help="show what SOVA did"); s.add_argument("--count", type=int, default=50)
    sub.add_parser("missed", help="list the requests SOVA could not do, to make tests of them")
    a = p.parse_args(argv)
    session = None
    try:
        if a.command in ("app", "icons"):
            from . import desk
            return desk.main(a.home.resolve()) if a.command == "app" else desk.icons()
        session = open_session(a.home.resolve())
        if a.command == "start":
            from .app import run
            session.store.close()
            return run(a.home.resolve())
        if a.command == "log":
            for x in session.store.lines(a.count):
                print("  ".join(plain(x[k]) for k in ("time", "tool", "result", "verified", "approval", "args")))
            return 0
        if a.command == "missed":
            for when, said in session.store.missed():
                print(f"{when[:16]}  {plain(said)}")
            return 0
        folder, store = session.folders.check(os.path.abspath(a.folder)), session.store
        store.open_entry()
        store.write_entry(said=f"sova {a.command} {plain(folder)}" + (f" --month {plain(a.month)}" if a.command == "sort" else ""))
        if a.command == "largest":
            for f in tasks.largest_files(session, folder, a.count):
                print(f"{f['size'] / 1e6:10.1f} MB  {plain(Path(f['path']).relative_to(folder))}")
            return 0
        if a.command == "photos":
            r = tasks.rename_photos(session, folder, asker(folder))
            return report(r, f"Renamed {r['moves']} photo(s).")
        preset, month = tasks.load_preset(a.preset), tasks.parse_month(a.month)
        print(f"Looking for {preset['title'].lower()} dated {month}...")
        r = tasks.sort_documents(session, folder, preset, month, reviewer(preset["fields"]), asker(folder))
        if not r["matched"]:
            return report(r, f"No documents dated {month} were found.")
        return report(r, "Everything is already sorted." if r.get("done") else f"Moved {r['moves']} of {r['matched']} documents. Report: {plain(r['report'])}")
    except ToolError as e:
        print(f"Stopped: {plain(e)}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
    finally:
        if session:
            store = session.store
            if store.entry is not None:
                moved = [f"{old} → {new}" if old else new for old, new in store.changes()]
                store.write_entry(outcome="done", did=f"{len(moved)} files changed" if moved else "Nothing was changed", names="\n".join(map(plain, moved)))
            store.close()


if __name__ == "__main__":
    sys.exit(main())
