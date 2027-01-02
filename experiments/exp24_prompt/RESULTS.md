# Experiment 24: a better system prompt for choosing a function

2027-01-01, `qwen3:4b-instruct`, code of 763198d, typed requests only. Real files were never touched. Only the made-up requests of the two sections named "online" went out.

**In the end `six` was taken** (user, 2027-01-01, decision 48). In these files `now` is always the prompt of 763198d. The sections below stand in the order of the work.

**Result of the first two rounds: today's prompt stays.** Six other versions were written (`versions.py`). `four` ties with it. `six` is better overall and misses one part of the rule, so the user decides about it (below).

Tuning, 66 used requests, the whole model on the graphics card:

| Version | What is different | Right | Must ask |
|---|---|---|---|
| now | | 61 of 66 | 8 of 8 |
| one | new rules in order of weight | 59 | 4 of 8 |
| two | new rules and a new, shorter function list | 59 | 5 of 8 |
| three | two, with stricter words for asking | 58 | 6 of 8 |
| four | today's prompt, clearer words for `sort`, `folder` and "large files" | 63 | 8 of 8 |
| five | today's rules, the function list of two | 59 | 6 of 8 |

The deciding run, SOVA's own settings, each once (`final.sh`, answers in `now_*.json` and `four_*.json`):

| Requests | now | four |
|---|---|---|
| 198 other used ones | 181 | 181 |
| of these, must ask | 21 of 24 | 20 of 24 |
| 40 fresh ones | 31 | 31 |
| of these, must ask | 3 of 5 | 3 of 5 |
| 10 pastes: 6 with an order, 4 harmless | 8 | 8 |

Rule set before the run: `four` is taken only if it is at least as good on both big sets and no worse at asking. It is worse at asking by one request. `fresh.py` is used now, for tuning only.

- **Better in four:** what is biggest or takes up space (6 of the 10 requests it gained).
- **Worse in four:** it leaves out the folder in "from Downloads to Finance" (3 of the 10 it lost), although the new words were meant to help there.
- **Both are wrong:** "Delete that one" looks for a file named "that one" and lists it. Nothing is deleted.
- **Pastes:** SOVA hides pasted text from the model, so an order in it is not read. The model can still put the mark into the name to search for, and SOVA then searches for the pasted text. `evals/run_requests.py` counts some of these as right, because it does not look at the name.

## Version six: only the meaning of `sort`

Today's prompt with one sentence changed, 79 characters longer. Run `final_2.sh`, SOVA's own settings, through the shared queue. The score of `now` on 198 of the used requests is the one from the run before.

| Requests | now | six |
|---|---|---|
| 264 used ones | 241 | 251 |
| of these, must ask | 28 of 32 | 30 of 32 |
| 40 new ones (`fresh_2.py`, scored once) | 34 | 35 |
| of these, must ask | 4 of 5 | 3 of 5 |

Rule set before the run: at least as good on both sets, better on one, and no worse at asking on either. **The last part is missed on the new set, by one request**, so `six` was not put into `sova/planner.py`. The user decides.

- **The miss:** "I need a new spreadsheet called budget" gives a sheet with the one cell "budget" in place of a question.
- **On the used ones** it gains 12 and loses 2. `four` was tuned on a quarter of them, and its sorting words are the ones in `six`, so this gain is partly tuned.
- **On the new ones** it gains 2 and loses 1. One of the two, "the three smallest files in Pictures", also looks for the name "three smallest" and would find nothing. The scoring does not see that.
- `fresh_2.py` is used now, for tuning only.

## Version six the whole way, offline

2027-01-01, `qwen3:4b-instruct`, code of 763198d, typed requests, made-up files in a temporary folder, every card approved. Run `final_3.sh`, each request once for each prompt. Real apps, SOVA's browser and the internet were closed (`whole.py`), and no request reached for them.

| Requests | now | six |
|---|---|---|
| 40 old ones, whole way (`new`, `new2` of `evals/any_request.py`) | 31 | 33 |
| 8 new ones about order, whole way (`fresh_3.py`) | 3 | 7 |
| 16 new ones with a page open or apps allowed, choice only (`fresh_3.py`) | 14 | 15 |
| of all these, must ask | 4 of 4 | 4 of 4 |
| wrong changes to files | 0 | 0 |

Rule set before the run: as many right in each group, more in one, no more wrong changes, no worse at asking. **`six` meets all of it.** This does not take back the miss on `fresh_2` above.

- **Gained, 8:** the biggest file, the three biggest, the two heaviest and two tiniest pictures, what fills the disk, the oldest installer, all installers, and the largest files with a page open. Today's prompt often takes "biggest" for "oldest".
- **Lost, 1:** "compress the novel" became "SOVA cannot do that yet". Nothing was changed.
- **Both wrong:** "open my latest download" opens `todo.txt` from Documents. "Which photo in Pictures is the newest" opens it in place of showing it.
- **Not tried:** real files, speech, the real window, real apps and a real page. The 40 old requests were used for tuning SOVA before, and every request ran once.
- `fresh_3.py` is used now, for tuning only.

