"""Which way of using the microphone understands you? python -m evals.mic_modes
Read the sentence over and over. Every mode starts cold, the way SOVA uses it. Recordings are turned into text here and not kept."""
import json
import tempfile
import time
from pathlib import Path

import numpy as np
import sounddevice as sd

SAY = "Find all PDF files in my Documents folder"
RATE, LONG = 16000, 4.5
MODES = {"normal": (0, 0), "speech": (9, 0), "calls": (3, 0), "raw": (0, 1)}  # Windows' stream category and option


def record(device, category, option, seconds=LONG):
    parts = []
    s = sd.WasapiSettings(auto_convert=True)
    s._streaminfo.streamCategory, s._streaminfo.streamOption = category, option
    with sd.RawInputStream(RATE, 320, device, 1, "int16", extra_settings=s, callback=lambda d, *_: parts.append(np.frombuffer(d, np.int16).copy())):
        time.sleep(seconds)
    return np.concatenate(parts).astype(np.float32) / 32768 if parts else np.zeros(1, np.float32)


def main():
    api = next(a for a in sd.query_hostapis() if "WASAPI" in a["name"])
    mics = [i for i in api["devices"] if sd.query_devices(i)["max_input_channels"]]
    tries = [(sd.query_devices(i)["name"][:16], n, i, *m) for i in mics for n, m in MODES.items()]
    from sova.voice import Recognizer
    print("Loading speech recognition...", flush=True)
    recognizer = Recognizer()
    input(f'\nPress Enter, then read this again and again for {len(tries) * (LONG + 0.3):.0f} seconds, without long pauses:\n\n    "{SAY}"\n\n')
    got = []
    for k, (mic, mode, i, c, o) in enumerate(tries, 1):
        print(f"\rListening {k}/{len(tries)}   ", end="", flush=True)
        try:
            got.append((mic, mode, record(i, c, o)))
        except sd.PortAudioError as e:
            print(mic, mode, e)
        time.sleep(0.3)
    print("\nThank you, you can stop talking.\n")
    out = []
    for mic, mode, a in got:
        parts = np.array([np.sqrt(np.mean(x**2)) for x in np.array_split(a, 45)])
        boosted = a * min(30, 0.5 / max(float(np.percentile(np.abs(a), 99.8)), 1e-4))
        out.append(dict(mic=mic, mode=mode, peak=round(float(np.abs(a).max()), 4), quiet=round(float(np.percentile(parts, 10)), 5), loud=round(float(np.percentile(parts, 90)), 5), text=recognizer.text(a), boosted=recognizer.text(boosted)))
        print("{mic:17}{mode:8} peak {peak:<7} noise {quiet:<8} voice {loud:<8}\n    as it is: {text}\n    louder:   {boosted}".format(**out[-1]), flush=True)
    (Path(tempfile.gettempdir()) / "sova_mic_modes.json").write_text(json.dumps(out, indent=1))
    print("\nDone. Claude can read this.")


if __name__ == "__main__":
    main()
