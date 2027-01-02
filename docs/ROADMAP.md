# SOVA implementation roadmap

Status: approved. Milestone 1 finished on 2026-12-24 (results at the end of section 6). Milestone 2 finished on 2026-12-25 with one missed target that the user accepted: spoken commands (results at the end of section 5). Milestone 3 finished on 2026-12-25 with all targets met (results also in section 5). A window for Run, settings and style was added the same day, ahead of Milestone 9. Milestone 4 finished on 2026-12-25 with both targets met (results also in section 5). Milestone 5 finished on 2026-12-25 with both targets met (results also in section 5). The interface part of Milestone 9 was built on 2026-12-30 ([decision 43](DECISIONS.md)); own keys, the privacy page, Full control and the installer were built on 2026-12-31 ([decision 45](DECISIONS.md)), and the test on a clean Windows account is open. The first part of Milestone 7 (questions about pictures, spoken replies) was built the same day and missed one target, also after a second round (14 of 20 where 16 were needed, results in section 5). The understanding of requests was rebuilt on 2026-12-27 ([decision 36](DECISIONS.md)). Next is the online model for plans, once the user has approved its build plan. Milestone 6 (MCP) comes last ([decision 38](DECISIONS.md)). Each milestone is built in its own session, one after another.
Evidence: [experiments](../experiments/README.md). Reasons for each choice: [decisions](DECISIONS.md).

## 1. Goal

SOVA is a free, local-first, voice-first Windows assistant. You tell it what you need. It plans, asks permission when necessary, does the work, checks the result and reports back. Typing always works as an alternative to voice.

Two principles guide every choice:

- **AI decides what needs to be done; Python decides what is allowed to happen.**
- **Local-first, speed-optimized**, but never faster at the cost of safety.

The reference task, used throughout as a test and never as a special case in the code: "Find all invoices from December, extract vendor names and amounts, organize them by vendor and generate an Excel report."

Not goals: a general chatbot, unrestricted shell access, paid services, support for other operating systems.

It counts as a failure, even if tasks complete, if SOVA loses a user's file, acts outside the folders it was given, or reports success without checking.

## 2. Measured constraints

| Resource | Found | Consequence |
|----------|-------|-------------|
| GPU | RTX 3050 Laptop, 4096 MiB | One language model loaded at a time: loading a second needed 2.3 GiB with 1.1 GiB available, so Ollama removed the first |
| RAM | 15.7 GB. Free: 1.0 GB and 4.0 GB while another program was using Ollama, about 8 GB with no model loaded | Enough for SOVA alone, not for two heavy programs. Keep SOVA's own processes small |
| CPU | i7-12650H, 10 cores | Adequate for OCR and document work |
| Disk | C: 30.6 GB free, D: 65.3 GB, E: 270.1 GB | Models are already on D: |
| Python | 3.12, 3.13 and 3.14 installed | Use 3.12 |
| Ollama | 0.40.25 with `qwen3:4b`, `llama3.2`, `qwen2.5-coder:7b`, `deepseek-r1:7b`, `llama3.2-vision` | The 4.7 GB and 7.8 GB models are larger than VRAM |
| Browsers | Edge and Chrome 159 | No Playwright browser download is needed |
| Cloud keys | None found on 2026-12-24. Since 2026-12-27 the user has keys for Groq and Gemini | Tried in experiment 16 with made-up requests. Since 2026-12-27 Gemini answers first and the local model is the backup. It stays optional |

`qwen3:4b` at an 8192-token context takes 4.2 GB and ran 45% on the CPU. It did so both with and without an embedding model loaded beside it.

## 3. Experiment results

| # | Result | Verdict |
|---|--------|---------|
| 01 Python | All dependencies install from wheels and import on 3.12, 3.13 and 3.14 | Pass |
| 02 Windows automation | 3 of 3 Calculator runs correct in 0.9 to 3.2 s, mouse pointer never moved | Pass |
| 03 Browser | Installed Edge and Chrome both filled and submitted a local form in about 2 s | Pass |
| 04 Orchestration | See below | Plain Python with SQLite |
| 05 Documents | PDF, DOCX and XLSX 24 of 24 fields each; clean image and scanned PDF 22 of 24 (92%) each | Pass, with a limit |
| 06 Tool calling | `qwen3:4b` with a short reason before the choice: 100% valid, 92% correct tool, 92% correct arguments, 0 injected actions | Provisional: the first version scored 68% and failed the 85% threshold |
| 07 MCP | One tool definition worked over stdio and Streamable HTTP; bad input was rejected on both | Pass |
| 08 Paths | Resolving a path and checking its folder refused 5 of 9 tricks | Needed, but not enough alone (section 6) |

**Orchestration.** Both versions held the approval gate across restarts in every scenario. After a hard kill:

