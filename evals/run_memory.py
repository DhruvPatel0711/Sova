"""Scores the search in the history: python -m evals.run_memory dev | final. Takes a second and uses no model.
A query is right if the entry it is about is among the first three."""
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

from evals import memory as M
from sova.store import Store

sys.stdout.reconfigure(encoding="utf-8")


def load(entries, folder):
    """The made-up history, written through the real store and then given its own dates."""
    store, tags = Store(Path(folder) / "log.db"), {}
    for tag, day, time, said, did, names in sorted(entries, key=lambda e: e[1:3]):
        i, d = store.open_entry(), date.fromisoformat(day)
        store.write_entry(time=f"{day}T{time}:00+05:30", day=f"{d.day} {d:%A %B %Y}", said=said, did=did, names="\n".join(n.strip() for n in names.split(";")), outcome="done")
        if tag:
            tags[tag] = i
    store.entry = None
    return store, tags


def score(entries, queries, find=lambda store, q: [e["id"] for e in store.entries(q, 10, M.TODAY)[1]]):
    with tempfile.TemporaryDirectory() as folder:
        store, tags = load(entries, folder)
        out = [(q, kind, (found := find(store, q)), found.index(tags[t]) + 1 if tags[t] in found else 0) for q, t, kind in queries]
        store.close()
    return out


if __name__ == "__main__":
    final = sys.argv[1] == "final"
    out = score(*((M.ENTRIES, M.QUERIES) if final else (M.DEV_ENTRIES, M.DEV_QUERIES)))
    right, of = Counter(k for _, k, _, at in out if 0 < at < 4), Counter(k for _, k, *_ in out)
    for q, kind, _, at in out:
        if not 0 < at < 4:
            print(f"MISSED  {kind}: {q}  (place {at or 'none'})")
    print(f"Top 3: {sum(right.values())} of {len(out)}. First: {sum(at == 1 for *_, at in out)}.  " + ", ".join(f"{k} {right[k]}/{n}" for k, n in of.items()))
