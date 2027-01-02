"""Finding a button or box by what the user called it, and spotting the ones SOVA must never touch. Shared by apps and web pages."""
import difflib
import re

from .safety import plain

NUMBERS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten".split())}
SIGNS = {"+": "plus", "-": "minus", "*": "multiply by", "×": "multiply by", "/": "divide by", "÷": "divide by", "=": "equals", ".": "decimal separator", ",": "decimal separator", "(": "left parenthesis", ")": "right parenthesis", "%": "percent"}
EMPTY = set("the a an my button box field page tab option called named icon link to on".split())
# Looked for in everything a box says about itself: label, name, id, type and what the browser would fill in.
SECRET = re.compile(r"pass(word|wd|code|phrase|key)|\bpwd|\bpw\b|\bpin\b|pin.?(code|number)|one.?time|\botp\b|2fa|\bmfa\b|totp|(verification|security|authenticat\w+|login|sms|backup|recovery).?(code|key|answer)|\bcv[cv]2?\b|\bcsc\b|\bcc.?(number|num|exp|csc|name)"
                    r"|card.?(no\b|num|holder|details|code)|(credit|debit|bank|payment).?card|\biban\b|\bbic\b|(account|routing).?n(o\b|um)|sort.?code|\bssn\b|social.?security|passport|aadhaar|\bseed\b|private.?key|api.?key|secret|\bupi\b", re.I)
# Words on a button that reaches other people, costs money or is hard to undo.
OUTWARD = re.compile(r"\b(send|submit|post|publish|share|pay|buy|order|purchase|checkout|book|confirm|delete|remove|erase|reset|clear all|format|uninstall|sign (in|up|out)|log (in|out)|transfer|call|reply|install)\b", re.I)
# Words on a button that can overwrite or drop something.
LOSES = re.compile(r"\b(save|replace|overwrite|discard|empty|cut|close|don.?t save)\b", re.I)  # words: safety


def outward(button):
    """This button may send, buy or delete. "Clear" and "Reset" alone are the keys of a calculator, and "Use Word Document Format" formats no disk."""
    return any(m[0].casefold() != "format" or not m.start() for m in OUTWARD.finditer(button)) and not re.fullmatch(r"clear( entry)?|reset", button, re.I)


def risky(button):
    """This button may send, buy, delete or overwrite. Auto mode shows a card for it."""
    return outward(button) or bool(LOSES.search(button))


def key(text):
    """A label the way it sounds: no case or signs, and number words as digits."""
    text = SIGNS.get(text.strip(), text)
    return "".join(NUMBERS.get(w, w) for w in re.findall(r"[^\W\d_]+|\d+", text.casefold()))


def words(text):
    return {NUMBERS.get(w, w) for w in re.findall(r"[^\W\d_]+|\d+", SIGNS.get(text.strip(), text).casefold())} - EMPTY


def find(said, labels, exact=False):
    """(places in `labels` that fit, True if they were only similar). The closest kind of match wins."""
    want = words(said)
    if not want:
        return [], False
    if same := [i for i, x in enumerate(labels) if key(x) == key(said)] or [i for i, x in enumerate(labels) if words(x) == want]:
        return same, False
    if exact:
        return [], False
    # A longer label may do more than was said: "Save" is not "Save and send"
    if part := [i for i, x in enumerate(labels) if want <= words(x) and not OUTWARD.search(" ".join(words(x) - want))]:
        return part, False
    if part := [i for i, x in enumerate(labels) if words(x) and words(x) <= want]:
        most = max(len(words(labels[i])) for i in part)
        return [i for i in part if len(words(labels[i])) == most], False
    close = difflib.get_close_matches(key(said), {key(x) for x in labels}, n=5, cutoff=0.7)
    close = [i for i, x in enumerate(labels) if key(x) in close or want <= words(x)]
    return close, bool(close)


def clean(text, limit=80):
    return " ".join(plain(text or "").split())[:limit]


def looks_secret(text):
    """A card number is refused whatever the box is called."""
    digits = re.sub(r"[ -]", "", text)
    if not re.fullmatch(r"\d{13,19}", digits):
        return False
    total = sum(sum(divmod(int(d) * (1 + i % 2), 10)) for i, d in enumerate(reversed(digits)))
    return total % 10 == 0
