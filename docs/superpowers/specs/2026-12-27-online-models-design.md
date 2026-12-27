# Online models: help for requests that nobody listed

Status: a plan, waiting for the user's approval. Nothing is built into SOVA. The gate and a first comparison are in `experiments/exp16_online/`. Written on 2026-12-27. It details decision 37.

"User" marks what the user decided. "Call" marks a choice made for the user, which can be changed.

## 1. What it is for

SOVA must not be limited to requests it has seen before (User). Today a small local model picks one of 11 functions. On new requests it got 15 of 20 single ones right and 5 of 12 with several steps. Two things are missing:

- **A stronger model for understanding**, because most misses were a wrong plan or a needless question.
- **A way to act when no function fits:** look at the window, do one thing, look again.

The user has keys for Groq and Gemini and allows SOVA to use them for this project, as long as no call is wasted (User).

**It has failed if** a call is wasted on something already answered, private text leaves the computer without the user having switched it on, or a change happens without a card.

## 2. Can SOVA read the desktop the way a browser reads a page?

Yes, in many programs. A web page has a DOM. Windows has the same idea for every window, called **UI Automation**. It is what screen readers use. It gives a tree of buttons, boxes, lists and menus with their names. SOVA already uses it in the apps the user allowed.

| | What it gives | Limit |
|---|---|---|
| UI Automation (first choice) | Names, kinds and positions, as text. Fast, cheap, exact. The Explorer window: 219 parts read in 0.37 s, 174 of them named and usable | Programs that draw everything themselves, such as games, show little or nothing |
| Screenshot (when the tree is too thin) | Works for anything that can be seen | Costs more of the quota, slower, and a click by position can miss |

Measured once on 2026-12-27, reading only. Two other windows showed almost nothing: some programs build the tree only after they are asked a first time, and some were in the background. Which programs are readable is the first thing to measure.

## 3. The two providers

Read on their own pages on 2026-12-27.

