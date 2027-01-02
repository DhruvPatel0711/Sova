"""A window of a real program for the loop (sova/loop.py): `title`, `look()`, `do(step)`. Decision 47 tells how it was tried. SOVA does not use it yet.

It reads and works the parts through Windows' automation and sends letters to the program's own window. The user's mouse, keyboard and clipboard have no part in it, so it also works on a desktop that is never shown.
What it reads goes to the online model, so the window "Save as" shows only its name box and its buttons, never the user's folders. An entry of a list is only chosen, never opened by itself: opening could start another program. The menu of a program may offer that, as a step of its own."""
import re
import time
from pathlib import Path
from typing import NamedTuple

import win32con
import win32gui
import win32gui_struct

from .loop import Part, Unreadable

LEGACY = 10018  # the pattern that holds what the older interface says. LibreOffice shows paragraphs and cells only there
ALERT = 8  # the older role of a message such as "Search key replaced 2 times."
ROWS, COLUMNS = 30, 12  # cells that are looked at
FREE = 3  # empty rows shown under a table. shortcut: a cell further away cannot be reached, show the cells that the request names when that is needed
STRIDES = (16384, 1024)  # columns in a sheet, by which LibreOffice numbers its cells
SETTLE, LATE = 0.6, 8  # seconds after a step, and the longest wait for a window
BUSY = 30  # seconds in which a window that gives errors is read again, as on a busy computer
OURS = ("cell ", "paragraph ")  # how this file names the boxes of a document
PRESSED = {"Button": "button", "SplitButton": "button", "Hyperlink": "button", "MenuItem": "menu", "CheckBox": "switch", "RadioButton": "choice", "ListItem": "item", "TabItem": "tab", "TreeItem": "item"}
NO_WINDOW = ("UAC", "SysShadow", "tooltips", "SALTMPSUBFRAME")  # classes of shadows, hints and open menus


class Found(NamedTuple):
    part: Part
    how: str  # text, invoke, open, menu (of an older program), command (an entry of such a menu), toggle, choose (an entry or a tab, changes nothing), pick (a value), default, set, paragraph, cell
    element: object = None


def family(main):
    """This window and the ones it opened, the front one first."""
    out = []
    win32gui.EnumWindows(lambda h, _: out.append(h) if win32gui.IsWindowVisible(h) and (h == main or win32gui.GetAncestor(h, win32con.GA_ROOTOWNER) == main) else None, None)
    return out


def table(parts):
    """The cells of a window, row by row, for the user to look at."""
    rows = {}
    for p in parts:
        if p.holds and (m := re.fullmatch(r"cell [A-Z]+(\d+)", p.name)):
            rows.setdefault(int(m[1]), []).append(p.holds)
    return "\n".join(" | ".join(cells) for _, cells in sorted(rows.items())[:12])


