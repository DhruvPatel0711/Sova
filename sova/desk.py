"""`sova app`: the SOVA window with a Run button, settings and style. It starts and stops the same SOVA as `sova start`.

The main thread runs SOVA. The thread that reads the window handles its messages, one at a time.
Folders are allowed only here: by a choice in Windows' own folder window, never by a message from a page, the model or speech."""
import ctypes
import hashlib
import http.client
import json
import msvcrt
import os
import queue
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import traceback
from contextlib import closing, contextmanager, suppress
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from . import keys, needs, online, traces
from .config import ALLOWED, HOME, PAGE, agreed, answered, save, settings
from .safety import Folders, ToolError, plain
from .store import Store
from .window.program import COLOURS, Program, look, parse_shortcut

SHORTCUT = "ctrl+shift+space"
STYLE = {"theme": ("auto", "light", "dark"), "colour": COLOURS, "pill": ("glass", "solid"), "cursor": ("on", "off"), "spoken": needs.NEEDS["spoken"]}
WORK = {"mode": ("ask", "auto"), "online": ("on", "off")}  # read when SOVA starts
NO_OLLAMA = "Ollama is not running, so SOVA cannot understand a request. Start Ollama from the Start menu, or choose an online model."
NO_MODEL = "SOVA cannot understand a request yet. Add a key of your own for an online model under Keys, or open \"Finish setting up SOVA\" in the Start menu to download the model for this computer."


INSTEAD = {"requests": "Your request went to the model on this computer", "speech": "The speech model on this computer listened", "spoken": "The Windows voice spoke", "pictures": "The picture model on this computer looked", "windows": "SOVA did not go on in the app"}


def call_sign(home):
    """The message that brings this window forward. Another settings folder has another one."""
    return "SOVA.open." + hashlib.sha256(str(home).casefold().encode()).hexdigest()[:12]


# These three load the rest of SOVA, which takes seconds. The window is there before that.
def run(home, started):
    from .app import run
    return run(home, started)


def microphones():
    from .voice import microphones
    return microphones()


def start_menu():
    from .apps import installed
    return installed()


def refusal(app):
    from .apps import refusal
    return refusal(app)


def open_browser(home):
    from .browser import open_by_hand
    open_by_hand(home)


def ollama():
    from .planner import HOST
    try:
        socket.create_connection(HOST, 1).close()
        return True
    except OSError:
        return False


def without_a_model():
    """Why no request can be understood: Ollama is only off, or it was never chosen."""
    from .fetch import APP
    return NO_OLLAMA if APP.exists() else NO_MODEL


def can_answer(reply):
    """The models that write answers. Others only turn text into numbers. An older Ollama does not say which is which."""
    return sorted(m["name"].removesuffix(":latest") for m in reply["models"] if "completion" in m.get("capabilities", ["completion"]))


def models():
    from .planner import HOST
    with closing(http.client.HTTPConnection(*HOST, timeout=3)) as line:
        line.request("GET", "/api/tags")
        return can_answer(json.loads(line.getresponse().read()))


