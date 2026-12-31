# Own API keys for any need, and local models that are optional

Status: second version, waiting for the user's yes. Nothing is built. Part of Milestone 9, decision 45.

The user, 2026-12-31:

- "user must be given an option to attach thier api keys" and "local model downoading should not be compulsory".
- On the first version of this plan: keys "are not usually the same brand. User can add anyone", and somebody without the Parakeet speech model may have a key for speech instead.

**What changed in this version:** other companies than Google and Groq, an own choice for each need with speech included, a check for each new model, a limit the user sets, and the rules for own addresses. Step 1 is the same.

## 1. What the code does today (checked at a238e4a)

| Need | Today | Without the local model |
|---|---|---|
| Understanding a request | Gemini first, local model as backup (`decide` in `sova/planner.py`) | Works with a key |
| Several steps | Mostly in Gemini's same answer, sometimes the local model (`plan`) | Can fail. How often is not measured |
| Copying the user's words into an app or web form | Local model only (`copy_out`) | Fails |
| Speech to text | Parakeet, 0.7 GB, on this computer (`sova/voice.py`) | Needs no Ollama |
| Questions about pictures and the screen | Local picture model, 3.3 GB (`look`) | Fails |
| A request with a password, code or card number | Local model only, on purpose (`_secret`) | Must be refused |
| Files and their text, cards, undo, allowed folders | Python | Works |

Three faults found on the way:

1. **Without the speech model SOVA ends by itself**, after 0.9 s with a pretend window. The installer promises that typing works.
2. **A missing or wrong key is silent.** The user only reads "Ollama is not running".
3. **A Groq key does nothing in the app.** Only the loop uses Groq, and the loop is not in the app yet.

## 2. Which companies can work

Read in their official documents on 2026-12-31. No call was made to any of them, so "yes" means "the document says so".

| Company | Requests | Pictures | Speech | What is special |
|---|---|---|---|---|
| Google Gemini | yes, in use | yes | only inside a chat message, not at the usual speech address | |
| OpenAI | yes | yes | yes | refuses a form that starts with a list of choices, which is how SOVA's form starts |
| Groq | yes, tried | not checked | yes | |
| Mistral | yes | yes | yes | names one setting differently (`max_tokens`) |
| OpenRouter | yes, for some models | yes, for some models | not checked | the company behind it differs for each model |
| Claude | yes, through its OpenAI-style address | yes | **no** | newer models refuse `temperature: 0`, which SOVA always sends |
| xAI | not checked at this address | not checked | not checked | |
| DeepSeek | **no** at this address: it promises JSON, but not SOVA's form | no | not checked | |
| Deepgram, AssemblyAI, ElevenLabs | no | no | own formats | each needs its own small adapter |

**The smallest honest set: two formats.**

1. **OpenAI-style chat**, for requests and pictures.
2. **OpenAI-style transcription** (`/audio/transcriptions`), for speech.

SOVA offers a list with Gemini, OpenAI, Groq, Mistral, OpenRouter and Claude, and **Other**: address, key and model name. So the promise in the app is "any provider that speaks the OpenAI format", not "any provider".

**Left out at first:** Deepgram, AssemblyAI, ElevenLabs, and Gemini for speech. Each is one adapter more, added when the user wants it. A Gemini key therefore does not give speech at first, and the row says so.

**A company's list of models is not built in.** The user types or picks the model name. SOVA suggests only those it was tested with.

## 3. A choice for each need

| Need | Choices | At first |
|---|---|---|
| Requests | this computer; online; online with this computer as backup; off | as today: online with backup |
| Speech | this computer; online; off | this computer |
| Pictures and screen | this computer; online; off | this computer |

- One saved key can serve several needs. Each need has its own model name.
- **Online may fall back to this computer. This computer never falls back to online.** Nothing leaves the PC that the user did not choose.
- The switch of today, "online off", stays above everything and turns all three off.
- With requests online and no local model, two more things go to the same provider: working out several steps, and copying the user's words into an app or form. Both hold the request, which goes there today anyway.
- The loop gets a fourth row when it comes into the app. Until then there is no row that does nothing.

## 4. What leaves the PC: the user decides

Speech and pictures stay on this PC today, and `CLAUDE.md` and decisions 17 and 37 say so. Online speech and pictures are new, so both are **off until the person who uses SOVA turns them on for that need**. Beside each stands one sentence:

- **Speech:** "Your voice recording goes to <company>. SOVA cannot check it first, so a password you say out loud goes with it."
- **Pictures:** "The picture or your screen goes to <company>, with everything visible on it, also passwords and private messages."

**The rule "a password never goes online" is then no longer true for these two.** Python finds a password in text. It cannot look into a recording or a picture before it is sent. For typed requests the rule stays, and a spoken request is still checked before it goes on to the model for requests.

Pasted text still goes as a mark only (decision 40). Files and their text stay on this PC, except a picture the user asks about while pictures are online.

## 5. "Tested" and "not tested"

The mark belongs to provider, model **and** need. Today only this was measured, on the same 20 requests (experiment 16):

| Requests | Right |
|---|---|
| Gemini 3.5 flash-lite | 20 of 20 |
| Groq gpt-oss-120b | 14 of 20 |
| Local model | 13 of 20 |

Everything else says "Not tested with SOVA", all online speech and pictures included.

**The check when a model is added** uses SOVA's real form with something made up: a request, a small picture, or a short recording that ships with SOVA. It says one of: "Answers in the right form", "Answers, but SOVA cannot use it", "Key refused", "Model not found", "Cannot be reached". Passing is not the same as tested, and the window says so. The check makes one call per need, which may cost the user a little, and that stands on the button.

