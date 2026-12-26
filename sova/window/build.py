"""Build SovaWindow.exe with the C# compiler that is part of Windows. Needs no download: run `python -m sova.window.build`."""
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "bin"
EXE = OUT / "SovaWindow.exe"
SOURCES = HERE / "Window.cs", HERE / "Desk.cs", HERE / "Cursor.cs"


def build():
    windows = Path(os.environ["SystemRoot"])
    net, meta = windows / "Microsoft.NET/Framework64/v4.0.30319", windows / "System32/WinMetadata"
    parts = [meta / f"Windows.{n}.winmd" for n in ("UI", "Foundation", "Graphics", "System")]
    parts += [net / f"{n}.dll" for n in ("System.Runtime", "System.Runtime.WindowsRuntime", "System.Runtime.InteropServices.WindowsRuntime", "System.Threading.Tasks", "System.Numerics.Vectors", "System.Numerics", "System.ObjectModel")]
    parts += [OUT / f"Microsoft.Web.WebView2.{n}.dll" for n in ("Core", "WinForms")]
    done = subprocess.run([net / "csc.exe", "/nologo", "/optimize", "/target:winexe", "/platform:x64", f"/out:{EXE}", f"/win32icon:{HERE / 'sova.ico'}", *(f"/r:{p}" for p in parts), *SOURCES], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode:
        raise RuntimeError(done.stdout or done.stderr)


def ready():
    """The program, built first if it is missing or older than its sources or its icon."""
    if not EXE.exists() or EXE.stat().st_mtime < max(s.stat().st_mtime for s in (*SOURCES, HERE / "sova.ico")):
        build()
    return EXE


if __name__ == "__main__":
    build()
    print(EXE)
