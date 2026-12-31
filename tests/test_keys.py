"""The user's own keys and the agreement. Every key here is made up, and conftest.py keeps the real store of Windows out."""
import json

import pytest

from sova import keys as K, online as G
from sova.config import PAGE, agreed, save, settings
from sova.safety import ToolError

KEY = "made-up-key-0123456789"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"


def test_a_key_is_kept_with_its_address_and_can_be_removed():
    K.put("Voice", "https://api.example.com/v1/", f" {KEY}\n")
    K.put("Mine", "http://localhost:8080/v1", KEY)
    assert [(s.name, s.address, s.key) for s in K.saved()] == [("Mine", "http://localhost:8080/v1", KEY), ("Voice", "https://api.example.com/v1", KEY)]
    K.put("Voice", "https://other.example.com", "another-made-up")  # a new address needs the key again, so the old one never goes there
    assert K.get("Voice").key == "another-made-up"
    K.remove("Voice"); K.remove("Voice")
    assert K.get("Voice") is None and len(K.saved()) == 1


def test_a_key_never_shows_when_an_entry_is_printed():
    K.put("Voice", "https://api.example.com", KEY)
    assert KEY not in repr(K.saved()) + str(K.get("Voice"))


@pytest.mark.parametrize("address", ["http://api.example.com", "http://localhost.example.com", "http://127.0.0.1.example.com", "http://127.0.0.2", "http://0.0.0.0", "ftp://localhost",
                                     "https://", "api.example.com", "", "https://user:pass@example.com", "https://localhost@example.com", "https://example.com?key=1", "https://example.com#a",
                                     "https://example.com:99999", "https://exa mple.com", "https://example.com\n.evil.com", "https://example.com\\@evil.com", "https://ex\u0430mple.com", "https://example.com/" + "a" * 600, None, 5])
def test_an_address_that_is_not_safe_is_refused(address):
    with pytest.raises(ToolError):
        K.put("Mine", address, KEY)
    assert K.saved() == []


@pytest.mark.parametrize("address", ["http://localhost", "http://127.0.0.1:11434/v1", "http://[::1]:8080", "https://api.example.com:8443/v1"])
def test_an_address_on_this_computer_or_with_https_is_taken(address):
    K.put("Mine", address, KEY)
    assert K.get("Mine").address == address


@pytest.mark.parametrize("key", ["", "  ", "two words", "line\nline", "k\u00e9y", "a" * 1281, None, 5])
def test_a_key_that_cannot_be_right_is_refused_and_not_repeated(key):
    with pytest.raises(ToolError) as e:
        K.put("Mine", "https://api.example.com", key)
    assert not (isinstance(key, str) and key.strip()) or key not in str(e.value)


@pytest.mark.parametrize("name", ["", " ", "a" * 41, "a\nb", "a*", None])
def test_a_name_that_windows_would_misread_is_refused(name):
    with pytest.raises(ToolError):
        K.put(name, "https://api.example.com", KEY)


def test_windows_refusing_is_said_without_the_key(monkeypatch):
    def refuse(*a): raise K.pywintypes.error(5, "CredWrite", f"no {KEY}")
    monkeypatch.setattr(K.win32cred, "CredWrite", refuse)
    with pytest.raises(ToolError) as e:
        K.put("Mine", "https://api.example.com", KEY)
    assert KEY not in str(e.value) and e.value.__cause__ is None and e.value.__suppress_context__


def test_a_saved_key_comes_before_the_file_but_only_for_its_own_address():
    (G.HOME / ".env").write_text("GEMINI_API_KEY=made-up-file", encoding="utf-8")
    K.put("Gemini", "https://elsewhere.example.com", KEY)  # the name alone says nothing
    assert G.key("gemini") == "made-up-file"
    K.put("Google", GEMINI, KEY)
    assert G.key("gemini") == KEY
    with pytest.raises(G.Stop): G.key("groq")


def test_a_store_that_fails_leaves_the_file_working(monkeypatch):
    (G.HOME / ".env").write_text("GEMINI_API_KEY=made-up-file", encoding="utf-8")
    def fail(*a): raise K.pywintypes.error(1312, "CredEnumerate", "no session")
    monkeypatch.setattr(K.win32cred, "CredEnumerate", fail)
    assert G.key("gemini") == "made-up-file"


# --- removing SOVA -------------------------------------------------------------
# Only by calling the functions: a second process would reach the user's own keys

def test_removing_sova_takes_every_key_of_sova_and_nothing_else(pretend_store):
    assert K.main("any") == 0 and K.main("clear") == 0
    pretend_store.kept["git:https://example.com"] = {"TargetName": "git:https://example.com"}
    K.put("Voice", "https://api.example.com", KEY); K.put("Mine", "https://api.example.com", KEY)
    assert K.main("any") == 3 and len(K.saved()) == 2  # asking removes nothing
    assert K.main("clear") == 0 and list(pretend_store.kept) == ["git:https://example.com"]


def test_a_key_that_stays_is_reported_and_does_not_keep_the_others(pretend_store, monkeypatch):
    K.put("A", "https://api.example.com", KEY); K.put("B", "https://api.example.com", KEY)
    delete = pretend_store.CredDelete
    def refuse(name, *a):
        if name.endswith("A"): raise K.pywintypes.error(5, "CredDelete", "Access is denied.")
        delete(name, *a)
    monkeypatch.setattr(pretend_store, "CredDelete", refuse)
    assert K.main("clear") == 3 and [s.name for s in K.saved()] == ["A"]


# --- the agreement -------------------------------------------------------------

def test_only_the_present_page_counts_as_agreed(tmp_path):
    for text, want in ((f"{PAGE} 2026-12-31", True), ("", False), (f"{PAGE - 1} 2026-12-31", False), (f"{PAGE}1 2026-12-31", False), ("yes", False)):
        save(tmp_path, agreed=text)
        assert agreed(settings(tmp_path)) is want
    assert agreed({}) is False and agreed({"agreed": True}) is False and agreed({"agreed": ["1"]}) is False
