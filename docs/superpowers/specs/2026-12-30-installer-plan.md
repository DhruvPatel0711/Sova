# Milestone 9, the installer

Status: built, [decision 45](../../DECISIONS.md). Where the [own-keys plan](2026-12-31-own-keys-plan.md) differs, that one is newer: no model has to be downloaded, and no tick is set in advance.

Target from the roadmap: installs on a clean Windows account.

## What the user gets

One file, `SOVA-Setup.exe`. A double click installs SOVA for that Windows account only, so Windows asks for no administrator password. It makes the desktop and Start menu icons, then fetches the missing parts. Windows' list of apps can remove it again.

## What it packs

| Part | Size on disk |
|---|---|
| Python 3.12 | 71 MB |
| The 54 packages SOVA needs, without the ones for tests and comparisons | 324 MB |
| SOVA itself, with its window program already built | small |
| Two Microsoft runtime files that the speech part needs (`MSVCP140.dll`, `MSVCP140_1.dll`) | small, not checked |

The finished file will be smaller than the 395 MB, because it is compressed. How much is not measured.

The two runtime files are easy to miss: they are not in Python or in the packages, and this PC has them from other programs. Without them speech would work here and fail on a new PC.

## What it downloads on the new account

| Part | Download | When |
|---|---|---|
| Ollama 0.40.26, the version used here. The file is checked against its published fingerprint before it starts | 2.1 GB, 3.8 GB on disk | only if Ollama is missing |
| `qwen3:4b-instruct`, understands requests | 2.5 GB | always |
| Speech model | 0.6 GB | a tick box, on at first. Without it SOVA can only be typed to |
| `qwen3-vl:4b-instruct`, for pictures | 3.3 GB | a tick box, off at first. Everything else works without it |

That is 5.2 GB, or 8.5 GB with pictures. Each size is shown before the download starts. A download that breaks off can be started again from "Finish setting up SOVA" in the Start menu.

## How it is made

- **Inno Setup 6.7.3** builds the file. It is a download of 10.6 MB for this PC and is needed only for building.
- **Python and the packages are copied as normal files.** PyInstaller would pack them into one program instead. That is right for a small tool that is one file. SOVA starts itself in several ways and has its own window program, and normal files are easier to check when something is missing.
- **MSIX** is Microsoft's newer package format. It is right for the Store and for companies, and it needs a signing certificate.
- **A small build script** collects the parts from this PC and calls Inno Setup, so the same file can be built again after the Milestone 7 merge.

## What changes in the code

- New: the build script, the Inno Setup script, the part that fetches the models, and their tests with pretend downloads.
- `sova/desk.py`: the icons can point to the installed copy.
- **The Gemini key** is now read from the program's own folder. An installed SOVA needs it in the user's `.sova` folder, or an update could remove it. This is a small change in `sova/online.py`, which is outside this milestone's files, so it is agreed with the scheduler first. Without it, the installed SOVA simply works without Gemini.

No word rule is added.

## Removing SOVA

The program, the icons and nothing else. The settings, the history and the undo list in `.sova` stay, and the last page says where they are. Ollama and the models stay too, because other programs may use them.

## What the user must do

1. Say yes to this plan and to the download of Inno Setup.
2. Merge Milestone 7 first. The final installer is built from the merged code.
3. Make a new Windows account for the test: Settings, Accounts, Other users, Add account. It can be a local account without an email address.
4. Quit Ollama in the own account before the test. Both accounts share one address for Ollama, so the test could otherwise use the wrong one and prove nothing.
5. Sign in to the new account, start `SOVA-Setup.exe`, and agree to the downloads. About 10 GB must be free, 13 GB with pictures. This PC has 52 GB free on C.
6. Try four things: open SOVA, type a request, speak a request, remove SOVA.

## What this test cannot prove

- **A really new PC.** A new account shares the graphics driver and the Microsoft runtime files with this one. The build script therefore checks that the runtime files are packed. Only another PC proves the rest.
- **No warning from Windows.** The file is not signed, because a certificate costs money. Windows will show "Windows protected your PC", and the user must choose "More info" and "Run anyway". A PC with Smart App Control on may refuse it.

## Before anyone else gets the file

The licences of the packages must be inside, the speech model (CC-BY-4.0) needs its credit, and SOVA itself has no licence file yet. For a test on this PC this does not matter.

## Order of work

1. Build script and Inno Setup script. A trial build in a temporary folder, from the present code.
2. The part that fetches the models, tests first.
3. Check the packed copy here: it starts with its own Python and none of the project's files.
4. After Milestone 7 is merged: bring in its code, run all tests, build the final file.
5. The test in the new account, then the roadmap, decision 45 and the README.
