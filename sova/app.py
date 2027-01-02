"""`sova start`: joins the shortcut, the microphone, the assistant and the window."""
import json
import msvcrt
import queue
import threading
import time
import traceback
from contextlib import suppress

from PIL import ImageGrab

from . import loop, needs, online, services, traces
from .assistant import Assistant, is_stop
from .cli import open_session
from .config import settings
from .online import PATIENCE, for_sova
from .planner import MODEL, QUOTED, Planner, mark, unmarked
from .safety import ToolError, plain
from .speech import Speaker
from .voice import Microphone, OnlineRecognizer, Recognizer, dead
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
        self.home, self.told = home, lambda news: None  # whoever started SOVA can listen for "ready", "shortcut taken", "no speech", "ended" and "trouble ..."
        config = settings(home)
        self.shortcut = config.get("shortcut", "ctrl+shift+space")
        self.lines, self.view, self._down, self._warm = queue.Queue(), None, 0.0, 0.0
        self._there, self._working = threading.Event(), None
        self.window = Window(home, self.shortcut, self._line)
        self.microphone = Microphone(config.get("microphone", ""))
        planner = Planner([], config.get("model") or MODEL)
        self._gates, self._services, self._speech = {}, {}, "local"  # for each need that goes online
        self._reply_no = 0  # goes up with each spoken reply and each silence
        self._hearing = False  # a recording is on its way to an online model
        self.full = False  # Full control. The SOVA window sets it before SOVA runs
        self.assistant = Assistant(lambda: open_session(home, self.full), planner, self.reply, self.point, self.screen)
        with suppress(ToolError):  # tried again at the next start
            traces.tidy(home)
        self.speaker = Speaker()
        self.connect()
        self.assistant.ended, self._said = self._ended, set()
        self.recognizer = self._deaf = None  # the speech model, or why it could not be loaded
        self._ears = threading.Thread(target=self._load_speech, daemon=True)

    def connect(self):
        """Each need goes online only while the switch is on, the user agrees to the privacy page and chose it. Taking that back also ends a call under way."""
        config, planner, gates, there, wrong = settings(self.home), self.assistant.planner, {}, {}, {}
        for need in needs.NEEDS:
            if needs.goes(config, need):
                try:
                    there[need] = needs.service(config, need)  # None: Google Gemini, with the key from the file
                except ToolError as e:
                    wrong[need] = str(e)
                    continue
                wait, patience = (loop.WAIT, loop.PATIENCE) if need == "windows" else (0, 20 if need == "pictures" else PATIENCE)
                gates[need] = self._gates.get(need) or for_sova(self.home / "online.db", wait, patience, what=need)
        self._gates |= gates
        self._services = there  # first, so that nothing that starts now can go out
        planner.gate, planner.service, planner.eyes = gates.get("requests"), there.get("requests"), gates.get("pictures")
        self.assistant.guide = loop.Guide(gates["windows"], there["windows"]) if "windows" in gates else None
        planner.sight = "pictures" in gates and (lambda *asked: self._over("pictures", services.see, *asked)) or None
        planner.unready = wrong.get("requests", "")
        planner.off = {need: f"{what} switched off in SOVA's settings" for need, what in (("requests", "Requests are"), ("pictures", "Questions about pictures are")) if needs.chosen(config, need) == "off"}
        self.speaker.online = self._speak if "spoken" in gates else None
        self._speech = "off" if needs.chosen(config, "speech") == "off" else "online" if "speech" in gates else "local"
        for need, gate in self._gates.items():
            if need not in gates:
                gate.cancel()

    def _over(self, need, do, *asked):
        """One call, or a few that belong together, for speech, spoken replies or a picture."""
        gate = self._gates[need]
        gate.new_task()
        service = self._services.get(need)  # after new_task: a switch-off from here on ends the call
        if not service:
            raise online.Stop("Online was switched off meanwhile")
        if need == "pictures" and self.assistant.planner._stopped:  # new_task forgot it
            raise online.Stopped("Stopped")
        try:
            return do(gate.call, service, *asked)
        except online.Stop as e:
            self._trouble(need, e)
            raise

    def _speak(self, text):
        """The sound of a reply. A long one takes several calls, and none goes out once the user wants silence or something newer is said."""
        self._reply_no += 1
        mine = self._reply_no

        def do(call, service, text):
            def ask(*what):
                if mine != self._reply_no:
                    raise online.Stopped("Stopped")
                return call(*what)
            return services.speak(ask, service, text)
        return self._over("spoken", do, text)

    def _hush(self):
        self._reply_no += 1
        self.speaker.hush()

    def _trouble(self, need, why):
        """Something else takes over, so the user hears about it: once, not after every request."""
        if not isinstance(why, online.Stopped) and str(why) not in ("", "Stopped") and (need, str(why)) not in self._said:
            self._said.add((need, str(why)))
            self.told(f"trouble {need} {why}")

    def _ended(self):
        self.told("ended")
        self._trouble("requests", self.assistant.planner.trouble)

    def end(self):
        """From the SOVA window. A recording under way is not waited for."""
        self._stop_hearing()
        self.lines.put("closed")

    def _stop_hearing(self):
        if self._hearing and (gate := self._gates.get("speech")):
            gate.cancel()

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
            if (words or view and view.get("mark") == "thinking") and settings(self.home).get("spoken") in ("on", "online"):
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
            if self._hearing and (line == "closed" or line.startswith("page ") and json.loads(line[5:]).get("stop")):
                self._stop_hearing()  # the main loop waits for the words, so it could not hear this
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
        self._hush()  # or the microphone would hear it
        self._down = time.perf_counter()
        if self._speech == "off":
            return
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
        if self._speech != "off":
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
        if self._speech == "off":
            return self._unheard()
        if dead(audio) and not self.assistant.deciding:
            return self._say(f"No sound from {self.microphone.device}")
        begin = time.perf_counter()
        if not self.assistant.deciding:
            self._draw({"line": "One moment", "mark": "thinking", "stop": True})
        try:
            if self._speech == "online":
                self._hearing = True
                quick = self.assistant.deciding or self.assistant.changing or self.assistant.hands.locked()  # it may be "stop"
                text = OnlineRecognizer(lambda sound: self._over("speech", services.hear, sound), self.recognizer).text(audio, quick)
            else:
                if self._ears.ident:
                    self._ears.join()
                if self._deaf:
                    return self._unheard()
                text = self.recognizer.text(audio)
        except online.Stopped:
            return self._draw(self.view)  # as it was before. If it was a click on stop, that comes next
        except ToolError as e:
            return self._unheard(str(e))
        finally:
            self._hearing = False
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

    def _unheard(self, why=""):
        why = why or self._cannot_hear()
        if self.assistant.deciding:
            return self.view and self._draw(self.view | {"line": why, "edit": False})
        self._say(why, "error")

    def _load_speech(self):
        """Takes seconds, so typing does not wait for it. For online speech this model is only the one that takes over."""
        if self._speech == "off":
            return
        try:
            self.recognizer = Recognizer()
        except BaseException as e:
            traceback.print_exc()
            self._deaf = e
            if self._speech == "local":
                self.lines.put("no speech")

    def _cannot_hear(self):
        return f"Speech is switched off in SOVA's settings. Tap {self.shortcut} to type" if self._speech == "off" else f"SOVA cannot hear you: no speech model. Tap {self.shortcut} to type"

    def _no_speech(self):
        """Typing still works. A card, the box or a running request stays on screen, and a press says it again."""
        if not self.view or self.view.get("gone"):
            self._say(self._cannot_hear(), "error")
        self.told("no speech")

    # --- the main loop -------------------------------------------------------

    def _message(self, m):
        """One click, key or typed line from the page."""
        self._hush()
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
        self._hush()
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
                    elif self._deaf and self._speech == "local":
                        self._say(self._cannot_hear(), "error")
                    elif self._speech == "off":
                        self._say(f"Tap {self.shortcut} to type")
                    else:
                        self._say(f"Hold {self.shortcut} to talk, tap it to type")
            print("The window closed.")
            return 1
        except KeyboardInterrupt:
            return 0
        finally:
            self.assistant.quit()
            self._reply_no += 1
            self.speaker.close()
            self.microphone.close()
            self.window.close()
            self.assistant.wait()
            for gate in self._gates.values():
                gate.db.close()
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
