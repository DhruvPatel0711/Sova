# Performance

**Status, 2026-12-26: steps 1 to 4 done. Waiting for approval. No code under `sova/` has been changed.**

Computer: i7-12650H, RTX 3050 Laptop with 4 GB, Windows 11, balanced power plan. "Before" version: commit `8caf198`.

## Baseline

Command: `.venv\Scripts\python scripts\bench\bench.py NAME`. One warm-up, then 5 measured runs, on made-up files in a temporary folder. Raw numbers are in `scripts/bench/baseline/`. The runner waits while the computer is more than 25% busy.

| Operation | NAME | Baseline median | Spread | Current | Change |
|---|---|---|---|---|---|
| Find a file among 600, typed | `files` | 0.252 s | 0.231 to 0.268 | | |
| the same, folder named | `files` | 0.351 s | 0.341 to 0.358 | | |
| the same, spoken | `files` | 0.499 s | 0.484 to 0.588 | | |
| Find a file among 3000, typed | `files` | 1.061 s | 0.715 to 1.160 | | |
| the same, folder named | `files` | 1.498 s | 1.348 to 1.703 | | |
| the same, spoken | `files` | 1.071 s | 0.795 to 1.148 | | |
| List names at the start, 600 files | `files` | 0.236 s | 0.232 to 0.238 | | |
| List names at the start, 3000 files | `files` | 1.109 s | 1.059 to 1.242 | | |
| Choose a tool, model loaded | `model` | 2.356 s | 2.340 to 2.437 | | |
| Load the model (3 runs, no warm-up) | `model` | 9.796 s | 9.736 to 11.345 | | |
| Plan several steps, after warm | `plan` | 2.869 s | 2.799 to 2.914 | | |
| Plan several steps, after another plan | `plan` | 2.895 s | 2.851 to 2.912 | | |
| `sova log` | `startup` | 1.624 s | 1.502 to 1.717 | | |
| Load the SOVA window's code | `startup` | 0.276 s | 0.256 to 0.309 | | |
| Load the assistant's code | `startup` | 2.194 s | 1.981 to 2.372 | | |
| Load the speech model | `startup` | 3.975 s | 3.847 to 4.053 | | |
| Sort 30 invoices, whole task | `sort` | 4.351 s | 1.773 to 5.739 | | |

- The file times leave out the model. The folder really allowed on this computer holds 560 files. The README allows "a few thousand".
- `sort` was run twice, because the first set was just as uneven (median 2.474 s, 1.596 to 5.402). The second set is kept. The unevenness is real: see bottleneck 5. Its median says little, so compare the fastest runs too.
- "Cold" here means a new process or an unloaded model. The Windows file cache was always warm.
- The whole test suite took 245 s in one run (660 passed), while a folder listing was also reading the disk. It is information, not a baseline.

## Bottlenecks

Sorted by what a user gains over a day, because 1 and 2 happen on every request and 3 once per start.

| # | Bottleneck | Evidence | Share of total time | Proposed fix | Expected | Risk |
|---|---|---|---|---|---|---|
| 1 | The language model runs partly on the processor while the graphics card has room | `ollama ps`: 28% CPU / 72% GPU, with 2317 of 4096 MiB in use. 29 tokens/s now, 51 tokens/s when all of it is on the card. Now, changed, now again: 2.13, 1.29, 2.15 s for a tool and 2.95, 1.71, 3.20 s for a plan | Writing the answer is about 90% of a tool choice | Ask Ollama for all layers on the card (`num_gpu` in `OPTIONS`, `sova/planner.py:22`), and fall back to today's setting if that does not load | About 40% off every request that uses the model | **Medium.** Uses 506 MiB more of the card (2823 of 4096). If a game or another model holds the card, loading can fail or be slow, so the fallback needs a test. Answers were the same for 7 requests, which is too few: the accuracy sets in `evals/` must score the same before and after |
| 2 | Every file in a folder search is resolved and checked on its own | `Folders.check` (`sova/safety.py:61`) called from `search_files` (`sova/tools.py:107`): 1.94 of 2.20 s under the profiler. Walking the same 3000 files and reading their sizes takes 0.015 s | About 90% of a search | Check each folder in full once. For a plain file in it, check only the name. Links still get the full check | 0.95 s to about 0.06 s for 3000 files, measured with a sketch that found the same files | **Medium: this is the safety door.** Tests exist for folder links and unusual names. Tests for file links and protected folders reached through a search must be written first |
| 3 | SOVA cannot be used until the speech model is loaded | `App.run` (`sova/app.py`) builds `Recognizer` before it starts the assistant or reads the "ready" line | 4.0 s of about 6.4 s (added up from the parts, not measured as a whole) | Load it on a second thread while the rest starts. Speaking waits for it, typing does not | Typing possible up to 4 s sooner. Speaking gains less | **Medium.** Threads, and a new state: the shortcut is held before speech is ready. If the model is missing, the message must stay the same |
| 4 | All document libraries are loaded at every start | `-X importtime`: `sova.documents` is 0.96 of 2.04 s for `sova.app` and 1.19 of 1.33 s for `sova.cli` | 47% and 89% of loading the code | Load openpyxl, pdfplumber, python-docx, python-pptx and winocr when first used | About 1 s off each start and each `sova` command | **Low.** The first document read takes up to 1 s longer. It also starts the processes of the kill tests sooner, and those tests depend on timing |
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
