# Aquinas trained study, amendment 14: reading a recall reply in parentheses

Date: 2026-12-10. Version: v0.24.163. Status: **EXPLORATORY; approves no training or test run.** What is not named here stands.

**Timing.** Chris chose this after seeing Job B's result, and because of it. Nothing has been trained, so no adapter's answers have been seen. **Job B's official result does not change:** under the rule fixed beforehand, recall is barred, and surprise alone is the entry check (`AQUINAS_JOB_B_RESULT_2026-12-10.md`).

## 1. Why

All 120 invalid recall replies in Job B were a letter in parentheses, such as `FINAL: (B)`. The question shows its options as `(B)`. In no text did the model know too much. Without recall, the study could not say whether a text arm learned content or only style, and style alone could pass the surprise check.

**Against it.** The run note had named this exact form and its consequence. Setting aside an outcome that was foreseen is a bad habit. So the change is narrow, its limits are fixed here, and every use of it says what happened.

## 2. The rule

1. **Reading.** For recall questions only, a last line of `FINAL: (X)`, with one letter A, B, C, or D in one pair of round brackets, is read as that letter. This holds for the untrained model and for every adapter. The first reading's allowances (a final period, or bold marks) stay. Every other form stays invalid. **There is no further loosening, whatever the adapters write.**
2. **Can recall be used?** Amendment 2's limits are applied again to Job B's saved replies under this reading: at most 72 of 120 known, and at most 24 of 480 invalid, in every text. They are met: 42 (packet), 43 (prose), and 54 (astronomy) known, and none invalid.
3. **Starting scores and pass lines.** The starting scores stay at the higher figures of the first reading. The pass line is still 24 questions (20 points) above them. An adapter's invalid reply counts as wrong.

| Arm | Starting score | Must know | Gain over the same reading of the untrained model |
| --- | ---: | ---: | ---: |
| (a) packet | 49 | 73 | 31 |
| (b) astronomy | 57 | 81 | 27 |
| (b2) prose | 46 | 70 | 27 |

4. **Controls.** The same questions are answered by the adapters of the same seed that were taught another content: (b) for (a) and for (b2), and both (a) and (b2) for (b). These are amendment 2's comparison arms. Each control must know fewer than the pass line, and the taught adapter must know at least 12 more *(guess)* than each. A control's invalid reply counts as **right,** so that bad formatting in a control cannot help a pass. If a control is missing, the adapter does not pass.
5. **What a pass does.** It removes the words "content not separately shown" for that adapter, and nothing else. Surprise stays the entry check. Recall neither admits an adapter nor drops one.
6. **A whole arm.** A result about an arm loses those words only if every usable adapter of that arm in the comparison passes. Otherwise the words stay, with the count that passed.
7. **Label on every use:** "reading rule amended after Job B; the fixed rule barred recall." The score by the first reading is printed beside it.

The worker items and the statements keep the first reading. None of their replies was invalid.

## 3. What was decided by whom

Chris chose option 2 of the result page, which holds points 1 to 3, 5, and 7, and the control with its margin of 12. Claude Fable had proposed the control. The planner then filled in what the option left open: which adapters are the controls, how a control's invalid reply counts, what a missing control means, and point 6. Each of these makes a pass harder, never easier.

## 4. Limits

- A pass shows that the adapter answers more of these questions than one taught something else. That fits learning the content. The questions can partly be answered by sense, so it does not prove it for any single question.
- (a) and (b2) teach the same claims, so recall cannot tell which of the two texts taught them.
- The margin of 12 is a guess, not a calculation.
