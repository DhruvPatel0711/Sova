# Own API keys for any need, and local models that are optional

Status: third version, waiting for the user's yes. Nothing is built. Part of Milestone 9, decision 45.

The user, 2026-12-31:

- "user must be given an option to attach thier api keys" and "local model downoading should not be compulsory".
- On the first version of this plan: keys "are not usually the same brand. User can add anyone", and somebody without the Parakeet speech model may have a key for speech instead.

- On privacy: "privacy page where you list everything. [...] the page should have every privacy policy details. User click once that I agree, and that's it."

**What changed in the third version:** one privacy page and one "I agree" (section 4), in place of a question for each need. **In the second:** other companies than Google and Groq, an own choice for each need with speech included, a check for each new model, a limit the user sets, and the rules for own addresses. Step 1 is the same.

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

## 4. One privacy page, one "I agree"

The page opens at first start and stays readable in Settings. It has two buttons: **I agree** and **Use SOVA on this PC only**. After "I agree", choosing an online provider for a need asks no further privacy question. The choice for each need stays a setting, and speech and pictures start on this computer.

### What the page says

Checked against the code at 76675c3. "New" is not built yet: the line goes on the page together with the feature, never before it.

**What leaves this PC, and only for a need that is set to online**

| What | To whom | Checked in |
|---|---|---|
| The words of your request, and your answers to SOVA's questions. Words you want typed into an app or a form are part of it | The provider you chose for requests. Today that is Google | `_request` in `sova/assistant.py`, `_online` in `sova/planner.py` |
| The names of the folders SOVA may use, the names of the allowed apps, today's date, and whether a web page is open | The same | `_system` in `sova/planner.py` |
| Pasted text, only if you press "Yes, do this". Otherwise only a mark goes | The same | `_request`, `_own` |
| New: your voice recording, up to 30 seconds each time you hold the keys, **with any password you say** | The provider you chose for speech | |
| New: the picture or the screen you ask about, the text SOVA read from it and your question, **with everything visible, also passwords and private messages** | The provider you chose for pictures | |

Providers have their own rules. On a free plan a provider may use what it gets, as Google does. The page links to the rules of each listed provider. For "Other" it says: read theirs.

**What goes out without a model:** a web search goes to Bing and a page you ask for goes to that site, through SOVA's own Edge window. Downloads come from GitHub, Ollama and Hugging Face. SOVA sends no statistics to its maker. Edge and Ollama are programs of others and follow their own rules.

**What never leaves through SOVA**

- Files and the text in them. The one exception is a picture you ask about while pictures are online.
- **Typed or recognised words in which SOVA finds a password, a code or a card number.** SOVA can miss one that nothing points to.
- The history, the log and your keys, except each key to its own provider.

**What SOVA keeps on this PC**, in the folder `.sova`

| What | How long | How to delete it |
|---|---|---|
| History: your words, what was done, names of files, apps and sites. Not kept: requests with a password, and what is typed into apps or forms | Until you delete it | History, one entry or all |
| Log: each action with file names and paths, and how long requests took. Of typed text only the length | Until you delete it | With the history |
| What undo needs | The last 20 tasks | With the history |
| A task in progress, with values from your documents | Until it ends. After a crash until you continue it or put it off | With the history |
| Your picks on cards | Until you delete them | History |
| Count of online calls: time, model, size. No words | **For ever today.** Changes to 31 days | Needs a button, see below |
| The browser window's sign-ins, cookies and visits | Until you delete them | Today only by deleting the folder. Needs a button |
| Settings, and SOVA's window data | Until you delete them | Delete the folder |
| Error notes of the last run | Until the next start | Delete the folder |
| New: keys, in Windows Credential Manager | Until you remove them | Settings, or removing SOVA |
| Recordings and screenshots | Not written to disk by SOVA | |

Removing SOVA leaves `.sova` in place, and the last window of the removal says so.

**Found while checking, and added to the work:** the count of calls was never cleaned up, and there is no button for it or for the browser's data. Both get one on this page.

### Without agreement, and asking again