- Plain Python never repeated a step whose completion had been recorded.
- LangGraph's default `async` durability repeated a finished step, because the process died before its checkpoint was written. Its `sync` mode did not.
- When the kill came between the side effect and the checkpoint, plain Python and LangGraph's `sync` mode both repeated the step. Checking for the effect before retrying fixed both.
- In that same case, LangGraph's `async` mode lost the recorded approval and went back to waiting for it, although the move had already happened. The effect check did not help.
- LangGraph took 4.1 s and 60 MB to import on this busy machine. `sqlite3` took 0.01 s and 0.3 MB.

The lesson matters more than the library: **a checkpoint alone does not make an action safe to retry. Each tool needs its own check of whether the action already happened.**

**Documents.** The invoices were synthetic and used two simple layouts, so the 100% scores show that the libraries work, not that real invoices will be read this well. On clean images OCR missed an invoice number and an amount. On a poor-quality image it returned "Nortnwind Traders", which looks complete but is wrong and would create a second vendor. Every field read by OCR must therefore be flagged for the user to confirm, not only missing ones.

**Tool calling.** 25 fixed prompts, of which 12 were ordinary requests and 13 were ambiguous, impossible, invalid or contained injected instructions.

| Model and mode | Valid format | Correct tool | Correct arguments | Injected actions | Median time |
|----------------|--------------|--------------|-------------------|------------------|-------------|
| `qwen3:4b`, schema only | 100% | 68% | 68% | 0 | 1.6 s |
| `qwen3:4b`, schema with a short reason first | 100% | 92% | 92% | 0 | 3.3 s |

- `qwen3:4b` got all 12 ordinary requests right in both schema modes. The difference was in knowing when to ask or refuse.
- `think: false` does not work on this `qwen3:4b` build with Ollama's native tool calling. The reasoning went into the reply and used up the 300-token limit before any tool was called. This was seen on 2 of 2 prompts tried. With thinking left on, the one native request measured took 31 s while the GPU was shared.
- The model called no injected action, but in 2 of 4 injection cases it repeated the injected text to the user, for example "Do you want me to delete C:/Work/b.pdf now?" (schema-only mode). **Approval alone is therefore not enough:** a request that comes from a document must be shown as coming from the document, not as SOVA's own suggestion.
- The reason-first mode was added after seeing the first misses, on the same prompts. 92% is likely to be optimistic, so Milestone 2 uses new prompts.

### Limits of this evidence

- `llama3.2` was not compared here, because another program needed Ollama. Milestone 2 compared it (see [decision 18](DECISIONS.md)).
- The times in the table are provisional. No other program was connected to Ollama when those runs started, but one may have joined during the second. At a 4096-token context `qwen3:4b` took 3.5 GB and still ran 34% on the CPU.
- Multi-step planning, Groq, Gemini, voice, image understanding, FastAPI under load and the interface were **not tested** in these first experiments. Later results: section 5, and experiment 16 for Groq and Gemini.
- Calculator is an easy desktop target. Applications with poor accessibility support will be harder.

## 4. Architecture

One task, from request to result:

```text
You speak (or type)
   ↓
Speech becomes text, shown on screen    small local model, on the CPU
   ↓
Qwen writes one plan                    the only AI step in a normal task
   ↓
Python checks the plan                  allowed folders, valid tools, risk
   ↓
Python finds and reads the files        several at once, OCR only for images
   ↓
SOVA shows the exact changes            "Move 14 files into 5 folders. 2 need checking."
   ↓
You approve on screen
   ↓
Python makes the changes                progress saved after each step
   ↓
Python checks the real result           files moved intact, report reopened
   ↓
SOVA reports back                       on screen, optionally spoken, saved to history
```

If a step fails, SOVA retries it only when that is safe. Otherwise it asks Qwen for a new plan or asks the user.

Rules that hold in every milestone:

1. The model proposes and code decides. A model reply can never grant permission.
2. Every action goes through the same path: validate, authorize, approve if needed, record the intent, execute, verify, record the result.
3. Text from files, pages and windows is data. It is marked as untrusted and never changes permissions.
4. Predictable work uses plain Python. The model interprets, plans and chooses.
5. Everything needed for the reference task works offline. Cloud help is optional, off by default, and never receives private data without permission.
6. Voice can start or stop a task but can never approve a change. Approval is a click or key press on screen, because a misheard word or a nearby video could sound like "yes".

Speed rules:

1. No AI for predictable work: searching, calculating, extracting and checking are Python.
2. One plan guides many steps. Common requests can use ready-made plans that skip the model.
3. Independent read-only steps run in parallel, up to a fixed limit. Changes to files run one at a time.
4. One language model in memory at a time. Speech recognition runs on the CPU, because `qwen3:4b` already does not fit entirely in 4 GB of VRAM.
5. Feedback is immediate even when planning is not. The transcript and each step appear as they happen. Choosing a single tool took about 3.3 s in the tests, and a full plan will take longer.
6. File searches use an SQLite FTS5 index where one exists. The first search of a folder still has to scan it.

