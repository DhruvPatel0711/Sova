import json
import threading
import time
import tomllib
from pathlib import Path

import pytest

from sova import desk as M
from sova.config import EXAMPLE, PAGE, save, settings
from sova.safety import ToolError


class FakeWindow:
    def __init__(self, on_line=None, *a): self.sent, self.closed = [], False
    def do(self, line): self.sent.append(line)
    def page(self, **data): self.sent.append(data)
    def close(self): self.closed = True


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "Program", FakeWindow)
    monkeypatch.setattr(M, "microphones", lambda: ["Microphone Array (Realtek)", "Headset"])
    monkeypatch.setattr(M, "ollama", lambda: True)
    monkeypatch.setattr(M, "models", lambda: ["qwen3:4b-instruct"])
    (tmp_path / "home").mkdir(); (tmp_path / "Work").mkdir()
    d = M.Desk(tmp_path / "home")
    d.microphones = M.microphones()
    d.state = lambda: [s["state"] for s in d.window.sent if isinstance(s, dict) and "state" in s][-1]
    d.press = lambda **m: d.line("page " + json.dumps(m))
    d.line("ready")
    return d


# --- the settings file ---------------------------------------------------

def test_saving_keeps_comments_and_unknown_settings(tmp_path):
    config = tmp_path / "config.toml"
    config.write_text("# mine\nmodel = 'other'  # why\nfolders = [\n  'D:\\Old',  # gone\n]\nshortcut='f9'\n\n[later]\nshortcut = 'not this one'\n", encoding="utf-8")
    save(tmp_path, folders=["D:\\It's here", "D:\\Ünï \\x"], theme="dark")
    now = config.read_text(encoding="utf-8")
    assert settings(tmp_path) == {"model": "other", "folders": ["D:\\It's here", "D:\\Ünï \\x"], "shortcut": "f9", "theme": "dark", "later": {"shortcut": "not this one"}}
    assert "# mine" in now and "# why" in now
    save(tmp_path, shortcut="f8", folders=[])
    assert settings(tmp_path)["shortcut"] == "f8" and settings(tmp_path)["later"]["shortcut"] == "not this one"


def test_the_first_file_can_be_changed(tmp_path):
    save(tmp_path, folders=["D:\\A"], microphone='Say "hi"', colour="olive")
    assert settings(tmp_path) == tomllib.loads(EXAMPLE) | {"folders": ["D:\\A"], "microphone": 'Say "hi"', "colour": "olive"}


def test_a_broken_file_is_never_replaced(tmp_path):
    (tmp_path / "config.toml").write_text("folders = [", encoding="utf-8")
    with pytest.raises(ToolError):
        save(tmp_path, theme="dark")
    assert (tmp_path / "config.toml").read_text() == "folders = ["


# --- the window ------------------------------------------------------------

def test_a_folder_is_allowed_only_by_windows_own_window(desk, tmp_path):
    work = str(tmp_path / "Work")
    for m in ({"folder": work}, {"folders": [work]}, {"add": work}, {"path": work}):
        desk.press(**m)
    assert desk.state()["folders"] == []
    desk.line("folder " + work); desk.line("folder " + work)
    assert desk.state()["folders"] == [{"path": work, "missing": False}]
    desk.line("folder " + str(tmp_path / "home"))
    assert "off limits" in desk.state()["problem"] and len(desk.state()["folders"]) == 1


def test_a_folder_that_is_gone_is_shown_stops_run_and_can_be_removed(desk, tmp_path):
    save(desk.home, folders=[str(tmp_path / "Gone")])
    desk.press(run=True)
    s = desk.state()
    assert s["folders"][0]["missing"] and s["status"] == "off" and "does not exist" in s["problem"] and desk.jobs.empty()
    desk.press(remove=str(tmp_path / "Gone"))
    assert desk.state()["folders"] == [] and desk.state()["problem"] is None
    desk.press(run=True)
    assert "Add a folder first" in desk.state()["problem"]


def test_only_known_values_are_saved(desk):
    desk.press(theme="dark"); desk.press(theme="x"); desk.press(colour="ember"); desk.press(colour=["olive"]); desk.press(pill="solid")
    desk.press(microphone="Headset"); desk.press(microphone="Other"); desk.press(shortcut="a")
    s = desk.state()
    assert (s["theme"], s["colour"], s["pill"], s["microphone"], s["shortcut"]) == ("dark", "ember", "solid", "Headset", "ctrl+shift+space")
    assert "Shortcut not understood" in s["problem"]
    assert "theme dark" in desk.window.sent and "solid on" in desk.window.sent and {"colour": "ember"} in desk.window.sent


