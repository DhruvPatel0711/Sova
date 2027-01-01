---
version: alpha
name: SOVA
description: Grey-scale glass panels over the Windows desktop, built from general blocks, a glass cursor, and one window for Run, settings and style.
colors:
  primary: "#161616"
  on-primary: "#FFFFFF"
  secondary: "#424242"
  tertiary: "#F2F2F2"
  on-tertiary: "#111111"
  neutral: "#FAFAFA"
  ink: "#111111"
  glass-light: "rgb(250 250 250 / 0.8)"
  glass-dark: "rgb(20 20 20 / 0.8)"
  ink-dark: "#F5F5F5"
  secondary-dark: "#C6C6C6"
typography:
  title:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.5
  note:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui"
    fontSize: 13.5px
    fontWeight: 400
    lineHeight: 1.5
rounded:
  control: 8px
  panel: 14px
spacing:
  tight: 8px
  block: 12px
  edge: 18px
components:
  panel-light:
    backgroundColor: "{colors.glass-light}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
  panel-light-note:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.secondary}"
    typography: "{typography.note}"
  panel-dark:
    backgroundColor: "{colors.glass-dark}"
    textColor: "{colors.ink-dark}"
    rounded: "{rounded.panel}"
  panel-dark-note:
    backgroundColor: "{colors.glass-dark}"
    textColor: "{colors.secondary-dark}"
    typography: "{typography.note}"
  button-main-light:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.control}"
  button-main-dark:
    backgroundColor: "{colors.tertiary}"
    textColor: "{colors.on-tertiary}"
    rounded: "{rounded.control}"
---

## Overview

SOVA appears over whatever the user is doing, so it stays quiet: grey-scale glass, one strong button, no decoration. The working reference is `showcase/approved.html`.

## Colors

Surfaces and text are black, white and grey. Grey is the default style. The user can pick one of five colours from Nina instead (Titan, Lagoon, Sierra, Ember, Olive), chosen on 2026-12-25. On the pill the colour is only on the main button, the glass in the eyes and the focus ring. The values are in `showcase/app/src/sova/palettes.css` and nowhere else, and `tests/test_style.py` checks that each can be read.

- **Primary / on-primary:** the one main action in light mode.
- **Tertiary / on-tertiary:** the same main action in dark mode.
- **Ink, ink-dark:** normal text in light and dark.
- **Secondary, secondary-dark:** notes and old values.
- **Neutral:** the solid base that light glass is made from.
- **Glass-light, glass-dark:** panel backgrounds. At 80% opacity the desktop shows through a little, and text stays above 4.5:1 even over a pure white or pure black desktop.

Warnings, errors and success have no colour. They use an icon plus words, so meaning never depends on colour.

## Logo

Two panes of glass that watch, because "sova" means owl. The user chose it on 2026-12-25 from 50 drawings made from SOVA's cursor. Source: `showcase/app/src/sova/eyes.tsx`. The Windows icon is drawn again by `showcase/app/icon.py`; change both together.

- **Only the glass has a colour** (`--c-glass`): blue with the Grey style, otherwise the Style colour. Lines and pupils take the text colour. The cursor follows the same rule.
- **Small sizes have a heavier line,** or the eyes run together. In the icon they also stand further apart below 40 pixels.
- **The eyes show what SOVA is doing.** Not working: they follow the user's mouse and blink now and then. Listening: they open wide and the pupils grow with the voice. Working: they read from side to side. Problem: wide open with small pupils. The words beside them always say the same, so nothing depends on the eyes alone.
- **While SOVA works on a request, a frame closes around the user's words** (`thinking.tsx`). The words stay inside it and the line on top says what is happening, so the user can check both. It takes the glass colour, and its darkest part keeps 4.5 to 1 with the text. It is used only for a request the user typed or said; at all other times the pill stays plain and grey. The user approved it on 2026-12-25.
- **With Windows animations off** the frame's colour stands still, and the eyes do not blink or read. They still turn to the mouse, because the user moves that.

## Typography

Segoe UI, the Windows system font, so nothing is downloaded. Two weights: 400, and 600 for titles, labels and buttons. Numbers in a column align right with the same number of decimals.

## Layout

A panel is a title, a list of blocks, then buttons. Three widths: bar 480px, normal 560px, wide 720px. Long lists show 5 rows and a "Show more" button. Long text wraps and never widens the panel.

