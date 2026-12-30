"""One real check, about 20 seconds: SOVA's pill on the real screen, one picture of that screen, and one sentence through the speakers.
Ask the user first. The microphone stays off, no model is asked, the picture stays in memory and only numbers are printed. python -m evals.look_check"""
import queue
import time
from pathlib import Path

from PIL import ImageChops, ImageGrab

from sova import speech
from sova.app import App
from sova.config import save

from .helpers import remove, temp_folder


class Timed:
    """The real voice. It notes when Windows says that it is speaking, and when it has finished."""

    def __init__(self, told):
        self.voice, self.told = speech.windows_voice(), told

    def Speak(self, text, flags):
        self.voice.Speak(text, flags)
        for state in (2, 1) if text else (1, 1):  # speaking, done
            end = time.perf_counter() + 20
            while self.voice.Status.RunningState != state and time.perf_counter() < end:
                time.sleep(0.005)
            self.told.put(time.perf_counter() if self.voice.Status.RunningState == state else None)


def changed(a, b, box=None):
    """(share of the points that differ clearly, the box around them)"""
    a, b = (i.convert("L").crop(box) if box else i.convert("L") for i in (a, b))
    seen = ImageChops.difference(a, b).point(lambda v: 255 * (v > 24))
    return round(seen.histogram()[255] / (seen.width * seen.height), 4), seen.getbbox()


def main():
    home = Path(temp_folder())
    save(home, shortcut="ctrl+alt+shift+f9", online="off", pill="solid")
    app, told = App(home), queue.Queue()
    try:
        while (line := app.lines.get(timeout=30)) != "ready":
            print(line)
        time.sleep(1)
        without = ImageGrab.grab()
        app.view = {"line": "SOVA checks its picture of the screen", "mark": "idle"}
        app._draw(app.view)
        time.sleep(1.5)
        shown = ImageGrab.grab()
        taken = app.screen()
        time.sleep(0.3)
        after = ImageGrab.grab()
        share, box = changed(without, shown)
        print("size", taken.size, "| the pill changed", share, "of the screen, at", box)
        if box:
            print("in that place, against the screen without the pill: seen", changed(without, shown, box)[0], "| SOVA's picture", changed(without, taken, box)[0], "| the pill is back", changed(without, after, box)[0])
        app.speaker = speech.Speaker(lambda: Timed(told))
        app.speaker.say("")  # as App.reply does while SOVA works
        told.get(timeout=30), told.get(timeout=30)
        begin = time.perf_counter()
        app.speaker.say("Hello, this is SOVA. The gate closes at seven thirty five.")
        spoke, done = told.get(timeout=30), told.get(timeout=30)
        print("speaking after", spoke and round(spoke - begin, 2), "s, first reply since the start | finished", done is not None)
    finally:
        app.speaker.close()
        app.microphone.close()
        app.window.close()
        remove(home)


if __name__ == "__main__":
    main()
