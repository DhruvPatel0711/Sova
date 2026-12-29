"""The check scripts leave no temporary folders behind."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from evals.helpers import remove, share_counter, temp_folder
from sova import app, online

START = """import atexit, sys, threading
from evals.helpers import temp_folder
t = temp_folder(); (t / "home").mkdir(); f = open(t / "home" / "log.db", "w"); print(t, flush=True)
"""


@pytest.mark.parametrize("end, code", [("f.close()", 0), ("f.close(); sys.exit(3)", 3), ("f.close(); raise SystemExit('Timed out')", 1), ("f.close(); 1 / 0", 1),
                                       ("atexit.register(f.close); 1 / 0", 1), ("threading.Timer(1, f.close).start(); 1 / 0", 1)])
def test_a_script_deletes_its_folder_however_it_ends(end, code, tmp_path):
    other = tmp_path / "tmpother"; other.mkdir()
    ran = subprocess.run([sys.executable, "-c", START + end], capture_output=True, text=True, cwd=Path(__file__).parents[1], env=os.environ | {"TEMP": str(tmp_path), "TMP": str(tmp_path)})
    made = Path(ran.stdout.split("\n")[0])
    assert ran.returncode == code and made.parent == tmp_path, ran.stderr
    assert list(tmp_path.iterdir()) == [other] and "STILL THERE" not in ran.stdout


def test_a_folder_that_stays_is_named(capsys):
    t = temp_folder()
    with open(t / "held.txt", "w"):
        assert not remove(t, 0.3)
    assert f"STILL THERE: {t}" in capsys.readouterr().out
    assert remove(t) and not t.exists() and remove(t)


def test_only_a_folder_of_its_own_is_deleted(tmp_path):
    with pytest.raises(ValueError):
        remove(tmp_path)
    assert tmp_path.exists()


def test_a_check_with_temporary_settings_uses_the_shared_counter(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "for_sova", app.for_sova); monkeypatch.setattr(online, "COUNTS", tmp_path / "shared.db")
    share_counter()
    app.for_sova(tmp_path / "own.db").db.close()
    assert (tmp_path / "shared.db").exists() and not (tmp_path / "own.db").exists()
