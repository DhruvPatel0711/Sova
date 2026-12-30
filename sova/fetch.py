"""`python -m sova.fetch [--speech] [--pictures]`: what the installer does not pack, in a plain text window. It shows every size and asks before it fetches anything.
A download that broke off goes on where it stopped when this is started again."""
import errno
import hashlib
import http.client
import json
import msvcrt
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path

from .planner import EYES, HOST, MODEL
from .safety import ToolError, plain

# (address, bytes, SHA256) of the version SOVA was tested with. The fingerprint is the one in Microsoft's winget list
OLLAMA = "https://github.com/ollama/ollama/releases/download/v0.40.26/OllamaSetup.exe", 2_109_369_192, "c9863bd8abebee1edc956b10513ee80e553e8a9e23c23b3b2ba342e9d4ffcd66"
PART = Path(tempfile.gettempdir()) / "sova-setup" / "OllamaSetup.exe"
APP = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama" / "ollama app.exe"
CURL = Path(os.environ["SystemRoot"]) / "System32" / "curl.exe"  # part of Windows
RETRY = "--retry", "5"
START = 90  # seconds Ollama may take to start
UNPACKED = 3.8  # GB Ollama takes once installed, besides its setup file


def run(*command):
    return subprocess.run(command).returncode


def start(app):
    subprocess.Popen([app])


# --- Ollama --------------------------------------------------------------

def models():
    """The names Ollama lists, or None when it does not answer."""
    try:
        with closing(http.client.HTTPConnection(*HOST, timeout=5)) as line:
            line.request("GET", "/api/tags")
            return [m["name"] for m in json.loads(line.getresponse().read())["models"]]
    except (OSError, http.client.HTTPException, ValueError, KeyError):
        return None


def wake():
    if models() is None:
        start(APP)
        end = time.monotonic() + START
        while models() is None:
            if time.monotonic() > end:
                raise ToolError("Ollama did not start. Start it from the Start menu")
            time.sleep(0.5)


def download():
    address, size, _ = OLLAMA
    PART.parent.mkdir(parents=True, exist_ok=True)
    there = lambda: PART.stat().st_size if PART.exists() else 0
    while (before := there()) < size:  # curl gives up when the line breaks in the middle. As long as more arrives, it goes on from there
        failed = subprocess.run([CURL, "-fL", "--progress-bar", *RETRY, "-C", "-", "-o", PART, address]).returncode
        if failed == 23:
            raise ToolError("The setup of Ollama could not be written. The disk may be full")
        if there() <= before:
            raise ToolError("The download of Ollama broke off. Check the internet connection")


def install():
    download()
    with PART.open("rb") as f:
        right = hashlib.file_digest(f, "sha256").hexdigest() == OLLAMA[2]
    if not right:
        PART.unlink()
        raise ToolError("What arrived is not the file Ollama published, so it was deleted and not started")
    if run(PART, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"):
        raise ToolError("Ollama could not be installed")
    PART.unlink(missing_ok=True)


def pull(model):
    """Ollama itself keeps the parts of a download that broke off."""
    last = {}
    try:
        with closing(http.client.HTTPConnection(*HOST, timeout=900)) as line:  # it is silent while it checks a large file
            line.request("POST", "/api/pull", json.dumps({"model": model}), {"Content-Type": "application/json"})
            for row in line.getresponse():
                last = json.loads(row)
                if "error" in last:
                    raise ToolError(f"Ollama could not fetch {model}: {plain(last['error'])}")
                if last.get("total"):
                    print(f"\r  {last.get('completed', 0) / 1e9:.2f} of {last['total'] / 1e9:.2f} GB   ", end="", flush=True)
    except (OSError, http.client.HTTPException, ValueError):
        last = {}
    print()
    if last.get("status") != "success":
        raise ToolError(f"The download of {model} broke off. Check the internet connection")
    if model not in (models() or []):
        raise ToolError(f"{model} is not there, although Ollama said so")


# --- speech ----------------------------------------------------------------

def speech(fetch):
    """Is the speech model there? With `fetch` it is downloaded first."""
    os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    from huggingface_hub import snapshot_download

    from .voice import MODEL, MODEL_FILES
    try:
        snapshot_download(MODEL, allow_patterns=MODEL_FILES, local_files_only=not fetch)
        return True
    except Exception as e:  # the library has many kinds, also for a half finished download
        if fetch:
            if getattr(e, "errno", None) == errno.ENOSPC:
                raise ToolError("The speech model could not be written, because the disk is full") from e
            raise ToolError(f"The speech model could not be fetched ({type(e).__name__}). Check the internet connection") from e
        return False


# --- all of it -------------------------------------------------------------

@contextmanager
def only_one():
    """Two of these windows would write into the same file."""
    PART.parent.mkdir(parents=True, exist_ok=True)
    with open(PART.with_name("open.lock"), "w") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise ToolError("This is already open in another window") from None
        yield


def missing(wanted):
    """[(what, GB, the function that fetches it)]"""
    if APP.exists():
        wake()
    there, out = models(), []
    if there is None:
        out.append(("Ollama, the program that runs the models. It takes 3.8 GB once installed", OLLAMA[1] / 1e9, lambda: (install(), wake())))
    elif not APP.exists():
        print("Ollama already answers, but it is not installed in this Windows account. It belongs to another account or program, and SOVA will use that one.\n")
    if MODEL not in (there or []):
        out.append((f"{MODEL}, understands requests", 2.5, lambda: pull(MODEL)))
    if "--speech" in wanted and not speech(False):
        out.append(("Parakeet by NVIDIA (CC-BY-4.0), understands speech", 0.7, lambda: speech(True)))
    if "--pictures" in wanted and EYES not in (there or []):
        out.append((f"{EYES}, looks at pictures", 3.3, lambda: pull(EYES)))
    return out


def work(wanted):
    parts = missing(wanted)
    if parts:
        print("SOVA still needs these downloads:\n")
        for what, size, _ in parts:
            print(f"  {size:4.1f} GB  {what}")
        total, free = sum(size for _, size, _ in parts), shutil.disk_usage(Path.home()).free / 1e9
        print(f"\n  {total:4.1f} GB in all. Free on this disk: {free:.0f} GB.\n")
        if free < (needed := total + (UNPACKED if models() is None else 0)):
            print(f"That is probably too little: about {needed:.0f} GB are needed on the way. It is better to make room first.\n")
        if input("Type yes to download them now: ").strip().casefold() != "yes":
            raise ToolError("Nothing was downloaded")
        for what, _, fetch in parts:
            print(f"\n{what}")
            fetch()
    print("\nSOVA is ready. Open it from its icon.")


def main(wanted):
    try:
        with only_one():
            work(wanted)
        failed = 0
    except (ToolError, OSError) as e:  # anything else would close the window before it can be read
        print(f"\n{e}. To go on later, open \"Finish setting up SOVA\" in the Start menu.")
        failed = 1
    input("\nPress Enter to close this window. ")
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
