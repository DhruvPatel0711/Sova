"""Carries out a plan. The model wrote the steps; everything here is plain Python.

A plan is one or more parts. Each part finds files, may read facts from them and keep only some, and ends in changes or in a list.
All parts are only read first, and give one exact list of changes for the user to approve. Nothing here changes a file.
"""
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import cache
from pathlib import Path

from . import documents
from .documents import IMAGES, SUPPORTED, TEXTS, FieldSpec, Found
from .planner import MONTHS, NUMBERS, _key
from .safety import ToolError, clean_name, plain
from .tasks import REPORTS, free_name

READ_MAX = 500  # files whose text is looked through for a word. With more, only names count, and the user is told
KIND_NAMES = {".pdf": "PDF", ".docx": "Word", ".doc": "Word", ".xlsx": "Excel", ".xls": "Excel", ".csv": "Excel", ".pptx": "PowerPoint", ".ppt": "PowerPoint",
              ".txt": "Text", ".md": "Text"} | {e: "Pictures" for e in IMAGES | {".gif", ".heic", ".webp", ".bmp"}}
DAY = timedelta(days=1)


# --- times -----------------------------------------------------------------

def _month(year, month):
    first = date(year + (month - 1) // 12, (month - 1) % 12 + 1, 1)
    return first, (first + 31 * DAY).replace(day=1) - DAY


def _one(text, today):
    """(first day, last day) of one time such as "december", "last week" or "3 may 2026", or None."""
    t = re.sub(r"^(?:(?:in|on|the|of|dated|during|month|year|week) )+", "", text.strip(" .,")).removesuffix("'s").removesuffix("’s")
    monday = today - today.weekday() * DAY
    short = lambda m: next((n for n, full in enumerate(MONTHS, 1) if full.startswith(m) and len(m) >= 3), None)
    week = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    if t in ("today", "now", "yesterday", "tomorrow"):
        day = today + {"yesterday": -1, "tomorrow": 1}.get(t, 0) * DAY
        return day, day
    if m := re.fullmatch(r"(this|last|past|previous|next) (week|month|year)", t):
        step = {"this": 0, "next": 1}.get(m[1], -1)
        if m[2] == "week":
            return monday + 7 * step * DAY, monday + (7 * step + 6) * DAY
        return _month(today.year, today.month + step) if m[2] == "month" else (date(today.year + step, 1, 1), date(today.year + step, 12, 31))
    if m := re.fullmatch(r"(?:last|past|previous) (\w+) (day|week|month|year)s?", t):
        n = NUMBERS.get(m[1], m[1])
        if n.isdigit() and 0 < int(n) < 1000:
            n = int(n)
            if m[2] in ("day", "week"):
                return today - n * (1 if m[2] == "day" else 7) * DAY, today
            first, end = _month(today.year, today.month - n * (12 if m[2] == "year" else 1))
            return min(first + (today.day - 1) * DAY, end), today
    if (m := re.fullmatch(r"(\w+) (day|week|month|year)s?(?: ago| old)?", t)) and (n := {"a": "1", "an": "1"}.get(m[1], NUMBERS.get(m[1], m[1]))).isdigit() and 0 < int(n) < 1000:
        day = _one(f"last {n} {m[2]}s", today)[0]  # one day, that long ago
        return day, day
    if re.fullmatch(r"(19|20)\d\d", t):
        return date(int(t), 1, 1), date(int(t), 12, 31)
    if (m := re.fullmatch(r"(\d{4})-(\d\d?)", t)) and 1 <= int(m[2]) <= 12:
        return _month(int(m[1]), int(m[2]))
    if (m := re.fullmatch(r"(?:(last|this|next) )?([a-z]{3,9})\.?(?: (?:of )?(\d{4}))?", t)) and (n := short(m[2])):
        year = int(m[3]) if m[3] else today.year - (n > today.month)  # the latest one that has started
        return _month(year + (m[1] == "next" or m[1] == "this" and n > today.month and not m[3]) - (m[1] == "last" and n == today.month), n)
    for pattern in (r"(?P<d>\d{1,2})(?:st|nd|rd|th)?(?: of)? (?P<m>[a-z]{3,9})", r"(?P<m>[a-z]{3,9}) (?P<d>\d{1,2})(?:st|nd|rd|th)?"):
        if (m := re.fullmatch(pattern, t)) and (n := short(m["m"])):
            try:
                day = date(today.year, n, int(m["d"]))
                day = day if day <= today else day.replace(year=today.year - 1)
            except ValueError:
                return None
            return day, day
    if t.removeprefix("last ") in week:
        back = (today.weekday() - week.index(t.removeprefix("last "))) % 7
        day = today - (back or 7 * t.startswith("last ")) * DAY
        return day, day
    found = documents.parse_date(re.sub(r"(?<=\d) of ", " ", t))
    return (found[0], found[0]) if len(found) == 1 else None


def period(text, today):
    """(first day, last day) of the time the user said. Either may be None. Raises ToolError when it is not clear."""
    t = " ".join(str(text).casefold().split())
    unclear = ToolError(f"SOVA does not know which time is meant by “{plain(text)}”. Say it another way, for example “from 1 May 2026 to 31 May 2026”")
    if m := re.fullmatch(r"(?:between|from) (.+?) (?:and|to|until|till) (.+)|(.+?) (?:to|until|till) (.+)", t):
        a, b = _one(m[1] or m[3], today), _one(m[2] or m[4], today)
        if not a or not b:
            raise unclear
        if a[0] > b[1]:  # "november to february": the first was in the year before
            a = _month(a[0].year - 1, a[0].month)[0] + (a[0].day - 1) * DAY, None
        if a[0] > b[1]:
            raise unclear
        return a[0], b[1]
    if m := re.fullmatch(r"(?:(?:in|within|during|for|over) )?(?:the )?((?:last|past) .+)", t):
        t = m[1]
    if m := re.fullmatch(r"(?:not )?(?:touched |used |opened |changed )?(?:for |in |since )?(?:more than|over) (.+)", t):
        t = "older than " + m[1]
    m = re.fullmatch(r"(?:(since|after|from|later than|before|until|till|by|up to|earlier than|older than|newer than) )?(.+)", t)
    if not m or not (span := _one(m[2], today)):
        raise unclear
    word = m[1]
    if word == "since":
        return span[0], None
    if word in ("after", "later than", "newer than"):
        return span[1] + DAY, None
    if word in ("before", "earlier than", "older than"):
        return None, span[0] - DAY
    if word in ("until", "till", "by", "up to"):
        return None, span[1]
    return span  # "from december" means in december


# --- facts -----------------------------------------------------------------

def _singular(word):
    word = word.casefold()
    return word[:-3] + "y" if word.endswith("ies") and len(word) > 4 else word[:-1] if word.endswith("s") and not word.endswith("ss") and len(word) > 3 else word


@cache
def _common():
    return tomllib.loads((Path(__file__).parent / "labels.toml").read_text(encoding="utf-8"))["fact"]


def specs_for(name, kind, it):
    """[first choice, second choice] of what to look for. Words for common facts come from labels.toml. Any other fact is looked for by its own name, then by the last word of it."""
    fill = lambda words: [w.replace("{it}", it) for w in words if it or "{it}" not in w]
    key = "".join(_key(_singular(w)) for w in name.split())
    keys = {_key(name), key, key.removesuffix("name")}
    for fact in _common():
        if keys & {_key(n) for n in fill(fact["names"])}:
            return [FieldSpec(name=name, type=fact["type"], labels=list(dict.fromkeys([name, *fill(part)]))) for part in (fact["labels"], fact.get("also")) if part]
    return [FieldSpec(name=name, type=kind, labels=[name]), FieldSpec(name=name, type=kind, labels=[name.split()[-1]])]


@dataclass
class File:
    path: Path
    size: int
    modified: object
    root: Path  # the folder that was looked in
    document: object = None
    facts: dict = field(default_factory=dict)  # by _key(name)


ITSELF = {"type": "kind", "kind": "kind", "filetype": "kind", "format": "kind", "typeoffile": "kind", "kindoffile": "kind", "name": "stem", "oldname": "stem", "filename": "stem",
          "originalname": "stem", "currentname": "stem", "size": "size", "filesize": "size", "changed": "changed", "modified": "changed", "datechanged": "changed", "datemodified": "changed",
          "taken": "taken", "datetaken": "taken", "takendate": "taken", "date": "date", "month": "month", "year": "year"}  # facts a file has without being read


# --- one part of a plan ----------------------------------------------------

class Part:
    """What one part of a plan asks for."""

    def __init__(self, find):
        self.find, self.keeps, self.asked, self.move, self.rename, self.sheet = find, [], [], None, None, None

    def add(self, step):
        do = step["do"]
        if do == "keep_only":
            self.keeps.append(step)
        elif do == "read_facts":
            self.asked += step["facts"]
        else:
            setattr(self, {"move_files": "move", "rename_files": "rename", "make_spreadsheet": "sheet"}[do], step)

    @property
    def changes(self):
        return bool(self.move or self.rename or self.sheet)

    def prepare(self):
        """Sort every fact the part needs into those the file has by itself and those printed in the document."""
        self.it = " ".join(_singular(w) for w in self.find["words"].split())  # what the user calls one of these files: "invoice"
        asked = {_key(f["name"]): (f["name"], f["type"]) for f in self.asked}
        kind = lambda test: "money" if "amount" in test else "date" if "date" in test else "text"
        names = asked | {_key(k["fact"]): asked.get(_key(k["fact"]), (k["fact"], kind(k["test"]))) for k in self.keeps}
        if self.move and self.move["folder_per"]:
            names.setdefault(_key(self.move["folder_per"]), (self.move["folder_per"], "text"))
        for name in [self.sheet["sort_by"], *self.sheet["columns"]] if self.sheet else []:
            if name:
                names.setdefault(_key(name), (name, "text"))
        for name in self.rename["parts"] if self.rename else []:
            if _key(name) in ITSELF:  # anything else that is not in `asked` is a word to write as it is
                names.setdefault(_key(name), (name, "text"))
        # A paper has its date printed in it. A photo, or a file of any sort, only has its own.
        paper = any(k not in ITSELF for k in names) or self.it and not set(self.find["endings"]) & IMAGES
        self.own = {k: v[0] for k, v in names.items() if k in ITSELF and not (paper and k in ("date", "month", "year") or k == "name" and k in asked)}
        self.printed = {k: v for k, v in names.items() if k not in self.own}
        self.from_date = {}  # a month or year that is worked out from the date in the document
        for k in {"month", "year"} & set(self.printed):
            dates = [n for n, v in self.printed.items() if v[1] == "date" and n not in ("month", "year")]
            if dates or k not in asked:
                del self.printed[k]
                self.from_date[k] = dates[0] if dates else "date"
                self.printed.setdefault(self.from_date[k], ("date", "date"))
        self.specs = {k: specs_for(*v, self.it) for k, v in self.printed.items()}
        self.needed = {_key(k["fact"]) for k in self.keeps}  # these must have a value, the others may stay empty
        if self.move:
            self.needed.add(_key(self.move["folder_per"]))
        if self.rename:
            self.needed |= {_key(p) for p in self.rename["parts"]}
        self.needed = {self.from_date.get(k, k) for k in self.needed} & set(self.printed)
        return self

    def columns(self):
        chosen = self.sheet["columns"] if self.sheet and self.sheet["columns"] else [f["name"] for f in self.asked]
        return list(dict.fromkeys(chosen)) or [k["fact"] for k in self.keeps]


def parts_of(steps):
    out = []
    for step in steps:
        if step["do"] == "find_files":
            out.append(Part(step))
        else:
            out[-1].add(step)
    return [part.prepare() for part in out]


def describes(words, document):
    """Is a document what the words say? All of them are in it, and one is in a short line, such as a heading or a label."""
    has = lambda text, w: re.search(rf"\b{re.escape(_singular(w))}(?:s|es)?\b", text, re.I)
    words = words.split()
    lines = document.text.splitlines()
    return bool(words) and all(has(document.text, w) for w in words) and any(has(line, w) for line in lines if len(line.split()) <= 6 for w in words)


def named(words, path, root):
    """Do the file's name, or the folders it is in below `root`, hold every word?"""
    text = _key(str(path.relative_to(root).with_suffix("")))
    return bool(words.split()) and all(_key(_singular(w)) in text for w in words.split())


def amount_in(text):
    m = re.search(r"\d[\d.,' ]*", text)
    money = documents.parse_money(m[0].strip(" .,")) if m else None
    if not money:
        raise ToolError(f"SOVA does not know which amount is meant by “{plain(text)}”")
    return Decimal(money[0]) if not money[2] or "," not in m[0] else Decimal(re.sub(r"\D", "", m[0]))  # 1,000 is a thousand here


def describe(steps, today):
    """A plan in plain words, one line for each step."""
    out = []
    for s in steps:
        do = s["do"]
        if do == "find_files":
            what = " ".join(filter(None, (s["order"] if s["order"] != "name" else "", str(s["take"] or ""), s["words"], ", ".join(s["endings"]), "files")))
            out.append(f"Find {what}" + (f" in {s['folder']}" if s["folder"] else "") + (f", changed {s['changed']}" if s["changed"] else ""))
        elif do == "keep_only":
            out.append(f"Keep those with {_test(s, today)}")
        elif do == "read_facts":
            out.append("Read " + ", ".join(f["name"] for f in s["facts"]))
        elif do == "move_files":
            out.append("Move them" + (f" to {s['to_folder']}" if s["to_folder"] else "") + (f", one folder for each {s['folder_per']}" if s["folder_per"] else ""))
        elif do == "rename_files":
            out.append("Rename them to " + " + ".join(s["parts"]))
        else:
            out.append("Make a spreadsheet" + (f" called {s['name']}" if s["name"] else ""))
    return out


def spreadsheet_name(part, today):
    """A name for a spreadsheet the user did not name: what it lists, and the month if there is one."""
    first = clean_name(part.find["words"]) or (KIND_NAMES.get(part.find["endings"][0], part.find["endings"][0][1:].upper()) if part.find["endings"] else "files")
    for k in part.keeps:
        if k["test"] == "date_in":
            start, end = period(k["value"], today)
            if start and end and start.day == 1 and _month(start.year, start.month) == (start, end):
                return f"{first.capitalize()} {start.isoformat()[:7]}"
    return first.capitalize()


def _test(keep, today):
    """A test in words. It shows what a time was taken to mean."""
    if keep["test"].startswith("date"):
        say = lambda d: f"{d.day} {d:%B %Y}"
        start, end = _range(keep, today)
        return f"{keep['fact']} " + (f"from {say(start)} to {say(end)}" if start and end else f"from {say(start)}" if start else f"until {say(end)}")
    return f"{keep['fact']} {dict(text_has='with', amount_over='over', amount_under='under')[keep['test']]} {keep['value']}"


# --- carrying it out -------------------------------------------------------

@dataclass
class Outcome:
    actions: list = field(default_factory=list)
    tables: list = field(default_factory=list)  # for parts that change nothing: [(title, header, rows)]
    left: list = field(default_factory=list)  # [(path, why)]
    text: list = field(default_factory=list)  # what was looked at and kept


def work_out(steps, today, desk):
    """Do all the reading and return the exact changes. `desk` finds, reads and asks: see Assistant."""
    out, moves, sheets, taken = Outcome(), {}, [], {}
    for part in parts_of(steps):
        for k in part.keeps:  # an unclear time or amount is better found out before the reading
            _range(k, today) if k["test"].startswith("date") else amount_in(k["value"]) if k["test"].startswith("amount") else None
        files, looked = _find(part, today, desk, out)
        files = _read(part, files, today, desk, out)
        why = " and ".join(_test(k, today) for k in part.keeps)
        out.text.append(f"Looked at {looked} file{'s' * (looked != 1)}, kept {len(files)}" + (f": {why}" if why else "") + ".")
        if not files:
            continue
        if part.rename and len(files) > 1 and not any(_key(p) in part.own or _key(p) in part.printed or _key(p) in part.from_date or _key(p) == "number" for p in part.rename["parts"]):
            only = desk.choose("Which file?", [f.path for f in files])  # one new name can only be meant for one file
            files = [f for f in files if f.path == only]
        if part.move or part.rename:
            files = _places(part, files, moves, taken, desk, out)
        if part.sheet:
            sheets.append(_sheet(part, files, moves, taken, today, desk))
        elif not part.changes:
            columns = part.columns()
            rows = [[f.path.name, *(_shown(f, part, c) for c in columns)] for f in files]
            out.tables.append((f"Found {len(files)} file{'s' * (len(files) != 1)}", ["File", *(c.capitalize() for c in columns)], rows))
    out.actions = [("move_file", {"source": str(a), "destination": str(b)}) for a, b in moves.items()] + sheets
    return out


def _range(keep, today):
    word = {"date_after": "after ", "date_before": "before "}.get(keep["test"], "")
    value = keep["value"]
    return period(value if re.match(r"(after|before|since|until|till|between|from)\b", value.casefold()) else word + value, today)


def _find(part, today, desk, out):
    find, files = part.find, {}
    after, before = period(find["changed"], today) if find["changed"] else (None, None)
    aside = "" if _key(REPORTS) in _key(find["folder"]) else REPORTS.casefold()
    for place in desk.places(find["folder"]):
        for f in desk.search(place, after, before):
            path = Path(f["path"])
            if aside not in [p.casefold() for p in path.relative_to(place).parts[:-1]] and (not find["endings"] or path.suffix.lower() in find["endings"]):
                files.setdefault(path, File(path, f["size"], f["modified"], place))
    files, looked = list(files.values()), len(files)
    if part.it:
        hits = [f for f in files if named(part.it, f.path, f.root)]
        if find["look"] == "all" or find["look"] == "first" and not hits:
            others = [f for f in files if f not in hits and f.path.suffix.lower() in SUPPORTED | TEXTS]
            if len(others) > READ_MAX:
                out.text.append(f"Only file names were checked, because there are {len(others)} files.")
            else:
                for n, f in enumerate(others, 1):
                    desk.progress(f"Looking through {n} of {len(others)}")
                    try:
                        f.document = desk.read(f.path)
                    except ToolError as e:
                        out.left.append((f.path, str(e)))
                        continue
                    if describes(part.it, f.document):
                        hits.append(f)
        files = hits
    order = {"largest": lambda f: -f.size, "smallest": lambda f: f.size, "newest": lambda f: -f.modified.timestamp(), "oldest": lambda f: f.modified.timestamp()}
    files.sort(key=order.get(find["order"], lambda f: str(f.path).casefold()))
    return files[:find["take"] or None], looked


def _extract(part, document):
    others = [w.replace("{it}", part.it).strip() for fact in _common() for w in fact["labels"]]
    found = {k: f for k, f in zip(part.specs, documents.extract(document, [s[0] for s in part.specs.values()], others))}
    for k, tries in part.specs.items():
        if found[k].review == "not found" and len(tries) > 1:
            [found[k]] = documents.extract(document, [tries[1]], others)
    return found


def _read(part, files, today, desk, out):
    """Fill in the facts, drop the files that do not pass, and have the user check what is doubtful."""
    kept = []
    for n, f in enumerate(files, 1):
        for k, name in part.own.items():
            f.facts[k] = _itself(f, ITSELF[k], name, desk)
        if part.specs:
            desk.progress(f"Reading {n} of {len(files)}")
            try:
                f.document = f.document or desk.read(f.path)
            except ToolError as e:
                out.left.append((f.path, str(e)))
                continue
            f.facts |= _extract(part, f.document)
            if all(f.facts[k].review == "not found" for k in part.specs):
                out.left.append((f.path, "none of the facts were found"))
                continue
        if not any(_fails(f, k, today, sure=True) for k in part.keeps):
            kept.append(f)
    doubtful = [f for f in kept if any(f.facts[k].review for k in (part.specs if part.changes else part.needed & {_key(x["fact"]) for x in part.keeps}))]
    for n, f in enumerate(doubtful, 1):
        checked = desk.check(f, {k: f.facts[k] for k in part.specs}, {k: s[0].type for k, s in part.specs.items()}, part.needed, n, len(doubtful))
        if checked is None:
            out.left.append((f.path, "left out when checking"))
            kept.remove(f)
        else:
            f.facts |= checked
    for f in kept:
        for k, source in part.from_date.items():
            day = f.facts[source].value
            f.facts[k] = Found(k, day and (day[:7] if k == "month" else day[:4]))
    return [f for f in kept if not any(_fails(f, k, today) for k in part.keeps)]


def _fails(f, keep, today, sure=False):
    """Does the file fail this test? With `sure`, a doubtful fact does not count yet."""
    found = f.facts.get(_key(keep["fact"]))
    if found is None or found.value is None or sure and found.review:
        return not sure
    if keep["test"].startswith("text"):
        return _key(keep["value"]) not in _key(found.value)  # "Contoso" also means "Contoso Ltd"
    try:
        if keep["test"].startswith("amount"):
            amount, limit = Decimal(found.value), amount_in(keep["value"])
            return amount <= limit if keep["test"] == "amount_over" else amount >= limit
        day, (start, end) = date.fromisoformat(found.value), _range(keep, today)
    except (ArithmeticError, ValueError):
        return True
    return bool(start and day < start or end and day > end)


def _itself(f, what, name, desk):
    """A fact the file has without being read."""
    if what == "kind":
        return Found(name, KIND_NAMES.get(f.path.suffix.lower(), f.path.suffix[1:].upper() or "Other"))
    if what in ("stem", "size"):
        return Found(name, f.path.stem if what == "stem" else str(f.size))
    day = f.modified.astimezone().date().isoformat()
    if what != "changed" and f.path.suffix.lower() in IMAGES:
        taken = desk.read(f.path, text=False).taken
        if taken is None and what == "taken":
            return Found(name)
        day = taken[:10] if taken else day
    return Found(name, day[:7] if what == "month" else day[:4] if what == "year" else day)


def _places(part, files, moves, taken, desk, out):
    """Work out where each file goes. Moving and renaming one file is a single change."""
    done, base, inside = [], {}, {}
    for n, f in enumerate(files, 1):
        now = moves.get(f.path, f.path)
        folder, name = now.parent, now.name
        if part.rename:
            words = []
            for p in part.rename["parts"]:
                key = _key(p)
                words.append(str(n) if key == "number" and key not in f.facts else _name(f.facts[key]) if key in f.facts else clean_name(p))
            stem = clean_name(" ".join(words)) if all(words) else None
            if stem is None:
                out.left.append((f.path, "a part of the new name is missing"))
                continue
            name = stem + f.path.suffix
        if part.move:
            if f.root not in base:
                base[f.root] = desk.target(part.move["to_folder"], f.root) if part.move["to_folder"] else f.root
            folder = base[f.root]
            if part.move["folder_per"]:
                sub = _name(f.facts[_key(part.move["folder_per"])])
                if sub is None or sub.casefold() == REPORTS.casefold():
                    out.left.append((f.path, f"its {part.move['folder_per']} cannot be used as a folder name"))
                    continue
                folder = folder / inside.setdefault((folder, sub.casefold()), sub)  # Acme and ACME are one folder in Windows
        done.append(f)
        if folder == now.parent and re.fullmatch(re.escape(Path(name).stem) + r"( \(\d+\))?", now.stem, re.I):
            continue  # already there, perhaps with the number it got when the name was taken
        moves[f.path] = free_name(folder, name, _used(folder, taken))
    return done


def _name(found):
    return clean_name(found.value) if found.value else None


def _used(folder, taken):
    if folder not in taken:
        taken[folder] = {str(p).casefold() for p in folder.iterdir()} if folder.is_dir() else set()
    return taken[folder]


def _cell(found):
    """A fact as a spreadsheet cell with its real type."""
    if found.value is None:
        return None
    if re.fullmatch(r"\d{4}-\d\d-\d\d", found.value):
        return date.fromisoformat(found.value)
    return Decimal(found.value) if re.fullmatch(r"-?\d+\.\d\d", found.value) else found.value


def _shown(f, part, name):
    """A fact in a list on screen, with a mark when it is doubtful."""
    found = f.facts[_key(name)]
    text = " ".join(filter(None, (found.currency, found.value)))
    return plain(text or "Not found") + (" (check this)" if text and found.review else "")


def _sheet(part, files, moves, taken, today, desk):
    sheet, columns = part.sheet, part.columns()
    by = _key(sheet["sort_by"] or part.move and part.move["folder_per"] or "")
    order = lambda f: (lambda c: (c is None, str(type(c)), c.casefold() if isinstance(c, str) else c or 0))(_cell(f.facts[by]))
    rows = sorted(files, key=order) if by in part.printed or by in part.own or by in part.from_date else files
    head, table = ["file"], [[moves.get(f.path, f.path).name] for f in rows]
    for c in columns:
        facts = [f.facts[_key(c)] for f in rows]
        head.append(c)
        for line, found in zip(table, facts):
            line.append(_cell(found))
        if any(f.currency for f in facts):
            head.append(f"{c} currency")
            for line, found in zip(table, facts):
                line.append(found.currency)
    folder = desk.target(sheet["folder"], files[0].root) if sheet["folder"] else desk.home([f.root for f in files]) / REPORTS
    stem = clean_name(re.sub(r"\.xlsx$", "", sheet["name"], flags=re.I)) or spreadsheet_name(part, today)
    path = free_name(folder, stem + ".xlsx", _used(folder, taken))
    return "write_spreadsheet", {"path": str(path), "rows": [head, *table], "replace": False}
