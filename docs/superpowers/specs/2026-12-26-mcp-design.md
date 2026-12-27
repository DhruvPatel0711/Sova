# Milestone 6: connecting SOVA to other AI programs

Status: waiting for the user's approval. Nothing is built. Written on 2026-12-26. On 2026-12-27 the user moved this milestone to the end of the project ([decision 38](../../DECISIONS.md)). Check this design against SOVA's tools and safety rules again before it is built.

"User" marks what the user decided. "Call" marks a choice made for the user, which can be changed.

## 1. What it is for

Someone installs SOVA and connects it to several AI programs, such as Claude, Codex and Antigravity (User). Those programs can then find, read, move, rename, replace and delete files and make new files of many kinds through SOVA, under SOVA's safety rules. SOVA can also use tools from other MCP servers.

From the roadmap, accepted when:

1. stdio and HTTP pass the same tests.
2. Safety rules cannot be bypassed through MCP.
3. Unknown servers are off by default.

**Not goals:** use from another computer, accounts, giving other programs SOVA's apps, browser or history, running shell commands.

**It has failed if** a program changes or reads something its mode does not allow, if one click per file is needed for ordinary work, or if two programs' changes get mixed up.

## 2. What other tools do

| Tool | Modes | What SOVA takes from it |
|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/permission-modes) | Manual, accept edits, plan, auto and others | Modes set a baseline, and some actions ask in nearly every mode |
| [Codex](https://learn.chatgpt.com/docs/agent-approvals-security) | Read-only, auto inside the workspace, full access | A hard border (allowed folders) is what makes fewer questions safe |
| [Antigravity](https://antigravity.google/docs/permissions/) | Request review, auto | Auto lets safe, reversible actions through and asks for risky or irreversible ones |

Anthropic reports that [users approve about 93%](https://www.anthropic.com/research/claude-code-auto-mode) of permission prompts, and calls the result approval fatigue. So 20 cards are not only slow: people stop reading them. Fewer, clearer cards are safer than many.

Claude Code's auto mode uses a second AI model to judge each action. SOVA does not (Call): the graphics card holds one model, and SOVA's rule is that code decides. Its tools are few enough for a fixed rule: **is nothing overwritten or lost, and does it stay inside the allowed folders?**

## 3. The three modes

The user suggested auto, manual and semi-manual. The names and rules below are a Call.

| | Ask every time | Balanced (default) | Auto |
|---|---|---|---|
| Find files (names, sizes, dates) | no card | no card | no card |
| Read a document or get facts from it | a card for each document | one card for each allowed folder, valid until SOVA stops | no card |
| Move or rename | one card for the whole list | one card for the whole list | no card, up to 50 files at once |
| New document, spreadsheet or plain text file (section 5) | card | card | no card, up to 20 an hour. Undo leaves them there, as today |
| New web page, code or other text file | card | card | card: opening it can run something |
| New file that Windows runs, such as .exe, .bat, .ps1 or .js | never | never | never |
| Replace a file | card | card | card. The old version goes to the Recycle Bin |
| Delete files | one card for the whole list | one card for the whole list | one card for the whole list. Recycle Bin only |
| Names that suggest passwords, codes or cards | card | card | card |
| Outside the allowed folders, deleting for good, emptying the Recycle Bin | never | never | never |

- **20 documents** in one folder need 20 clicks, 1 click or none.
- **Each connected program has its own mode.** Codex can be on Auto while a new program is on Balanced.
- The Balanced reading card offers "Only this file", "All in Invoices until SOVA stops" and "No".
- **Auto is marked as a risk in the settings, always** (User). Beside Auto stand a warning sign and the words: "Risky. This program can read your documents, move files and make new ones without asking you. It still asks before it deletes or replaces a file. The text it reads may go to a company's servers and cannot be taken back." It stays there while Auto is on, not only at the first click.
- Switching to Auto also needs a second click on "I understand, use Auto". Every new program starts on Balanced.
- A mode can be changed while SOVA is on. It counts from the next action.
- **Auto cannot outrun undo.** The 50 files are for one call, and a program could call again and again. So SOVA keeps the last 20 lists of moves of each program, and shows a card before an Auto move that would push out an Auto list less than a day old.
- **Every action is in the history** with the program's name, in all modes. If a name suggests a password, a code or a card number, the entry keeps the program, the tool and the outcome, and leaves the name out (decision 34). While a program works, the pill shows it, for example "Codex: moving 14 files", with Stop.
- **Undo works the same.** The card names the program. Changes by programs never push the user's own last 20 tasks out of the undo list.
- After two "No" answers, or three cards that nobody answered, within an hour, a program is paused until the user switches it on again. It cannot wear the user down with cards.

**Changed by the user on 2026-12-27:** their own requests get an Auto mode too ([decision 39](../../DECISIONS.md)). Before that: **the user's own requests keep today's rule,** one card for each list of changes (Call). SOVA's planner got 17 of 20 test plans right and speech is sometimes misheard, so Auto would act on mistakes there.

This changes decision 9, "approval on screen", which may only change with the user's agreement. Approving this design is that agreement, for connected programs only. A voice still can never approve.

## 4. One SOVA and one queue

The user asked: if two programs want the same folder, only the first should work and the other should wait, like a queue. Yes. That is the design.

```text
Claude       ─ stdio ─ sova mcp claude ─┐
Codex        ─ stdio ─ sova mcp codex  ─┼─ 127.0.0.1 ─ the running SOVA ─ one queue ─ files
Antigravity  ─ HTTP ────────────────────┘
```

- Several programs can be connected at the same time, but there is only one SOVA. `sova mcp` is a small helper that passes calls on. It opens no files itself.
- **One queue for everything**, not one for each folder (Call). A move can touch two folders, and the work takes milliseconds to seconds. A queue for each folder would add deadlocks and save almost nothing.
- First come, first served. **The user's own request goes first.** A typed request moves a program's card aside, and that job goes back to the front of the queue. A change that has started is finished first, and the request then runs. Today SOVA drops words that arrive during a change, so this is new work.
- **By voice the user can still only say "stop" while a card is open** (decision 21). That stops the job in hand.
- **A program never takes over the pill.** Its cards and progress wait while the user is typing, speaking, answering a question or reading a result. A key pressed for something else must never land on a card that has just appeared. A test checks this with Enter and Space.
- A job is checked when its turn comes, not when it arrives. If the first program moved a file, the second one is told that the file is no longer there.
- A card that nobody answers closes after 5 minutes. It counts as "not answered", not as "No", and the next job starts.
- Each program may have 20 jobs waiting. More are refused.

**Waiting longer than a program allows.** [Codex](https://developers.openai.com/codex/mcp) gives up on a call after 60 seconds by default and [Antigravity](https://antigravity.google/docs/mcp) after 3 minutes. So SOVA answers within 45 seconds in any case. If the job is not finished, the answer is "Waiting for the user, ticket 7f3a". The program asks again with `check_ticket`.

- Asking again never does the job twice. A ticket belongs to the program that got it.
- The same call sent again while the first one waits gets the same ticket.
- If a program cancels or ends before it has a ticket, its card closes and the job is dropped. The helper passes a cancel on. So far this was tried over HTTP only.
- Finished results wait in memory only, for at most 5 minutes, because they can hold text from documents. They are never written to disk.
- If nobody asks for a ticket for 5 minutes, a job that has not started is dropped.

**If SOVA is off**, the program is told: "SOVA is off. Ask the user to open SOVA and press Run."

## 5. What programs can use

| Tool | Notes |
|---|---|
| `list_folders` | The allowed folders. Without it a program cannot know where to look |
| `search_files` | As now, at most 500 results |
| `read_document` | Text only, in parts of 50,000 characters |
| `extract_fields` | As now. Values read with doubt are marked |
| `move_files` | A list of up to 200 moves: one card, one undo |
| `write_spreadsheet` | As now |
| `create_file` | One file of any kind in the list below. With `replace`, instead of one that exists |
| `delete_files` | A list of up to 200 files, no folders: one card, one undo |
| `check_ticket` | See section 4 |

**New files.** The user asked for every possible file type. The program sends the content as text, and SOVA makes the file:

| Kind | Endings | How |
|---|---|---|
| Word, PowerPoint, PDF | .docx .pptx .pdf | From headings, paragraphs, lists and tables written in Markdown. Word and PowerPoint with libraries SOVA already has, PDF with the installed Edge, offline and with scripts switched off |
| Excel | .xlsx | `write_spreadsheet`, as now |
| Plain text and data | .txt .md .csv .tsv .json .xml .yaml .toml .ini .log .srt .ics .vcf | Written as it is |
| Web pages, drawings, code and any other text ending | .html .svg .css .py .java and so on | Written as it is, always with a card |
| Never | Whatever Windows runs or that changes its settings, such as .exe .msi .bat .cmd .ps1 .vbs .js .lnk .url .reg, and Office files with macros | Refused in code |
| Not possible | Photos, music, video, zip files | They are not made from text. This would need other tools |

- `create_file` refuses a name that is taken, unless the program asks to replace it. The card shows the name, the kind and the start of the content.
- A file is written beside its place, opened and checked, then moved in, as spreadsheets are today. At most 1 MB of text.
- A .csv cell that starts with `=`, `+`, `-` or `@` is written so that Excel does not run it as a formula, except for plain numbers.
- Tried on 2026-12-26: Word, PowerPoint and PDF were made and read back in a test folder, the PDF in 1.7 s. Hindi text in the PDF could not be read back exactly, so for such text the check of a PDF is weaker.
- **For the user's own requests** ("write a letter as a PDF") the same tools can be used, and so can deleting, but the small model must first learn to choose it and to write the text, and the scored prompts must be run again. That is a piece of work of its own (Call).

**Deleting and replacing.** The user asked on 2026-12-26 what similar apps do:

| App | Deleting | Replacing |
|---|---|---|
| [Claude Cowork](https://claude.com/docs/cowork/safety) | Asks before deleting for good | Not found |
| [Microsoft Copilot Cowork](https://support.microsoft.com/en-us/microsoft-365-copilot/cowork-take-control-actions) | Needs approval | Not found |
| [Google Drive's MCP server](https://developers.google.com/workspace/drive/api/reference/mcp/tools_list/trash_file) | Its tool moves files to the trash, not for good | Not found |
| [MCP filesystem server](https://unpkg.com/@modelcontextprotocol/server-filesystem@2.5.0/README.md) | Always asks, one file or empty folder, no trash, no undo | Overwrites without a copy |
| [Freefall](https://github.com/walidboulanouar/freefall) | Asks before what cannot be undone. A setting turns that off | Not found |
| [Antigravity](https://antigravity.google/docs/permissions/) | Risky commands ask, also in Auto | Auto asks before overwriting files that have no version history |
| [Claude Code](https://code.claude.com/docs/en/checkpointing), [Gemini CLI](https://geminicli.com/docs/cli/checkpointing.md) | Files deleted by a command are not covered by Claude Code's rewind | A saved copy before the AI's edits, to go back to |

Where it went wrong: Antigravity ran `rmdir /s /q` on [a user's whole drive](https://www.theregister.com/2025/12/01/google_antigravity_wipes_d_drive/), past the Recycle Bin. Cursor users [report](https://forum.cursor.com/t/delete-file-protection-doesnt-protect-agent-use-system-commands-to-delete-files/98069) that its delete protection did not cover shell commands. SOVA has no shell, so its one checked tool is the only way to delete.

SOVA takes the strictest part of each (Call):

- **Always a card, in every mode**, with the names, folders, sizes and total. One card covers one exact list.
- **Only to the Recycle Bin.** Before each file, Windows tells SOVA whether it can really go there. If not, for example on a network drive, SOVA refuses and the file stays.
- **No folders**, so that nothing is deleted that the card did not list.
- **Replacing keeps the old version** in the Recycle Bin, named for example "budget (before 2026-12-26 10.15).xlsx". The new file is written and checked first, so a crash leaves the old or the new one, never half of one. For text files the card shows which lines change. For Word, PowerPoint and PDF it warns that the old layout is lost, because the file is made anew.
- **If a file changed after the card was shown**, it is left alone.
- **Undo** brings deleted and replaced files back, if they are still in the bin and have the same content.
- **Limit:** Windows itself removes old files when the bin is full or after a set time, and the user can empty it. Undo then says so.

Tried on 2026-12-26 with test files: recycled, found and put back unchanged on C: and D:. On a network path Windows would have deleted for good, and SOVA's check stopped it. A file too big for the bin was not tried.

- Not offered: apps, browser, history, undo, and sentences for SOVA's own model.
- Changes use the same path as the user's own requests: exact list, saved intent, action, check, undo and crash recovery. In Auto only the click is replaced by the rule in section 3, and the log says "auto". After a crash a card still asks, in every mode.
- `Session.call` lets a new file through without approval today. The mode is therefore checked before that, in one function that every MCP call passes.
- A program's name and words are untrusted. They are cleaned before they are shown, and the card says that the request comes from that program.
- A program cannot approve: approval by MCP elicitation or by an argument is not used.
- **Reading permission** on Balanced belongs to one program and one folder, and is never saved.
- **HTTP** listens on 127.0.0.1 only, and only when a program is connected. Each program has its own random key. Wrong keys, wrong Host names and foreign Origins are refused. The last two are built into the SDK and were tried on 2026-12-26 with version 2.4.1.
- Decision 19 keeps the window off any port. That stays: the new port has no way to answer a card, and a test checks it.

**Limit to state openly:** a harmful program that already runs under the user's Windows account could read the key file. The key stops web pages and other accounts, not malware.

**Another limit:** in Auto, a document with hidden instructions could mislead the connected AI. It could then read other allowed documents, move files or make new ones. The moves can be undone. The reading cannot.

## 6. SOVA uses other servers

- Added only by a click in the SOVA window: a name, and a command or an address. **Off until switched on**, in this order: SOVA shows the exact command or address, the user clicks "Look at its tools", SOVA starts it once and lists them, and the user switches it on. Nothing is started before the first click.
- **A server started by a command is a program with all the rights of the user's Windows account.** SOVA's folder limits do not apply to it. The window says so before the first click.
- If the command, the address, or the name, description or input of any tool changes, the server switches off and the user is asked again.
- The user names the server: "Ask GitHub for my open issues". The model chooses it like any other function, from the list of servers that are switched on (changed on 2026-12-27: Python recognising the name would be a word rule). With no server switched on, the prompt for SOVA's other requests does not change. A separate prompt sees only the user's sentence and the few tools that fit it best. The descriptions of those tools are untrusted text, so Python drops every value the user did not say, as it does for apps.
- **Every call gets a card with the exact values.** The modes do not apply here: SOVA cannot know what a foreign tool does, and its own claim to be "read-only" cannot be trusted. The MCP specification says the same.
- The answer is shown as text from that server. It is never treated as an instruction and never given to the model.
- SOVA stores no passwords or keys for servers. The user can name Windows environment variables that a server may see.
- The history keeps the server and tool names, not the values.

## 7. The window

A third page, **Connections**, beside Settings and History, made from parts that are already approved:

```text
Programs that may use SOVA                         [ Add ]
  Codex          Balanced  v   used 5 min ago        (on)
  Claude         Auto      v   working now           (on)
    ! Risky. This program can read your documents, move files and
      make new ones without asking you. ...

Servers SOVA may use                               [ Add ]
  GitHub         12 tools                            (off)
```

"Add" asks for a name, then shows the text to copy into that program's settings, for stdio or HTTP. SOVA does not edit other programs' settings (Call).

If a part is missing among the approved ones, candidates go into a showcase page first and the user picks. The finished page is added to the showcase in light and dark.

## 8. Approaches

| | For | Against |
|---|---|---|
| **A. Programs reach the running SOVA (chosen)** | One queue, one undo list, one crash recovery | SOVA must be on |
| B. Each program starts its own SOVA | Works while SOVA is off | Several copies change the same files. A queue would need locks between processes |

The user's wish for a queue settles this: A gives it without extra work.

**For a job:** A is a gateway, with one place that checks and orders all requests. B is how most small MCP servers work, and it is right when tools share no data. Also know: Streamable HTTP and stdio, why a server on localhost must check Host and Origin (DNS rebinding), prompt injection, idempotent retries, and the "job ticket" pattern for slow work (HTTP 202 with polling).

## 9. How it is tested

| Check | Target |
|---|---|
| One set of tests, run over stdio and over HTTP | all pass on both |
| Attacks: forbidden paths, a change without a click, a reused or altered approval, unknown tools, `replace`, another program's ticket or key, a flood of cards | 0 get through, in every mode |
| Each cell of the table in section 3 | as written |
| Each kind of new file: made, reopened and compared; every forbidden ending, also hidden ones such as `a.txt.exe` | all right, all refused |
| Deleting and replacing: network drive, a file too big for the bin, a file changed after the card, a crash at each step, undo with an emptied bin | nothing lost without a word, no file deleted for good |
| The Auto warning | visible the whole time Auto is on, in light and dark, and read out by a screen reader |
| Queue: two programs and the user at once, the same file, cancel, a killed client, no answer, a repeated call, a typed request during a change, a crash in the middle | nothing twice, nothing lost |
| Auto in a loop: hundreds of moves in many calls | a card before an undo would be lost |
| Start of the helper | under 3 s |
| HTTP: no key, wrong key, wrong Host, foreign Origin | all refused |
| Servers: never started while off; a changed tool list switches them off | all |
| Requests to other servers, 20 written before tuning | 16 of 20 (Call) |
| Milestone 2 prompts and all existing tests | no worse than now |
| A real program connected on this laptop | needs the user's own Codex or Claude |

## 10. Left to the builder

- `mcp==2.4.1`, locked. It adds 13 packages to what SOVA has, uvicorn among them (counted with `uv pip install --dry-run` on 2026-12-27). It is loaded only when a connection exists, so that SOVA starts as fast as before.
- New modules: one for the server, queue and modes, one for the client. The worker thread stays the only one that touches files and the database.
- **The helper must start fast.** Codex waits 10 seconds by default, and loading all of SOVA once took 13. So `sova mcp` loads only what it needs and starts in under 3 seconds on this laptop. Its standard output carries the protocol and nothing else. The text to copy uses the full path to SOVA's own Python.
- **Storage:** programs with their mode and key, and servers, go in `connections.json` in SOVA's own folder, written only by the SOVA window. `config.toml` stays the place for everything else. This is an exception to decision 28, because `config.toml` is written for hand editing and holds only simple values.
- Card wording and file names.
