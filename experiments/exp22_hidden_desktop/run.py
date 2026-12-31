"""Can SOVA drive a real program out of the user's sight? A second Windows desktop that is never shown, with two tiny made-up programs built here. No program of the user's is opened.
python -m experiments.exp22_hidden_desktop.run
The parent makes the desktop, starts a worker on it, and meanwhile looks at the user's own desktop: front window, mouse, and any window of our programs. The worker starts the programs there and reads, types and presses with Windows' automation, as sova/apps.py does. No key, mouse or clipboard is used."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE, NAME = Path(__file__).parent, "SovaTry"
TITLES = ("Address Book", "Wpf Book")


def build_wpf(folder):
    net = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319"
    subprocess.run([net / "csc.exe", "/nologo", "/target:winexe", *(f"/r:{net / 'WPF' / d}.dll" for d in ("PresentationFramework", "PresentationCore", "WindowsBase")), "/r:System.Xaml.dll", f"/out:{folder / 'wpf.exe'}", HERE / "wpf_book.cs"], check=True, capture_output=True)


def worker(folder):
    import pythoncom
    import pywinauto
    import win32gui
    import win32process
    pythoncom.CoInitialize()
    report = {}
    for exe, title, text, press in ((folder / "forms.exe", TITLES[0], "Ada Lund", ["Save"]), (folder / "wpf.exe", TITLES[1], "Ada Lund", ["Night mode", "Save"])):
        row, out = report.setdefault(title, {}), folder / f"{exe.stem}.txt"
        program = subprocess.Popen([exe, out])
        try:
            end, found = time.monotonic() + 15, []
            while not found and time.monotonic() < end:
                try:
                    win32gui.EnumWindows(lambda h, _: found.append(h) if win32gui.GetWindowText(h) == title and win32process.GetWindowThreadProcessId(h)[1] == program.pid else None, None)
                except win32gui.error:  # a window closed or opened while they were listed: look again
                    pass
                time.sleep(0.1)
            row["window found"] = bool(found)
            window = pywinauto.Desktop(backend="uia").window(handle=found[0]).wrapper_object()
            begin = time.monotonic()
            look = lambda: [e for e in window.descendants() if e.element_info.control_type in ("Edit", "Button", "CheckBox", "Text")]
            row["parts"] = [f"{e.element_info.control_type} {e.element_info.name}" for e in look()]
            row["ms to look"] = round((time.monotonic() - begin) * 1000)
            part = lambda name, kind: next(e for e in look() if e.element_info.name == name and e.element_info.control_type == kind)
            box = part("Name", "Edit")
            box.iface_value.SetValue(text)
            row["box holds"] = box.iface_value.CurrentValue
            for p in press:
                e = part(p, "CheckBox" if p == "Night mode" else "Button")
                e.iface_toggle.Toggle() if p == "Night mode" else e.iface_invoke.Invoke()
                time.sleep(0.3)
            row["texts after"] = [e.element_info.name for e in look() if e.element_info.control_type == "Text"]
            row["file"] = out.read_text(encoding="utf-8") if out.exists() else None
        except Exception as e:
            row["failed"] = f"{type(e).__name__}: {e}"[:300]
        finally:
            program.kill()
            program.wait()
    (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")


def main():
    import win32api
    import win32con
    import win32gui
    import win32process
    import win32service
    net = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        folder = Path(t)
        subprocess.run([net / "csc.exe", "/nologo", "/target:winexe", f"/out:{folder / 'forms.exe'}", HERE.parents[1] / "evals/address_book.cs"], check=True, capture_output=True)
        build_wpf(folder)
        desktop = win32service.CreateDesktop(NAME, 0, win32con.GENERIC_ALL, None)
        start = win32process.STARTUPINFO()
        start.lpDesktop = NAME
        front, mouse, seen, fronts, begin = win32gui.GetForegroundWindow(), win32api.GetCursorPos(), set(), set(), time.monotonic()
        process, thread, pid, _ = win32process.CreateProcess(sys.executable, subprocess.list2cmdline([sys.executable, "-m", __spec__.name, "worker", t]), None, None, False, win32con.CREATE_NO_WINDOW, None, None, start)
        while win32process.GetExitCodeProcess(process) == 259 and time.monotonic() - begin < 60:
            win32gui.EnumWindows(lambda h, _: seen.add(win32gui.GetWindowText(h)) if win32gui.GetWindowText(h) in TITLES else None, None)
            fronts.add(win32gui.GetForegroundWindow())
            time.sleep(0.05)
        if win32process.GetExitCodeProcess(process) == 259:
            win32process.TerminateProcess(process, 1)
        done = folder / "report.json"
        print(json.dumps(json.loads(done.read_text(encoding="utf-8")) if done.exists() else {"worker": f"no report, exit {win32process.GetExitCodeProcess(process)}"}, indent=1))
        print("our windows seen on the user's desktop:", sorted(seen) or "none", "| front window changed:", fronts != {front}, "| mouse moved (the user may have):", win32api.GetCursorPos() != mouse, f"| {time.monotonic() - begin:.1f} s")
        desktop.CloseDesktop()


if __name__ == "__main__":
    worker(Path(sys.argv[2])) if sys.argv[1:2] == ["worker"] else main()
