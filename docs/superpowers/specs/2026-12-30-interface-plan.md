# Milestone 9, the part that does not need the loop

Status: the user chose on 2026-12-30. No request box in the SOVA window, because the shortcut exists, can be changed there, and the pill is the place to type. The actions of an entry stand inside the opened entry (2A). Left out: the installer, and screens for the loop.

Target: every task, setting and history entry can be handled from the interface; showcase page complete. Checked by reading the code at f697b02, not by using the app.

## What is missing

| # | Gap | Where |
|---|---|---|
| 1 | The typing box of the pill is one line of 300 pixels, so the start of a long text slides out of sight. Only the words SOVA shows wrap | `showcase/app/src/sova/sova.tsx` (`WriteBox`), `sova.css` |
| 2 | A history entry can only be opened and deleted. Asking again means typing it again | `showcase/app/src/sova/memory.tsx` |
| 3 | Putting files back works only for the last task, through the pill or the word "undo", although SOVA keeps 20 tasks | `sova/assistant.py` (`_undo`), `sova/store.py` (`last_task`) |
| 4 | "Not finished" does not say what to do: SOVA asks about it at the next Run | `memory.tsx` |
| 5 | The setting `model` can only be changed in the file | `sova/app.py`, `desk.py`, `desk.tsx` |
| 6 | The list of entries is refreshed only when the window gets the focus, so an entry can keep saying "Working on it" | `memory.tsx`, `desk.py` |
| 7 | The showcase lacks cards the app has: pasted text, web search, a problem, "cannot do", interrupted in an app, from the history. One example still says that SOVA cannot delete files. "Type instead" is not the app's own box | `showcase/app/src/approved.tsx` |

Not gaps: `sova sort`, `photos` and `largest` are requests that the planner's forms cover (read, not run). `sova log` and `sova missed` are for the developer; what they list is also in the history, in plain words. They stay commands.

## What will be built

1. **The typing box of the pill grows** with the text, line by line, then scrolls. Enter still sends.
2. **Actions on an entry,** inside the opened entry. "Ask again" opens the pill with the old words, to change or send. Pasted text is not kept in the history, so it is missing there. "Put files back" names the entry and goes through the same checks and the same card as "undo". It needs SOVA to be on.
3. **The model** as a list of the models that Ollama has on this computer. Nothing is downloaded.
4. **"Not finished"** says that SOVA asks at the next Run, and the list is refreshed when a request ends.
5. **The showcase** gets the missing cards, the new parts and the app's own box. `approved.html` stays the one complete page.

**Safety.** A page message is never passed on as it came: `desk.py` checks it and builds its own, so the window can fill the pill's box and ask to put files back, but it can start no other request and can never answer a card. No word rule is added.

**Files:** `desk.py`, `app.py`, `assistant.py`, `store.py`, the pages in `showcase/app/src/sova/` and their built copies in `sova/window/`. The changes in `app.py` and `assistant.py` stay small, because Milestone 7 may change them at the same time.

**Tests:** first, for each piece of logic: which messages are refused, busy and off, putting back one of several tasks, the list of models. Then `verify` before each commit. The pages are checked in a hidden browser, in light and dark. The real window is checked only after the user's yes for that run.