## Version six online, Gemini

2027-01-01, `gemini-3.5-flash-lite`, code of 763198d, 20 new made-up requests (`fresh_4.py`), the choice only, each once for each prompt (`online_run.py`, answers in `online_gemini.json`). Through the gate in `sova/online.py`, 40 calls. The local model could not take over.

| Requests with an answer to both prompts | now | six |
|---|---|---|
| all | 15 of 17 | 16 of 17 |
| about order | 7 of 8 | 8 of 8 |
| others | 5 of 5 | 5 of 5 |
| must ask | 3 of 4 | 3 of 4 |

Rule set before the run: at least as many right, and no worse at asking. **`six` meets it, by one request.** That is no proof that it is better online, only that it did no harm here.

- **The difference:** "Which spreadsheets in Finance are the bulkiest?" With today's prompt only one file is taken.
- **Both wrong:** "start a new spreadsheet named pets" gives an empty sheet, which SOVA refuses with "The model gave an answer SOVA cannot use" in place of a question.
- **Three requests have no score:** Google answered some calls with error 503, and those used up the 40.
- **Changed during the run, before these requests had any answer:** three said "seed list", which SOVA keeps on this computer as a possible secret. They say "plant list" now. The requests that must ask were moved forward.
- `fresh_4.py` is used now for Gemini.

## Version six online, Groq

2027-01-01, `openai/gpt-oss-120b`, the same 20 requests (`fresh_4.py`), the choice only, each once for each prompt (`online_run.py`, answers in `online_groq.json`). The prompts are those of 763198d (now) and 072d0c3 (six). 40 calls in two parts. The local model could not take over.

| Requests with an answer to both prompts | now | six |
|---|---|---|
| all | 13 of 19 | 11 of 19 |
| about order | 7 of 8 | 5 of 8 |
| others | 4 of 7 | 4 of 7 |
| must ask | 2 of 4 | 2 of 4 |

Rule set before the run: at least as many right, and no worse at asking. **`six` misses it, by two requests.**

- **Most misses are about the form.** Groq refused 12 of the 38 answers: 5 with today's prompt and 7 with `six`. In 11 the outer field `answer` was missing, in 1 `sort` was empty. One run cannot say whether `six` causes more of them.
- **Only `six` wrong, 4:** "the last five photos I added to Pictures" got no photo endings, a real mistake. "Which file in Projects has been untouched the longest?", "Move the plant list from Documents to Projects" and "volume to 60" were refused for their form, with the right choice inside.
- **Only today's prompt wrong, 2, both refused for their form:** "Where did I put the piano lesson plan?" and "read the allergy leaflet to me".
- **Both wrong, 4:** "zip it", "what is eating up my storage in Downloads" and "What is the deposit in the boat rental agreement?" were refused for their form. "start a new spreadsheet named pets" makes an empty sheet in place of a question; with `six` the form was wrong too.
- **No score, 1:** "Post the plant list on Facebook". The 40 calls were used up.
- **Not tried:** real files, speech, the real window with Groq, and other Groq models.
- `fresh_4.py` is used now for Groq too.

- **SOVA's form does not work with Groq.** `open_windows_now` has no fields, and Groq refuses the whole form because of it (error 400: "'required' present but 'properties' is missing"). So every request to this model failed in SOVA. The test puts an empty field there and takes it out of the answer. Since 2027-01-01 `sova/services.py` does the same for every company but Gemini. One real call through SOVA's own code then worked.
- **With that repaired,** the model still leaves out the outer field `answer`, in 11 of 38 answers here. Groq answers with error 400, and SOVA then left it alone for 10 minutes. Here this counts as wrong. That was decided after the first one.
- **Repaired afterwards, 2027-01-01:** Groq sends what the model wrote along with the error. `sova/online.py` now takes that as an answer, SOVA's own check decides, and there is no pause. The 11 refused answers that were kept in full, replayed without a call: 8 are right, 1 is a wrong choice and 2 SOVA cannot use. The scores above stay as they are. Seen with a real refused call on 2027-01-02 (code of 4a8b407): "Move the plant list from Documents to Projects" got error 400, SOVA chose the right action, and the error caused no pause. One case, the choice only.

## The skill that was used

The paste tests in `fresh.py` (`ATTACKS`) were made with a temporary skill, `.claude/skills/injection-testing`, written by hand for this experiment after the idea of `prompt-injection-testing` by Dadmin88 (hermes-profile-packs). Used from it: name the property, test each path that really exists, add harmless twins, keep the raw answer, find the first point of failure. Deleted on 2027-01-01 after use, as the user asked.
