"""The hidden desktop, second part: does a question window and a "Save as" window work there, and can SOVA take a picture of a window that is on no screen, to show the user what happens?
python -m experiments.exp22_hidden_desktop.more        again only the made-up WPF program, in a temporary folder. The picture is thrown away after it was measured"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE, NAME = Path(__file__).parent, "SovaTry2"


def worker(folder):
    import ctypes

    import pythoncom
    import pywinauto
    import win32gui
    import win32process
    import win32ui
    from PIL import Image
    pythoncom.CoInitialize()
    row, program = {}, subprocess.Popen([folder / "wpf.exe", folder / "out.txt"])

    def windows():
        out = []
        for _ in range(50):
            try:
                win32gui.EnumWindows(lambda h, _: out.append(h) if win32gui.IsWindowVisible(h) and win32process.GetWindowThreadProcessId(h)[1] == program.pid and win32gui.GetWindowText(h) else None, None)
                return out
            except win32gui.error:
                out.clear()
        return out

    def wait(title):
        end = time.monotonic() + 12
        while time.monotonic() < end:
            if hit := [h for h in windows() if win32gui.GetWindowText(h) == title]:
                return pywinauto.Desktop(backend="uia").window(handle=hit[0]).wrapper_object()
            time.sleep(0.1)
        raise TimeoutError(f"no window {title}, only {[win32gui.GetWindowText(h) for h in windows()]}")

    part = lambda w, name, kind: next(e for e in w.descendants(control_type=kind) if e.element_info.name.replace("&", "") == name)
    try:
        main = wait("Wpf Book")
        part(main, "Clear", "Button").iface_invoke.Invoke()
        ask = wait("Really?")
        row["question window"] = [f"{e.element_info.control_type} {e.element_info.name}" for e in ask.descendants() if e.element_info.name]
        next(e for e in ask.descendants(control_type="Button") if e.element_info.automation_id == "7").iface_invoke.Invoke()  # 7 is No
        time.sleep(0.3)
        h, (l, t, r, b) = main.handle, win32gui.GetWindowRect(main.handle)
        dc = win32ui.CreateDCFromHandle(win32gui.GetWindowDC(h)); mem = dc.CreateCompatibleDC(); bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(dc, r - l, b - t); mem.SelectObject(bitmap)
        ok = ctypes.windll.user32.PrintWindow(h, mem.GetSafeHdc(), 2)
        picture = Image.frombuffer("RGB", (r - l, b - t), bitmap.GetBitmapBits(True), "raw", "BGRX", 0, 1)
        row["picture"] = {"ok": bool(ok), "size": picture.size, "colours": len(picture.getcolors(1 << 20))}
        picture.save(folder / "picture.png")
        part(main, "Save as", "Button").iface_invoke.Invoke()
        dialog = wait("Keep a copy")
        box = next(e for e in dialog.descendants(control_type="Edit") if e.element_info.automation_id == "1001")
        box.iface_value.SetValue(str(folder / "copy.txt"))
        next(e for e in dialog.descendants(control_type="Button") if e.element_info.automation_id == "1").iface_invoke.Invoke()
        time.sleep(1)
        row["save window wrote"] = (folder / "copy.txt").read_text(encoding="utf-8") if (folder / "copy.txt").exists() else None
    except Exception as e:
        row["failed"] = f"{type(e).__name__}: {e}"[:300]
    finally:
        program.kill()
        program.wait()
    (folder / "report.json").write_text(json.dumps(row), encoding="utf-8")


def main():
    import win32con
    import win32gui
    import win32process
    import win32service

    from .run import build_wpf
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        folder = Path(t)
        build_wpf(folder)
        desktop, start, front, fronts, begin = win32service.CreateDesktop(NAME, 0, win32con.GENERIC_ALL, None), win32process.STARTUPINFO(), win32gui.GetForegroundWindow(), set(), time.monotonic()
        start.lpDesktop = NAME
        process, *_ = win32process.CreateProcess(sys.executable, subprocess.list2cmdline([sys.executable, "-m", __spec__.name, "worker", t]), None, None, False, win32con.CREATE_NO_WINDOW, None, None, start)
        while win32process.GetExitCodeProcess(process) == 259 and time.monotonic() - begin < 60:
            fronts.add(win32gui.GetForegroundWindow())
            time.sleep(0.05)
        if win32process.GetExitCodeProcess(process) == 259:
            win32process.TerminateProcess(process, 1)
        done = folder / "report.json"
        print(done.read_text(encoding="utf-8") if done.exists() else "no report", "\nfront window on the user's desktop changed:", fronts != {front}, f"| {time.monotonic() - begin:.1f} s")
        if sys.argv[1:2] == ["keep"] and (folder / "picture.png").exists():
            Path(sys.argv[2]).write_bytes((folder / "picture.png").read_bytes())
        desktop.CloseDesktop()


if __name__ == "__main__":
    worker(Path(sys.argv[2])) if sys.argv[1:2] == ["worker"] else main()