Every card, the undo and the allowed folders stay the same for every model.

## 6. Limits

- The 60 calls a day were a guess for Google's free plan. They stay for Gemini until the user changes them.
- For each key the user sets calls a day. The hidden limits for tokens and calls a minute follow it, or the setting would do nothing: today 200,000 tokens a day would stop a paid key too.
- "No limit" is possible, with the sentence that SOVA then does not hold back costs. Speech is counted in calls as well.
- 20 calls for one task stay for everyone.
- Counts belong to key and model together, so two companies with the same model do not share one counter.
- Saving a new key ends the pause that a refused key caused. Today that pause is 10 minutes, so a corrected key would look broken.

## 7. Keys and addresses

Kept in **Windows Credential Manager**, through `pywin32`, which is packed already. Tried with a made-up key from the packed copy: written, read back and removed, 83 ms.

| Way | For | Against |
|---|---|---|
| Text file | Simple | Anyone who gets the file or a backup of it has the key |
| DPAPI | Windows encrypts it for this account. Tried too | SOVA must look after a file of its own |
| Credential Manager | The same protection, no file, and the user can see and delete the entry in Windows | None for this use |

**What neither can do:** a program that already runs in the user's account can read it too.

- **The address is kept in the same entry as the key**, and SOVA sends only there. Changing the address means typing the key again, so a changed settings file cannot send a key somewhere else. An answer that points to another address is not followed.
- **Only `https`.** Plain `http` is allowed for this computer itself, matched exactly: `localhost`, `127.0.0.1` and `[::1]`.
- An own address on this computer still counts as online for passwords, because SOVA cannot know whether that program passes them on.
- The key is never shown again: "Saved" or "From your .env file". An existing `.env` keeps working for Gemini. A key saved in Settings comes first.
- Never in logs, errors, history or the database. Tests look for a made-up key in all of them.
- Removing SOVA removes its saved keys and says so. A `.env` in `.sova` stays and is named.
- Tests never touch the real store.

**For a job:** secrets belong in the store of the system: Credential Manager here, Keychain on a Mac, a vault such as Azure Key Vault or HashiCorp Vault on servers. An interviewer will ask what it protects from. Answer: from copied files and backups, not from malware in the same account. "OpenAI-compatible" is the usual way to support many providers, and its weak spot is that each supports a different part of it. That is why SOVA checks each model.

## 8. Installer and first start

- The installer has three download ticks, none set in advance: requests (4.6 GB with Ollama), speech (0.7 GB), pictures (3.3 GB, and Ollama if it is missing). All three may stay empty.
- **No key is typed into the installer.** Setup programs can write what they are given into a log.
- At first start, SOVA shows the three needs and what each still lacks. Each can be set, downloaded or left for later. The same page is in Settings.
- Clear sentences for: no key, key refused, limit reached, no internet, no model here. They stand on the pill and in the window. When the local model takes over because of a refused key, SOVA says that once.

The look comes from the showcase: candidates for the row of a need, adding a key, and the first start. The user picks before anything is built into the app.

## 9. What must change in the code

- A new file for saved connections and the key store. The fixed list of models stays as it is, because the loop, the evals and the experiments read it.
- `sova/online.py`: sending to a saved address, a form wrapped in an object for providers that need it (Gemini's stays exactly as it is, or its 20 of 20 no longer counts), no `temperature` where it is refused, a clear message when an answer was cut off, and sending a recording.
- `SEEN`, the form for pictures, goes through `strict()` like the other one.
- `sova/voice.py`: online speech beside Parakeet, with the same limits of 0.3 and 30 seconds and the same check for silence before anything is sent.
- `sova/app.py`, `sova/planner.py`, `sova/assistant.py`: the choice for each need.

Limits and calls in `online.py` belong to loop safety and `voice.py` was not given to this session, so the scheduler is asked before either is touched. No word rule is needed.

## Order of work, each step tested and committed

1. SOVA stays open without the speech model, and typing works.
2. Saved connections and the key store, `.env` still read.
3. Requests: the OpenAI-style format for any provider, the check, limits, clear messages, and several steps and forms without a local model.
4. Speech online. Pictures online. Two separate commits, each only with the user's yes.
5. Showcase candidates. **The user picks.** Then Settings and first start.
6. Installer page, download window and removal. All tests, a new trial and new test steps: one run with a key and no local model at all.

All of it is tried with pretend providers first. **Real companies are tried only with a key the user has put in and after their yes**, so most of the list will say "Not tested with SOVA" when it ships.

## What needs the user

- The yes to this plan, and separately whether speech and pictures may go online.
- The pick in the showcase.
- Before the first real online call. The number of calls is named before.
- The merge into `main`.

After a yes: `CLAUDE.md` ("Documents and recordings stay on this computer") and decisions 17, 37 and 45 get a dated line, because they would otherwise be wrong.

## Sources

Anthropic "OpenAI SDK compatibility" and "Structured outputs schema rules"; Google "OpenAI compatibility"; OpenAI "Structured model outputs" and "Create transcription"; Groq "Speech to Text"; Mistral "Chat" and "Audio Transcriptions"; OpenRouter "Structured Outputs"; DeepSeek "Chat Completions API" and "JSON Output"; Deepgram "Pre-recorded audio"; AssemblyAI "Upload a media file"; ElevenLabs "Create transcript".
