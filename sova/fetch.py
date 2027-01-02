"""`python -m sova.fetch [--requests] [--speech] [--pictures]`: what the installer does not pack, in a plain text window. It shows every size and asks before it fetches anything.
None of it is needed by somebody who uses online models with a key of their own. Without a choice it asks for each part.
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


PROGRAM = f"Ollama, the program that runs the models. It takes {UNPACKED} GB once installed"
PARTS = {"--requests": "Understand requests (2.5 GB)", "--speech": "Understand speech (0.7 GB)", "--pictures": "Answer questions about pictures and the screen (3.3 GB)"}
KEY = "To understand requests, SOVA needs the model on this computer, or a key of your own for an online model: add it in the SOVA window, under Keys."


def choose():
    print(f"What should run on this computer? Everything here is a choice. {KEY}\nRequests and pictures also need Ollama (2.1 GB), if it is not here yet.\n")
    return [part for part, what in PARTS.items() if yes(f"{what}. Type yes, or press Enter to leave it out: ")]


def yes(question):
    return input(question).strip().casefold() == "yes"


def missing(wanted):
    """[(what, GB, the function that fetches it)]"""
    there, out = [], []
    if "--requests" in wanted or "--pictures" in wanted:  # speech does not need Ollama
        if APP.exists():
            wake()
        there = models()
        if there is None:
            out.append((PROGRAM, OLLAMA[1] / 1e9, lambda: (install(), wake())))
        elif not APP.exists():
            print("Ollama already answers, but it is not installed in this Windows account. It belongs to another account or program, and SOVA will use that one.\n")
    if "--requests" in wanted and MODEL not in (there or []):
        out.append((f"{MODEL}, understands requests", 2.5, lambda: pull(MODEL)))
    if "--speech" in wanted and not speech(False):
        out.append(("Parakeet by NVIDIA (CC-BY-4.0), understands speech", 0.7, lambda: speech(True)))
    if "--pictures" in wanted and EYES not in (there or []):
        out.append((f"{EYES}, looks at pictures", 3.3, lambda: pull(EYES)))
    return out


def work(wanted):
    wanted = wanted or choose()
    if not wanted:
        print(f"\nNothing was chosen, so nothing was downloaded. {KEY}")
        return
    parts = missing(wanted)
    if parts:
        print("SOVA still needs these downloads:\n")
        for what, size, _ in parts:
            print(f"  {size:4.1f} GB  {what}")
        total, free = sum(size for _, size, _ in parts), shutil.disk_usage(Path.home()).free / 1e9
        print(f"\n  {total:4.1f} GB in all. Free on this disk: {free:.0f} GB.\n")
        if free < (needed := total + (UNPACKED if parts[0][0] == PROGRAM else 0)):
            print(f"That is probably too little: about {needed:.0f} GB are needed on the way. It is better to make room first.\n")
        if not yes("Type yes to download them now: "):
            raise ToolError("Nothing was downloaded")
        for what, _, fetch in parts:
            print(f"\n{what}")
            fetch()
    print("\nWhat you chose is here. Open SOVA from its icon." + ("" if "--requests" in wanted else f" {KEY}"))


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