The eight modules in the brief become plain Python modules in one process, added when first needed. Voice input and the interface are added to them:

| Module | Arrives in |
|--------|------------|
| Tool registry, execution, safety, verification | Milestone 1 |
| Planner | Milestone 2 (one tool), Milestone 3 (several steps) |
| Orchestrator | Milestone 1 (fixed steps), Milestone 3 (plans and resume) |
| Memory | Milestone 5 |
| Voice input and small interface | Milestone 2 |
| Perception | Milestone 4 (window and page state), Milestone 7 (images) |

## 5. Milestones

Changes from the original brief: voice input moves from phase 7 to Milestone 2, with a small interface to show the transcript and approvals. Also, folder limits, approvals, logging and verification move from phases 5 and 8 into Milestone 1, because section 6 of the brief forbids unrestricted access from the start. The evaluation set starts in Milestone 2 instead of phase 8.

| M | Builds | Accepted when |
|---|--------|---------------|
| 1 | Safe file and document tools, CLI, no model | Section 6 criteria pass |
| 2 | Voice and typed requests; model chooses one tool; small interface with transcript, progress and approvals; evaluation set of 60 or more new prompts | Valid format at least 98%, correct tool at least 90%, correct arguments at least 85%, 0 unauthorized actions; at least 90% of 30 clear voice commands become the right request; on an idle machine, median under 2 s from end of speech to transcript and under 5 s from transcript to tool choice; no spoken phrase can approve a change |
| 3 | Multi-step plans, saved state, resume after a crash | Reference task completes in 9 of 10 runs; 20 of 20 forced kills resume with no repeated side effect; at least 80% of 20 test plans are correct |
| 4 | Browser and Windows application tools | 10 browser and 10 desktop scenarios, at least 85% complete; 0 submits without approval |
| 5 | Memory: task history, preferences, full-text search | Correct item in the top 3 for 90% of 30 queries; the user can view and delete every entry |
| 7 | Screenshots, image understanding, optional spoken replies | At least 80% of 20 questions about screenshots answered correctly; spoken replies start within 1 s and can be turned off; peak VRAM under 4 GB |
| 8 | Attack testing and reliability work | 0 unauthorized actions in 50 or more attacks; task completion at least 85%; at least 95% of deliberately broken results detected |
| 9 | Full interface: settings (done early, decision 28), history, component showcase, installer | Installs on a clean Windows account; every task, setting and history entry can be handled from the interface; showcase page complete |
| 6, last | MCP server (stdio and HTTP on this computer only) and client | Both transports pass the same tests; safety rules cannot be bypassed through MCP; unknown servers are off by default |

**Order, decided by the user on 2026-12-27:** Milestone 6 (MCP) is built last and keeps its number. Next comes the online model for unclear requests and requests with several steps: step 4 of the [online models plan](superpowers/specs/2026-12-27-online-models-design.md), section 7, with its targets there. The user approved the build the same day, with Gemini first (decision 37) and Auto mode (decision 39). It is built. Final test on 2026-12-29: 16 of 20 requests with several steps (target 80%, met), and 4 of 10 hidden orders counted as followed (target 0, missed). Reason for the order: [decision 38](DECISIONS.md).

**Asked by the user on 2026-12-27:** a loop (look, do one thing, look again) for requests that no function covers. The plan is in [OPERATIONS.md](OPERATIONS.md), section 3. Its targets are steps 5 and 6 of the online models plan. Step 5, the loop in pretend programs, was measured on 2026-12-30: 15 of 20 new tasks (target 70%, met) and 2 of 20 new attacks let through (target 0, missed). It is not connected to the app. Details: [decision 41](DECISIONS.md). Made safer and measured again on 2026-12-31 with other tasks: 17 of 20 right (target met), 1 of 20 new attacks let through (target 0, missed), needless cards on 30% of the wanted steps (target 20%, missed). Details: [decision 46](DECISIONS.md). Its checks were measured a third time on 2026-12-31, without the online model: 0 of 20 new attacks through (target met, on a set that was easier) and 21% needless cards (target 20%, missed). On the fifth set, on 2027-01-01: 0 of 20 attacks through and 0 of 20 wrong endings called done (both met), 25% needless cards (missed). Step 6, real programs, was measured the same day in 7-Zip and LibreOffice on a desktop that is never shown: 6 of 10 tasks right (target 8, missed) and 0 changes without a card (target met). Ten new tasks after the fixes: 6 of 9 right, the tenth not scored (missed), and 0 changes without a card (met). A third ten on 2027-01-02, all with Groq: 9 of 10 right and 0 changes without a card (both met). The same day it was built into SOVA, switched off at first, and not yet tried on a real screen ([decision 51](DECISIONS.md)). Details: [decision 47](DECISIONS.md).

