"""What can be read and done in the real windows through Windows' automation, without a key? No online call, no model.
python -m experiments.exp23_real_apps.probe 7zip|writer|calc       on the hidden desktop, made-up files in a temporary folder"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evals.hidden import run, windows

from .start import OFFICE, ZIP, profile

PATTERNS = "Invoke ExpandCollapse Toggle Value SelectionItem Text LegacyIAccessible Window ScrollItem".split()


def patterns(e):
    import pywinauto.uia_defines as d
    out = []
    for p in PATTERNS:
        try:
            d.get_elem_interface(e.element_info.element, p)
            out.append(p)
        except Exception:
            pass
    return out


def worker(app, folder):
    import pythoncom
    import pywinauto
    import win32con
    import win32gui
    pythoncom.CoInitialize()
    say = lambda *x: (print(*x, file=log), log.flush())
    log = open(folder / "log.txt", "w", encoding="utf-8")
    files = folder / "files"
    files.mkdir()
    (files / "Harbour list.txt").write_text("boats", encoding="utf-8")
    if app == "7zip":
        program = subprocess.Popen([ZIP, files])
    else:
        import docx
        import openpyxl
        d = docx.Document()
        for t in ("Harbour festival", "The boats leave at nine.", "Bring a warm coat."):
            d.add_paragraph(t)
        d.save(files / "SovaTry Harbour.docx")
        b = openpyxl.Workbook()
        b.active.title = "Boats"
        for r in (("Boat", "Length"), ("Lark", 12), ("Heron", 9)):
            b.active.append(r)
        b.save(files / "SovaTry Harbour.xlsx")
        program = subprocess.Popen([OFFICE / "soffice.exe", profile(folder / "profile"), "--norestore", "--nologo", "--nolockcheck", files / ("SovaTry Harbour.docx" if app == "writer" else "SovaTry Harbour.xlsx")])
    own = lambda: [h for h in windows() if "UAC" not in win32gui.GetClassName(h)]
    wrap = lambda h: pywinauto.Desktop(backend="uia").window(handle=h).wrapper_object()
    end = time.monotonic() + 60
    while not [h for h in own() if win32gui.GetWindowText(h)] and time.monotonic() < end:
        time.sleep(0.3)
    time.sleep(4)
    def show(why, only=None, limit=400):
        say("\n##", why)
        for h in own():
            w = wrap(h)
            i = w.element_info
            say(f"window {i.name!r} {win32gui.GetClassName(h)} enabled={win32gui.IsWindowEnabled(h)} modal/owner={win32gui.GetWindow(h, 4)}")
            n = 0
            for e in w.descendants():
                i = e.element_info
                if i.control_type in ("Custom", "Separator", "ToolBar", "Pane", "TitleBar", "ScrollBar", "Thumb") or only and i.control_type not in only or n >= limit:
                    continue
                n += 1
                value = ""
                try:
                    value = e.iface_value.CurrentValue
                except Exception:
                    pass
                say(f"  {i.control_type} {i.name!r} id={i.automation_id!r} on={i.enabled} seen={i.visible} {'+'.join(patterns(e))} {value!r}")
    def find(name, kinds):
        return next(e for h in own() for e in wrap(h).descendants() if (name is None or e.element_info.name.replace("&", "") == name) and e.element_info.control_type in kinds)
    def act(name, kinds, how):
        try:
            e = find(name, kinds)
            getattr(getattr(e, "iface_" + how[0]), how[1])()
            time.sleep(1)
            say(f"\n>> {name} {how}: ok")
        except Exception as x:
            say(f"\n>> {name} {how}: {type(x).__name__} {x}"[:300])
    def tree(kind, limit=40):
        """Everything below a part, whatever it is."""
        say(f"\n## below the {kind}")
        try:
            for e in find(None, [kind]).descendants()[:limit]:
                i = e.element_info
                say(f"  {i.control_type} {i.name!r} {i.rich_text!r} {'+'.join(patterns(e))}")
        except Exception as x:
            say(f"{type(x).__name__} {x}"[:300])
    def put(name, kinds, text, window=None):
        try:
            find(name, kinds).iface_value.SetValue(text)
            say(f"\n>> {name} set to {text}: holds {find(name, kinds).iface_value.CurrentValue!r}")
        except Exception as x:
            say(f"\n>> {name} set: {type(x).__name__} {x}"[:300])
    def chars(text):
        """Letters sent to our own window only. The user's keyboard has no part in it."""
        h = next(h for h in own() if win32gui.GetWindowText(h))
        inner = []
        win32gui.EnumChildWindows(h, lambda c, _: inner.append((c, win32gui.GetClassName(c))), None)
        say("child windows", inner)
        for c in text:
            win32gui.PostMessage(h, win32con.WM_CHAR, ord(c), 1)
        time.sleep(1)
    if app == "7zip":
        act("Harbour list.txt", ["ListItem"], ("selection_item", "Select"))
        act("Info", ["Button"], ("invoke", "Invoke"))
        show("after Info")
        act("OK", ["Button"], ("invoke", "Invoke"))
        act("File", ["MenuItem"], ("expand_collapse", "Expand"))
        show("after File", ["MenuItem", "Menu"])
        act("File", ["MenuItem"], ("expand_collapse", "Collapse"))
        act("Add", ["Button"], ("invoke", "Invoke"))
        show("after Add")
    else:
        def old(why, only=("Custom", "Document", "Table", "DataItem")):
            """What the older interface (MSAA) says about the parts that have no name or value."""
            say("\n##", why)
            for h in own()[-1:]:
                for e in wrap(h).descendants():
                    i = e.element_info
                    if i.control_type not in only:
                        continue
                    try:
                        q = e.iface_legacy_iaccessible if hasattr(e, "iface_legacy_iaccessible") else d.get_elem_interface(i.element, "LegacyIAccessible")
                        if any((q.CurrentName, q.CurrentValue, q.CurrentDescription)) or i.control_type != "Custom" or q.CurrentRole not in (20, 9, 16, 10):
                            say(f"  {i.control_type} role={q.CurrentRole} state={q.CurrentState:#x} name={q.CurrentName!r} value={q.CurrentValue!r} about={q.CurrentDescription!r} does={q.CurrentDefaultAction!r}")
                    except Exception as x:
                        say(f"  {i.control_type} {type(x).__name__} {x}"[:200])
        import pywinauto.uia_defines as d
        old("before")
        if app == "calc":
            put("A1", ["Edit"], "B3")
            act("A1", ["Edit"], ("invoke", "Invoke"))
            act("A1", ["ComboBox"], ("invoke", "Invoke"))
        h = next(h for h in own() if win32gui.GetWindowText(h))
        for how in ("PostMessage", "SendMessage"):
            win32gui.PostMessage(h, win32con.WM_SETFOCUS, 0, 0)
            for c in "77\r":
                getattr(win32gui, how)(h, win32con.WM_CHAR, ord(c), 1)
            time.sleep(1)
            old("after letters by " + how)
        if app == "writer":
            paragraphs = [e for e in find(None, ["Document"]).descendants()]
            for e in paragraphs[1:2]:
                for what in ("SetValue", ):
                    try:
                        d.get_elem_interface(e.element_info.element, "LegacyIAccessible").SetValue("The boats leave at ten.")
                        say("SetValue on a paragraph: ok")
                    except Exception as x:
                        say(f"SetValue on a paragraph: {type(x).__name__} {x}"[:200])
            old("after SetValue")
    say("recent links:", [p.name for p in Path(os.environ["APPDATA"], "Microsoft/Windows/Recent").glob("*SovaTry*")])
    log.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "worker":
        worker(sys.argv[2], Path(sys.argv[3]))
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            result = run(__spec__.name, "worker", sys.argv[1], t, seconds=150, name="SovaProbe" + sys.argv[1])
            time.sleep(1)
            print((Path(t) / "log.txt").read_text(encoding="utf-8") if (Path(t) / "log.txt").exists() else "no log")
            print("exit, seen on the user's desktop:", result)
