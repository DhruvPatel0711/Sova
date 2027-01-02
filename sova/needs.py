"""Who answers each need: this computer, or a company the user chose. Read from the settings file, changed only in the SOVA window.
Design: docs/superpowers/specs/2026-12-31-own-keys-plan.md, section 3."""
from contextlib import suppress

from . import keys, online
from .config import agreed
from .online import DAY, Service
from .safety import ToolError

# The choices for each need, the first one is taken when nothing is saved. "on" is the Windows voice
NEEDS = {"requests": ("online", "local", "off"), "speech": ("local", "online", "off"), "spoken": ("off", "on", "online"), "pictures": ("local", "online", "off"),
         "windows": ("off", "online")}  # the loop in an app, for what the simple steps cannot do. Off until the user turns it on (decision 51)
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
    name, model = text("key"), text("model")
    try:
        saved = keys.saved()
    except ToolError:
        if need != "requests" or name:
            raise
        saved = []  # the key from the file still works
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
        return "There is no key for Google Gemini yet. Add one under Keys"
    except ToolError as e:
        return str(e)


def ready(config, need):
    with suppress(ToolError):
        return goes(config, need) and not missing(config, need)
    return False


# --- the check in the SOVA window: one call with something made up -----------

def check(home, need):
    """(does it work, what to say). Passing is not the same as tested."""
    from .config import settings
    from .safety import plain
    config = settings(home)
    if not goes(config, need):
        return False, "Turn online on and agree to the privacy page first"
    gate = online.for_sova(home / "online.db", 0, 30, what="check")  # with a pause of its own, so that a corrected name can be tried at once
    try:
        made = service(config, need)
        ends = lambda what: made and gate.db.execute("delete from blocked where model = ?", (f"{made.key} | {made.model} | {what}",))
        ends("check")  # the user may have put it right at the company since
        good, text = CHECKS[need](gate, made)
        good and ends(need)
        return good, text
    except online.Stop as e:
        return False, plain(e)
    except ToolError as e:
        return False, plain(e)
    finally:
        gate.db.close()


def _requests(gate, made):
    from .planner import Planner
    planner = Planner(["Documents"])
    planner.gate, planner.service = gate, made
    choice = planner.choose([{"role": "user", "content": "set the volume to 30"}], planner._online)
    right = (choice.tool, choice.args) == ("set_volume", {"percent": 30})
    return right, "It answers in the right form" if right else "It answers in the right form, but misunderstood a simple request"


def _speech(gate, made):
    from . import services
    from .safety import plain
    heard = plain(services.hear(gate.call, made, _windows_says("Find my notes from Monday")))[:80]
    return bool(heard), f"It heard “{heard}”. SOVA had said “Find my notes from Monday”" if heard else "It answers, but heard no words"


def _spoken(gate, made):
    from . import services
    from .speech import Player
    Player().play(*services.speak(gate.call, made, "This is how SOVA sounds."))
    return True, "It answers. You should hear it now"


def _pictures(gate, made):
    import io

    from PIL import Image, ImageDraw

    from . import services
    from .planner import LOOKING, SEEN, _reply_in
    from .safety import plain
    picture, out = Image.new("RGB", (320, 160), "white"), io.BytesIO()
    ImageDraw.Draw(picture).text((110, 50), "47", fill="black", font_size=64)
    picture.save(out, "PNG")
    reply = plain(_reply_in(services.see(gate.call, made, LOOKING, "<text>\n\n</text>\nQuestion: Which number is in the picture?", out.getvalue(), SEEN)))[:120]
    return "47" in reply, "It answers in the right form" if "47" in reply else f"It answers, but read a simple picture wrong: “{reply}”" if reply else "It answers, but SOVA cannot use it"


def _windows(gate, made):
    from .loop import ACT, FORM_ACT, Guide
    a = Guide(gate, made).act(ACT, "REQUEST: open the list of boats\n<window>\nwindow Harbour\n1 button Weather\n2 button Boats\n3 button Close\nDone so far:\nnothing\n</window>", FORM_ACT)
    right = [(s["do"], s["number"]) for s in a["steps"]] == [("press", 2)]
    return right, "It answers in the right form" if right else "It answers in the right form, but chose a wrong button in a simple window"


CHECKS = {"requests": _requests, "speech": _speech, "spoken": _spoken, "pictures": _pictures, "windows": _windows}


def _windows_says(text):
    """A recording to try speech with, made on this computer. No microphone is used."""
    import comtypes.client
    import numpy as np

    from .speech import PLAIN, windows_voice
    voice, memory = windows_voice(), comtypes.client.CreateObject("SAPI.SpMemoryStream", dynamic=True)
    memory.Format.Type = 18  # 16000 samples a second, 16 bits, one channel, as from the microphone
    voice.AudioOutputStream = memory
    voice.Speak(text, PLAIN)
    return np.frombuffer(bytes(memory.GetData()), "<i2").astype(np.float32) / 32768
