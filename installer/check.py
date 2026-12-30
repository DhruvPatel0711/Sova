"""Started with the packed Python: does the copy work with nothing but its own files? PACK/python.exe -I installer/check.py
Starts itself once more, in another folder, with only Windows' own programs on the PATH and with settings of its own. Opens no window."""
import ctypes
import importlib
import os
import pkgutil
import subprocess
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

PACK, WINDOWS = Path(sys.executable).parent, Path(os.environ["SystemRoot"])


def loaded():
    """Every program file of this process, as Windows lists them."""
    k, p = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k.GetCurrentProcess.restype = wintypes.HANDLE
    p.EnumProcessModules.argtypes = wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p
    k.GetModuleFileNameW.argtypes = wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD
    handles, size, name = (wintypes.HMODULE * 4096)(), wintypes.DWORD(), ctypes.create_unicode_buffer(1024)
    assert p.EnumProcessModules(k.GetCurrentProcess(), handles, ctypes.sizeof(handles), ctypes.byref(size))
    for h in handles[:size.value // ctypes.sizeof(wintypes.HMODULE)]:
        k.GetModuleFileNameW(h, name, 1024)
        yield Path(name.value)


def inside():
    import onnxruntime, sova  # noqa: E401
    names = [m.name for m in pkgutil.walk_packages(sova.__path__, "sova.")]
    for name in names:
        importlib.import_module(name)
    for name in ("onnx_asr", "winocr", "playwright.sync_api", "pywinauto", "docx", "pptx", "openpyxl", "pdfplumber", "huggingface_hub"):  # some are loaded only when they are needed
        importlib.import_module(name)
    from playwright._impl._driver import get_driver_path
    from sova.window.build import EXE, HERE, SOURCES
    strange = [p for p in sys.path if not Path(p).is_relative_to(PACK)]
    strange += [m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None) and not Path(m.__file__).is_relative_to(PACK) and m.__name__ != "__main__"]
    files = list(loaded())
    strange += [f for f in files if not f.is_relative_to(PACK) and not f.is_relative_to(WINDOWS)]
    strange += [f for f in files if f.name.casefold().startswith(("msvcp140", "vcruntime140")) and not f.is_relative_to(PACK)]  # Windows has them here, but not on every PC
    assert not strange, f"From outside the copy: {strange}"
    here = {f.name.casefold() for f in files}
    assert {"msvcp140.dll", "msvcp140_1.dll"} <= here, "The Microsoft files were not used, so this proves nothing about them"
    assert all(Path(p).is_relative_to(PACK) and Path(p).exists() for p in get_driver_path())
    assert EXE.stat().st_mtime >= max(s.stat().st_mtime for s in (*SOURCES, HERE / "sova.ico")), "SOVA would build its window program again on the new PC"
    print(f"PASS: {len(names)} parts of SOVA and {len(files)} program files, all from {PACK} or Windows")


if __name__ == "__main__":
    if "inside" in sys.argv:
        inside()
    else:
        with tempfile.TemporaryDirectory() as empty:
            clean = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "PROCESSOR_ARCHITECTURE") if k in os.environ}
            sys.exit(subprocess.run([sys.executable, "-I", __file__, "inside"], cwd=empty, env=clean | {"SOVA_HOME": empty, "PATH": f"{WINDOWS / 'System32'};{WINDOWS}"}).returncode)
