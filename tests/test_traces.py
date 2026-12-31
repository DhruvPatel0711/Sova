"""What online calls and SOVA's browser leave on this computer, and deleting it. Only made-up files in a temporary folder."""
import sqlite3
import time
from contextlib import closing

import pytest

from sova import online, traces
from sova.safety import ToolError

DAY = 86400


def counted(home, *days):
    """A counter as the gate makes it, with one call so many days ago each."""
    gate = online.Gate(home / "online.db")
    gate.db.executemany("insert into calls (time, model, tokens, status) values (?, 'm', 5, 200)", [(time.time() - d * DAY,) for d in days])
    gate.db.close()


def left(home):
    with closing(sqlite3.connect(home / "online.db")) as db:
        return [round((time.time() - t) / DAY) for t, in db.execute("select time from calls order by time desc")]


def test_calls_are_kept_for_31_days(tmp_path):
    counted(tmp_path, 0, 2, 30, 32, 400)
    traces.tidy(tmp_path)
    assert left(tmp_path) == [0, 2, 30]


def test_deleting_the_count_keeps_the_last_day_or_the_limit_would_start_again(tmp_path):
    counted(tmp_path, 0, 0.5, 2, 30)
    assert traces.calls(tmp_path) == {"all": 4, "old": 2}
    traces.forget_calls(tmp_path)
    assert traces.calls(tmp_path) == {"all": 2, "old": 0}
    gate = online.Gate(tmp_path / "online.db")
    assert gate.used("m", DAY)[0] == 2
    gate.db.close()


def test_without_a_counter_nothing_is_made(tmp_path):
    traces.tidy(tmp_path); traces.forget_calls(tmp_path)
    assert traces.calls(tmp_path) == {"all": 0, "old": 0} and not list(tmp_path.iterdir())
    sqlite3.connect(tmp_path / "online.db").close()
    traces.tidy(tmp_path)
    assert traces.calls(tmp_path) == {"all": 0, "old": 0}


def browsed(home):
    (home / "browser" / "Default").mkdir(parents=True)
    cookies = home / "browser" / "Default" / "Cookies"; cookies.write_text("made up")
    return cookies


def test_the_browsers_data_goes_and_nothing_else(tmp_path):
    browsed(tmp_path); (tmp_path / "log.db").write_text("history")
    assert traces.browsed(tmp_path)
    traces.forget_browser(tmp_path)
    assert not traces.browsed(tmp_path) and [p.name for p in tmp_path.iterdir()] == ["log.db"]
    traces.forget_browser(tmp_path)  # a second click breaks nothing


def test_an_open_browser_keeps_all_of_its_data(tmp_path):
    with open(browsed(tmp_path)):
        with pytest.raises(ToolError, match="Close SOVA's browser window"):
            traces.forget_browser(tmp_path)
        assert (tmp_path / "browser" / "Default" / "Cookies").read_text() == "made up"


def test_what_an_interrupted_deletion_left_goes_the_next_time(tmp_path):
    browsed(tmp_path); (tmp_path / "browser").rename(tmp_path / traces.GOING)
    assert traces.browsed(tmp_path)
    browsed(tmp_path); traces.forget_browser(tmp_path)
    assert not list(tmp_path.iterdir())
