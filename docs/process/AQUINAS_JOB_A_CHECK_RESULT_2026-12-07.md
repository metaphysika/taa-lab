# Aquinas Job A measurement check: result

Run: 2026-12-07 20:38 UTC (2:38 pm Central), v0.24.147, commit `3c92b13c`. EXPLORATORY. $0. Rule and forecast, fixed before the check was built: `AQUINAS_JOB_A_CHECK_NOTE.md`.

## Decision (fixed rule, unchanged)

**Job A's values and choice stand.** The manual for arm (b) is astronomy: Dolmage, *Astronomy of To-day* (1910), `manual_astronomy_v1.txt`. It is no longer pending.

| Text | Job A, per token | Single pass, per token | Shift | Single-pass distance from packet |
| --- | ---: | ---: | ---: | ---: |
| Packet | 2.1466 | 2.1462 | −0.0005 | |
| Matched prose v1 | 2.0773 | 2.0775 | +0.0002 | 0.069 |
| **astronomy** | 2.1777 | 2.1771 | −0.0006 | **0.031** |
| clock | 2.6453 | 2.6453 | +0.0000 | 0.499 |
| geology | 2.6474 | 2.6472 | −0.0002 | 0.501 |

The rule allowed shifts smaller than 0.02. The largest is 0.00064. The single-pass values pick astronomy by the same rule.

The job finished with all 60 single-pass and 60 chunked readings, in about 15 minutes by its log. By the planner's launch record (`launch_record.txt`), it was pushed once, as version 1, and the quota rose by 0.25 hours. The job's own output cannot show those two facts.

## Reported, deciding nothing

- **The rerun of Job A's chunked code gave exactly the same values** for all 53,123 tokens.
- **Single tokens differ between the two ways of reading, but the differences cancel.** The mean size is 0.033 per token, the largest is 1.58, and the mean difference is −0.0002. The largest shift of any one section is 0.010 (`packet-05`).
- **The dip is in both readings.** At the last position of each chunk, mean surprise is 2.097 chunked and 2.098 in a single pass, against means of 2.344 and 2.344. The largest mean difference at any of the 32 positions is 0.004.

So the dip does not come from the 32-token cached calls. Its cause is still open. It could be chance or the make-up of the texts at those positions. The two readings share the 4-bit layers, the attention code, and the starting position, so this check cannot rule out a fault in those.

## Forecast check

| Event | Chance given | Happened? |
| --- | ---: | --- |
| Every text's shift is smaller than 0.02 in size | 93% | Yes |
| The manual stays astronomy | 97% | Yes |
| The single-pass values show the same dip (at least 0.15 below the mean) | 90% | Yes (0.245 below) |
| The job finishes on its first launch | 85% | Yes, by the launch record |

## Limits

One model in one 4-bit form, on one GPU type. The check compares two ways of reading the same texts. It says nothing new about how familiar the model is with them.

## Next

Step 2 of amendment 2: two separate readers make the illustration register for the packet, the matched prose, and the astronomy manual. Job B may keep the chunked reading. That is a choice of method: this check used Job A's sections, not the held-out restatements that Job B will score.

Evidence: `results/2026-12-07 v0.24.147 gemma3-12b-none r1 aquinas-job-a-check 3c92b13c/`. `summary.json` is the job's own output. `score.json` is the local replay, which reproduces it and adds the comparison with Job A.
