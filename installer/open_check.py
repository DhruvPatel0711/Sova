"""Opens the packed SOVA as its icon does, takes a picture of its window and closes it: python installer/open_check.py PACK PICTURE.png
Its settings are in a temporary folder. It uses neither keys nor the mouse, and never presses Run, so no model is loaded."""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from PIL import ImageGrab

PACK, PICTURE = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
u.PostMessageW.argtypes = wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
k.OpenProcess.restype = wintypes.HANDLE
k.QueryFullProcessImageNameW.argtypes = wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.c_void_p
k.CloseHandle.argtypes = wintypes.HANDLE,
ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)


def window():
    """The visible window of the packed copy's own window program: another SOVA may be open."""
    mine = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        owner, name, size = wintypes.DWORD(), ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        if u.IsWindowVisible(wintypes.HWND(h)):
            u.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(owner))
            if process := k.OpenProcess(0x1000, False, owner.value):
                if k.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)) and Path(name.value).is_relative_to(PACK):
                    mine.append(h)
                k.CloseHandle(process)
        return True
    u.EnumWindows(each, 0)
    return mine[0] if mine else None


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
    env = {n: v for n, v in os.environ.items() if not n.startswith(("PYTHON", "UV_", "VIRTUAL_ENV"))}
    env |= {"SOVA_HOME": home, "PATH": rf"{os.environ['SystemRoot']}\System32;{os.environ['SystemRoot']}"}
    began = time.monotonic()
    sova = subprocess.Popen([PACK / "pythonw.exe", "-I", "-m", "sova.desk"], cwd=home, env=env)
    try:
        while not (h := window()):
            assert sova.poll() is None, f"SOVA ended by itself with {sova.returncode}"
            assert time.monotonic() - began < 60, "No window after 60 seconds"
            time.sleep(0.05)
        print(f"PASS: the window is there after {time.monotonic() - began:.1f} s")
        time.sleep(6)
        r = wintypes.RECT()
        u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))
        ImageGrab.grab((r.left, r.top, r.right, r.bottom)).save(PICTURE)
        u.PostMessageW(h, 0x112, 0xF060, 0)  # what the X sends
        assert sova.wait(30) == 0, f"SOVA ended with {sova.returncode}"
        time.sleep(1)
        assert not window(), "The window program is still there"
        log = Path(home, "app.log").read_text(encoding="utf-8")
        assert not log.strip(), f"SOVA wrote down a fault:\n{log}"
        print("PASS: the X closes it, nothing is left running, no fault in its log")
    finally:
        if sova.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(sova.pid)], capture_output=True)
