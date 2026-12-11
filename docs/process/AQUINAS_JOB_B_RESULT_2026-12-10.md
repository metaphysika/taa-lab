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

**Printed only; decides nothing.** If `(B)` were read as `B`, no reply would be invalid, and the model would know 42 (packet), 43 (prose), and 54 (astronomy). All are under 72.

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

The surprise values are about twice those of Job A (2.1 to 2.6), so the planner looked for a fault. None was found. The positions line up with the tokens, and a separate recount gives the same mean for every record. The records are short answers (about 40 scored tokens), and the model would not open them that way: the first answer token alone averages 18 to 23. The first five tokens supply 0.5 of the mean for the packet and the astronomy text, and 1.4 for the prose.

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

Nothing has been trained, so no one has seen what any training does. But any change now is made **after** seeing this result, and would have to say so.

1. **Keep the rule.** Surprise is the only entry check. The study could not say whether a text arm learned its content or only its style.
2. **Amend the reading rule (planner's recommendation).** Read `(B)` as `B` for the untrained model and for every adapter. Nothing would be run again. To keep the bar from dropping, the starting score would stay at the higher figures in the first table (49, 46, and 57), so an adapter must know at least 73, 70, or 81 questions to pass. Every later use would carry the note that the rule was changed after Job B.

The official result above stands either way.

## Limits

- The numbers hold for this model in this 4-bit form, with these prompts.
- A right answer can come from knowledge, from the answer fitting the question by sense, or from luck.
- The items were written by Gemini 4 Neon and read by Claude. No human has checked them all.
