# SOVA

A local-first Windows assistant. Hold a shortcut and say what you need, or type it. A language model picks a tool, Python checks it, and SOVA shows the exact change and does it only after you click. It can work without the internet and without an account, with a model on your computer. Or it uses online models with a key of your own, and then needs no download of a model. With Gemini it is more accurate and faster than with the model on your computer. See [the roadmap](docs/ROADMAP.md).

It can find files of any type, size or age, open them, read them (PDF, Word, Excel, PowerPoint, PNG, JPG and any file that holds text), and get facts out of one. It can move, rename, copy, zip or delete files, write a note, make a spreadsheet, set the volume, and undo its own moves and deletions. Deleted files go to the Recycle Bin, never further. It can also do several of these in one request, for example "Find all receipts from November, sort them by shop and list the totals in Excel". Copying, zipping and deleting are not part of such a list yet: ask for them on their own. It cannot print.

It can open any app, and press and type in the apps you allow. It has its own browser window, where it opens and searches the web, reads a page, and fills in and sends a form.

## Set up

You need Windows 11 and [uv](https://docs.astral.sh/uv/). For models on this computer you also need [Ollama](https://ollama.com).

```powershell
uv sync --extra test
```

**The models are a choice.** Leave out the next three commands if you want to use online models with a key of your own.

```powershell
ollama pull qwen3:4b-instruct
```

```powershell
ollama pull qwen3-vl:4b-instruct
```

```powershell
uv run python -c "from sova.voice import MODEL, MODEL_FILES; from huggingface_hub import snapshot_download as d; d(MODEL, allow_patterns=MODEL_FILES)"
```

They download the language model (2.5 GB), the model that looks at pictures (3.3 GB) and the speech model (650 MB). After that SOVA works offline. Without the speech model you can type to SOVA. Without a picture model, here or online, everything works except questions about pictures and the screen, which includes a fact from one scanned paper that is saved as a picture.

```powershell
uv run sova icons
```

This puts a SOVA icon on the desktop and in the Start menu. Both use this copy of the project, so run it again if you move the folder.

## Use

Open **SOVA** from its icon. Add the folders it may use, then press **Run**. Nothing is allowed by default. Choose folders with up to a few thousand files: SOVA looks through them for each request.

The window also holds the apps SOVA may use, its browser, who answers each need, your keys, the privacy page, the local model, the shortcut, the microphone and the style: light or dark, six colours, a glass or solid pill, and SOVA's cursor on or off. A second page holds the history. The style changes at once. The rest can be changed while SOVA is off. Closing the window while SOVA is on leaves it on: the icon near the clock opens the window again or quits SOVA.

- **Hold `Ctrl+Shift+Space`** and speak, then let go.
- **Tap it** to type instead.
- Press the line that shows what was heard to correct it.
- Speech is sometimes misheard: 25 of 30 spoken test commands became the right request (measured on 2026-12-25, not again since the way SOVA understands requests changed).
- **Files:** "Show all zip files in Downloads", "Name every file over 1 GB", "Delete the installers in Downloads", "Zip my photos". Every change shows a card with each file. SOVA asks when it is not clear which files you mean. It never opens a file that could run a program.
- **Gemini:** add your key in the SOVA window under Keys, or put `GEMINI_API_KEY` in a file called `.env` in this folder, and agree to the privacy page. Then `gemini-3.5-flash-lite` answers first. Your requests, folder names and app names then go to Google, which may use them on the free plan. Files, their text, pasted text, and requests that mention passwords, codes or card numbers are not sent. Without a key or an answer, or after 60 requests a day (you can change this for a key saved under Keys), the model on this computer answers. Switch it off under Models.
- **Your own keys:** add one under Keys, for Google Gemini, OpenAI, Groq, Mistral, OpenRouter, Claude, or another company that speaks the OpenAI format. Then choose for requests, speech, spoken replies, pictures and working in apps who answers: this computer, a company, or nobody. SOVA first shows one privacy page, and nothing goes to a model provider before you agree. A password in a recording or a picture cannot be found before it is sent. Windows keeps the keys, and each key has a limit of calls a day that you can change. Only Gemini for requests is tested. Everything else was tried with a pretend company only.
- **Full control:** SOVA asks for no approval, also for deleting, overwriting and sending. It still asks when it does not know what you mean. Press and hold to turn it on. It ends when SOVA stops. A text in a document or a page could mislead SOVA, and some of it cannot be undone.
- **Auto mode:** pick Auto under "Before a change" in the Access tab, and SOVA works without a card. It still asks before it deletes, overwrites or sends something, before it changes files when your request holds pasted text, and when it does not know what you mean. Quotes that you type or speak can hold orders that a model follows, so use it with care there.
- **Pasted text** is only carried along: SOVA does not follow orders in it. If you paste a whole request, SOVA asks if you mean it.
- **What SOVA cannot do** is kept as a list of test cases for improving it. See it with `uv run sova missed`.
- **In the app, but off until you turn on "Working in apps", and not yet tried on a real screen** ([decision 51](docs/DECISIONS.md)): a loop (look at a window, do one thing, look again) for what no function covers. In pretend programs it got 17 of 20 new tasks right, but 1 of 20 new attacks got past its checks ([decision 46](docs/DECISIONS.md)). On three later sets its checks let 0 of 20 through each time, which is the target, but one wanted step in four still brought a needless card on the last one. In real programs (7-Zip and LibreOffice, out of sight) it got 6 of 10 tasks right, then 6 of 9 new ones, and 9 of 10 new ones after more fixes (the target is 8 of 10), with a card for every change ([decision 47](docs/DECISIONS.md)).
- Changes wait for a click on the card, except in Auto mode and Full control. Tap the shortcut to use the card with Tab and Enter. Voice can only say "stop".
- With several steps, SOVA reads first, asks you to check doubtful values one file at a time, then shows every change on one card. Of 12 new test requests, 5 were planned correctly in every detail, so read the card before you click.
- **Apps:** "In Clock, go to Timer and press Start", "Use Calculator to add 15 and 27", "Type hello in Notepad". One card shows every step, and one click starts them. SOVA works in Notepad, Calculator, Clock and the apps you add. It never controls games, terminals or password managers. In Notepad it always takes a new tab.
- **Web:** "Search the web for red shoes", "When is example.com open on Saturday?", "On example.com fill in the name Ada and 4 guests". Opening and reading start at once. A search shows the words on a card first, because they leave this computer. Filling in needs a click. SOVA uses its own Edge window, not Chrome, and asks for the site if you name none. If no box has the name you used, SOVA asks which one you mean. Every button on a page has its own card with a picture of the form, and you hold it to send.
- **Pictures and the screen:** "What does this error mean?", "Which bar is the highest in the sales screenshot?". SOVA looks at your main screen only when you ask, or at a picture in an allowed folder. A model on this computer answers, and the picture stays here, unless you chose an online model for pictures. A picture of your screen is never saved. An answer takes about half a minute, sometimes a whole one, because the two models do not fit on a 4 GB graphics card together. In a test with 20 new questions 14 were answered right. For 4 SOVA did not understand what to look at, and 2 answers were wrong. Saying it another way can help. SOVA can misread a picture, so check what matters. It does not press anything it sees there.
- **Spoken replies:** switch them on under Voice. They are off at first. SOVA then also says its answers, with a voice that Windows already has, or an online one if you choose it. Press the shortcut to silence it.
- **Signing in** is yours: press Open browser in the SOVA window, sign in, then close that browser window. SOVA never enters passwords, codes or card numbers.
- **History:** SOVA keeps your requests on this computer: your words, the time, how it ended, and the names of files, apps and sites. Ask "When did I move the lease?" or "Show my history", or open History in the SOVA window to search, ask again, put files back and delete. "Ask again" opens the pill with the old words, so you can change them first; text you had pasted is not kept, so it is missing there. It never keeps what it typed for you, text from documents or pages, or requests that mention passwords, codes or card numbers. If such a request renames a file, the undo list holds the new file name until the next change of a file or the next start of SOVA. After that it cannot be undone. Deleting an entry also deletes its log and its undo.
- **Choices** you make on a card, such as "Which file?", come first the next time. SOVA still asks. You can delete them in the same place.
- **SOVA's cursor** stays beside your mouse and shows what SOVA uses: it becomes an arrow for a button and closes around a field. It never moves your mouse and is hidden over full screen films and games.
- What was pressed, typed or sent cannot be undone, and after a crash SOVA only says how far it came.
- **Undo:** press the Undo button after a task, or say or type "undo" at any later time. A card shows every file going back and waits for your click. Each further "undo" goes one task back, up to 20 tasks. To put back one task and leave the later ones, open it in the history and press "Put files back". Files that you changed or moved since then stay where they are, and SOVA says which. Deleted files come back from the Recycle Bin if they are still in it. New files and emptied folders stay. An undo cannot itself be undone.
- If SOVA or the laptop stops in the middle, the next start shows what is left and asks before it continues.
- An unfinished task is saved on this computer, with the values read from your documents, and erased when it ends or you stop it. If you close SOVA in the middle, or press Escape on the card that asks to continue, it stays saved and SOVA asks again at the next start. "Leave it" erases it.
- Escape or the square button stops. Stop in the SOVA window ends it.

The window saves to `.sova\config.toml` in your user folder. `uv run sova start` runs SOVA from a terminal without the window, with the same settings.

Fixed tasks without a model:

```powershell
uv run sova sort "D:\Documents\Invoices" --month 2026-12
```

```powershell
uv run sova photos "D:\Pictures\Trip"
```

```powershell
uv run sova largest "D:\Downloads"
```

```powershell
uv run sova log
```

```powershell
uv run sova missed
```

`sort` and `photos` show the exact list of changes and do nothing unless you type `yes`. To sort another kind of document, copy `sova/presets/invoices.toml`, change the labels, and add `--preset yourname`.

## Setup file

`installer/build.py FOLDER` packs SOVA into one `SOVA-Setup.exe` for a PC that has none of this. The setup asks how SOVA should understand you: online with your own key, on this computer, both, or decide later. It downloads nothing you did not tick. Removing SOVA asks whether your saved keys should go too. This version of the setup has not been run yet.

## Test

```powershell
uv run pytest
```

`evals/` holds the slower checks that need the real model, window or voice. Each file says how to run it.

## Change the interface

The page is built from `showcase/app/src/window.tsx`, with the same parts as [the showcase](showcase/approved.html). In `showcase/app`:

```powershell
$env:PAGE='window.html'; npx vite build --outDir dist-window; Copy-Item dist-window/window.html ../../sova/window/page.html
```

The SOVA window is `desk.html` in the same way: `showcase/app/src/desk-window.tsx`, built with `$env:PAGE='desk.html'` and copied to `sova/window/desk.html`. `Window.cs`, `Desk.cs` and `Cursor.cs` in `sova/window` are rebuilt by itself the next time SOVA starts.
