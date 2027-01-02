"""Windows apps. Opening one only asks Windows to start it, as a click in the Start menu does: nothing is sent to it, so games are safe to open.
Pressing and typing work only in apps the user allowed, and never in a game."""
import ctypes
import difflib
import functools
import os
import re
import time
import winreg
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

import pythoncom
import win32com.client
import win32gui
import win32process

from .config import ALLOWED
from .labels import SECRET, clean, find, key, risky
from .safety import NotVerified, Refused, ToolError, plain

WAIT = 8  # seconds for a window to show up; a big game takes longer, and SOVA then says so
# The Start menu also holds things that are no app: uninstallers, resets, manuals and web links. They are never opened by name.
NOT_APPS = re.compile(r"\b(un-?install\w*|remove|reset|repair|manuals?|documentation|docs|read ?me|release notes|license|website|web ?site|home ?page|faqs?|help)\b", re.I)
NOT_IDS = re.compile(r"^\w{2,}://|^(https?|mailto|ms-settings):|\.(url|html?|chm|txt|pdf|rtf|md|bat|cmd|ps1|vbs|js|reg|msc)$", re.I)


_list = [0.0, {}]  # when it was read, and what was there


def installed(fresh=600):
    """{id: name} of the apps in the Start menu, read again after `fresh` seconds. Reading takes a second, and several after Windows starts."""
    if not _list[1] or time.monotonic() - _list[0] > fresh:
        _list[:] = time.monotonic(), _read()
    return _list[1]


def _read():
    pythoncom.CoInitialize()
    items = win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder").Items()
    found = {i.Path: plain(i.Name).strip() for i in items}
    return {i: n for i, n in found.items() if n and not NOT_APPS.search(n) and not NOT_IDS.search(i)}


def match(said, apps, key):
    """(ids that fit what was said, True if the name was only similar). `key` is how a name sounds."""
    said = said.strip()
    want, words = key(said), {key(w) for w in re.findall(r"\w+", said)}
    if not want:
        return [], False
    for fits in (lambda n: n.casefold() == said.casefold(), lambda n: key(n) == want, lambda n: words <= {key(w) for w in re.findall(r"\w+", n)}):
        if found := [i for i, n in apps.items() if fits(n)]:
            return found, False
    close = difflib.get_close_matches(want, {key(n) for n in apps.values()}, n=5, cutoff=0.75)
    return [i for i, n in apps.items() if key(n) in close], True


def _windows():
    found = set()
    win32gui.EnumWindows(lambda h, _: found.add(h) if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) else None, None)
    return found


def open_app(_, a):
    """Start an app from the Start menu, without any arguments. Returns True once a window of something new is in front."""
    if a.app not in installed():  # an address or a program file can never get in here
        raise Refused(f"Not an app in the Start menu: {plain(a.app)}")
    before, front = _windows(), win32gui.GetForegroundWindow()
    try:
        os.startfile("shell:AppsFolder\\" + a.app)
    except OSError as e:
        raise ToolError(f"Windows could not open {plain(a.title)}") from e
    end = time.monotonic() + WAIT
    while time.monotonic() < end:
        time.sleep(0.2)
        if _windows() - before or win32gui.GetForegroundWindow() not in (front, 0):
            return True
    return False


# --- pressing and typing ----------------------------------------------------
# Only in the apps the user allowed, and only through the names Windows gives to buttons and boxes. The user's keys and mouse are never used.

