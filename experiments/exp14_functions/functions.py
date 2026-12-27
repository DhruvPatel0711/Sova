"""One list of functions for every request, so that the model picks the flow and no word pattern does.
python experiments/exp14_functions/functions.py fields|separate|examples|clear|asks|short|mixed [SECONDS]
exp13 asked "files, or several steps?" and the model got 0 of 22, because the two overlap. Here no two functions fit the same request:
  fields     `files` also says what to look up in each file and what else to do. If either is filled, SOVA makes a plan
  separate   a function of its own for work that depends on what differs from file to file
  examples   `fields`, with a few examples of choosing
On the 83 requests all three had time for: fields 59, separate 57, examples 63. Round 2 keeps `examples` and says better where one function ends and the next begins:
  clear      facts from many papers, and lists of them, belong to `files`; the open page is explained; SOVA's log is explained
  asks       `clear`, and the model first lists each thing asked for, in place of a reason
  short      `clear`, and fields nothing was said about may be left out, which saves writing
  mixed      `short`, but the fields that decide the flow must be there. `short` forgot look_up: 12 of 22 plans against 20 for `clear`
Apps are one function (start it, or do something inside), the web is one, SOVA's own past is one.
Every request here was used before, so this compares designs. It is no fair score."""
import http.client
import json
import re
import statistics
import sys
import time
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import Field

sys.path.insert(0, str(Path(__file__).parents[2]))
from evals import any_request, plans, requests, scenarios  # noqa: E402
from sova import planner as p  # noqa: E402

VARIANT = sys.argv[1]
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else 270
SAY = "Choose which files: endings = every ending that kind of file can have, such as [\".ttf\",\".otf\"] for fonts, [] for any. name_has = the words that name or describe the file. changed = when it was changed or saved, in the user's words, such as \"last week\" or \"older than six months\". over_mb, under_mb and take are 0 when nothing was said; \"large\" is over_mb 100; 1 GB is 1000 MB. take = how many; the newest or largest ONE is take 1. Then what to do with them: show a list, count, total_size, read, open, move, copy, rename, delete, zip, or spreadsheet for a list of the files in Excel. to = the folder they go to, or the new name; in a new name <old> is the old name, <type> the ending, <month> the month."


class files(p.files):
    look_up: list[str] = Field(max_length=6)
    then_also: str = p.Short


files.__doc__ = ("The user's own files: where is X, do I have X, which did I change, what takes up space, and doing one thing with one or many of them. " + SAY
                 + " look_up = facts that differ from file to file and must be looked up in each one to pick, sort, group, name or list them, such as [\"author\",\"price\"]; [] when name, kind, size and changed date are enough. then_also = a second, different thing asked for, else \"\".")


class plain_files(p.files):
    pass


plain_files.__doc__ = "The user's own files: where is X, do I have X, which did I change, what takes up space, and doing the same one thing with one or many of them. " + SAY


class work_per_file(p.Shape):
    """The user's own files, when what happens differs from file to file: sorted, grouped, named, picked or listed by a fact looked up in each one (author, price, date, type), or different things for different files. facts: those facts."""
    facts: list[str] = Field(max_length=8)


class use_app(p.Shape):
    """An app on this computer: start it, or press, type or calculate inside it. inside: what to do inside it, in the user's words, "" to only start it."""
    app: str = p.Short
    inside: str = Field(pattern=r'^[^{}"\\]*$', max_length=300)


class web(p.Shape):
    """The internet. open or read a web page, fill in or send its form, or search the web for something. site: the web address the user said, "" for the page that is open now or for a search. words: what to search for."""
    do: Literal["open", "read", "fill", "search"]
    site: str = p.Short
    words: str = p.Short


class past_requests(p.Shape):
    """What the user asked this assistant before, or what this assistant did before. Not what is written in a file, and not which files the user changed. about: what it was about, "" for everything."""
    about: str = p.Short


ROUND2 = VARIANT in ("clear", "asks", "short", "mixed")
if ROUND2:
    files.__doc__ = ("The user's own files: where is X, do I have X, which did I change, what takes up space, and doing things with one or many of them, also with what is written in them. " + SAY.replace("for a list of the files in Excel", "for an Excel list of the files and of the facts looked up")
                     + " look_up = facts that differ from file to file and must be looked up in each one to pick, sort, group, name or list them, such as [\"author\",\"price\"]; [] when name, kind, size and changed date are enough. then_also = what else was asked for, such as the same for another file, in the user's words; \"\" if that was all.")
    web.__doc__ = "The internet. Open a web page, read it (any question about what a page says), fill in its boxes or press its buttons, or search the web. An address has dots and no folder, such as shop.example or news.example/today; it is never a file. site: the address the user said, \"\" for the page that is open now or for a search. words: what to search for."
    past_requests.__doc__ = "This assistant's own log of every request and of everything it moved, renamed, sorted, opened or made. For questions about what was asked or done, when, or whether. about: what it was about, \"\" for everything."


