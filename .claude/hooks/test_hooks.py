"""Self-test for guard.py. Run from the project root: python .claude/hooks/test_hooks.py"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOT = "." + "env"  # built at runtime so this file never trips the guard


def run(script: str, event: dict, project: Path) -> str:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return subprocess.run([sys.executable, str(HERE / script)], input=json.dumps(event).encode(), capture_output=True, env=env, cwd=project).stdout.decode()


def denied(event: dict, project: Path) -> bool:
    out = run("guard.py", event, project)
    return bool(out) and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


with tempfile.TemporaryDirectory() as t:
    p = Path(t)
    (p / ".claude").mkdir()
    (p / ".claude" / "guard.json").write_text(json.dumps({"localOnly": ["notes/"], "bindGuardPaths": "src/"}))
    sh = lambda c: {"tool_name": "Bash", "tool_input": {"command": c}}  # noqa: E731
    assert denied(sh(f"cat {DOT}"), p), "shell read of the env file must be denied"
    assert denied({"tool_name": "Read", "tool_input": {"file_path": f"{t}/{DOT}"}}, p), "Read of the env file must be denied"
    assert denied(sh("git add -f notes/a.md"), p), "git add -f must be denied"
    assert denied({"tool_name": "Write", "tool_input": {"file_path": f"{t}/src/s.py", "content": "host='0.0.0." + "0'"}}, p), "wide bind must be denied"
    assert not denied(sh("ls"), p), "plain command must pass"
    assert not denied({"tool_name": "Write", "tool_input": {"file_path": f"{t}/README.md", "content": "hi"}}, p), "unrelated write must pass"
print("hooks ok")


# word_rules.py: a small repository with one old rule
def words(event: dict, project: Path) -> tuple[int, str]:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    r = subprocess.run([sys.executable, str(HERE / "word_rules.py")], input=json.dumps(event).encode(), capture_output=True, env=env, cwd=project)
    return r.returncode, r.stderr.decode()


with tempfile.TemporaryDirectory() as t:
    p = Path(t)
    code = p / "sova" / "planner.py"
    code.parent.mkdir()
    old = 'import re\nOLD = re.compile(r"\\b(old|unused)\\b")\n'
    code.write_text(old, encoding="utf-8")
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=p, capture_output=True, check=True)  # noqa: E731
    git("init"), git("add", "."), git("commit", "-m", "x")
    edit = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": str(code)}}
    commit = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git add -A && git commit -m x"}}
    assert words(edit, p)[0] == 0, "an unchanged file must pass"
    for rule in ('NEW = re.compile(r"\\b(music|song)s?\\b")', 'F = set("please show find me".split())', 'def f(said): return said.lower() in ("music", "songs")'):
        code.write_text(old + rule + "\n", encoding="utf-8")
        assert words(edit, p)[0] == 2 and words(commit, p)[0] == 2, f"must be stopped: {rule}"
        code.write_text(old + "# words: safety\n" + rule + "\n", encoding="utf-8")
        assert words(edit, p)[0] == 0 and words(commit, p)[0] == 0, f"a marked rule must pass: {rule}"
    code.write_text("import re\nX = 1\n" + old.split("\n", 1)[1] + 'N = re.compile(r"\\d+[.,]?")\nD = "a | b"\n', encoding="utf-8")
    assert words(edit, p)[0] == 0, "a moved old rule, a number pattern and plain text must pass"
    code.write_text(old + 'NEW = re.compile(r"\\b(music|song)s?\\b")\n', encoding="utf-8")
    assert words({**commit, "tool_input": {"command": "git status"}}, p)[0] == 0, "other commands must pass"
print("word rules ok")
