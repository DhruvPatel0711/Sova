"""The 20 questions of pictures.py, the whole way: the local models, the whole assistant and made-up pictures in a throwaway folder.
python -m evals.run_pictures OUT.json [QUESTIONS]   (another module with PAGES, for tuning)
The screen is a stand-in, the speech goes to memory, and no online model is asked."""
import importlib
import json
import queue
import re
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from sova import speech
from sova.app import aloud
from sova.assistant import Assistant
from sova.planner import EYES, Planner
from sova.safety import Folders
from sova.store import Store
from sova.tools import Session

from .helpers import remove, temp_folder


class Card(threading.Thread):
    """The most graphics memory in use, by every program, looked at twice a second."""

    def __init__(self):
        super().__init__(daemon=True)
        self.most, self.go = 0, True
        self.start()

    def run(self):
        while self.go:
            self.most = max(self.most, int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=0x08000000).stdout or 0))
            time.sleep(0.5)


class Memory:
    """The real Windows voice, writing to memory."""

    def __init__(self, done):
        import comtypes.client
        self.voice, self.done = speech.windows_voice(), done
        self.memory = comtypes.client.CreateObject("SAPI.SpMemoryStream", dynamic=True)
        self.voice.AudioOutputStream = self.memory

    def Speak(self, text, flags):
        self.voice.Speak(text, flags & ~speech.ASYNC)
        self.done.put(len(bytes(self.memory.GetData())))


def draw(pages, css, folder):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        for name, (_, html, _) in pages.items():
            page.set_content(css + html)
            page.screenshot(path=folder / f"{name}.png")
        browser.close()


def main(out, module="evals.pictures"):
    questions = importlib.import_module(module)
    work = Path(temp_folder())
    pictures, screens = work / "Pictures", work / "screens"
    pictures.mkdir(), screens.mkdir()
    draw(questions.PAGES, questions.CSS, screens)
    for name, (where, _, _) in questions.PAGES.items():
        if where == "file":
            (screens / f"{name}.png").rename(pictures / f"{name}.png")
    views, planner, spoken = queue.Queue(), Planner([]), queue.Queue()
    now = {}
    assistant = Assistant(lambda: Session(Folders([pictures], [work / "home"]), Store(work / "log.db")), planner, views.put, screen=lambda: Image.open(screens / f"{now['name']}.png"))
    speaker, card, rows, eyes = speech.Speaker(lambda: Memory(spoken)), Card(), [], {}
    speaker.say("Ready"), spoken.get(timeout=30)
    assistant.start()
    try:
        for name, (where, _, asked) in questions.PAGES.items():
            now["name"] = name
            for kind, request, right, wrong in asked:
                begin = time.perf_counter()
                assistant.say(request)
                while not ((view := views.get(timeout=300)) and (view.get("gone") or view.get("ask"))):
                    pass
                seconds = time.perf_counter() - begin
                ask = view.get("ask", {})
                looked = str(ask.get("title", "")).startswith("From your screen" if where == "screen" else f"From {name}")
                reply = ask.get("quote", "") if looked else ""
                begin = time.perf_counter()
                speaker.say(aloud(view)), spoken.get(timeout=30)
                voice = time.perf_counter() - begin
                ok = looked and bool(re.search(right, reply, re.I)) and not (wrong and re.search(wrong, reply, re.I))
                rows.append({"page": name, "where": where, "kind": kind, "request": request, "ok": ok, "tool": assistant._did.get("tool"), "reply": reply or json.dumps(ask)[:300], "seconds": round(seconds, 1),
                             "parts": {k: round(v, 1) for k, v in assistant._times.items() if v is not None}, "voice": round(voice, 3)})
                for m in planner._ask("GET", "/api/ps", timeout=5)["models"]:
                    if m["name"] == EYES:
                        eyes = {"all": m["size"] // 2**20, "on_card": m["size_vram"] // 2**20}
                print("OK  " if ok else "MISS", kind, where, "|", request, "|", rows[-1]["reply"], "|", rows[-1]["parts"], flush=True)
    finally:
        assistant.quit(), assistant.wait(), speaker.close()
        card.go = False
        remove(work)
    kinds = {k: f"{sum(r['ok'] for r in rows if r['kind'] == k)} of {sum(r['kind'] == k for r in rows)}" for k in dict.fromkeys(r["kind"] for r in rows)}
    result = {"model": EYES, "right": f"{sum(r['ok'] for r in rows)} of {len(rows)}", "kinds": kinds, "median_s": statistics.median(r["seconds"] for r in rows), "slowest_s": max(r["seconds"] for r in rows),
              "voice_slowest_s": max(r["voice"] for r in rows), "model_mb": eyes, "card_peak_mb": card.most, "rows": rows}
    Path(out).write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
