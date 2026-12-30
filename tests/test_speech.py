"""Spoken replies. No test here makes a sound: the voice is a fake, or writes to memory."""
import queue
import time

import pytest

from sova import app as M
from sova import speech
from sova.speech import Speaker


class FakeVoice:
    def __init__(self): self.said = queue.Queue()
    def Speak(self, text, flags): self.said.put((text, flags))


def test_a_reply_is_spoken_as_plain_text_and_replaces_the_one_before():
    voice = FakeVoice()
    speaker = Speaker(lambda: voice)
    speaker.say("<rate speed='-9'/>Two files found")
    text, flags = voice.said.get(timeout=5)
    assert text == "<rate speed='-9'/>Two files found"
    assert flags == speech.ASYNC | speech.PURGE | speech.PLAIN  # tags from a picture or a file name are read out, never obeyed
    speaker.hush()
    assert voice.said.get(timeout=5)[0] == ""
    speaker.close()


def test_long_text_ends_after_a_whole_word():
    voice = FakeVoice()
    speaker = Speaker(lambda: voice)
    speaker.say("word " * 500)
    said = voice.said.get(timeout=5)[0]
    assert len(said) <= speech.LONGEST and said.endswith("word")
    speaker.close()


def test_silence_needs_no_voice_and_a_missing_voice_breaks_nothing():
    opened = []
    quiet = Speaker(lambda: opened.append(1))
    quiet.hush(); quiet.close()
    assert not opened

    def none():
        raise OSError("no speakers")
    broken = Speaker(none)
    broken.say("hello"); broken.close()


def test_windows_makes_the_speech_within_a_second():
    """Into memory. How long the speakers need after that is not part of it."""
    done = queue.Queue()

    class ToMemory:
        def __init__(self):
            import comtypes.client
            self.voice = speech.windows_voice()
            self.memory = comtypes.client.CreateObject("SAPI.SpMemoryStream", dynamic=True)
            self.voice.AudioOutputStream = self.memory

        def Speak(self, text, flags):
            self.voice.Speak(text, flags & ~speech.ASYNC)
            done.put(len(bytes(self.memory.GetData())))

    speaker = Speaker(ToMemory)
    begin = time.perf_counter()
    speaker.say("The electricity bill is due on 14 March.")
    assert done.get(timeout=20) > 10_000 and time.perf_counter() - begin < 5
    begin = time.perf_counter()
    speaker.say("The helmet costs 39 euros.")
    done.get(timeout=20)
    assert time.perf_counter() - begin < 1
    speaker.close()


@pytest.mark.parametrize("view, words", [
    (None, None),
    ({"line": "Looking", "mark": "thinking", "stop": True}, None),
    ({"line": "Moved 2 files", "mark": "idle", "gone": True}, "Moved 2 files"),
    ({"line": "find x", "mark": "idle", "ask": {"id": "", "title": "2 files found"}}, "2 files found"),
    ({"line": "move x", "mark": "idle", "stop": True, "ask": {"id": "a1", "title": "Move 2 files?"}}, "Move 2 files?"),
    ({"line": "x", "mark": "error", "ask": {"id": "", "title": "That did not work", "text": "No file called x was found"}}, "That did not work. No file called x was found"),
    ({"line": "x", "mark": "idle", "say": "It costs 39 euros.", "ask": {"id": "", "title": "From your screen"}}, "It costs 39 euros."),
])
def test_what_is_spoken(view, words):
    assert M.aloud(view) == words
