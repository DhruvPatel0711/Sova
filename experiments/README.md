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
