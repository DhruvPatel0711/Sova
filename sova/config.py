"""The settings file, config.toml. Quick to load: the SOVA window needs it before anything else."""
import json
import os
import re
import tomllib
from pathlib import Path

from .safety import ToolError

HOME = Path(os.environ.get("SOVA_HOME") or Path.home() / ".sova")
EXAMPLE = """# Folders SOVA may use. Use single quotes. Nothing else is touched.
folders = [
  # 'D:\\Documents\\Invoices',
]

# Hold to talk, tap to type. Any of ctrl, alt, shift, win with one letter, number, F key or space.
shortcut = 'ctrl+shift+space'

# Part of a microphone's name, for example 'Microphone Array'. Leave it empty for the one Windows uses.
microphone = ''
"""  # The SOVA window adds the rest when it is changed there: apps, mode, online, agreed, theme, colour, pill and cursor

PAGE = 2  # the version of the privacy page. It goes up only when a new kind of data would leave this computer, and then SOVA asks again. 2: the text of an app's window (decision 51)

ALLOWED = ("Microsoft.WindowsNotepad_8wekyb3d8bbwe!App", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "Microsoft.WindowsAlarms_8wekyb3d8bbwe!App")  # Notepad, Calculator and Clock: the apps SOVA may press and type in at first


def settings(home):
    config = home / "config.toml"
    if not config.exists():
        home.mkdir(parents=True, exist_ok=True)
        config.write_text(EXAMPLE, encoding="utf-8")
    try:
        return tomllib.loads(config.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as e:
        raise ToolError(f"Cannot read {config}: {e}") from None


def agreed(config):
    """Did the user agree to the privacy page as it is now? The setting holds its version and the day. Without it nothing goes to an online model."""
    said = config.get("agreed")
    return isinstance(said, str) and said.split(" ")[0] == str(PAGE)


def answered(config):
    """Did the user answer this version of the page at all? A no counts too, so that SOVA does not ask at every start."""
    said = config.get("agreed")
    return agreed(config) or isinstance(said, str) and said.split(" ")[:2] == ["no", str(PAGE)]


def save(home, **changes):
    """Change single settings. Comments and settings this does not know stay as they are, and a file that cannot be read is never replaced."""
    wanted, config = settings(home) | changes, home / "config.toml"
    lines = config.read_text(encoding="utf-8-sig").splitlines()
    quote = lambda s: f"'{s}'" if "'" not in s and s.isprintable() else json.dumps(s, ensure_ascii=False)
    for key, value in changes.items():
        new = [f"{key} = {quote(value)}"] if isinstance(value, str) else [f"{key} = [", *(f"  {quote(v)}," for v in value), "]"]
        start = next((i for i, line in enumerate(lines) if re.match(rf"\s*{key}\s*=", line)), None)
        if start is None:  # above the first [table], where a line would belong to that table
            start = end = next((i for i, line in enumerate(lines) if line.startswith("[")), len(lines))
        else:
            for end in range(start + 1, len(lines) + 1):  # a list may take several lines
                try:
                    tomllib.loads("\n".join(lines[start:end]))
                    break
                except tomllib.TOMLDecodeError:
                    pass
        lines[start:end] = new
    text = "\n".join(lines) + "\n"
    try:
        same = tomllib.loads(text) == wanted
    except tomllib.TOMLDecodeError:
        same = False
    if not same:
        raise ToolError(f"This could not be saved. Change it by hand in {config}")
    part = config.with_suffix(".new")
    part.write_text(text, encoding="utf-8")
    os.replace(part, config)
