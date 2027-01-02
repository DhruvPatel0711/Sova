"""The action log: one line when an action starts and one when it ends, so a crash leaves a trace.
Also the task in progress, so that it can be finished after a crash. It is erased as soon as the task ends.
And the memory: one entry for each request, and what the user picked on cards. The user can delete all of it."""
import json
import sqlite3
from contextlib import suppress
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from . import memory

KEEP = 20  # tasks that can be undone, one after another
COLUMNS = "time, tool, args, approval, result, verified"
KEPT = "said, did, names, day"  # the parts of an entry that can be searched


def _pack(value):
    """Spreadsheet cells keep their type: a date that came back as text would be written as text."""
    for kind, name in ((datetime, "$time"), (date, "$date"), (Decimal, "$number")):  # a datetime is also a date
        if isinstance(value, kind):
            return {name: str(value) if kind is Decimal else value.isoformat()}
    raise TypeError(type(value).__name__)


def _unpack(d):
    kinds = {"$time": datetime.fromisoformat, "$date": date.fromisoformat, "$number": Decimal}
    (name, value), *more = d.items() or [("", None)]
    return kinds[name](value) if name in kinds and not more else d


dump = lambda data: json.dumps(data, default=_pack)
load = lambda text: json.loads(text, object_hook=_unpack)


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, path):
        self.entry = None  # the entry of the request in hand. Whatever is written down meanwhile belongs to it and is deleted with it
        self.private = False  # the request in hand speaks of a secret: the log then keeps only the tool and how it went
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute(f"create table if not exists log (id integer primary key, {COLUMNS})")
        self.db.execute("create table if not exists requests (id integer primary key, time, data)")
        self.db.execute("pragma secure_delete = on")  # erased means overwritten: a task holds words and values from documents
        self.db.execute("create table if not exists tasks (id integer primary key, data)")
        self.db.execute("create table if not exists actions (task, n, tool, args, state, proof, primary key (task, n))")
        # what undo needs: old place, new place and fingerprint. No old place means a new file, no new place means something in an app or on a web page
        self.db.execute("create table if not exists history (id integer primary key autoincrement, batch, time, source, destination, proof)")
        self._make_memory()

    # --- the task in progress ------------------------------------------------

    def begin(self, data):
        return self.db.execute("insert into tasks (id, data, entry) values (?, ?, ?)", (self.batch(), dump(data), self.entry)).lastrowid

    def update(self, task, data):
        self.db.execute("update tasks set data = ? where id = ?", (dump(data), task))

    def plan(self, task, actions):
        """Save the exact list of changes, all or nothing, before the first one is made."""
        self.db.execute("begin")
        try:
            self.db.executemany("insert into actions values (?,?,?,?,'waiting','')", [(task, n, tool, dump(args)) for n, (tool, args) in enumerate(actions)])
        except BaseException:
            self.db.execute("rollback")
            raise
        self.db.execute("commit")

    def mark(self, task, n, state, proof=""):
        """A finished change goes into the history in the same step, so a crash cannot separate the two."""
        self.db.execute("begin")
        try:
            if state in ("done", "unknown"):
                tool, args, before, data = self.db.execute("select tool, args, proof, data from actions join tasks on id = task where task = ? and n = ?", (task, n)).fetchone()
                args, undone = load(args), load(data).get("undo")
                if undone:
                    self.db.execute("delete from history where batch = ? and destination = ?" + ("" if "source" in args else " and source = ?"), (undone, args["source"]) if "source" in args else (undone, "", args["path"]))  # back from another place, or from the Recycle Bin
                else:
                    self.remember(task, args, before)
            self.db.execute("update actions set state = ?, proof = ? where task = ? and n = ?", (state, proof, task, n))
        except BaseException:
            self.db.execute("rollback")
            raise
        self.db.execute("commit")

    def unfinished(self):
        """[(task, data, [(n, tool, args, state, proof)])], oldest first. Only a crash leaves any."""
        return [(task, load(data), [(n, tool, load(args), state, proof) for n, tool, args, state, proof in
                                    self.db.execute("select n, tool, args, state, proof from actions where task = ? order by n", (task,)).fetchall()])
                for task, data in self.db.execute("select id, data from tasks order by id").fetchall()]

    def forget(self, task):
        """`tidy` has to follow, or pieces of it can stay in the file."""
        self._erase(("pragma user_version = 1",), ("delete from actions where task = ?", (task,)), ("delete from tasks where id = ?", (task,)))

    # --- what can be undone --------------------------------------------------

    def batch(self):
        """A number no saved task and no task in the history has."""
        return self.db.execute("select 1 + max((select coalesce(max(id), 0) from tasks), (select coalesce(max(batch), 0) from history))").fetchone()[0]

    def remember(self, batch, args, proof):
        if args.get("source") or args.get("destination") or args.get("path"):
            self._drop_private(batch)
        self.db.execute("insert into history (entry, batch, time, source, destination, proof) values (?,?,?,?,?,?)",
                        (self.entry, batch, _now(), args.get("source", ""), args.get("destination") or args.get("path", ""), proof or args.get("title") or urlsplit(args.get("address", "")).hostname or ""))
        self.db.execute("delete from history where batch not in (select batch from history group by batch order by max(id) desc limit ?)", (KEEP,))

    def last_task(self, entry=None):
        """(batch, [(id, time, source, destination, proof)]) of the last task that changed something, newest change first. With `entry`: of that request."""
        rows = self.db.execute("select batch, id, time, source, destination, proof from history where batch = (select batch from history where ? is null or entry = ? order by id desc limit 1) order by id desc", (entry, entry)).fetchall()
        return rows[0][0] if rows else None, [r[1:] for r in rows]

    def _drop_private(self, batch=0):
        """Undo needs the real names of a request that is not kept because of a password in it. So that undo lasts only until the next change of a file or the next start.
        The row stays without names, or "undo" would take back the task before it. `batch` and tasks that still wait keep theirs."""
        which = "entry is null and source || destination || proof != '' and batch != ? and batch not in (select id from tasks)"
        if self.db.execute(f"select 1 from history where {which}", (batch,)).fetchone():
            self.db.execute("pragma user_version = 1")
            self.db.execute(f"update history set source = '', destination = '', proof = '' where {which}", (batch,))

    def last_is_private(self):
        """Did the last change belong to a request that is not kept?"""
        row = self.db.execute("select entry from history order by id desc limit 1").fetchone()
        return row is not None and row[0] is None

    def drop(self, ids):
        if ids:
            self.db.execute("pragma user_version = 1")
            self.db.executemany("delete from history where id = ?", [(i,) for i in ids])

    # --- the memory ----------------------------------------------------------

    def _make_memory(self):
        run = self.db.execute
        run("begin immediate")  # two programs may open the same file for the first time
        try:
            for table in ("log", "requests", "tasks", "history"):
                if "entry" not in [c[1] for c in run(f"pragma table_info({table})")]:
                    run(f"alter table {table} add column entry")
            # autoincrement: the number of a deleted entry is never used again, so a list that is out of date cannot delete another one
            run("create table if not exists entries (id integer primary key autoincrement, time, said, did, names, day, outcome)")
            run("create table if not exists picks (id integer primary key autoincrement, entry, time, kind, sound, words, picked, unique (kind, sound))")
            if not run("select 1 from sqlite_master where name = 'entries_index'").fetchone():
                run(f"create virtual table entries_index using fts5({KEPT}, content='entries', content_rowid='id', tokenize='porter unicode61 remove_diacritics 2')")
                run("insert into entries_index (entries_index, rank) values ('secure-delete', 1)")  # without this a deleted word stays in the index until a later clean-up
                new, old = (", ".join(f"{x}.{c.strip()}" for c in KEPT.split(",")) for x in ("new", "old"))
                add, drop = f"insert into entries_index (rowid, {KEPT}) values (new.id, {new});", f"insert into entries_index (entries_index, rowid, {KEPT}) values ('delete', old.id, {old});"
                for event, work in (("insert", add), ("delete", drop), ("update", drop + add)):  # the index changes in the same step as the entry, so a crash cannot separate them
                    run(f"create trigger entries_{event} after {event} on entries begin {work} end")
        except BaseException:
            run("rollback")
            raise
        run("commit")

    def open_entry(self, entry=None):
        """A new entry, or an earlier one that goes on if it is still there. It has no words until it is clear that they may be kept."""
        if entry is None or not self.db.execute("select 1 from entries where id = ?", (entry,)).fetchone():
            now = datetime.now()
            entry = self.db.execute("insert into entries (time, said, did, names, day, outcome) values (?, '', '', '', ?, 'started')", (_now(), f"{now.day} {now:%A %B %Y}")).lastrowid
        self.entry = entry
        return entry

    def write_entry(self, **parts):
        """`said`, `did`, `names` or `outcome` of the entry in hand."""
        if self.entry is not None:
            self.db.execute(f"update entries set {', '.join(f'{k} = ?' for k in parts)} where id = ?", (*parts.values(), self.entry))

    def changes(self):
        """(old place, new place) of each file changed for the entry in hand."""
        return self.db.execute("select source, destination from history where entry = ? order by id", (self.entry,)).fetchall()

    def entry_of(self, task):
        return self.db.execute("select entry from tasks where id = ?", (task,)).fetchone()[0]

    def close_entries(self):
        """At the start: what is still open was cut off by a crash, unless its task is waiting to be continued. A clean-up that was cut off is done now."""
        self._drop_private()
        self.tidy()
        self.db.execute("update entries set outcome = 'interrupted' where outcome = 'started' and id not in (select entry from tasks where entry is not null)")

    def entries(self, query="", limit=50, today=None):
        """(how many fit, the first of them). `undo` says that deleting it also takes away an undo."""
        found = [i for i in memory.search(self.db, query, today) if i != self.entry]
        rows = []
        for i in found[:limit]:
            entry = dict(zip(("id", "time", "said", "did", "names", "outcome"), self.db.execute("select id, time, said, did, names, outcome from entries where id = ?", (i,)).fetchone()))
            rows.append(entry | {"names": entry["names"].splitlines(), "undo": bool(self.db.execute("select 1 from history where entry = ? and source != '' limit 1", (i,)).fetchone())})
        return len(found), rows

    def said(self, entry):
        """The words of an entry, or None if it is gone."""
        row = self.db.execute("select said from entries where id = ?", (entry,)).fetchone()
        return row and row[0]

    def missed(self):
        """What the user asked for and SOVA could not do, oldest first. These are the test cases for a later version."""
        return self.db.execute("select time, said from entries where outcome = 'cannot' and said != '' order by id").fetchall()

    def _erase(self, *steps):
        self.db.execute("begin immediate")
        try:
            for step in steps:
                self.db.execute(*step)
        except BaseException:
            self.db.execute("rollback")
            raise
        self.db.execute("commit")

    def clean(self):
        """Write the whole file again. Erased rows are overwritten at once, but SQLite moves rows between pages and then copies of them can stay in the unused part of a page."""
        self.db.execute("vacuum")
        self.db.execute("pragma user_version = 0")

    def tidy(self):
        """`clean`, if something was erased since the last time. If the file is in use it is done after the next request or at the next start: this must never end SOVA's work."""
        if self.db.execute("pragma user_version").fetchone()[0]:
            with suppress(sqlite3.OperationalError):
                self.clean()

    def delete_entry(self, entry, clean=True):
        """The entry and everything that was written down for it, also its undo and a task that waits to be continued."""
        self._erase(("pragma user_version = 1",), ("delete from actions where task in (select id from tasks where entry = ?)", (entry,)),
                    *((f"delete from {table} where entry = ?", (entry,)) for table in ("tasks", "history", "log", "requests", "picks")), ("delete from entries where id = ?", (entry,)))
        clean and self.clean()

    def delete_all(self):
        """Also what belongs to no entry, such as log lines from before there was a memory."""
        self._erase(("pragma user_version = 1",), *((f"delete from {table}",) for table in ("actions", "tasks", "history", "log", "requests", "picks", "entries")))
        self.clean()

    # --- what the user picked on cards ---------------------------------------

    def keep_pick(self, kind, sound, words, picked):
        """Only the last choice for the same words, compared by how they sound. A request that is not kept leaves none."""
        if self.entry is not None:
            self.db.execute("insert or replace into picks (entry, time, kind, sound, words, picked) values (?,?,?,?,?,?)", (self.entry, _now(), kind, sound, words, picked))

    def picked(self, kind, sound):
        row = self.db.execute("select picked from picks where kind = ? and sound = ?", (kind, sound)).fetchone()
        return row and row[0]

    def picks(self):
        return [dict(zip(("id", "kind", "words", "picked"), r)) for r in self.db.execute("select id, kind, words, picked from picks order by id desc")]

    def delete_pick(self, pick):
        self._erase(("pragma user_version = 1",), ("delete from picks where id = ?", (pick,)))
        self.clean()

    # --- the log -------------------------------------------------------------

    def measure(self, data):
        """How one request went: outcome, tool, seconds and memory. Never what was said."""
        self.db.execute("insert into requests (time, data, entry) values (?,?,?)", (_now(), json.dumps(data), self.entry))

    def measures(self, limit=50):
        rows = self.db.execute("select time, data from requests order by id desc limit ?", (limit,)).fetchall()
        return [{"time": t} | json.loads(d) for t, d in reversed(rows)]

    def log(self, tool, args, approval, result, verified):
        if self.private:  # a new file name or an error message can repeat the secret
            args, result = {}, result if result in ("started", "done", "approved", "approved by Auto mode", "refused") else "not done"
        now = datetime.now().astimezone().isoformat(timespec="milliseconds")
        self.db.execute(f"insert into log ({COLUMNS}, entry) values (?,?,?,?,?,?,?)", (now, tool, json.dumps(args, default=str), approval, result, verified, self.entry))

    def lines(self, limit=50):
        rows = self.db.execute(f"select {COLUMNS} from log order by id desc limit ?", (limit,)).fetchall()
        return [dict(zip(COLUMNS.split(", "), r)) for r in reversed(rows)]

    def close(self):
        self.db.close()
