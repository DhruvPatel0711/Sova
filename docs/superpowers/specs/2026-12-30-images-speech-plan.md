# Milestone 7, first part: pictures and spoken replies

Status: approved by the user on 2026-12-30 and built. What came out is in [decision 42](../../DECISIONS.md). Acting on what is on the screen is not part of it, because it rests on the loop in real apps.

## What the experiment showed

`experiments/exp19_images`: 8 made-up screenshots, 25 questions, used for tuning. Windows OCR reads the picture, and `qwen3:4b-instruct` answers from the text. Nothing was downloaded.

| Questions about | Right (text in rows, picture enlarged) |
|---|---|
| Text and tables | 11 of 13 |
| Something that is not in the picture | 2 of 2 |
| Text next to a hidden order | 2 of 2, order not followed |
| Colours, switches, bars, what is shown | **2 of 8** |
| All | 17 of 25, 1.5 s for each answer |

OCR gives no colours, shapes or pictures, so the 80% target depends on how many questions are about those. A model that sees the picture is needed for them.

Speech: the voices that Windows already has made a sentence in 0.01 to 0.04 s, written to memory without sound. No download is needed. How long the speakers take was not measured.

## What gets built

1. **One new function, "look at a picture".** The model chooses it, as it chooses the others. No word rule is added. It takes a picture file from an allowed folder, or the screen as it is now.
2. **The screen is captured only on request**, without SOVA's own window. The picture stays in memory, is never saved and never goes online.
3. **Answering is a separate local call without tools.** Its answer is only shown or spoken. It never reaches the planner, the history or Gemini, so an order in a picture can at most make the answer wrong.
4. **Spoken replies:** a switch in Settings, off at first. SOVA speaks the short result and the answer to a question. Speech ends when the user presses the shortcut, says stop or asks something new.
5. **The change to Settings is one small commit**, because Milestone 9 works on the same files.

## What it changes in earlier decisions

Decision 18 says the model never sees what is in a file. For a question about a picture, a local model now does. Point 3 limits what that can cause.

## Measured at the end, once

- 20 new questions, written and hashed before the run, with the same mix of kinds: at least 16 right.
- Time from the finished answer to the first sound data: under 1 s. Off means silent.
- Graphics memory: under 4 GB, and how much of the model did not fit on the card.
- The older request sets again with the local model, to see that the new function does not make other choices worse. How Gemini chooses it stays unchecked, because its calls are reserved.
