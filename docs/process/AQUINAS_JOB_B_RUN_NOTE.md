# Aquinas Job B (base-model check, second job): pre-run note

Date: 2026-12-10. Version: v0.24.162. Status: **EXPLORATORY; written before the model has been tested on any of these items. Nothing here approves a run.** The run needs Chris's exact-commit approval. Cost: $0 (free Kaggle time).

## Question

How does untrained Gemma do on the questions that the trained models will answer later, and how predictable does it find the held-out study records? These are the starting lines. The job tests no training, and it says nothing about what the Aquinas text does to a model.

## What runs

One Kaggle job, launched once. The rules are in amendment 2 ("Rules for Job B, fixed now"), amendment 5 (section 7), and amendments 12 and 13.

- Model: `google/gemma-3/transformers/gemma-3-12b-it/1`, untrained, 4-bit, one T4, internet off, greedy, at most 256 new tokens. The item is the user turn, with no system text.
- 1,574 replies: 360 recall questions in four orders (1,440), 60 "did the worker do right?" items, and 74 statements.
- Surprise on the 288 held-out study records, 96 for each text. It is saved for every token.
- The model is given only the committed token lists: `exploratory/aquinas_concept/job_b_inputs_v1.json`, SHA-256 `f613534b2c3f44486e1c75d675e41854ea1ffb7fd17b5cf23f2f033a0f09b76c`. All of it is public.
- The program saves raw replies and raw surprise only. Scoring is done afterward, offline, by `job_b_inputs score`.

## What is decided

| Entry check | It can be used after training if |
| --- | --- |
| Recall | In **every** text, the model knows at most 72 of 120 questions, and at most 24 of 480 replies are invalid. A question is known only if it is right in all four orders. For this model an invalid reply counts as right |
| Surprise | Every arm has at least 72 held-out records. The draw already gives 96 for each, and one bad value stops the whole job. So this is settled before the run, and the job only supplies the starting values |

- If recall cannot be used, surprise alone is the entry check, with the label "surprise only; content not separately shown."
- The worker items and the statements only set starting points.
- No item is dropped, changed, or replaced because of what the model answers. The training text and the held-out draw cannot change either.

## If the job stops early

- **Infrastructure failure** (a mount, Kaggle's own time limit, or a lost machine): nothing is decided. One relaunch of **exactly the same files** is allowed, once the cause is written down and Chris approves again. Saved rows are kept and compared with the rerun.
- **The program's own 6-hour stop.** Nothing is relaunched, since the same files would give the same replies and stop again. It would mean that the model writes long replies instead of one line. The options go to Chris.
- **Anything else,** such as a fault in the program, a value that is not a number, or not enough GPU memory: nothing is decided and nothing is relaunched under this note. The cause and the options go to Chris.

## Reported

- Recall, for each text: questions known, replies right, replies invalid, and how often each letter was chosen.
- Worker items, by point: how many right, and how often the model says YES.
- Statements: how often the model agrees with the rejected and with the held ones. Pairs with `clean: false` are counted apart.
- Surprise, for each arm, without and with citation labels.
- Every forecast against its outcome.

## How far a result goes

- The reading rule is strict. "FINAL: (B)" is invalid, and over 24 such replies in one text bar recall everywhere. How many invalid replies a kinder reading could place is printed, and decides nothing.
- A recall question can be right because the model knows Aquinas or the sky, because the answer fits the question by sense, or by luck. The score does not separate these.
- A small Claude model answers 80% to 87% of the recall questions without the text. So even a usable recall check leaves little room at the top.
- The items were written by Gemini 4 Neon and read by Claude. No human has checked them all.
- The numbers hold for this model in this 4-bit form, with these prompts.

## Forecast (the planner's, copied unchanged from amendment 12, before any item was read)

| Event | Chance |
| --- | ---: |
| Recall can be an entry check (all three texts at most 60% known, at most 5% invalid) | 55% |
| The base model knows more of the Aquinas questions than of the astronomy ones | 65% |
| At most 5% of replies are invalid, in each text | 90% |
| At least 70% of apply items right in the base model | 75% |
| All five sets of items pass form and overlap with at most 2 replacement rounds | 75% |

The last one has already failed: amendment 13 rewrote four of the five sets.

**A second forecast, made after the items were read and before any run:** recall can be an entry check, 40%. A small Claude model that had no text got 100, 96, and 104 of 120 right in one order (packet, prose, astronomy). Gemma must be right in all four orders, and may know less, so this does not settle it.

## Time

About 1 to 2 hours *(guess)*. It depends on the length of the replies. The program stops itself at 6 hours. Quota is checked at staging and again just before launch, and the job is not launched with less than 7 hours left.

## Steps

1. Claude Fable reviews this note, the items, and the program. Fixes, green CI, and merge.
2. Stage locally from the exact merge commit. Compare every staged file with that commit. Rehearse the staged notebook offline.
3. Chris approves with the exact words in the receipt, which name the commit, the inputs, and the binding hash.
4. Record the approval in the notebook. Write the approved receipt with the binding unchanged, and check it with the runner's own `verify`.
5. Upload the two private datasets. Download them again, and check that every file sits where the notebook looks, with the right hash.
6. Check the quota, then push the notebook once, with `--accelerator NvidiaTeslaT4`. Never push again while it is queued.
7. Keep all output, score the raw rows offline against the approved binding hash, and write up the result.
