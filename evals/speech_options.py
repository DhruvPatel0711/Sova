"""Compare settings of the speech model on recorded clips: python -m evals.speech_options FOLDER MODEL OUT.json"""
import json, sys, time, wave
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel
from .helpers import errors, words
from .requests import FOLDERS
from .speech_names import MIX, OTHER

TRY = {"folders": (1, FOLDERS), "folders, beam 5": (5, FOLDERS), "names": (1, FOLDERS + MIX), "names, beam 5": (5, FOLDERS + MIX), "only other names, beam 5": (5, FOLDERS + OTHER)}

folder, model, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
say = [x for x in (Path(__file__).parent / "voice_commands.txt").read_text(encoding="utf-8").splitlines() if x]
m, result = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True), {}
clips = []
for i in range(1, 31):
    with wave.open(str(folder / f"{i:02}.wav")) as w: a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    clips.append(a * min(0.5 / np.abs(a).max(), 20))
for name, (beam, hints) in TRY.items():
    rows = []
    for a, want in zip(clips, say):
        t = time.perf_counter()
        parts, _ = m.transcribe(a, language="en" if m.model.is_multilingual else None, beam_size=beam, vad_filter=True, condition_on_previous_text=False, without_timestamps=True, hotwords=", ".join(hints))
        got = " ".join(p.text.strip() for p in parts if p.no_speech_prob < 0.8)
        rows.append(dict(want=want, got=got, wrong=errors(words(want), words(got)), s=round(time.perf_counter() - t, 2)))
    s = sorted(r["s"] for r in rows)
    result[name] = dict(word_error_pct=round(100 * sum(r["wrong"] for r in rows) / sum(len(words(x)) for x in say), 1), all_right=sum(not r["wrong"] for r in rows), median_s=s[15], slowest_s=s[-1], rows=rows)
    print(model, name, {k: v for k, v in result[name].items() if k != "rows"}, flush=True)
    Path(out).write_text(json.dumps(result, indent=1), encoding="utf-8")
