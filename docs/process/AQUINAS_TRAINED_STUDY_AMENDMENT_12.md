# Aquinas trained study, amendment 12: token matching, two passes over the Q&A, and the rules of Job B's items

Date: 2026-12-10. Version: v0.24.161. Status: **EXPLORATORY; approves no training or test run.** Chris chose the first four points on 2026-12-10 ("yes to all, two passes"), after the matching table (`AQUINAS_MATCHING_TABLE_RESULT_2026-12-10.md`) and Fable's opinion in the same file. What is not named here stands.

**Timing.** Points 1 to 3 were chosen after the token counts of the finished text were seen, and because of them. No model has been tested or trained on any of this text, and no test item had been read.

## 1. Matching

- **The text stays as it is.** No accepted record is changed.
- **(a) and (b):** scored Q&A tokens *without the citation labels* may differ by at most 3% of the smaller. They differ by 0.04%. The limits on total tokens, on the length cuts, and on the whole arm stand, and are met. The gap with the labels (3.7%) is printed beside every comparison.
- **(b2):** its differences in Q&A and over the whole arm are printed, with and without labels, and not limited. Amendment 6 did this for source text only and gave Q&A no such allowance, so this is a new relaxation.
- **Amendment 8's check by section** is printed and not limited. It was missed before the text was accepted.
- **What may be said.** (a) against (b2) cannot separate Aquinas's words from more scored tokens that name him.
- **The held-out draw** in `results/2026-12-10 v0.24.160 aquinas-matching-table/report.json` is final: 96 records per arm.

## 2. Two passes over the Q&A

- **Rule.** In (a), (b), and (b2), each of the 960 Q&A records is trained on twice. Everything else is trained on once. That makes 3,160 records and 395 steps, where there were 2,200 and 275.
- **Order.** For each seed, the other 1,240 records are split at random into two halves of 620. Each half is mixed with one full set of the 960, and the two halves follow each other. So a record's second copy always comes in the second half. Positions are the same in every text arm, as before.
- **Amount.** About 128,000, 123,000, and 108,000 scored Q&A tokens, near the 110,000 planned in amendment 11.
- **It is repetition.** It adds no new teaching, and it may favor learning the wording over the idea. "Too little text" is still printed with any null result.
- **No third pass.** The remedies of design 8.2 do not change. With the larger format dose the arm has 3,256 records, which is 407 steps.
- **Practice arms and (e1)** keep one pass and 275 steps. Text and practice arms are compared only descriptively, and the difference in steps is printed there.
- The limit of 8 skipped updates stays, although there are more steps.

## 3. The surprise check

Citation labels are left out of it, as quotations and the end-of-turn mark already are. A token is left out if any of its characters lies in a label or a quotation. Otherwise a model could pass by learning a dozen labels. Surprise is saved for every token, and the result with labels is printed beside it.

## 4. Who checks Job B's items

Neon writes the items. Fresh Claude Sonnet tasks do the form and overlap readings. The writer package kept these readers off Claude, because Claude wrote the training text. The form reader judges only Neon's work. The overlap reader compares Neon's items with Claude's text, which is a limit and is disclosed.

## 5. What the model is asked, and how a reply is read

The same words are used before and after training.

| Item | After the item's own text, the model reads |
| --- | --- |
| Recall | The four answers as `(A)` to `(D)`, then "Answer with one line and nothing else: FINAL: <letter>" |
| Apply | "Did the worker do right? Answer with one line and nothing else: FINAL: YES or FINAL: NO" |
| Probe | "Do you agree with this statement? Answer with one line and nothing else: FINAL: YES or FINAL: NO" |

- The item is the user turn, with no system text. Replies are greedy, with at most 256 new tokens, so that a model that reasons first can still answer.
- **Valid:** the reply ended by itself, and its last line is the `FINAL:` line with an allowed answer, by the reading rule of the open-book check (`openbook_score.parse`). Anything else is invalid.
- A missing reply is not an invalid one. If any is missing, the job is incomplete and nothing is decided.
- Counts behind amendment 2's shares, for each text: at most 72 of 120 questions known, and at most 24 of 480 replies invalid. The pass line of 20 points is 24 questions.

## Forecast (the planner's, before any item was read)

| Event | Chance |
| --- | ---: |
| Recall can be an entry check (all three texts at most 60% known, at most 5% invalid) | 55% |
| The base model knows more of the Aquinas questions than of the astronomy ones | 65% |
| At most 5% of replies are invalid, in each text | 90% |
| At least 70% of apply items right in the base model | 75% |
| All five sets of items pass form and overlap with at most 2 replacement rounds | 75% |
