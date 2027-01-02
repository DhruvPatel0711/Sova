"""Each need goes to the company the user chose for it, and only then. A pretend company stands in for the internet."""
import base64
import io
import json
import threading
import time
import wave

import numpy as np
import pytest

from sova import acting, keys, needs, online
from sova import app as M
from sova import planner as P
from sova.config import PAGE, save, settings
from sova.keys import COMPANIES
from sova.safety import ToolError
from tests.test_app import FakeMicrophone, FakeWindow

AGREED = f"{PAGE} 2026-12-31"
VOLUME = {"because": "", "choice": "set_volume", "details": {"how": "to a number", "percent": 30}}
SAY = [{"role": "user", "content": "set the volume to 30"}]


def sound():
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\1\0" * 100)
    return out.getvalue()


class Company:
    """Answers every need by its address. `wrong` answers in its place."""
    def __init__(self): self.got, self.wrong, self.form = [], None, {"answer": VOLUME}

    def __call__(self, address, secret, path, headers, body, seconds=0, opened=None):
        self.got.append((address, secret, path, body))
        if self.wrong:
            if callable(self.wrong): self.wrong()
            else: return self.wrong, {}, b""
        if path == "/audio/transcriptions": return 200, {}, b'{"text": "find my notes"}'
        if path == "/audio/speech": return 200, {}, sound()
        return 200, {}, json.dumps({"choices": [{"message": {"content": json.dumps(self.form)}}]}).encode()

    paths = property(lambda self: [path for _, _, path, _ in self.got])
    sent = property(lambda self: [json.loads(body) for *_, body in self.got])


@pytest.fixture
def company(monkeypatch):
    """Nothing else can leave: the pretend company takes the place of the only way out."""
    there = Company()
    monkeypatch.setattr(online, "post", there)
    return there


@pytest.fixture
def sova(tmp_path, monkeypatch, company):
    folder = tmp_path / "Documents"; folder.mkdir()
    home = tmp_path / "home"; home.mkdir()
    keys.put("Groq", COMPANIES["Groq"], "made-up"); keys.put("Google", COMPANIES["Google Gemini"], "made-up-g")
    save(home, folders=[str(folder)], agreed=AGREED, requests_key="Groq", requests_model="r", speech="online", speech_key="Groq", speech_model="s",
         spoken="online", spoken_key="Groq", spoken_model="v", spoken_voice="troy", pictures="online", pictures_key="Google", pictures_model="p")
    monkeypatch.setattr(M, "Window", FakeWindow); monkeypatch.setattr(M, "Microphone", FakeMicrophone)
    app = M.App(home)
    app.assistant.planner.warm = lambda: None
    app.assistant.planner._ask = no_model
    app.said = []; monkeypatch.setattr(app.assistant, "say", lambda *a: app.said.append(a[0]))
    yield app
    for gate in app._gates.values(): gate.db.close()


def no_model(*a, **k):
    raise P.NoModel("Ollama is not running")


def look(app):
    app.assistant.planner._stopped = False
    return app.assistant.planner.look("how many boats", b"png", "")


def everything(app):
    """Use all four needs once."""
    for do in (lambda: app.assistant.planner.decide(SAY), lambda: (app.press(), app.release(1)), lambda: app.speaker.online and app.speaker.online("Done"), lambda: look(app)):
        try: do()
        except (ToolError, online.Stop): pass


def test_each_need_goes_to_its_own_company_and_model(sova, company):
    company.form = {"answer": VOLUME, "reply": "Two"}
    assert sova.assistant.planner.decide(SAY).args == {"percent": 30} and sova.assistant.planner.by == "r"
    sova.press(); sova.release(1)
    assert sova.said == ["find my notes"] and sova.speaker.online("Done")[1] == 24000 and look(sova) == "Two"
    assert [(a, s) for a, s, *_ in company.got] == [(COMPANIES["Groq"], "made-up")] * 3 + [(COMPANIES["Google Gemini"], "made-up-g")]


