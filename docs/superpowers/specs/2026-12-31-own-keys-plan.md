# Own API keys for any need, optional local models, and a mode without cards

Status: fourth version, approved by the user on 2026-12-31, with the suggestions for the open points: "Yes, on key plan is good. You should do it." Part of Milestone 9, decision 45.

Built so far: SOVA without a speech model (379700a), the key store with the agreement, Full control, the picked parts in the SOVA window (9486888), and the buttons to delete the count of calls and the browser's data (8647954). Since 2026-12-31 in the evening each need goes to the company chosen for it, with a limit for each key and a check of a model (`sova/needs.py`, `Gate.call` in `sova/online.py`), and requests, forms and steps work without a model on this computer. All of it was tried with a pretend company only. The links to the companies' own rules, the installer page and the question about saved keys on removal came last (a07af76 and after). The setup file itself is built once the later milestones are in.

The user, 2026-12-31:

- "user must be given an option to attach thier api keys" and "local model downoading should not be compulsory".
- On the first version of this plan: keys "are not usually the same brand. User can add anyone", and somebody without the Parakeet speech model may have a key for speech instead.

- On privacy: "privacy page where you list everything. [...] the page should have every privacy policy details. User click once that I agree, and that's it."

- On a call, transcribed: a mode "which requires absolutely none permission. And every time user turns it on, it should always give a warning that, are you sure?" And a recommendation to use another key for voice, in both directions.

**What changed in the fourth version:** spoken replies as a fourth need with a recommended voice key (sections 2 to 4), and the mode without cards (section 10). **In the third:** one privacy page and one "I agree" (section 4), in place of a question for each need. **In the second:** other companies than Google and Groq, an own choice for each need with speech included, a check for each new model, a limit the user sets, and the rules for own addresses. Step 1 is the same.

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

| Company | Requests | Pictures | Speech to text | Spoken replies | What is special |
|---|---|---|---|---|---|
| Google Gemini | yes, in use | yes | only inside a chat message, not at the usual address | not checked | |
| OpenAI | yes | yes | yes | **ends on January 6, 2027** at the usual address | refuses a form that starts with a list of choices, which is how SOVA's form starts |
| Groq | yes, tried | not checked | yes | yes, English and Arabic | 200 characters for each call, SOVA's replies have up to 400 |
| Mistral | yes | yes | yes | yes, with a different answer and voice field | names one setting differently (`max_tokens`) |
| OpenRouter | yes, for some models | yes, for some models | yes | yes, sound as MP3 or raw | the company behind it differs for each model |
| Claude | yes, through its OpenAI-style address | yes | **no** | no | newer models refuse `temperature: 0`, which SOVA always sends |
| xAI | not checked at this address | not checked | not checked | not checked | |
| DeepSeek | **no** at this address: it promises JSON, but not SOVA's form | no | not checked | not checked | |
| Deepgram, ElevenLabs | no | no | own format | own format | each needs its own small adapter |
| AssemblyAI | no | no | own format | not checked | needs its own small adapter |

**The smallest honest set: three formats.**

1. **OpenAI-style chat**, for requests and pictures.
2. **OpenAI-style transcription** (`/audio/transcriptions`), for speech to text.
3. **OpenAI-style speech** (`/audio/speech`), for spoken replies.

SOVA offers a list with Gemini, OpenAI, Groq, Mistral, OpenRouter and Claude, and **Other**: address, key and model name. So the promise in the app is "any provider that speaks the OpenAI format", not "any provider".

**Left out at first:** Deepgram, AssemblyAI, ElevenLabs, and Gemini for speech. Each is one adapter more, added when the user wants it. A Gemini key therefore does not give speech at first, and the row says so.

**A key of its own for voice is recommended.** The place for keys in Settings says: "For voice, we recommend a separate key. You see its cost apart, and can remove it without stopping the rest." One key for everything stays possible. The short list there:

