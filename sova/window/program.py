"""The window program and what every SOVA window needs. Quick to load."""
import ctypes
import json
import subprocess
import threading
from pathlib import Path

from ..safety import ToolError
from .build import ready

ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # places on the screen are real pixels, the same in Python and in the window
COLOURS = "grey", "titan", "lagoon", "sierra", "ember", "olive"
MODS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}


def parse_shortcut(text):
    """'ctrl+shift+space' as Windows wants it: (modifiers, key)."""
    *mods, key = str(text).lower().replace(" ", "").split("+")
    code = 0x20 if key == "space" else ord(key.upper()) if len(key) == 1 and key.isascii() and key.isalnum() else 0x6F + int(key[1:]) if key[:1] == "f" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24 else None
    if code is None or not set(mods) <= set(MODS) or not mods and code < 0x70:
        raise ToolError(f"Shortcut not understood: {text}. Example: ctrl+shift+space")
    return sum(MODS[m] for m in set(mods)), code


class Program:
    """The window program. Lines in, lines out."""

    def __init__(self, on_line, page, *args):
        self._program = subprocess.Popen([ready(), (Path(__file__).parent / page).as_uri(), *map(str, args)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        self._lock = threading.Lock()
        threading.Thread(target=self._read, args=(on_line,), daemon=True).start()

    def _read(self, on_line):
        for line in self._program.stdout:
            on_line(line.rstrip("\n"))
        on_line("closed")

    def do(self, line):
        with self._lock:
            try:
                self._program.stdin.write(line + "\n")
                self._program.stdin.flush()
            except (OSError, ValueError):
                pass  # it closed, and the reader reports that

    def page(self, **data):
        self.do("page " + json.dumps(data))

    def close(self):
        try:
            self._program.stdin.close()
        except OSError:
            pass


def look(window, config):
    """Give a window the style from the settings. Only Python's own words are sent, never the text from the file."""
    theme, colour = config.get("theme"), config.get("colour")
    window.do(f"theme {theme if theme in ('light', 'dark') else 'auto'}")
    window.do(f"solid {'on' if config.get('pill') == 'solid' else 'auto'}")  # glass still follows Windows' own transparency switch
    window.do(f"cursor {'off' if config.get('cursor') == 'off' else 'on'}")
    window.page(colour=colour if colour in COLOURS else COLOURS[0])