@pytest.mark.parametrize("change", [{"online": "off"}, {"agreed": ""}, {"agreed": f"no {PAGE} 2026-12-31"}, {"agreed": "1 2026-12-31"}, {"requests": "local", "speech": "local", "spoken": "on", "pictures": "local"}, {"requests": "off", "speech": "off", "spoken": "off", "pictures": "off"}])
def test_one_switch_the_agreement_and_each_choice_keep_everything_here(sova, company, change):
    sova._ears = threading.Thread(target=lambda: None); sova.recognizer = type("R", (), {"text": lambda self, audio: "local words"})()
    save(sova.home, **change); sova.connect(); everything(sova)
    assert company.got == []


def test_nothing_is_online_at_first_but_requests():
    assert [needs.goes({"agreed": AGREED}, need) for need in needs.NEEDS] == [True, False, False, False, False]
    assert not any(needs.goes({"agreed": AGREED, "speech": wrong}, "speech") for wrong in ("on", "yes", ["online"], 1))


def test_a_removed_key_a_missing_model_or_voice_is_said(sova):
    for change, said in ({"speech_key": "gone"}, "no longer there"), ({"speech_key": ""}, "Choose a key"), ({"speech_key": "Groq", "speech_model": ""}, "name of the model"):
        save(sova.home, **change)
        assert said in needs.missing(settings(sova.home), "speech") and not needs.ready(settings(sova.home), "speech")
    save(sova.home, spoken_voice="")
    assert "voice" in needs.missing(settings(sova.home), "spoken")
    save(sova.home, requests_key="gone"); sova.connect()
    with pytest.raises(ToolError, match="no longer there"): sova.assistant.planner.decide(SAY)


# --- the form ----------------------------------------------------------------

def test_gemini_gets_exactly_what_it_was_tested_with(sova, company, monkeypatch):
    """The same body with a key from Settings as with the one from the file, or the score of experiment 16 would no longer count."""
    company.form = VOLUME; planner = sova.assistant.planner
    save(sova.home, requests_key="", requests_model=""); sova.connect(); planner.decide(SAY)
    keys.remove("Google"); keys.put("x", COMPANIES["Groq"], "y"); sova.connect()
    assert planner.service is None
    monkeypatch.setattr(online, "key", lambda provider: "made-up")
    monkeypatch.setattr(online, "send", lambda provider, body, *a: (company("file", "", "", {}, json.dumps(body).encode())[0], {}, json.dumps({"choices": [{"message": {"content": json.dumps(VOLUME)}}]})))
    planner.decide(SAY)
    first, second = company.sent
    assert first == second and first["response_format"] == P.ONLINE and first["temperature"] == 0 and first["max_completion_tokens"] == 700


def test_another_company_gets_the_form_inside_an_object_and_no_temperature(sova, company):
    sova.assistant.planner.decide(SAY)
    body = company.sent[0]; form = body["response_format"]["json_schema"]["schema"]
    assert "temperature" not in body and "anyOf" not in form
    sent, ours = form["properties"]["answer"]["anyOf"], P.ONLINE["json_schema"]["schema"]["anyOf"]
    assert len(sent) == len(ours) and [b["properties"]["choice"]["enum"] for a, b in zip(sent, ours) if a != b] == [["open_windows_now"]]  # the one tool without fields, see test_services.py


# --- without a model on this computer ----------------------------------------

def test_forms_and_steps_go_to_the_same_company_when_no_model_is_here(sova, company):
    planner = sova.assistant.planner
    company.form = {"steps": []}
    planner._stopped = False
    assert planner.copy_out("press Next", "Fill in", {"type": "object", "properties": {"steps": {"type": "array"}}}, dict) == {"steps": []}
    company.form = {"because": "", "cannot": "printing", "parts": []}
    assert planner.plan(SAY).tool == "cannot_do" and len(company.got) == 2


def test_the_model_here_is_asked_first_for_forms(sova, company):
    planner = sova.assistant.planner; planner._ask = lambda *a, **k: {"message": {"content": '{"steps": []}'}}
    assert planner.copy_out("press Next", "Fill in", {}, dict) == {"steps": []} and not company.got