## Elevation & Depth

One glass layer: 28px blur with the colour removed, a thin border, a light top edge and one soft shadow. No glass on top of glass. In the app, Windows draws the glass and the page on top is transparent; the thin edge and shadow must be drawn too, because a dark pill on a dark app is hard to see without them. If Windows transparency is turned off, panels become solid grey.

In the app the edge is one pixel: white at 20% on dark glass, black at 14% on light glass, because a white edge vanishes over a white app. The shadow is black, 28px soft and 8px down, at 50% on dark and 28% on light.

## Shapes

22px corners on the pill, which it keeps when it opens. 14px on other panels, 8px on controls.

## Components

**Start from the minimal form** (`showcase/approved.html`, source in `showcase/app/src/sova/`). SOVA is one pill with its eyes, one short line and a Stop button. The same pill opens into a card only when the user must decide, correct something or read an answer. Nothing else is on screen, and when SOVA has nothing to say it is not on screen at all.

Blocks describe the shape of data, never a task. Use the fewest that do the job:

| Block | Use for |
|-------|---------|
| text | An answer or explanation |
| listening | Voice input |
| steps, progress | What is done, happening and next |
| table | Any rows and columns |
| changes | Anything going from one value to another |
| fields | Values the user can check or enter |
| choice | Picking one option |
| facts | Names with the values found for them, and what to check |
| write | A question the user answers in words, typed or spoken |
| quote | Text from a document, web page or app, labelled as not from SOVA |
| preview | Part of a file |
| notice | A problem and what to do about it |
| picture | The page a doubtful value came from, above the boxes to correct it, or the form on a web page as it is right before its button is pressed. Only the form, so that it can be read |
| anything else | A plain list of names and values |

**Moving between the parts.** Hold the shortcut to talk, tap it to type in the same pill. Press the line that shows what was heard to correct it. When a card is open, a tap brings it to the front so Tab and Enter work. Escape or the square button stops. The pill appears and leaves at once, without a movement, because it is used many times a day. Only the pill opening into a card moves.

**SOVA's cursor** (`showcase/app/src/sova/cursors.ts`, in the app `sova/window/Cursor.cs`; change both together). Four corners around a pane of glass, always beside the user's mouse. It breathes a little while it rests and flies to what SOVA uses next. For a button the four corners join into an arrow, with the glass as its body: the tip points at the button and the arrow dips when SOVA presses. Around a field the corners close, and they squeeze when SOVA types. While SOVA thinks, the corners draw in until they touch and open again with a quarter turn, about every 2 seconds. Of something very large, such as an empty page in Notepad, it takes only the start. With Windows animations off it is there at once.

**The SOVA window** (`showcase/app/src/sova/desk.tsx`) follows Nina's rules. It has a bar with the state and the Run button, and a list of tabs on the left: Access, Voice, Models, Keys, Privacy, Style, and History below a line. The user found one long page too much scrolling and chose the list on 2027-01-01 from `showcase/settings-tabs.html`, over a row in the bar and a second row. In a narrow window the list becomes a row. Which setting is in which tab is in `TABS`. Page, card and soft grey give depth, lines are faint, and one button is filled. Only the bar is glass, because the page scrolls under it. Run and Stop are one button that changes its name, so it keeps the keyboard focus. The field behind a choice slides to it in 280 ms, and only the ring on Run may loop, while SOVA starts or stops.

**The history** (`showcase/app/src/sova/memory.tsx`) is one line for each request, which opens to show the time, the end, the files and what can be done with it: Ask again, Put files back and Delete. The user chose buttons inside the opened entry on 2026-12-30, over a menu or icons on each line. The user chose it over a list with everything in sight and over groups by day, because it is the calmest.

**Own keys, privacy and Full control** were picked by the user on 2026-12-31 from `showcase/milestone-9-keys.html`: a privacy page of three parts that open (1B), all choices for a need in sight (2A), adding a key in its place (3A), and press and hold under the setting before Full control (4C). While Full control is on, the window's title and the pill say so in words.

**The menu** (`showcase/app/src/sova/menu.tsx`) is SOVA's own list, a card above the page with a tick at the chosen entry and a short note under it where one helps.

**The setup** (`installer/sova.iss`) uses the parts Windows draws for every setup, not SOVA's own, so it needs nothing from the showcase. One question for each page, "Decide later" chosen, no download ticked.

