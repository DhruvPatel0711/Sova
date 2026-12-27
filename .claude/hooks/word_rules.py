"""Finds word rules that were added to sova/ since the last commit. The user's rule: the model decides what a request means.

A word rule is a pattern with words in it, a list of words split from a string, or a check of the user's words against a fixed list.
A new one needs a comment on its own lines or the line above, with one of the reasons CLAUDE.md allows:
  # words: safety   |   # words: command   |   # words: count   |   # words: user yes 2026-12-31

After an edit: tells Claude about new unmarked rules. Before `git commit`: refuses it. With --check: prints all new rules, exit 1 if one is unmarked.
shortcut: a word list built in several steps is not found; review the diff for those.
"""

import ast
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
MARK = re.compile(r"#\s*words:\s*(safety|command|count|user yes \d{4}-\d\d-\d\d)\b")
PATTERN = re.compile(r"\\b|[a-z)]\|[a-z(]", re.I)  # a word boundary, or words with "|" between them
WORD = re.compile(r"[a-z]{3,}", re.I)
HEARD = re.compile(r"\b(casefold|lower|said|text|words?|request|heard|w)\b")


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT)
    return r.stdout if r.returncode == 0 else ""


def rules(source: str) -> list[tuple[str, int, int]]:
    """(rule, first line, last line) of every word rule in one file."""
    tree, out = ast.parse(source), []
    skip = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}  # docstrings
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            if PATTERN.search(n.value) and WORD.search(re.sub(r"\\[a-zA-Z]", " ", n.value)):
                out.append((n.value, n.lineno, n.end_lineno))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "split" and isinstance(n.func.value, ast.Constant):
            if isinstance(n.func.value.value, str) and len(WORD.findall(n.func.value.value)) > 2:
                out.append((n.func.value.value, n.lineno, n.end_lineno))
        elif isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn)) and isinstance(n.comparators[0], (ast.Tuple, ast.List, ast.Set)):
            words = [e.value for e in n.comparators[0].elts if isinstance(e, ast.Constant) and isinstance(e.value, str) and WORD.search(e.value)]
            if len(words) > 1 and HEARD.search(ast.unparse(n.left)):
                out.append((ast.unparse(n), n.lineno, n.end_lineno))
    return out


def added() -> list[tuple[str, int, str, bool]]:
    """(file, line, rule, marked) for each rule that the last commit does not have anywhere in the changed files."""
    names = (git("diff", "--name-only", "HEAD", "--", "sova") + git("ls-files", "-o", "--exclude-standard", "--", "sova")).splitlines()
    old, new = Counter(), []
    for name in sorted({n for n in names if n.endswith(".py")}):
        if before := git("show", f"HEAD:{name}"):
            old.update(r for r, _, _ in rules(before))
        if (ROOT / name).exists():
            source = (ROOT / name).read_text(encoding="utf-8")
            lines = source.splitlines()
            new += [(name, a, r, bool(MARK.search("\n".join(lines[max(a - 2, 0) : b])))) for r, a, b in rules(source)]
    out = []
    for item in new:
        if old[item[2]]:
            old[item[2]] -= 1
        else:
            out.append(item)
    return out


def tell(found: list) -> str:
    shown = "\n".join(f"- {f}:{n}  {r[:110]}" for f, n, r, _ in found[:12]) + (f"\n- and {len(found) - 12} more" if len(found) > 12 else "")
    return (
        f"New word rules in SOVA, against the user's rule that nothing is hard coded:\n{shown}\n"
        "Let the model decide what the user meant: a more general function, a clearer form or a better prompt. Remove the rule. "
        "Only if CLAUDE.md allows it, mark it with `# words: safety`, `# words: command` or `# words: count`. "
        "`# words: user yes DATE` needs the user's yes in this chat first. Name every marked rule in your report."
    )


def main() -> int:
    if "--check" in sys.argv:
        found = added()
        for f, n, r, ok in found:
            print(f"{'marked ' if ok else 'NEW    '} {f}:{n}  {r[:110]}")
        bad = sum(not ok for *_, ok in found)
        print(f"{bad} new word rules without a reason, {len(found) - bad} marked")
        return 1 if bad else 0
    event = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    inp = event.get("tool_input") or {}
    if event.get("hook_event_name") == "PreToolUse":
        if not re.search(r"\bgit\b[^|;&\n]*\bcommit\b", inp.get("command", "")):
            return 0
    elif not re.search(r"(^|/)sova/[^/]+\.py$", str(inp.get("file_path", "")).replace("\\", "/")):
        return 0
    found = [f for f in added() if not f[3]]
    if found:
        sys.stderr.buffer.write(tell(found).encode("utf-8"))
        return 2  # Claude reads stderr; before a tool runs, 2 also stops it
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SyntaxError as e:  # half-written code: the next edit is checked again
        print(f"word_rules: cannot read the code yet ({e})", file=sys.stderr)
        sys.exit(1)