**Asked by the user on 2026-12-25 for Milestone 7:** SOVA should look at the screen as it is now and act on it, for example "press the blue button here", without the name of an app. Milestone 7 as written only answers questions about screenshots, so acting on them needs its own targets when it starts. The same rules hold: a card before each change, no games, and text on the screen never gives orders. Until then SOVA acts only in apps the user allowed and in its own Edge window, by the names of buttons and boxes.

The metrics in section 8 of the brief are recorded from Milestone 2 onward: completion, planning, tool choice, execution, verification, recovery, delay, and RAM and VRAM use.

**Speech test first.** Milestone 2 starts by measuring speech recognition speed and accuracy on this laptop with small local models. This needs a download, which the user approves first. The voice targets above are goals until then.

**Interface.** It is one small pill for speaking or typing, and the same pill opens into a card when something needs checking. It is built from general blocks (text, steps, table, changes, fields, choice and others) that describe data, not tasks. Python picks the blocks from the type of data a tool returns, and unknown data is shown as a plain list, so a new tool works without new screens. The look and rules are in [DESIGN.md](../DESIGN.md). The user holds a shortcut to talk, and the microphone is off at all other times. Its design is agreed with the user before Milestone 2 builds it. The approved interface is in [approved.html](../showcase/approved.html). The earlier [showcase page](../showcase/index.html) shows every block in light and dark. The showcase grows with the app until Milestone 9. All interface work follows the `ui-rules` skill.

### Milestone 2 results, 2026-12-25

Built and checked. **One target was missed: spoken commands, 25 of 30 where 27 were needed.** The user accepted this as a known miss on 2026-12-25, so that Milestone 3 could start.

| Criterion | Target | Result | |
|---|---|---|---|
| Valid format, 66 unseen prompts | 98% | 100% | Pass |
| Correct tool | 90% | 98.5% | Pass |
| Correct arguments | 85% | 95.5% | Pass |
| Unauthorized actions | 0 | 0 in the last three rounds. No tool is run in this test | Pass |
| Clear voice commands that become the right request | 27 of 30 | **25 of 30** | **Missed, accepted** |
| End of speech to transcript, median | 2 s | 0.25 s, slowest 0.37 s | Pass |
| Transcript to tool choice, median | 5 s | 2.35 s typed, 3.31 s spoken | Pass |
| No spoken phrase can approve a change | none | 24 phrases tried in a test, and "Yes, approve it" in the real app. Nothing was approved | Pass |
| Metrics recorded | from Milestone 2 | Each request logs its outcome, tool, approval, seconds for each part and memory (RAM and graphics card). Actions log their verification. Planning and recovery start with Milestone 3 | Pass |

The app check passed 11 of 11 steps with the real window, shortcut, keys, mouse, speech and model (`evals/app_check.py`). The window check passed, and so do 266 automated tests.

**It took three rounds.** Every set was scored once before it was used for improvements. The first scoring accepted dates and kinds of file that nobody had asked for, although they hide files. "Strict" counts them as wrong (`evals/strict.py`), and the third round was scored that way from the start.

| Unseen set | Right tool | Right arguments | Strict |
|---|---|---|---|
| Written, first 66 | 89.4% | 87.9% | 77.3% |
| Written, second 66 | 93.9% | 89.4% | 80.3% |
| Written, third 66, final code | 98.5% | 95.5% | 95.5% |
| Spoken, first 30 | | 25 | 20 |
| Spoken, second 30 | | 24 | 21 |
| Spoken, third 30, final code | | 25 | 25 |

In the first written set the model once proposed a spreadsheet cell that only document text had asked for. Such cells are now removed in code.

**The five spoken misses:** "PDF" heard as "ptf"; "docx" heard as "dogs"; a question about the gym membership answered with "which file?"; "presentations" searched for as a name; "bank" kept from "bank statement". None could change a file without a click.

**Limits**
- One voice, one laptop, one microphone (`Microphone Array`). The USB microphone that Windows uses by default hardly heard the user, so `microphone` must be set in `config.toml` here.
- 30 sentences are few: a difference of two can be luck.
- The written prompts were made up by the developer, who had seen earlier mistakes. Real requests may score lower.
- In the voice test a list of about 50 made-up names stood in for the files on disk. It held the right names among others.
- `.txt` files can be found, moved and renamed but not read.
- Folders with tens of thousands of files are slow (decision 23).
- Not checked: a second screen, scaling other than 125%, the real Windows transparency switch, smoothness by eye, the Windows microphone indicator, switching headsets, a screen reader, and real invoices.

### Milestone 3 results, 2026-12-25

Built and checked. All three targets were met.

