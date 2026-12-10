# Aquinas Job B (base-model check, second job): what it still needs

Date: 2026-12-10. Version: v0.24.160. **DRAFT PLAN for Chris; approves no run.** Rules: amendment 2, "Rules for Job B, fixed now", and amendment 5, section 7.

## What Job B is

Before anything is trained, the untrained Gemma model answers the same questions that the trained models will answer later. Its scores are the starting line. Without them, a good score after training could be something the model already knew. Job B trains nothing, and it uses only public material. It cannot change the training text.

## What exists and what does not

| Piece | State |
| --- | --- |
| Held-out records, 96 per arm | Drawn (`matching_table.py`). Final once Chris settles the matching question |
| Outlines, writers' folders, and form checkers for the three kinds of items | Done and frozen |
| Programs for the four answer orders, the mixing, and the overlap and form checks | Done and tested |
| Recall questions: 120 for each of the three texts | **Not written** |
| "Was it right?" items: 60 | **Not written** |
| Rejected-view statements: 37 pairs | **Not written** |
| Exact prompt and reply form for each kind of item, and what counts as an invalid reply | **Not decided** |
| Scorer, and its tests on made-up models (always A, always first or last, earlier or later of two, random, and invalid turned valid) | **Not built.** Amendment 2 requires these tests before approval |
| The Kaggle program | **Not built,** but Job A's can be reused for loading, surprise, staging, and receipts |
| Run note with a forecast | **Not written** |

## Steps

Order changed after Fable's opinion (2026-12-10).

1. **Build the scorer and its made-up-model tests,** and fix the exact prompts and reply forms. The same forms will be used after training.
2. **Write the items.** Five fresh Neon writers, as amendment 2 says: three for recall, one for the "was it right?" items, one for the statements.
3. **Check the items.** A program compares them with the training text. A fresh reader settles what it flags, and another looks for questions whose form gives the answer away. A failed item is replaced, never a training record.
4. **Settle amendment 12** (matching, passes over the text, and leaving citation labels out of the surprise check). The held-out draw is final then. Steps 1 and 2 need not wait for it.
5. **Build the runner** and rehearse the whole job offline. It saves surprise for every token, so that labels can be left out without another run.
6. **One independent review** of the program, the prompts, and the run note. The forecast is written first.
7. **Chris approves the exact commit.** Then one free Kaggle run, with the internet off.

The job asks for 1,440 recall replies (360 questions in four orders), 60 and 74 short replies, and surprise on 288 records. About 1 to 2 hours on one T4 *(guess)*. Cost: $0.

## Reader and writer quota, counted before any is used

| Work | Jobs | Runs on |
| --- | ---: | --- |
| Item writers | 5 | Gemini (Neon) |
| Replacements | 0 to 3 | Gemini (Neon) |
| Form and overlap readers | 3 to 5 | Claude Sonnet |
| Review of the program | 1 | Claude Fable |

That is 5 to 8 Gemini jobs and no GPT jobs. **One change of rule is needed:** the writer package keeps form and overlap readers off Claude, because Claude wrote the training text. Here the items come from Neon, so a fresh Claude reader does not check its own family's work on the form check. On the overlap check it would compare Neon's items with Claude's text. The change saves 3 to 5 Gemini jobs and would be written into amendment 12.

## What the result can decide

- **Recall** can serve as a learning check only if, for every text, the untrained model knows at most 60% of the questions and at most 5% of its replies are invalid.
- **Surprise** can serve as one if every arm has at least 72 held-out records. All three have 96.
- **If neither can be used,** work stops before Freeze 0.
- The other two kinds of items only set starting points.

## After Job B, before Freeze 0

Still to build: the neutral format dose, the practice episodes of (c) and (d) with their principle sentences (one Sonnet writer), the full matching table, the public pilot items (two answer formats and 50 general questions), and the manifest. None of this needs a GPU.