NEVER = {  # program files, without .exe. These stay closed to SOVA even when settings name them
    "it could run any command": "cmd powershell powershell_ise pwsh windowsterminal wt wsl wslhost bash sh git-bash mintty conhost openconsole putty code cursor windsurf devenv pycharm64 idea64 python pythonw node",
    "it changes Windows itself": "regedit mmc taskmgr explorer systemsettings msconfig control msiexec gpedit services",
    "it holds passwords": "keepass keepassxc 1password bitwarden dashlane lastpass nordpass protonpass proton.pass enpass roboform credentialuibroker",
    "SOVA has its own browser window for web pages": "msedge chrome firefox brave opera vivaldi iexplore chromium arc",
    "it is SOVA itself": "sovawindow sova",
    "it is a game or starts games": "steam steamwebhelper riotclientservices riotclientux leagueclient epicgameslauncher battle.net eadesktop ubisoftconnect upc galaxyclient rockstarservice launcher robloxplayerbeta minecraft",
}
WHY = {name: why for why, names in NEVER.items() for name in names.split()}
GAME = "it is a game or starts games"
GAMES = re.compile(r"\\(steamapps|steamlibrary|riot games|epic games|xboxgames|gog galaxy|games?)\\", re.I)
READY = 15  # seconds for a window to show its buttons. Notepad with many tabs needs about ten
FOUND = 6  # seconds for a button that only appears after the one before it
PRESS = {"Button", "SplitButton", "ListItem", "TabItem", "MenuItem", "CheckBox", "RadioButton", "Hyperlink", "TreeItem"}
TYPE = {"Edit", "Document"}
NEW_TAB = re.compile(r"(add )?(a )?new tab", re.I)
MENU = re.compile(r"(toggle|open) (navigation|menu)", re.I)


def _known_games():
    """Program files that Windows' own game bar saw as a game."""
    found = set()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as root:
            for n in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, n)) as one:
                        found.add(winreg.QueryValueEx(one, "MatchedExeFullPath")[0].casefold())
                except OSError:
                    pass
    except OSError:
        pass
    return found


def forbidden(exe):
    """Why SOVA must never press or type in this program, or None. `exe` is the real program file."""
    if not exe:
        return "Windows does not say which program it is"
    path = Path(exe)
    if why := WHY.get(path.stem.casefold()):
        return why
    if exe.casefold() in _known_games() or GAMES.search(exe) or any((path.parent / f).exists() for f in ("UnityPlayer.dll", "MicrosoftGame.config", "steam_api64.dll", "steam_api.dll")):
        return GAME


def target(app):
    """The program file behind a Start menu entry, or None for a Store app."""
    pythoncom.CoInitialize()
    item = win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder").ParseName(app)
    return item.ExtendedProperty("System.Link.TargetParsingPath") if item else None


def refusal(app):
    """Why this app may not be added to the list in Settings, or None. Store apps are checked again when their window is open."""
    if app not in installed():
        return "it is not in the Start menu"
    exe = target(app)
    if exe is None and "!" in app:
        return "it holds passwords" if re.search(r"password|bitwarden|keepass|dashlane|lastpass", app, re.I) else "it could run any command" if re.search("terminal|powershell", app, re.I) else GAME if re.search(r"game|xbox|minecraft|roblox", app, re.I) else None
    return forbidden(exe)


def _program(hwnd):
    """(program file, Store app id) of the process behind a window. A Store app sits in a frame that belongs to Windows, so its own process is found through a child window."""
    pids = [win32process.GetWindowThreadProcessId(hwnd)[1]]
    if win32gui.GetClassName(hwnd) == "ApplicationFrameWindow":
        inner = []
        win32gui.EnumChildWindows(hwnd, lambda h, _: inner.append(win32process.GetWindowThreadProcessId(h)[1]), None)
        pids = [p for p in inner if p != pids[0]]
    if not pids:
        return None, None
    kernel, size = ctypes.windll.kernel32, ctypes.c_uint32(1024)
    kernel.OpenProcess.restype = ctypes.c_void_p
    process = ctypes.c_void_p(kernel.OpenProcess(0x1000, False, pids[0]))
    if not process:
        return None, None
    try:
        text = ctypes.create_unicode_buffer(1024)
        exe = text.value if kernel.QueryFullProcessImageNameW(process, 0, text, ctypes.byref(size)) else None
        size = ctypes.c_uint32(1024)
        return exe, text.value if kernel.GetApplicationUserModelId(process, ctypes.byref(size), text) == 0 else None
    finally:
        kernel.CloseHandle(process)


def _hidden(hwnd):
    cloaked = ctypes.c_int()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
    return bool(cloaked.value)


def _hint(hwnd):
    """A tooltip or menu that an app draws as a window of its own, on top of the real one."""
    return "Popup" in win32gui.GetClassName(hwnd) or bool(win32gui.GetWindowLong(hwnd, -20) & 0x80)


def _bring_back(hwnd):
    """A minimised window has no boxes to type in. It is shown again without taking the keyboard."""
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, 4)
        time.sleep(0.3)