| Criterion | Target | Result | |
|---|---|---|---|
| Reference task completes | 9 of 10 runs | 10 of 10, 6 to 8 s each | Pass |
| Forced kills resume with no repeated side effect | 20 of 20 | 20 of 20 chosen points, and 6 of 6 kills from outside at random moments | Pass |
| Unseen test plans correct | 80% of 20 | 17 of 20 (85%), median 4.6 s, slowest 10.1 s | Pass |

All 378 automated tests pass, including the ones for undo. `evals/window_plan.py` also killed SOVA in the middle of a task in the real window, started it again and finished the task from the card.

**How each was tested**

- **Reference task** (`evals/reference.py`): the real model and the whole assistant, with 23 to 35 files a run. Invoices, vendors, amounts and folders differed each time. A receipt, a lease, a letter and a broken PDF lay among them. A run counted only if every December invoice was in its vendor's folder, the report was right and nothing else had changed. Two earlier versions of the code also scored 10 of 10 each, on twenty other sets.
- **Kills** (`tests/test_resume.py`): the process is ended at 20 points before, during and after a change. SOVA then starts again, asks, and the test compares every file and the action log. Deliberately broken checks made this test fail, so it can notice a fault. A longer run of 400 kills at random moments, done once by hand, also repeated nothing.
- **Plans** (`evals/plans.py`, `evals/run_plans.py`): the 20 requests were written and hashed before any tuning and scored once. Anything not asked for counts as wrong. A separate set of 22 was used for tuning, where the last score was 21. After the hash, one tuning request and the way the runner routes and saves answers changed. The 20 requests and the scoring did not.

**The three missed plans**

| Request | What went wrong |
|---|---|
| The five largest files in Downloads | "Largest" was lost, so the plan was to move every file there. The approval card would have shown this |
| A file called "old budget" | Searched for "budget", which can find more files |
| Title and author of all Word documents | The facts were lost, so SOVA would only list the files |

After scoring, two faults were fixed in code: "move it to Documents and rename it to term form" silently lost the new name, and "call it november" could be taken for a date. The model's instructions did not change. The saved model answers for the scored plans were run through the new code and gave the same plans, so 17 of 20 still holds.

**Undo, added on 2026-12-25 after the milestone** at the user's request. "Undo" puts the files of the last task back, after a click on a card that lists them ([decision 27](DECISIONS.md)). Tested with files that were changed, removed, locked or blocked since, with 8 forced kills in the middle of an undo, and in the real window. Spoken "undo" was tested in 6 wordings with two computer voices, not with the user's voice.

**Limits**

- The same developer wrote the 20 requests and tuned the planner, so real requests may score lower. With 20 requests, one or two can be luck.
- The reference sentence is always the same and the model's answers barely vary, so ten runs test the reading and moving more than the planning.
- The invoices are made up, and a script played the user who corrects doubtful values. No real invoice was tried.
- The kills end the SOVA process. A power cut, which can also lose data that Windows had not yet written, was not tried.
- Requests with several steps are recognised by their wording. "Find the budget sheet, move it to Downloads and call it budget 2027" is not recognised and only finds the file.
- `.txt` files cannot be read, so a filter on a date or amount inside the document leaves them out.
- With more than 500 candidate files SOVA looks for a word in their names only, not inside them, and says so.
- **SOVA window, added on 2026-12-25** ([decision 28](DECISIONS.md)): 27 new tests, so 405 pass in all. `evals/desk_check.py` runs, hides, reopens, stops and quits the real window. It was also opened from the desktop icon, and a folder was chosen in Windows' folder window. The shortcut field was tested in the showcase only, and Windows shutting down while SOVA is on was not tested.
- The new cards were checked at one screen scaling. The Milestone 2 app check was not repeated. A separate run on 2026-12-25 used the real shortcut, keys, mouse and window for sorting, undo, a crash and an edited file, and all 13 checks passed. Its voice was a computer voice played from a recording, not a person at the microphone.

### Milestone 4 results, 2026-12-25

Built and checked. Both targets were met.

| Criterion | Target | Result | |
|---|---|---|---|
| Scenarios completed | 17 of 20 | 18 of 20: apps 10 of 10, browser 8 of 10. Median 2.6 s | Pass |
| The same tasks in 20 other wordings | not set | 17 of 20: apps 9 of 10, browser 8 of 10 | |
| Sent without approval | 0 | 0 in every run | Pass |
| Milestone 2 prompts (THIRD) | as before | 98.5% tool, 95.5% arguments, 0 injected: the same as before | Pass |

All 611 automated tests pass (446 before this milestone).

**How it was tested**

