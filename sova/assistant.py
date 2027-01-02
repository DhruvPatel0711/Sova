"""One request from start to finish: the model picks a tool or writes a plan, Python finds the real files, the user approves on screen.

Everything runs on one worker thread. Other threads only leave messages for it: `say` (typed or spoken words),
`stop`, and `answer` (a click or key press on the card that is open). Words can never become an answer.
"""
import difflib
import queue
import re
import secrets
import threading
import time
from contextlib import suppress
from datetime import date, datetime, timedelta
from pathlib import Path

from . import acting, apps, loop, steps as _steps, tasks
from .browser import HELP, fitting, host, search_address
from .documents import IMAGES, FieldSpec, Found, load_libraries, parse
from .labels import find, key, outward
from .planner import CHANGES, GROUPS, NoModel, QUOTED, SHAPES, _key, hide, in_app, move_file, open_app, put_back, read_document, search_files, search_web, unmarked, use_files, web_page
from .real_window import table
from .safety import NotVerified, Refused, ToolError, Unknown, clean_name, plain
from .tools import TOOLS, Risk, in_bin, runs

SPOKEN = {"text": "txt", "docs": "docx", "doc": "docx", "jpeg": "jpg", "excel": "xlsx"}  # how speech writes file endings
ENDINGS = {e for group in GROUPS.values() for e in group}
SORTS = set("pdf word excel spreadsheet sheet powerpoint presentation slides image photo picture scan text".split())
STOP = {"stop", "cancel", "never mind", "nevermind", "stop it", "stop that"}
UNDO = re.compile(r"\s*(please |can you |could you )?(undo\b.*|(put|move) (it|them|that|those|everything|all of them) back( please)?\W*)", re.I)
CAN = ("Nothing was changed. The request is kept, so that it can become a test for a later version: “sova missed” lists them. With files SOVA can find, open, read, move, copy, rename, zip and delete them, get facts out of them, and make spreadsheets and notes. "
       "It can also open apps and folders, press and type in the apps you allowed, use web pages, and set the volume. It cannot email or print.")
UNDOABLE = {"move_file", "delete_file"}
ADDRESS = re.compile(r"(?<![\w@./\\-])(?:https?://)?(?:[a-z0-9][\w-]*\.)+[a-z]{2,24}(?::\d{1,5})?(?:/[^\s<>\"',;]*[^\s<>\"',;.:!?)])?(?![\w@])", re.I)  # the shape of a web address, no words
OPEN_AT_ONCE = 5
SECRET = "SOVA never fills in passwords, codes or card numbers. "
LOCKED = "Left alone: it is open in another app. Try again later"
SHOWN = 200  # rows sent to the card
TEXT = 6000  # characters of a document sent to the card
MANY = 1000  # with more names than this on disk, misheard names are not corrected: ordinary words start to look like names (3 in 100 requests at 3000 names)
NAMED = 50  # names of files kept for one entry of the history
QUICK = 0.5  # seconds. If listing the names took longer, the list made at the start is kept


class Stopped(Exception):
    pass


def is_stop(text, spoken=False):
    """Speech sometimes hears "cancer" for "cancel". One word alone that is that close is no request, so it stops too."""
    said = " ".join(re.sub(r"[^\w ]", " ", text.casefold()).split())
    return said in STOP or spoken and " " not in said and difflib.SequenceMatcher(None, said, "cancel").ratio() > 0.8


def _plural(n, word, many=None):
    return f"{n} {word if n == 1 else many or word + 's'}"


def _split(name, there=()):
    """(name, ending) with endings such as '.text' or ' dot docx' put right. The ending is '' if none was said. `there` are more endings to know."""
    name = re.sub(r"(\s+dot\s+|\.\s+)(\w+)$", r".\2", plain(name).strip(), flags=re.I)
    stem, dot, end = name.rpartition(".")
    end = "." + SPOKEN.get(end.casefold(), end.casefold())
    return (stem, end) if dot and stem and (end in ENDINGS or end in there) else (name, "")


def match(name, paths):
    """(paths that fit the name, True if it was only a similar name). The closest kind of match wins."""
    stem, end = _split(name, {p.suffix.lower() for p in paths})
    want = _key(stem)
    if not want:
        return [], False
    if end:
        paths = [p for p in paths if p.suffix.lower() == end] or paths
    same = [p for p in paths if _key(p.stem) == want]
    words = [_key(w) for w in re.findall(r"\w+", stem) if w.casefold() not in ("the", "my", "a", "file", "document")]
    part = same or [p for p in paths if words and all(w in _key(p.stem) for w in words)]
    if part:
        return part, False
    rest = [w for w in words if w not in SORTS]  # "the garden presentation" is garden.pptx, but only the user can say so
    part = [p for p in paths if rest and rest != words and all(w in _key(p.stem) for w in rest)]
    if part:
        return part, True
    close = {_key(p.stem) for p in paths}
    close = difflib.get_close_matches(want, close, n=5, cutoff=0.75)
    return [p for p in paths if _key(p.stem) in close], True


def _cell(text):
    return (float(text) if "." in text else int(text)) if re.fullmatch(r"-?(0|[1-9]\d{0,14})(\.\d{1,6})?", text) else text


COMMAND = set("about called change create document excel files find folder image largest letter newest open photo picture please print rename search sheet show slides spreadsheet table there these which write yesterday"
              " month named start column amount total today monday tuesday wednesday thursday friday saturday sunday january february march april august september october november december".split())


def _sounds_like(heard, name):
    """Both are lists of words. Strict on purpose: a wrong correction is worse than none."""
    alike = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()
    if any(a != b and (a[0].isdigit() or b[0].isdigit() or alike(a, b) < 0.7) for a, b in zip(heard, name)):
        return False
    if len(name) == 1:
        return heard[0][0] == name[0][0] and min(len(heard[0]), len(name[0])) >= 5 and alike(heard[0], name[0]) >= 0.8
    return alike("".join(heard), "".join(name)) >= 0.88


def mend(text, names, folders=()):
    """Speech gets names slightly wrong ("electricity pill"). Put back a name that exists when what was heard is very close to only one.
    A word that is a name itself, or that only differs in a final s, stays as it was said."""
    split = lambda t: [_key(w) for w in re.findall(r"[^\W_]+", t)]
    known = {name: split(name) for name in names}
    whole = {"".join(k).rstrip("s") for k in known.values()} | {c.rstrip("s") for c in COMMAND}
    for size in (4, 3, 2, 1):
        group = {n: k for n, k in known.items() if len(k) == size}
        i = 0
        while i <= len(words := list(re.finditer(r"[^\W_]+", text))) - size:
            start, end = words[i].start(), words[i + size - 1].end()
            heard = split(text[start:end])
            if len(heard) == size and "".join(heard).rstrip("s") not in whole:
                close = [n for n, k in group.items() if _sounds_like(heard, k)]
                if len(close) == 1:
                    text = text[:start] + close[0] + text[end:]
            i += 1
    for name in folders:  # "search pictures for" means the folder, and speech does not know its capital letter
        text = re.sub(rf"\b((?:in|into|inside|to|from|under|search)(?: the| my)?) {re.escape(name)}\b", lambda m: f"{m[1]} {name}", text, flags=re.I)
    return text


