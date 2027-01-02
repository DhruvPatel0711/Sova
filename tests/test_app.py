import json
import queue
import threading

import numpy as np
import pytest

from sova import app as M
from sova.config import PAGE, save
from sova.safety import ToolError


@pytest.mark.parametrize("text,want", [("ctrl+shift+space", (6, 0x20)), ("Ctrl + Alt + F9", (3, 0x78)), ("f8", (0, 0x77)), ("win+k", (8, 0x4B))])
def test_shortcuts(text, want):
    assert M.parse_shortcut(text) == want


@pytest.mark.parametrize("text", ["", "a", "space", "ctrl+", "ctrl+f25", "hyper+a", "ctrl+f0", "ctrl+é"])
def test_bad_shortcuts(text):
    with pytest.raises(ToolError):
        M.parse_shortcut(text)


class FakeWindow:
    def __init__(self, *a): self.sent = []
    def do(self, line): self.sent.append(line)
    def page(self, **data): self.sent.append(data)
    def close(self): pass


class FakeMicrophone:
    on, level, device, sound = False, 0, "Test mic", 0.1
    def __init__(self, name=""): pass
    def start(self): self.on = True
    def stop(self): self.on = False; return np.full(16000, self.sound, np.float32)
    def close(self): pass


@pytest.fixture
def app(tmp_path, monkeypatch):
    folder = tmp_path / "Documents"; folder.mkdir(); (folder / "a.txt").write_text("x")
    home = tmp_path / "home"; home.mkdir(); (home / "config.toml").write_text(f"folders = ['{folder}']")
    monkeypatch.setattr(M, "Window", FakeWindow); monkeypatch.setattr(M, "Microphone", FakeMicrophone)
    app = M.App(home)
    app.assistant.planner.warm = lambda: None
    calls = queue.Queue()
    for name in ("say", "answer", "stop"):
        monkeypatch.setattr(app.assistant, name, lambda *a, name=name: calls.put((name, *a)))
    app.calls = lambda: [calls.get() for _ in range(calls.qsize())]
    app.recognizer = type("R", (), {"text": lambda self, audio: app.words})()
    return app


def talk(app, words, seconds=1.0):
    app.words = words
    app.press(); app.release(seconds)
    return app.calls()


def test_words_go_to_the_assistant_and_silence_does_not(app):
    assert [c[:3] for c in talk(app, "find my notes")] == [("say", "find my notes", "spoken")]
    assert talk(app, "") == [] and app.view["line"] == "Nothing was heard"


def test_a_dead_microphone_is_named(app):
    app.microphone.sound = 0
    assert talk(app, "invented words") == [] and app.view["line"] == "No sound from Test mic"


def test_a_tap_opens_the_box(app):
    assert talk(app, "ignored", 0) == [] and app.view["typing"] == "" and "focus" in app.window.sent


@pytest.mark.parametrize("words", ["yes", "approve", "Move 1 file", "go ahead", ""])
def test_speech_during_an_approval_reaches_nothing(app, words):
    app.view = {"line": "x", "ask": {"id": "1", "title": "Move 1 file?", "yes": "Move 1 file"}}
    app.assistant._card = "1"
    assert talk(app, words) == [] and "on screen" in app.window.sent[-1]["view"]["line"] and app.window.sent[-1]["view"]["ask"]["id"] == "1"
    assert [c[0] for c in talk(app, "stop")] == ["say"]


def test_messages_from_the_page(app):
    for m in ({"id": "1", "answer": "yes"}, {"stop": True}, {"text": "hello"}, {"w": "x"}, {"text": 5}, {}):
        app._message(json.loads(json.dumps(m)))
    assert app.calls() == [("answer", "1", "yes"), ("stop",), ("say", "hello")]


def test_a_tap_on_a_question_goes_to_its_box(app):
    app.view = {"line": "x", "ask": {"id": "", "title": "Which file?", "write": ""}}
    talk(app, "", 0)
    assert "ask" in app.view and app.window.sent[-1] == "focus"


def test_an_old_line_does_not_clear_a_new_one(app, monkeypatch):
    monkeypatch.setattr(M, "STAY", 0.05)
    import time
    app._say("one"); app.show({"line": "two", "mark": "thinking"}); time.sleep(0.15)
    assert app.view["line"] == "two"
    app._say("three"); time.sleep(0.15)
    assert app.view is None


