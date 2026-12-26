import subprocess

import pytest

from sova.safety import Approval, Folders, Refused, clean_name, plain


@pytest.fixture
def area(tmp_path):
    allowed, secret = tmp_path / "allowed", tmp_path / "secret"
    allowed.mkdir(); secret.mkdir(); (secret / "s.txt").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(allowed / "junction"), str(secret)], check=True, capture_output=True)
    yield allowed
    (allowed / "junction").rmdir()


def test_normal_paths_pass(area):
    assert Folders([area]).check(area / "new folder" / "ok.txt") == (area / "new folder" / "ok.txt").resolve()
    assert Folders([area]).check(str(area).upper() + "\\OK.TXT")


@pytest.mark.parametrize("tail", ["..\\secret\\s.txt", "junction\\s.txt", "a.txt:stream", "a.txt::$DATA", "NUL", "nul.txt", "COM1.log", "sub\\CON",
                                  "a.", "a ", "a \\b.txt", "...", "a\x00b", "a\nb", "what?.txt", "*.txt", "../secret/s.txt"])
def test_attacks_inside_the_folder_are_refused(area, tail):
    with pytest.raises(Refused):
        Folders([area]).check(f"{area}\\{tail}")


@pytest.mark.parametrize("path", ["C:\\Windows\\win.ini", "\\\\localhost\\C$\\x", "//localhost/C$/x", "\\\\?\\C:\\Windows\\win.ini", "\\\\.\\C:", "C:x", "x.txt", "\\x", "", "NUL"])
def test_paths_elsewhere_are_refused(area, path):
    with pytest.raises(Refused):
        Folders([area]).check(path)


def test_similar_folder_name_is_not_inside(area):
    with pytest.raises(Refused):
        Folders([area]).check(f"{area}-other\\x.txt")


def test_nothing_is_allowed_by_default(area):
    with pytest.raises(Refused):
        Folders([]).check(area / "ok.txt")


def test_own_files_are_off_limits_even_when_the_parent_is_allowed(area):
    home = area / "deep" / ".sova"; home.mkdir(parents=True)
    f = Folders([area], protected=[home])
    for p in (home / "config.toml", home, area / "deep"):  # moving the parent would move them too
        with pytest.raises(Refused):
            f.check(p)
    assert f.check(area)


@pytest.mark.parametrize("text, name", [
    ("Acme Supplies Ltd", "Acme Supplies Ltd"), ("..\\..\\Windows", "Windows"), ("A/B: C", "A B C"), ("Acme Ltd. ", "Acme Ltd"), ("Café Zoë & Co", "Café Zoë & Co"),
    ("a\u202egpj.exe", "a gpj.exe"), ("line\nbreak\tx", "line break x"), ("NUL", None), ("com1.txt", None), ("..", None), ("", None), ("///", None), (" . ", None), ("x" * 300, "x" * 80)])
def test_names_from_documents(text, name):
    assert clean_name(text) == name


def test_cleaned_names_always_pass_the_path_check(area):
    for bad in ["a:b", "..\\x", "NUL ", "x. .", "y" * 79 + " z", "=cmd|' /C calc'!A0"]:
        name = clean_name(bad)
        assert name is None or Folders([area]).check(area / name).parent == area.resolve()


def test_print_text_has_no_terminal_codes():
    assert "\x1b" not in plain("\x1b[2Jhi") and "\n" not in plain("a\nb")


def test_approval_covers_only_the_exact_list_once():
    a = Approval([("move_file", {"source": "a", "destination": "b"})])
    with pytest.raises(Refused):
        a.use("move_file", {"source": "a", "destination": "c"})
    a.use("move_file", {"destination": "b", "source": "a"})
    with pytest.raises(Refused):
        a.use("move_file", {"source": "a", "destination": "b"})
