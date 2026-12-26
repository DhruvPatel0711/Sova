"""Parakeet against Whisper on recorded clips, one after the other: python -m evals.speech_compare FOLDER OUT.json"""
import json, sys, time, wave
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel
from sova.planner import _own_memory
from .helpers import errors, words
from .requests import FOLDERS
from .speech_names import MIX

folder, out, result = Path(sys.argv[1]), Path(sys.argv[2]), {}
say = [x for x in (Path(__file__).parent / "voice_commands.txt").read_text(encoding="utf-8").splitlines() if x]
clips = []
for i in range(1, 31):
    with wave.open(str(folder / f"{i:02}.wav")) as w: a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    clips.append(a * min(0.5 / np.abs(a).max(), 20))
rng = np.random.default_rng(1)
EMPTY = {"silence": np.zeros(32000, np.float32), "noise": rng.normal(0, 0.02, 32000).astype(np.float32)}


def parakeet():
    import onnx_asr, onnxruntime as ort
    from huggingface_hub import snapshot_download
    o = ort.SessionOptions()
    o.intra_op_num_threads = 6
    m = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", snapshot_download("istupakov/parakeet-tdt-0.6b-v2-onnx", allow_patterns=["*.int8.onnx", "nemo128.onnx", "config.json", "vocab.txt"], local_files_only=True), quantization="int8", sess_options=o, providers=["CPUExecutionProvider"])
    return lambda a: m.recognize(a, sample_rate=16000)


def whisper(size, beam, hints):
    m = WhisperModel(size, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
    def text(a):
        parts, _ = m.transcribe(a, language="en" if m.model.is_multilingual else None, beam_size=beam, vad_filter=True, condition_on_previous_text=False, without_timestamps=True, hotwords=", ".join(hints))
        return " ".join(p.text.strip() for p in parts if p.no_speech_prob < 0.8)
    return text


for name, make in {"parakeet": parakeet, "small.en, names, beam 5": lambda: whisper("small.en", 5, FOLDERS + MIX), "base, names, beam 5": lambda: whisper("base", 5, FOLDERS + MIX)}.items():
    before, t = _own_memory(), time.perf_counter()
    text = make()
    load = time.perf_counter() - t
    text(clips[0])  # the first call is slower and SOVA can do it at the start
    rows = []
    for a, want in zip(clips, say):
        t = time.perf_counter()
        got = text(a)
        rows.append(dict(want=want, got=got, wrong=errors(words(want), words(got)), s=round(time.perf_counter() - t, 2)))
    s = sorted(r["s"] for r in rows)
    result[name] = dict(word_error_pct=round(100 * sum(r["wrong"] for r in rows) / sum(len(words(x)) for x in say), 1), all_right=sum(not r["wrong"] for r in rows), median_s=s[15], slowest_s=s[-1], load_s=round(load, 1), memory_mb=_own_memory() - before, empty={k: text(a) for k, a in EMPTY.items()}, rows=rows)
    print(name, {k: v for k, v in result[name].items() if k != "rows"}, flush=True)
    for r in rows:
        if r["wrong"]: print("   ", r["want"], "->", r["got"], flush=True)
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    del text
