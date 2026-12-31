"""Who answers each need: this computer, or a company the user chose. Read from the settings file, changed only in the SOVA window.
Design: docs/superpowers/specs/2026-12-31-own-keys-plan.md, section 3."""
from contextlib import suppress

from . import keys, online
from .config import agreed
from .online import DAY, Service
from .safety import ToolError

# The choices for each need, the first one is taken when nothing is saved. "on" is the Windows voice
NEEDS = {"requests": ("online", "local", "off"), "speech": ("local", "online", "off"), "spoken": ("off", "on", "online"), "pictures": ("local", "online", "off")}
GEMINI = keys.COMPANIES["Google Gemini"]


def chosen(config, need):
    return config[need] if config.get(need) in NEEDS[need] else NEEDS[need][0]


def goes(config, need):
    """May this need go online? The switch for everything and the agreement come first."""
    return config.get("online", "on") == "on" and agreed(config) and chosen(config, need) == "online"


def days(config):
    """What the user set for calls a day, by the name of the key. None is no limit."""
    out, lines = {}, config.get("limits", [])
    for line in lines if isinstance(lines, list) else []:
        name, _, number = str(line).rpartition(" = ")
        if name and (number == "no limit" or number.isascii() and number.isdigit()):
            out[name] = None if number == "no limit" else int(number)
    return out


def limits(config, own):
    """With a number of the user's own, only that counts. Otherwise what Google's free plan was guessed to allow, or a number that keeps a surprise small."""
    if own.name in (mine := days(config)):
        return None, mine[own.name], None, None
    return online.MODELS[online.MODEL][1:] if own.address == GEMINI else (None, DAY, None, None)


def service(config, need):
    """The company for a need, or why there is none. For requests nothing chosen means the tested model with a key for Google. None then means the file of before is asked."""
    text = lambda name: str(config.get(f"{need}_{name}", "")).strip()
    saved, name, model = keys.saved(), text("key"), text("model")
    own = next((k for k in saved if k.name == name), None)
    if need == "requests" and not name:
        own = next((k for k in saved if k.address == GEMINI), None)
        if not own:
            return None
    if not own:
        raise ToolError(f"The key {name} is no longer there. Choose another one" if name else "Choose a key")
    if need == "requests" and not model and own.address == GEMINI:
        model = online.MODEL
    if not model:
        raise ToolError("Type the name of the model")
    if need == "spoken" and not text("voice"):
        raise ToolError("Type the name of the voice")
    return Service(own.address, model, text("voice"), own.name, limits(config, own))


def missing(config, need):
    """What keeps an online need from working, as a sentence, or "" if nothing does."""
    try:
        if service(config, need) is None:
            online.key("gemini")
        return ""
    except online.Stop:
        return "There is no key for Google Gemini yet. Add one below"
    except ToolError as e:
        return str(e)


def ready(config, need):
    with suppress(ToolError):
        return goes(config, need) and not missing(config, need)
    return False
