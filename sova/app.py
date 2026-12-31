"""`sova start`: joins the shortcut, the microphone, the assistant and the window."""
import json
import msvcrt
import queue
import threading
import time
import traceback
from contextlib import suppress

from PIL import ImageGrab

from . import traces
from .assistant import Assistant, is_stop
from .cli import open_session
from .config import agreed, settings
from .online import for_sova
from .planner import MODEL, QUOTED, Planner, mark, unmarked
from .safety import ToolError, plain
from .speech import Speaker
from .voice import Microphone, Recognizer, dead
from .window.program import Program, look, parse_shortcut

TAP = 0.25  # seconds; a shorter press opens the box to type in
STAY = 3.5  # seconds a finished line stays on screen
STAY_UNDO = 7  # and one with an Undo button


def marked(parts):
    """The words from the box: typed, pasted, typed, pasted and so on. The pasted ones are put between tags."""
    return "".join(mark(p) if n % 2 and p.strip() else p for n, p in enumerate(parts)).strip()


def in_parts(text):
    """The other way round, to show the box again."""
    parts, at = [], 0
    for hit in QUOTED.finditer(text):
        parts += [text[at:hit.start()], unmarked(hit[0])]
        at = hit.end()
    return [*parts, text[at:]]


def aloud(view):
    """What to say of a view, or None while SOVA is still working."""
    if not view:
        return None
    if ask := view.get("ask"):
        return view.get("say") or ". ".join(filter(None, (ask.get("title"), ask.get("text") if view.get("mark") == "error" else "")))
    return view["line"] if view.get("gone") else None


class Window(Program):
    """The pill, and the shortcut that calls it."""

    def __init__(self, home, shortcut, on_line):
        super().__init__(on_line, "page.html", home / "window", *parse_shortcut(shortcut))