class Control(NamedTuple):
    label: str
    kind: str
    enabled: bool
    box: tuple  # left, top, right, bottom on the screen
    element: object


def _in_own_words(work):
    """Errors from Windows' automation become plain ones. Their own text may hold what is in the window."""
    @functools.wraps(work)
    def safely(*args, **more):
        try:
            return work(*args, **more)
        except (ToolError, OSError):
            raise
        except Exception as e:
            raise ToolError("The app did not react the way SOVA expected") from e
    return safely


class Desktop:
    """The apps SOVA may press and type in. Made for one thread."""

    def __init__(self, allowed=ALLOWED):
        self.allowed = tuple(allowed)
        self.point = lambda box, press=False, button=False: None  # shows on screen what is used next

    def _allowed(self, app, title):
        if app not in self.allowed:
            raise Refused(f"SOVA may not press or type in {plain(title)}. You can add apps in the SOVA window, under Settings")

    def _window(self, app):
        """The front window that really belongs to this app. Its title says nothing: any program can call its window Calculator."""
        exe, found = target(app), []

        def look(hwnd, _):
            if not found and win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd) and not _hidden(hwnd) and not _hint(hwnd):
                program, store = _program(hwnd)
                if store and store.casefold() == app.casefold() or exe and program and program.casefold() == exe.casefold():
                    if why := forbidden(program):
                        raise Refused(f"SOVA never controls this app, because {why}")
                    found.append(hwnd)
        win32gui.EnumWindows(look, None)
        return found[0] if found else None

    @_in_own_words
    def show(self, app, title):
        """Open the app if it is not open, wait for its buttons, and return its controls. Nothing is pressed."""
        self._allowed(app, title)
        hwnd = self._window(app)
        if hwnd is None:
            open_app(None, SimpleNamespace(app=app, title=title))
        end = time.monotonic() + READY
        while time.monotonic() < end:
            hwnd = hwnd or self._window(app)
            if hwnd:
                _bring_back(hwnd)
                now = self._controls(hwnd)
                if any(c.kind in PRESS | TYPE for c in now):
                    return now
            time.sleep(0.3)
        raise ToolError(f"{plain(title)} did not show any buttons or boxes that SOVA can use")

    def _controls(self, hwnd):
        import pywinauto  # slow to load, and the SOVA window does not need it
        frame, out = win32gui.GetWindowText(hwnd), []
        for e in pywinauto.Desktop(backend="uia").window(handle=hwnd).wrapper_object().descendants():
            i = e.element_info
            kind = i.control_type
            if kind not in PRESS | TYPE | {"Text"}:
                continue
            label = clean(i.name)
            if kind in PRESS and (label in {f"{do} {frame}" for do in ("Close", "Minimize", "Maximize", "Restore")} | {"System", "Close", "Minimize", "Maximize", "Restore"} or not label):
                continue
            r = i.rectangle
            out.append(Control(label, kind, i.enabled, (r.left, r.top, r.right, r.bottom), e))
        return out

    def to_work_in(self, app, title, place):
        """The window for the loop (loop.py). Only this one window and what it opens itself: another document of the same program stays out of it, also when the user clicks on it. `place(title)` is the folder of its file, or None."""
        from .real_window import RealWindow, family
        self._allowed(app, title)
        hwnd = self._window(app)
        if hwnd is None:
            raise ToolError(f"{plain(title)} is not open any more")
        _bring_back(hwnd)
        return RealWindow(lambda: [h for h in family(hwnd) if not _hidden(h)], place(win32gui.GetWindowText(hwnd)), self.point)

    def _now(self, app, title):
        self._allowed(app, title)
        hwnd = self._window(app)
        if hwnd is None:
            raise ToolError(f"{plain(title)} is not open any more")
        _bring_back(hwnd)
        return self._controls(hwnd)

    def _wait_for(self, app, title, label, kinds):
        """The one control with this label that can be used now. The label is the one on the card the user approved."""
        end = time.monotonic() + FOUND
        while True:
            there = [c for c in self._now(app, title) if c.kind in kinds]
            usable = [c for c in there if c.enabled]
            hits, similar = find(label, [c.label for c in usable])
            hits = _once([usable[i] for i in hits]) if not similar else []
            if len(hits) == 1:
                return hits[0]
            if time.monotonic() > end:
                raise ToolError(f"There are {len(hits)} things called {plain(label)} in {plain(title)}, so SOVA pressed none" if hits else f"There is no {plain(label)} to use in {plain(title)} now")
            time.sleep(0.25)

    @_in_own_words
    def press(self, a):
        c = self._wait_for(a.app, a.title, a.button, PRESS)
        if risky(c.label) and not risky(a.button):  # it appeared after the list was made, so nobody has seen its real name
            raise ToolError(f"The button is called {plain(c.label)}. Say that name if you want it pressed")
        self.point(c.box, button=True)
        ways = {"invoke": lambda: c.element.iface_invoke.Invoke(), "select": lambda: c.element.iface_selection_item.Select(), "toggle": lambda: c.element.iface_toggle.Toggle(), "open": lambda: c.element.iface_expand_collapse.Expand()}
        first = {"CheckBox": "toggle", "ListItem": "select", "TabItem": "select", "RadioButton": "select", "TreeItem": "select"}.get(c.kind, "invoke")
        from pywinauto.uia_defines import NoPatternInterfaceError
        for way in dict.fromkeys((first, "invoke", "select", "toggle", "open")):
            try:
                ways[way]()
                break
            except NoPatternInterfaceError:
                continue
        else:
            raise ToolError(f"{plain(a.button)} cannot be pressed by SOVA")
        self.point(c.box, True)
        time.sleep(0.15)

    @_in_own_words
    def type(self, a):
        """Put text into one box. Text that is already there is never lost without being on the card first."""
        end = time.monotonic() + READY
        while True:
            c = self._wait_for(a.app, a.title, a.box, TYPE) if a.box else main_box(self._now(a.app, a.title))
            if c is None:  # a new tab takes a moment to appear
                if time.monotonic() > end:
                    raise ToolError(f"There is no box to type in in {plain(a.title)}")
                time.sleep(0.2)
                continue
            if c.element.element_info.element.CurrentIsPassword or SECRET.search(f"{c.label} {c.element.element_info.automation_id}"):
                raise Refused("SOVA never types passwords, codes or card numbers. Please type it yourself")
            if held(c) == a.replaces:
                break
            if time.monotonic() > end or not a.fresh:
                raise ToolError("That box already holds other text, so SOVA left it alone")
            time.sleep(0.3)  # a new tab takes a moment, and until then this is still the old one
        self.point(c.box)
        c.element.iface_value.SetValue(a.text)
        self.point(c.box, True)
        time.sleep(0.2)
        if held(c) != _lines(a.text):
            raise NotVerified("The text in the box is not what SOVA typed. Please look at it")

    @_in_own_words
    def texts(self, app, title):
        """What the window shows, without what is in its boxes."""
        return [c.label for c in self._now(app, title) if c.kind == "Text" and c.label]


