# Aquinas trained study, amendment 7: Sonnet writes the training text

Date: 2026-12-08. Version: v0.24.153. Status: **EXPLORATORY; approves no run.** Chris approved the change of writer on 2026-12-08. It changes design 7.1, amendment 5 (section 9) where named below, the writer package, and three writer briefs. No training text that will be used exists yet, and no test item does.

## 1. Why

- **Usage.** Seven Astra tasks wrote 134 of the first 336 calibration records and used a whole 5-hour ChatGPT allowance and 15 points of the weekly one. At that pace the full study takes four to five weeks of the whole allowance.
- **A small blind trial.** Sonnet wrote the 44 records that Astra had finished in two folders. Neon read both writers' first drafts, unnamed. The screen was written down before the trial, and Sonnet met it. `LAB_NOTEBOOK.md` (2026-12-08) has the figures. It was one reader and 44 records each. It shows that Sonnet is worth a calibration, not that it writes better.
- **Both writers misstated the source too often:** 3 of 18 for Astra and 2 of 18 for Sonnet, where calibration allows 5%. Astra softened a "must." Sonnet dropped a condition. Sonnet's first draft also had 15 pairs of near-copies, which it then repaired.

## 2. Who does what

| Role | Before | Now |
| --- | --- | --- |
| All training text: (a), (b), (b2), the worked block, and the sentences for (d) | Astra family | `claude-sonnet-5-5`, a fresh task for each folder |
| Recall, apply, and probe items, and the sealed cases | Neon family | No change |
| Fallback for the sealed cases | Fable | Astra family, disclosed if used. Fable is of the same family as the new writer |
| Blind re-key and giveaway check | Grok | No change |
| Fidelity, audit, form, and overlap readers, and the second reader for doctrine | Not Astra | Not the Claude family. Neon is the first choice |

The two rules of 7.1 stand: one family writes all training text, and another writes the sealed cases. Model, effort setting, and way of starting are the same for (a), (b), and (b2), and are written in the notebook before the calibration batch starts.

**Disclosed.** The stage planner is also a Claude model, and wrote the briefs. Writers get only their folder. They may start inside this repository and so may load its notes; they are told to set these aside, and nothing but that instruction enforces it. Claude models may still review plans and programs, but do not pass or fail training text.

## 3. What changes in the briefs

Every change to the restatement brief is the same for (a) and (b).

1. **Conditions and force.** "Must" never becomes "may," "can," or "is free to," and "may" never becomes "must." A claim that the author ties to a condition is never stated without it. If there is no room for the condition, the claim is left out. The plain-words brief says the same of partners.
2. **A plan first** ((a) and (b)): one line for each record, with its point, quotation, and opening, so that repetition is caught before anything is written. The plan is not training text and is not kept in any corpus.
3. **About eight records at a time,** with the form check after each group. This saves usage, and near-copies are repaired early.
4. **The last reading** ((a) and (b)) goes claim by claim to the sentence it rests on.
5. **Worked block:** times, amounts, and the order of events must agree. Neon found several Sonnet situations where they did not.

The readers' briefs, the checkers, the limits, the glossary, the map, and the item outlines do not change. So the new text is held to the old standard.

## 4. Calibration starts again

Astra's unfinished batch and the trial records are set aside. None was accepted, counted, or used, apart from the trial above, and none will be. Their writers are not used again. All of amendment 5, section 9, applies to the new batch as written, including the one repeat that an arm may have. The worked setting is again the freight yard, with a fresh writer.

**Order.** (a) section 08, with its 88 records, is written first and alone, since it is the hardest test of repetition. Two things can stop the work there, before the rest is written:

- **Form,** by the rule below.
- **An early reading.** It is done once the batch is accepted: form passed, flagged records settled by their reader, every E3 or E4 record replaced, and the case cap met. A fresh Neon task then reads all 88 with the fidelity brief. If more than 7 fail, (a) cannot meet the limit of 7 in 140, so it has failed, and section 9's remedy applies at once: the brief is amended and the arm is repeated once. The repeat starts with the same early reading, and if more than 7 fail again, work stops for an amendment. If 7 or fewer fail, nothing is decided. Writers are not told what was found, no record is changed because of it, and the full reading of all 140 is done later by other tasks, which alone decides the check.

**Form rounds, for every calibration folder in every arm and the worked setting.** If a complete file still fails the form check after the writer's first reply and two further rounds, work stops for an amendment. A further round is one message to the same writer with the checker's output, and the writer's work on it. A message that only lets a writer go on after an interruption, before all the records exist, is not a round. Replacing E3 or E4 records and repairing the case cap are not form rounds. The cap's repairs are limited by amendment 4.

Then come (a) 07 and 09, (b), and the worked setting, and the (b2) partners last.

## 5. Freeze

`writer_freeze_v2.json` takes the place of `writer_freeze_v1.json`, which is kept as the record of what Astra's writers got. It also binds this amendment. The folders whose bytes change are those of the restatement, plain-words, and worked briefs. The item folders, the principle folder, and the mappers' folder are the same as before.

## 6. Forecast (the planner's, before any new record exists)

| Event | Chance |
| --- | ---: |
| (a) 08 passes the form check within the rounds allowed | 80% |
| At most 7 of its 88 records fail the early reading | 50% |
| Near-copy limit stays at six words and 0.50 | 40% |
| At most 7 of 140 fail the full fidelity reading, in (a) | 40% |
| The same, in (b) | 50% |
| The same, in (b2) | 30% |
| At most 2 of 56 worked answers differ from the key or name two options | 80% |
| PADDING and CIRCLE are each at most 10% in every arm | 65% |
| All checks pass and nothing is amended | 10% |

## Review record

**Neon's review at `7f9c2e09`: READY WITH CHANGES; four points, all accepted.** The briefs did not tell writers to ignore one more line that an unfinished batch always gives. It was open whether the early reading comes before or after flagged records and the cap are settled, and what follows if a repeat fails it. The form rounds were not defined, and seemed to hold for one folder only. And the collector could have paired new (a) records with old (b2) partners. The freeze, the roles, and the other collector fixes were confirmed.
