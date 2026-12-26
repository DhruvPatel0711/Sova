# Performance

**Status, 2026-12-26: changes 1 to 4 approved by the user, 5 left alone. In progress on branch `perf/optimize`.**

| # | State | Next step |
|---|---|---|
| 1 | **Not kept.** Tool choice took a median of 1.41 instead of 2.42 s (198 requests). 248 of 264 tool choices were right both before and after (4 got worse, 4 better), but only 36 instead of 38 of 42 plans. Each setting gave the same answers in every repeat, so this is a real change and not chance. It would only have been kept with equal scores | The user decides. The finished change is on the branch `perf/whole-model-on-card` |
| 2 | **Kept.** Same files, sizes and dates as the old code on three real folder trees | Done. With 3000 files a spoken request now lists the names again each time (2 scans instead of 1), because that takes less than half a second. So a new file is recognised at once |
| 3 | **Kept.** Speaking right after the start still waits for the speech model, with "One moment" on screen. A missing speech model still ends SOVA with the same message | Done. The start benchmark uses a stand-in for the window, so it does not include the time the real window needs |
| 4 | **Kept.** The assistant also loads the libraries in the background, or the first document would have become up to 0.9 s slower. Reading an image and using pywinauto on one thread works in both orders | Done. Measured in turns with the version before it, because the processor was slowed down for some minutes: `sova log` 1.683 to 0.646 s, the assistant's code 2.202 to 1.108 s, first typed request 1.897 to 1.208 s |

Computer: i7-12650H, RTX 3050 Laptop with 4 GB, Windows 11, balanced power plan. "Before" version: commit `8caf198`.

## Baseline

Command: `.venv\Scripts\python scripts\bench\bench.py NAME`. One warm-up, then 5 measured runs, on made-up files in a temporary folder. Raw numbers are in `scripts/bench/baseline/`. The runner waits while the computer is more than 25% busy.

| Operation | NAME | Baseline median | Spread | Current | Change |
|---|---|---|---|---|---|
| Find a file among 600, typed | `files` | 0.252 s | 0.231 to 0.268 | 0.084 s | -67% |
| the same, folder named | `files` | 0.351 s | 0.341 to 0.358 | 0.177 s | -50% |
| the same, spoken | `files` | 0.499 s | 0.484 to 0.588 | 0.160 s | -68% |
| Find a file among 3000, typed | `files` | 1.061 s | 0.715 to 1.160 | 0.219 s | -79% |
| the same, folder named | `files` | 1.498 s | 1.348 to 1.703 | 0.678 s | -55% |
| the same, spoken | `files` | 1.071 s | 0.795 to 1.148 | 0.509 s | -52% |
| List names at the start, 600 files | `files` | 0.236 s | 0.232 to 0.238 | 0.083 s | -65% |
| List names at the start, 3000 files | `files` | 1.109 s | 1.059 to 1.242 | 0.285 s | -74% |
| Choose a tool, model loaded | `model` | 2.356 s | 2.340 to 2.437 | | |
| Load the model (3 runs, no warm-up) | `model` | 9.796 s | 9.736 to 11.345 | | |
| Plan several steps, after warm | `plan` | 2.869 s | 2.799 to 2.914 | | |
| Plan several steps, after another plan | `plan` | 2.895 s | 2.851 to 2.912 | | |
| `sova log` | `startup` | 1.624 s | 1.502 to 1.717 | | |
| Load the SOVA window's code | `startup` | 0.276 s | 0.256 to 0.309 | | |
| Load the assistant's code | `startup` | 2.194 s | 1.981 to 2.372 | | |
| Load the speech model | `startup` | 3.975 s | 3.847 to 4.053 | | |
| Sort 30 invoices, whole task | `sort` | 4.351 s | 1.773 to 5.739 | | |
| Start to the first typed request answered (added before change 3) | `start.py` | 5.317 s | 5.085 to 5.374 | 1.888 s | -64% |
| Start to the first spoken request answered | `start.py` | 5.366 s | 5.264 to 5.521 | 4.986 s | -7% |

- The file times leave out the model. The folder really allowed on this computer holds 560 files. The README allows "a few thousand".
- `sort` was run twice, because the first set was just as uneven (median 2.474 s, 1.596 to 5.402). The second set is kept. The unevenness is real: see bottleneck 5. Its median says little, so compare the fastest runs too.
- "Cold" here means a new process or an unloaded model. The Windows file cache was always warm.
- The whole test suite took 245 s in one run (660 passed), while a folder listing was also reading the disk. It is information, not a baseline.

## Bottlenecks

Sorted by what a user gains over a day: 1 and 2 count on every request, 3 and 4 once per start.