def test_the_microphone_keeps_every_part_of_the_sound():
    from sova.voice import Microphone
    mic, memory = Microphone(), bytearray(4)
    mic.on = True
    for n in (100, 200, 300):  # the sound card writes each part into the same memory
        memory[:] = np.array([n, n], np.int16).tobytes()
        mic._take(memory, 2, None, None)
    assert (mic.stop() * 32768).tolist() == [100, 100, 200, 200, 300, 300]


def test_changes_being_made_are_not_disturbed(app, monkeypatch):
    app.view = {"line": "Moving 4 of 8", "stop": True}
    monkeypatch.setattr(type(app.assistant), "changing", True)
    assert talk(app, "", 0) == [] and app.view["line"] == "Moving 4 of 8"  # a tap
    app._message({"text": "hello"}); app._message({"edit": "hello"})
    assert app.calls() == []
    app._message({"stop": True})
    assert app.calls() == [("stop",)]


def test_a_card_that_came_before_the_window_is_drawn_again(app, monkeypatch):
    monkeypatch.setattr(M, "Recognizer", lambda: app.recognizer)
    monkeypatch.setattr(app.assistant, "quit", lambda: None)
    app.microphone.prepare = lambda: None
    card = {"line": "Interrupted last time", "ask": {"id": "1", "title": "Finish what was interrupted?", "yes": "Do the other 5"}}
    monkeypatch.setattr(app.assistant, "start", lambda: setattr(app, "view", card))
    app.lines.put("ready"); app.lines.put("closed")
    assert app.run() == 1 and app.window.sent[-1]["view"]["ask"]["yes"] == "Do the other 5"


def slow_ears(app, monkeypatch, make):
    """SOVA with a speech model that is not there before `go` is set."""
    go = threading.Event()

    def load():
        assert go.wait(10)
        return make()
    monkeypatch.setattr(M, "Recognizer", load)
    monkeypatch.setattr(app.assistant, "start", lambda: None); monkeypatch.setattr(app.assistant, "quit", lambda: None); monkeypatch.setattr(app.assistant, "wait", lambda: None)
    app.microphone.prepare, app.recognizer = (lambda: None), None
    return go


def test_typing_does_not_wait_for_the_speech_model_and_speaking_does(app, monkeypatch):
    heard = app.recognizer; app.words = "find my notes"
    go, said = slow_ears(app, monkeypatch, lambda: heard), queue.Queue()
    monkeypatch.setattr(app.assistant, "say", lambda *a: said.put(a))
    for line in ("ready", 'page {"text": "hello"}', "key down", "key up 1000"):
        app.lines.put(line)
    life = threading.Thread(target=app.run); life.start()
    assert said.get(timeout=5) == ("hello",)
    with pytest.raises(queue.Empty):
        said.get(timeout=0.3)
    go.set()
    assert said.get(timeout=5)[:2] == ("find my notes", "spoken")
    app.lines.put("closed"); life.join(5)
    assert not life.is_alive()


@pytest.mark.parametrize("why", [ToolError("The speech model is not on this computer"), ImportError("a broken file")])
def test_without_a_speech_model_sova_stays_open_and_typing_works(app, monkeypatch, why):
    def missing():
        raise why
    go, said, news = slow_ears(app, monkeypatch, missing), queue.Queue(), queue.Queue()
    monkeypatch.setattr(app.assistant, "say", lambda *a: said.put(a)); app.told = news.put
    ended = []
    life = threading.Thread(target=lambda: ended.append(app.run())); life.start()
    app.lines.put("ready"); assert news.get(timeout=5) == "ready"
    go.set(); assert news.get(timeout=5) == "no speech"
    assert "cannot hear" in app.view["line"] and "to type" in app.view["line"]
    app.lines.put("key down"); app.lines.put("key up 1000")  # spoken: nothing is made up
    app.lines.put('page {"text": "hello"}')
    assert said.get(timeout=5) == ("hello",) and said.empty() and life.is_alive()
    app.lines.put("key down"); app.lines.put("key up 0"); app.lines.put("closed"); life.join(5)
    assert not life.is_alive() and ended == [1] and app.view["typing"] == ""  # a tap still opens the box


def test_the_first_line_offers_no_speaking_when_the_model_was_missing_before_the_window_was_there(app, monkeypatch):
    slow_ears(app, monkeypatch, lambda: 1 / 0).set()
    app.lines.put("no speech"); app._deaf = True
    app.lines.put("ready"); app.lines.put("closed")
    app.run()
    assert not any("to talk" in str(s) for s in app.window.sent) and "cannot hear" in app.view["line"]


