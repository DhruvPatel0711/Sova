"""One prompt the whole way, offline: python -m experiments.exp24_prompt.whole now|six new|new2|sort|open OUT.json
new, new2 and sort run evals/any_request.py on made-up files. open scores only the choice. Real apps, the browser and the internet are closed here: whatever reaches for them ends as an error, which is printed with the row."""
import json
import sys
from datetime import date
from pathlib import Path

from evals import any_request, requests as R
from sova import apps, browser, online, planner
from sova.safety import ToolError

from . import versions
from .fresh_3 import APPS, OPEN, SORT


def closed(*_, **__):
    raise ToolError("CLOSED IN THIS TEST")


def close_all():
    for name in ("show", "press", "type", "texts", "_now", "_window"):
        assert hasattr(apps.Desktop, name)
        setattr(apps.Desktop, name, closed)
    apps._bring_back = closed
    browser.Browser._start = browser.open_by_hand = closed
    online.post = online.send = closed


def choices(out):
    p, rows = planner.Planner(R.FOLDERS, planner.MODEL, date.fromisoformat(R.TODAY)), []
    p.apps = APPS
    p.warm()
    for kind, text, tools, need, page in OPEN:
        p.page, c, error = page, None, ""
        try:
            c = p.decide([{"role": "user", "content": text}])
        except ToolError as e:
            error = str(e)
        tool, args = R.same(c.tool, c.args) if c else ("", {})
        right = tool in tools and (tool in ("ask_user", "cannot_do") or R.fits(args, need))
        rows.append(dict(kind=kind, text=text, right=right, tool=tool, args=args, error=error, raw=p.raw))
        print("ok  " if right else "MISS", text, "" if right else f"{tool} {json.dumps(args)} {error}", flush=True)
        Path(out).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{sum(r['right'] for r in rows)} of {len(rows)} right")


if __name__ == "__main__":
    version, name, out = sys.argv[1:4]
    close_all()
    planner._system = versions.NOW if version == "now" else getattr(versions, version)
    if name == "open":
        choices(out)
    else:
        if name == "sort":
            any_request.NEW, name = SORT, "new"
        sys.argv = ["any_request", planner.MODEL, name, out]
        any_request.main()