| # | Bottleneck | Evidence | Share of what the user waits for | Proposed fix | Expected | Risk |
|---|---|---|---|---|---|---|
| 1 | The language model runs partly on the processor while the graphics card has room | `ollama ps`: 28% CPU / 72% GPU, with 2317 of 4096 MiB in use. 29 tokens/s now, 51 tokens/s when all of it is on the card. Now, changed, now again: 2.13, 1.29, 2.15 s for a tool and 2.95, 1.71, 3.20 s for a plan | About 90% of a typed request with 560 files, about 70% with 3000 | Ask Ollama for all layers on the card (`num_gpu` in `OPTIONS`, `sova/planner.py:22`), and go back to today's setting when that does not work | About 40% off the model's part: 0.9 s off a tool choice, 1.2 s off a plan | **Medium.** Uses 506 MiB more of the card. If a game or another model holds it, loading can fail, or Windows can move the model to slow shared memory, so "it loaded" is not enough of a check. Whatever is chosen must hold for every call, because changing it loads the model again (about 10 s). Answers were the same for 7 requests, which is too few: the accuracy sets in `evals/` must score the same before and after |
| 2 | Every file in a folder search is resolved and checked on its own | `Folders.check` (`sova/safety.py:61`) called from `search_files` (`sova/tools.py:107`): 1.94 of 2.20 s under the profiler. Walking the same 3000 files and reading their sizes takes 0.015 s | About 10% of a typed request with 560 files, about 30% with 3000. All of the wait for the list of names at the start | Check each folder in full once. For a plain file in it, check only the name. Links still get the full check | A sketch took 0.10 instead of 0.95 s for 3000 files. That is about 0.2 s off a request with 560 files and 0.9 s with 3000 | **Medium: this is the safety door.** The sketch is not ready to use. It would skip a whole folder that holds a protected folder, where today its other files are found, and it leaves out links that pass the check. Tests come first for both, and for file links and protected folders reached through a search |
| 3 | SOVA cannot be used until the speech model is loaded | `App.run` (`sova/app.py`) builds `Recognizer` before it starts the assistant or reads the "ready" line | 2.9 s (2.84 to 2.94) once SOVA's code is loaded. The benchmark row of 4.0 s also holds starting Python and imports | Load it on a second thread while the rest starts. Speaking waits for it, typing does not | Typing possible up to 2.9 s sooner. Speaking gains less | **Medium.** Threads, and a new state: the shortcut is held before speech is ready. A changed order of loading can bring back the clash between `sounddevice` and `pywinauto` over Windows' COM mode. No benchmark shows this gain yet: one from the start to the first accepted request must be added and recorded before the change |
| 4 | All document libraries are loaded at every start | `-X importtime`: `sova.documents` is 0.96 of 2.04 s for `sova.app` and 1.19 of 1.33 s for `sova.cli`. Timed alone: 0.88 s for the assistant and 1.09 s for `sova log` | 40% of loading the assistant's code, 67% of `sova log` | Load openpyxl, pdfplumber, python-docx, python-pptx and winocr when first used, in `sova/documents.py` and `sova/tools.py` | About 0.9 s off each start and 1.1 s off a command that reads no document | **Medium.** The first document read takes up to 0.9 s longer. The order of loading changes, with the same COM clash to watch for. The kill tests depend on timing and may need care |
| 5 | Each log line is its own write to the disk | `Store.log` (`sova/store.py:234`): 104 calls. A line takes about 8 ms, so about 0.8 s of a quick 1.6 s run. Now and then a write waits 0.8 to 1.8 s, which explains the uneven `sort` times | About half of a quick sort run, 74% of the profiled one | SQLite's write-ahead log with full syncing: 2.8 instead of 7.3 ms a line | About 0.5 s off sorting 30 files, about 0.02 s off a small request. Not shown to remove the long waits | **High for the gain.** Deleted words could stay in the `-wal` file, which would break the promise that deleting really erases. **Recommendation: leave it** |

## Looked at and not proposed

- **Switching between the tool prompt and the plan prompt.** Expected to be slow, but reading the prompt takes about 0.1 s.
- **Shorter model answers.** The sentence in `because` and the empty fields cost tokens, but removing them changes how the model decides. Worth a look only if 1 is not enough.
- **No schema for the answer.** Only 5% more tokens a second, and it would remove the guarantee of a valid format.
- **Fewer safety steps:** the fingerprints around a move, `secure_delete`, the "started" line in the log. They are promises, not waste.
- **Page builds and page size.** A build takes 0.5 s, and the pages load from the disk.
- **Slow tests.** Three items take 69 of 245 s. Two start many SOVA processes and gain from 4. The third deletes 300 entries one by one on purpose.

## Checks before any change

| Check | Result |
|---|---|
| Tests, one after another | 660 passed |
| Tests, in four parts at the same time | 658 passed. Two timed kills in `tests/test_resume.py` failed with "the task was not saved". They pass when that file runs alone, so run it alone |
| `tsc --noEmit` in `showcase/app` | 3 errors that already existed: `compare.tsx:39`, `placeholders-and-vanish-input.tsx:18`, `AnimatedList.tsx:575` |
| Page builds | Both work. The results differ from the committed `page.html` and `desk.html`, which were left alone |
| Lint, Python type check, CI | None configured |