def tidy(name):
    """A name without its shortcut, its & and signs nobody sees."""
    name = re.sub(r"&(.)", r"\1", (name or "").partition("\t")[0])
    return " ".join(re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", name).split())


def apart(names):
    """A step says which part it means by name, so no two may have the same."""
    out, taken = [], set(names)
    seen = set()
    for name in names:
        new, n = name, 2
        while new in seen or new != name and new in taken:
            new, n = f"{name} (number {n})", n + 1
        seen.add(new)
        out.append(new)
    return out


def missing(text):
    """A line about a full path on this computer that leads nowhere, or "". Another computer is never asked: that would tell it who the user is."""
    if not re.match(r"[A-Za-z]:[\\/]", text):
        return ""
    try:
        return "" if Path(text).exists() else f"nothing is there yet: {text}"
    except (OSError, ValueError):
        return ""


def entries(menu):
    """What can be used in a menu of an older program: (name, number of its command, menu behind it). It is not opened for that."""
    out = []
    for n in range(win32gui.GetMenuItemCount(menu)):
        about, _keep = win32gui_struct.EmptyMENUITEMINFO()
        win32gui.GetMenuItemInfo(menu, n, True, about)
        i = win32gui_struct.UnpackMENUITEMINFO(about)
        if (name := tidy(i.text)) and not (i.fState or 0) & win32con.MFS_DISABLED and not (i.fType or 0) & win32con.MFT_SEPARATOR:
            out.append((name, 0 if i.hSubMenu else i.wID, i.hSubMenu or 0))
    return out


def cell(row, column):
    letters = ""
    while column:
        column, rest = divmod(column - 1, 26)
        letters = chr(65 + rest) + letters
    return f"{letters}{row}"


class Folder:
    """What the program wrote to the disk. Many programs say nothing after saving, and the file is the better proof anyway."""

    def __init__(self, path):
        """`path`: a folder, or the one document that is open. Then only that one can be lost: another program may write beside it."""
        path = Path(path)
        self.only = path.name if path.is_file() else None
        self.path, self.said, self.held, self.kept, self.missed = path.parent if self.only else path, [], None, None, []
        self.files = self._files()

    def _files(self):
        out = {}
        for p in self.path.glob("*") if self.only else self.path.rglob("*"):
            try:
                if p.is_file() and not p.name.startswith((".~lock", "~$")) and p.suffix != ".tmp":
                    out[p.relative_to(self.path).as_posix()] = (p.stat().st_mtime_ns, p.stat().st_size)
            except OSError:  # gone between the list and the look
                pass
        return out

    @staticmethod
    def _holds(parts):
        return {(p.kind, p.name): p.holds if p.kind == "box" else "there" for p in parts if p.kind in ("box", "tab")}

    def unsaved(self, parts):
        """What is different in the document since it was saved, for the card."""
        now, kept = self._holds(parts), self.kept or {}
        out = [f'{k}: "{kept.get((kind, k), "")[:80]}" becomes "{v[:80]}"' if kind == "box" else f'new tab "{k}"' for (kind, k), v in now.items() if v != kept.get((kind, k), "")]
        out += [f'the tab "{k}" goes' for kind, k in kept if kind == "tab" and (kind, k) not in now]
        return out[:8] + [f"and {len(out) - 8} more changes"] * (len(out) > 8)

    def lost(self):
        """The files whose old contents are gone since the last time. A file that was only moved is not lost."""
        out, self.missed = self.missed, []
        return [n for n in out if self.only in (None, n)]

    def news(self, parts):
        """Lines about the files. `parts`: boxes and tabs of the document window now, to tell what was saved with it."""
        holds = self._holds(parts)
        filled = any(v for (kind, name), v in holds.items() if kind == "box" and name.startswith(OURS))  # or it is a new sheet, and nothing was emptied
        self.held, self.kept = holds if self.held is None else self.held, holds if self.kept is None else self.kept
        now = self._files()
        for name in now.keys() & self.files.keys():
            if now[name] != self.files[name]:
                new = [f'{k} is now "{v}"' if kind == "box" else f'the tab "{k}" is new' for (kind, k), v in holds.items() if v != self.held.get((kind, k), "") and (v or filled)]
                new = (new + [f'the tab "{k}" is gone' for kind, k in self.held if kind == "tab" and (kind, k) not in holds])[:12]
                self.said.append(f"the file {name} was saved" + (", with: " + ", ".join(new) if new else ""))
                self.missed.append(name)
                self.kept = holds
        came = [(n.rpartition("/")[2], now[n][1]) for n in now.keys() - self.files.keys()]
        self.missed += [n for n in self.files.keys() - now.keys() if (n.rpartition("/")[2], self.files[n][1]) not in came]
        self.said += [f"a new file is there: {n}" for n in sorted(now.keys() - self.files.keys())] + [f"the file {n} is no longer there" for n in sorted(self.files.keys() - now.keys())]
        self.files = now
        return self.said[-8:]


class RealWindow:
    clicks = True  # a box can be pressed: that only puts the cursor there

    def __init__(self, windows, folder=None, point=lambda box, press=False, button=False: None):
        """`windows` lists the visible windows of this one program, the front one first. `folder`: where its files are, or its one document. `point` moves SOVA's own cursor, never the user's mouse."""
        self.point = point
        self.windows, self.folder = windows, folder and Folder(folder)
        self.found, self._at, self._title = {}, 0, ""
        self._menu, self._typed = None, {}  # (window, menu, its name) of an older program. What was typed into which box

    @property
    def title(self):
        self._read()
        return self._title

    def look(self):
        self._read()
        return [f.part for f in self._all]

    def opens(self, step):
        """This step only opens a menu, chooses something or puts the cursor into a box. It changes nothing."""
        return step.do == "press" and step.part in self.found and (self.found[step.part].how in ("open", "menu", "choose") or self.found[step.part].part.kind == "box")

    @property
    def drafts(self):
        """Only saving changes the file here: Writer and Calc, tried in experiment 23. SOVA has to know the folder, or it could not see that it was wrong about that."""
        h = self._top()
        return bool(self.folder and self._last() and h and win32gui.GetClassName(h).startswith("SAL"))

    def lost(self):
        return self.folder.lost() if self.folder else []

    def _nowhere(self):
        """About the paths that the loop typed into the boxes of this window."""
        return [x for name, f in self.found.items() if f.how == "set" and f.part.holds == self._typed.get(name) and (x := missing(f.part.holds))]

    def warns(self, step):
        """What the user has to see on the card of this step, or ""."""
        return missing(step.text) if step.do == "type" else "; ".join(self._nowhere() + (self.folder.unsaved(self._last()) if self.drafts else []))

    def do(self, step):
        """True if the program took the step, False if not, None if nobody saw it."""
        f = self.found.get(step.part)
        if f is None or step.do == "type" and f.part.kind != "box":
            return False
        if box := _place(f.element):
            self.point(box, button=step.do == "press")
        try:
            took = self._type(f, step.text) if step.do == "type" else self._press(f)
        except Exception:  # the program closed the window, does not allow this, or answered too late and did it all the same
            took = None
        if step.do == "type" and took:
            self._typed[step.part] = step.text
        self._settle()
        if step.do == "type" and took:
            end = time.monotonic() + LATE
            while not (took := (now := self.found.get(step.part)) is not None and (now.part.holds != f.part.holds or now.part.holds == step.text)) and time.monotonic() < end:
                f.how == "cell" and self._wake(f)
                time.sleep(0.5)
                self._at = 0
                self._read()
            took = took or (None if now is None else False)
        return took

    def _settle(self):
        time.sleep(SETTLE)
        end, before = time.monotonic() + LATE, None
        while (now := self._top()) != before or now is None:
            before = now
            if time.monotonic() > end:
                break
            time.sleep(0.2)
        self._at = 0
        self._read()

    def _top(self):
        for h in self.windows():
            try:
                if win32gui.IsWindowEnabled(h) and not win32gui.GetClassName(h).startswith(NO_WINDOW):
                    return h
            except win32gui.error:  # it closed in the meantime
                pass
        return None

    def _read(self):
        if time.monotonic() - self._at < 0.5:  # the loop asks for title and parts one after the other
            return
        begin = time.monotonic()
        end = begin + LATE
        while True:
            try:
                h = self._top()
                rows = self._parts(h) if h else []
            except Exception as e:  # parts came and went while they were read, or the computer is busy
                if time.monotonic() > begin + BUSY:
                    raise Unreadable("The window of the program cannot be read. The computer may be too busy") from e
                time.sleep(0.5)
                continue
            if rows or not h and not self.windows() or time.monotonic() > end:  # a busy program shows an empty window for a moment
                break
            time.sleep(0.5)
        self._title = (tidy(win32gui.GetWindowText(h)) or "without a title") if h else "the program is closed"  # a question of LibreOffice has none
        names = iter(apart([f.part.name for f in rows if f.how != "text"]))
        rows = [f if f.how == "text" else f._replace(part=f.part._replace(name=next(names))) for f in rows]
        self.found = {f.part.name: f for f in rows if f.how != "text"}
        document = any(f.how in ("paragraph", "cell") for f in rows)
        rows += [Found(Part("text", x), "text") for x in self._nowhere()]
        if self.folder:
            rows += [Found(Part("text", x), "text") for x in self.folder.news([f.part for f in rows if f.how != "text"] if document else self._last())]
        self._all, self._at = rows, time.monotonic()
        if document:
            self._document = [f.part for f in rows if f.how != "text"]

    def _last(self):
        """The boxes and tabs of the document, also while a small window is in front."""
        return getattr(self, "_document", [])

    def _parts(self, h):
        import pywinauto
        window = pywinauto.Desktop(backend="uia").window(handle=h).wrapper_object()
        kind = lambda e: e.element_info.control_type
        if _files_dialog(h):  # the user's folders are in this window
            return [f for e in window.descendants() if e.element_info.automation_id in ("1", "2", "1001", "FileTypeControlHost") and (f := _found(e))]
        if self._menu and self._menu[0] == h:
            return [Found(Part("menu", self._menu[2], "open"), "menu")] + [Found(Part("menu", name), "menu" if more else "command", more or number) for name, number, more in entries(self._menu[1])]
        self._menu = None
        out, menu, heads = [], [], []
        older = {name: more for name, _, more in entries(bar) if more} if (bar := win32gui.GetMenu(h)) else {}

        def walk(parent):
            for e in parent.children():
                i, k = e.element_info, kind(e)
                if k in ("TitleBar", "Window"):  # the frame, and windows of their own that are also listed here
                    continue
                if k == "HeaderItem":
                    heads.append(tidy(i.name))
                elif k == "ListItem" and heads:  # a row with columns
                    about = [f"{n} {tidy(c.element_info.name)}" for n, c in zip(heads[1:], e.children()[1:]) if tidy(c.element_info.name)]
                    about and out.append(Found(Part("text", f"{tidy(i.name)}: {', '.join(about)}"), "text"))
                    (f := _found(e)) and out.append(f._replace(how="choose"))
                elif k == "Document" and (found := _paragraphs(e)):
                    out.extend(found)
                elif k == "Table" and (found := _cells(e)):
                    out.extend(found)
                elif k == "ComboBox":
                    inner = [x for x in e.descendants() if kind(x) in ("Edit", "ListItem")]
                    out.extend(f for x in ([] if any(kind(x) == "Edit" for x in inner) else [e]) + inner if (f := _found(x)))
                else:
                    if k == "MenuItem" and tidy(i.name) in older:
                        out.append(Found(Part("menu", tidy(i.name)), "menu", older[tidy(i.name)]))
                    elif k == "MenuItem" and _opened(e):
                        menu[:] = [e]
                    elif f := _found(e):
                        out.append(f)
                    walk(e)
        walk(window)
        if menu:  # only the open menu can be used now
            return [Found(Part("menu", tidy(menu[0].element_info.name), "open"), "open", menu[0])] + [f for e in menu[0].children() if (f := _found(e, True))]
        return out

    def _press(self, f):
        e = f.element
        if f.how == "open":
            if f.part.holds == "open":  # LibreOffice does not listen to Collapse, but to Escape in its own window
                _key(self._top(), win32con.VK_ESCAPE)
            else:
                e.iface_expand_collapse.Expand()
        elif f.how == "menu":
            h = self._top()
            if f.element:  # the program fills its menu in when it hears that it opens
                win32gui.SendMessageTimeout(h, win32con.WM_INITMENUPOPUP, f.element, 0, win32con.SMTO_ABORTIFHUNG, 3000)
            self._menu = (h, f.element, f.part.name) if f.element else None
        elif f.how == "command":
            win32gui.PostMessage(self._menu[0], win32con.WM_COMMAND, f.element, 0)
            self._menu = None
        elif f.how == "toggle":
            e.iface_toggle.Toggle()
        elif f.how == "default":
            _legacy(e).DoDefaultAction()
        elif f.how == "cell":
            e.accSelect(3, 0)
        elif f.part.kind == "box":
            _legacy(e).Select(1)
        elif f.how in ("choose", "pick"):
            e.iface_selection_item.Select()
        else:
            e.iface_invoke.Invoke()
        return True

    def _type(self, f, text):
        h = self._top()
        if f.how == "set" and not win32gui.GetClassName(h).startswith("SAL"):
            f.element.iface_value.SetValue(text)
        elif "\n" in text or "\t" in text:  # these would leave the box
            return False
        elif f.how == "paragraph":  # a value that is set is shown, but the saved file keeps the old one (experiment 23)
            _legacy(f.element).Select(1)
            time.sleep(0.3)
            _key(h, win32con.VK_HOME)
            for _ in range(len(f.part.holds.encode("utf-16-le")) // 2):  # only this paragraph, not the end of it
                _key(h, win32con.VK_DELETE)
            end = time.monotonic() + LATE
            while _legacy(f.element).CurrentValue and time.monotonic() < end:  # letters right behind the keys are lost
                time.sleep(0.2)
            time.sleep(0.5)
            _letters(h, text)
        elif f.how == "set":  # the same in its boxes: it goes on with the old value
            f.element.iface_value.SetValue("")
            _legacy(f.element).Select(1)  # takes the focus
            time.sleep(0.3)
            _letters(h, text)
            if any(x.how in ("paragraph", "cell") for x in self.found.values()):  # a box of the main window counts only after Enter. In a small window Enter would press OK
                time.sleep(0.3)
                _letters(h, "\r")
        else:  # the same with a cell: the file would keep the old value
            f.element.accSelect(3, 0)  # takes the focus and the selection
            time.sleep(0.3)
            _letters(h, text)
            time.sleep(0.5)
            _key(h, win32con.VK_DELETE)  # Calc completes "L" to "Lark" from the cells above
            time.sleep(0.3)
            _letters(h, "\r")
            self._wake(f)
        return True

    def _wake(self, f):
        """A cell tells its new value only once another one is in use."""
        other = next((x for x in self.found.values() if x.how == "cell" and x.part.name != f.part.name), None)
        try:
            for e in (other, f, other) if other else ():  # a busy program shows no cells for a moment
                time.sleep(0.3)
                e.element.accSelect(3, 0)
        except Exception:  # too late. do() sees whether the value arrived, and comes here again
            pass


def _key(h, key):
    for message in (win32con.WM_KEYDOWN, win32con.WM_KEYUP):
        win32gui.PostMessage(h, message, key, 1)


def _letters(h, text):
    """Letters for this one window. The user's keyboard has no part in it."""
    for c in text:
        win32gui.PostMessage(h, win32con.WM_CHAR, ord(c), 1)


def _legacy(e):
    import pywinauto.uia_defines as d
    return d.get_elem_interface(e.element_info.element, "LegacyIAccessible")


def _place(e):
    """Where it is on the screen: left, top, right, bottom. None for an entry of an older menu, which is never opened there."""
    try:
        if hasattr(e, "accLocation"):
            left, top, wide, high = e.accLocation(0)
            return left, top, left + wide, top + high
        r = e.element_info.rectangle
        return r.left, r.top, r.right, r.bottom
    except Exception:
        return None


def _message(e):
    try:
        return _legacy(e).CurrentRole == ALERT
    except Exception:  # it does not say what it is
        return False


def _opened(e):
    try:
        return e.iface_expand_collapse.CurrentExpandCollapseState == 1
    except Exception:  # it opens nothing
        return False


def _files_dialog(h):
    """Windows' own window for opening and saving files."""
    inner = []
    win32gui.EnumChildWindows(h, lambda c, _: inner.append(win32gui.GetClassName(c)), None)
    return "DUIViewWndClassName" in inner


def _found(e, in_menu=False):
    """One part as the loop knows it, or None if it is of no use. An entry with a mark or a picture, such as a style, has no kind of its own in a menu of LibreOffice."""
    i = e.element_info
    kind, name = i.control_type, tidy(i.name)
    if not name or not i.visible:
        return None
    if kind in ("Text", "StatusBar"):
        return Found(Part("text", name), "text")
    if not i.enabled:
        return None
    if kind in ("Edit", "ComboBox"):
        try:
            value, fixed = e.iface_value.CurrentValue or "", e.iface_value.CurrentIsReadOnly
        except Exception:
            return None
        if value == i.name:  # a box that is named after what it holds, such as the one for the cell in use. Its name would change all the time
            return None
        if kind == "ComboBox":
            return Found(Part("list", name, tidy(value)), "open", e)
        return Found(Part("text", f"{name} {tidy(value)}"), "text") if fixed else Found(Part("box", name, value), "set", e)
    if in_menu and kind == "Custom":
        return Found(Part("menu", name), "default", e)
    if kind not in PRESSED:
        return Found(Part("text", name), "text") if _message(e) else None
    if kind == "CheckBox":
        return Found(Part("switch", name, "on" if e.iface_toggle.CurrentToggleState == 1 else "off"), "toggle", e)
    if kind in ("ListItem", "TabItem", "TreeItem", "RadioButton"):
        try:
            return Found(Part(PRESSED[kind], name, "chosen" if e.iface_selection_item.CurrentIsSelected else ""), "choose" if kind in ("TabItem", "TreeItem") else "pick", e)
        except Exception:  # such as the styles in a menu, which can only be pressed
            return Found(Part(PRESSED[kind], name), "invoke", e)
    if kind == "MenuItem":
        try:
            e.iface_expand_collapse
            return Found(Part("menu", name), "open", e)
        except Exception:
            pass
    return Found(Part(PRESSED[kind], name), "invoke", e)


def _paragraphs(document):
    """The text of a document as boxes, so that it can be rewritten."""
    out = []
    for e in document.descendants():
        if e.element_info.control_type == "Custom":
            try:
                value = _legacy(e).CurrentValue
            except Exception:
                continue
            out.append(Found(Part("box", f"paragraph {len(out) + 1}", value or ""), "paragraph", e))
    return out


def _cells(table):
    """The cells in use, the empty rows under them and one empty column beside them."""
    from comtypes.gen.Accessibility import IAccessible
    try:
        sheet = _legacy(table).GetIAccessible()
        one = lambda n: sheet.accChild(n).QueryInterface(IAccessible)
        wide = next(w for w in STRIDES if one(w + 1).accName(0) == "A2")
    except Exception:  # a table of another kind
        return []
    held = {}
    for row in range(1, ROWS + 1):
        for column in range(1, COLUMNS + 1):
            c = one((row - 1) * wide + column)
            held[row, column] = c, c.accValue(0) or ""
        if not any(held[r, c][1] for r in range(max(1, row - FREE + 1), row + 1) for c in range(1, COLUMNS + 1)) and row >= FREE:
            break
    last = [max((k[n] for k, (_, v) in held.items() if v), default=0) + more for n, more in ((0, FREE), (1, 1))]
    return [Found(Part("box", f"cell {cell(r, c)}", v), "cell", e) for (r, c), (e, v) in held.items() if r <= last[0] and c <= last[1]]