class Desk:
    def __init__(self, home):
        self.home, self.status, self.problem = home, "off", None
        self.app, self.leaving = None, False
        self.full = False  # Full control, for one run. Never saved, so that nobody forgets that it is on
        self.checking = {}  # the check under way for each need, so that an older one cannot report for a newer model
        self.checks = {}  # what the last check of an online model said, for each need
        self.lock = threading.RLock()  # both threads change the status; nothing waits while holding it
        self.jobs = queue.Queue()  # for the main thread: True runs SOVA, None ends
        self.microphones, self.start_menu, self.models = [], {}, []
        self.window = Program(self.line, "desk.html", home / "desk", "app", call_sign(home))

    # --- what the window shows -----------------------------------------------

    def draw(self):
        try:
            config, problem = settings(self.home), self.problem
        except (ToolError, OSError, UnicodeDecodeError) as e:
            config, problem = {}, plain(e)
        folders, own = [str(f) for f in config.get("folders", [])], []
        try:
            own = [{"name": k.name, "host": urlsplit(k.address).hostname, "day": needs.limits(config, k)[1]} for k in keys.saved()]  # never the key itself
        except ToolError as e:
            problem = problem or plain(e)
        try:
            calls = traces.calls(self.home)
        except ToolError as e:
            calls, problem = {"all": 0, "old": 0}, problem or plain(e)
        mine = str(config.get("microphone", ""))
        self.window.page(state={
            "status": self.status, "problem": problem,
            "folders": [{"path": f, "missing": not Path(f).is_dir()} for f in folders],
            "apps": [{"id": a, "name": self.start_menu.get(a) or f"{a.split('_')[0].split('!')[0]} (not found)"} for a in self.apps(config)] if self.start_menu else [],
            "more": [{"id": a, "name": n} for a, n in sorted(self.start_menu.items(), key=lambda x: x[1].casefold()) if a not in self.apps(config)],
            "shortcut": str(config.get("shortcut", SHORTCUT)),
            "microphone": mine and next((m for m in self.microphones if mine.casefold() in m.casefold()), mine), "microphones": self.microphones,
            "model": str(config.get("model", "")), "models": self.models, "agreed": agreed(config), "answered": answered(config),
            "keys": own, "companies": list(keys.COMPANIES), "needs": self.needs(config), "calls": calls, "browsed": traces.browsed(self.home),
            **{key: config[key] if config.get(key) in allowed else allowed[0] for key, allowed in (STYLE | WORK).items()}, "full": self.full})

    def needs(self, config):
        """For each need who answers it, and what is still missing for that."""
        out = {}
        for need in needs.NEEDS:
            by, text = needs.chosen(config, need), lambda name: str(config.get(f"{need}_{name}", ""))
            try:
                made = needs.service(config, need) if need == "requests" else None
            except ToolError:
                made = None
            out[need] = {"by": by, "key": text("key"), "model": text("model"), "voice": text("voice"), "using": made.key if made and not text("key") else "", "missing": needs.missing(config, need) if by == "online" else "",
                         "tested": need == "requests" and not text("key") and text("model") in ("", online.MODEL) or bool(made and (made.address, made.model) == (needs.GEMINI, online.MODEL)), "check": self.checks.get(need)}
        return out

    @staticmethod
    def apps(config):
        return [str(a) for a in config.get("apps", ALLOWED)]

    def become(self, status, problem=None):
        self.status, self.problem = status, problem
        self.draw()

    # --- messages from the window, on its reader thread ----------------------

    def line(self, line):
        with self.lock:
            self._line(line)

    def _line(self, line):
        try:
            if line == "ready":
                look(self.window, settings(self.home))
            elif line.startswith("page "):
                self.message(json.loads(line[5:]))
            elif line.startswith("folder "):
                self.add(line[7:])
            elif line == "close":  # the X
                if self.status == "off":
                    self.leave()
                else:
                    self.window.do("stay")
                return
            elif line in ("quit", "closed"):  # from the icon near the clock, or the window program is gone
                return self.leave()
            self.draw()
        except (ToolError, OSError, UnicodeDecodeError) as e:
            self.problem = plain(e)
            self.draw()

    @contextmanager
    def _idle(self):
        """While something is deleted no request may be running: it could still need that, or write it down again."""
        with closing(open(self.home / "running.lock", "w")) as lock:
            if hands := self.app and self.app.assistant.hands:
                if not hands.acquire(blocking=False):
                    raise ToolError("SOVA is in the middle of a request. Finish or stop it, then delete again")
                try:
                    yield
                finally:
                    hands.release()
                return
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise ToolError("SOVA is starting, or runs without this window. Try again when it is on or off") from None
            yield

    def _hand_over(self, line):
        """Give SOVA an entry of the history. It asks and approves on the pill as always."""
        if self.status != "on" or not self.app:
            raise ToolError("Press Run first, then try again")
        if self.app.assistant.hands.locked():
            raise ToolError("SOVA is in the middle of a request. Finish or stop it, then try again")
        self.app.lines.put(line)

    def memory(self, m):
        """Show the history, and delete from it. Only a click in this window can delete: no tool can, so neither can the model or a voice."""
        problem = None
        try:
            with closing(Store(self.home / "log.db")) as store:
                try:
                    if any(k in m for k in ("forget", "unpick", "forgetAll")):
                        with self._idle():
                            if m.get("forgetAll") is True:
                                store.delete_all()
                            if type(m.get("forget")) is int:
                                store.delete_entry(m["forget"])
                            if type(m.get("unpick")) is int:
                                store.delete_pick(m["unpick"])
                    if type(m.get("again")) is int and (said := store.said(m["again"])):
                        self._hand_over("again " + json.dumps(said))
                    if type(m.get("back")) is int and store.last_task(m["back"])[1]:
                        self._hand_over(f"back {m['back']}")
                except ToolError as e:
                    problem = plain(e)
                query, count = m.get("history"), m.get("count")
                query = plain(query)[:500] if isinstance(query, str) else ""
                found, rows = store.entries(query, min(max(count, 1), 1000) if type(count) is int else 20)
                self.window.page(history={"query": query, "found": found, "entries": rows, "picks": store.picks(), "problem": problem})
        except sqlite3.Error:
            traceback.print_exc()
            self.window.page(history={"query": "", "found": 0, "entries": [], "picks": [], "problem": "The history could not be read. Close SOVA and open it again"})

    def message(self, m):
        if "history" in m:
            return self.memory(m)
        if self.status == "off":
            self.problem = None
        if m.get("run"):
            return self.start()
        if m.get("stop"):
            return self.stop()
        for key, allowed in STYLE.items():
            if m.get(key) in allowed:
                save(self.home, **{key: m[key]})
                for window in filter(None, (self.window, self.app and self.app.window)):
                    look(window, settings(self.home))
        if m.get("spoken") in STYLE["spoken"] and self.app:
            self.app.connect()
            m["spoken"] == "off" and self.app.speaker.hush()
        if isinstance(m.get("agree"), bool):  # only this window can agree. Taking it back works at once
            save(self.home, agreed=f"{'' if m['agree'] else 'no '}{PAGE} {date.today()}")
            self.app and self.app.connect()
        if m.get("rules") in [*keys.RULES]:  # a name from the list, so that the page cannot open anything else
            os.startfile(keys.RULES[m["rules"]])
        if m.get("forgetCalls") is True:
            traces.forget_calls(self.home)
        if self.status != "off":  # SOVA reads the rest only when it starts
            return
        if m.get("forgetBrowser") is True:
            traces.forget_browser(self.home)
        if isinstance(m.get("key"), dict):
            self.keep(**{k: m["key"].get(k) for k in ("company", "address", "name", "key")})
        if isinstance(m.get("unkey"), str):
            self.drop(m["unkey"])
        if isinstance(m.get("limit"), dict):
            self.limit(m["limit"].get("name"), m["limit"].get("day"))
        if m.get("need") in [*needs.NEEDS]:
            return self.choose(m["need"], m)
        if m.get("check") in [*needs.NEEDS] and self.checks.get(m["check"]) != "busy":
            self.checks[m["check"]], self.checking[m["check"]] = "busy", (mark := object())
            threading.Thread(target=self._check, args=(m["check"], mark), daemon=True).start()
        if "mode" in m:
            self.full = False
        if isinstance(m.get("full"), bool):  # the page sends true only from the button under "Are you sure?"
            self.full = m["full"]
        for key, allowed in WORK.items():
            if m.get(key) in allowed:
                save(self.home, **{key: m[key]})
        config = settings(self.home)
        if isinstance(m.get("remove"), str):
            save(self.home, folders=[f for f in config.get("folders", []) if f != m["remove"]])
        mine = self.apps(config)
        if m.get("disallow") in mine:
            save(self.home, apps=[a for a in mine if a != m["disallow"]])
        if isinstance(m.get("allow"), str) and m["allow"] in self.start_menu and m["allow"] not in mine:  # a name from the page counts only if it is in the Start menu
            if why := refusal(m["allow"]):
                raise ToolError(f"SOVA never controls {self.start_menu[m['allow']]}, because {why}. It can still open it")
            save(self.home, apps=[*mine, m["allow"]])
        if m.get("browser") is True:
            open_browser(self.home)
        if isinstance(m.get("shortcut"), str):
            parse_shortcut(m["shortcut"])
            save(self.home, shortcut=m["shortcut"])
        if m.get("microphone") in ("", *self.microphones):
            save(self.home, microphone=m["microphone"])
        if m.get("model") in ("", *self.models):
            save(self.home, model=m["model"])

    def keep(self, company, address, name, key):
        """Save a key. The address of a known company is the one here, whatever the page says."""
        if company != "Other" and company not in [*keys.COMPANIES]:
            raise ToolError("Choose a company from the list")
        name = name.strip() if isinstance(name, str) and name.strip() else company
        if name.casefold() in [k.name.casefold() for k in keys.saved()]:
            raise ToolError(f"There is already a key named {plain(name)}. Give this one another name, or remove the other one first")
        keys.put(name, keys.COMPANIES.get(company, address), key)
        traces.end_pause(self.home, name, company == "Google Gemini")

    def drop(self, name):
        """Remove a key. What used it comes back to this computer, so that a later key with the same name is not used for it unasked."""
        keys.remove(name)
        config, back = settings(self.home), {"spoken": "on"}
        for need in needs.NEEDS:
            if config.get(f"{need}_key") == name:
                self.checks.pop(need, None)
                save(self.home, **{f"{need}_key": "", f"{need}_model": ""} | ({need: back.get(need, "local")} if needs.chosen(config, need) == "online" else {}))
        if name in needs.days(config):
            self.limit(name)

    def limit(self, name, day=""):
        """Calls a day for a key, None for no limit, nothing for SOVA's own number."""
        if day != "" and (name not in [k.name for k in keys.saved()] or day is not None and (type(day) is not int or not 1 <= day <= 100_000)):
            return
        now = needs.days(settings(self.home))
        now.pop(name, None)
        if day != "":
            now[name] = day
        save(self.home, limits=[f"{n} = {'no limit' if d is None else d}" for n, d in now.items()])

    def choose(self, need, m):
        """Who answers a need. The key is a name from the list, the model and the voice are what the user typed."""
        new = {}
        if m.get("by") in needs.NEEDS[need]:
            new[need] = m["by"]
        if m.get("key") in ("", *(k.name for k in keys.saved())):
            new[f"{need}_key"] = m["key"]
            if m["key"] != settings(self.home).get(f"{need}_key", ""):
                new[f"{need}_model"] = new[f"{need}_voice"] = ""  # another company has other names
        for what in ("model", "voice"):
            if isinstance(m.get(what), str):
                if not re.fullmatch(r"[!-~]([ -~]{0,198}[!-~])?|", text := m[what].strip()):
                    raise ToolError(f"This cannot be the name of a {what}. Copy it from the company's page")
                new[f"{need}_{what}"] = text
        if new:
            self.checks.pop(need, None)
            save(self.home, **new)

    def _check(self, need, mark):
        try:
            good, text = needs.check(self.home, need)
        except Exception as e:  # such as no loudspeaker
            traceback.print_exc()
            good, text = False, f"The check did not work ({type(e).__name__})"
        with self.lock:
            if self.checks.get(need) == "busy" and self.checking[need] is mark:  # not if the choice was changed meanwhile
                self.checks[need] = {"good": good, "text": text}
            self.draw()

    def add(self, path):
        """`path` comes from Windows' folder window."""
        if self.status != "off":
            return
        self.problem, now = None, settings(self.home).get("folders", [])
        real = Folders([path], protected=[self.home]).check(path)
        if real not in [Path(f).resolve() for f in now]:
            save(self.home, folders=[*now, str(real)])

    def start(self):
        if self.status != "off":
            return
        config = settings(self.home)
        if not config.get("folders"):
            raise ToolError("Add a folder first. SOVA works only in folders you choose")
        Folders(config["folders"])  # a folder that is gone would stop SOVA where nobody sees it
        parse_shortcut(config.get("shortcut", SHORTCUT))
        self.become("starting")
        self.jobs.put(True)

    def stop(self):
        if self.status in ("starting", "on"):
            self.become("stopping")
            if self.app:
                self.app.end()

    def leave(self):
        self.leaving = True
        self.window.do("hide")
        self.stop()
        self.jobs.put(None)

    # --- SOVA itself, on the main thread -------------------------------------

    def started(self, app):
        with self.lock:
            self.app, app.told, app.full = app, self.told, self.full
            if self.status == "stopping":  # Stop was pressed before there was anything to stop
                app.lines.put("closed")

    def told(self, news):
        if news == "ended":  # the page asks for the history again if it shows it
            return self.window.page(ended=True)
        if news.startswith("trouble "):
            with self.lock:
                need, _, why = news[8:].partition(" ")
                self.problem = f"{why.removesuffix('.')}. {INSTEAD[need]}, if there is one."
                return self.draw()
        problem = {"shortcut taken": "Another program already uses this shortcut. Stop SOVA, choose another one, then run it again.",
                   "no speech": "SOVA cannot hear you, because its speech model is missing or could not be loaded. Typing works: tap the shortcut."}.get(news) or (None if needs.ready(settings(self.home), "requests") or ollama() else without_a_model())
        with self.lock:
            self.problem = problem or self.problem
            if news == "ready" and self.status == "starting":
                self.status = "on"
            self.draw()

    def _find_models(self):
        with suppress(OSError, http.client.HTTPException, ValueError, KeyError):  # Ollama is off: the chosen model stays
            found = models()
            with self.lock:
                self.models = found
                self.draw()

    def work(self):
        with suppress(ToolError):  # tried again at the next start
            traces.tidy(self.home)
        try:
            found = microphones()
        except Exception:  # Windows' sound service is off: everything else still works
            traceback.print_exc()
            found = []
        with self.lock:
            self.microphones = found
            self.draw()
        try:
            there = start_menu()
        except Exception:
            traceback.print_exc()
            there = {}
        with self.lock:
            self.start_menu = there
            self.draw()
        threading.Thread(target=self._find_models, daemon=True).start()  # Run does not wait for it
        with suppress(ImportError):  # so that Run is quick. A real fault shows itself there
            from . import app
        while self.jobs.get() and not self.leaving:
            problem = None
            try:
                run(self.home, self.started)
                if self.status != "stopping":
                    problem = "SOVA stopped by itself. Press Run to start it again."
            except ToolError as e:
                problem = plain(e)
            except Exception as e:
                traceback.print_exc()
                problem = f"SOVA could not run ({type(e).__name__}). Details are in {self.home / 'app.log'}"
            with self.lock:
                self.app, self.full = None, False
                self.become("off", problem)
        self.window.close()


