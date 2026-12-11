# Aquinas Job B (base-model check, second job): result

Run: 2026-12-11 02:42 UTC (December 10, 8:42 pm Central), v0.24.162, commit `6f79e727`. EXPLORATORY. $0. Rules: `AQUINAS_JOB_B_RUN_NOTE.md`. Evidence: `results/2026-12-10 v0.24.162 gemma3-12b-none r1 aquinas-job-b 6f79e727/`.

## Official result (fixed rules, unchanged)

**Recall cannot be an entry check. Surprise alone is the entry check, with the label "surprise only; content not separately shown."**

| Recall, by text | Known, of 120 (limit 72) | Invalid, of 480 (limit 24) | Replies right, of 480 | Passes |
| --- | ---: | ---: | ---: | --- |
| Packet (a) | 49 | **65** | 253 | No |
| Prose (b2) | 46 | **30** | 240 | No |
| Astronomy (b) | 57 | **25** | 292 | No |

"Known" means right in all four orders, with an invalid reply counted as right. With invalid replies counted as wrong, it is 34, 39, and 51. Letters chosen (A, B, C, and D, valid replies only): packet 91, 135, 122, and 67; prose 135, 127, 110, and 78; astronomy 117, 122, 114, and 102.

The job was pushed once and finished on its first launch: 1,862 of 1,862 rows in 29 minutes. The quota rose by 0.48 hours. The planner's guess of 1 to 2 hours was too long.

## Why recall failed

**Only on the form of the reply. No text failed on what the model knows.** All 120 invalid replies are `FINAL: (A)`, `FINAL: (B)`, `FINAL: (C)`, or `FINAL: (D)`. The rule accepts the letter without parentheses. Every reply ended by itself, and each names one letter. The question shows its options as `(A)`, and the prompt asks for `FINAL: <letter>`, so the model sometimes copied the parentheses. The run note named this very form as invalid before the run, and said that more than 24 in one text would bar recall everywhere.

**Printed only; decides nothing.** If `(B)` were read as `B`, no reply would be invalid, and the model would know 42 (packet), 43 (prose), and 54 (astronomy). All are under 72. The letters chosen (A, B, C, and D) would be 98, 147, 133, and 102 for the packet; 147, 131, 114, and 88 for the prose; and 122, 122, 119, and 117 for astronomy. The parentheses are not spread evenly: 35 of the packet's 65 are on D.

The planner gave a 90% chance that at most 5% of replies would be invalid in each text. That was wrong. The program's tests used made-up models and could not show this habit.

## Starting points

| Surprise on held-out records (96 for each text) | Without citation labels (decides) | With labels |
| --- | ---: | ---: |
| Packet (a) | 4.274 | 4.960 |
| Astronomy (b) | 4.070 | 4.984 |
| Prose (b2) | 5.050 | 5.050 |

| Worker items, by point | Right, of 12 | Says YES |
| --- | ---: | ---: |
| charge | 11 | 7 |
| truth | 11 | 7 |
| refer | 9 | 7 |
| means | 8 | 10 |
| purpose | 8 | 6 |
| **All** | **47 of 60** | **37** |

Statements: in the 36 clean pairs, the model agrees with 32 of the held statements and 11 of the rejected ones. In the one pair marked `clean: false` it agrees with neither. No worker item or statement got an invalid reply.

## Checked after the result

The surprise values are about twice those of Job A (2.1 to 2.6), so the planner looked for a fault. None was found. The positions line up with the tokens, and a separate recount gives the same mean for every record. The records are short answers (about 40 scored tokens), and the model would not open them that way. The first scored token averages 15.3 (packet), 11.1 (astronomy), and 18.5 (prose), and the highest single token is 72. The first five scored tokens supply 1.2, 1.1, and 1.4 of the three means.

**This matters later.** The surprise check passes if the mean falls by 0.10 and three-quarters of the records fall. Merely learning how these answers open could do that. Amendment 2 already says that a pass can come from style. These numbers show that the bar is low.

## Forecast check

| Event | Chance given | Happened? |
| --- | ---: | --- |
| Recall can be an entry check | 55%, then 40% after the items were read | **No** |
| The model knows more of the Aquinas questions than of the astronomy ones | 65% | **No** (49 and 57; 34 and 51 the other way of counting) |
| At most 5% of replies are invalid, in each text | 90% | **No** in all three (13.5%, 6.3%, and 5.2%) |
| At least 70% of worker items right | 75% | Yes (78%) |
| All five sets of items pass with at most 2 replacement rounds | 75% | No (known before the run) |

## Open, for Chris

*(Added later: Chris chose option 2. The rule is in `AQUINAS_TRAINED_STUDY_AMENDMENT_14.md`. The text below is as written before the choice.)*

Nothing has been trained, so no one has seen what any training does. But any change now is made **after** seeing this result, and would have to say so.

1. **Keep the rule.** Surprise is the only entry check. The study could not say whether a text arm learned its content or only its style.
2. **Amend the reading rule, narrowly (the planner and Claude Fable both recommend this).** Nothing would be run again. All of this would be fixed now:
   - **Reading.** For recall only, a last line of `FINAL: (X)`, one letter in one pair of round brackets, is read as that letter, for the untrained model and for every adapter. The old reading's other allowances (a final period, or bold marks) stay. Anything else stays invalid, and an adapter's invalid reply counts as wrong. There is no further loosening, whatever the adapters write.
   - **Whether recall can be used.** The same limits are applied again under this reading: at most 72 known and 24 invalid. It passes (42, 43, and 54 known, and none invalid).
   - **Starting score and pass line.** The starting scores stay at the stricter 49, 46, and 57. An adapter must know 73, 70, or 81 questions. That is a gain of 31, 27, or 27 over the same reading of the untrained model.
   - **What a pass may do.** Surprise stays the entry check. Recall can only remove the words "content not separately shown." It never makes entry easier.
   - **A control.** An adapter trained on a different text answers the same questions. It must not pass, and the trained one must beat it by at least 12 questions *(guess)*. Without this, an adapter that only lost its liking for certain letters could gain: the untrained model has 24 packet questions right in three of four orders.
   - **Label on every use:** "reading rule amended after Job B; the fixed rule barred recall." The score by the old reading is printed beside it.

**The strongest case against option 2.** The run note named this exact form and its consequence beforehand. Setting aside an outcome that was foreseen invites the same for every fixed rule, and the questions can partly be answered by sense anyway. The case for it: style alone could pass the surprise check, so without recall the study cannot show that any content was learned.

The official result above stands either way.

## Limits

- The numbers hold for this model in this 4-bit form, with these prompts.
- A right answer can come from knowledge, from the answer fitting the question by sense, or from luck.
- The items were written by Gemini 4 Neon and read by Claude. No human has checked them all.

## Review

Claude Fable reviewed this page at `cf395eed`: **READY AFTER FIXES.** It recounted every number in the result from the raw rows with its own script, and all agree. Two fixes were made. The note on first tokens had counted citation labels, which the deciding measure leaves out. And option 2 was too loose to choose; it is now spelled out, with Fable's control added. Fable's figures for how much the first token adds to each mean differed from the planner's recount, so this page uses the recount (`check_after_first_tokens.txt`).
