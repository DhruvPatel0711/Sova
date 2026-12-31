"""Where SOVA looks for the keys: the project's file first, then the user's own SOVA folder, which an update never touches."""
import pytest

import sova.online as G


@pytest.fixture
def places(tmp_path, monkeypatch):
    project, home = tmp_path / "project", tmp_path / "home"
    for name, folder in (("ROOT", project), ("HOME", home)):
        folder.mkdir()
        monkeypatch.setattr(G, name, folder)
    return project / ".env", home / ".env"


def test_an_installed_sova_reads_the_users_own_file(places):
    places[1].write_text("GEMINI_API_KEY=made-up-home", encoding="utf-8")
    assert G.key("gemini") == "made-up-home"


def test_the_projects_file_comes_first(places):
    for file, value in zip(places, ("made-up-project", "made-up-home")): file.write_text(f"GEMINI_API_KEY={value}", encoding="utf-8")
    assert G.key("gemini") == "made-up-project"


def test_a_project_file_without_this_key_does_not_hide_the_users(places):
    places[0].write_text("GROQ_API_KEY=other", encoding="utf-8")
    places[1].write_text("GEMINI_API_KEY=made-up-home", encoding="utf-8")
    assert G.key("gemini") == "made-up-home"


def test_the_error_tells_a_missing_file_from_a_missing_key(places):
    with pytest.raises(G.Stop, match="was not found"): G.key("gemini")
    places[1].write_text("GEMINI_API_KEY=", encoding="utf-8")
    with pytest.raises(G.Stop, match="No key named"): G.key("gemini")
