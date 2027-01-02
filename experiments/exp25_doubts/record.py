"""What the windows of 7-Zip and LibreOffice showed after each right step of the 30 used tasks (evals/real_tasks*.py), so that the check of the result can be tried again and again without the programs. On the hidden desktop, no online call.
python -m experiments.exp25_doubts.record"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.run_real import one, tasks_of

OUT = Path(__file__).with_name("states.json")

if __name__ == "__main__":
    jobs = [(m, n) for m in ("paths1", "paths2", "paths") for n in range(len(tasks_of(m)))]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda j: one(*j), jobs))
    OUT.write_bytes(json.dumps([{"set": m, "number": n, "request": r["request"], "answer": r["answer"], "right": r["right"], "steps": [s["step"] for s in r["steps"]], "states": r.get("states", [])} for (m, n), r in zip(jobs, rows)], indent=0, ensure_ascii=False).encode())
    print("right", sum(r["right"] for r in rows), "of", len(rows), [r["end"][-150:] for r in rows if not r["right"]])
