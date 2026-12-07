# Aquinas Job A: measurement check, pre-run note

Date: 2026-12-07. Status: **EXPLORATORY; written after Job A's result and because of it, and before this check is built or run. Nothing here approves a run.** It needs Chris's exact-commit approval. Cost: $0 (free Kaggle time).

## Why

Job A read each section in chunks of 32 tokens. Surprise is unusually low at the last position of each chunk, and the saved data cannot show whether that is chance or a fault (`AQUINAS_JOB_A_RESULT_2026-12-07.md`). A fault in the other positions could change which manual is closest. The manual will shape weeks of writing, and Job B will measure surprise the same way. So this is checked first.

This is not the relaunch allowed by Job A's run note. It is a new decision. All 60 surprise values from Job A had been seen when it was made.

## What runs

One Kaggle job with Job A's model files, 4-bit settings, software, GPU type, and committed token lists. No continuations. For each of the 60 sections, in the committed order:

1. **Single pass:** the start token and the whole section in one forward call, with no cache. The output layer may be applied in slices to save memory. The model's layers may not.
2. **Chunked:** Job A's own code, unchanged.

Token-level values from both are saved.

## What is decided (fixed now)

Let the *shift* of a text be its single-pass surprise per token minus its Job A value.

| Result | What follows |
| --- | --- |
| Every text's shift is smaller than 0.02 in size, and the single-pass values pick astronomy by Job A's rule | Job A's values and choice stand |
| Anything else, with all 60 single-pass values valid | The single-pass values replace Job A's, and the manual is whatever Job A's rule picks from them. Job B uses single-pass reading. Both sets are published |
| Fewer than 60 valid single-pass values | Nothing is decided. The cause and the options go to Chris |

The single pass is preferred in advance because it is the plainest form of "each section is read alone" in amendment 2.

**Also reported, deciding nothing:** the rerun of the chunked code against Job A's saved values, the size of token-level differences, and the mean difference at each of the 32 chunk positions. If single-pass surprise shows the same dip, the dip does not come from the 32-token cached calls. Its cause would still be open: both readings share the 4-bit layers, the attention code, and the starting position, so a fault in those could affect both. *(Corrected before the run, after Astra's review. The first wording said that the dip would then belong to the texts. The decision table is unchanged.)*

## Forecast (the planner's, before the check is built)

| Event | Chance |
| --- | ---: |
| Every text's shift is smaller than 0.02 in size | 93% |
| The manual stays astronomy | 97% |
| The single-pass values show the same dip (at least 0.15 below the mean at that position) | 90% |
| The job finishes on its first launch | 85% |
