# Own API keys, and a local model that is optional

Status: waiting for the user's yes. Nothing is built. Part of Milestone 9, decision 45.

The user, 2026-12-31: "user must be given an option to attach thier api keys" and "local model downoading should not be compulsory".

## What the code does today (checked at a238e4a)

| Part | Needs the local model? | Where |
|---|---|---|
| One request | No, Gemini answers first | `decide` in `sova/planner.py` |
| Several steps with files | Mostly no: Gemini fills in the steps in the same answer. **Yes when Gemini picks one function and Python sees that it takes several steps.** How often is not measured | `plan` in `sova/planner.py` |
| Pressing and typing in an app, filling in a web form | **Yes**, for copying the user's words into the form | `copy_out`, called by `_copy` in `sova/assistant.py` |
| A request with a password, code or card number | **Yes, on purpose:** it is never sent | `_secret` in `sova/planner.py` |
| Questions about pictures and the screen | **Yes**, the picture model (3.3 GB) and Ollama | `look` in `sova/planner.py` |
| Text and facts from files, also scanned PDFs | No. Python and the text reader of Windows | `sova/documents.py` |
| Speech | No Ollama. Its own model, 0.7 GB | `sova/voice.py` |
| Cards, undo, allowed folders | No, all Python | `sova/safety.py`, `needs_card` in `sova/tools.py` |
| The loop's two checks | **Yes**, but the loop is not in the app yet | `sova/loop.py` |

Three faults found on the way:

1. **Without the speech model SOVA ends by itself.** Tried with a pretend window: over after 0.9 s. The trial installer says "Without it you can only type to SOVA", which is wrong today.
2. **A missing or wrong key is silent.** The reason lands in `why_local`, which nobody shows. Without a local model the user only reads "Ollama is not running".
3. **A Groq key does nothing in the app.** Only the loop uses Groq, and the loop runs only against pretend programs.

## 1. The choice in the installer

One page, nothing chosen in advance:

- **Online, with your own key.** No model for requests is downloaded.
- **On this computer.** 4.6 GB: Ollama and the model.
- **Both.** Online first, this computer as the backup. This is what SOVA does today.
- **Decide later.**

Speech (0.7 GB) and pictures (3.3 GB, and Ollama if it is missing) stay separate ticks. The key is **not** typed into the installer: setup programs can write what they are given into a log. SOVA asks for it when it first opens.

Everything can be changed later in Settings: add or remove a key, switch online off, or fetch a model with a button that opens the download window of today.

## 2. What somebody without the local model loses

After this work, without Ollama:

- Works: requests, several steps, apps and web forms, text and facts from files, speech, all cards and undo.
- **Not without the picture model:** questions about pictures and the screen. SOVA says so and offers the download.
- **Not at all:** a request that holds a password, code or card number. SOVA refuses it and says why, because it never goes online.
- **No backup:** without internet, or after about 60 calls a day, SOVA cannot understand requests until the next day. Most requests take one call, apps and forms two. The 60 is SOVA's own limit, a low guess at Google's free plan.

For this, two things that only the local model did would also go to Gemini, **only when no local model is there**: working out several steps, and copying the user's words into an app or form. Both hold the user's request, which Gemini gets today anyway. Pasted text still goes as a mark only. It is still a change of decision 37, so it is the user's to make.

**Stays on this computer:** files, their text, pictures, the screen and speech.

## 3. The place for the keys

A part "Online" in Settings, and the same part at first start when SOVA has neither a key nor a model. One row for each provider: add, replace, test, remove. Beside it stands where the request goes and that a free plan may use it, with a link to the page where the key is made.

- **The key is never shown again.** The row says "Saved" or "From your .env file".
- **Test** asks the provider for its list of models. No request of the user is sent. Whether that counts against a free plan is not checked.
- **Clear sentences** for: no key, key refused, limit reached, no internet, no model here. They stand on the pill and in the window. When the local model takes over because of a refused key, SOVA says that once.
- **Run** without a key and without a model says what is missing.
- **Groq:** its key can be saved. Suggested use: it answers when Gemini gives no answer and there is no local model. On the same 20 requests Gemini got 20 right, Groq 14, the local model 13 (experiment 16). That sends requests to a second company, so the row says it.

The look comes from the showcase: candidates for the key row, the first start and the messages, and the user picks before anything is built into the app.

## 4. How a key is kept

**Windows Credential Manager**, through `pywin32`, which is packed already. Tried with a made-up key from the packed copy: written, read back and removed, 83 ms.

| Way | For | Against |
|---|---|---|
| Text file | Simple | Anyone who gets the file or a backup of it has the key |
| DPAPI | Windows encrypts it for this account. Tried too | SOVA must look after a file of its own |
| Credential Manager | The same protection, no file, and the user can see and delete the entry in Windows | None for this use |

**What neither can do:** a program that already runs in the user's account can read it too.

- An existing `.env` keeps working. A key saved in Settings comes first.
- Never in logs, errors, history or the database. Tests look for a made-up key in all of them.
- Removing SOVA removes its saved keys and says so. A `.env` in `.sova` stays and is named.
- Tests never touch the real store, like they never touch the real `.sova`.

**For a job:** secrets belong in the store of the system: Credential Manager here, Keychain on a Mac, a vault such as Azure Key Vault or HashiCorp Vault on servers. An interviewer will ask what it protects from. Answer: from copied files and backups, not from malware in the same account.

## Order of work, each step tested and committed

1. SOVA stays open without the speech model, and typing works.
2. The key store, and reading from it before the `.env`.
3. Clear messages, and online answers for several steps, apps and forms when there is no local model.
4. Showcase candidates. **The user picks.** Then Settings and first start.
5. Installer page, download window and removal.
6. All tests, a new trial, new test steps: one run with a key and no local model.

Steps 1 and 3 change `sova/app.py`, `sova/planner.py` and `sova/assistant.py`, which this session does not own: the scheduler is asked first. No word rule is needed.

## What needs the user again

- The pick in the showcase.
- Before the first real online call for the Test button. Until then it is tried with a pretend provider.
- Fresh requests for several steps, apps and forms online are scored once, with made-up text. The number of calls is named before.
- The merge into `main`.