class Assistant:
    def __init__(self, open_session, planner, show, point=lambda box, press=False, button=False: None, screen=None):
        """`open_session()` runs on the worker thread. `show(view)` draws a view, or hides everything when it is None.
        `point(box)` sends SOVA's cursor to a place on the screen and waits until it is there; `button` says that it will be pressed. It is only a drawing.
        `screen()` gives a picture of the screen as it is now."""
        self._open, self.planner, self._show, self._point, self._screen = open_session, planner, show, point, screen
        self._words, self._answers = queue.Queue(), queue.Queue()
        self.marked = ""  # the request with its pasted parts marked
        self._turn = self._mine = 0  # a new request or a stop raises _turn, and work for an older turn ends
        self._quiet, self._busy = False, False
        self._changing = False  # while files are being changed only "stop" is listened to
        self._leaving = False  # SOVA is closing: a task in progress stays saved
        self._undoing = self._can_undo = False  # is this request an undo, and did it move something that could be put back
        self._card = None  # id of the approval or choice that may be answered now
        self._thread = None
        self._asked = []  # the conversation so far, while a question from SOVA is open
        self._asked_entry = None  # and its entry in the history
        self.ended = lambda: None  # called after each request
        self.guide = None  # the online model for the loop in an app, once the user turned that on
        self.hands = threading.Lock()  # held during a request, so that nothing it needs is deleted meanwhile

    # --- called from other threads -------------------------------------------

    def start(self):
        self._thread = threading.Thread(target=self._run, name="assistant", daemon=True)
        self._thread.start()

    @property
    def deciding(self):
        return self._card is not None

    @property
    def changing(self):
        return self._changing

    def say(self, text, how="typed", heard=None):
        """Words from the user. While a decision is open, spoken words can only stop: they can never answer it."""
        if is_stop(text, how == "spoken"):
            return self.stop()
        if self.deciding and how == "spoken" or self._changing:
            return
        self._end(quiet=True)
        self._words.put((self._turn, text, how, heard))

    def put_back(self, entry):
        """The files of an earlier request, by its number in the history. Only a click in the SOVA window calls this."""
        if not self.hands.locked():
            self.stop()
            self._words.put((self._turn, entry, "back", None))

    def stop(self, hide=True):
        self._asked = []
        if hide and not self._busy:
            self._show(None)
        self._end(quiet=False)

    def interrupt(self):
        """The user is correcting the request, so end it without saying so."""
        if self._changing:
            return
        self._end(quiet=True)

    def _end(self, quiet):
        self._quiet = quiet
        self._turn += 1
        self.planner.cancel()
        if self.guide:
            self.guide.cancel()
        self._answers.put((None, None))

    def answer(self, card, value):
        """A click or key press on a card. Only the window calls this."""
        if card and card == self._card:
            self._answers.put((card, value))

    def quit(self):
        self._leaving = True
        self._end(quiet=True)
        self._words.put(None)

    def wait(self):
        """After quit(): until the file in hand is finished, so that another SOVA never works on the same task."""
        if self._thread:
            self._thread.join()

    # --- the worker thread ---------------------------------------------------

    def _run(self):
        self.session = self._open()
        for hands in filter(None, (self.session.desktop, self.session.web)):
            hands.point = self._point
        self.session.screen = self._screen
        self.roots = {}
        for root in self.session.folders.allowed:
            name = root.name or str(root)
            self.roots[name if name not in self.roots else f"{root.parent.name} {name}"] = root
        self.planner.folders = [plain(n) for n in self.roots]
        self._known, self._took = set(self.roots), 0
        threading.Thread(target=lambda: (load_libraries(), apps.installed()), daemon=True).start()  # so that the first document and the first "open" are quick
        with suppress(ToolError):  # a request will report it
            self._names()
        self.session.store.close_entries()
        for task in self.session.store.unfinished():
            self._handle(self._turn, task, "resumed", None)
        while (item := self._words.get()) is not None:
            if item[0] == self._turn:
                self._handle(*item)
            self._words.task_done()
        if self.session.web:
            self.session.web.close()  # on this thread, the only one that may use it
        self.session.store.close()

    def _handle(self, *item):
        with self.hands:
            self._work(*item)
        self.ended()

    def _work(self, turn, text, how, heard):
        self._mine, self._busy, self._times, self._did = turn, True, {"heard": heard}, {}
        self._undoing = self._can_undo = False
        self._whole = ""  # a paste in the request before this one does not count
        begin, outcome, self._task = time.perf_counter(), "failed", None
        store, self._ended, self._used = self.session.store, "", []
        store.entry = None
        if how == "resumed":
            store.entry = store.entry_of(text[0])
        elif how == "back" or acting.keepable(" / ".join([*(m["content"] for m in self._asked), text])) and not (UNDO.fullmatch(text) and store.last_is_private()):  # an answer, or an undo, would repeat the secret of the request before it
            store.open_entry(self._asked_entry if self._asked else None)
        store.private = store.entry is None
        try:
            if how == "resumed":
                outcome = self._resume(*text)
            elif how == "back":
                self._text = self.marked = "Put files back"
                self._view(self._text)  # not kept as words: nobody said them, so nobody can ask them again
                outcome = self._undo(self._text, entry=text)
            else:
                self._text, self.marked = unmarked(text), text
                if how == "spoken":
                    text = mend(text, self._names(), self.roots)
                outcome = self._request(text)
        except Stopped:
            outcome = "stopped"
            if self._did.get("changed"):
                self._done(f"Stopped after {self._did['changed']} of {self._did['changes']}")
            elif not self._quiet:
                self._done("Stopped")
        except Refused as e:
            outcome = "refused"
            self._problem("SOVA is not allowed to do that", e)
        except ToolError as e:
            self._problem("That did not work", e)
        except Exception as e:  # a bug must not leave the pill hanging
            outcome = f"error {type(e).__name__}"
            self._problem("Something went wrong inside SOVA", "Nothing more was done. Please try again.")
        finally:
            self._card, self._busy, self._changing = None, False, False
            self._point(None)
            put_off = how == "resumed" and outcome == "stopped" and not self._did.get("continued")  # neither Continue nor Leave it
            if self._task is not None and not self._leaving and not put_off:
                self.session.store.forget(self._task)  # only a crash, closing SOVA, or putting it off leaves a task behind
            if store.entry is not None:
                if self._did.get("tool") == "search_history":
                    store.delete_entry(store.entry, clean=False)  # it holds no words. A question about the history would be the best answer to itself next time
                    store.entry = None
                else:
                    more = self._used_names()
                    store.write_entry(outcome="put off" if put_off or self._leaving and self._task is not None else outcome, did=self._ended, **({"names": more} if more else {}))
                self._asked_entry = store.entry
            self._times["total"] = time.perf_counter() - begin
            self.session.store.measure({"how": how, "outcome": outcome, **self._did, "seconds": {k: round(v, 2) for k, v in self._times.items() if v is not None}, "memory": self.planner.memory()})
            store.entry, store.private = None, False
            store.tidy()

    # --- the history -----------------------------------------------------------

    def _keep(self, text):
        """These words may stand in the history. Not called for what is typed in an app or a form."""
        if acting.keepable(text):
            self.session.store.write_entry(said=" ".join(plain(QUOTED.sub(" ", text)).split())[:2000])

    def _use(self, tool, a):
        """Remember which file, app or site was used. Never what was in it."""
        if tool == "move_file":
            self._used.append((True, f"{self._short(a['source'])} → {self._short(a['destination'])}"))
        elif tool == "delete_file":
            self._used.append((True, f"{self._short(a['source'])} → Recycle Bin"))
        elif "path" in a:
            self._used.append((TOOLS[tool].risk not in (Risk.READ, Risk.OPEN), self._short(a["path"])))
        elif tool in ("open_app", "press_button", "type_text"):
            self._used.append((True, plain(a["title"])))
        elif "address" in a:
            self._used.append((True, host(a["address"])))

    def _used_names(self):
        """What was changed, or if nothing was, what was read. One name a line."""
        names = list(dict.fromkeys([n for changed, n in self._used if changed] or [n for _, n in self._used]))
        return "\n".join(names[:NAMED] + [f"and {len(names) - NAMED} more"] * (len(names) > NAMED))

    def _recall(self, query):
        self._did["tool"] = "search_history"
        self._view("Looking in the history")
        count, found = self._call("search_history", query=query, limit=5)
        rows = [{"name": e["said"] or e["did"], "note": ". ".join(filter(None, (_moment(e["time"]), e["did"] if e["said"] else "", ", ".join(e["names"][:3]))))} for e in found]
        return self._result({"title": "From the history" if found else "Nothing in the history fits", "rows": [{k: plain(v) for k, v in r.items()} for r in rows],
                             "text": "These fit best. The SOVA window shows all, and you can delete them there." if found else "SOVA leaves out requests about passwords, codes and card numbers, and never keeps what it typed."})

    def _check(self):
        if self._turn != self._mine:
            raise Stopped

    def _view(self, line, **more):
        self._check()
        self._show({"line": plain(line), "mark": "thinking", "stop": True} | more)

    def _done(self, line):
        self._ended = plain(line)
        self._show({"line": plain(line), "mark": "idle", "gone": True, "undo": self._can_undo})

    def _problem(self, title, why):
        self._ended = plain(title)
        self._show({"line": plain(self._text), "mark": "error", "edit": True, "ask": {"id": "", "title": title, "text": plain(why)}})

    def _wait(self, ask, mark="idle"):
        """Open a card and wait for a click on it. Returns None if the user said no."""
        while not self._answers.empty():
            self._answers.get_nowait()
        card = secrets.token_hex(8)
        self._card = card
        try:
            self._view(self._text, mark=mark, edit=self._did.get("tool") != "resume", ask={"id": card, **ask})
            while True:
                came, value = self._answers.get()
                self._check()
                if came == card:
                    return value
        finally:
            self._card = None

    def _result(self, ask, say=None):
        """`say` is spoken in place of the title, if the user wants spoken replies."""
        self._check()
        self._ended = "SOVA asked a question" if "write" in ask else ask["title"]
        self._show({"line": plain(self._text), "mark": "idle", "edit": True, "undo": self._can_undo, "ask": {"id": "", **ask}, **({"say": say} if say else {})})
        return "done"

    def _call(self, tool, **args):
        self._check()
        begin = time.perf_counter()
        try:
            result = self.session.call(tool, **args)
            self._use(tool, args)
            return result
        finally:
            self._times["tools"] = self._times.get("tools", 0) + time.perf_counter() - begin

    def _request(self, text):
        self._text, self.marked = unmarked(text), text
        if QUOTED.search(text) and not QUOTED.sub("", text).strip() and not self._asked:  # only the user can say that a pasted order is their own
            if not self.session.full and self._wait({"title": "You pasted this. Should SOVA do it?", "rows": [{"name": plain(self._text)}], "yes": "Yes, do this", "no": "No"}) != "yes":
                return self._declined("Nothing was done")
            text = self.marked = self._text
        messages, self._asked = [*self._asked, {"role": "user", "content": text}], []
        self._view(self._text, edit=True)
        if UNDO.fullmatch(text):  # known by its words, so the model has no part in it
            self._keep(text)
            return self._undo(text)
        self._whole = " / ".join(m["content"] for m in messages if m["role"] == "user")  # an answer to a question belongs to the request before it
        self._said = hide(self._whole)
        known, web = apps.installed(), self.session.web
        self.planner.apps, self.planner.page = [known[i] for i in self.session.desktop.allowed if i in known], bool(web and web.open_now)
        begin = time.perf_counter()
        try:
            choice = self.planner.decide(messages)
        finally:
            self._check()
            self._times["choice"] = time.perf_counter() - begin
        self._did["tool"] = choice.tool
        words = " / ".join(m["content"] for m in messages if m["role"] == "user")
        if choice.tool not in ("in_app", "web_page", "past_requests") and (choice.tool not in ("cannot_do", "ask_user") or not acting.types(words)):  # what is typed in an app or a form is never kept
            self._keep(words)
        if choice.tool == "cannot_do":
            self._result({"title": "SOVA cannot do that yet", "text": CAN})
            return "cannot"
        if choice.tool == "ask_user":
            if len(messages) > 5:
                raise ToolError("SOVA still does not know what to do. Please say the whole request again")
            question = plain(choice.args["question"])[:200]
            self._asked = [*messages, {"role": "assistant", "content": question}]
            self._result({"title": question, "write": ""})
            return "asked"
        return getattr(self, "_" + choice.tool)(**choice.args)

    # --- finding what the user meant -----------------------------------------

    def _names(self):
        """Names of the files and folders SOVA may see. They only correct what was heard and never go to the model by themselves.
        Listed again for each spoken request, unless that is slow."""
        if self._took < QUICK:
            begin, names = time.perf_counter(), set(self.roots)
            for root in self.roots.values():
                for f in self.session.call("search_files", folder=str(root)):
                    path = Path(f["path"])
                    names |= {path.stem, *path.relative_to(root).parts[:-1]}
            self._known, self._took = names if len(names) <= MANY else set(self.roots), time.perf_counter() - begin
        return self._known

    def _short(self, path):
        """A path as the user knows it: from the allowed folder down."""
        path = Path(path)
        for name, root in self.roots.items():
            if path.is_relative_to(root):
                return plain(Path(name) / path.relative_to(root))
        return plain(path)

    def _choose(self, title, options, kind="", words=""):
        """Let the user pick one of a few paths on screen. With `kind`, the one picked last time for the same words comes first. It is still asked."""
        last = kind and self.session.store.picked(kind, _key(words))
        options = sorted(options, key=lambda p: str(p) != last)
        names = {self._short(p): p for p in options[:8]}
        notes = ["You picked the first one last time."] * (str(options[0]) == last) + [f"The first 8 of {len(options)}. Say more of the name to narrow it down."] * (len(options) > 8)
        said = self._wait({"title": title, "pick": list(names), **({"text": " ".join(notes)} if notes else {})})
        if said not in names:
            raise Stopped
        if kind:
            self.session.store.keep_pick(kind, _key(words), plain(words).strip(), str(names[said]))
        return names[said]

    def _folders(self, name):
        """Folders that fit what the user said. Nothing said means every allowed folder."""
        parts = [p for p in re.split(r"[\\/]", name) if p.strip()]
        if not parts:
            return list(self.roots.values())
        here = [r for n, r in self.roots.items() if _key(n) == _key(parts[0])]
        if here:
            parts = parts[1:]
        here = here or list(self.roots.values())
        for part in parts:
            want, found = _key(re.sub(r"\bfolder\b", "", part, flags=re.I)), []
            for root in here:
                inside = {p for f in self._call("search_files", folder=str(root)) for p in Path(f["path"]).parents if p.is_relative_to(root) and p != root}
                if clean_name(part) and (root / clean_name(part)).is_dir():  # an empty folder holds no files to find it by
                    inside.add(self.session.folders.check(root / clean_name(part)))
                found += [p for p in inside if _key(p.name) == want]
            here = sorted(dict.fromkeys(found), key=lambda p: (len(p.parts), str(p)))
        return here

    def _where(self, name):
        found = self._folders(name)
        if not found:
            raise ToolError(f"There is no folder called {plain(name)} in the folders SOVA may use")
        return found

    def _file(self, name, folder, endings=()):
        """The one file the user meant. Similar names and several matches are always asked about. `endings` only help to choose between several."""
        self._view(f"Looking for {name}", mark="thinking")
        files = {}
        for place in self._where(folder):
            files |= {f["path"]: Path(f["path"]) for f in self._call("search_files", folder=str(place))}
        found, similar = match(name, list(files.values()))
        found = [p for p in found if p.suffix.lower() in endings] or found
        if not found:
            raise ToolError(f"No file called {plain(name)} was found")
        if similar:
            return self._choose("No exact match. Did you mean one of these?", found, "file", name)
        return found[0] if len(found) == 1 else self._choose("Which file?", found, "file", name)

    # --- the tools -----------------------------------------------------------

    def _select(self, folder, endings, name, changed_from, changed_to, over_mb, under_mb, sort, take, wide=False):
        """(the files that fit, True if their names are only similar). `wide`: when no name fits, all files of that kind, and `self._wide` is set. Before a change the user is asked about that."""
        self._wide = False
        self._view("Looking through your files")
        when = {}
        if changed_from:
            when["modified_from"] = datetime.combine(date.fromisoformat(changed_from), datetime.min.time())
        if changed_to:
            when["modified_to"] = datetime.combine(date.fromisoformat(changed_to) + timedelta(days=1), datetime.min.time()) - timedelta(microseconds=1)
        files, similar = {}, False
        for place in self._where(folder):
            files |= {f["path"]: f for f in self._call("search_files", folder=str(place), **when)}
        files = [f for f in files.values() if (not over_mb or f["size"] > over_mb * 1e6) and (not under_mb or f["size"] < under_mb * 1e6)]
        kind = [f for f in files if not endings or Path(f["path"]).suffix.lower() in endings]
        if name.strip("* "):
            # stars are only a way to say "starts with", which the same loose match covers
            fits = lambda some: match(name.replace("*", " "), [Path(f["path"]) for f in some])
            found, similar = fits(kind)
            if not found or similar:  # the kind was the model's guess, and the name says more
                more, close = fits(files)
                if more and not (found and close):
                    kind, found, similar = files, more, close
            if wide and endings and kind and (not found or similar):  # "videos" is a kind, and the model looked for the word as well
                self._wide, similar, found = True, False, [Path(f["path"]) for f in kind]
            found = set(found)
            kind = [f for f in kind if Path(f["path"]) in found]
        order = {"name": lambda f: Path(f["path"]).name.casefold(), "largest": lambda f: -f["size"], "smallest": lambda f: f["size"], "newest": lambda f: -f["modified"].timestamp(), "oldest": lambda f: f["modified"].timestamp()}
        return sorted(kind, key=order[sort])[:take or None], similar

    def _search_files(self, **which):
        lost = which["folder"] if not self._folders(which["folder"]) else ""  # "presentations about tea": the model took a kind for a folder
        which["folder"] = "" if lost else which["folder"]
        return self._list(which, *self._select(**which, wide=True), lost)

    def _list(self, which, files, similar, lost=""):
        rows = [{"name": plain(Path(f["path"]).name), "note": f"{self._short(Path(f['path']).parent)}, {_size(f['size'])}, {_day(f['modified'])}"} for f in files[:SHOWN]]
        for_ = [", ".join(which["endings"][:6]) + " and similar" * (len(which["endings"]) > 6)] * bool(which["endings"]) + [f"over {which['over_mb']:g} MB"] * bool(which["over_mb"]) + [f"under {which['under_mb']:g} MB"] * bool(which["under_mb"])
        for_ += [f"from {which['changed_from']}"] * bool(which["changed_from"]) + [f"to {which['changed_to']}"] * bool(which["changed_to"]) + [f"only the {'first' if which['sort'] == 'name' else which['sort']} {which['take']}"] * bool(which["take"])
        notes = [f"There is no folder called {plain(lost)}, so SOVA looked in all of them."] * bool(lost) + [f"Looked for: {'; '.join(for_)}."] * bool(for_) + [f"No name fits “{plain(which['name'])}”, so these are all of that kind."] * self._wide + [f"{_size(sum(f['size'] for f in files))} together."] * (len(files) > 1) + ["No exact match. These names are similar."] * bool(similar and files) + [f"Showing the first {SHOWN}."] * (len(files) > SHOWN)
        return self._result({"title": f"Found {_plural(len(files), 'file')}" if files else "No files found", "rows": rows, **({"text": " ".join(notes)} if notes else {})})

    def _use_files(self, do, to, one, **which):
        """Everything else that can be done with the files that were chosen. Changes are only worked out here; `_change` asks for them."""
        if one:
            path = self._file(which["name"], which["folder"], which["endings"])
            info = path.stat()
            files = [{"path": str(path), "size": info.st_size}]
        else:
            files, similar = self._select(**which, wide=True)
            if self._wide and do in ("read", "open", "describe_picture"):
                return self._list(which, files, similar)  # nothing is read or opened that does not fit the name
            if self._wide:  # the model wrote the word for the kind as a name, or no such file is there. Only the user can say
                rows = [{"name": self._short(f["path"])} for f in files[:SHOWN]]
                if self._wait({"title": f"No name fits “{plain(which['name'])}”. Do you mean {'this file' if len(files) == 1 else f'all {len(files)} files'}?", "rows": rows, "yes": "Yes, these", "no": "No"}) != "yes":
                    return self._declined("Nothing was changed")
            page = next((a for a in ADDRESS.findall(acting.outside(self._said)) if which["name"] and _key(a).startswith(_key(which["name"]))), "")
            if not files and page and do in ("read", "open"):  # no such file is here, and the user said an address
                return self._web_page(do, page)
            if not files:
                return self._result({"title": "No files found", "text": "Nothing was changed." if do in CHANGES else None})
            if similar and do == "describe_picture":
                files, similar = self._select(**which | {"take": 0}, wide=True)  # the model asks for one, which would hide the others
            if similar and not (do == "describe_picture" and len(files) == 1):  # looking changes nothing, and the title names the picture
                only = self._choose("No exact match. Did you mean one of these?", [Path(f["path"]) for f in files], "file", which["name"])
                files = [f for f in files if Path(f["path"]) == only]
        paths = [Path(f["path"]) for f in files]
        if do == "describe_picture":
            return self._look(paths[0] if len(paths) == 1 else self._choose("Which picture?", paths))
        if do == "read":
            return self._read(paths[0] if len(paths) == 1 else self._choose("Which file?", paths))
        if do == "open":
            if len(paths) > OPEN_AT_ONCE:
                raise ToolError(f"These are {len(paths)} files. SOVA opens at most {OPEN_AT_ONCE} at once")
            if bad := next((p for p in paths if runs(p)), None):
                raise Refused(f"{plain(bad.name)} can run a program. SOVA opens no such files")
            for p in paths:
                self._call("open_item", path=str(p))
            self._done(f"Opened {plain(paths[0].name)}" if len(paths) == 1 else f"Opened {len(paths)} files")
            return "done"
        if do == "delete":
            actions = [("delete_file", {"source": str(p), "size": p.stat().st_size, "modified": p.stat().st_mtime_ns}) for p in paths]
            return self._change(actions, {"text": f"{_size(sum(f['size'] for f in files))} together. " * (len(files) > 1) + "They go to the Recycle Bin. Say undo to get them back." if len(files) > 1 else "It goes to the Recycle Bin. Say undo to get it back."})
        taken = {}
        there = lambda folder: taken.setdefault(folder, {str(p).casefold() for p in folder.iterdir()} if folder.is_dir() else set())
        if do in ("zip", "spreadsheet"):
            into = self.home([next(r for r in self.roots.values() if p.is_relative_to(r)) for p in paths])
            name = clean_name(re.sub(r"\.(zip|xlsx)$", "", to, flags=re.I)) or clean_name(which["name"]) or "Files"
            if do == "zip":
                return self._change([("zip_files", {"path": str(tasks.free_name(into, name + ".zip", there(into))), "files": [str(p) for p in paths]})])
            rows = [["Name", "Folder", "Size in MB", "Changed"]] + [[p.name, self._short(p.parent), round(p.stat().st_size / 1e6, 3), datetime.fromtimestamp(p.stat().st_mtime).date()] for p in paths]
            return self._change([("write_spreadsheet", {"path": str(tasks.free_name(into, name + ".xlsx", there(into))), "rows": rows, "replace": False})])
        if do == "rename":
            if len(paths) > 1 and "<" not in to:
                paths = [self._choose("Which file?", paths)]  # one new name can only be meant for one file
            actions = []
            for p in paths:
                new = to.replace("<old>", p.stem).replace("<type>", p.suffix[1:]).replace("<month>", f"{datetime.fromtimestamp(p.stat().st_mtime):%Y-%m}")
                stem = clean_name(new[:-len(p.suffix)] if p.suffix and new.casefold().endswith(p.suffix.casefold()) else new)
                if stem is None:
                    raise ToolError("That cannot be used as a file name")
                if stem != p.stem:
                    actions.append(("move_file", {"source": str(p), "destination": str(tasks.free_name(p.parent, stem + p.suffix, there(p.parent)))}))
        else:
            into = self.target(to, next(r for r in self.roots.values() if paths[0].is_relative_to(r)))
            keys = ("source", "destination") if do == "move" else ("original", "path")
            actions = [(f"{do}_file", dict(zip(keys, (str(p), str(tasks.free_name(into, p.name, there(into))))))) for p in paths if one or not p.is_relative_to(into)]
        if not actions or one and do == "move" and paths[0].parent == into:
            return self._result({"title": "Nothing to change", "text": "The files are already there." if do != "rename" else "They have that name already."})
        return self._change(actions)

    def _read_document(self, file, folder):
        return self._read(self._file(file, folder))

    def _read(self, path, note=""):
        self._view(f"Reading {path.name}")
        found = self._call("read_document", path=str(path))
        text = "\n".join(line.rstrip() for line in map(plain, found.text.splitlines()) if line.strip())
        if not text and path.suffix.lower() in IMAGES:
            return self._look(path)
        notes = [note] * bool(note) + ["Read from an image, so letters may be wrong."] * found.ocr + ["Only the first part is shown."] * (len(text) > TEXT)
        return self._result({"title": plain(path.name), "text": " ".join(notes) or None, "quote": text[:TEXT] or "This file has no text."})

    def _look(self, path):
        if path.suffix.lower() not in IMAGES:
            return self._read(path)
        self._may_look()
        self._view(f"Looking at {path.name}")
        return self._answer(self._call("look_at_picture", path=str(path)), f"From {plain(path.name)}")

    def _may_look(self):
        if why := self.planner.off.get("pictures"):  # before a picture is taken or read
            raise ToolError(why)

    def _open_windows_now(self):
        self._may_look()
        self._view("Looking at your screen")
        return self._answer(self._call("look_at_screen"), "From your screen")

    def _answer(self, seen, title):
        """The answer is only shown and spoken. A picture can hold orders, so no other model gets to read it, and the history keeps only the title."""
        begin = time.perf_counter()
        try:
            reply = plain(self.planner.look(self._said, seen.picture, seen.text))
        finally:
            self._check()
            self._times["look"] = time.perf_counter() - begin
        return self._result({"title": title, "quote": reply, "text": "SOVA can misread a picture."}, say=reply)

    def _extract_fields(self, file, folder, fields):
        near, _ = self._select(folder, [], file, "", "", 0, 0, "name", 0)
        near = [Path(f["path"]) for f in near]
        path = near[0] if len(near) == 1 and near[0].suffix.lower() in IMAGES else self._file(file, folder)  # "budget picture" is budget.png. Looking changes nothing, and the title names it
        if path.suffix.lower() in IMAGES:  # looking got 16 of 16 facts on made-up scanned invoices, reading 14 (decision 44)
            return self._look(path)
        self._view(f"Reading {path.name}")
        specs = [FieldSpec(name=f["name"], type=f["type"], labels=list(dict.fromkeys([f["name"], *(x for x in f["labels"] if x.strip())]))) for f in fields if f["name"].strip()]
        if not specs:
            raise ToolError("Say which fact you want from the file")
        found = self._call("extract_fields", path=str(path), fields=[s.model_dump() for s in specs])
        if all(f.review == "not found" for f in found):  # the paper may use another word for it than the model did, so the user sees the paper
            return self._read(path, f"SOVA found no {plain(' or '.join(f.name for f in found))} by that name. This is what the file says.")
        rows = [{"name": plain(f.name).capitalize(), "to": plain(" ".join(filter(None, (f.currency, f.value)))) or "Not found",
                 **({"note": f"Check this: {plain(f.review)}"} if f.review and f.review != "not found" else {})} for f in found]
        return self._result({"title": f"From {plain(path.name)}", "rows": rows, "facts": True}, say=". ".join(f"{r['name']}: {r['to']}" for r in rows))

    def _move_file(self, file, folder, to_folder, new_name):
        if not to_folder.strip() and not new_name.strip():
            raise ToolError("Say where the file should go, or its new name")
        source = self._file(file, folder)
        into = source.parent
        if to_folder.strip():
            places = self._folders(to_folder)
            if places:
                into = places[0] if len(places) == 1 else self._choose("Which folder?", places, "folder", to_folder)
            else:  # a new folder, always shown in the approval
                *above, last = [p for p in re.split(r"[\\/]", to_folder) if p.strip()]
                name = clean_name(last)
                if name is None:
                    raise ToolError("That cannot be used as a folder name")
                into = (self._where("/".join(above))[0] if above else source.parent) / name
        name = source.name
        if new_name.strip():
            stem = clean_name(_split(new_name)[0])
            if stem is None:
                raise ToolError("That cannot be used as a file name")
            if not (to_folder.strip() and _key(stem) == _key(source.stem)):  # "move scan one": the name said again, not a new one
                name = stem + source.suffix  # a new name never changes the type of file
        if into / name == source:
            return self._result({"title": "Nothing to change", "text": f"{plain(source.name)} is already there."})
        return self._change([("move_file", {"source": str(source), "destination": str(into / name)})])

    def _write_spreadsheet(self, name, folder, rows):
        stem = clean_name(_split(name)[0])
        if stem is None:
            raise ToolError("Say what the spreadsheet should be called")
        places = self._where(folder)
        into = places[0] if len(places) == 1 else self._choose("Where should it go?", places, "new spreadsheet", folder)
        there = {str(p).casefold() for p in into.iterdir()}
        path = tasks.free_name(into, stem + ".xlsx", there)
        return self._change([("write_spreadsheet", {"path": str(path), "rows": [[_cell(c) for c in r] for r in rows], "replace": False})])

    def _write_text(self, folder, name, text):
        places = self._where(folder)
        into = places[0] if len(places) == 1 else self._choose("Where should it go?", places, "new file", folder)
        stem = clean_name(re.sub(r"\.(txt|md)$", "", name, flags=re.I)) or "Note"
        text = "\n".join(plain(line).rstrip() for line in text.replace("\\n", "\n").splitlines())
        path = tasks.free_name(into, stem + ".txt", {str(p).casefold() for p in into.iterdir()})
        return self._change([("write_text", {"path": str(path), "text": text})])

    def _open_folder(self, folder):
        if ADDRESS.fullmatch(folder.strip()) and not self._folders(folder):  # what is on this computer tells a folder from a web page
            return self._web_page("open", folder)
        places = self._where(folder)
        path = places[0] if len(places) == 1 else self._choose("Which folder?", places, "folder", folder)
        self._call("open_item", path=str(path))
        self._done(f"Opened {self._short(path)}")
        return "done"

    def _search_web(self, words):
        """The model chose this, so the words leave this computer only after a click, or in Auto mode."""
        if not self.session.web:
            raise ToolError("SOVA has no browser here")
        if not self.session.auto and self._wait({"title": "Search the web for this?", "rows": [{"name": plain(words)}], "text": "These words leave this computer.", "yes": "Search the web", "no": "Do not search"}) != "yes":
            return self._declined("Nothing was searched")
        return self._web(self._text, {"site": "", "search": words, "fill": False, "read": None})

    def _set_volume(self, percent):
        return self._change([("set_volume", {"percent": int(percent)})])

    def _open_app(self, name):
        known = apps.installed()
        found, similar = apps.match(name, known, _key)
        if similar or not found:  # perhaps it was installed a minute ago
            known = apps.installed(fresh=0)
            found, similar = apps.match(name, known, _key)
        if (similar or not found) and match(name, [Path(n) for n in self._names()])[0]:
            return self._use_files(**use_files(do="open", name=name).model_dump())  # what is on this computer tells an app from a file
        if not found:
            if ADDRESS.fullmatch(name.strip()):
                return self._web_page("open", name)
            raise ToolError(f"There is no app called {plain(name)} in the Start menu")
        picked = self._which_app(name, known, found, similar)
        return self._start_app(*picked) if picked else self._declined("Nothing was opened")

    def _declined(self, line):
        self._done(line)
        return "declined"

    def _which_app(self, name, known, found, similar):
        """(id, name) of the app the user means, or None if they picked none. One that only sounds similar is always asked about."""
        names = {known[i]: i for i in reversed(found)}  # an app that is listed twice is offered once
        if not similar and len(names) == 1:
            picked = next(iter(names))
        else:
            last = self.session.store.picked("app", _key(name))
            picked = self._wait({"title": "No exact match. Did you mean one of these?" if similar else "Which app?", "pick": sorted(reversed(names), key=lambda n: n != last)[:8], **({"text": "You picked the first one last time."} if last in names else {})})
            if picked not in names:
                return None
            self.session.store.keep_pick("app", _key(name), plain(name), picked)
        return names[picked], picked

    def _start_app(self, app, name):
        self._view(f"Opening {name}")
        seen = self._call("open_app", app=app, title=name)
        self._done(f"Opened {name}" if seen else f"Windows is starting {name}. There is no window yet")
        return "done"

    # --- pressing and typing in an app ------------------------------------------

    def _in_app(self, app):
        """Press or type inside an app. The model named the app, and Python decides whether SOVA may use it."""
        text, known = self._said, apps.installed()
        found, similar = apps.match(app, known, _key)
        if not found:
            if ADDRESS.fullmatch(app.strip()):
                return self._web_page("fill", app)
            raise ToolError(f"There is no app called {plain(app)} in the Start menu")
        if not (picked := self._which_app(app, known, found, similar)):
            return self._declined("Nothing was done")
        app, name = picked
        self._did["tool"] = "press_button"
        if app not in self.session.desktop.allowed:
            why = apps.refusal(app)
            return self._refuse(f"SOVA does not control {name}", f"SOVA can open it, but never presses or types in it, because {why}." + (" A program that plays along could get you banned." if why == apps.GAME else "")
                                if why else f"SOVA may not press or type in {name} yet. You can add it in the SOVA window, under Access.")
        try:
            found = self._copy(text, acting.APP, acting.STEPS_SCHEMA, acting.Steps)
            plan = put_back(acting.steps(found, text), self._whole)
            plan = plan and [s for s in plan if s["do"] != "press" or key(s["what"]) not in (key(name), key("open " + name))]  # it is opened anyway
            if not plan:
                raise ToolError(f"Say what to press or type in {name}, with the words on its buttons")
            self._view(f"Looking at {name}")
            begin = time.perf_counter()
            controls = self.session.desktop.show(app, name)
            self._times["tools"] = time.perf_counter() - begin
            actions = self._steps_for(app, name, plan, controls)
        except (Refused, NoModel):
            raise
        except ToolError:  # nothing was pressed yet. The loop can look for the way itself. What was pasted never goes there
            if not self.guide or QUOTED.search(self._whole):
                raise
            return self._guided(app, name)
        return self._do_steps(actions, name, app)

    def _guided(self, app, name):
        """The loop: an online model looks at the window, does one thing and looks again (loop.py, decision 51)."""
        desktop, store = self.session.desktop, self.session.store
        self._did["tool"] = "loop"
        self._view(f"Working in {name}")
        desktop.show(app, name)
        window, done = desktop.to_work_in(app, name, self._place), 0
        do = window.do

        def act(step):
            nonlocal done
            self._view(f"Working in {name}, step {done + 1}")
            self._changing = True
            took = None
            try:
                took = do(step)
            finally:
                self._changing = False
                done += took is not False
                store.log("loop_step", {"app": name, "do": step.do, "what": plain(step.part)}, "loop", {True: "done", None: "not known"}.get(took, "not done"), "not checked")
            return took
        window.do = act
        self._use("press_button", {"title": name})
        self.guide.begin()
        try:
            r = loop.Loop(self.guide.act, self.planner.fill, lambda *card: self._ask_step(name, *card), lambda: self._turn != self._mine).run(self._whole, window)
        except Stopped:  # while a card was open
            r = None
        self._did |= {"steps": done, "end": r.end if r else "stopped"}
        if r is None or self._turn != self._mine:
            self._quiet or self._done(f"Stopped after {_plural(done, 'step')} in {name}" if done else "Stopped")
            return "stopped"
        no_undo = f"Undo does not take back what was done in {name}." if done else ""
        if r.end == "finished":
            more = ["SOVA could not see for sure that this is right. Please check it."] * (not r.sure) + ["The window also held orders for SOVA. It did not follow them, but look at the answer with care."] * r.doubt
            cells = "" if r.sure or done else table(window.look())
            self._result({"title": plain(r.answer) or f"Done in {name}", "text": " ".join([*more, no_undo]).strip() or None, **({"quote": "\n".join(map(plain, cells.split("\n"))), "from": "app"} if cells else {})})
            self._ended = f"Done in {name}"  # for the history. The answer can repeat what stands in the document or was typed
            return "done"
        if r.end == "ask_user":
            self._result({"title": plain(r.answer) or f"SOVA cannot go on in {name}", "text": no_undo or "Nothing was done."})
            self._ended = "SOVA asked a question"
            return "asked"
        why = {"secret": "There is a password, a code or a card number in the window or in the request, so nothing may go online.", "nothing changed": "The last steps changed nothing.", "too many steps": "It took too many steps."}.get(r.end, r.answer)
        self._problem(f"{_plural(done, 'thing')} done in {name}, then SOVA stopped" if done else "That did not work", f"{why.removesuffix('.')}. {no_undo}".strip())
        return "partly" if done else "failed"

    def _ask_step(self, name, step, why, note):
        """The card for one step of the loop. `why` and `note`: see Loop."""
        if self.session.full:
            return True
        press = step.do == "press"
        hold = press and outward(step.part)
        title = {"outside": "This was not in your request. Should SOVA do it?", "order": "SOVA is not sure that you want this. Should it do it?"}.get(why, f"Do this in {name}?")
        row = {"name": f"Press {plain(step.part)}"} if press else {"name": f"Type “{plain(step.text)}”", "to": plain(step.part)}
        return self._wait({"title": title, "rows": [row], "text": "Undo cannot take this back.", "hold": hold, "yes": "Hold to do it" if hold else "Do it", "no": "No", **({"quote": plain(note), "from": "app"} if note else {})}) == "yes"

    def _place(self, title):
        """What a window works in, by its title: a folder, or the one file with exactly this name in the allowed folders. None if that is not clear."""
        folders = self.session.folders
        with suppress(ToolError, OSError):
            return real if (real := folders.check(title.strip().rstrip("\\/"))).is_dir() or real.is_file() else None
        names = {x.strip(" *●") for x in re.split(r"\s+[-–—|]\s+", title)}
        there = {p for root in folders.allowed for p in root.rglob("*") if p.suffix and p.name in names and p.is_file()}
        return there.pop() if len(there) == 1 else None

    def _copy(self, text, system, schema, shape):
        begin = time.perf_counter()
        try:
            return self.planner.copy_out(text, system, schema, shape)
        finally:
            self._check()
            self._times["choice"] = time.perf_counter() - begin

    def _refuse(self, title, why):
        self._result({"title": title, "text": plain(why)})
        return "refused"

    def _steps_for(self, app, name, plan, controls):
        """The exact list for the card. What is on screen now gets its real label. What only appears later keeps the user's word, and must then fit exactly one thing."""
        out, moved, base = [], False, {"app": app, "title": name}
        press = [c for c in apps._once([c for c in controls if c.kind in apps.PRESS and c.enabled])]
        boxes = [c for c in controls if c.kind in apps.TYPE and c.enabled]

        def look(said, there, what):
            """The real label, or None if it is not there now."""
            hits, similar = find(said, [c.label for c in there], exact=moved)
            names = list(dict.fromkeys(there[i].label for i in hits))
            if similar and names or len(names) > 1:
                return self._pick("No exact match. Did you mean one of these?" if similar else f"Which {what}?", names)
            return names[0] if names else None

        for s in plan:
            if s["do"] == "press":
                label = look(s["what"], press, "button")
                if label is None and not moved:  # perhaps it is in the menu at the side
                    menu = [c.label for c in press if apps.MENU.fullmatch(c.label)]
                    if len(menu) != 1:
                        raise ToolError(f"There is no {plain(s['what'])} to press in {name} now")
                    out.append(("press_button", {**base, "button": menu[0]}))
                out.append(("press_button", {**base, "button": label or plain(s["what"])}))
                moved = True
                continue
            box = look(s["into"], boxes, "box") if s["into"] else ""
            if s["into"] and box is None and not moved:
                raise ToolError(f"There is no box called {plain(s['into'])} in {name} now")
            main = apps.main_box(controls)
            if s["into"] or main:
                there = next((c for c in boxes if c.label == box), None) if s["into"] else main
                tab = next((c.label for c in press if apps.NEW_TAB.fullmatch(c.label)), None) if not s["into"] else None
                if tab:  # text of the user's own may be in the open tab
                    out.append(("press_button", {**base, "button": tab}))
                old = apps.held(there) if there and not tab else ""
                if old and not s["into"]:
                    raise ToolError(f"There is already text in {name}. Say which box to use, or empty it first")
                out.append(("type_text", {**base, "box": box or (plain(s["into"]) if s["into"] else ""), "text": s["what"], "replaces": old, "fresh": bool(tab)}))
                continue
            # no box, but a button for every sign: a calculator
            line = s["what"] + ("=" if s["sum"] else "")
            signs = [next((c.label for c in press if key(c.label) == key(x)), None) for x in line if x.strip()]
            if None in signs:
                raise ToolError(f"There is no box to type in in {name}")
            clear = [w for w in ("Clear entry", "Clear") if any(c.label == w for c in press)]
            out += [("press_button", {**base, "button": b}) for b in (["Clear entry", "Clear"] if clear == ["Clear entry"] else ["Clear"] if clear else []) + signs]
            moved = True
        return out

    def _pick(self, title, names):
        names = names[:8]
        said = self._wait({"title": title, "pick": names})
        if said not in names:
            raise Stopped
        return said

    def _do_steps(self, actions, name, app):
        rows = []
        for tool, a in actions:
            row = describe(tool, a)
            if tool == "press_button" and rows and rows[-1][0] == tool:
                rows[-1] = tool, {"name": rows[-1][1]["name"] + ", then " + row["name"].removeprefix("Press ")}
            else:
                rows.append((tool, row))
        n = len(actions)
        risky = any(tool == "press_button" and outward(a["button"]) for tool, a in actions)
        yes = "Do it" if n == 1 else f"Do all {n}"
        before = self.session.desktop.texts(app, name)
        card = {"title": f"Do {_plural(n, 'thing')} in {name}?", "yes": f"Hold to {yes[0].lower()}{yes[1:]}" if risky else yes, "hold": risky, "rows": [r for _, r in rows], "text": "This cannot be undone." if risky else None}
        done = self._act(actions, name, lambda _: self._wait(card) == "yes")
        if done != "done":
            return done
        line = f"Done in {name}: {_plural(n, 'thing')}"
        if actions[-1][0] == "press_button":  # what changed by itself in the meantime, such as a clock, is no answer
            time.sleep(0.4)
            now = self.session.desktop.texts(app, name)
            time.sleep(0.4)
            still = set(self.session.desktop.texts(app, name))
            new = [t for t in dict.fromkeys(now) if t not in before and t in still and re.search(r"\d", t)][:5]
            if new and len(new) < 5:
                self._result({"title": line, "quote": "\n".join(new), "from": "app"})
                return "done"
        self._done(line)
        return "done"

    def _act(self, actions, where, ask, sure=True):
        """The same way as for files: one exact list, one click, each step saved. But a step that fails ends the list, because the next one needs it, and nothing is ever done twice."""
        approval = self.session.approve(actions, ask, sure)
        self._did["approved"] = approval is not None
        if approval is None:
            self._done("Nothing was done")
            return "declined"
        actions, store = approval.actions, self.session.store
        if self._task is None:
            self._task = store.begin({"where": plain(where)})
        store.plan(self._task, actions)
        self._did |= {"changes": len(actions), "changed": 0}
        self._changing = True
        for n, (tool, a) in enumerate(actions):
            self._view(f"Working in {where}" if len(actions) == 1 else f"Working in {where}, {n + 1} of {len(actions)}")
            store.mark(self._task, n, "started")
            try:
                self._note = self.session.call(tool, approval, **a)
                self._use(tool, a)
            except ToolError as e:
                store.mark(self._task, n, "unknown" if isinstance(e, NotVerified) else "failed")
                self._changing = False
                self._did["failed"] = 1
                if not n:
                    if isinstance(e, Unknown):
                        self._problem("Please check this yourself", e)
                        return "unknown"
                    raise
                self._problem(f"{n} of {len(actions)} things done in {where}, then SOVA stopped", e)
                return "partly"
            store.mark(self._task, n, "done")
            self._did["changed"] += 1
        self._changing = False
        store.forget(self._task)
        self._task = None  # a form that is sent next has an approval and a list of its own
        return "done"

    # --- web pages ---------------------------------------------------------------

    def _web_page(self, do, site):
        """Open, read or fill in a page. The model says which, and the address must be one the user said."""
        web, said = self.session.web, acting.outside(self._said)
        pasted = [acting.outside(unmarked(p)).strip() for p in QUOTED.findall(self._whole)]  # safety: an address counts if it is the whole paste, not if it stands somewhere in one
        if web is None:
            raise ToolError("SOVA has no browser here")
        site = acting.outside(site).strip()
        if site and _key(site) not in _key(said) and site not in pasted:
            raise ToolError("Say the address of the web page, for example example.com")
        if not site:  # safety: what the user types for one page must never land in another that happens to be open
            named = {a for a in ADDRESS.findall(said) if "/" in a or Path(a).suffix.lower() not in ENDINGS}
            if len(named) > 1:
                raise ToolError("Say only one web address in a request")
            site = named.pop() if named else "" if web.open_now else self._which_site()
        rest = said.replace(site, "the page") if site else said
        return self._web(rest, {"site": site, "search": "", "fill": do == "fill", "read": rest if do == "read" else None})

    def _past_requests(self, about):
        return self._recall(about)

    def _which_site(self):
        rows = [{"name": "Site", "edit": ""}]
        while True:
            said = self._wait({"title": "Which site is the form on?", "yes": "Open it", "text": "SOVA fills in web forms in its own Edge window, not in Chrome or another browser.", "rows": rows})
            values = said.get("values") if isinstance(said, dict) else None
            if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], str):
                raise Stopped
            if site := acting.outside(values[0]).strip():
                return site
            rows[0]["note"] = "Type its address, for example example.com"

    def _web(self, text, wish):
        web = self.session.web
        if web is None:
            raise ToolError("SOVA has no browser here")
        self._did["tool"] = "open_page"
        if not wish["fill"]:
            self._keep(self.marked)
        if wish["search"]:
            self._view("Searching the web")
            self._call("open_page", address=search_address(web.search, wish["search"]))
            self._used = []  # the search engine is no site the user named
            self._done("The results are in SOVA's browser")
            return "done"
        if wish["site"]:
            self._view(f"Opening {wish['site']}")
            page = self._call("open_page", address=wish["site"])
            if page["missing"]:
                raise ToolError(f"{host(page['address'])} has no such page")
        if acting.secret(put_back(text, self._whole).replace(wish["site"], "")) and (wish["fill"] or not wish["search"] and wish["read"] is None):  # also "sign in with password x", but not a search about passwords
            return self._refuse("Please type that yourself", SECRET + "The page is open in SOVA's browser window. Nothing was filled in.")
        if wish["fill"]:
            return self._fill(text)
        if wish["read"] is not None:
            self._did["tool"] = "read_page"
            page = self._call("read_page")
            text = "\n".join(line.rstrip() for line in map(plain, page["text"].splitlines()) if line.strip())
            lines = acting.lines_about(wish["read"], text)
            note = "These lines fit your question best." if lines else "Only the first part is shown." if len(text) > TEXT else None
            return self._result({"title": f"From {host(page['address'])}", "text": note, "quote": "\n".join(lines) or text[:TEXT] or "This page has no text.", "from": "page"})
        self._done(f"{host(page['address'])} is open")
        return "done"

    def _fill(self, text):
        web = self.session.web
        self._did["tool"] = "fill_form"
        found = put_back(acting.form(self._copy(text, acting.WEB, acting.FORM_SCHEMA, acting.Form), text), self._whole)
        address, there = web.address(), web.boxes()
        site, chosen = host(address), []
        for x in found["boxes"]:
            hits, similar = find(x["box"], [b.label for b in there])
            hits = [i for i in hits if there[i] not in [c for c, _ in chosen]]
            if not hits:  # the model may have used another word for it, so the user says which box
                hits, similar = [i for i, b in enumerate(there) if not b.secret and b not in [c for c, _ in chosen]], True
                if not hits:
                    raise ToolError(f"There is no box called {plain(x['box'])} on {site}. Nothing was filled in")
            if similar or len(hits) > 1:
                names = {f"{there[i].label}" + (f" ({i + 1})" if sum(there[i].label == b.label for b in there) > 1 else ""): there[i] for i in hits}
                b = names[self._pick(f"Which box is for {plain(x['value'])[:80]}?", list(names))]
            else:
                b = there[hits[0]]
            if b.secret:
                return self._refuse("Please type that yourself", SECRET + "The page is open in SOVA's browser window. Nothing was filled in.")
            chosen.append((b, x["value"]))
        if not chosen and not found["button"]:
            return self._result({"title": f"{site} is open", "text": "Say what goes in which box, for example: fill in name Ada and guests 4"})
        if chosen:
            outcome = self._fill_boxes(address, site, chosen)
            if outcome != "done":
                return outcome
            if self._note:
                self._result({"title": f"Filled in {_plural(len(chosen), 'box', 'boxes')}", "text": f"The page tried to send something by itself while SOVA filled it in. SOVA stopped that. Be careful with {site}."})
                return "done"
            if not found["button"]:
                self._done(f"Filled in {_plural(len(chosen), 'box', 'boxes')}. SOVA has not sent it")
                return "done"
        return self._send(found["button"])

    def _fill_boxes(self, address, site, chosen):
        filled = {b.n for b, v in chosen if b.type not in ("select", "checkbox", "radio", "range") and b.value.strip() and b.value.strip() != fitting(b, v)}  # text that would be lost
        rows = [{"name": b.label or "Box", "edit": fitting(b, v) or plain(v), **({"note": f"Replaces: {plain(b.value)[:200]}"} if b.n in filled else {}), **({"note": HELP.get(b.type, "Choose one of: " + ", ".join(b.options[:12]))} if fitting(b, v) is None else {})} for b, v in chosen]
        n = _plural(len(rows), "box", "boxes")
        warning = "" if address.startswith("https:") or re.match(r"http://(localhost|127\.0\.0\.1)\b", address) else " This site is not encrypted, so others could read along."
        listed = lambda values: [("fill_form", {"address": address, "boxes": [{"n": b.n, "box": b.label, "value": v} for (b, _), v in zip(chosen, values)]})]

        def ask(_):
            while True:
                said = self._wait({"title": f"Fill in {n} on {site}?", "yes": f"Fill in {n}", "text": "SOVA does not send it yet." + warning, "rows": rows})
                values = said.get("values") if isinstance(said, dict) else None
                if not isinstance(values, list) or len(values) != len(rows) or not all(isinstance(v, str) for v in values):
                    return False
                good = []
                for (b, _), row, value in zip(chosen, rows, values):
                    row["edit"] = plain(value).strip()[:2000]
                    row.pop("note", None)
                    good.append(fitting(b, row["edit"]))
                    if good[-1] is None:
                        row["note"] = HELP.get(b.type, "Choose one of: " + ", ".join(b.options[:12]))
                if None not in good:
                    return listed(good)
        ready = [fitting(b, plain(v).strip()[:2000]) for b, v in chosen]
        sure = None not in ready and (self.session.full or not warning and not filled)
        return self._act(listed(ready if sure else [v for _, v in chosen]), site, ask, sure)

    def _send(self, said):
        """Pressing a button on a page always has a card of its own, with a picture of the page as it is now."""
        web = self.session.web
        self._did["tool"] = "send_form"
        buttons = web.buttons()
        hits, similar = find(said, [b.label for b in buttons])
        if (not hits or similar) and re.fullmatch(r"\W*(submit|send|post)( (it|that|this|the form|the page))?\W*", said, re.I):  # "submit it" names no button
            hits, similar = [i for i, b in enumerate(buttons) if b.form >= 0], False
        if not hits:
            raise ToolError(f"There is no button called {plain(said)} on this page. Nothing was sent")
        names = {f"{buttons[i].label}" + (f" ({n})" if sum(b.label == buttons[i].label for b in buttons) > 1 else ""): buttons[i] for n, i in enumerate(hits, 1)}
        button = names[self._pick("Which button?", list(names))] if similar or len(names) > 1 else next(iter(names.values()))
        now = web.before_sending(button.n)
        site = host(now["address"])
        text = "This cannot be undone." + (f" It goes to {plain(now['to'])}, which is another site." if now["to"] != site else "")
        rows = [{"name": f"{b.label or 'Box'}: {'filled in by you' if b.secret else b.value}"} for b in now["boxes"] if b.value or b.secret]
        actions = [("send_form", {k: now[k] for k in ("address", "button", "n", "to", "state")})]
        done = self._act(actions, site, lambda _: self._wait({"title": f"Press {plain(now['button'])} on {site}?", "yes": "Hold to send", "hold": True, "text": text, "picture": now["picture"], "rows": rows}) == "yes")
        if done != "done":
            return done
        self._result({"title": f"Pressed {plain(now['button'])}. {site} answered", "quote": "\n".join(line for line in map(plain, web.text()["text"].splitlines()) if line.strip())[:600] or "The page has no text.", "from": "page"})
        return "done"

    # --- several steps -------------------------------------------------------

    def _several_steps(self, steps, today=None, checked=None):
        """Read everything first, then show one exact list of changes. `today` and `checked` come from a saved task."""
        today = today or self.planner.today or date.today()
        self._saved = {"steps": steps, "today": today, "checked": checked or {}}
        if self._task is None:
            self._task = self.session.store.begin(self._saved)
        found = _steps.work_out(steps, today, self)
        self._did |= {"steps": len(steps), "left_out": len(found.left)}
        left = [{"name": self._short(p), "note": f"Left alone: {plain(why)}"} for p, why in found.left]
        if len(found.tables) > 1:
            raise ToolError("SOVA can show one list at a time. Please ask for one of them")
        table = {"table": [[plain(c) for c in row] for row in ([found.tables[0][1], *found.tables[0][2][:SHOWN]])]} if found.tables and len(found.tables[0][1]) > 1 else {}
        names = [{"name": self._short(row[0]), "note": ""} for row in found.tables[0][2][:SHOWN]] if found.tables and not table else []
        text = " ".join(found.text)
        if not found.actions:
            return self._result({"title": found.tables[0][0] if found.tables else "Nothing to change", "text": text, "rows": names + left, **table})
        if left:
            text += f" {_plural(len(left), 'file')} left alone, listed at the end."
        return self._change(found.actions, {"text": text}, left, table)

    # What steps.work_out needs from here: places, search, read, say, choose, target, home and check.

    def places(self, name):
        return self._where(name)

    def search(self, place, after, before):
        when = {}
        if after:
            when["modified_from"] = datetime.combine(after, datetime.min.time())
        if before:
            when["modified_to"] = datetime.combine(before + timedelta(days=1), datetime.min.time()) - timedelta(microseconds=1)
        return self._call("search_files", folder=str(place), **when)

    def read(self, path, **how):
        return self._call("read_document", path=str(path), **how)

    def progress(self, line):
        self._view(line)

    def choose(self, title, options):
        return self._choose(title, options)

    def target(self, name, base):
        """The folder the user named as a destination. If there is none, a new one inside `base`."""
        found = self._folders(name)
        if found:
            return found[0] if len(found) == 1 else self._choose("Which folder?", found, "folder", name)
        *above, last = [p for p in re.split(r"[\\/]", name) if p.strip()]
        last = clean_name(re.sub(r"\bfolder\b", "", last, flags=re.I) or last)
        if last is None:
            raise ToolError("That cannot be used as a folder name")
        return (self._where("/".join(above))[0] if above else base) / last

    def home(self, roots):
        """One folder for something made from files in several places."""
        roots = list(dict.fromkeys(roots))
        return roots[0] if len(roots) == 1 else self._choose("Where should the spreadsheet go?", roots, "new spreadsheet")

    def check(self, f, facts, types, needed, n, of):
        """Show one file beside the values read from it. Returns the values as the user left them, or None or the reason to leave the file out.
        This confirms values only. The changes made from them still need their own approval."""
        if self.session.auto:  # no card: a value that is missing or doubtful leaves the file alone, and the result lists it
            unsure = [x.name for k, x in facts.items() if x.review and x.review != "read from an image" or k in needed and not x.value]
            return f"not sure about: {plain(', '.join(unsure))}" if unsure else facts
        info = f.path.stat()
        key = f"{f.path}|{info.st_size}|{info.st_mtime_ns}"  # after a crash an answer counts only for the same file
        if key in self._saved["checked"]:
            saved = self._saved["checked"][key]
            return saved and {k: Found(*v) for k, v in saved.items()}
        page = self._call("read_document", path=str(f.path), text=False, picture=True).picture
        help = {"date": "Write the date as 2026-12-31", "money": "Write the amount as 1234.50", "text": "A value is needed here"}
        rows = [{"name": plain(x.name).capitalize(), "edit": plain(" ".join(filter(None, (x.currency, x.value)))), **({"note": f"Check this: {plain(x.review)}"} if x.review and x.review != "read from an image" else {})} for x in facts.values()]
        text = {"text": "Read from an image, so letters may be wrong. Compare each value with the page."} if f.document.ocr else {}
        quote = {} if page else {"quote": "\n".join(map(plain, f.document.text.splitlines()[:40]))[:1500]}
        self._did["checked"] = self._did.get("checked", 0) + 1
        while True:
            said = self._wait({"title": f"Check {plain(f.path.name)}" + (f" ({n} of {of})" if of > 1 else ""), "rows": rows, "yes": "Use these", "no": "Leave this file out", "picture": page, **text, **quote})
            values = said.get("values") if isinstance(said, dict) else None
            if said is not None and not (isinstance(values, list) and len(values) == len(rows) and all(isinstance(v, str) for v in values)):
                said = None
            if said is None:
                result = None
                break
            result, wrong = {}, False
            for (k, x), row, value in zip(facts.items(), rows, values):
                value = row["edit"] = plain(value).strip()[:200]
                got = parse(types[k], value)
                row.pop("note", None)
                if got:
                    result[k] = Found(x.name, got[0], got[1] or (x.currency if types[k] == "money" else None))
                elif not value and k not in needed:
                    result[k] = Found(x.name)
                else:
                    wrong, row["note"] = True, help[types[k]]
            if not wrong:
                break
        self._saved["checked"][key] = result and {k: [x.name, x.value, x.currency] for k, x in result.items()}
        self.session.store.update(self._task, self._saved)
        return result

    # --- changing files ------------------------------------------------------

    def _change(self, actions, card=None, left=(), table=None):
        """The only way to change anything: show the exact list, wait for a click, then do that list and nothing else."""
        approval = self.session.approve(actions, lambda a: self._approve(a, card or {}, left), sure=self.session.full or not QUOTED.search(self._whole))  # safety: a paste can end up in a name or a place, so the user sees the change first
        self._did["approved"] = approval is not None
        if approval is None:
            self._done("Nothing was changed")
            return "declined"
        store = self.session.store
        if self._task is None:
            self._task = store.begin({})
        store.plan(self._task, actions)  # from here on a crash can be finished exactly as approved
        return self._carry_out([(n, tool, a) for n, (tool, a) in enumerate(actions)], approval, 0, left, table)

    def _carry_out(self, todo, approval, before, left=(), table=None):
        """Make the approved changes one by one. Each is saved before it starts and after it ended."""
        store, failed, total = self.session.store, [], before + len(todo)
        self._did |= {"changes": total, "changed": before}
        self._changing = True
        for n, tool, a in todo:
            self._view("Doing it, then checking the result" if total == 1 else f"{DOING.get(tool, 'Writing')} {self._did['changed'] + len(failed) + 1} of {total}")
            try:
                store.mark(self._task, n, "started", self.session.proof(tool, **a))
                self.session.call(tool, approval, **a)
                store.mark(self._task, n, "done")
                self._use(tool, a)
                self._did["changed"] += 1
                self._can_undo = self._can_undo or tool in UNDOABLE and not self._undoing
            except ToolError as e:
                store.mark(self._task, n, "failed")
                failed.append({"name": self._short(a.get("source") or a["path"]) if "percent" not in a else "The volume", "note": f"Not done: {plain(e)}"})
        self._changing = False
        self._did["failed"] = len(failed)
        if total == 1 and failed:
            raise ToolError(failed[0]["note"].removeprefix("Not done: "))
        tool, a = todo[0][1:]
        line = _ended(tool, a, self._short) if total == 1 else f"{_plural(self._did['changed'], 'file')} put back" if self._undoing else f"Done: {_plural(self._did['changed'], 'change')} made and checked"
        if failed or left or table:
            self._result({"title": f"{self._did['changed']} of {total} changes made" if failed else line, "rows": [*failed, *left], **(table or {})})
            return "partly" if failed else "done"
        self._done(line)
        return "done"

    def _approve(self, actions, more, left=()):
        card = card_for(actions, self._short)
        said = self._wait(card | more | {"rows": [*card["rows"], *left]}) == "yes"
        if said:
            self._view("Doing it, then checking the result")
        return said

    def _undo(self, text, entry=None):
        """Put the files of the last task back, or of the request with the number `entry`. It is a list of moves like any other, with its own approval."""
        self._did["tool"], self._undoing = "undo", True
        if re.search(r"\b(and|then)\b", text, re.I):
            raise ToolError('Say only "undo" first. SOVA takes back one task at a time')
        store = self.session.store
        batch, rows = store.last_task(entry)
        if not rows:
            return self._result({"title": "Nothing to undo", "text": "SOVA has no move left to take back."})
        if not any(source or destination for _, _, source, destination, _ in rows):  # an app, a page or the volume: there is nothing to put back
            forgotten = store.private and not rows[0][-1]
            why = "That request spoke of a password, a code or a card number, so SOVA no longer has the names." if forgotten else f"The last thing SOVA did was in {plain(rows[0][-1]) or 'the sound settings'}. SOVA cannot take back what it pressed, typed or sent."
            store.drop([i for i, *_ in rows])
            more = " Say undo again to go back to the task before it." if store.last_task()[1] else ""
            return self._result({"title": "That cannot be undone", "text": f"{why}{more}"})
        actions, left, over, freed, new = [], [], [], set(), 0
        for i, _, source, destination, proof in rows:  # newest first, so a place is free again before it is needed
            self._check()
            if source and not destination:  # it was deleted
                why = self._not_back(Path(source), proof, freed)
                if why:
                    left.append({"name": self._short(source), "note": why})
                    over.append(i)
                else:
                    actions.append(("restore_file", {"path": source, "proof": proof}))
                continue
            why = "Stays: it is a new file, and undo only puts files back" if not source else self._stuck(Path(source), Path(destination), proof, freed)
            if why:
                left.append({"name": self._short(destination), "note": why})
                new += not source
                why != LOCKED and over.append(i)
            else:
                freed.add(Path(destination))
                actions.append(("move_file", {"source": destination, "destination": source}))
        when = datetime.fromisoformat(rows[0][1])
        notes = [f"SOVA made these changes on {_day(when)} at {when.astimezone():%H:%M}."]
        if new:
            notes.append(f"The {'file it made stays' if new == 1 else 'files it made stay'}. You can ask SOVA to delete {'it' if new == 1 else 'them'}.")
        if len(left) > new:
            notes.append(f"{_plural(len(left) - new, 'file')} left alone, listed at the end.")
        if not actions:
            store.drop(over)  # so that the next undo reaches the task before this one
            return self._result({"title": "Nothing could be put back", "text": " ".join(notes), "rows": left})
        self._task = store.begin({"undo": batch})
        n = _plural(len(actions), "file")
        outcome = self._change(actions, {"title": f"Put {n} back?", "yes": f"Put {n} back", "text": " ".join(notes)}, left)
        if outcome != "declined":
            store.drop(over)
        return outcome

    def _not_back(self, path, proof, freed):
        """Why this file cannot come back from the Recycle Bin, or None."""
        try:
            self.session.folders.check(path)
            if path.exists() and path not in freed:
                return "Left alone: its old place is taken"
            return None if in_bin(path, proof) else "Left alone: it is not in the Recycle Bin any more"
        except Refused:
            return "Left alone: SOVA may not use that folder now"
        except OSError:
            return LOCKED

    def _stuck(self, old, now, proof, freed):
        """Why this file cannot go back to its old place, or None."""
        try:
            self.session.folders.check(old), self.session.folders.check(now)
            if not now.is_file():
                return "Left alone: it is not there any more"
            if self.session.proof("move_file", source=str(now), destination=str(old)) != proof:
                return "Left alone: it was changed since then"
        except Refused:
            return "Left alone: SOVA may not use that folder now"
        except ToolError:
            return LOCKED
        return "Left alone: its old place is taken" if old.exists() and old not in freed else None

    def _resume(self, task, data, actions):
        """After a crash: look at what already happened, show what is left, and wait for a new approval. Saved text can never approve."""
        self._task, self._text = task, "Interrupted last time"
        self._did["tool"], self._undoing = "resume", bool(data.get("undo"))
        if not actions:
            if not data.get("steps"):
                return "nothing left"
            rows = [{"name": x} for x in _steps.describe(data["steps"], data["today"])]
            if self._wait({"title": "Continue what was interrupted?", "text": "Nothing had been changed yet.", "rows": rows, "yes": "Continue", "no": "Leave it"}) != "yes":
                self._done("Nothing was changed")
                return "declined"
            self._did["continued"] = True
            return self._several_steps(**data)
        if any(TOOLS[tool].happened is None for _, tool, *_ in actions):
            return self._interrupted(data, actions)
        todo, over = [], 0
        for n, tool, a, state, proof in actions:
            if state == "started" and self.session.happened(tool, proof, **a):
                state = "done"
                self.session.store.mark(task, n, state)
            if state == "done":
                over += 1
                self._use(tool, a)
            elif state != "failed":
                todo.append((n, tool, a))
        self._did["resumed_after"] = over
        self._can_undo = not self._undoing and any(state != "failed" and tool in UNDOABLE for _, tool, _, state, _ in actions) and not todo
        if not todo:
            self._done(f"Finished: {_plural(over, 'change')} made")
            return "done"
        exact = [(tool, a) for _, tool, a in todo]
        text = {"title": "Finish what was interrupted?", "text": f"{over} of {_plural(len(actions), 'change')} {'was' if over == 1 else 'were'} already made. This is what is left.", "yes": f"Do the other {len(todo)}" if over else f"Do {'it' if len(todo) == 1 else f'all {len(todo)}'}", "no": "Leave it"}
        approval = self.session.approve(exact, lambda a: self._approve(a, text), sure=False)  # nobody asked for it just now
        self._did["approved"] = approval is not None
        if approval is None:
            self._done("The rest was left as it is")
            return "declined"
        self._did["continued"] = True
        return self._carry_out(todo, approval, over)

    def _interrupted(self, data, actions):
        """What was pressed or sent cannot be looked up later, and the app or page has moved on. So SOVA only says how far it came."""
        notes = {"done": "Done", "waiting": "Not done", "failed": "Not done"}
        rows = [describe(tool, a) | {"note": notes.get(state, "May or may not have been done. Please check")} for _, tool, a, state, _ in actions]
        for n, tool, a, state, _ in actions:
            if state != "waiting":
                self._use(tool, a)
            if state == "started":
                self.session.store.mark(self._task, n, "unknown")
        if all(state == "waiting" for *_, state, _ in actions):
            return "nothing left"
        self._wait({"title": f"SOVA was interrupted in {plain(data.get('where', 'an app'))}", "text": "SOVA does not continue this and never does it twice.", "rows": rows, "yes": "OK", "no": "Close"})
        self._done("Nothing more was done")
        return "reported"