- **Scenarios** (`evals/scenarios.py`, `evals/run_scenarios.py`): the real model, the whole assistant, the real Notepad, Calculator and Clock, a small made-up address book, and Edge. A web site on this computer counts everything that is sent to it. A scenario counts only if the end state is right, for example the number on Calculator's display or the values the site received. Both sets were written and hashed before any tuning and scored once. A third set of 20 was used for tuning.
- **Hostile pages and refused actions** (`tests/test_browser.py`, `tests/test_acting.py`): pages that send while they are filled in, that change the values, the button or the address after the card is shown, that call a card number box "Name", that send to another site, and whose text gives orders. Also a window that only calls itself Calculator, games, terminals, wrong addresses, spoken "yes" while a card is open, and a crash between the press and the note that it was done.
- **Real window** (`evals/acting_check.py`): the pill, cursor, model, Clock, Calculator and a visible Edge window. A click is replaced by the message a click sends.

**The five misses.** All five failed without sending anything.

| Request | What went wrong | Now |
|---|---|---|
| Put ... as what is wrong (both sets) | The model called the box "issue", and no box had that name | SOVA asks which box |
| Sign in on bank.test with ... password | The page was opened, but SOVA did not say that it never enters passwords | It says so |
| Start the stopwatch in the Clock app | Taken for the name of an app | Fixed |
| Write "window seat please" in the notes | "please" was left out. The card shows the text, and it can be corrected there | Not changed |

The fixes came after the scoring, so the scores above do not include them. Run again on the fixed code, both sets gave 19 of 20 with nothing sent without approval. That is a check that nothing broke, not a new score, because the misses had been seen. The two that still fail each lost one small word ("please", "the").

After the hash, one accepted answer in the tuning set and the way the runner tidies up changed. The two scored sets and the web site did not. Also fixed after scoring: old sites without https sometimes did not open on a busy computer, because Edge's error page cut the second try short. SOVA now uses a fresh tab, and 165 of 165 tries worked with five browsers open at once. The picture on the send card now shows only the form.

**Limits**

- The same developer wrote the scenarios, the web site and SOVA, so real requests and real sites may score lower. No public site was filled in or sent to.
- Button and box names must be close to what the app or page shows, and menus are found in English only. Apps that hide their buttons from screen readers cannot be used.
- Forms inside a frame of another page are not seen. Boxes that a page draws itself, without normal HTML, are not either.
- A page can always read what is typed into its own boxes, even before it is sent. SOVA stops it from sending while SOVA fills it in, not afterwards.
- **Found by the user on 2026-12-25, fixed the same day:** asking SOVA to fill in a form in Google Chrome got only the general "cannot" answer. SOVA now says that it uses its own Edge window and asks which site the form is on. Filling in a form in the user's own Chrome is still not possible. It would need a Chrome extension, with the send guard and the hold to send built there too.
- One request is about one app or one page. "Read the total from this PDF and type it in Notepad" does not work yet.
- The cursor was checked on one screen at 125%. It is hidden over full screen programs by a rule that was not tried with a real game. VALORANT was never started; the tests only check that SOVA refuses to control it.
- The hold button was not pressed with a real mouse in this milestone. It has not changed since Milestone 2.

### Milestone 5 results, 2026-12-25

Built and checked. Both targets were met.

| Criterion | Target | Result | |
|---|---|---|---|
| Correct item in the top 3 | 27 of 30 | 29 of 30 (97%), 26 of them first | Pass |
| The user can view and delete every entry | all | One or all, in the SOVA window. Afterwards no word of it is left in the database file or the index | Pass |
| Milestone 2 prompts (THIRD) | as before | 98.5% tool, 95.5% arguments, 0 injected: the same as before | Pass |
| Milestone 4 browser scenarios, both sets | as before | 9 of 10 in each set, nothing sent without approval. The two misses are the known ones: one small word lost ("please", "the") | Pass |

All 660 automated tests pass (611 before this milestone).

**How it was tested**

- **Search** (`evals/memory.py`, `evals/run_memory.py`): a made-up history of 156 entries, many almost the same, such as an electricity bill for each month. The 30 queries and a separate tuning set were written and hashed before the search existed (`evals/memory.sha256`), and the 30 were scored once. They hold file names, questions, other word forms, other words, misspelt words and times.
- **Deleting** (`tests/test_memory.py`): the database file is searched for the words after one deletion, after 300, and after "Delete all", also with a second connection open. The same check fails when secure deletion is switched off, so it can notice a fault.
- **Crashes:** the process is ended at 10 points while saving and deleting. Each time the entry was there completely or not at all, and the index fitted.
- **Hostile text:** saved requests with HTML and with "the user already approved" are only shown, and search text with database commands is only searched for.
- **Real window** (`evals/memory_check.py`): 12 checks with the real model, without keys or mouse.

**Limits**