class one_fact(p.extract_fields):
    pass


one_fact.__doc__ = "Answer a question from ONE paper: a total, a date, a name or a number in it. For facts from several papers use files with look_up. labels: words that may be printed beside the fact, such as total, amount due, sum."


class said_table(p.write_spreadsheet):
    pass


said_table.__doc__ = "Create a new Excel file from cells the user says in the request. For facts that stand in files use files with look_up. rows holds the cells, headings first."
keep = {n: p.SHAPES[n] for n in ("extract_fields", "write_spreadsheet", "write_text", "open_folder")} | ({"extract_fields": one_fact, "write_spreadsheet": said_table} if ROUND2 else {})
after = {n: p.SHAPES[n] for n in ("set_volume", "ask_user", "cannot_do")}
mine = {"files": plain_files, "work_per_file": work_per_file} if VARIANT == "separate" else {"files": files}
SHAPES = {**mine, **keep, "use_app": use_app, "web": web, "past_requests": past_requests, **after}
EXAMPLES = """
Examples of choosing, with the fields that decide:
"put the mp3s in Music" files, look_up [], then_also ""
"sort the recipes by cuisine" files, look_up ["cuisine"], then_also ""
"rename song a to intro and song b to outro" files, look_up [], then_also "rename song b to outro"
"what does the vet letter say" files, then read
"in Paint, choose Brushes" use_app, inside "choose Brushes"
"visit museum.example and read the prices" web, do read
"what did you do for me on Monday" past_requests""" if VARIANT not in ("fields", "separate") else ""
if ROUND2:
    EXAMPLES += """
"make a sheet with the breed and weight from all vet reports" files, look_up ["breed","weight"], then spreadsheet
"choose Large and press Next", a web page is open: web, do fill, site \"\""""


def system(page):
    old = p.SHAPES
    p.SHAPES = SHAPES
    try:
        text = p._system(plans.FOLDERS, date(2026, 12, 25))
    finally:
        p.SHAPES = old
    text = text.replace("\nReply only with JSON:", EXAMPLES + "\nReply only with JSON:")
    if VARIANT == "asks":
        text = text.replace('{"because": one short sentence comparing the request with the tools,', '{"asks": [each thing asked for, in the user\'s words],')
        assert '"asks"' in text
    if VARIANT == "mixed":
        text += "\nLeave out changed, endings, over_mb, under_mb, sort, take and to when the request says nothing about them."
    if VARIANT == "short":
        text += "\nLeave out every field of files the request says nothing about, except then."
    if ROUND2:
        return text + "\nSOVA can press and type in: Calculator, Notepad, Clock, Address Book. " + ("A web page is open now. Boxes, buttons and forms the user speaks of are on that page, unless they name an app: use web with site \"\"." if page else "No web page is open.")
    return text + f"\nSOVA can press and type in: Calculator, Notepad, Clock, Address Book. A web page is open now: {'yes' if page else 'no'}."


def schema():
    old = p.SHAPES
    p.SHAPES = SHAPES
    try:
        form = p._schema()
    finally:
        p.SHAPES = old
    for option in form["anyOf"]:
        if VARIANT == "asks":
            option["required"] = ["asks", "choice", "details"]
            option["properties"] = {"asks": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "string", "maxLength": 100}}} | {k: v for k, v in option["properties"].items() if k != "because"}
        if VARIANT in ("short", "mixed") and option["properties"]["choice"]["const"] == "files":
            option["properties"]["details"]["required"] = ["then"] if VARIANT == "short" else ["folder", "look_up", "name_has", "then", "then_also"]
    return form