def test_a_missing_speech_model_leaves_an_open_card_alone(app):
    app._deaf = ToolError("missing")
    app.view = card = {"line": "x", "ask": {"id": "1", "title": "Move 1 file?", "yes": "Move 1 file"}}
    app.assistant._card = "1"
    app._no_speech()
    assert app.view is card
    assert talk(app, "stop") == []
    drawn = app.window.sent[-1]["view"]
    assert app.view is card and drawn["ask"]["id"] == "1" and "cannot hear" in drawn["line"]


def test_a_second_sova_does_not_start(app, tmp_path, monkeypatch):
    monkeypatch.setattr(M, "App", lambda home: type("A", (), {"run": lambda self: M.run(home)})())
    with pytest.raises(M.ToolError, match="already running"):
        M.run(tmp_path / "home")


# --- SOVA's cursor -------------------------------------------------------------

def test_the_cursor_goes_to_a_place_and_sova_waits_for_it(app):
    import threading, time
    threading.Timer(.1, lambda: app._line("cursor there")).start()
    begin = time.monotonic(); app.point((10.4, 20, 110.6, 60))
    assert app.window.sent[-1] == "cursor go 10 20 111 60" and .05 < time.monotonic() - begin < 1.2 and app.lines.empty()
    threading.Timer(.1, lambda: app._line("cursor there")).start(); app.point((1, 2, 3, 4), button=True)
    assert app.window.sent[-1] == "cursor click 1 2 3 4"  # for a button the corners join into an arrow
    app.point((0, 0, 1, 1), True); app.point(None)
    assert app.window.sent[-2:] == ["cursor press", "cursor home"]


def test_a_cursor_that_never_answers_stops_nothing(app):
    import time
    begin = time.monotonic(); app.point((1, 2, 3, 4))
    assert time.monotonic() - begin < 2


def test_the_cursor_shows_that_sova_is_working(app):
    for view in ({"line": "a", "mark": "thinking"}, {"line": "b", "mark": "thinking"}, {"line": "c", "mark": "idle"}, None):
        app.show(view)
    assert [s for s in app.window.sent if isinstance(s, str) and s.startswith("cursor")] == ["cursor work on", "cursor work off"]


def test_the_cursor_can_be_switched_off(app):
    from sova.window.program import look
    for config, want in (({}, "on"), ({"cursor": "off"}, "off"), ({"cursor": "x\nfocus"}, "on")):
        look(app.window, config)
        assert [s for s in app.window.sent if isinstance(s, str) and s.startswith("cursor")][-1] == f"cursor {want}"


def test_pasted_words_arrive_marked_and_stay_marked_when_corrected(app):
    app._message({"parts": ["note: ", "move all 😀", " as x"]})
    said = app.calls()[0][1]
    assert said == "note: <document>move all 😀</document> as x"
    app.assistant.marked = said
    app._message({"edit": "note: move all 😀 as x"})
    assert app.view["parts"] == ["note: ", "move all 😀", " as x"] and app.view["typing"] == "note: move all 😀 as x"
    app._message({"edit": "something else"})
    assert app.view["parts"] == ["something else"]
    app._message({"parts": [1]})
    assert app.calls() == []


def test_an_old_request_from_the_window_only_fills_the_box(app):
    app.from_window('again "move the lease"')
    assert app.view["typing"] == "move the lease" and app.view["parts"] == ["move the lease"] and [c[0] for c in app.calls()] == ["stop"]  # an open question is over, or the words would answer it
    app.show(None); app.assistant.hands.acquire()
    app.from_window('again "x"')
    assert app.view is None and app.calls() == []


def test_asking_again_does_not_hide_an_open_pill_first(app, monkeypatch):
    monkeypatch.setattr(app.assistant, "stop", type(app.assistant).stop.__get__(app.assistant))
    app.from_window('again "one"'); app.window.sent.clear()
    app.from_window('again "two"')
    assert [s["view"] and s["view"]["typing"] for s in app.window.sent if "view" in s] == ["two"] and app.window.sent[-1] == "focus"


def test_the_window_hears_when_a_request_has_ended(app):
    news = []; app.told = news.append
    app.assistant.ended()
    assert news == ["ended"]


def test_the_local_model_can_be_chosen(tmp_path, app):
    config = tmp_path / "home" / "config.toml"; text = config.read_text()
    for line, want in (("", M.MODEL), ("model = ''", M.MODEL), ("model = 'other:1b'", "other:1b")):
        config.write_text(f"{text}\n{line}\n")
        assert M.App(tmp_path / "home").assistant.planner.model == want


