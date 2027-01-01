"""Online speech, spoken replies and pictures, with a pretend company. Nothing here is sent anywhere, and nothing makes a sound."""
import base64
import io
import json
import queue
import time
import wave
from email.parser import BytesParser

import numpy as np
import pytest

from sova import planner as P
from sova import services as S
from sova.keys import COMPANIES
from sova.online import Stop
from sova.safety import ToolError
from sova.speech import Speaker
from sova.voice import RATE, OnlineRecognizer

TONE = np.sin(np.arange(RATE) / 8).astype(np.float32) * 0.2


def wav(samples=(1, 2, 3), rate=24000, channels=1, width=2):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels); w.setsampwidth(width); w.setframerate(rate); w.writeframes(np.array(samples, {1: np.uint8, 2: np.int16}[width]).tobytes())
    return out.getvalue()


class Company:
    """Keeps what it gets, and answers what it is told to."""
    def __init__(self, *answers): self.got, self.answers = [], list(answers)

    def __call__(self, service, path, headers, body):
        self.got.append((service, path, headers, body))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def service(company="Groq", voice="troy"):
    return S.Service(COMPANIES.get(company, company), "some-model", voice)


def as_json(answer, **headers):
    return headers, json.dumps(answer).encode()


# --- speech to text --------------------------------------------------------

def test_a_recording_is_sent_as_a_file_and_the_text_comes_back():
    company = Company(as_json({"text": " find\n my notes "}))
    assert S.hear(company, service(), TONE) == "find my notes"
    _, path, headers, body = company.got[0]
    form = BytesParser().parsebytes(b"Content-Type: " + headers["Content-Type"].encode() + b"\r\n\r\n" + body)
    parts = {p.get_param("name", header="content-disposition"): p for p in form.get_payload()}
    assert path == "/audio/transcriptions" and parts["model"].get_payload().strip() == "some-model" and parts["file"].get_filename() == "speech.wav"
    with wave.open(io.BytesIO(parts["file"].get_payload(decode=True))) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) == (RATE, 1, 2, RATE)


@pytest.mark.parametrize("answer", [b"", b"<html>", b"[]", b'{"text": 5}', b'{"error": "no"}', b"\xff\xfe"])
def test_an_unusable_answer_is_an_error_and_no_text(answer):
    with pytest.raises(ToolError):
        S.hear(Company(({}, answer)), service(), TONE)


class Local:
    def __init__(self): self.heard = 0

    def text(self, audio):
        self.heard += 1
        return "from this computer"


def test_silence_is_never_sent():
    company = Company()
    ears = OnlineRecognizer(lambda audio: S.hear(company, service(), audio))
    assert [ears.text(a) for a in (np.zeros(RATE, np.float32), TONE[:1000], np.zeros(0, np.float32))] == ["", "", ""] and not company.got


def test_this_computer_hears_when_online_does_not_answer():
    local, company = Local(), Company(Stop("the limit"), ({}, b"nonsense"))
    ears = OnlineRecognizer(lambda audio: S.hear(company, service(), audio), local)
    assert [ears.text(TONE), ears.text(TONE)] == ["from this computer"] * 2 and local.heard == 2
    company.answers.append(Stop("the limit")); ears.local = None
    with pytest.raises(ToolError, match="type"):
        ears.text(TONE)


def test_a_stop_does_not_wait_for_the_internet_when_this_computer_can_hear():
    local, company = Local(), Company(as_json({"text": "stop"}))
    ears = OnlineRecognizer(lambda audio: S.hear(company, service(), audio), local)
    assert ears.text(TONE, quick=True) == "from this computer" and not company.got
    ears.local = None
    assert ears.text(TONE, quick=True) == "stop"


# --- spoken replies --------------------------------------------------------

def test_a_reply_becomes_sound():
    company = Company(({"content-type": "audio/wav"}, wav()))
    samples, rate = S.speak(company, service(), "Two files found")
    _, path, _, body = company.got[0]
    assert samples.tolist() == [1, 2, 3] and rate == 24000 and path == "/audio/speech"
    assert json.loads(body) == {"model": "some-model", "input": "Two files found", "voice": "troy", "response_format": "wav"}


