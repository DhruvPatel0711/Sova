"""How many answers scored as right carried a date or a kind of file nobody said, which hides files: python -m evals.strict RESULT.json ...
The first scoring missed these. Works on saved results, without a model."""
import json
import sys

from sova import planner as P

for name in sys.argv[1:]:
    d = json.load(open(name, encoding="utf-8"))
    good, kept = 0, 0
    for x in d["rows"]:
        ok = x["args_ok"] if "args_ok" in x else x["right"]
        good += ok
        if ok and x["tool"] == "search_files":
            shape = P.search_files(**x["args"])
            P._only_said(shape, P.QUOTED.sub(" ", x.get("text") or x["want"]))
            ok = shape.model_dump() == x["args"]
        kept += ok
    n = len(d["rows"])
    print(f"{name}: scored right {good} of {n} ({100 * good / n:.1f}%), without added limits {kept} ({100 * kept / n:.1f}%)")