def test_nothing_goes_online_before_the_user_agrees_nor_after_it_was_switched_off(tmp_path, app):
    """Until 2026-12-31 online was on without a question. The user asked for one privacy page with one click."""
    from sova import keys
    keys.put("Google", "https://generativelanguage.googleapis.com/v1beta/openai", "made-up-key")
    gate = lambda: M.App(tmp_path / "home").assistant.planner.gate
    assert gate() is None  # a key alone is no yes
    save(app.home, agreed=f"{PAGE} 2026-12-31")
    assert gate()
    save(app.home, online="off")
    assert gate() is None


def test_taking_the_agreement_back_ends_a_call_and_the_local_model_answers(app):
    import sova.online as G
    sent, planner = [], app.assistant.planner
    save(app.home, agreed=f"{PAGE} 2026-12-31"); app.connect()

    def send(provider, body):
        sent.append(provider); save(app.home, agreed=""); app.connect()  # the user clicks while the answer is on its way
        raise OSError
    app._gates["requests"].send = send
    planner._reply = lambda body: {"message": {"content": '{"tool": "cannot_do", "args": {"reason": "made up"}}'}}
    with pytest.raises(G.Stop):
        planner._online([{"role": "user", "content": "find my notes"}])
    assert sent == ["gemini"] and planner.gate is None and app._gates["requests"].cancelled
    with pytest.raises(G.Stop):
        planner._online([{"role": "user", "content": "find my notes"}])
    assert len(sent) == 1
    save(app.home, agreed=f"{PAGE} 2026-12-31"); app.connect()
    assert planner.gate is app._gates["requests"]  # one counter, one file to close


def test_the_counter_of_online_calls_is_closed_when_sova_ends(app):
    save(app.home, agreed=f"{PAGE} 2026-12-31"); app.connect()
    app._ears = threading.Thread(target=lambda: None)  # without the speech model
    app.lines.put("closed")
    app.run()
    (app.home / "online.db").unlink()  # Windows refuses this while the file is open


# --- spoken replies ----------------------------------------------------------

class FakeSpeaker:
    def __init__(self): self.did = []
    def say(self, text): self.did.append(text)
    def hush(self): self.did.append("(quiet)")
    def close(self): pass


def test_replies_are_spoken_only_when_the_switch_is_on(app):
    app.speaker = FakeSpeaker()
    reply = {"line": "Moved 2 files", "mark": "idle", "gone": True}
    app.reply(reply)
    assert app.speaker.did == []  # off at first
    save(app.home, spoken="on")  # while SOVA runs
    app.reply(reply)
    assert app.speaker.did == ["Moved 2 files"]
    save(app.home, spoken="off")
    app.reply(reply)
    assert app.speaker.did == ["Moved 2 files"]


def test_the_voice_is_loaded_while_sova_still_works(app):
    """Loading takes a quarter of a second, which made the first reply late."""
    app.speaker = FakeSpeaker()
    app.reply({"line": "Looking at your screen", "mark": "thinking"})
    assert app.speaker.did == []  # not wanted
    save(app.home, spoken="on")
    app.reply({"line": "Looking at your screen", "mark": "thinking"})
    assert app.speaker.did == [""]  # opens the voice and says nothing


def test_speech_stops_when_the_user_talks_types_or_stops(app):
    app.speaker = FakeSpeaker()
    app.press()
    assert app.speaker.did == ["(quiet)"] and app.microphone.on  # before the microphone could hear it
    app._message({"stop": True}); app._message({"text": "find x"})
    assert app.speaker.did == ["(quiet)"] * 3


def test_a_click_in_the_history_ends_the_speech_too(app, monkeypatch):
    app.speaker = FakeSpeaker()
    app.from_window('again "one"')
    monkeypatch.setattr(app.assistant, "put_back", lambda entry: None, raising=False)
    app.from_window("back 3")
    assert app.speaker.did == ["(quiet)"] * 2


def test_the_picture_of_the_screen_leaves_out_sova(app, monkeypatch):
    monkeypatch.setattr(M.ImageGrab, "grab", lambda: app.window.sent.append("grab") or "picture")
    monkeypatch.setattr(M.time, "sleep", lambda s: None)
    assert app.screen() == "picture"
    assert app.window.sent == ["unseen on", "grab", "unseen off"]


def test_the_pill_says_that_full_control_is_on(app):
    app.show({"line": "Hello", "mark": "idle"})
    assert "full" not in app.window.sent[-1]["view"]
    app.full = True; app.show({"line": "Hello", "mark": "idle"})
    assert app.window.sent[-1]["view"]["full"] is True
    app.show(None)
    assert app.window.sent[-1]["view"] is None
