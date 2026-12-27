---
name: verify
description: Use after changing code and before saying it is done, fixed or passing, or before a commit or push. Runs the project's gates from .claude/verify.json, checks no test was weakened, and reports pass or fail with evidence.
---

# Verify changes

1. Run `python .claude/skills/verify/check.py` from the repo root. Before a push add `--full` (runs the slower gates too).
2. Read `git diff HEAD` yourself. Check that no assertion was loosened, no expected value changed without a reason, and no test was skipped to make it pass.
3. Report each gate as PASS or FAIL with the last lines of its output. Say "done" only when every gate passed. If a gate could not run, say which and why.

Gates live in `.claude/verify.json`: `{"fast": ["<command>", ...], "full": ["<command>", ...]}`. Fast gates always run; full gates run with `--full`.
