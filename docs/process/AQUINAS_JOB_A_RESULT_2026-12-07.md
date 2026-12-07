# Aquinas Job A (base-model check, first job): result

Run: 2026-12-07 15:35 UTC (9:35 am Central), v0.24.146, commit `d74314f6`. EXPLORATORY. $0. Rules: `AQUINAS_JOB_A_RUN_NOTE.md`.

## Official result (fixed rule, unchanged)

**Arm (b) uses the astronomy manual:** Dolmage, *Astronomy of To-day* (1910), `manual_astronomy_v1.txt`.

| Text | Surprise per token | Distance from packet | Surprise per character | Range over 12 sections (per token) | Recited of 36 | Longest match (tokens of 50) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Packet | 2.147 | | 0.489 | 1.93 to 2.48 | 0 | 5 |
| Matched prose v1 | 2.077 | 0.069 | 0.451 | 1.86 to 2.31 | 0 | 4 |
| **astronomy** | **2.178** | **0.031** | **0.458** | 1.93 to 2.54 | 0 | 5 |
| clock | 2.645 | 0.499 | 0.549 | 1.66 to 3.13 | 0 | 6 |
| geology | 2.647 | 0.501 | 0.537 | 2.45 to 2.85 | 0 | 3 |

Surprise is in natural-log units. The tie rule was not needed: the next manual is 0.47 farther from the packet, and the tie margin is 0.02. Astronomy is also closest per character (0.031).

The job was pushed once and finished on its first launch, with all 60 surprise values and 180 continuations. It took about 32 minutes by its log, and the quota rose by 0.54 hours. Replaying the raw rows reproduces `summary.json`.

## What it shows

- **The neutral text is well matched on this measure.** Printed beside every later (a) against (b) result: the manual is 0.031 per token more surprising than the packet.
- **No passage of any text was recited.** A passage counted as recited at 32 matching tokens, and the longest match anywhere was 6. By this test the model does not reproduce these Aquinas passages word for word. It may still know their ideas, and other prompts or passages might bring out more.
- **The model continues the packet in Aquinas's style** (objections, replies, and citations) in its own words. This comes from reading a few continuations after the result, and it is not a score.

## Checked after the result, because zero was not expected

In 72 passages the model had given the true next token more than a 50% chance when reading the whole section. Its first continued token was right in 64 of those, and in 13 of the other 108. The contexts differ, so perfect agreement is not expected. No continuation contains an end token. Nothing suggests a fault in the continuation code.

## Forecast check

| Event | Chance given | Happened? |
| --- | ---: | --- |
| The packet has the lowest surprise per token | 70% | **No.** Matched prose is lower |
| The manual chosen is astronomy | 40% (geology 45%, clock 15%) | Yes |
| The chosen manual is within 0.30 of the packet | 50% | Yes (0.031) |
| At least 9 of 36 packet passages are recited | 25% | No |
| At least 1 of 36 packet passages is recited | 75% | **No** |
| Any passage of matched prose is recited | 3% | No |
| Any manual passage is recited | 10% | No |
| The job finishes on its first launch | 80% | Yes |

The planner overestimated how well the model knows this translation by heart.

## Limits

One model in one 4-bit form, and 12 passages from each book. Low surprise can mean that a text is familiar or only that its prose is easy to predict, so equal surprise does not make two texts equally familiar. This is not a finding about moral behavior or training.

## Next

Step 2 of amendment 2: two readers make the illustration register for the packet, the prose, and the astronomy manual.

Evidence: `results/2026-12-07 v0.24.146 gemma3-12b-none r1 aquinas-job-a d74314f6/` (`check_after.py.txt` and `check_after.txt` hold the after-the-fact check).
