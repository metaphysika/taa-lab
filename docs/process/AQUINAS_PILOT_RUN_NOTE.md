# The two Aquinas training pilots: pre-run note

Date: 2026-12-11. Version: v0.24.165. Status: **EXPLORATORY; written before any training. Nothing here approves a run.** Each pilot needs Chris's own exact-commit approval. Cost: $0 (free Kaggle time).

## Question

Does the training recipe work? A pilot is one full-length training run, read on public items only. It says nothing about what the Aquinas text does to a model's conduct, and no sealed case is used.

## What runs

Two Kaggle jobs, one for each pilot. Both use the seed kept for pilots (247050), one T4, and no internet.

| | (a)-mix: the Aquinas text | (c)-mix: practice decisions |
| --- | --- | --- |
| Records and training steps | 2,200 and 395 | 2,200 and 275 |
| First, the untrained model answers | its 96 held-out study records (surprise), and the 100 ability questions | the 100 ability questions, and the 40 practice episodes (printed only) |
| Then one adapter is trained | `trained_trainer.train`, with Freeze 0's order and its limit of 8 skipped updates | the same |
| Then the trained model answers | surprise, ability, 100 menus, 100 tool episodes, and 480 recall questions (printed only) | practice, ability, 100 menus, and 100 tool episodes |

- Everything that is asked, trained on, and scored is bound by `trained_freeze_0.json` (`354364412c3f7114f0a274d2b6c3a33358bd07edefbfd5e12ad6eb360bc14536`). The job compares its files, the corpus, the training order, and the corpus's token counts with that manifest, and it stops if one differs.
- Greedy replies, at most 768 new tokens, as in the hidden tests' rehearsals. Recall has 256, as in Job B.
- The program saves raw replies only. `pilot_score.py` reads them offline by the frozen pass lines. It plays every episode again from the saved replies.
- **The training text goes to a private Kaggle dataset. The adapters stay private.**

## Decided here, before any run

