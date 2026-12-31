"""The user's own keys for online models, in Windows Credential Manager. Never shown, logged or put into an error.
Design: docs/superpowers/specs/2026-12-31-own-keys-plan.md, section 7."""
import re
import sys
from contextlib import suppress
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import pywintypes
import win32cred

from .safety import ToolError

ENTRY = "SOVA key: "  # what the user sees in Windows, with the name behind it
LONGEST = 1280  # characters: Windows keeps 2560 bytes and uses two for each
HERE = ("localhost", "127.0.0.1", "::1")
NOT_FOUND = 1168
# Where the key of a company goes, without "/chat/completions". The user types the address only for another one
COMPANIES = {"Google Gemini": "https://generativelanguage.googleapis.com/v1beta/openai", "OpenAI": "https://api.openai.com/v1", "Groq": "https://api.groq.com/openai/v1",
             "Mistral": "https://api.mistral.ai/v1", "OpenRouter": "https://openrouter.ai/api/v1", "Claude": "https://api.anthropic.com/v1"}


# What each company says it does with what it gets. The user opens these from the privacy page
RULES = {"Google Gemini": "https://ai.google.dev/gemini-api/terms", "OpenAI": "https://developers.openai.com/api/docs/guides/your-data", "Groq": "https://console.groq.com/docs/your-data",
         "Mistral": "https://legal.mistral.ai/terms/privacy-policy", "OpenRouter": "https://openrouter.ai/docs/guides/privacy/data-collection", "Claude": "https://www.anthropic.com/legal/commercial-terms"}


@dataclass(frozen=True)
class Saved:
    name: str
    address: str
    key: str = field(repr=False)


def tidy(address):
    """An address a key may be sent to: https, or a program on this computer."""
    if not isinstance(address, str) or not re.fullmatch(r"[!-\[\]-~]{1,500}", address := address.strip()):  # visible ASCII without the backslash, which programs read in different ways
        raise ToolError("This address cannot be used. It should look like https://api.example.com/v1")
    try:
        parts = urlsplit(address)
        parts.port  # raises if it is no number up to 65535
    except ValueError:
        raise ToolError("This address cannot be read") from None
    if not parts.hostname or "@" in parts.netloc or parts.query or parts.fragment:
        raise ToolError("This address cannot be used. Leave out names, keys and everything after ? or #")
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in HERE):
        raise ToolError("The address must start with https://, or the key could be read on the way")
    return address.rstrip("/")


def put(name, address, key):
    """Save a key together with its address. They are never changed apart, so a key only ever goes where the user meant it to go."""
    if not isinstance(name, str) or not re.fullmatch(r"\w[\w .()-]{0,39}", name := name.strip()):
        raise ToolError("Give the key a short name, up to 40 letters and numbers")
    address = tidy(address)
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]+", key := key.strip()):
        raise ToolError("This does not look like a key. Copy it again, without spaces")
    if len(key) > LONGEST:
        raise ToolError(f"This key is too long. Windows keeps up to {LONGEST} characters")
    try:
        win32cred.CredWrite({"Type": win32cred.CRED_TYPE_GENERIC, "TargetName": ENTRY + name, "UserName": address, "CredentialBlob": key, "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE})
    except pywintypes.error as e:
        raise ToolError(f"Windows did not save the key (error {e.winerror})") from None


def saved():
    """All saved keys, by name."""
    try:
        found = win32cred.CredEnumerate(ENTRY + "*")
    except pywintypes.error as e:
        if e.winerror == NOT_FOUND:
            return []
        raise ToolError(f"Windows did not give the saved keys (error {e.winerror})") from None
    return sorted((Saved(e["TargetName"].removeprefix(ENTRY), e["UserName"] or "", e["CredentialBlob"].decode("utf-16-le", "replace")) for e in found), key=lambda s: s.name.casefold())


def get(name):
    return next((s for s in saved() if s.name == name), None)


def remove(name):
    try:
        win32cred.CredDelete(ENTRY + name, win32cred.CRED_TYPE_GENERIC)
    except pywintypes.error as e:
        if e.winerror != NOT_FOUND:
            raise ToolError(f"Windows did not remove the key (error {e.winerror})") from None


def clear():
    """Remove every key SOVA saved. True only when Windows then lists none."""
    for own in saved():
        with suppress(ToolError):  # the others still go; what is left shows in the list
            remove(own.name)
    return not saved()


def main(what):
    """For the removal of SOVA (installer/sova.iss), which sees only a number. 0: no key is left, 3: there are keys. Python itself ends with 1 when it fails."""
    left = not clear() if what == "clear" else bool(saved())
    return 3 if left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
