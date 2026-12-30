"""Spoken replies, with a voice that Windows already has. The text and the sound stay on this computer."""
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


class Speaker:
    def __init__(self, opened=windows_voice):
        self._opened, self._lines, self._thread = opened, queue.Queue(), None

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
            return
        while (line := self._lines.get()) is not None:
            with suppress(Exception):  # no speakers right now
                voice.Speak(line, ASYNC | PURGE | PLAIN)