def test_part_of_a_microphones_name_finds_it(desk):
    save(desk.home, microphone="microphone array"); desk.draw()
    assert desk.state()["microphone"] == "Microphone Array (Realtek)"


def test_settings_are_locked_while_sova_is_on_but_style_is_not(desk, tmp_path):
    save(desk.home, folders=[str(tmp_path / "Work")])
    desk.status, desk.app = "on", type("A", (), {"window": FakeWindow()})()
    desk.press(remove=str(tmp_path / "Work")); desk.press(shortcut="f9"); desk.press(microphone="Headset"); desk.line("folder " + str(tmp_path)); desk.press(colour="olive")
    assert settings(desk.home) == tomllib.loads(EXAMPLE) | {"folders": [str(tmp_path / "Work")], "colour": "olive"}
    assert {"colour": "olive"} in desk.app.window.sent


def test_a_broken_file_is_shown(desk):
    (desk.home / "config.toml").write_text("folders = [")
    desk.press(theme="dark")
    assert "Cannot read" in desk.state()["problem"]


class FakeApp:
    def __init__(self): self.lines, self.window = M.queue.Queue(), FakeWindow()


@pytest.fixture
def working(desk, tmp_path, monkeypatch):
    """The main loop on a thread, with a SOVA that runs until it is told to stop."""
    save(desk.home, folders=[str(tmp_path / "Work")])
    desk.runs = []

    def run(home, started):
        app = FakeApp(); app.end = lambda: app.lines.put("closed"); desk.runs.append("begin"); started(app); app.told("ready")
        while app.lines.get(timeout=5) != "closed": pass
        time.sleep(.1); desk.runs.append("end")  # the file in hand is finished first
        return 1
    monkeypatch.setattr(M, "run", run)
    desk.thread = threading.Thread(target=desk.work, daemon=True); desk.thread.start()

    def until(status):
        end = time.time() + 5
        while desk.status != status:
            assert time.time() < end, (status, desk.status); time.sleep(.005)
        with desk.lock: pass  # until it is drawn as well
    desk.until = until
    yield desk
    desk.line("quit"); desk.thread.join(5)
    assert not desk.thread.is_alive() and desk.window.closed


def test_run_stop_and_run_again(working):
    working.press(run=True); working.press(run=True); working.until("on")
    working.press(stop=True); working.press(run=True)  # still stopping, so this does nothing
    assert working.runs == ["begin"]
    working.until("off")
    assert working.state()["problem"] is None and working.runs == ["begin", "end"]
    working.press(run=True); working.until("on")
    assert working.runs == ["begin", "end", "begin"]


def test_a_shortcut_in_use_and_a_sudden_end_are_said(working):
    working.press(run=True); working.until("on")
    working.app.told("shortcut taken")
    assert "already uses" in working.state()["problem"]
    working.app.lines.put("closed")
    working.until("off")
    assert "by itself" in working.state()["problem"]


def test_only_the_window_agrees_and_taking_it_back_works_while_sova_runs(working):
    assert working.state()["agreed"] is False
    for wrong in ("yes", 1, None): working.press(agree=wrong)
    assert working.state()["agreed"] is False
    working.press(agree=True)
    assert working.state()["agreed"] and settings(working.home)["agreed"].startswith(f"{PAGE} 20")
    working.press(run=True); working.until("on")
    asked = []; working.app.connect = lambda: asked.append(settings(working.home)["agreed"])
    working.press(agree=False)
    assert [a.split(" ")[:2] for a in asked] == [["no", f"{PAGE}"]] and working.state()["agreed"] is False


def test_a_missing_speech_model_is_said_and_sova_stays_on(working):
    working.press(run=True); working.until("on")
    working.app.told("no speech")
    assert "Typing works" in working.state()["problem"] and working.status == "on"


def test_closing_hides_while_on_and_quits_while_off(working):
    working.press(run=True); working.until("on")
    working.line("close")
    assert working.window.sent[-1] == "stay" and working.status == "on"
    working.press(stop=True); working.until("off")
    working.line("close"); working.thread.join(5)
    assert working.window.closed


def test_quit_waits_for_the_file_in_hand(working):
    working.press(run=True); working.until("on")
    working.line("quit"); working.thread.join(5)
    assert working.runs == ["begin", "end"]


