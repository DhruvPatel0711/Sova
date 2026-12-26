"""Score the recordings end to end: speech to text, then tool choice. usage: python -m evals.run_voice voice|voice_2|voice_3 [LANGUAGE_MODEL]
Without LANGUAGE_MODEL only the speech part runs. The names on disk are played by speech_names.py: the right ones between others."""
import json, sys, time, wave
from datetime import date
from pathlib import Path
import numpy as np
from sova.assistant import is_stop, mend
from sova.planner import Planner
from sova.safety import ToolError
from sova.voice import Recognizer
from . import requests as R
from .helpers import errors, loaded, words
from .speech_names import MIX, MIX_2, MIX_3

folder, model = Path(__file__).parent / sys.argv[1], (sys.argv[2:] or [None])[0]
LINES, EXPECT, NAMES = {"voice": ("voice_commands.txt", R.VOICE, MIX), "voice_2": ("voice_commands_2.txt", R.VOICE_2, MIX_2), "voice_3": ("voice_commands_3.txt", R.VOICE_3, MIX_3)}[folder.name]
say = [x for x in (Path(__file__).parent / LINES).read_text(encoding="utf-8").splitlines() if x]
r, p, rows = Recognizer(), Planner(R.FOLDERS, model, date.fromisoformat(R.TODAY)) if model else None, []
if p: p.warm()
for i, (want, (tools, need)) in enumerate(zip(say, EXPECT), 1):
    path = folder / f"{i:02}.wav"
    if not path.exists(): continue
    with wave.open(str(path)) as w: audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    t = time.perf_counter(); got = mend(r.text(audio), R.FOLDERS + NAMES, R.FOLDERS); heard = time.perf_counter() - t
    row = dict(n=i, want=want, got=got, audio_s=round(len(audio) / 16000, 1), heard_s=round(heard, 2), wrong=errors(words(want), words(got)), words=len(words(want)))
    if p or tools == ["stop"]:
        t = time.perf_counter()
        try: tool, args = ("stop", {}) if is_stop(got, spoken=True) else (lambda c: (c.tool, c.args))(p.choose([{"role": "user", "content": got}])) if p else ("not run", {})
        except ToolError as e: tool, args = "invalid", {"error": str(e)}
        row |= dict(tool=tool, args=args, choice_s=round(time.perf_counter() - t, 2), right=tool in tools and (tool in ("stop", "ask_user", "cannot_do") or R.fits(args, need)))
    rows.append(row)
mid = lambda k, some=None: (lambda s: s[len(s) // 2] if s else None)(sorted(x[k] for x in rows if k in x and x.get("tool") != "stop"))
print(json.dumps(dict(model=model, clips=len(rows), word_error_pct=round(100 * sum(x["wrong"] for x in rows) / sum(x["words"] for x in rows), 1), median_heard_s=mid("heard_s"), slowest_heard_s=max(x["heard_s"] for x in rows),
      right=sum(x.get("right", False) for x in rows), median_choice_s=mid("choice_s"), loaded_after=loaded(), rows=rows), indent=1))
