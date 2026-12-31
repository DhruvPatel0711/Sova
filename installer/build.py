"""Packs SOVA for a PC that has nothing of it: python installer/build.py FOLDER
Copies Python, the packages, SOVA and two Microsoft files into FOLDER/pack, checks the copy, then lets Inno Setup make FOLDER/SOVA-Setup.exe. Downloads nothing."""
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
# onnxruntime needs these. Neither Python nor the packages have them, and a new PC may not either. Visual Studio's licence allows passing on what is in its Redist folder
RUNTIME = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/2022/BuildTools/VC/Redist/MSVC/14.44.35112/x64/Microsoft.VC143.CRT"
INNO = Path(os.environ["LOCALAPPDATA"]) / "Programs/Inno Setup 6/ISCC.exe"
UNUSED = "__pycache__", "test", "idlelib", "ensurepip", "turtledemo", "tkinter", "EXTERNALLY-MANAGED"


def run(*command, **more):
    return subprocess.run([str(c) for c in command], check=True, cwd=ROOT, **more)


def python(pack):
    """The Python behind the project's environment, as plain files. The environment itself only points to it."""
    if sys.version_info[:2] != (3, 12):
        sys.exit("Start this with the project's own Python 3.12")
    base = Path(sys.base_prefix)
    pack.mkdir(parents=True)
    for part in ("DLLs", "Lib"):
        shutil.copytree(base / part, pack / part, ignore=lambda folder, names: [n for n in names if n in UNUSED or n == "site-packages"])
    for file in (*base.glob("*.exe"), *base.glob("*.dll"), base / "LICENSE.txt"):
        shutil.copy2(file, pack)


def packages(pack, site):
    """Exactly what uv.lock names, each file checked against its fingerprint there, from uv's store on this PC."""
    wanted = pack.with_name("packages.txt")
    run("uv", "export", "--offline", "--frozen", "--no-dev", "--no-emit-project", "--quiet", "-o", wanted)
    run("uv", "pip", "install", "--offline", "--quiet", "--no-deps", "--require-hashes", "--link-mode", "copy", "--python", pack / "python.exe", "--target", site, "-r", wanted)


def sova(pack, site):
    """Only files that git knows, so that no key, setting or log can slip in."""
    for name in run("git", "ls-files", "-z", "sova", capture_output=True, text=True, encoding="utf-8").stdout.split("\0")[:-1]:
        (site / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, site / name)
    run(pack / "python.exe", "-I", "-m", "sova.window.build")
    for name in ("msvcp140.dll", "msvcp140_1.dll"):
        shutil.copy2(RUNTIME / name, pack)


def main(out):
    pack = out / "pack"
    if pack.exists():
        if not (pack / "python.exe").exists():
            sys.exit(f"{pack} is not an earlier copy of SOVA, so it is left alone")
        shutil.rmtree(pack)
    site = pack / "Lib" / "site-packages"
    python(pack)
    packages(pack, site)
    sova(pack, site)
    run(pack / "python.exe", "-I", "-m", "compileall", "-q", "-j", "2", "--invalidation-mode", "unchecked-hash", pack / "Lib")  # ready made, or the first start is slow
    run(pack / "python.exe", "-I", ROOT / "installer" / "check.py")
    print(f"{pack}: {sum(f.stat().st_size for f in pack.rglob('*') if f.is_file()) / 1e6:.0f} MB")
    if not INNO.exists():
        sys.exit("The copy is ready and checked. Inno Setup 6 is not installed, so no setup file was made")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    run(INNO, "/Qp", f"/DVersion={version}", f"/DPack={pack}", f"/O{out}", ROOT / "installer" / "sova.iss")
    setup = out / "SOVA-Setup.exe"
    print(f"{setup}: {setup.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
