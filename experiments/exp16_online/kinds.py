"""24 new made-up requests, one or more for each function of SOVA. Written on 2026-12-27 before any run, to be scored once for each model.
python -m experiments.exp16_online.kinds gemini|local OUT.json    No tool is run. "gemini" never falls back to the local model here: a request without an answer is not scored
Format: (what the user says, accepted tools, needed arguments as in evals/requests.py, is a web page open)
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

from evals import requests as R
from sova.planner import Planner
from sova.safety import ToolError

from .gate import Gate, Stop

APPS = ("Notepad", "Calculator", "Clock")
KINDS = [
    ("which audio books are in Documents", ["search_files"], dict(folder="documents", endings=".m4b|.mp3"), False),
    ("everything over 300 MB that I saved this year", ["search_files"], dict(over_mb="300", changed_from="2026-01-01"), False),
    ("how many screenshots do I have in Pictures", ["use_files", "search_files"], dict(folder="pictures"), False),
    ("tell me what the parking permit says", ["read_document"], dict(file="parking permit"), False),
    ("open the seating chart", ["use_files"], dict(do="open", name="seating chart"), False),
    ("what is the customer number on the internet bill", ["extract_fields"], dict(file="internet bill", fields="customer"), False),
    ("throw away the old driver installers in Downloads", ["use_files", "ask_user"], dict(do="delete", folder="downloads"), False),
    ("make a copy of the recipe book in Projects", ["use_files"], dict(do="copy", name="recipe book", to="projects"), False),
    ("pack my videos into a zip", ["use_files"], dict(do="zip", endings=".mp4"), False),
    ("give budget draft the name budget 2027", ["move_file"], dict(file="budget draft", new_name="budget 2027"), False),
    ("jot down that the plumber comes on Tuesday at nine", ["write_text"], dict(text="plumber"), False),
    ("new excel sheet called chores with the columns task and person", ["write_spreadsheet"], dict(name="chores", rows="person"), False),
    ("show me the Projects folder on screen", ["open_folder"], dict(folder="projects"), False),
    ("launch Paint", ["open_app"], dict(name="paint"), False),
    ("work out 18 times 7 in Calculator", ["in_app"], dict(app="calculator"), False),
    ("write see you at six in Notepad", ["in_app"], dict(app="notepad"), False),
    ("look on the internet for train times to Graz", ["search_web"], dict(words="graz"), False),
    ("go to bakery.example and tell me the opening hours", ["web_page"], dict(do="read", site="bakery.example"), False),
    ("put Mia in the name box and press Continue", ["web_page"], dict(do="fill"), True),
    ("which files did you move for me last Friday", ["past_requests"], {}, False),
    ("sound to 45 percent", ["set_volume"], dict(percent="45"), False),
    ("throw it away", ["ask_user"], {}, False),
    ("text Paul that I am late", ["cannot_do"], {}, False),
    ("collect the subject and the mark from my exam certificates in an Excel file", ["several_steps"], dict(steps="make_spreadsheet"), False),
]


def score(tool, args, tools, need):
    tool, args = R.same(tool, args)
    return tool in tools and (tool in ("ask_user", "cannot_do") or R.fits(args, need))


if __name__ == "__main__":
    which, out = sys.argv[1:3]
    planner, rows = Planner(R.FOLDERS, today=date.fromisoformat(R.TODAY)), []
    planner.apps = APPS
    if which == "gemini":
        planner.gate = Gate(Path(__file__).with_name("calls.db"))
        planner._local = lambda *a, **k: (_ for _ in ()).throw(Stop("no answer"))
    else:
        planner.warm()
    for text, tools, need, page in KINDS[slice(*(int(x) if x else None for x in sys.argv[3].split(":"))) if len(sys.argv) > 3 else slice(None)]:
        planner.page, begin, c, why = page, time.perf_counter(), None, None
        try:
            c = planner.decide([{"role": "user", "content": text}])
        except Stop:
            why = "NOT SCORED: " + planner.why_local
        except ToolError as e:
            why = str(e)
        right = None if why and why.startswith("NOT") else bool(c) and score(c.tool, c.args, tools, need)
        rows.append(dict(text=text, right=right, tool=c and c.tool, args=c and c.args, why=why, seconds=round(time.perf_counter() - begin, 2)))
        print({True: "ok  ", False: "MISS", None: "--  "}[right], rows[-1]["seconds"], text, "" if right else f"\n       {why or ''} {c and c.tool} {json.dumps(c and c.args)}", flush=True)
        Path(out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"{sum(bool(r['right']) for r in rows)} of {sum(r['right'] is not None for r in rows)} right, {sum(r['right'] is None for r in rows)} without an answer")
