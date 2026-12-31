"""Spoken replies, with a voice that Windows already has. The text and the sound stay on this computer, unless the user chose an online voice."""
import queue
import threading
import traceback
from contextlib import suppress

VOICE = "Zira"  # part of its name. Without it, the voice Windows uses
LONGEST = 400  # characters in one reply; the screen shows the rest
ASYNC, PURGE, PLAIN = 1, 2, 16  # do not wait; stop what is being said; tags are text, not orders to the voice


def windows_voice():
    import comtypes.client  # loading it claims Windows' COM mode for the thread, so only on the speaker's own
    comtypes.CoInitialize()
    voice = comtypes.client.CreateObject("SAPI.SpVoice", dynamic=True)
    there = voice.GetVoices()
    for i in range(there.Count):
        if VOICE in there.Item(i).GetDescription():
            voice.Voice = there.Item(i)
            break
    return voice


class Player:
    """Sound from an online voice."""

    def play(self, samples, rate):
        import sounddevice
        sounddevice.play(samples, rate)  # does not wait

    def stop(self):
        import sounddevice
        sounddevice.stop()


class Speaker:
    def __init__(self, opened=windows_voice, online=None, player=None):
        """`online` makes (samples, rate) from a text. It may be changed at any time. Without it, or when it fails, the Windows voice speaks."""
        self._opened, self._lines, self._thread = opened, queue.Queue(), None
        self.online, self._player = online, player or Player()

    def say(self, text):
        """Speak this in place of whatever is being said."""
        if len(text) > LONGEST:
            text = text[:LONGEST].rsplit(" ", 1)[0]
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="speaker", daemon=True)
            self._thread.start()
        self._lines.put(text)

    def hush(self):
        if self._thread:
            self._lines.put("")

    def close(self):
        if self._thread:
            self.hush()
            self._lines.put(None)
            self._thread.join(2)

    def _run(self):
        try:
            voice = self._opened()
        except Exception:  # the reply is on screen as well
            traceback.print_exc()
            if not self.online:
                return
            voice = None
        turn, played = 0, False
        while (line := self._lines.get()) is not None:
            if isinstance(line, tuple):  # an online voice is done
                made_for, line, sound = line
                if made_for != turn:  # something newer was said, or the user wants silence
                    continue
                with suppress(Exception):
                    if sound:
                        self._player.play(*sound)
                        played = True
                        continue
            else:
                turn += 1
                if played:
                    with suppress(Exception):
                        self._player.stop()
                    played = False
                online = self.online
                if line and online and _may_leave(line):
                    threading.Thread(target=self._fetch, args=(online, turn, line), daemon=True).start()  # so that silence never waits for the internet
                    line = ""
            with suppress(Exception):  # no speakers right now
                voice and voice.Speak(line, ASYNC | PURGE | PLAIN)

    def _fetch(self, online, turn, line):
        sound = None
        with suppress(Exception):  # the Windows voice speaks instead
            sound = online(line)
        self._lines.put((turn, line, sound))


def _may_leave(text):
    from .acting import keepable  # it needs the planner, which is large
    return keepable(text)