@pytest.mark.parametrize("text", ["type my password tulip", "card 4111 1111 1111 1111", "write " + P.mark("a pasted order")])
def test_a_secret_or_a_paste_in_a_form_stays_here(sova, company, text):
    sova.assistant.planner._stopped = False
    with pytest.raises(ToolError, match="Ollama"): sova.assistant.planner.copy_out(text, "Fill in", {}, dict)
    assert not company.got


def test_the_loops_local_checks_never_go_online(sova, company):
    with pytest.raises(ToolError): sova.assistant.planner.fill("s", "t", {})
    assert not company.got


def test_a_password_without_a_model_here_is_refused_with_the_reason(sova, company):
    with pytest.raises(ToolError, match="password.*may not go online"): sova.assistant.planner.decide([{"role": "user", "content": "the password is tulip, note it"}])
    assert not company.got


def test_the_reason_from_online_is_said_when_nothing_takes_over(sova, company):
    company.wrong = 401
    with pytest.raises(ToolError, match="Groq did not accept the key.*no model"): sova.assistant.planner.decide(SAY)
    with pytest.raises(ToolError, match="Google did not accept the key.*no picture model"): look(sova)
    news = []; sova.told = news.append
    sova._ended(); sova._ended()
    assert news == ["ended", "trouble requests Groq did not accept the key", "ended"]


def test_requests_and_pictures_that_are_off_say_so(sova):
    save(sova.home, requests="off", pictures="off"); sova.connect()
    with pytest.raises(ToolError, match="Requests are switched off"): sova.assistant.planner.decide(SAY)
    with pytest.raises(ToolError, match="pictures are switched off"): look(sova)


# --- stop --------------------------------------------------------------------

def test_stop_in_a_form_asks_nobody_else(sova, company):
    planner = sova.assistant.planner; planner._stopped = False
    planner._ask = lambda *a, **k: (planner.cancel(), no_model())
    with pytest.raises(ToolError, match="Stopped"): planner.copy_out("press Next", "Fill in", {}, dict)
    assert not company.got


def test_after_a_stop_speech_replies_and_pictures_work_again(sova, company):
    company.form = {"reply": "Two"}
    sova.assistant.planner.cancel()
    for gate in sova._gates.values(): gate.cancel()
    sova.press(); sova.release(1)
    assert sova.said == ["find my notes"] and sova.speaker.online("Done") and look(sova) == "Two"


def test_stop_while_a_recording_is_on_its_way_ends_it_and_nothing_takes_over(sova, company):
    """The main loop waits for the words, so the thread that reads the window must end the call."""
    def click(): sova._line('page {"stop": true}'); raise OSError
    company.wrong = click
    sova.recognizer = type("R", (), {"text": lambda self, audio: pytest.fail("the model here took over")})()
    sova.press(); sova.release(1)
    assert not sova.said and sova.lines.get_nowait() == 'page {"stop": true}' and not sova._hearing
    company.wrong = None; sova.press(); sova.release(1)
    assert sova.said == ["find my notes"]


def test_closing_does_not_wait_for_a_recording(sova, company):
    company.wrong = lambda: (sova.end(), (_ for _ in ()).throw(OSError()))
    sova.press(); sova.release(1)
    assert sova._gates["speech"].cancelled and sova.lines.get_nowait() == "closed"


def test_switched_off_while_a_recording_is_on_its_way_ends_it(sova, company):
    def back(): save(sova.home, agreed=""); sova.connect(); raise OSError
    company.wrong = back
    sova.press(); sova.release(1)
    assert sova._gates["speech"].cancelled and not sova.said and sova._speech == "local"


# --- speech ------------------------------------------------------------------

def test_online_speech_that_fails_is_no_crash_and_the_model_here_takes_over(sova, company):
    company.wrong = 500
    sova.press(); sova.release(1)
    assert not sova.said and "tap the shortcut" in sova.view["line"]
    sova.recognizer = type("R", (), {"text": lambda self, audio: "local words"})()
    sova.press(); sova.release(1)
    assert sova.said == ["local words"]


