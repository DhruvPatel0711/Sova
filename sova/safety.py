"""What SOVA may touch. Every path and every name taken from a document goes through here."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

DEVICES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {f"{d}{n}" for d in ("COM", "LPT") for n in "123456789¹²³"}
ILLEGAL = re.compile(r'[<>:"/\\|?*]')


class ToolError(Exception):
    """An action could not be done. The message is shown to the user."""


class Refused(ToolError):
    """A safety rule stopped the action."""


class NotVerified(ToolError):
    """The action ran, but the check afterwards failed."""


class Unknown(NotVerified):
    """The action may or may not have happened. It is never repeated: only the user can find out."""


def _hidden(ch):
    """Control and invisible characters, including the ones that reverse text direction."""
    return unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Zl", "Zp")


def plain(text):
    """Text that is safe to print: no terminal codes, line breaks or invisible characters."""
    return "".join(" " if _hidden(c) else c for c in str(text))


def _is_device(name):
    return name.split(".")[0].rstrip().upper() in DEVICES


def clean_name(text, limit=80):
    """Turn untrusted text into one file or folder name, or None if nothing usable is left."""
    text = unicodedata.normalize("NFC", plain(text))
    name = " ".join(ILLEGAL.sub(" ", text).split())[:limit].strip(". ")
    return name if any(c.isalnum() for c in name) and not _is_device(name) else None


class Folders:
    """The folders the user allowed. Nothing is allowed by default; `protected` wins over `allowed`."""

    def __init__(self, allowed, protected=()):
        self.allowed = []
        for folder in allowed:
            real = Path(folder).resolve()
            if not Path(folder).is_absolute() or not real.is_dir():
                raise Refused(f"Allowed folder does not exist: {plain(folder)}")
            self.allowed.append(real)
        self.protected = [Path(p).resolve() for p in protected]

    def check(self, path):
        """Return the real path, or raise Refused."""
        raw = str(path)
        if not re.match(r"[A-Za-z]:[\\/]", raw):
            raise Refused(f"Not a full path on a drive: {plain(raw)}")
        for part in filter(None, re.split(r"[\\/]", raw[3:])):
            if ILLEGAL.search(part) or any(ord(c) < 32 for c in part) or part[-1] in ". " or _is_device(part):
                raise Refused(f"Name is not allowed: {plain(raw)}")
        real = Path(raw).resolve()
        if not any(real.is_relative_to(a) for a in self.allowed):
            raise Refused(f"Outside the allowed folders: {plain(raw)}")
        if any(real.is_relative_to(p) or p.is_relative_to(real) and real not in self.allowed for p in self.protected):
            raise Refused(f"SOVA's own files are off limits: {plain(raw)}")
        return real


def _key(tool, args):
    return json.dumps([tool, args], sort_keys=True, default=str)


class Approval:
    """The user's yes to one exact list of actions. Each action can be used once."""

    def __init__(self, actions):
        keys = [_key(tool, args) for tool, args in actions]
        self.id = hashlib.sha256("\n".join(keys).encode()).hexdigest()[:12]
        self._left = keys
        self.actions = actions

    def use(self, tool, args):
        try:
            self._left.remove(_key(tool, args))
        except ValueError:
            raise Refused("This exact action was not approved") from None
