"""Run the gates in .claude/verify.json, then flag weakened tests. Usage: python .claude/skills/verify/check.py [--full]"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # test and build tools print symbols that a Windows console code page lacks
root = Path(__file__).resolve().parents[3]
conf_file = root / ".claude" / "verify.json"
if not conf_file.exists():
    sys.exit('No .claude/verify.json: add {"fast": [...commands], "full": [...]} first.')
conf = json.loads(conf_file.read_text(encoding="utf-8"))
gates = conf.get("fast", []) + (conf.get("full", []) if "--full" in sys.argv else [])
failed = []
for g in gates:
    r = subprocess.run(g, shell=True, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-6:])
    print(f"{'PASS' if r.returncode == 0 else 'FAIL'}  {g}\n{tail}\n")
    if r.returncode:
        failed.append(g)

diff = subprocess.run(["git", "diff", "HEAD", "--unified=0", "--", "*test*", "*spec*"], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
count = lambda sign, pat: sum(1 for l in diff.splitlines() if l.startswith(sign) and not l.startswith(sign * 3) and re.search(pat, l))  # noqa: E731
removed, added = count("-", r"\b(assert|expect)\b"), count("+", r"\b(assert|expect)\b")
skips = count("+", r"\.skip\b|\.only\b|pytest\.mark\.skip|@skip|xfail")
if removed > added or skips:
    print(f"WARN  tests weakened? asserts removed {removed}, added {added}, new skip/only {skips}")
    failed.append("test-weakening check")
print("ALL GATES PASSED" if not failed else f"FAILED: {', '.join(failed)}")
sys.exit(1 if failed else 0)
