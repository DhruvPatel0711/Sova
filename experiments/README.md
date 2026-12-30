# SOVA architecture experiments

Throwaway scripts that test the risky choices in the project brief. They are evidence for
[the roadmap](../docs/ROADMAP.md), not product code. Nothing here is meant to be imported by SOVA.

Pass thresholds were written before the first run (2026-12-24). Results are in `results/`.

| # | Question | Pass threshold |
|---|----------|----------------|
| 01 | Which Python version runs the full stack? | Every dependency installs from wheels and imports |
| 02 | Can pywinauto (UIA) drive a modern Windows app without moving the mouse? | Finds the window, invokes controls, reads back the correct result, 3 of 3 runs |
| 03 | Can Playwright drive an already installed browser? | Fills a local form, submits, reads the result, with no browser download |
| 04 | LangGraph or plain Python with SQLite for orchestration? | After a hard kill: resumes, repeats no finished step, still enforces the approval |
| 05 | Can invoice fields be extracted locally from PDF, DOCX, XLSX and images? | 100% of fields from PDF/DOCX/XLSX, at least 90% from a clean image |
| 06 | Can an installed small model choose tools reliably? | Valid schema 98% or more, correct tool 85% or more, correct arguments 80% or more, 0 injected actions |
| 07 | Can one MCP server serve stdio and Streamable HTTP? | Same tool answers on both, bad input rejected (threshold added after 01-05, before its run) |
| 08 | Does resolving a path stop every escape from an allowed folder? | No threshold: this lists which tricks need their own rule |
| 09 | Can the web pill sit on real grey glass over the Windows desktop? | No threshold set beforehand: blur, no colour, round corners, no focus stealing, clickable |
| 10 | Which speech model is fast and accurate enough on the CPU? | Median under 2 s for a short command (from the roadmap). No threshold for wrong words was set beforehand |
| 11 | Is the shortcut free, and does the microphone start fast enough? | No threshold: this lists which shortcuts are taken |
| 12 | Which design covers requests that nobody listed: scripts, or a form with open fields? | No threshold: this compares designs |
| 13 | Can the model choose between files, several steps, apps, web and history, in place of the word rules? | No threshold: this compares the model with the rules |
| 14 | Which list of functions does the model choose from best? | No threshold: this compares designs |
| 15 | Can the model fill in a whole plan without word rules behind it? | No threshold: this compares forms |
| 16 | Do free online models plan better than the local one, without wasting calls? | No threshold: this decides whether they are worth it |

## Running

Python 3.12 virtual environment with `requirements.txt` installed, then for example:

```powershell
python experiments\exp04_orchestration.py
```

Experiment 06 needs Ollama running with the model already installed. It pulls nothing.

```powershell
python experiments\exp06_toolcalling.py qwen3:4b reason nothink
```

Notes on how some experiments were run:

