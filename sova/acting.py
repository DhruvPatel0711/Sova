"""Requests for apps and web pages, once the model has chosen one (see planner.py). A second small answer copies out of the user's words what to press, and what goes where.
It never sees what is on a page or in a window. The labels it names are looked up there by Python."""
import re
from typing import Literal

from pydantic import Field

from .labels import SECRET, looks_secret, words
from .planner import Shape, _numbers, _written_out, outside  # noqa: F401 (outside is used through this module)
from .safety import plain

# words: user yes 2026-12-27. A brake: it can only stop a press, never cause one
NOT_YET = re.compile(r"\b(don'?t|do not|without|never|not)\b[^.;]{0,24}\b(press|click|submit|send|post)\w*\b|\b(before|not) (sending|submitting)\b", re.I)
SMALL = set("what when where who how which why is are was does do did can i the a an of for to on in at and or it its me my this that page site website read tell say says according please much many find out go open show from by be about with up you".split())


def secret(text):
    return bool(SECRET.search(text))


CARD_NUMBER = re.compile(r"\d(?:[ -]?\d){12,18}")
TYPED = re.compile(r"\b(typ(e|es|ed|ing)|fill\w*|enter|sign(ing)? ?(in|up)|log(ging)? ?(in|on))\b", re.I)


def keepable(text):
    """May the history hold these words? Not if they speak of a password, a code or a card."""
    return not secret(text) and not any(looks_secret(m[0]) for m in CARD_NUMBER.finditer(text))


def types(text):
    """The user wants something typed somewhere. A password in it cannot be recognised, so such words are never kept."""
    return bool(TYPED.search(text))


def lines_about(question, text):
    """The lines of a page that fit a question best, at most three. Empty if none does, or if the user wants the whole page."""
    root = lambda w: re.sub(r"(ing|s)$", "", w) if len(w) > 4 else w
    want = {root(w) for w in words(question) if w not in SMALL}
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    score = [len(want & {root(w) for w in words(line)}) for line in lines]
    best = max(score, default=0)
    return [line for line, s in zip(lines, score) if s == best][:3] if best else []


Copied = Field("", pattern=r'^[^{}"\\\n]*$', max_length=600)


class Step(Shape):
    do: Literal["press", "type"]
    into: str = Copied
    what: str = Copied


class Steps(Shape):
    steps: list[Step] = Field(max_length=15)


class Filled(Shape):
    box: str = Copied
    value: str = Copied


class Form(Shape):
    boxes: list[Filled] = Field(max_length=15)
    button: str = Copied


APP = """You turn a request into steps for one Windows app. Only two kinds of step exist:
press: a button, page or tab. "what" is its name in the user's words, without words like button, page or tab. "into" stays empty.
type: text into a box. "what" is the text exactly as the user said it. "into" is the name of the box, only if the user named one.
A calculation is one type step. "what" holds only its numbers and + - * / signs. "Take 3 from 10" is 10-3.
Do only what was asked, in that order. Never add a step for opening the app. Leave out the name of the app.
Reply only with JSON on one line. Examples:
In Paint, choose Brushes and then press Undo
{"steps":[{"do":"press","into":"","what":"Brushes"},{"do":"press","into":"","what":"Undo"}]}
Write a list for the picnic: bread, jam in WordPad
{"steps":[{"do":"type","into":"","what":"a list for the picnic: bread, jam"}]}
Make a memo in WordPad saying the shop shuts early
{"steps":[{"do":"type","into":"","what":"the shop shuts early"}]}
Put Rome in the City box of Weather and hit Find
{"steps":[{"do":"type","into":"City","what":"Rome"},{"do":"press","into":"","what":"Find"}]}
Divide 81 by 9, then add 4 in the sums app
{"steps":[{"do":"type","into":"","what":"81/9+4"}]}
Start the metronome in Music Tools
{"steps":[{"do":"press","into":"","what":"metronome"},{"do":"press","into":"","what":"Start"}]}
Register a boat called Lark with length 12 in Harbour and save it
{"steps":[{"do":"type","into":"name","what":"Lark"},{"do":"type","into":"length","what":"12"},{"do":"press","into":"","what":"Save"}]}"""

WEB = """You copy out of a request what the user wants filled in on a web form.
boxes: one entry for each value the user gave. "box" is the name of the box in the user's words, "value" is the value exactly as the user said it, without words around it.
button: the button the user wants pressed now, in their words: its name, or the word they used for it, such as send. "" if they did not ask for it, or said not to yet.
Never add a box or value the user did not say. Reply only with JSON on one line. Examples:
Fill in the order form on the page: colour dark green, size 42
{"boxes":[{"box":"colour","value":"dark green"},{"box":"size","value":"42"}],"button":""}
Put 14 Lake View in the street box and click Next
{"boxes":[{"box":"street","value":"14 Lake View"}],"button":"Next"}
Reserve a boat on the page for 3 hours on 2 May 2027 under the name Ida Berg
{"boxes":[{"box":"hours","value":"3"},{"box":"date","value":"2 May 2027"},{"box":"name","value":"Ida Berg"}],"button":""}
Now submit it
{"boxes":[],"button":"submit"}
I am Rui Costa and I would like the family ticket
{"boxes":[{"box":"name","value":"Rui Costa"},{"box":"ticket","value":"family"}],"button":""}"""

STEPS_SCHEMA, FORM_SCHEMA = _written_out(Steps), _written_out(Form)


def as_said(value, text):
    """The value in the user's own spelling, or None if the user did not say it."""
    parts = re.findall(r"\w+", value)
    if not parts:
        return None
    if m := re.search(r"\W+".join(map(re.escape, parts)), text, re.I):
        return m[0]
    return plain(value) if words(value) and words(value) <= words(text) else None


def sum_said(value, text):
    """A calculation is right only if it uses exactly the numbers the user said."""
    line = re.sub(r"\s", "", value).rstrip("=").replace("x", "*").replace("×", "*").replace("÷", "/")
    if not re.fullmatch(r"[\d.()+*/%-]*\d[\d.()+*/%-]*", line) or not re.search(r"\d[)%]*[+*/%-]", line):
        return None
    return line if sorted(_numbers(line)) == sorted(_numbers(text)) else None


def steps(found, text):
    """The model's steps with only what the user said. Returns None if something is missing."""
    out = []
    for s in found.steps:
        if s.do == "press":
            if what := as_said(s.what, text):
                out.append({"do": "press", "what": what})
        else:
            what = sum_said(s.what, text) or as_said(s.what, text)
            if not what:
                return None
            out.append({"do": "type", "what": what, "into": s.into if words(s.into) and words(s.into) <= words(text) else "", "sum": bool(sum_said(s.what, text))})
    return out or None


def form(found, text):
    boxes = [{"box": b.box, "value": v} for b in found.boxes if b.box.strip() and (v := as_said(b.value, text))]
    return {"boxes": boxes, "button": "" if NOT_YET.search(text) else as_said(found.button, text) or ""}