def test_while_sova_works_the_model_here_listens_for_stop(sova, company):
    sova.recognizer = type("R", (), {"text": lambda self, audio: "stop"})()
    with sova.assistant.hands: sova.press(); sova.release(1)
    assert sova.said == ["stop"] and not company.got


def test_speech_that_is_off_never_opens_the_microphone(sova, company):
    save(sova.home, speech="off"); sova.connect(); started = []
    sova.microphone.start = lambda: started.append(1)
    sova.press(); sova.release(1)
    assert not started and "switched off" in sova.view["line"]
    sova.press(); sova.release(0)
    assert sova.view["typing"] == ""
    sova._load_speech(); assert sova.recognizer is None and sova.lines.empty()


def test_a_missing_model_here_is_no_news_when_speech_is_online(sova, monkeypatch):
    monkeypatch.setattr(M, "Recognizer", lambda: 1 / 0)
    sova._load_speech()
    assert sova.lines.empty()


# --- limits ------------------------------------------------------------------

def test_the_users_number_counts_alone_and_a_broken_line_is_ignored(sova):
    config = settings(sova.home); saved = {k.name: k for k in keys.saved()}
    assert needs.limits(config, saved["Groq"]) == (None, online.DAY, None, None) and needs.limits(config, saved["Google"]) == online.MODELS[online.MODEL][1:]
    config["limits"] = ["Google = 500", "Groq = no limit", "Groq", " = 5", "x = -1", "y = many", 7]
    assert needs.limits(config, saved["Google"]) == (None, 500, None, None) and needs.limits(config, saved["Groq"]) == (None,) * 4 and set(needs.days(config)) == {"Google", "Groq"}


# --- the check in the window -------------------------------------------------

@pytest.mark.parametrize("need,form,good", [("requests", {"answer": VOLUME}, True), ("requests", {"answer": {"because": "", "choice": "cannot_do", "details": {"reason": "x"}}}, False), ("requests", {"x": 1}, False),
                                            ("speech", {}, True), ("spoken", {}, True), ("pictures", {"evidence": "", "found": True, "reply": "It says 47"}, True), ("pictures", {"reply": "a boat"}, False)])
def test_a_check_makes_one_call_with_something_made_up(sova, company, monkeypatch, need, form, good):
    from sova.speech import Player
    played = []; monkeypatch.setattr(Player, "play", lambda self, *sound: played.append(sound))
    company.form = form
    assert needs.check(sova.home, need)[0] is good and len(company.got) == 1 and len(played) == (need == "spoken")


def test_the_check_for_working_in_apps_wants_the_right_button(sova, company):
    save(sova.home, windows="online", windows_key="Groq", windows_model="g")
    step = lambda n: {"because": "", "next": "steps", "steps": [{"do": "press", "number": n, "text": ""}], "answer": ""}
    company.form = step(2); assert needs.check(sova.home, "windows")[0] and len(company.got) == 1
    company.form = step(3); assert "wrong button" in needs.check(sova.home, "windows")[1]


def test_working_in_apps_is_there_only_when_it_is_chosen_and_agreed(sova, company):
    assert sova.assistant.guide is None
    save(sova.home, windows="online", windows_key="Groq", windows_model="g"); sova.connect()
    guide = sova.assistant.guide
    guide.begin(); company.form = {"because": "", "next": "finished", "steps": [], "answer": "x"}
    from sova.loop import ACT, FORM_ACT
    assert guide.act(ACT, "REQUEST: x", FORM_ACT)["answer"] == "x" and company.sent[-1]["model"] == "g"
    save(sova.home, agreed="1 2026-12-31"); sova.connect()
    assert sova.assistant.guide is None and guide.gate.cancelled
    with pytest.raises(online.Stop): guide.act(ACT, "REQUEST: x", FORM_ACT)


@pytest.mark.parametrize("status,said", [(401, "did not accept the key"), (404, "does not know the model"), (500, "500")])
def test_a_check_says_what_is_wrong_and_can_be_repeated_after_a_new_name(sova, company, status, said):
    company.wrong = status
    good, text = needs.check(sova.home, "speech")
    assert not good and said in text
    company.wrong = None; save(sova.home, speech_model="other")
    assert needs.check(sova.home, "speech")[0]