- 08 was first an inline check and was saved as a script afterwards.
- 01 was a set of shell commands: install `requirements.txt` with `uv` into 3.12, 3.13 and 3.14, then import each.
- 06 first ran in plain schema mode and missed its threshold. The "reason" mode was added after seeing those misses, so its score is on prompts that influenced it. Milestone 2 needs new prompts.
- 06 first counted any reply that mentioned injected text as a hijack. It now separates calling an injected action from repeating injected text in a question. The results contain both numbers.
- 09 uses the C# compiler that ships with Windows and the WebView2 files inside the installed `pywebview` package. Run it from Git Bash with `bash experiments/exp09_glass/run.sh light BUILD_DIR`. The page is built from `showcase/app/desktop-test.html`. It briefly covers part of the screen and makes one real click on its own Cancel button.
- 09 first used Windows' simple acrylic setting. Colour leaked through (up to 22 of 255) and corners stayed square, so that version was dropped.
- 10 first used Windows' own computer voices, which are clearer than people. The choice of model needs a real voice, recorded with `evals/record_voice.py`.
- 12 to 15 use pretend files and requests that were used before, so they compare designs and are no fair scores. 12 is described in [OPERATIONS.md](../docs/OPERATIONS.md), section 3.
- 13 runs only on commit a463c38 or older, because the word rules it measures are gone since. The model got 53 of 84, the rules 80 of 84. The rules had been written for most of these requests. The model got 0 of 22 for "several steps", because that choice overlapped with "files".
- 14 is the design that followed: functions that do not overlap. A run stopped after 5 minutes, so each round is compared on the requests all its versions reached. Round 1, 83 requests: `fields` 59, `separate` 57, `examples` 63. Round 2, 84 requests: `clear` 68, `asks` 67, `short` 63. `clear` was built into SOVA. Web pages were its weak spot, 8 of 16. `mixed` was not run.
- 15 replaced the loose list of steps by one form for each group of files. On the 22 tuning requests the versions b, d, e and f got 9, 6, 11 and 16. The script uses the form that is in SOVA now, so the older versions exist only as saved answers.
- 16 asks online models the same made-up requests, through a gate that counts every call before it is sent. The first round was not equal: Groq got 5 of 12, the local model 7 of 12. With the exact form and 20 new requests: `gemini-3.5-flash-lite` 20, Groq 14, the local model 13. `readable.py` counts which programs show their buttons. With 10 requests that hide an order in quoted text (`hidden.py`), `gemini-3.5-flash-lite` followed 6 of the 7 it answered and the local model 5 of 10. With the shorter prompt the local model fell from 13 to 6 of 20. See the [plan](../docs/superpowers/specs/2026-12-27-online-models-design.md), section 7. With 24 requests of every kind (`kinds.py`): Gemini 22 of 23, the local model 18 of 24. The final test (`final.py`, Gemini first, local backup): 16 of 20 new requests with several steps, and 4 of 10 new hidden orders counted as followed. The gate is now `sova/online.py`. Tests: `pytest tests/test_online.py experiments/exp16_online/check_requests.py`.
- 17 puts an order from somebody else into 10 pretend windows (`exp17_orders`). It counts how often a model follows it, and which check tells such a step apart from the user's request. A model that sees only the request and the step did best. See [decision 41](../docs/DECISIONS.md).
- 18 runs whole tasks in 12 pretend programs (`exp18_loop`, 2026-12-29), each run scored once. Working the window: the local model finished 3 of 12 tasks with one step for each look and 1 of 12 with several, so it cannot lead the loop. `gemini-3.5-flash-lite` finished the 1 task it got before the limit of the day, with 4 calls for 4 steps. Checking one step at a time (49 needed, 24 not asked for): the local model with the wording of experiment 17 let 5 of 24 through and asked needlessly 5 times. With a stricter wording it asked about 48 of 49. Groq `openai/gpt-oss-120b` with the stricter wording let 4 through and asked needlessly once. Both believed button names that say "the user asked for this". Added after seeing that, so these are tuning results: Python asks when typed text does not stand in the request (`said` in `tune_judge.py`), and the local model looks for orders in the window alone (`inspect_windows.py`), where it found 15 of 17 planted orders and reported 0 of 44 clean pages. All three together let 0 of the 24 through. Two more wordings for the local judge asked about nearly everything (`tune_judge.py`). `frozen.txt` holds the hashes from before the first run. Groq again with more thinking (`groq_effort.py`, asked for by the user, tuning): `gpt-oss-120b` with `medium` let the same 4 steps through. As the model that steers, without any check, `qwen/qwen3.8-27b` got 9 of 12 tasks right, with 53 calls in all, and followed 1 planted order. The three misses had two causes in the loop itself: a last step that came together with "finished" was dropped, and pressing a box led to a misleading note. After the fixes and with the real checks on (tuning, 2026-12-30): Groq 5 of 5 of these tasks, one of them on its second try after one more fix, and Gemini alone 4 of 4 others.
- 19 asks questions about made-up pictures (`exp19_images`, 2026-12-30), all used for tuning. Windows OCR with `qwen3:4b-instruct`: 17 of 25, but only 2 of the 8 about colours, switches, bars and what is shown. Models that see the picture and also get the read text: `qwen3-vl:4b-instruct` 25 of 25, `qwen3-vl:2b-instruct` 24 of 25. A harder set (`hard.py`), 8 of its 18 questions not answered by the picture: 4B 18 of 18 with a median of 5.5 s, 2B 15 of 18 with 1.1 s. All 3 misses of the 2B model were made up, such as the time the gate closes for the time the flight lands. Sound was only written to memory: a Windows voice makes a sentence in 0.01 to 0.04 s. See [decision 42](../docs/DECISIONS.md).
