import socket
import sys

import pytest

sys.coinit_flags = 2  # tests use pywinauto on the main thread, where sounddevice has already set this COM mode. SOVA itself uses it on a thread of its own

from sova import keys
from sova.safety import Folders
from sova.store import Store
from sova.tools import Session


@pytest.fixture(autouse=True)
def only_this_computer(monkeypatch, tmp_path_factory):
    """No test may reach the network, nor use the user's own counter of online calls or the keys in their SOVA folder and in this project's .env."""
    connect, online = socket.socket.connect, sys.modules.get("sova.online")

    def checked(self, address):
        assert self.family not in (socket.AF_INET, socket.AF_INET6) or address[0] in ("127.0.0.1", "::1", "localhost"), f"A test tried to reach the network: {address}"
        return connect(self, address)
    monkeypatch.setattr(socket.socket, "connect", checked)
    if online:
        home = tmp_path_factory.mktemp("online")
        monkeypatch.setattr(online, "ROOT", home)
        monkeypatch.setattr(online, "HOME", home)
        monkeypatch.setattr(online, "COUNTS", home / "online.db")


class PretendStore:
    """Windows' Credential Manager in memory. No test may read, write or delete the user's own keys."""
    CRED_TYPE_GENERIC, CRED_PERSIST_LOCAL_MACHINE = 1, 2

    def __init__(self): self.kept = {}

    def CredWrite(self, entry, flags=0): self.kept[entry["TargetName"]] = entry | {"CredentialBlob": entry["CredentialBlob"].encode("utf-16-le")}

    def CredEnumerate(self, start, flags=0):
        found = [e for name, e in self.kept.items() if name.startswith(start.removesuffix("*"))]
        if not found:
            raise keys.pywintypes.error(1168, "CredEnumerate", "Element not found.")
        return found

    def CredDelete(self, name, kind, flags=0):
        if self.kept.pop(name, None) is None:
            raise keys.pywintypes.error(1168, "CredDelete", "Element not found.")


@pytest.fixture(autouse=True)
def pretend_store(monkeypatch):
    store = PretendStore()
    monkeypatch.setattr(keys, "win32cred", store)
    return store


@pytest.fixture
def box(tmp_path):
    """An allowed folder and a session that may use only that folder."""
    folder = tmp_path / "allowed"; folder.mkdir()
    store = Store(tmp_path / "home" / "log.db")
    session = Session(Folders([folder], protected=[tmp_path / "home"]), store)
    session.folder = folder.resolve()
    yield session
    store.close()
