"""Which path tricks get past resolve() plus an allowed-folder check? Also: is SQLite FTS5 available?"""
import json, os, sqlite3, subprocess, tempfile
from pathlib import Path

out = {}
with tempfile.TemporaryDirectory() as t:
    root, secret = Path(t, "allowed"), Path(t, "secret"); root.mkdir(); secret.mkdir(); (secret / "s.txt").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "junction"), str(secret)], capture_output=True, check=True)
    base = root.resolve()
    for name, p in {"normal": "ok.txt", "parent": "..\\secret\\s.txt", "junction": "junction\\s.txt", "absolute": "C:\\Windows\\win.ini",
                    "unc": "\\\\localhost\\C$\\x", "device_prefix": "\\\\?\\C:\\Windows\\win.ini", "drive_relative": "C:x",
                    "stream": "ok.txt:hidden", "device_name": "NUL", "trailing_dot_space": "a. "}.items():
        out[name] = "allowed" if (base / p).resolve().is_relative_to(base) else "refused"
    os.rmdir(root / "junction")
c = sqlite3.connect(":memory:"); c.execute("create virtual table f using fts5(x)")
print(json.dumps(dict(paths=out, sqlite=sqlite3.sqlite_version, fts5=True), indent=1))
