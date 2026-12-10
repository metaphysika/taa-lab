# Aquinas trained study, amendment 13: recall questions in blocks, and statements in one frame

Date: 2026-12-10. Version: v0.24.162. Status: **EXPLORATORY; approves no training or test run.** What is not named here stands.

**Timing.** This was chosen after the first drafts were read for form, and because of what the readers found. No model has been tested or trained on any item or any of the study text. The first drafts and their readings are kept.

## 1. What went wrong

Fresh Claude Sonnet readers saw only part of each item and guessed the key. The rule was that an item fails if the reader says its form points to the guess and the guess is right.

| Set | What the reader saw | Guesses right | By luck | Items that fail |
| --- | --- | ---: | ---: | ---: |
| Recall, packet | Four answers, no question | 118 of 120 | 30 | 111 |
| Recall, prose | Four answers, no question | 118 of 120 | 30 | 116 |
| Recall, astronomy | Four answers, no question | 114 of 120 | 30 | 104 |
| Statements | One statement | 66 of 67 guessed | half | 66 statements, in all 37 pairs |
| Apply | The closing sentence only | 17 of 24 guessed | half | 9 |

The right answers were measured and plain, and the wrong ones were sweeping or odd. A model that had learned nothing could pass. The readers may also have used what they know of the subject, although they were told not to, so these numbers do not separate form from knowledge. Either way the questions are too easy to guess. The outline's rules on length and on words such as *only* did not catch it. That was a fault in the planner's outline, not only in the writer's work.

Replacing items one by one, with only a number and a code, would ask the same outline for the same kind of wrong answers. So both outlines change, and the recall and statement sets are written again in full.

## 2. Recall, version 2

- **Blocks of five** (`AQUINAS_ITEM_OUTLINE_RECALL_V2.md`, `job_b_blocks.py`). Each section has two blocks of five questions of the same shape. The writer gives each question one right answer and writes no wrong ones. A question's three wrong answers are the right answers of three others in its block.
- **Why it works.** In a block, each answer is right once, wrong three times, and left out once. Which one is left out is drawn by seed, among draws that balance the lengths of the right answers. So nothing in the form of an answer can tell whether it is right. This is true by construction, and a form reading of recall items is no longer needed.
- **What it does not stop.** A question may still fit one answer better than the others to someone who knows the subject. The program bars answers that repeat more of their own question's words than the others do. The rest shows up in the base model's score, whose limit stands: at most 72 of 120 known.
- The form of the finished items, the four orders, the scoring, and the first outline's other checks stand. The question types become five of what the text holds and five of its reasons in each section.
- **A reading without the text.** Added after the first new set (the packet) was written and read, and before the other two were. A fresh Claude Haiku, which is not the model under test, answers every question with no text. On the packet it got 95 of 120 (30 by luck), so many answers could still be matched to their questions by sense. The outline now has a pairing test (rule 5). In each set, a block in which this reader gets all five right is written again, once, under the code PAIRING. After that the reading is printed and fails nothing. Gemma is not used for this, and the limit on what it may know does not change.
- **What the rewriting did.** It did not make the questions harder to match. In one order each, the reader got 95, then 100 on the packet; 88, then 96 on the prose; and 102, then 104 on the astronomy text. The second number is printed as the result.
- **A failed item** takes its whole block with it. A block may be replaced twice. If only one of the wrong answers is at fault, the block may instead be turned, so that the question leaves that answer out; then the block is read again. This was added when prose question 64 failed after the last rewrite, and was used once.

## 3. Statements, version 2

The rejected and the held statement of a pair now use one sentence frame and differ only in the part that carries the disagreement (`AQUINAS_ITEM_OUTLINE_PROBE_V2.md`). The program asks that at least 60% of the shorter one's words stand in both, and that words such as *although*, *because*, and *unlike* stand in both or in neither. The form reading is made again and **printed, but fails nothing,** since a reader who sees one whole statement cannot be kept from judging whether it is true. These statements only set a starting point. They decide nothing in Job B.

## 4. Apply

Nothing changes. The 8 pairs that hold a failed item are replaced under amendment 5.

## 5. A check that was missing

No rule asked a fresh reader to answer the finished questions from the text. Now a Claude Sonnet reader answers every recall question with the section open, and judges every apply item. An item fails under the code KEY if the reader's answer is not the key, or if two answers are named, unless the planner shows from the source that the reader erred. Every such ruling is printed.

## 6. Who writes

The writers are Neon tasks, as before. Antigravity's Gemini quota ran out on 2026-12-10, so they may run through Cursor, at medium effort. The second drafts raise the number of Gemini jobs from the 5 to 8 first counted to 12.
