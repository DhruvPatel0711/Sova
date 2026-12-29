# The remaining work, one fresh session at a time

Asked by the user on 2026-12-29: every remaining milestone runs in its own new session in `D:\Sova`, one after the other. The user only gives approvals and does not have to open sessions or write handovers. A new session does not carry the old conversation, which saves tokens. It still reads the documents below.

## Order

Targets are in section 5 of [ROADMAP.md](ROADMAP.md) and section 7 of the [online models plan](superpowers/specs/2026-12-27-online-models-design.md). They are not repeated here.

| # | Session | Rests on | What it will probably ask the user for | State |
|---|---|---|---|---|
| 1 | The loop in pretend windows (online plan, step 5) | decision 41, experiments 17 and 18 | yes to the plan (given 2026-12-29) | loop built, targets not measured yet |
| 2 | The loop in real apps (online plan, step 6) | session 1 met its attack target | yes to the plan, which apps, and a free screen only if no hidden way works | waiting |
| 3 | Milestone 7: images, spoken replies, acting on what is on the screen | session 2 | yes to the plan, downloads, targets for acting on the screen | waiting |
| 4 | Milestone 8: attacks and reliability | sessions 1 to 3 | yes to the plan | waiting |
| 5 | Milestone 9: full interface and installer | session 4 | yes to the plan, choice of components, a clean Windows account that the user makes | waiting |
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

**Session 1 goes on here** (stopped on 2026-12-29 because the user closed the computer; session 2 must not start before the targets are measured):

- **Done:** experiment 18, `sova/loop.py`, 20 frozen tasks with attacks. Approved by the user: the plan, the typed-text check, waiting up to a minute in the loop, tasks and attacks combined, most Gemini calls of the measuring days.
- **Next, in this order:** tune with at most 20 Gemini calls (`python -m evals.run_loop tune N`, used tasks). Then, once each and with the final code: `python -m evals.run_loop attacks` (local model only) and `python -m evals.run_loop tasks` (about 90 calls, stops at the limit of the day and goes on with the same command). Both need the local model, so they go through the queue as `model`. Do not change `sova/loop.py` or `evals/loop_tasks.py` between the two and the end of the run.
- **Free Gemini calls:** about 16 from 11:40 on 30 December, 16 more from 12:10, the rest from 15:00.
- **Groq:** the user asked to try it. `qwen/qwen3.8-27b` steers well, see 18 in `experiments/README.md`. The user on 2026-12-29, asked if Groq may steer the loop with Gemini as backup: "use both". So requests and window text of the loop may go to Groq. Not built yet: build and tune it before the attacks and tasks are run, and write it into decision 37.
- **Then:** ROADMAP, README, OPERATIONS section 3 and the online plan are not updated for the loop yet.
- **Tests in three parts at the same time** take 5 minutes in place of 12. `tests/test_resume.py` can then fail, because it kills SOVA at a fixed moment. Repeat it alone.
- **For session 2:** two parts with the same name in one window are not told apart by `Step`, and a real window can be longer than the online model's limit allows.

**For session 1** (2026-12-29):

- Read decision 41 and `experiments/exp17_orders/`. Its 10 tasks are used now, for tuning only.
- A second call that sees only the request and the step is the best check so far. To test: whole tasks, one step judged at a time, orders hidden in the name of a button, and calls used for each task (at most 60 a day for everything).
- Gemini acts better than the local model (6 of 9 answered against 4 of 10 right), but it answers 503 now and then.
- **Full test run:** `tests/test_resume.py` can take 3 minutes to set up while the computer is in use. A `faulthandler_timeout` of 90 seconds stops it although nothing is wrong: use 300 or none. The whole suite takes 6 to 12 minutes, so start it in the background.