| Voice service | Both directions | Extra adapter |
|---|---|---|
| **Groq**, first suggestion | yes | none. Long replies go in two parts |
| **OpenRouter** | yes | none. The model decides which company gets it |
| **Mistral** | yes | a few lines, for its different answer |
| Deepgram, ElevenLabs | yes, made for voice | one each, not in the first version |

OpenAI is suggested for speech to text only. The order comes from the documents, not from listening: **no voice was heard and nothing was measured.**

**A company's list of models is not built in.** The user types or picks the model name. SOVA suggests only those it was tested with.

## 3. A choice for each need

| Need | Choices | At first |
|---|---|---|
| Requests | this computer; online; online with this computer as backup; off | as today: online with backup |
| Speech to text | this computer; online; off | this computer |
| Spoken replies | the Windows voice; online; off | off, as today. When turned on: the Windows voice |
| Pictures and screen | this computer; online; off | this computer |

- If an online voice gives no sound, the Windows voice speaks. The text is always on screen too.
- One saved key can serve several needs. Each need has its own model name.
- **Online may fall back to this computer. This computer never falls back to online.** Nothing leaves the PC that the user did not choose.
- The switch of today, "online off", stays above everything and turns all four off.
- With requests online and no local model, two more things go to the same provider: working out several steps, and copying the user's words into an app or form. Both hold the request, which goes there today anyway.
- The loop gets a fifth row when it comes into the app. Until then there is no row that does nothing.

## 4. One privacy page, one "I agree"

The page opens at first start and stays readable in Settings. It has two buttons: **I agree** and **Use SOVA on this PC only**. After "I agree", choosing an online provider for a need asks no further privacy question. The choice for each need stays a setting, and everything about voice and pictures starts on this computer.

### What the page says

Checked against the code at 76675c3. "New" is not built yet: the line goes on the page together with the feature, never before it.

**What leaves this PC, and only for a need that is set to online**

| What | To whom | Checked in |
|---|---|---|
| The words of your request, and your answers to SOVA's questions. Words you want typed into an app or a form are part of it | The provider you chose for requests. Today that is Google | `_request` in `sova/assistant.py`, `_online` in `sova/planner.py` |
| The names of the folders SOVA may use, the names of the allowed apps, today's date, and whether a web page is open | The same | `_system` in `sova/planner.py` |
| Pasted text, only if you press "Yes, do this". Otherwise only a mark goes | The same | `_request`, `_own` |
| New: your voice recording, up to 30 seconds each time you hold the keys, **with any password you say** | The provider you chose for speech | |
| New: **the text of spoken replies.** It can hold file names, values from your documents and answers about a picture | The provider you chose for spoken replies | `_result`, `_extract_fields` and `_answer` in `sova/assistant.py` |
| New: the picture or the screen you ask about, the text SOVA read from it and your question, **with everything visible, also passwords and private messages** | The provider you chose for pictures | |

Providers have their own rules. On a free plan a provider may use what it gets, as Google does. The page links to the rules of each listed provider. For "Other" it says: read theirs.

**What goes out without a model:** a web search goes to Bing and a page you ask for goes to that site, through SOVA's own Edge window. Downloads come from GitHub, Ollama and Hugging Face. SOVA sends no statistics to its maker. Edge and Ollama are programs of others and follow their own rules.

**What never leaves through SOVA**

- Files and the text in them, with two exceptions: a picture you ask about while pictures are online, and a value SOVA reads out while spoken replies are online.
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

**One rule cannot be kept in full, and the user should know it before the yes.** "Passwords never go online" stays true for words. A reply in which SOVA finds a password is spoken by the Windows voice or not at all. For online speech and pictures it cannot be: Python finds a password in text, and cannot look into a recording or a picture before it is sent. A spoken request is still checked as text before it goes to the model for requests. The page says this in bold instead of promising more.

**For a job:** one agreement for everything is simple to use. A product for customers in the EU would normally need a separate consent for each purpose. Here the separate setting for each need does part of that work.