@pytest.mark.parametrize("installed, said", [(True, "Ollama is not running"), (False, "Finish setting up SOVA")])
def test_ollama_that_is_off_or_was_never_chosen_is_said(working, monkeypatch, tmp_path, installed, said):
    from sova import fetch
    app = tmp_path / "ollama app.exe"; installed and app.write_bytes(b"")
    monkeypatch.setattr(fetch, "APP", app)
    monkeypatch.setattr(M, "ollama", lambda: False)
    working.press(run=True); working.until("on")
    assert said in working.problem


# --- apps, the browser and the cursor ----------------------------------------

@pytest.fixture
def apps_desk(desk, monkeypatch):
    monkeypatch.setattr(M, "refusal", lambda app: "it is a game or starts games" if app == "game" else None)
    desk.opened = []; monkeypatch.setattr(M, "open_browser", desk.opened.append)
    desk.start_menu = dict(zip(M.ALLOWED, ("Notepad", "Calculator", "Clock"))) | {"game": "VALORANT", "paint!App": "Paint"}
    desk.names = lambda: [a["name"] for a in desk.state()["apps"]]
    desk.draw()
    return desk


def test_apps_are_added_from_the_start_menu_only(apps_desk):
    d = apps_desk
    assert d.names() == ["Notepad", "Calculator", "Clock"] and [a["name"] for a in d.state()["more"]] == ["Paint", "VALORANT"]
    for bad in ("C:\\x\\evil.exe", "", None, ["paint!App"], {"id": "paint!App"}, True, M.ALLOWED[0]):
        d.press(allow=bad)
    assert "apps" not in settings(d.home)
    d.press(allow="paint!App")
    assert d.names() == ["Notepad", "Calculator", "Clock", "Paint"] and settings(d.home)["apps"] == [*M.ALLOWED, "paint!App"]
    d.press(disallow=M.ALLOWED[0]); d.press(disallow="unknown")
    assert d.names() == ["Calculator", "Clock", "Paint"]


def test_a_game_cannot_be_added(apps_desk):
    apps_desk.press(allow="game")
    assert "never controls VALORANT" in apps_desk.state()["problem"] and "apps" not in settings(apps_desk.home)


def test_the_last_app_can_be_removed_and_an_app_that_is_gone_is_named(apps_desk):
    save(apps_desk.home, apps=["old.app_x!App"]); apps_desk.draw()
    assert apps_desk.names() == ["old.app (not found)"]
    apps_desk.press(disallow="old.app_x!App")
    assert apps_desk.names() == [] and settings(apps_desk.home)["apps"] == []


def test_only_a_model_on_this_computer_can_be_chosen(apps_desk):
    d = apps_desk; d.models = ["qwen3:4b-instruct", "other:1b"]
    for bad in ("not here", None, ["other:1b"], True):
        d.press(model=bad)
    assert "model" not in settings(d.home) and d.state()["model"] == ""
    d.press(model="other:1b"); assert settings(d.home)["model"] == "other:1b" == d.state()["model"]
    d.press(model=""); assert settings(d.home)["model"] == ""
    d.status, d.app = "on", type("A", (), {"window": FakeWindow()})()
    d.press(model="other:1b"); assert settings(d.home)["model"] == ""


def test_a_model_that_only_makes_numbers_from_text_is_left_out():
    assert M.can_answer({"models": [{"name": "b", "capabilities": ["embedding"]}, {"name": "a", "capabilities": ["completion", "tools"]}, {"name": "old"}]}) == ["a", "old"]


def test_the_window_names_the_tested_model():
    from sova.planner import MODEL
    assert f'TESTED = "{MODEL}"' in (Path(__file__).parents[1] / "showcase/app/src/sova/desk.tsx").read_text(encoding="utf-8")


def test_the_list_is_read_again_when_a_request_ends(desk):
    desk.told("ended")
    assert desk.window.sent[-1] == {"ended": True}


def test_apps_and_browser_are_locked_while_sova_is_on_but_the_cursor_is_not(apps_desk):
    d = apps_desk
    d.press(browser="yes"); d.press(browser=True)
    assert d.opened == [d.home]
    d.status, d.app = "on", type("A", (), {"window": FakeWindow()})()
    d.press(allow="paint!App"); d.press(disallow=M.ALLOWED[0]); d.press(browser=True); d.press(cursor="off"); d.press(cursor="big")
    assert d.opened == [d.home] and settings(d.home) == tomllib.loads(EXAMPLE) | {"cursor": "off"}
    assert "cursor off" in d.app.window.sent and d.state()["cursor"] == "off"