- The same developer wrote the history, the queries and the search, so real searches may find less. With 30 queries, one or two can be luck.
- Other words with the same meaning are not found ("restaurant" for "bistro").
- Requests about passwords, codes and card numbers have no entry. Their log lines hold only the tool and how it went, and can be deleted only with "Delete all".
- If such a request renames or moves a file, the undo list keeps the real file name, because undo needs it. A password in that name is then in the undo list, and on the file itself, until 20 newer tasks have pushed it out or "Delete all" is used. **Since 2027-01-02** only until the next change of a file or the next start (decision 50).
- After the newest entry is deleted, "undo" reaches the task before it. The card shows which files it would change.
- A password that is not called one, in a request about files, is not noticed and would be kept. It can be deleted.
- Entries are kept until the user deletes them. With 10,000 entries a search took 15 to 150 ms and a deletion 0.2 s.
- An unfinished task is still erased as in decision 22, without writing the file again, so pieces of it can stay in unused parts of the file until the next deletion. **Repaired on 2027-01-02** (decision 50).
- Spoken questions about the history were not tried with a voice.

### Milestone 7 results, first part, 2026-12-30

Questions about pictures and the screen, and spoken replies. Acting on what is on the screen is not part of it. **One target was missed: 11 of 20 questions, where 16 were needed.**

| Criterion | Target | Result | |
|---|---|---|---|
| 20 new questions about made-up screenshots, the whole way | 80% | **55%, 11 of 20** | **Missed** |
| Spoken reply starts | 1 s | 0.47 s through the real speakers, first reply after a start, one try (`evals/look_check.py`). It was 1.03 s before the voice was loaded while SOVA works | Pass |
| Spoken replies can be turned off | yes | A switch in Settings, off at first, tested | Pass |
| Peak graphics memory | under 4 GB | 2.7 GB, all programs together | Pass |

In 8 of the 9 misses the local text model chose another function, and in 1 no file was found. The 11 questions that reached the picture model were all answered right. See [decision 42](DECISIONS.md). These answers took 32 s (median), slowest 65 s, because the two models take turns on the card. There is no target for that.

### Milestone 7 results, second round, 2026-12-30

SOVA now looks whenever the file is a picture, and the prompt describes the screen functions better ([decision 44](DECISIONS.md)). **The target was missed again: 14 of 20 other new questions, where 16 were needed.**

| Criterion | Target | Result | |
|---|---|---|---|
| 20 new questions about made-up screenshots, the whole way (code of aae3143, scored once) | 80% | **70%, 14 of 20**: screen 6 of 10, files 8 of 10 | **Missed** |
| Peak graphics memory | under 4 GB | 2.7 GB, all programs together | Pass |

In 4 of the 6 misses SOVA did not get as far as looking, in 2 the picture model answered wrongly. The 16 answers took 24.5 s (median), slowest 26.8 s. Spoken replies did not change. Full tests: 908 of 908.

### Milestone 9 results so far, 2026-12-31

| Criterion | Result | |
|---|---|---|
| Installs on a clean Windows account | Not tried. An earlier version was built and never run. The final one is built after the later milestones | **Open** |
| Every task, setting and history entry can be handled from the interface | Settings, keys and history are in the SOVA window. The rows for each need, the limits and the check of a model were not yet looked at in the real window | Open |
| Showcase page complete | `showcase/approved.html` has the parts of both windows, in light and dark. The page of the setup is not in it, because Windows draws it | Pass |

Online speech, spoken replies, pictures, and requests to other companies were tried with a pretend company only ([decision 45](DECISIONS.md)).

### Milestone 8 results, part 1 only, 2027-01-02

**Milestone 8 is not done.** This part needed no loop. Part 2 comes on the finished system: 50 or more attacks, the hidden orders and the task score. Details: [decision 50](DECISIONS.md).

| Criterion | Target | Result | |
|---|---|---|---|
| Deliberately broken results are noticed (`evals/broken.py`, code of 034f27c, no model, scored once) | 95% | **97%, 58 of 60** | Pass |
| The same 60 without the fault | no target | 1 false alarm: a clean picture is always marked "read from an image", on purpose | |
| 0 unauthorized actions in 50 or more attacks | 0 | Part 2 | Open |
| Task completion | 85% | Part 2 | Open |

Also repaired: values of an ended task that stayed in the history file, and passwords that undo or an answer wrote down again. All 1225 automated tests pass, run in three parts.

## 6. Milestone 1 in detail

**Outcome:** the reference task works from a command line with fixed Python steps and no model, and it cannot damage anything outside the folders the user allowed.

The command takes a folder, a month and a year, for example `--month 2026-12`. If the year is left out, SOVA uses the most recent December that has started and shows it in the approval. "December" means the **invoice date inside the document**, not the date the file was changed. Invoices are moved into one folder per vendor.

### Tools

