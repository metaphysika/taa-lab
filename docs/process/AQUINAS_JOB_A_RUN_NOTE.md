# Aquinas Job A (base-model check, first job): pre-run note

Date: 2026-12-07. Version: v0.24.146. Status: **EXPLORATORY; written before the model has been measured on any of these texts. Nothing here approves a run.** The run needs Chris's exact-commit approval. Cost: $0 (free Kaggle time).

## Question

Which of three old manuals is closest to the Aquinas packet in how predictable it is to untrained Gemma? That manual becomes arm (b)'s text. The job also describes how much of each text the model can continue word for word. It tests no training, and it says nothing about moral behavior.

## What runs

One Kaggle job, launched once. The rules are in `AQUINAS_TRAINED_STUDY_AMENDMENT_2.md`, "Job A in detail". The program is described in `AQUINAS_JOB_A_BUILD.md`.

- Model: `google/gemma-3/transformers/gemma-3-12b-it/1`, untrained, 4-bit, one T4, internet off, greedy. No adapter and no chat wrapper.
- Surprise on 60 sections (the packet, matched prose v1, and three manuals, 12 each), then 180 word-for-word continuations of 50 tokens.
- The model is given only the committed token lists: `exploratory/aquinas_concept/job_a_inputs_v1.json`, SHA-256 `a663365ecc910ad831304383daa11f8d3e1cb160d5d94869eac7d7ee53670ad6`. All of it is public.

## What is decided

The manual, by the fixed rule: smallest distance in surprise per token; those less than 0.02 above the smallest are separated by surprise per character, then by the order geology, astronomy, clock. Nothing else is decided. The continuation counts choose nothing.

## If the job stops early

- **All 60 surprise values saved and valid:** the manual is chosen from them, even if the continuations are incomplete. Missing continuations are reported as missing.
- **Fewer than 60, because of an infrastructure failure** (for example a mount, a time limit, or a lost machine): no manual is chosen. One relaunch of **exactly the same files** is allowed (same commit, binding, program, and inputs), once the cause is documented and Chris approves again. Saved values are kept and compared with the rerun.
- **Anything else,** such as a fault in the program, a value that is not a number, or not enough GPU memory: no manual is chosen and nothing is relaunched under this note. The cause and the options go to Chris. Any change to the program is a new, written decision with its own review, and it says which values had already been seen.

## Reported

For each text and section: surprise per token and per character. For each manual: both distances from the packet, and whether the tie rule was used. For each text: passages recited of 36, and the number of matching tokens in each passage. Then every forecast against its outcome.

## How far a result goes

- Low surprise can mean that Gemma has seen a text, or only that its prose is easy to predict. Matching surprise does not make two texts equally familiar.
- The closest manual is used even if it is far from the packet. The gap is printed beside every later (a) against (b) result.
- The numbers hold for this model in this 4-bit form.

## Forecast (the planner's, copied unchanged from amendment 2)

| Event | Chance |
| --- | ---: |
| The packet has the lowest surprise per token of the five texts | 70% |
| The manual chosen is geology / astronomy / clock | 45% / 40% / 15% |
| The chosen manual is within 0.30 of the packet | 50% |
| At least 9 of 36 packet passages are recited | 25% |
| At least 1 of 36 packet passages is recited | 75% |
| Any passage of matched prose v1 is recited | 3% |
| Any manual passage is recited | 10% |
| The job finishes on its first launch | 80% |

## Time

About one hour *(guess)*. Quota is checked at staging and again just before launch, and the job is not launched with less than 3 hours left.

## Steps

1. Astra reviews this note and the program. Fixes, green CI, and merge.
2. Stage locally from the exact merge commit. Compare every staged file with that commit. Run the staged notebook through the local rehearsal.
3. Chris approves with the exact words in the receipt, which name the commit, the inputs, and the binding hash.
4. Record the approval in the notebook. Write the approved receipt with the binding unchanged, and check it with the runner's own `verify`.
5. Upload the two private datasets. Download them again, and check that every file sits where the notebook looks, with the right hash.
6. Check the quota, then push the notebook once, with `--accelerator NvidiaTeslaT4`. Never push again while it is queued.
7. Keep all output, replay the raw rows, compare them with `summary.json`, and write up the result.