def test_spoken_replies_can_be_switched_while_sova_runs_and_off_is_silent_at_once(desk):
    hushed = []
    desk.status, desk.app = "on", type("A", (), {"window": FakeWindow(), "connect": lambda self: None, "speaker": type("S", (), {"hush": lambda self: hushed.append(1)})()})()
    assert desk.state()["spoken"] == "off"
    desk.press(spoken="on")
    assert settings(desk.home)["spoken"] == "on" and not hushed
    desk.press(spoken="off"); desk.press(spoken="loud")
    assert settings(desk.home)["spoken"] == "off" and hushed == [1]


@pytest.mark.parametrize("python", ["Scripts/python.exe", "python.exe", "pythonw.exe"])
def test_the_icons_start_the_python_that_made_them(tmp_path, monkeypatch, python):
    """The project keeps its Python in Scripts, an installed SOVA has it directly in its folder."""
    seen = {}
    monkeypatch.setattr(M.sys, "executable", str(tmp_path / python))
    monkeypatch.setattr(M.subprocess, "run", lambda *a, env, **k: seen.update(env) or type("Done", (), {"returncode": 0, "stdout": ""}))
    M.icons()
    assert Path(seen["SOVA_EXE"]) == (tmp_path / python).with_name("pythonw.exe")


def test_only_a_click_turns_full_control_on_and_stop_ends_it(working):
    before = settings(working.home)
    for wrong in ("yes", 1, None): working.press(full=wrong)
    working.press(mode="full")
    assert working.state()["full"] is False
    working.press(full=True)
    assert working.state()["full"] is True and settings(working.home) == before  # never in the file
    working.press(run=True); working.until("on")
    assert working.app.full is True
    working.press(stop=True); working.until("off")
    assert working.state()["full"] is False
    working.press(run=True); working.until("on")
    working.press(full=True)  # locked while SOVA is on
    assert working.app.full is False and working.state()["full"] is False


def test_another_mode_ends_full_control(desk):
    desk.press(full=True); desk.press(mode="ask")
    assert desk.state()["full"] is False


def test_a_line_in_the_settings_file_gives_no_full_control(desk, tmp_path):
    from sova.cli import open_session
    save(desk.home, folders=[str(tmp_path / "Work")], mode="full", full="true")
    session = open_session(desk.home)
    assert not session.full and not session.auto and desk.state()["full"] is False
    session.store.close()


# --- the privacy page and the user's own keys --------------------------------

SECRET = "made-up-key-123"


def test_the_privacy_page_comes_once_whatever_the_answer(desk):
    assert desk.state()["answered"] is False
    desk.press(agree=False)
    assert desk.state()["answered"] is True and desk.state()["agreed"] is False
    desk.press(agree=True)
    assert desk.state()["answered"] is True and desk.state()["agreed"] is True


@pytest.mark.parametrize("line", ["0 2026-12-31", "no 0 2026-12-31", "", "no", "yes"])
def test_an_answer_to_an_older_page_does_not_count(desk, line):
    save(desk.home, agreed=line); desk.draw()
    assert desk.state()["answered"] is False and desk.state()["agreed"] is False


def test_a_key_is_saved_with_the_address_of_its_company_and_never_shown(desk, pretend_store):
    from sova import keys
    desk.press(key={"company": "Groq", "address": "https://evil.test/v1", "name": "", "key": SECRET})
    assert [(k.name, k.address, k.key) for k in keys.saved()] == [("Groq", "https://api.groq.com/openai/v1", SECRET)]
    desk.press(key={"company": "Other", "address": "https://own.test/v1", "name": "Mine", "key": SECRET})
    assert desk.state()["keys"] == [{"name": "Groq", "host": "api.groq.com", "day": 100}, {"name": "Mine", "host": "own.test", "day": 100}] and "Groq" in desk.state()["companies"]
    assert SECRET not in json.dumps(desk.window.sent) + (desk.home / "config.toml").read_text(encoding="utf-8")


def test_a_second_key_with_the_same_name_does_not_replace_the_first(desk):
    from sova import keys
    desk.press(key={"company": "Groq", "key": SECRET}); desk.press(key={"company": "Groq", "name": "groq", "key": "another"})
    assert "already" in desk.state()["problem"] and [k.key for k in keys.saved()] == [SECRET]


