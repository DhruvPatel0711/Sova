"""Requests for apps and web pages. Python tells them apart from their wording, so everything else reaches the model exactly as before.
Opening, searching and reading need no model. For the rest the model only copies out of the user's words: what to press, and what goes where.
It never sees what is on a page or in a window. The labels it names are looked up there by Python."""
import re
from typing import Literal

from pydantic import Field

from .labels import SECRET, looks_secret, words
from .planner import KINDS_OF_FILE, Shape, _numbers, _written_out
from .safety import plain

FILES = re.compile(rf"\b(files?|folders?|documents?|pdfs?|spreadsheets?|invoices?|receipts?)\b", re.I)
SITE = re.compile(r"(?<![\w@./\\-])((?:https?://)?(?:(?:[a-z0-9](?:[\w-]*\w)?\.)+[a-z]{2,24}|localhost)(?::\d{1,5})?(?:/[^\s<>\"',;]*)?)(?![\w@])", re.I)
BEFORE = re.compile(r"(\b(on|at|to|in|into|open|visit|read|is|are|does|browse|see|show|show me|load|website|site|page|form|address|says?|check|using|with)|^)\s*(the )?(website |site |page |form )?$", re.I)
POLITE = r"\s*(?:(?:please|hey|ok|okay|now|sova|then|can you|could you|would you|i want to|i want you to|let's)[, ]+)*"
SEARCH = [re.compile(POLITE + p + r"\W*", re.I) for p in (
    r"(?:do a )?(?:search|look|google search|web search)(?: on| in)? (?:the )?(?:web|internet|online|google|bing)(?: for| about)? (.+?)(?: please)?",
    r"(?:google|bing) (?!drive|docs|chrome|maps?\b)(.+?)(?: please)?",
    r"(?:search for|search|look up|look for|find out about|find out|find|look) (.+?) (?:online|on the (?:web|internet)|on google|on bing|with google|with bing)(?: please)?",
    r"(?:open|go to|visit|take me to) (?:the )?(?:website|web ?site|site|web page|homepage) (?:of |for |called )?([\w .&-]+?)", r"(?:open|go to|visit|take me to) (?:the )?([\w .&-]+?) (?:website|web ?site|homepage)")]
FILL = re.compile(r"\b(fill|enter|typ(e|ing)|put|write|set|choose|select|pick|tick|untick|check the|sign ?up|register|book|join|report|order|apply|under the name|my \w+ is|with (the )?(name|email|address|phone))\b", re.I)
PUSH = re.compile(r"\b(press|click|hit|tap|push|submit|send|post)\b", re.I)
NOT_YET = re.compile(r"\b(don'?t|do not|without|never|not)\b[^.;]{0,24}\b(press|click|submit|send|post)\w*\b|\b(before|not) (sending|submitting)\b", re.I)
ASKS = re.compile(r"\?|^\s*(what|when|where|who|how|which|why|is|are|does|do|can i)\b|\b(read|tell me|say|says|find out|according to)\b", re.I)
PAGEY = re.compile(r"\b(box|field|form|web ?page|website|site|(?<!first )(?<!last )page(?! (of|\d)))\b", re.I)
SMALL = set("what when where who how which why is are was does do did can i the a an of for to on in at and or it its me my this that page site website read tell say says according please much many find out go open show from by be about with up you".split())


def outside(text):
    """Speech says "library dot test slash join"."""
    text = re.sub(r"(?<=\w) dot (?=\w)", ".", text)
    return re.sub(r"(?<=\.\w\w\w) slash (?=\w)|(?<=\.\w\w\w\w) slash (?=\w)|(?<=\.\w\w) slash (?=\w)", "/", text)


def site(text):
    """(the web address the user said, the request without it), or (None, text). Names of files are no addresses."""
    said = outside(text)
    for m in SITE.finditer(said):
        found = m[1].rstrip(".,;:!?)")
        name = re.sub(r"^https?://", "", found, flags=re.I).split("/")[0].split(":")[0]
        if "/" not in found and name.rsplit(".", 1)[-1].casefold() in KINDS_OF_FILE or not BEFORE.search(said[:m.start()]) and "://" not in found:
            continue
        if FILES.search(said) and not re.match(POLITE + r"(open|go to|visit|read|on|at|fill|browse)\b", said, re.I):
            continue
        return found, said[:m.start()] + "the page" + said[m.start(1) + len(found):]
    return None, text


def search(text):
    """What to look for on the web, in the user's own words."""
    for p in SEARCH:
        if m := p.fullmatch(text):
            return m[1].strip(" .?!\"'")


