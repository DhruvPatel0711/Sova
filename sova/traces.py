"""What online calls and SOVA's own browser leave in the settings folder, and how it goes away. The history has its own way, in store.py."""
import shutil
import sqlite3
import time
from contextlib import closing

from .safety import ToolError

DAY = 86400
KEPT = 31  # days
GOING = "browser.old"  # the browser's folder while it is being deleted


def _calls(home, order, *values):
    path = home / "online.db"
    if not path.exists():
        return None
    try:
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            return db.execute(order, values).fetchone()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):  # made, but never used
            return None
        raise ToolError("The count of online calls is in use. Try again in a moment") from None
    except sqlite3.DatabaseError:
        raise ToolError("The count of online calls could not be read") from None


def calls(home):
    """How many are kept, and how many of them the user may delete."""
    every, old = _calls(home, "select count(*), coalesce(sum(time <= ?), 0) from calls", time.time() - DAY) or (0, 0)
    return {"all": every, "old": old}


def tidy(home):
    _calls(home, "delete from calls where time <= ?", time.time() - KEPT * DAY)


def forget_calls(home):
    """All but the last 24 hours: without those the limit for a day would start again, and could cost the user money."""
    _calls(home, "delete from calls where time <= ?", time.time() - DAY)


def end_pause(home, name, gemini):
    """A new key was saved under this name, so what the old one was refused for no longer counts. `gemini`: also for SOVA's own Gemini models, which take any key for that address."""
    _calls(home, "delete from blocked where substr(model, 1, length(?1)) = ?1 or ?2 and model like 'gemini%'", f"{name} | ", gemini)


def browsed(home):
    return (home / "browser").exists() or (home / GOING).exists()


def forget_browser(home):
    """Sign-ins, cookies and visits. Renamed first: Windows refuses that while Edge has a file open, so nothing is ever half deleted under an open window."""
    try:
        if (home / GOING).exists():
            shutil.rmtree(home / GOING)
        if (home / "browser").exists():
            try:
                (home / "browser").rename(home / GOING)
            except OSError:
                raise ToolError("Close SOVA's browser window first, then delete again") from None
            shutil.rmtree(home / GOING)
    except OSError:
        raise ToolError("Not all of the browser's data could be deleted. Try again in a moment") from None