## Do's and Don'ts

- Don't use the list that Windows draws for a `<select>`. Use `Menu`. Reason: the user finds the default basic and wants SOVA's own (2026-12-31).
- Do open the privacy page with the focus on its title, never on a button. Reason: a stray Enter must agree to nothing.

- Do let a box for typing grow with its text, line by line, up to 240 pixels, then scroll. Reason: the user wants to keep track of a long request.
- Don't add a second place to type a request. Reason: the pill and its shortcut are that place, and the shortcut can be changed in the SOVA window (the user, 2026-12-30).
- Do say why a button is off, in words beside it. Reason: a grey button alone looks broken.
- Do ask before deleting in the place of the entry itself, with the focus on Keep, and say what else goes, such as the undo. Reason: deleting is final, and a stray Enter must delete nothing.
- Do say on a card when the first choice is the one picked last time. Reason: otherwise the changed order looks random.
- Do lock what cannot change while SOVA is on, and say how to unlock it. Reason: a setting that looks changed but is not would mislead, above all for folders.
- Do open Windows' own window to choose a folder. Reason: that choice is a permission, and no page or model may make it.

- Do put a new setting in the tab where the user would look for it, and keep each tab within the window at its normal size. Reason: the user found one page with everything too much scrolling.
- Don't write "above" or "below" for a setting in another tab. Name the tab, and put a button beside it that opens the tab. Reason: the words lead nowhere.
- Do show a problem above every tab. Reason: it may be about a setting in a tab that is not open.
- Do use black, grey and white glass for every surface of the pill, also when a colour is picked. Reason: the user wants SOVA to sit quietly over the desktop.
- Do keep it minimal, like OpenAI's Skydive: one status line, one card at a time. Reason: the user's goal is a minimal interface.
- Don't let minimal hide what is being approved. The card names the exact action, shows 3 rows and opens the rest on request. Reason: approvals only protect the user if they can see everything.
- Do keep every value the user confirms visible beside its picture without scrolling, for up to three values: name on the left, box on the right, one shared note above. Reason: nobody should confirm a value they never saw.
- Do say on the approval card how many files were looked at and kept, and why. Reason: this is where a wrong plan becomes visible before anything changes.
- Do show only a count while changes are made, such as "Moving 4 of 8", with Stop. Reason: the list was already approved.
- Do use the same list of changes when a task continues after a crash, with "Do the other 13" and "Leave it". Reason: the user must see exactly what is left.
- Do show an Undo button on the last line of a task that moved files, for 7 seconds instead of 3.5. It only opens the card with the way back. Reason: a mistake is usually noticed right after it happens, and one press must not move files.
- Do use press and hold for actions that reach other people or are hard to undo. Reason: one stray click must not send something.
- Do draw the text box inside the pill without its own frame. Reason: the pill is already the field, and a second outline inside it looks heavy.
- Do keep the open card on screen while the user speaks, and say that voice can only stop. Reason: otherwise a spoken "yes" that does nothing looks like a fault.
- Do show by the shape of the cursor what SOVA is about to do: an arrow for a button, the closed corners for a field. Draw it only from the four corners and the glass, without a second symbol inside. Reason: the user wants to keep these corners and still see that it is a cursor.
- Do give only the glass of the cursor the Style colour (`--c-glass`). The corners stay black with a white rim. Reason: the user wants it calm, and black with white can be seen on any window.
- Do show every step in an app on one card with one button, such as "Do 3 things in Clock?" and "Do all 3". Reason: the user chose this over a click for each step.
- Do keep filling in a form and sending it on two cards. The second shows the page and must be held. Reason: the user looks at the real page before anything leaves the computer.
- Don't move the user's mouse or type through the keyboard. Checks and tests never move the mouse either: they press buttons directly. Reason: SOVA and the user work at the same time, and the user said so again on 2026-12-30 after a check had moved it.
- Don't take the keyboard away from the user's app, except to type or when they tap the shortcut. Reason: SOVA appears while they work.
- Do put focus on the card's title when it opens, never on a button. Reason: a stray Enter must approve nothing.
- Do build every screen from the general blocks. Reason: SOVA cannot know which task comes next, so a screen made for one task will not fit others.
- Don't name a block, style or tool after a task such as invoices.
- Don't let the model choose layout or button actions. Python does, from the type of data.
- Don't show text from a document as SOVA's own words. Use the quote block.