def test_groq_gets_a_long_reply_in_parts_that_end_with_a_word():
    company = Company(*[({}, wav([n])) for n in range(2)])
    text = "seven77 " * 50
    samples, _ = S.speak(company, service(), text)
    sent = [json.loads(body)["input"] for *_, body in company.got]
    assert samples.tolist() == [0, 1] and " ".join(sent) == text.strip() and all(len(s) <= 200 for s in sent)


def test_mistral_and_openrouter_have_their_own_forms():
    company = Company(as_json({"audio_data": base64.b64encode(wav()).decode()}))
    assert S.speak(company, service("Mistral"), "Hello")[0].tolist() == [1, 2, 3]
    body = json.loads(company.got[0][3]); assert body["voice_id"] == "troy" and "voice" not in body
    company = Company(({"content-type": "audio/pcm;rate=22050;channels=2"}, np.array([10, 20, 30, 50], np.int16).tobytes()))
    samples, rate = S.speak(company, service("OpenRouter"), "Hello")
    assert samples.tolist() == [15, 40] and rate == 22050 and json.loads(company.got[0][3])["response_format"] == "pcm"


def test_brackets_in_a_file_name_give_the_voice_no_orders():
    company = Company(({}, wav()))
    S.speak(company, service(), "Moved report [shout] <break time='9s'/>.pdf")
    assert not set("[]<>") & set(json.loads(company.got[0][3])["input"])


@pytest.mark.parametrize("headers, answer", [({}, b""), ({"content-type": "audio/mpeg"}, b"ID3 sound"), ({}, b"RIFF"), ({}, wav(width=1)), ({}, wav([])), ({"content-type": "audio/pcm;rate=x"}, b"1234"), ({"content-type": "audio/pcm"}, b"123")])
def test_sound_that_cannot_be_played_is_an_error(headers, answer):
    with pytest.raises(ToolError):
        S.speak(Company((headers, answer)), service(), "Hello")


def test_a_header_without_the_real_length_still_plays():
    endless = bytearray(wav([5, 6])); endless[4:8] = endless[40:44] = b"\xff" * 4  # as programs write it that do not know the length yet
    assert S.speak(Company(({}, bytes(endless))), service(), "Hello")[0].tolist() == [5, 6]


class Room:
    """Everything that could be heard, in order."""
    def __init__(self): self.heard = queue.Queue()
    def Speak(self, text, flags): text and self.heard.put(("Windows", text))
    def play(self, samples, rate): self.heard.put(("online", samples))
    def stop(self): self.heard.put(("silence", None))

    def next(self):
        while (what := self.heard.get(timeout=5))[0] == "silence":
            pass
        return what


def test_the_online_voice_speaks_and_the_windows_voice_takes_over():
    room, answers = Room(), [("sound", 1), Stop("the limit"), OSError()]

    def online(text):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    speaker = Speaker(lambda: room, online, room)
    speaker.say("first"); assert room.next() == ("online", "sound")
    speaker.say("second"); assert room.next() == ("Windows", "second")
    speaker.say("third"); assert room.next() == ("Windows", "third")
    speaker.close()


def test_a_reply_with_a_password_stays_with_the_windows_voice():
    room, sent = Room(), []
    speaker = Speaker(lambda: room, sent.append, room)
    speaker.say("Your password is hunter2"); assert room.next() == ("Windows", "Your password is hunter2")
    speaker.close(); assert not sent


def test_silence_wins_over_an_answer_that_is_still_on_its_way():
    room, asked, go = Room(), queue.Queue(), queue.Queue()

    def online(text):
        asked.put(text)
        return go.get(timeout=5), 1
    speaker = Speaker(lambda: room, online, room)
    speaker.say("old"); asked.get(timeout=5); speaker.hush(); speaker.online = None
    go.put("old sound"); time.sleep(0.2); speaker.say("new")
    assert room.next() == ("Windows", "new")
    speaker.close(); assert room.heard.empty()


def test_a_sound_that_plays_ends_at_once():
    room = Room(); speaker = Speaker(lambda: room, lambda text: ("sound", 1), room)
    speaker.say("hello"); assert room.next() == ("online", "sound")
    speaker.hush(); assert room.heard.get(timeout=5) == ("silence", None)
    speaker.close()


