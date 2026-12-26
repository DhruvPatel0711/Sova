import sys

import pytest

sys.coinit_flags = 2  # tests use pywinauto on the main thread, where sounddevice has already set this COM mode. SOVA itself uses it on a thread of its own

from sova.safety import Folders
from sova.store import Store
from sova.tools import Session


@pytest.fixture
def box(tmp_path):
    """An allowed folder and a session that may use only that folder."""
    folder = tmp_path / "allowed"; folder.mkdir()
    store = Store(tmp_path / "home" / "log.db")
    session = Session(Folders([folder], protected=[tmp_path / "home"]), store)
    session.folder = folder.resolve()
    yield session
    store.close()
