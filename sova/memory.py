"""Finding an entry of the history again. Plain SQLite full-text search (FTS5): no model, and nothing of what is found is ever an instruction."""
import difflib
import re
from contextlib import suppress
from datetime import date

from .safety import ToolError

# Asking words. They say nothing about which entry is meant. Words such as "open" and "read" do, so they stay
SMALL = set("a about again all an and any are at been but by can could did do does for from had has have how i in into is it its last long many me much my of on or our please show sova tell that the their them then there these they this those to was we were what when where which who why with you your".split())
# These never stand in an entry itself, so they choose by date. Names of months and days are found like other words, because each entry holds its own date in words
SPAN = re.compile(r"\b(today|yesterday|(?:this|last|past|previous) (?:week|month|year)|(?:last|past|previous) \w+ (?:days|weeks|months|years))\b", re.I)
WEIGHTS = "3, 1, 2, 1"  # what the user said counts most, then the names of files, then how it ended and the day
MOST = 40  # words looked for. A pasted page must not make the search slow
CLOSE = 0.75  # how alike a misspelt word must be


def wanted(query, today):
    """(words to look for, first day, last day) from what the user typed."""
    from .steps import period  # it knows what a time is, and loading it takes a moment
    first = last = None
    if m := SPAN.search(query):
        with suppress(ToolError):
            first, last = period(m[0], today)
            query = query[:m.start()] + " " + query[m.end():]
    words = re.findall(r"[^\W_]+", query.casefold())
    return [w for w in dict.fromkeys(words) if w not in SMALL][:MOST], first, last


def mended(db, words):
    """A word that is in no entry is replaced by the ones most like it. The words are collected when needed, so there is no list of them to erase."""
    known, out = None, []
    for w in words:
        if len(w) > 3 and not db.execute("select 1 from entries_index where entries_index match ? limit 1", (f'"{w}"',)).fetchone():
            if known is None:
                known = {x for row in db.execute("select said, did, names, day from entries") for x in re.findall(r"[^\W\d_]{4,}", " ".join(row).casefold())}
            out += difflib.get_close_matches(w, known, n=3, cutoff=CLOSE)
        else:
            out.append(w)
    return out


def search(db, query, today=None):
    """Ids of the entries that fit, the best first. Without words: the newest first."""
    words, first, last = wanted(query, today or date.today())
    when, days = "", []
    if first:
        when, days = " and substr(time, 1, 10) between ? and ?", [first.isoformat(), last.isoformat()]
    if not words:
        if query.strip() and not first:  # only signs or asking words
            return []
        return [i for i, in db.execute(f"select id from entries where 1{when} order by id desc", days)]
    words = mended(db, words)
    if not words:
        return []
    # Each word stands in quotes, so nothing in it can be a command to FTS5. "or", because people seldom remember the exact words; bm25 puts entries with more and rarer words first
    match = " OR ".join(f'"{w}"' for w in words)
    return [i for i, in db.execute(f"select entries.id from entries_index join entries on entries.id = entries_index.rowid where entries_index match ?{when} order by bm25(entries_index, {WEIGHTS}), entries.id desc", [match, *days])]