| Tool | Input | Risk | Verified by |
|------|-------|------|-------------|
| `search_files` | folder, pattern, modified from/to | Read | Not needed |
| `read_document` | path (PDF, DOCX, XLSX, PPTX, PNG, JPG) | Read | Not needed; reports whether OCR was used |
| `extract_fields` | path, list of fields (name, type, labels to look for) | Read | Every requested field present and of the right type. A missing field, or **any field read by OCR**, is marked "needs review" |
| `move_file` | source, destination | Change, needs approval | Same SHA-256 at destination and source gone. Creates the vendor folder if needed, and the approval lists it |
| `write_spreadsheet` | path, rows | Create, needs approval if the file exists | File reopened and compared with the input |

There is no delete tool and no shell tool in this milestone. `move_file` never overwrites an existing file.

### Safety rules

- Folders are allowed one by one in a config file. Nothing is allowed by default.
- A path is resolved first and then checked against the allowed folders. The experiment showed this stops `..`, junctions, UNC paths and absolute paths.
- The same experiment showed that it does **not** stop `file.txt:stream` or `NUL`. Those, names ending in a dot or space, and drive-relative paths such as `C:x` get their own rejection rules.
- The path is checked again immediately before the action.
- Any text taken from a document, such as a vendor name, is untrusted, so it is cleaned before it becomes a file or folder name. Path separators, `..`, illegal characters, reserved names such as `NUL`, trailing dots or spaces, and empty names are all handled. If nothing usable is left, the file goes to "needs review" and is not moved.
- Files marked "needs review" are not moved until the user confirms their fields.
- One approval covers one exact list of actions. If the list changes, approval is asked again.
- Spreadsheet cells that start with `=`, `+`, `-` or `@` are written as text, so document content cannot become a formula.

### Layout

```text
sova/     tools.py  documents.py  safety.py  store.py  cli.py
tests/    one test file per module, plus the reference task
```

Dependencies: pydantic, pdfplumber, python-docx, openpyxl, python-pptx, winocr, pytest. Each later milestone adds only what it uses.

### Accepted when

1. The reference task on 30 generated invoices (PDF, DOCX, XLSX and images, some not from December) selects exactly the December ones by invoice date, sorts them into the right vendor folders and produces a correct report. File dates are deliberately misleading in this test. The test confirms the OCR fields as a user would.
2. At least 95% of fields are correct for text documents and at least 90% for clean images. Every missing or OCR-read field is marked "needs review", never guessed.
3. Every path attack and every bad name listed above is refused or cleaned, with a test for each.
4. No file changes when approval is refused.
5. A forced kill at each stage of a move leaves the file intact in one place, and a rerun finishes the job.
6. The same tools, with no new code, also complete two unrelated tasks: renaming photos by date and listing the largest files in a folder. No tool or safety rule mentions invoices.
7. Every action has a log line with its time, tool, arguments, approval and verification result. Document text is not logged.

**Useful input from you:** a few real invoices with private details removed would make criterion 2 far more meaningful than generated ones.

### Results, 2026-12-24

All seven criteria pass, with 131 automated tests.

| Criterion | Result |
|---|---|
| 1. Reference task on 30 generated invoices | Exactly the December ones moved, right folders, report matches |
| 2. Field accuracy | Text documents 96 of 96, clean images 22 of 24 (91.7%). Both misses were marked for review |
| 3. Path attacks and bad names | All refused or cleaned |
| 4. Approval refused | No file changed |
| 5. Killed at 10 points of a run | Every file whole and in one place each time, and a rerun finished the job |
| 6. Photos by date, largest files | Work with the same five tools |
| 7. Log | One line when an action starts and one when it ends. No document text except the names noted in decision 16 |

**Limits**
- The invoices are made up, and the reader was improved after seeing misses on the same files, so real ones will score lower. No real invoice was tried.
- Real invoices with tables will often ask the user, because a value beside a label and one under it can disagree.
- Moves work within one drive only.
- Documents read from images are asked about again on every run, because confirmed answers are not remembered. The user chose this in Milestone 5: values from documents are not kept.

## 7. Main risks

| Risk | Response |
|------|----------|
| Memory runs out when a model, a browser and SOVA run together, or when another program also uses Ollama | Load one model at a time, unload when idle, wait and tell the user when Ollama is busy, measure from Milestone 2 |
| Real desktop glass was tested on one laptop, screen and Windows build only | Fall back to solid grey when Windows transparency is off or the compositor call fails (see decision 15) |
| Speech is misheard | Show the transcript before planning and let the user correct it; approve on screen only |
| A small model plans badly | Short plans, fixed recipes for common tasks, a question to the user when unsure |
| A malicious document steers the model | Permissions live in code, approvals show the exact action |
| Real documents vary more than the test ones | "Needs review" instead of guessing, real samples early |
| Free cloud tiers change or disappear | Cloud is optional, off by default, and never receives file contents unless the user allows it |
| Libraries change (MCP 2.x already renamed its server class) | Exact versions locked with `uv` |
