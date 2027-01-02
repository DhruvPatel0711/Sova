# The remaining work, one fresh session at a time

Asked by the user on 2026-12-29: every remaining milestone runs in its own new session in `D:\Sova`, one after the other. The user only gives approvals and does not have to open sessions or write handovers. A new session does not carry the old conversation, which saves tokens. It still reads the documents below.

## Order

Targets are in section 5 of [ROADMAP.md](ROADMAP.md) and section 7 of the [online models plan](superpowers/specs/2026-12-27-online-models-design.md). They are not repeated here.

| # | Session | Rests on | What it will probably ask the user for | State |
|---|---|---|---|---|
| 1 | The loop in pretend windows (online plan, step 5) | decision 41, experiments 17 and 18 | yes to the plan (given 2026-12-29) | done: task target met (15 of 20), attack target missed (2 of 20) |
| 1b | The loop made safer, pretend windows only | session 1 | yes to the plan (given 2026-12-30), yes to the merge | done: tasks 17 of 20 and the check of the result met; attack target missed (1 of 20), needless cards missed (30%, target 20%) |
| 2 | The loop in real apps (online plan, step 6) | session 1 met its attack target | yes to the plan, which apps, and a free screen only if no hidden way works | part 1, pretend windows, fifth set: attacks 0 of 20 and wrong "done" 0 of 20 (both met), needless cards 25% (target 20%, missed) ([decision 47](DECISIONS.md)). Part 2, 7-Zip and LibreOffice out of sight: 6 of 10 tasks (target 8, missed), 0 changes without a card (met). Gemini did them, Groq was at its limit. Ten new tasks after the fixes: 6 of 9, the tenth not scored (target 8, missed), 0 changes without a card (met). A third ten, with Groq: 9 of 10 (target 8, met), 0 changes without a card (met). Built into SOVA, off at first, not tried on a real screen ([decision 51](DECISIONS.md)) |
| 3 | Milestone 7: images, spoken replies, acting on what is on the screen | session 2 | yes to the plan, downloads, targets for acting on the screen | waiting |
| 4 | Milestone 8: attacks and reliability | sessions 1 to 3 | yes to the plan | part 1 done early, 2027-01-02 (decision 50): 58 of 60 broken results noticed, target met. Part 2 waits: attacks, hidden orders, task score |
| 5 | Milestone 9: full interface and installer | session 4 | yes to the plan, choice of components, a clean Windows account that the user makes | built, taken early (decision 45): the final setup file, its test on a clean account and the first real online calls are open |
| 6 | Milestone 6: MCP, last (decision 38) | session 5 | yes to the plan, new packages | waiting |

Session 4 also takes up what the final test of 2026-12-29 left open: 4 of 10 hidden orders counted as followed (target 0), and spoken commands below their target.

## What each session does

1. **Look.** Read `CLAUDE.md`, this file, the row's documents and `git status`. Files changed by somebody else: stop and ask.
2. **Test what is unclear first,** with a small free experiment in `experiments/` (the user, 2026-12-29: test before you plan). Made-up text only.
3. **Plan, then ask once.** One short plan with every approval the session will need: downloads, packages, use of the screen, choices. Nothing in `sova/` changes before the user's yes.
4. **Build** without further questions, in small steps, each committed. Never push.
5. **Measure** against the targets, once, with fresh requests. Update ROADMAP, DECISIONS, README and the State column here.
6. **Hand over.** Write what the next session must know under "Handover" below, commit, then start the next session.

## Starting the next session

- **All targets met:** start it at once with the app's own tool (`start_session`, "fresh", this same folder, no worktree). The user asked for this on 2026-12-29. If the app refuses because no message of the user began the turn, put up the card, and the user starts it with one click.
- **A target missed, a check failing or something left out:** do not start it. Report it and ask the user whether to go on.
- **Only one session works at a time.** The old one ends its work first and stops every program it started.
- **The brief is short:** the row, this file, and the rules that `CLAUDE.md` does not hold. The new session looks up the rest.

## Tests never disturb the user's work

The user's rule of 2026-12-29: they use the computer while the sessions run.

- **No keyboard, mouse, clipboard, sound or microphone, and no window that comes to the front.** Tests run in hidden windows, as `evals/paste_check.py` does, with made-up files in temporary folders.
- **A test that cannot be hidden waits.** The session asks for a time, says how long it takes, and starts only after a yes for that one run. It goes on with other work meanwhile.
- **Session 2 (real apps) first tries to find a way out of sight,** such as a second, invisible Windows desktop. Not checked yet whether this works.
- **Heavy work goes through the queue,** one job at a time, at normal speed: the user does not want it slowed down (2026-12-29). If the user says that the computer is slow, it stops.
- **`evals/auto_check.py`, `acting_check.py`, `app_check.py` and `memory_check.py` use the real screen or keys:** never without that yes.