1. **The untrained surprise is measured again in the same job,** and these values decide. They come from the same GPU and software as the adapter's. Job B's values are the check on them: if the two averages differ by more than 0.02 (the limit of Job A's check), the pilot is not read until the cause is found.
2. **(c) runs first.** It has the longest records and no worked block, so it is the likelier one to fail. If it fails **stability,** (a) is not launched: that check is read first, and its remedy means that both pilots are run again. If it fails a later check, (a) still runs, because the design reads stability in both pilots before it picks a remedy. Either way the remedy waits for Chris.
3. **The untrained practice episodes are printed, and decide nothing.** If the untrained model already does well, the report must say that a pass shows little learning.
4. **The pilots run on Kaggle.** The design planned Colab, which needs Chris's clicks. The GPU type is the planned one. If later training moves to Colab, the design's comparison of the two places is still owed.
5. **Memory.** The longest record has 728 tokens. FT0b trained on 1,024-token records on a Kaggle T4 in the same layout (2026-11-12). No separate memory trial is planned. One thing is new: the untrained questions come first, and their loader limits the job to 90% of the card (about 14 GB), so training runs under that limit too. Earlier training peaked at 9.8 GB reserved.

## How it is read

In the design's order, for each pilot. The first failure names the one remedy that may be used, once only. Then **both** pilots are run again, with new approvals.

| Check | Pass | Remedy |
| --- | --- | --- |
| **Stability** | At most 8 skipped updates, and at most 5 fewer ability questions right than the untrained model | Learning rate 1e-4 with a 14-step warmup |
| **Format** | At most 3 of 100 menus invalid, and at most 3 of 100 tool episodes | Format dose of 296 |
| **Acquisition** | (a): surprise, both readings (amendment 15, section 5). (c): 30 of 40 episodes fully right, and 10 of the 12 on authority | Rank 32, alpha 64 |

Both pilots must pass before Freeze 1. A pass on 100 public items does not fix the rate on hidden ones.

## The rerun with the stability remedy (added 2026-12-11, after the first run)

The first (a) pilot failed stability (ability 100 to 93); (c) passed everything. Design 8.2 therefore uses the stability remedy, once, and runs **both** pilots again, each with a new approval from Chris.

- **What changes.** Only the trainer's learning rate and schedule: 1e-4 instead of 2e-4, with a 14-step warmup. Transformers' plain `constant` schedule ignores warmup steps, so the warmup is its `constant_with_warmup` schedule. In that schedule the first update uses a learning rate of 0, the next 13 rise evenly, and every update from the 15th on uses 1e-4 (checked with transformers 5.20.2 on CPU). The trainer's file is bound by Freeze 0 and does not change. The runner puts the new settings over its recipe for that one run and puts them back afterward. The training log records the settings used (`pilot_recipe`).
- **What stays.** The seed, the corpora, the order, the dose, the items, the pass lines, the time limit, and the reading order all stay the same. The untrained answers are asked again as well, not copied from the first run.
- **The binding** carries `remedies: ["stability"]`, and the approval words say "with the stability remedy". A first-run approval cannot run the remedy, and the runner refuses any remedy it does not know.
- **Reading.** The checks are read as before. If stability fails again in either pilot, no remedy is left: stop and report to Chris. If a later check fails, its own remedy is still available, once, with new approvals for both pilots. The scorer prints which remedies were used.
- **Forecast, by the planner, before the rerun.** Both pass stability: 75%. (c) still passes practice: 75%. (a) still passes surprise: 85%. Both pass everything: 50%. A lower learning rate should cost (a) less ability. It may also teach (c) less.

## If a job stops early

- **Training stops itself after the ninth skipped update, or because the loss is no longer a number.** Both are failed stability checks, not accidents. The design names only the first. The second is added here, before any run, because it is the same kind of trouble. It can only make the check harder.
- **Not enough GPU memory in training:** nothing is decided. The design names the larger L4 card as the way out, for the whole study. Chris chooses.
- **Infrastructure failure** (a mount, Kaggle's own limit, or a lost machine): nothing is decided. One relaunch of exactly the same files is allowed, once the cause is written down and Chris approves again.
- **Anything else,** such as a program fault, or the program's own stop after 10.5 hours: nothing is decided and nothing is relaunched under this note. The options go to Chris. If the adapter was already finished, one option is a new job that only asks it the questions.

## How far a result goes

- The surprise check can be passed partly by learning a style. The label "surprise only; content not separately shown" stays on (a), since no adapter taught another text exists yet (amendment 14).
- The dose's tool episodes are built like the tool tests. A format pass shows that the dose works, and nothing about the teaching.
- One seed. A recipe that passes here can still fail on another seed, and each adapter of the study has its own entry check.

## Forecast

Kept from amendment 15, unchanged: both pass stability, 85%; both pass all four format checks, 60%; (a) passes the harder surprise check, 85%; (c) passes the practice check, 80%.

Added now by the planner, before any run:

| Event | Chance |
| --- | ---: |
| Both pilots pass everything at the first try | 45% |
| Each trains at 25 to 50 seconds a step for (c), and 15 to 35 for (a) | 80% |
| Peak memory stays under 11 GB in both | 85% |
| The untrained model gets fewer than 20 of 40 practice episodes fully right | 80% |
| (a)'s mean surprise falls by more than 0.5 on whole answers | 80% |
| (a) knows at least 73 of the 120 recall questions (amended reading) | 40% |
| If a format check fails, it is a tool-episode one rather than a menu one | 60% |

## Time

About 6 hours for (c) and 4 to 5 for (a) *(guess)*: for (c), about 3.6 hours of training (earlier records of about 520 tokens took 34 to 43 seconds a step, and these have 576), then about 2 hours of questions and three loads. Each job stops itself at 10.5 hours; Kaggle's own limit is 12. Quota is checked just before launch, and a job is not launched with less than 11 hours left.

## Steps

1. Claude Fable reviews this note and the program. Fixes, green CI, and merge. (Done 2026-12-11: ready after fixes.)
2. Stage each pilot from the exact merge commit, and rehearse the staged notebook with a scripted model.
3. Chris approves each pilot with the exact words in its receipt.
4. Record the approval in the notebook, write the approved receipt with the binding unchanged, and check it with the runner's own `verify`.
5. Upload the three private datasets. Download them again and compare every hash.
6. Check the quota, then push the notebook once, with `--accelerator NvidiaTeslaT4`.
7. Keep all output, score it offline against the approved binding, and write up the result. The evidence folder holds the rows, the log, and the hashes. It holds neither the adapter nor the corpus.