- **No agreement: SOVA works on this PC only.** Nothing goes to a model provider, also when a key is there. Web searches and pages still work when asked for. Without a local model SOVA says what is missing: agree and add a key, or download the model.
- That also holds for people who have SOVA already. Today online is on without a question. After the update they see the page once, and until they answer nothing goes online.
- **Asked again only when a new kind of data would leave**, or data would go for a new purpose. A new provider or model does not ask again, but the page always names the ones in use.
- The agreement is kept with its date and the version of the page. It can be taken back in Settings, which turns everything online off at once.
- A click in SOVA's own window is the only way to agree. No model, voice or document can.

### What the agreement is not

It is about data. Every card before SOVA changes, sends or deletes something stays, and so does Auto mode with its rules.

**One rule cannot be kept in full, and the user should know it before the yes.** "Passwords never go online" stays true for words. For online speech and pictures it cannot be: Python finds a password in text, and cannot look into a recording or a picture before it is sent. A spoken request is still checked as text before it goes to the model for requests. The page says this in bold instead of promising more.

**For a job:** one agreement for everything is simple to use. A product for customers in the EU would normally need a separate consent for each purpose. Here the separate setting for each need does part of that work.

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
- At first start comes the privacy page (section 4). Then SOVA shows the three needs and what each still lacks. Each can be set, downloaded or left for later. The same page is in Settings.
- Clear sentences for: no key, key refused, limit reached, no internet, no model here. They stand on the pill and in the window. When the local model takes over because of a refused key, SOVA says that once.

The look comes from the showcase: candidates for the privacy page, the row of a need, adding a key, and the first start. The user picks before anything is built into the app.

## 9. What must change in the code

- A new file for saved connections and the key store. The fixed list of models stays as it is, because the loop, the evals and the experiments read it.
- `sova/online.py`: sending to a saved address, a form wrapped in an object for providers that need it (Gemini's stays exactly as it is, or its 20 of 20 no longer counts), no `temperature` where it is refused, a clear message when an answer was cut off, and sending a recording.
- `SEEN`, the form for pictures, goes through `strict()` like the other one.
- `sova/voice.py`: online speech beside Parakeet, with the same limits of 0.3 and 30 seconds and the same check for silence before anything is sent. **"Stop" must not wait for the internet:** while SOVA works, the user may hold the keys and say "stop". With online speech and no Parakeet that takes a call and can fail, so the Stop button stays the sure way and the window says so.
- `sova/app.py`, `sova/planner.py`, `sova/assistant.py`: the choice for each need.

Limits and calls in `online.py` belong to loop safety and `voice.py` was not given to this session, so the scheduler is asked before either is touched. No word rule is needed.

## Order of work, each step tested and committed

1. SOVA stays open without the speech model, and typing works.
2. Saved connections and the key store, `.env` still read. The agreement: nothing goes online without it, tested first.
3. Requests: the OpenAI-style format for any provider, the check, limits, clear messages, and several steps and forms without a local model.
4. Speech online. Pictures online. Two separate commits.
5. Showcase candidates. **The user picks.** Then the privacy page, Settings and first start. Each line of the page is checked against the code again, and a test compares the stored tables and files with the page.
6. Installer page, download window and removal. All tests, a new trial and new test steps: one run with a key and no local model at all.

All of it is tried with pretend providers first. **Real companies are tried only with a key the user has put in and after their yes**, so most of the list will say "Not tested with SOVA" when it ships.

## What needs the user

- The yes to this plan. It includes that recordings and pictures may go online after the agreement.
- The pick in the showcase.
- Before the first real online call. The number of calls is named before.
- The merge into `main`.

After a yes: `CLAUDE.md` ("Documents and recordings stay on this computer") and decisions 17, 37 and 45 get a dated line, because they would otherwise be wrong.

## Sources

Anthropic "OpenAI SDK compatibility" and "Structured outputs schema rules"; Google "OpenAI compatibility"; OpenAI "Structured model outputs" and "Create transcription"; Groq "Speech to Text"; Mistral "Chat" and "Audio Transcriptions"; OpenRouter "Structured Outputs"; DeepSeek "Chat Completions API" and "JSON Output"; Deepgram "Pre-recorded audio"; AssemblyAI "Upload a media file"; ElevenLabs "Create transcript".