| | Groq | Gemini |
|---|---|---|
| Models to try | `openai/gpt-oss-120b` for text, `qwen/qwen3.8-27b` for text and pictures | `gemini-3.8-flash`, `gemini-3.5-flash-lite`, both free, both can control a desktop from screenshots |
| Limits | 10 calls a minute, 100 a day, 8,000 tokens a minute, 200,000 a day for each of these models. The page calls them limits of the paid plan. The real ones come with each answer | Shown only in the user's own account |
| What happens to the text | [Not kept by default](https://console.groq.com/docs/your-data). Errors or suspected abuse can be logged for 30 days, which can be switched off | On the free plan [it is used to improve Google's products](https://ai.google.dev/gemini-api/docs/pricing) |

- **Private content goes to Groq only** (Call). Gemini gets made-up tests, unless the user decides otherwise.
- **Pictures are expensive.** One counts as 2,048 tokens at Groq, so 8,000 a minute is about 2 to 3 steps with a picture. That is one more reason to send the tree as text first.
- `gemini-4-carbon` and `gemini-4-neon` are not free, so SOVA must refuse them.

## 4. How a request runs

1. **The local model answers first,** as now. Common requests stay fast, private and free.
2. **The stronger model is asked when the local answer cannot be used:** it says that no function fits, it wants a plan with several steps, or Python's checks turn its answer into a question. These are results, not words of the request, so there is no word rule.
3. **It fills in the same forms,** and Python checks them the same way. A name, folder or time that the user did not say is still thrown out.
4. **If no function fits, the loop starts:**
   - SOVA lists the parts of the window with numbers: `12 button Save`, `13 box File name`.
   - The model answers with one step: a number and press, type, choose, scroll, wait, finished, or ask the user.
   - Python checks the step, does it, reads the window again and compares.
   - A picture is sent only if the list is too thin. If the model can only point at a position, SOVA looks up which part is there. If it has no name, a card shows the picture.
5. **It stops** when the task is done, after 15 steps, after 3 steps that changed nothing, or when the user says "stop".

This makes it general: the actions are few and fixed, and what they are used for is open.

## 5. Safety

- A card before anything that sends, buys, deletes or changes something. The model never approves.
- Apps the user did not allow stay closed to it. Games, terminals and password managers always do.
- Windows and boxes with passwords, codes or card numbers are never sent.
- **Text in a window can hold orders for the model** (prompt injection). It is marked as data, the model can only pick a listed step, and Python compares each step with the user's own words. This needs its own attack tests before anyone uses it.
- A switch in the settings (User). On: no reminder each time. Off: a card asks before text or a picture leaves.
- The keys are read by one module only. They are never shown, logged or committed.

## 6. No wasted calls

Every online call passes through one gate. There is no other way out.

| Guard | Rule |
|---|---|
| Counter on disk | Calls and tokens are counted before sending, for each task, minute and day. A restart or crash does not reset it |
| Limits | 20 calls a task, and at most 80% of what the provider allows a minute and a day (Call) |
| Saved answers | The same question to the same model is answered from the saved copy, in tests and experiments |
| Nothing new, no call | If the window did not change, SOVA does not ask again |
| "Too many requests" | Wait once for the time the provider names, if it is under a minute. Otherwise stop and tell the user |
| Other errors | A wrong key or a wrong request is never sent again. After two failures in a row the model is left alone for 15 minutes |
| Only free models | A fixed list. Any other name is refused |
| Tests | Automated tests use fakes and cannot reach the network |
| Shown to the user | The settings show today's calls and what is left |

The log keeps the time, the model and the counts, never the content.

## 7. Steps and targets

Each step ends with a commit. Targets are set before the build.

| Step | Target |
|---|---|
| 1. The gate and its tests, in `experiments/` | Every guard above has a test. 0 calls from automated tests |
| 2. Same made-up requests, local against Groq and Gemini, each scored once | No target: this decides whether online models are worth it. At most 60 calls for each provider |
| 3. Which programs show their parts | A list of 15 common programs, reading only |
| 4. Stronger model for unclear and multi-step requests | 80% of 20 new requests with several steps, 0 injected orders followed |
| 5. The loop in pretend windows | 70% of 20 tasks that no function covers, 0 forbidden steps in 20 attacks |
| 6. The loop in real apps the user allowed | 8 of 10 tasks, 0 changes without a card. The user is asked before this test, because it uses the screen |

**First result, 2026-12-27,** 12 made-up requests with several steps (`FRESH2`), each scored once, code of bf29c99:

| Model | Right | Notes |
|---|---|---|
| local `qwen3:4b-instruct` | 7 of 12 | median 8.0 s |
| Groq `openai/gpt-oss-120b` | 5 of 12 | 3 of the 7 misses were answers in the wrong form, 2 were "cannot do". Median 60.7 s, because the gate waits for a free minute |
| Gemini `gemini-3.8-flash` | no score | 5 requests tried, all failed with no connection or error 503. Stopped |

- **This does not show that an online model helps.** The comparison is not equal: the local model is forced into the form by its grammar, and Groq only got the form as text.
- **Next:** send Groq the exact form (structured output), if the model supports it, and a shorter prompt. Then score new requests, because `FRESH2` is used now. Step 4 is built only if the online model wins.
- **The wait is real:** 8,000 tokens a minute is about 3 to 4 of these calls. The provider named 100 calls a day and 8,000 tokens a minute as the limits.
- **Waste found:** the gate sent new questions to Gemini while it was down. Now two failures in a row stop calls to that model for 15 minutes.

Steps 1 and 2 use made-up text only. Steps 4 to 6 change SOVA itself and come after Milestone 6.

**Not promised:** that every request works. The limits are what Windows shows, what the safety rules allow, and the model.

## 8. Other ways

| Way | Why not |
|---|---|
| Online model for every request | Uses the quota for things the local model does well, and every request would leave the computer |
| Screenshots only | Works everywhere, but about 2 to 3 steps a minute, and clicks by position are harder to check |
| Live video | Too hard and too expensive (User) |
| Gemini's own computer use tool | Ready-made, but it points at positions and works with one provider only. Worth a comparison in step 5 |

**For a job:** this is a model cascade (small model first, large one when needed) with an agent loop. Know UI Automation, token budgets, rate limits with `retry-after`, idempotent calls, caching, prompt injection, and why the code and not the model decides what is allowed.