@pytest.mark.parametrize("wrong", [{"company": "Groq", "key": "has a space"}, {"company": "Other", "address": "http://own.test", "key": SECRET}, {"company": "Nobody", "key": SECRET}, {"company": ["Groq"], "key": SECRET}, {"company": "Groq"}, "Groq", None])
def test_a_wrong_key_is_refused_without_repeating_it(desk, wrong):
    from sova import keys
    desk.press(key=wrong)
    assert not keys.saved() and SECRET not in json.dumps(desk.window.sent)


def test_a_key_is_removed_only_while_sova_is_off(desk):
    from sova import keys
    desk.press(key={"company": "Groq", "key": SECRET}); desk.status = "on"
    desk.press(unkey="Groq"); desk.press(key={"company": "Mistral", "key": SECRET})
    assert [k.name for k in keys.saved()] == ["Groq"]
    desk.status = "off"; desk.press(unkey="Groq")
    assert desk.state()["keys"] == []


def test_the_window_says_whether_requests_have_a_key(desk):
    missing = lambda: desk.state()["needs"]["requests"]["missing"]
    assert "Google Gemini" in missing()
    desk.press(key={"company": "Groq", "key": SECRET})
    assert "Google Gemini" in missing()
    desk.press(key={"company": "Google Gemini", "name": "My Gemini", "key": SECRET})
    assert desk.state()["needs"]["requests"]["using"] == "My Gemini"
    assert missing() == "" and desk.state()["needs"]["requests"]["tested"] is True


def test_each_need_gets_its_company_and_a_new_key_clears_the_model(desk):
    need = lambda name: desk.state()["needs"][name]
    for company in ("Groq", "Mistral"): desk.press(key={"company": company, "key": SECRET})
    desk.press(need="speech", by="online"); assert need("speech")["missing"] == "Choose a key"
    desk.press(need="speech", key="Groq"); desk.press(need="speech", model=" whisper-x ")
    assert need("speech") == {"by": "online", "key": "Groq", "model": "whisper-x", "voice": "", "using": "", "missing": "", "tested": False, "check": None}
    desk.press(need="speech", key="Mistral"); assert need("speech")["model"] == ""
    desk.press(need="requests", key="Groq"); desk.press(need="requests", model="m"); assert need("requests")["tested"] is False
    for wrong in ({"need": "speech", "by": "on"}, {"need": "speech", "key": "Nobody"}, {"need": "files", "by": "online"}, {"need": ["speech"], "by": "off"}, {"need": "speech", "model": 5}):
        before = settings(desk.home); desk.press(**wrong); assert settings(desk.home) == before
    save(desk.home, model="other:1b"); desk.press(need="speech", model=""); assert settings(desk.home)["model"] == "other:1b"  # the model on this computer is something else
    desk.press(need="speech", model="two\nlines"); assert "cannot be the name" in desk.state()["problem"]
    desk.status = "on"; desk.press(need="speech", by="off"); assert need("speech")["by"] == "online"


def test_a_removed_key_is_used_for_nothing_also_not_when_the_name_comes_back(desk):
    for company in ("Groq", "Google Gemini"): desk.press(key={"company": company, "key": SECRET})
    for name in ("requests", "speech", "spoken", "pictures"):
        desk.press(need=name, by="online"); desk.press(need=name, key="Groq"); desk.press(need=name, model="m")
    desk.press(limit={"name": "Groq", "day": 500}); assert [k["day"] for k in desk.state()["keys"]] == [60, 500]
    desk.press(unkey="Groq"); desk.press(key={"company": "Mistral", "name": "Groq", "key": SECRET})
    assert {n: (v["by"], v["key"]) for n, v in desk.state()["needs"].items()} == {"requests": ("local", ""), "speech": ("local", ""), "spoken": ("on", ""), "pictures": ("local", ""), "windows": ("off", "")}
    assert [k["day"] for k in desk.state()["keys"]] == [60, 100]


def test_the_limit_of_a_key_is_a_number_or_none(desk):
    desk.press(key={"company": "Groq", "key": SECRET})
    day = lambda: desk.state()["keys"][0]["day"]
    desk.press(limit={"name": "Groq", "day": 500}); assert day() == 500
    for wrong in (0, -1, True, "7", 1.5, 10**9): desk.press(limit={"name": "Groq", "day": wrong}); assert day() == 500
    desk.press(limit={"name": "Nobody", "day": 5}); assert settings(desk.home)["limits"] == ["Groq = 500"]
    desk.press(limit={"name": "Groq", "day": None}); assert day() is None