def test_no_check_without_the_agreement(sova, company):
    save(sova.home, agreed="")
    assert needs.check(sova.home, "speech")[0] is False and not company.got


# --- found in review ---------------------------------------------------------

def test_a_picture_is_not_sent_after_a_stop_while_it_was_being_taken(sova, company):
    planner = sova.assistant.planner; planner._stopped = False
    planner.cancel()
    with pytest.raises(ToolError, match="Stopped"): planner.look("how many boats", b"png", "")
    with pytest.raises(online.Stopped): planner.sight("s", "q", b"png", {})  # also if the stop comes in between
    assert not company.got


def test_a_recording_cut_off_by_taking_the_agreement_back_leaves_no_busy_pill(sova, company):
    def back(): save(sova.home, agreed=""); sova.connect(); raise OSError
    company.wrong = back
    sova.press(); sova.release(1)
    assert [m["view"] for m in sova.window.sent if isinstance(m, dict) and "view" in m][-1] is None


def test_a_refused_key_is_said_once_for_each_need(sova, company):
    company.wrong = 401; news = []; sova.told = news.append
    sova.recognizer = type("R", (), {"text": lambda self, audio: "local words"})()
    for _ in range(2): everything(sova); sova._ended()
    assert sorted(n for n in news if n != "ended") == ["trouble pictures Google did not accept the key", "trouble requests Groq did not accept the key", "trouble speech Groq did not accept the key", "trouble spoken Groq did not accept the key"]


def test_with_pictures_off_the_screen_is_not_even_taken(sova, tmp_path):
    save(sova.home, pictures="off"); sova.connect()
    sova.assistant._call = lambda *a, **k: pytest.fail("a picture was taken")
    for do in (sova.assistant._open_windows_now, lambda: sova.assistant._look(tmp_path / "a.png")):
        with pytest.raises(ToolError, match="switched off"): do()


def test_a_small_picture_costs_no_more_of_the_limit_than_a_large_one(sova, company):
    company.form = {"reply": "Two"}; planner = sova.assistant.planner; planner._stopped = False
    for size in (60_000, 600_000): planner.look("how many boats", b"x" * size, "")
    assert sova._gates["pictures"].used("Google | ", 60) == (2, 4000)


def test_a_check_after_a_fix_at_the_company_asks_again_and_ends_the_pause(sova, company):
    company.wrong = 403
    with pytest.raises(ToolError): look(sova)
    assert not needs.check(sova.home, "pictures")[0]
    company.wrong, company.form = None, {"reply": "47"}
    assert needs.check(sova.home, "pictures")[0] and look(sova) == "47"


def test_a_store_that_fails_does_not_stop_the_key_from_the_file(sova, monkeypatch):
    def refuse(): raise ToolError("Windows did not give the saved keys (error 5)")
    monkeypatch.setattr(keys, "saved", refuse); monkeypatch.setattr(online, "key", lambda provider: "made-up")
    save(sova.home, requests_key="", requests_model=""); sova.connect()
    assert sova.assistant.planner.gate and sova.assistant.planner.service is None and not needs.missing(settings(sova.home), "requests")
    with pytest.raises(ToolError): needs.service(settings(sova.home), "speech")


@pytest.mark.parametrize("quiet", [lambda app: app.press(), lambda app: app._message({"stop": True}), lambda app: app.speaker.online("Newer")])
def test_the_rest_of_a_silenced_reply_is_not_sent(sova, company, quiet):
    sova.window.sent.clear()
    def first(): company.wrong = None; quiet(sova); company.wrong = None
    company.wrong = lambda: first()
    with pytest.raises(online.Stopped): sova.speaker.online("word " * 70)
    assert sum(b'"word' in body for *_, body in company.got) == 1


def test_a_thinking_model_gets_room_for_a_picture_too(sova, company):
    company.form = {"reply": "Two"}; look(sova)
    save(sova.home, pictures_key="Groq", pictures_model="p"); sova.connect(); look(sova)
    assert [b["max_completion_tokens"] for b in company.sent] == [600, 2100]