class App:
    def __init__(self, home):
        self.home, self.told = home, lambda news: None  # whoever started SOVA can listen for "ready", "shortcut taken", "no speech" and "ended"
        config = settings(home)
        self.shortcut = config.get("shortcut", "ctrl+shift+space")
        self.lines, self.view, self._down, self._warm = queue.Queue(), None, 0.0, 0.0
        self._there, self._working = threading.Event(), None
        self.window = Window(home, self.shortcut, self._line)
        self.microphone = Microphone(config.get("microphone", ""))
        planner = Planner([], config.get("model") or MODEL)
        self._gate = None
        self.full = False  # Full control. The SOVA window sets it before SOVA runs
        self.assistant = Assistant(lambda: open_session(home, self.full), planner, self.reply, self.point, self.screen)
        with suppress(ToolError):  # tried again at the next start
            traces.tidy(home)
        self.connect()
        self.speaker = Speaker()
        self.assistant.ended = lambda: self.told("ended")
        self.recognizer = self._deaf = None  # the speech model, or why it could not be loaded
        self._ears = threading.Thread(target=self._load_speech, daemon=True)

    def connect(self):
        """Online only while the switch is on and the user agrees to the privacy page. Taking the agreement back also ends a call under way."""
        config, planner = settings(self.home), self.assistant.planner
        if config.get("online", "on") == "on" and agreed(config):
            self._gate = self._gate or for_sova(self.home / "online.db")
            planner.gate = self._gate
        else:
            planner.gate = None  # first, so that a request that starts now cannot go out
            self._gate and self._gate.cancel()

    # --- what is on screen ---------------------------------------------------

    def show(self, view):
        self.view = view
        self._draw(view)
        if view and view.get("gone"):
            threading.Timer(STAY_UNDO if view.get("undo") else STAY, lambda: self.view is view and self.show(None)).start()

    def reply(self, view):
        """From the assistant: shown, and also spoken if the user switched that on. Read each time, so the switch works at once."""
        self.show(view)
        with suppress(ToolError, OSError, UnicodeDecodeError):
            words = aloud(view)
            if (words or view and view.get("mark") == "thinking") and settings(self.home).get("spoken") == "on":
                self.speaker.say(words or "")  # saying nothing loads the voice, so that the answer does not wait for it

    def screen(self):
        """The main screen as it is now, without SOVA's own pill. Only in memory."""
        # shortcut: the main screen only, as the pill is there too. Let the user choose when people ask about a second one
        self.window.do("unseen on")
        try:
            time.sleep(0.1)  # Windows draws the screen once without the pill
            return ImageGrab.grab()
        except OSError:
            raise ToolError("Windows gave no picture of the screen. It may be locked") from None
        finally:
            self.window.do("unseen off")

    def _draw(self, view):
        working = bool(view) and view.get("mark") == "thinking"
        if working != self._working:
            self._working = working
            self.window.do(f"cursor work {'on' if working else 'off'}")
        self.window.page(view=view | {"full": True} if view and self.full else view)

    def _line(self, line):
        """From the window, on its reader thread."""
        if line == "cursor there":
            self._there.set()
        else:
            self.lines.put(line)

    def point(self, box, press=False, button=False):
        """Send SOVA's cursor to a place on the screen, so that the user sees what is used next. It waits for the cursor, but never long.
        For a `button` the cursor becomes an arrow, around a field it closes."""
        if press:
            self.window.do("cursor press")
        elif box is None:
            self.window.do("cursor home")
        else:
            self._there.clear()
            self.window.do(f"cursor {'click' if button else 'go'} " + " ".join(str(round(x)) for x in box))
            self._there.wait(1.5)

    def _say(self, line, mark="idle"):
        self.show({"line": line, "mark": mark, "gone": True})

    # --- the shortcut --------------------------------------------------------

    def press(self):
        self.speaker.hush()  # or the microphone would hear it
        self._down = time.perf_counter()
        try:
            self.microphone.start()
        except ToolError as e:
            return self._say(str(e), "error")
        if not self.assistant.deciding and time.monotonic() - self._warm > 60:
            self._warm = time.monotonic()
            threading.Thread(target=self.assistant.planner.warm, daemon=True).start()
        threading.Thread(target=self._listening, args=(self._down,), daemon=True).start()

    def _listening(self, press):
        """Say "Listening" only once sound is arriving, and not for a tap."""
        time.sleep(TAP)
        if not self.microphone.on or self._down != press:
            return
        card = {"ask": self.view["ask"]} if self.assistant.deciding and self.view and "ask" in self.view else {}
        self._draw({"line": "Listening", "mark": "listening", "stop": True, **card})
        while self.microphone.on and self._down == press:
            self.window.page(level=round(self.microphone.level, 2))
            time.sleep(0.05)

    def release(self, held):
        """`held` comes from the window program, which times the keys even while Python is busy."""
        if not self.microphone.on:
            return
        audio = self.microphone.stop()
        if held < TAP:
            if self.assistant.changing:  # the progress stays on screen; holding and saying "stop" still works
                return
            if self.assistant.deciding or self.view and "write" in self.view.get("ask", {}):
                self.window.do("focus")  # the card can then be used with Tab and Enter
            else:
                self.type("")
            return
        if dead(audio) and not self.assistant.deciding:
            return self._say(f"No sound from {self.microphone.device}")
        begin = time.perf_counter()
        if not self.assistant.deciding:
            self._draw({"line": "One moment", "mark": "thinking", "stop": True})
        if self._ears.ident:
            self._ears.join()
        if self._deaf:
            if self.assistant.deciding:
                return self.view and self._draw(self.view | {"line": self._cannot_hear(), "edit": False})
            return self._say(self._cannot_hear(), "error")
        text = self.recognizer.text(audio)
        heard = time.perf_counter() - begin
        if self.assistant.deciding and not is_stop(text, spoken=True):
            view = self.view
            return view and self._draw(view | {"line": "Please answer on screen. By voice you can only say stop.", "edit": False})
        if not text:
            return self._say("Nothing was heard")
        self.assistant.say(text, "spoken", heard)

    def type(self, text):
        self.show({"line": "", "mark": "idle", "typing": unmarked(text), "parts": in_parts(text)})
        self.window.do("focus")

    def _load_speech(self):
        """Takes seconds, so typing does not wait for it."""
        try:
            self.recognizer = Recognizer()
        except BaseException as e:
            traceback.print_exc()
            self._deaf = e
            self.lines.put("no speech")

    def _cannot_hear(self):
        return f"SOVA cannot hear you: no speech model. Tap {self.shortcut} to type"

    def _no_speech(self):
        """Typing still works. A card, the box or a running request stays on screen, and a press says it again."""
        if not self.view or self.view.get("gone"):
            self._say(self._cannot_hear(), "error")
        self.told("no speech")

    # --- the main loop -------------------------------------------------------

    def _message(self, m):
        """One click, key or typed line from the page."""
        self.speaker.hush()
        if "id" in m:
            self.window.do("unfocus")
            self.assistant.answer(m["id"], m.get("answer"))
        elif m.get("stop"):
            self.microphone.on and self.microphone.stop()
            self.assistant.stop()
        elif self.assistant.changing:
            return
        elif isinstance(m.get("text"), str):
            self.window.do("unfocus")
            self.assistant.say(m["text"])
        elif isinstance(m.get("parts"), list) and all(isinstance(p, str) for p in m["parts"]):
            self.window.do("unfocus")
            self.assistant.say(marked(m["parts"]))
        elif isinstance(m.get("edit"), str):
            self.assistant.interrupt()
            same = plain(unmarked(self.assistant.marked)) == m["edit"]  # so that what was pasted stays marked
            self.type(self.assistant.marked if same else m["edit"])

    def from_window(self, line):
        """A click on an entry of the history in the SOVA window."""
        what, _, value = line.partition(" ")
        if self.assistant.hands.locked():  # a request began meanwhile
            return
        self.speaker.hush()
        if what == "back":
            return self.assistant.put_back(int(value))
        self.assistant.stop(False)  # also a question that is still open, or the words would become its answer. The pill stays: hiding it would give the keyboard back after `type` took it
        self.type(json.loads(value))

    def _next(self):
        while True:
            try:
                return self.lines.get(timeout=0.5)  # Windows ignores Ctrl+C during a wait without an end
            except queue.Empty:
                pass

    def run(self):
        try:
            self._ears.start()
            try:
                self.microphone.prepare()
            except Exception:  # typing still works, and a press says what is wrong
                self.microphone.close()
            self.assistant.start()
            while (line := self._next()) != "closed":
                if line == "key down":
                    self.press()
                elif line.startswith("key up "):
                    self.release(int(line[7:]) / 1000)
                elif line.startswith("page "):
                    self._message(json.loads(line[5:]))
                elif line.startswith(("again ", "back ")):
                    self.from_window(line)
                elif line == "shortcut taken":
                    self.show({"line": "Shortcut in use", "mark": "error", "ask": {"id": "", "title": f"Another program already uses {self.shortcut}", "text": "Stop SOVA, choose another shortcut in its settings, then run it again."}})
                    self.told(line)
                elif line == "no speech":
                    self._no_speech()
                elif line == "ready":
                    look(self.window, settings(self.home))
                    self.told(line)
                    if self.view:  # an interrupted task may have asked before the window was there
                        self._draw(self.view)
                    elif self._deaf:
                        self._say(self._cannot_hear(), "error")
                    else:
                        self._say(f"Hold {self.shortcut} to talk, tap it to type")
            print("The window closed.")
            return 1
        except KeyboardInterrupt:
            return 0
        finally:
            self.assistant.quit()
            self.speaker.close()
            self.microphone.close()
            self.window.close()
            self.assistant.wait()
            self._gate and self._gate.db.close()
            self._ears.ident and self._ears.join()  # so that the next SOVA in this program does not load beside it


def run(home, started=lambda app: None):
    with open(home / "running.lock", "w") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)  # Windows frees it when SOVA ends, also after a crash
        except OSError:
            raise ToolError("SOVA is already running") from None
        app = App(home)
        started(app)
        return app.run()