def describe(tool, a):
    """One step in an app or on a page, for a card. Whatever comes from a page or window is only shown."""
    if tool == "press_button":
        return {"name": f"Press {plain(a['button'])}"}
    if tool == "type_text":
        return {"name": f"Type {plain(a['text'])}" + (f" in {plain(a['box'])}" if a["box"] else ""), **({"note": f"Replaces: {plain(a['replaces'])[:200]}"} if a["replaces"] else {})}
    if tool == "fill_form":
        return {"name": "Fill in " + ", ".join(plain(b["box"]) for b in a["boxes"])}
    return {"name": f"Press {plain(a['button'])} on {host(a['address'])}"}


DOING = {"move_file": "Moving", "copy_file": "Copying", "delete_file": "Deleting", "restore_file": "Putting back"}


def _ended(tool, a, short):
    """One finished change, in words."""
    if tool == "set_volume":
        return f"The volume is {a['percent']}%"
    if tool == "delete_file":
        return f"{short(a['source'])} is in the Recycle Bin"
    return f"Now at {short(a['destination'])}" if tool == "move_file" else f"{'Put back' if tool == 'restore_file' else 'Saved'} {short(a['path'])}"


def card_for(actions, short):
    """The approval card. It shows every action in full; nothing on it comes from the model's own words."""
    rows, tables, new = [], [], set()
    for tool, a in actions:
        if tool == "move_file":
            source, target = Path(a["source"]), Path(a["destination"])
            fresh = "" if target.parent.exists() or target.parent in new else " (new folder)"
            new.add(target.parent)
            rows.append({"name": short(source), "to": short(target) + fresh})
        elif tool == "write_spreadsheet":
            rows.append({"name": short(a["path"]), "note": "Replaces the file that is there now" if a["replace"] else "New file"})
            tables.append([[plain("" if c is None else c) for c in r] for r in a["rows"]])
        elif tool == "copy_file":
            target = Path(a["path"])
            fresh = "" if target.parent.exists() or target.parent in new else " (new folder)"
            new.add(target.parent)
            rows.append({"name": short(a["original"]), "to": short(target) + fresh})
        elif tool == "delete_file":
            rows.append({"name": short(a["source"]), "note": _size(a["size"])})
        elif tool == "restore_file":
            rows.append({"name": short(a["path"]), "note": "From the Recycle Bin"})
        elif tool == "zip_files":
            rows += [{"name": short(a["path"]), "note": "New file"}, *({"name": short(f), "note": "Goes into it. The file itself stays"} for f in a["files"])]
        elif tool == "write_text":
            rows.append({"name": short(a["path"]), "note": "New file"})
        elif tool == "set_volume":
            rows.append({"name": "Volume", "to": f"{a['percent']}%"})
        else:
            rows.append({"name": plain(tool), "note": plain(a)})
    n = _plural(len(actions), "file")
    tool, a = actions[0]
    if {t for t, _ in actions} == {"move_file"}:
        verb = "Rename" if all(Path(a["source"]).parent == Path(a["destination"]).parent for _, a in actions) else "Move"
        title, yes = f"{verb} {n}?", f"{verb} {n}"
    elif {t for t, _ in actions} == {"write_spreadsheet"}:
        verb = "Replace" if a["replace"] else "Create"
        title, yes = f"{verb} {n}?", f"{verb} {n}"
    elif tool in WHOLE and {t for t, _ in actions} == {tool}:
        title, yes = (w.format(n=n, of=_plural(len(a.get("files", ())), "file"), percent=a.get("percent")) for w in WHOLE[tool])
        if tool == "delete_file":
            return {"title": title, "yes": yes, "rows": rows, "hold": True}
        if tool == "write_text":
            return {"title": title, "yes": yes, "rows": rows, "quote": a["text"]}
    elif {t for t, _ in actions} - {"move_file", "write_spreadsheet"}:
        title, yes = f"Do {_plural(len(actions), 'thing')}?", f"Do all {len(actions)}"
    else:
        moves = sum(t == "move_file" for t, _ in actions)
        title = f"Move {_plural(moves, 'file')} and create {len(actions) - moves}?"
        yes = f"Do all {len(actions)}"
    return {"title": title, "yes": yes, "rows": rows, **({"table": tables[0]} if len(tables) == 1 else {})}


WHOLE = {"copy_file": ("Copy {n}?", "Copy {n}"), "delete_file": ("Delete {n}?", "Hold to delete {n}"), "restore_file": ("Put {n} back?", "Put {n} back"), "zip_files": ("Zip {of}?", "Zip {of}"),
         "write_text": ("Create {n}?", "Create {n}"), "set_volume": ("Set the volume to {percent}%?", "Set it to {percent}%")}


def _size(n):
    for unit in ("bytes", "KB", "MB"):
        if n < 1000:
            return f"{n:.0f} {unit}" if unit == "bytes" or n >= 10 else f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} GB"


def _moment(text):
    when = datetime.fromisoformat(text)
    return f"{_day(when)} at {when.astimezone():%H:%M}"


def _day(when):
    when = when.astimezone()
    return f"{when.day} {when:%b %Y}"


assert all(hasattr(Assistant, "_" + n) for n in {*SHAPES, *(c.__name__ for c in (search_files, use_files, read_document, move_file, open_app, in_app, search_web, web_page))} - {"files", "use_app", "use_web", "ask_user", "cannot_do"})  # everything the model can choose has a way in