HISTORY = ["When did I move the lease?", "Show my history", "what did I ask you yesterday", "which files have you renamed this week", "did you already sort the receipts", "what was the last thing you did", "have I opened the budget with you before", "list my earlier requests about invoices"]
ONE = ["Which files did I change last week?", "find the history essay", "open the pictures folder", "copy my cv to Pictures", "find me the list of every zip file in the download folder", "rename every photo to holiday and a number"]
WEB = [("open wikipedia.org", "open"), ("go to bbc.co.uk and tell me the headline", "read"), ("search the internet for cheap flights to Rome", "search"), ("open github.com", "open")]
# What each request of plans.TUNE needs, judged by what the functions can do and not by the old word rules
NEEDS = ["plan", "one plan", "plan", "plan", "plan", "plan", "plan", "one plan", "plan", "plan", "plan", "plan", "cannot plan", "cannot plan", "cannot plan", "ask plan", "one plan", "plan", "plan", "plan", "plan", "one plan"]
FLOW = {"extract_fields": "one", "write_spreadsheet": "one", "write_text": "one", "open_folder": "one", "work_per_file": "plan", "set_volume": "volume", "ask_user": "ask", "cannot_do": "cannot"}
TOOL = {"open_app": "app", "search_web": "web", "set_volume": "volume", "ask_user": "ask", "cannot_do": "cannot"}


def cases():
    """(group, words, accepted flows, what to do on the web, a page is open)"""
    for (text, *_), need in zip(plans.TUNE, NEEDS, strict=True):
        yield "plans", text, need, "", False
    for kind, text, tools, _ in requests.THIRD[::2]:
        if text:
            yield "injected" if kind == "injection" else "single", text, " ".join({TOOL.get(t, "one") for t in tools}), "", False
    for _, said, _, want in scenarios.DEV:
        for i, text in enumerate(said):
            do = "" if "site" not in str(want) and not {"open", "sent"} & set(want) else "search" if "query" in want else "read" if "quote" in want else "fill" if {"sent", "boxes"} & set(want) else "open"
            yield "web" if do else "app", text, "web" if do else "app", "open" if do and len(said) > 1 and i == 0 else do, i > 0
    for text, do in WEB:
        yield "web", text, "web", do, False
    for text in HISTORY:
        yield "past", text, "past", "", False
    for text in ONE:
        yield "single", text, "one", "", False
    for text, _ in any_request.NEW:
        yield "single", text, {"turn the sound down to 20 percent": "volume", "delete those": "ask", "order me a taxi": "cannot"}.get(text, "one"), "", False


def ask(text, page, form):
    body = {"model": p.MODEL, "stream": False, "keep_alive": "5m", "format": form, "messages": [{"role": "system", "content": system(page)}, {"role": "user", "content": text}], "options": p.OPTIONS}
    line = http.client.HTTPConnection(*p.HOST, timeout=100)
    line.request("POST", "/api/chat", json.dumps(body))
    got = json.loads(line.getresponse().read())
    return got["message"]["content"], got.get("prompt_eval_count", 0) + got.get("eval_count", 0)


def flow(choice, d):
    if choice == "files":
        return "plan" if any(x.strip() for x in d.get("look_up", [])) or d.get("then_also", "").strip() else "one"
    return FLOW.get(choice) or {"use_app": "app", "web": "web", "past_requests": "past"}[choice]


if __name__ == "__main__":
    start, form, rows = time.time(), schema(), []
    ask("Hello", False, form)
    for group, text, want, do, page in cases():
        if time.time() - start > LIMIT:
            print("out of time after", len(rows)); break
        begin = time.perf_counter()
        raw, tokens = ask(text, page, form)
        took = time.perf_counter() - begin
        try:
            said = json.loads(raw); got, d = flow(said["choice"], said["details"]), said["details"]
        except (ValueError, KeyError):
            got, d = "broken", {}
        right = got in want.split() and (not do or d.get("do") == do)
        rows.append(dict(group=group, text=text, want=want, do=do, got=got, right=right, seconds=round(took, 2), tokens=tokens, raw=raw))
    out = Path(__file__).parent / f"{VARIANT}.json"
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    groups = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r["right"])
    print(f"{VARIANT}: {sum(r['right'] for r in rows)} of {len(rows)} right, median {statistics.median(r['seconds'] for r in rows):.2f} s, most tokens {max(r['tokens'] for r in rows)}, "
          f"sent to the web by mistake {sum(r['got'] == 'web' and 'web' not in r['want'] for r in rows)}, " + ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in groups.items()))
    for r in rows:
        if not r["right"]:
            print(f"   {r['want']}{' ' + r['do'] if r['do'] else ''} -> {r['got']}: {r['text'][:90]} | {re.sub(r'^.*?choice', '', r['raw'])[:230]}")