def web(text, labels=None):
    """What the user wants on a web page, or None if this is no such request. `labels` are the boxes of the page that is open now, or None without one."""
    where, rest = site(text)
    if where is None:
        if (words_ := search(text)) and not FILES.search(text):
            return {"site": "", "search": words_, "fill": False, "read": None}
        if labels is None or FILES.search(text):
            return None
        fills = FILL.search(text) and (PAGEY.search(text) or any(words(x) and re.search(rf"\b(in|into|as|for|to|is)( the| my)? {re.escape(x)}\b", text, re.I) or re.match(rf"\s*(fill in|enter|set|put)( the| my)? {re.escape(x)}\b", text, re.I) for x in labels))
        pushes = re.match(POLITE + r"(press|click|hit|tap|push|submit|send( (it|that|this|the (form|report|request|booking|order)))?( off| now| please)*\W*$)", text, re.I)
        reads = PAGEY.search(text) and ASKS.search(text)
        if not (fills or pushes or reads):
            return None
        return {"site": "", "search": "", "fill": bool(fills or pushes), "read": None if fills or pushes else text}
    fill = bool(FILL.search(rest) or PUSH.search(rest) and not NOT_YET.search(rest))
    return {"site": where, "search": "", "fill": fill, "read": rest if not fill and ASKS.search(rest) else None}


BROWSER = re.compile(r"\b(in|on|into|using|with|use|open)( the| my)? (google chrome|chrome|microsoft edge|edge|firefox|brave|opera|(web )?browser)\b", re.I)
FORM = re.compile(r"\bfill\w*\b.{0,40}\bforms?\b", re.I)


def no_site(text):
    """"browser" or "form" if the user wants a web form filled in but names no site, else None."""
    if FILES.search(text) or re.search(rf"\.({'|'.join(KINDS_OF_FILE)})\b", text, re.I):
        return None
    if BROWSER.search(text) and (FORM.search(text) or HANDS.search(text) or re.search(r"\bfill\b", text, re.I)):
        return "browser"
    return "form" if FORM.search(text) else None


def about_a_page(text):
    """A quick look, so that the page is not read for every request about files."""
    return not FILES.search(text) and bool(FILL.search(text) or PUSH.search(text) or PAGEY.search(text))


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


MINE = r"(?:do|done|ask|asked|say|tell you|move|moved|rename|renamed|open|opened|sort|sorted|undo|undone)"  # "where did I save it" and "what did I change" ask about files, not about SOVA
YOURS = MINE[:-1] + r"|put|read|find|found|search(?:ed)?|look|make|made|create|created|save|saved|change|changed|fill|filled|press|pressed|type|typed)"
RECALL = [re.compile(POLITE + p + r"\W*", re.I) for p in (
    r"(?:show|open|see|search|look (?:in|through)|check|what(?:'s| is) in)(?: me)? (?:my|your|the|sova's) (?:history|memory)(?: (?:for|about|of|on|from) (.+?))?",
    rf"((?:what|which (?:files?|folders?|apps?|sites?|pages?)|when|where|how) (?:did|have) (?:i (?:(?:last|just|already|ever) )?{MINE}|(?:you|we|sova) (?:(?:last|just|already|ever) )?{YOURS})\b.*?)",
    r"((?:did|have) (?:i|you|we|sova) (?:already |ever )?(?:moved?|renamed?|sort(?:ed)?|open(?:ed)?)\b.*?)")]


def recall(text):
    """What to look for in the history, "" for all of it, or None if this is no question about what was done before."""
    for p in RECALL:
        if m := p.fullmatch(text):
            return m[1] or ""


def lines_about(question, text):
    """The lines of a page that fit a question best, at most three. Empty if none does, or if the user wants the whole page."""
    root = lambda w: re.sub(r"(ing|s)$", "", w) if len(w) > 4 else w
    want = {root(w) for w in words(question) if w not in SMALL}
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    score = [len(want & {root(w) for w in words(line)}) for line in lines]
    best = max(score, default=0)
    return [line for line, s in zip(lines, score) if s == best][:3] if best else []


DO = re.compile(r"\b(press|click|hit|tap|push|typ(e|ing)|write|enter|put|note|jot|add|calculate|compute|work out|multipl(y|ied)|divided?|subtract|minus|plus|times|sum|take|start|stop|pause|go to|switch|show|set|save|choose|select|open|what('?s| is)|how much)\b", re.I)
HANDS = re.compile(r"\b(press|click|hit|tap|push|typ(e|ing)|control)\b", re.I)


def app(text, allowed, others=()):
    """(name of the app, may SOVA use it) if the user wants something done inside an app. Both are lists of names from the Start menu."""
    if re.search(r"\b(folders?|files?|pdfs?)\b", text, re.I) or not DO.search(text):
        return None
    for names, free, verbs in ((allowed, True, DO), (others, False, HANDS)):
        for name in sorted(names, key=len, reverse=True):
            n = re.escape(name)
            if verbs.search(re.sub(rf"\b{n}\b", " ", text, flags=re.I)) and re.search(rf"\b(in|into|on|inside|with|using|use|to|open|start)( the| my)? {n}\b(?! (picture|image|photo|report|notes?)\b)(?!\.\w)", text, re.I):
                return name, free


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
button: the name of the button, only if the user asked to press, click, send or submit. Otherwise "".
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
    push = PUSH.search(text) and not NOT_YET.search(text)
    return {"boxes": boxes, "button": (as_said(found.button, text) or PUSH.search(text)[0]) if push else ""}
