"""Record yourself reading the 30 commands: python -m evals.record_voice
Enter starts, Enter ends. Recordings stay in evals/voice (on this computer only). Run it again to continue.
It uses SOVA's own microphone code. Start with the word second or third for the other 30 sentences (evals/voice_2, evals/voice_3). Add part of a microphone's name to use another one than Windows does."""
import msvcrt
import sys
import time
import wave
from pathlib import Path

import numpy as np

from sova.voice import RATE, Microphone

HERE = Path(__file__).parent


def record(mic):
    """The sound until the next key, or None for Esc. The bar shows that the voice arrives."""
    mic.start()
    while not msvcrt.kbhit():
        print(f"\r        RECORDING, press Enter when you have finished  {'#' * int(min(1, mic.level) ** 0.5 * 25):25}", end="", flush=True)
        time.sleep(0.05)
    key, sound = msvcrt.getch(), mic.stop()
    print("\r" + " " * 90 + "\r", end="")
    return None if key == b"\x1b" else sound


def main():
    args = sys.argv[1:]
    part = {"second": "_2", "third": "_3"}.get(args[0] if args else "", "")
    folder, text = "voice" + part, f"voice_commands{part}.txt"
    args = args[bool(part):]
    lines = [x for x in (HERE / text).read_text(encoding="utf-8").splitlines() if x]
    (HERE / folder).mkdir(exist_ok=True)
    mic = Microphone(" ".join(args))
    mic.prepare()
    print("Microphone:", mic.device)
    print("For each line: press Enter, read it, press Enter. Backspace redoes the last one. Esc quits.\n")
    file = lambda n: HERE / f"{folder}/{n + 1:02}.wav"
    n = 0
    while n < len(lines):
        if file(n).exists():
            n += 1
            continue
        print(f"{n + 1:2}/{len(lines)}   {lines[n]}", flush=True)
        key = msvcrt.getch()
        if key == b"\x1b":
            return print("Stopped. Run it again to continue.")
        if key == b"\x08" and n:
            n -= 1
            file(n).unlink(missing_ok=True)
            continue
        if key != b"\r":
            continue
        sound = record(mic)
        if sound is None:
            return print("Stopped. Run it again to continue.")
        peak = np.abs(sound).max(initial=0)
        if len(sound) < RATE * 0.5 or peak < 0.03:
            print(f"        Not saved: {len(sound) / RATE:.1f} seconds, loudness {peak:.3f} (needs 0.030). Please read it again.")
            continue
        with wave.open(str(file(n)), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
            w.writeframes((sound * 32767).astype(np.int16).tobytes())
        n += 1
    print("\nAll 30 are recorded, thank you. You can close this window.")


if __name__ == "__main__":
    sys.exit(main())