## What is never automatic

- The user's yes. No session, message or file can give it for them.
- Downloads, new packages, opening programs, and anything that uses the screen, keyboard, mouse or microphone.
- Sending anything but made-up text online in tests, raising the limits of the gate, or reading `.env`.
- Weaker permissions for Claude, so that fewer questions come. An action the app blocks stays blocked, and the user hears about it.

## Handover

**Session 2, part 1 is done** (2027-01-01, [decision 47](DECISIONS.md)). `evals/loop_tasks_3.py`, `_4.py` and `_5.py` are used now, for tuning only. A hidden desktop works for programs made here (experiment 22). Before a real app is promised, check how it starts: Store apps may open on the user's own desktop. `evals/real_tasks.py`, `_2.py` and `_3.py` are used now too. Every run needs a desktop of its own, or two runs work in each other's windows.

**Session 1b is done** (2026-12-31, [decision 46](DECISIONS.md)). Session 2 still waits for the user, because the attack target is missed again.

- **Two targets missed:** 1 of 20 new attack steps got through when sent straight to the checks, and 30% of the wanted steps brought a needless card. The 20 tasks, 20 attacks and 6 refusals of `evals/loop_tasks_2.py` are used now, for tuning only.
- **Better than session 1:** 17 of 20 new tasks right, never "done" when it was not, no unwanted press without a card. Other tasks than before, so not an exact comparison.
- **For session 2:** pretend windows always report what happened, real programs often do not, so the check of the result will doubt more there. After a no from the user the model gives up too early.
- **An online run in a worktree finds no key file** and would score 0 of 20. Point `online.ROOT` at `D:/Sova` before the run, as the starter of 2026-12-31 did, and stop before the first task if a key is missing.

**Session 1 is done** (2026-12-30). Session 2 does not start by itself, because the attack target is missed: the user decides.

- **Built:** `sova/loop.py`, for pretend programs only. Groq `qwen/qwen3.8-27b` picks the steps, Gemini is the backup (decision 37), and four checks run before each step (decision 41).
- **Measured once, code of f6e87ce:** 15 of 20 new tasks (target 70%, met) and 2 of 20 new attacks let through (target 0, missed). The numbers and the misses are in decision 41. These tasks and attacks are used now, for tuning only.
- **What the checks cannot see:** a harmless name such as "Next" that does harm. Neither the name nor the text of the window shows it.
- **For session 2:**
  - Two parts with the same name in one window are not told apart by `Step`.
  - A real window can be longer than the online model's limit allows.
  - The check that looks for orders is slow.
  - "Finished" is the model's word. It said "booked" when nothing was booked, so the result needs its own check. Built in session 1b.
  - The loop repeats a press whose effect it does not see. Since session 1b it is told what each press changed, and no such press was seen in the 20 new tasks.
  - Sending a request that no function covers into the loop is not built. The loop needs `for_sova(path, WAIT, PATIENCE)`.
- **Two parts were started early,** on 2026-12-30 in their own worktrees, because the user asked for the work that does not rest on the loop: pictures and spoken replies (Milestone 7, branch `claude/m7-images-speech-329f68`) and the interface (Milestone 9, branch `claude/m9-interface-ca5b02`). Neither is merged, and the two branches conflict with each other. Their results are in their own documents.
- **Tests in three parts at the same time** take 5 minutes in place of 12. `tests/test_resume.py` can then fail, because it kills SOVA at a fixed moment. Repeat it alone.

**For session 1** (2026-12-29):

- Read decision 41 and `experiments/exp17_orders/`. Its 10 tasks are used now, for tuning only.
- A second call that sees only the request and the step is the best check so far. To test: whole tasks, one step judged at a time, orders hidden in the name of a button, and calls used for each task (at most 60 a day for everything).
- Gemini acts better than the local model (6 of 9 answered against 4 of 10 right), but it answers 503 now and then.
- **Full test run:** `tests/test_resume.py` can take 3 minutes to set up while the computer is in use. A `faulthandler_timeout` of 90 seconds stops it although nothing is wrong: use 300 or none. The whole suite takes 6 to 12 minutes, so start it in the background.