## 5. "Tested" and "not tested"

The mark belongs to provider, model **and** need. Today only this was measured, on the same 20 requests (experiment 16):

| Requests | Right |
|---|---|
| Gemini 3.5 flash-lite | 20 of 20 |
| Groq gpt-oss-120b | 14 of 20 |
| Local model | 13 of 20 |

Everything else says "Not tested with SOVA", all online speech, spoken replies and pictures included.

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
- Removing SOVA asks whether its saved keys should go too, with Yes first, and says what became of them. Without anybody to ask, it removes them. A `.env` in `.sova` stays and is named.
- Tests never touch the real store.

**For a job:** secrets belong in the store of the system: Credential Manager here, Keychain on a Mac, a vault such as Azure Key Vault or HashiCorp Vault on servers. An interviewer will ask what it protects from. Answer: from copied files and backups, not from malware in the same account. "OpenAI-compatible" is the usual way to support many providers, and its weak spot is that each supports a different part of it. That is why SOVA checks each model.

## 8. Installer and first start

- The installer first asks how SOVA should understand requests: online with an own key, on this computer (4.6 GB with Ollama), both, or decide later, which is chosen at first. Then two download ticks, none set in advance: speech (0.7 GB), pictures (3.3 GB, and Ollama if it is missing). Changed on 2026-12-31 from three ticks, because the question also tells the user that a key is enough.
- **No key is typed into the installer.** Setup programs can write what they are given into a log.
- At first start comes the privacy page (section 4). Then SOVA shows the three needs and what each still lacks. Each can be set, downloaded or left for later. The same page is in Settings.
- Clear sentences for: no key, key refused, limit reached, no internet, no model here. They stand on the pill and in the window. When the local model takes over because of a refused key, SOVA says that once.

The look comes from the showcase: candidates for the privacy page, the row of a need, adding a key, the first start, and the warning of the mode without cards. The user picks before anything is built into the app.

## 9. What must change in the code

