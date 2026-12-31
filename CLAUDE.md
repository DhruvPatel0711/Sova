# SOVA: how to work here

Local-first Windows assistant: speak or type, a small local model proposes, Python checks, the user clicks. Portfolio project, so every design choice must be explainable in an interview.

This file holds only what a session gets wrong without it. Read before you change behaviour:

- `docs/ROADMAP.md`: section 4 has the rules for every milestone, section 5 the milestones and their targets.
- `docs/DECISIONS.md`: what is settled, by number. Change one only with a dated entry that gives the reason.
- `docs/OPERATIONS.md`: the general functions, what they cannot do yet, and the test requests. Read it before you touch how a request is understood.

## Understanding requests: nothing hard coded

The user's rule: requests are endless, so the model decides what the user meant, by choosing general functions with open inputs.

- A request fails? Fix it with a more general function, a clearer form or a better prompt. A word list, pattern or `if` for that wording is the wrong fix, also when it raises the score.
- Python may check words only here:
  - safety checks before a change to files (unsure means ask the user)
  - "stop", "undo", and spotting passwords, codes and card numbers
  - counting sizes and dates, such as "2 GB" or "last week"
- Any other word rule needs the user's yes first. Older ones still in the code are to be removed, not copied.
- When you report a fix, say whether it added, kept or removed a word rule, and where.
- A hook finds new word rules after each edit and refuses the commit. An allowed one gets `# words: safety`, `# words: command` or `# words: count` beside it. The mark is for these three only, never a way past the hook. The hook misses word lists built in several steps, so read your diff too.

## Evidence

- Before you say what SOVA does, read the code or run it, and name the file or the command. Otherwise write "not checked".
- Give scores as right of total, with the request set, the model and the commit. Say when two scores used different requests.
- Fresh requests are written before the run and scored once. After that they are for tuning. None may appear in the code or the prompt.
- Pretend files, typed requests and fakes prove only themselves. Say what was not tried with real files, speech or the real window.
- A missed target stays missed: report it and leave the target alone.

## Process

1. **Plan** a milestone or any change to several modules with `planning-with-files`. The user approves the plan once, before the first edit.
2. **Unclear design?** Use `grill-me` with the user, riskiest question first. Settle it with a small experiment in `experiments/`.
3. **Build** in small steps. New logic gets its test first (`superpowers:test-driven-development`).
4. **Bug or failed test?** Find the cause before you edit (`superpowers:systematic-debugging`).
5. **Before a commit:** the `verify` skill passes, and `code-review` has read a larger change. Report each check as PASS or FAIL with its output.
6. **At the end of a milestone:** run its targets from the roadmap, then update ROADMAP, DECISIONS and README.

One skill per job. A small fix needs only its test.

## Interface

- Use the `ui-rules` skill for every change to layout, style, motion or hover, together with `DESIGN.md`.
- New component: show real candidates in the showcase first, and the user picks. Then build it into the app.
- Check it in the real window, in light and dark. Keep `showcase/` in step with the app.

## Limits

- One milestone per session. Stop at its end and report against its targets.
- Every change to files, apps or pages waits for the user's click on a card. In Auto mode (decision 39) only deleting, overwriting, sending, and file changes from a request with pasted text do. Full control (decision 45) asks for no approval, and only press and hold in the SOVA window turns it on, for one run. It still asks which file, app or box is meant. The model, a voice or a document can never approve.
- Documents stay on this computer. Requests, recordings, spoken replies and pictures go online only after the user agreed to the privacy page, and each only to the company the user chose for it (decision 45). A new kind of data that leaves needs a line on that page and a higher `PAGE` in `sova/config.py`. Tests and experiments send made-up text only, through the gate in `sova/online.py`.
- Ask the user before any download, new package or push.
- Tests and experiments use temporary folders, never the user's own files.