def main(home):
    user = ctypes.windll.user32
    home.mkdir(parents=True, exist_ok=True)
    with open(home / "app.lock", "w") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:  # it is open already, perhaps only as the icon near the clock
            user.AllowSetForegroundWindow(-1)
            user.PostMessageW(0xFFFF, user.RegisterWindowMessageW(call_sign(home)), 0, 0)
            return 0
        if sys.stderr is None:  # started from an icon
            sys.stdout = sys.stderr = open(home / "app.log", "w", encoding="utf-8", buffering=1)
        try:
            Desk(home).work()
        except Exception as e:
            traceback.print_exc()
            user.MessageBoxW(0, f"SOVA could not open: {e}", "SOVA", 0x10)
            return 1
    return 0


def icons():
    """Shortcuts on the desktop and in the Start menu, for this copy of the project."""
    project = Path(__file__).parent.parent
    values = {"SOVA_EXE": str(Path(sys.executable).with_name("pythonw.exe")), "SOVA_DIR": str(project), "SOVA_ICO": str(Path(__file__).parent / "window" / "sova.ico")}
    script = """$ErrorActionPreference = 'Stop'; $shell = New-Object -ComObject WScript.Shell
foreach ($place in 'Desktop', 'Programs') {
  $link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath($place)) 'SOVA.lnk'))
  $link.TargetPath = $env:SOVA_EXE; $link.Arguments = '-m sova.desk'; $link.WorkingDirectory = $env:SOVA_DIR; $link.IconLocation = $env:SOVA_ICO
  $link.Description = 'Speak or type, and approve on screen'; $link.Save(); $link.FullName
}"""
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], env=os.environ | values, capture_output=True, text=True)
    if done.returncode:
        raise ToolError(f"The icons could not be made: {done.stderr.strip()}")
    print(done.stdout.strip())
    return 0


if __name__ == "__main__":  # what the icons start
    sys.exit(main(HOME.resolve()))
