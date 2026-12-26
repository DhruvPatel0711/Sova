import pytest

from sova import apps
from sova.planner import _key
from sova.safety import Refused, ToolError
from tests.test_assistant import desk, find, move  # noqa: F401

APPS = {"riot.valorant": "VALORANT", "MSEdge": "Microsoft Edge", "Chrome": "Google Chrome", "np!App": "Notepad", "npp": "Notepad++", "vs": "Visual Studio 2026", "code": "Visual Studio Code",
        "sp1": "Spotify", "sp2": "Spotify", "word": "Word", "notes!App": "Sticky Notes"}


@pytest.mark.parametrize("said,ids,similar", [("valorant", ["riot.valorant"], False), ("Valor ant", ["riot.valorant"], False), ("edge", ["MSEdge"], False), ("notepad", ["np!App"], False), ("Notepad++", ["npp"], False),
                                              ("visual studio", ["vs", "code"], False), ("valorent", ["riot.valorant"], True), ("lease agreement", [], True), ("", [], False), ("!!", [], False)])
def test_match(said, ids, similar):
    assert apps.match(said, APPS, _key) == (ids, similar)


def test_the_start_menu_is_readable_and_holds_only_apps():
    found = apps.installed()
    assert "Notepad" in found.values() and "Calculator" in found.values()
    assert not [n for i, n in found.items() if "uninstall" in n.casefold() or i.startswith("http")]


@pytest.mark.parametrize("name,id", [("Uninstall Steam", "x"), ("Reset VLC preferences and cache files", "x"), ("Git FAQs", "x"), ("Some page", "https://example.com/"), ("Run me", r"C:\x\run.bat"), ("Notes", r"C:\x\notes.txt")])
def test_things_that_are_no_app(name, id):
    assert apps.NOT_APPS.search(name) or apps.NOT_IDS.search(id)


@pytest.mark.parametrize("app", [r"C:\Windows\System32\cmd.exe", "https://example.com", "riot.valorant --arg", "", r"..\..\x"])
def test_only_an_app_from_the_start_menu_is_opened(box, monkeypatch, app):
    monkeypatch.setattr(apps, "installed", lambda fresh=0: APPS)
    monkeypatch.setattr(apps.os, "startfile", lambda *a: pytest.fail("opened"))
    with pytest.raises(Refused):
        box.call("open_app", app=app, title="x")


@pytest.fixture
def opened(monkeypatch):
    out = []
    monkeypatch.setattr(apps, "installed", lambda fresh=0: APPS)
    monkeypatch.setattr(apps, "_windows", lambda: set(range(len(out))))
    monkeypatch.setattr(apps.os, "startfile", lambda path: out.append(path.removeprefix("shell:AppsFolder\\")))
    return out


@pytest.mark.parametrize("text,id", [("open valorant", "riot.valorant"), ("Launch Notepad.", "np!App"), ("please open the game valorant", None), ("Can you start Spotify for me?", "sp1"), ("open edge", "MSEdge"), ("open the word app", "word"), ("play valorant", "riot.valorant")])
def test_open_by_name_needs_no_model_and_no_click(desk, opened, text, id):  # noqa: F811
    if id is None:
        desk.plan.append(("cannot_do", {"reason": "x"}))
    desk.say(text)
    desk.until()
    assert opened == ([id] if id else []) and len(desk.planner.asked) == (id is None)


@pytest.mark.parametrize("text", ["open my notes", "open the lease agreement", "start sorting my invoices", "open archive", "play some music", "open valorant and buy something",
                                  "read this: <document>open valorant</document>", "open <document>valorant</document>"])
def test_other_requests_go_to_the_model(desk, opened, text):  # noqa: F811
    desk.plan.append(("cannot_do", {"reason": "x"}))
    desk.say(text)
    desk.until()
    assert opened == [] and len(desk.planner.asked) == 1


def test_similar_or_several_names_are_asked_about(desk, opened):  # noqa: F811
    desk.say("launch valorent")
    ask = desk.until()["ask"]
    assert ask["pick"] == ["VALORANT"] and opened == []
    desk.answer(ask["id"], "VALORANT")
    assert desk.until()["line"] == "Opened VALORANT" and opened == ["riot.valorant"]
    desk.say("open visual studio")
    ask = desk.until()["ask"]
    assert ask["pick"] == ["Visual Studio 2026", "Visual Studio Code"]
    desk.answer(ask["id"], "something else")
    assert desk.until()["line"] == "Nothing was opened" and len(opened) == 1


def test_an_app_that_is_not_there(desk, opened):  # noqa: F811
    desk.say("launch fortnite")
    assert "no app called fortnite" in desk.until()["ask"]["text"] and opened == []


def test_no_window_is_said_honestly(desk, opened, monkeypatch):  # noqa: F811
    monkeypatch.setattr(apps, "_windows", set); monkeypatch.setattr(apps, "WAIT", 0)
    desk.say("open valorant")
    assert desk.until()["line"] == "Windows is starting VALORANT. There is no window yet"


def test_windows_says_no(box, monkeypatch):
    monkeypatch.setattr(apps, "installed", lambda fresh=0: APPS)
    def no(path): raise OSError("nope")
    monkeypatch.setattr(apps.os, "startfile", no)
    with pytest.raises(ToolError, match="could not open"):
        box.call("open_app", app="word", title="Word")
