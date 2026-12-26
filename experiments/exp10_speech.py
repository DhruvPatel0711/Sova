"""Speech to text on the CPU: speed and word accuracy. Never downloads a model.
usage: exp10_speech.py CLIPS_DIR MODEL [MODEL ...]     MODEL is a folder or a cached faster-whisper name such as base
Clips are 01.wav, 02.wav ... in the order of evals/voice_commands.txt. `make CLIPS_DIR` speaks them with a Windows voice."""
import json, re, subprocess, sys, time, wave
from pathlib import Path
SAY = (Path(__file__).parents[1] / "evals/voice_commands.txt").read_text(encoding="utf-8").split("\n")[:30]

def words(t):
    t = t.lower().replace("first of december", "1st of december").replace(" one ", " 1 ")
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[.\-](?=\w)", " ", t)).split()

def errors(a, b):  # word edit distance
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]

def make(folder):
    folder.mkdir(parents=True, exist_ok=True)
    script = "Add-Type -AssemblyName System.Speech; $f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,16,1); $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $i=0; foreach($l in Get-Content -Encoding UTF8 '%s'){ $i++; if($l){ $s.SelectVoice(@('Microsoft David Desktop','Microsoft Zira Desktop')[$i%%2]); $s.SetOutputToWaveFile(('%s\\{0:00}.wav' -f $i),$f); $s.Speak($l) } }; $s.Dispose()"
    subprocess.run(["powershell", "-NoProfile", "-Command", script % (Path(__file__).parents[1] / "evals/voice_commands.txt", folder.resolve())], check=True)

if sys.argv[1] == "make":
    make(Path(sys.argv[2])); sys.exit()
from faster_whisper import WhisperModel
import numpy as np
out = []
for name in sys.argv[2:]:
    t = time.perf_counter(); m = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True); load = time.perf_counter() - t
    rows = []
    for i, want in enumerate(SAY, 1):
        f = Path(sys.argv[1]) / f"{i:02}.wav"
        if not f.exists(): continue
        with wave.open(str(f)) as w: a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        t = time.perf_counter()
        got = "".join(s.text for s in m.transcribe(a, language="en", beam_size=1, condition_on_previous_text=False, without_timestamps=True)[0]).strip()
        rows.append(dict(want=want, got=got, audio_s=round(len(a) / 16000, 1), seconds=round(time.perf_counter() - t, 2), wrong=errors(words(want), words(got)), words=len(words(want))))
    s = sorted(r["seconds"] for r in rows)
    out.append(dict(model=Path(name).name, load_s=round(load, 1), clips=len(rows), median_s=s[len(s) // 2], slowest_s=s[-1], word_error_pct=round(100 * sum(r["wrong"] for r in rows) / sum(r["words"] for r in rows), 1), exact=sum(r["wrong"] == 0 for r in rows), rows=rows))
print(json.dumps(out, indent=1))