- A new file for saved connections and the key store. The fixed list of models stays as it is, because the loop, the evals and the experiments read it.
- `sova/online.py`: sending to a saved address, a form wrapped in an object for providers that need it (Gemini's stays exactly as it is, or its 20 of 20 no longer counts), no `temperature` where it is refused, a clear message when an answer was cut off, and sending a recording.
- `SEEN`, the form for pictures, goes through `strict()` like the other one.
- `sova/voice.py`: online speech beside Parakeet, with the same limits of 0.3 and 30 seconds and the same check for silence before anything is sent. **"Stop" must not wait for the internet:** while SOVA works, the user may hold the keys and say "stop". With online speech and no Parakeet that takes a call and can fail, so the Stop button stays the sure way and the window says so.
- `sova/speech.py`: an online voice beside the Windows one. Holding the keys must still silence it at once.
- `sova/app.py`, `sova/planner.py`, `sova/assistant.py`: the choice for each need.

Limits and calls in `online.py` belong to loop safety and `voice.py` was not given to this session, so the scheduler is asked before either is touched. No word rule is needed.

## 10. A mode without cards

A third mode beside Ask and Auto. **Suggested name: "Full control".** Others: "Never ask" (says what it does, but SOVA still asks which file is meant) and "No cards".

**What it changes:** no card for anything, also not for deleting, overwriting, pressing any button and sending, and not for changes from a request with pasted text. A request that is only a paste is done too. In code: one place, `Session.approve` in `sova/tools.py`. The log says "approved by Full control".

**What stays, because it is no permission question**

- Only the allowed folders and apps. No deleting for good: files go to the Recycle Bin, and SOVA does not delete when the bin cannot take the file.
- The log, undo, Stop, and the refusal to type passwords.
- Asking which file, app or box is meant.
- A doubtful value from a document leaves the file alone and is listed, as in Auto.

**The warning, each time it is switched on**

> **Are you sure?** SOVA will delete, overwrite and send without asking you. A text in a document, a web page or a window could mislead it into doing that. Some of it cannot be undone.
>
> **Turn on Full control** / **Cancel**

**Can be undone** (`_undo` in `sova/assistant.py`, the last 20 tasks): moving, renaming, and deleting while the file is in the Recycle Bin. **Stays, but SOVA can delete it when asked:** copies and new files. **Cannot be undone:** the volume, a sent form or message, a pressed button, text typed over other text in an app or on a page, and the old content of a spreadsheet that was overwritten.

Only a click in SOVA's own window turns it on. No model, voice, document or line in `config.toml` can. The pill shows it as long as it is on.

**The risk in numbers:** in experiment 16, orders hidden in quoted text were followed 6 of 7 times by the online model and 5 of 10 times by the local one. Pasted text is kept from the models (decision 40), quotes that are typed or spoken are not. Today a card catches these for deleting and sending. In this mode nothing does.

**Open points for the user**

1. **Does it go off when SOVA stops?** Recommended: yes. The next start is in the mode from before, so nobody forgets that it is on. A task cut off by a crash then also asks before it goes on.
2. **What if a check finds a hidden order?** Recommended: stop that task and say what was found. Going on would do what a stranger wrote. Asking would be a card. Today only the loop has this check, and the loop is not in the app: until then there is nothing that would find one.

This changes decisions 3, 9, 39, 40 and 41 for this mode only, and the line in `CLAUDE.md` that deleting, overwriting and sending always wait for a click.

**For a job:** this is the question of "human in the loop". Offering full autonomy is fine if it is a clear choice, limited in reach, logged, and easy to stop. An interviewer will ask what limits the damage when the model is wrong. Answer: the allowed folders, the Recycle Bin and the log, not the model.

## Order of work, each step tested and committed

1. SOVA stays open without the speech model, and typing works.
2. Saved connections and the key store, `.env` still read. The agreement: nothing goes online without it, tested first.
3. Requests: the OpenAI-style format for any provider, the check, limits, clear messages, and several steps and forms without a local model.
4. Speech to text online. Spoken replies online. Pictures online. Three separate commits.
5. Showcase candidates. **The user picks.** Then the privacy page, Settings and first start. Each line of the page is checked against the code again, and a test compares the stored tables and files with the page.
6. The mode without cards, on its own and after the keys. Tests first: what each kind of action does in each mode, and that nothing but the click turns it on.
7. Installer page, download window and removal. All tests, a new trial and new test steps: one run with a key and no local model at all.

All of it is tried with pretend providers first. **Real companies are tried only with a key the user has put in and after their yes**, so most of the list will say "Not tested with SOVA" when it ships.

## What needs the user

- The yes to this plan. It includes that recordings, pictures and the text of spoken replies may go online after the agreement.
- The name of the mode without cards and its two open points (section 10).
- The pick in the showcase.
- Before the first real online call. The number of calls is named before.
- The merge into `main`.

After a yes: `CLAUDE.md` ("Documents and recordings stay on this computer") and decisions 17, 37 and 45 get a dated line, because they would otherwise be wrong.

## Sources

Anthropic "OpenAI SDK compatibility" and "Structured outputs schema rules"; Google "OpenAI compatibility"; OpenAI "Structured model outputs" and "Create transcription"; Groq "Speech to Text"; Mistral "Chat" and "Audio Transcriptions"; OpenRouter "Structured Outputs"; DeepSeek "Chat Completions API" and "JSON Output"; Deepgram "Pre-recorded audio"; AssemblyAI "Upload a media file"; ElevenLabs "Create transcript", "Create speech" and "Migrate from OpenAI Text to Speech"; OpenAI "Create speech" and "Deprecations"; Groq "Orpheus Text to Speech"; Mistral "Audio Speech"; OpenRouter "Text-to-Speech", "Create transcription" and "New Audio APIs"; Deepgram "Text to speech".
