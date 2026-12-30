# Milestone 9, the part that does not need the loop

Status: waiting for the user's picks and yes. Left out: the installer, and screens for the loop.

Target: every task, setting and history entry can be handled from the interface; showcase page complete. Checked by reading the code at f697b02, not by using the app.

## What is missing

| # | Gap | Where |
|---|---|---|
| 1 | No request can be started from the SOVA window. When another program has the shortcut, there is no way to reach SOVA at all | `showcase/app/src/sova/desk.tsx`, `sova/desk.py` (`message`) |
| 2 | A history entry can only be opened and deleted. Asking again means typing it again | `showcase/app/src/sova/memory.tsx` |
| 3 | Putting files back works only for the last task, through the pill or the word "undo", although SOVA keeps 20 tasks | `sova/assistant.py` (`_undo`), `sova/store.py` (`last_task`) |
| 4 | "Not finished" does not say what to do: SOVA asks about it at the next Run | `memory.tsx` |
| 5 | The setting `model` can only be changed in the file | `sova/app.py`, `desk.py`, `desk.tsx` |
| 6 | The list of entries is refreshed only when the window gets the focus, so a request sent from the window would stay "Working on it" | `memory.tsx`, `desk.py` |
| 7 | The showcase lacks cards the app has: pasted text, web search, a problem, "cannot do", interrupted in an app, from the history. One example still says that SOVA cannot delete files. "Type instead" is not the app's own box | `showcase/app/src/approved.tsx` |

Not gaps: `sova sort`, `photos` and `largest` are requests that the planner's forms cover (read, not run). `sova log` and `sova missed` are for the developer; what they list is also in the history, in plain words. They stay commands.

## What will be built

1. **A box for requests** in the window, in the place the user picks. It sends the words in parts, typed and pasted, as the pill does, so pasted text keeps its mark and its card in Auto mode. When SOVA is off or is changing files, the words stay in the box and a line says why.
2. **Actions on an entry,** in the look the user picks. "Ask again" only fills the box, because pasted text is not kept in the history. "Put files back" names the entry and goes through the same checks and the same card as "undo". It needs SOVA to be on.
3. **The model** as a list of the models that Ollama has on this computer. Nothing is downloaded.
4. **"Not finished"** says that SOVA asks at the next Run, and the list is refreshed when a request ends.
5. **The showcase** gets the missing cards, the new parts and the app's own box. `approved.html` stays the one complete page.

**Safety.** A page message is never passed on as it came: `desk.py` checks it and builds its own, so the window can start a request but can never answer a card. No word rule is added.

**Files:** `desk.py`, `app.py`, `assistant.py`, `store.py`, the pages in `showcase/app/src/sova/` and their built copies in `sova/window/`. The changes in `app.py` and `assistant.py` stay small, because Milestone 7 may change them at the same time.

**Tests:** first, for each piece of logic: which messages are refused, pasted parts, busy and off, putting back one of several tasks, the list of models. Then `verify` before each commit. The pages are checked in a hidden browser, in light and dark. The real window is checked only after the user's yes for that run.