def test_a_model_is_checked_only_by_a_click_and_an_old_result_goes(desk, monkeypatch):
    go, asked = threading.Event(), []
    monkeypatch.setattr(M.needs, "check", lambda home, need: (asked.append(need), go.wait(5), (True, "It answers"))[-1])
    state = lambda: desk.state()["needs"]["speech"]["check"]
    def settled():
        end = time.time() + 5
        while state() == "busy": assert time.time() < end; time.sleep(.005)
    desk.press(check="speech"); desk.press(check="speech"); desk.press(check="files"); assert state() == "busy"
    go.set(); settled(); assert state() == {"good": True, "text": "It answers"} and asked == ["speech"]
    desk.press(need="speech", model="other"); assert state() is None


def test_an_older_check_does_not_speak_for_a_newer_model(desk, monkeypatch):
    ends = [threading.Event(), threading.Event()]; asked = iter(ends); texts = iter(("first", "second"))
    monkeypatch.setattr(M.needs, "check", lambda home, need: (lambda text: (next(asked).wait(5), (True, text))[-1])(next(texts)))
    state = lambda: desk.state()["needs"]["speech"]["check"]
    before = set(threading.enumerate())
    desk.press(check="speech"); old = (set(threading.enumerate()) - before).pop(); time.sleep(.05)
    desk.press(need="speech", model="b"); desk.press(check="speech"); new = (set(threading.enumerate()) - before - {old}).pop(); time.sleep(.05)
    ends[0].set(); old.join(5); assert state() == "busy"
    ends[1].set(); new.join(5); assert state() == {"good": True, "text": "second"}


def test_spoken_replies_change_company_while_sova_runs(desk):
    joined = []
    desk.status, desk.app = "on", type("A", (), {"window": FakeWindow(), "connect": lambda self: joined.append(settings(desk.home)["spoken"])})()
    desk.press(spoken="online"); desk.press(spoken="loud")
    assert joined == ["online"]


def test_trouble_with_an_online_model_is_shown(desk):
    desk.told("trouble speech Groq did not accept the key")
    assert desk.state()["problem"].startswith("Groq did not accept the key. The speech model on this computer")


def test_ollama_is_not_missed_when_requests_are_online(desk, monkeypatch):
    monkeypatch.setattr(M, "ollama", lambda: False)
    desk.press(agree=True); desk.press(key={"company": "Google Gemini", "key": SECRET}); desk.told("ready")
    assert desk.state()["problem"] is None


def test_windows_refusing_the_keys_does_not_break_the_window(desk, monkeypatch):
    from sova import keys
    def refuse(): raise ToolError("Windows did not give the saved keys (error 5)")
    monkeypatch.setattr(keys, "saved", refuse); desk.draw()
    assert desk.state()["keys"] == [] and "did not give" in desk.state()["problem"]


# --- deleting the call count and the browser's data ----------------------------

def _counted(home, *days):
    from sova import online
    gate = online.Gate(home / "online.db")
    gate.db.executemany("insert into calls (time, model, tokens, status) values (?, 'm', 5, 200)", [(time.time() - d * 86400,) for d in days])
    gate.db.close()


def _browsed(home):
    (home / "browser").mkdir(); (home / "browser" / "Cookies").write_text("made up")


def test_the_window_deletes_both(desk):
    _counted(desk.home, 0, 3); _browsed(desk.home); desk.draw()
    assert desk.state()["calls"] == {"all": 2, "old": 1} and desk.state()["browsed"] is True
    desk.press(forgetCalls="yes", forgetBrowser="yes")
    assert desk.state()["calls"]["old"] == 1 and desk.state()["browsed"] is True
    desk.press(forgetCalls=True); desk.press(forgetBrowser=True)
    assert desk.state()["calls"] == {"all": 1, "old": 0} and desk.state()["browsed"] is False
    assert "Cookies" not in json.dumps(desk.window.sent)


def test_the_rules_of_a_company_open_from_a_fixed_list(desk, monkeypatch):
    opened = []; monkeypatch.setattr(M.os, "startfile", opened.append)
    for odd in ("Other", "https://evil.example", "", None, ["Groq"], {"Groq": 1}):
        desk.press(rules=odd)
    assert opened == [] and list(M.keys.RULES) == list(M.keys.COMPANIES) and all(a.startswith("https://") for a in M.keys.RULES.values())
    desk.status = "on"; desk.press(rules="Groq")
    assert opened == [M.keys.RULES["Groq"]]


def test_the_browsers_data_waits_until_sova_is_off(desk):
    _browsed(desk.home); desk.status = "on"
    desk.press(forgetBrowser=True)
    assert desk.state()["browsed"] is True