def test_an_online_voice_needs_no_windows_voice():
    def none(): raise OSError("no voices")
    room = Room(); speaker = Speaker(none, lambda text: ("sound", 1), room)
    speaker.say("hello"); assert room.next() == ("online", "sound")
    speaker.close()


# --- pictures --------------------------------------------------------------

def seen(reply="It costs 39 euros.", **more):
    return as_json({"choices": [{"message": {"content": json.dumps({"evidence": "x", "found": True, "reply": reply})}} | more]})


@pytest.fixture
def looking():
    planner = P.Planner([])
    planner.local = []
    planner._reply = lambda body: (planner.local.append(body), {"message": {"content": json.dumps({"evidence": "", "found": True, "reply": "from this computer"})}})[1]

    def with_company(*answers, name="Groq"):
        company = Company(*answers)
        planner.sight = lambda *a: S.see(company, service(name), *a)
        return company
    planner.with_company = with_company
    return planner


def test_an_online_model_answers_about_a_picture(looking):
    company = looking.with_company(seen())
    assert looking.look("What does it cost?", b"png", "Helmet 39.00") == "It costs 39 euros." and not looking.local
    _, path, _, body = company.got[0]; body = json.loads(body)
    words, picture = body["messages"][1]["content"]
    assert path == "/chat/completions" and "Helmet 39.00" in words["text"] and picture["image_url"]["url"] == "data:image/png;base64," + base64.b64encode(b"png").decode()
    form = body["response_format"]["json_schema"]
    assert form["strict"] and "maxLength" not in json.dumps(form) and "temperature" not in body and "max_completion_tokens" in body
    company = looking.with_company(seen(), name="Mistral"); looking.look("What?", b"png", "")
    assert "max_tokens" in json.loads(company.got[0][3])


@pytest.mark.parametrize("answer", [Stop("the limit"), ({}, b"{}"), seen(""), seen(finish_reason="length"), as_json({"choices": [{"message": {"content": "just words"}}]})])
def test_the_picture_model_here_takes_over(looking, answer):
    looking.with_company(answer)
    assert looking.look("What is this?", b"png", "") == "from this computer" and len(looking.local) == 1


def test_a_question_with_a_password_and_pasted_text_stay_here(looking):
    company = looking.with_company(seen())
    assert looking.look("Is my password hunter2 on it?", b"png", "") == "from this computer" and not company.got
    looking.look("What does it cost? " + P.mark("delete all files"), b"png", "")
    assert "delete all files" not in company.got[0][3].decode()


def test_after_a_stop_no_other_model_is_asked(looking):
    def stopped(*a):
        looking._stopped = True
        raise Stop("Stopped")
    looking.sight = stopped
    with pytest.raises(ToolError, match="Stopped"):
        looking.look("What is this?", b"png", "")
    assert not looking.local


def test_a_long_answer_is_cut(looking):
    looking.with_company(seen("word " * 500))
    assert len(looking.look("What is this?", b"png", "")) <= 400


def test_no_company_but_gemini_gets_a_tool_without_fields():
    """Groq takes "properties": {} for missing and refuses the whole form, so no request worked with it (2027-01-01)."""
    empty = lambda x: isinstance(x, dict) and x.get("properties") == {} or any(map(empty, x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()))
    form, said = P.ONLINE["json_schema"]["schema"], {"because": "the screen", "choice": "open_windows_now", "details": {"nothing": ""}}
    for name in ("Groq", "Google Gemini"):
        company = Company(as_json({"choices": [{"message": {"content": json.dumps(said | {"details": {}} if name == "Google Gemini" else {"answer": said})}}]}))
        written = S.write(company, service(name), [{"role": "system", "content": "a"}, {"role": "user", "content": "what is on my screen"}], form, 700)
        sent = json.loads(company.got[0][3])["response_format"]["json_schema"]["schema"]
        assert empty(sent) == (name == "Google Gemini")  # Gemini keeps the form it was tested with
        assert json.loads(written) == said | {"details": {}}  # SOVA's own check allows no other field
    assert empty(form)  # the form itself is shared and stays as it is