def _once(controls):
    """A list item and the button inside it often have the same name and place."""
    out = []
    for c in controls:
        inside = lambda a, b: a[0] >= b[0] - 4 and a[1] >= b[1] - 4 and a[2] <= b[2] + 4 and a[3] <= b[3] + 4
        if (twin := next((o for o in out if key(o.label) == key(c.label) and (inside(c.box, o.box) or inside(o.box, c.box))), None)):
            out[out.index(twin)] = next((x for x in (twin, c) if x.kind == "Button"), twin)
        else:
            out.append(c)
    return out


def _lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").removesuffix("\n")


def held(c):
    """What is in a box now."""
    from pywinauto.uia_defines import NoPatternInterfaceError
    try:
        return _lines(c.element.iface_value.CurrentValue or "") or _lines(c.element.iface_text.DocumentRange.GetText(-1) or "")
    except NoPatternInterfaceError:
        try:
            return _lines(c.element.iface_value.CurrentValue or "")
        except NoPatternInterfaceError:
            raise ToolError("SOVA cannot see what is in that box, so it leaves it alone") from None


def main_box(controls):
    """The place to write when no box was named: the biggest one."""
    size = lambda c: (c.box[2] - c.box[0]) * (c.box[3] - c.box[1])
    return max((c for c in controls if c.kind in TYPE and c.enabled and size(c) > 0), key=size, default=None)
