# Good-habit training test: dry-run launcher build spec (2026-11-29)

Written by Claude (good-habit stage thread). This is the second build piece. It follows `GOOD_HABIT_BUILD_SPEC_2026-11-29.md` (sections 1–10 stay in force) and Fable's third review of PR #227 at `b38e9af1` (READY TO MERGE, with should-fix items N1–N3 for before the dry run; `FABLE_GOOD_HABIT_BUILD_REVIEW3_2026-11-29.md`).

**Scope.** Offline, free building only. No GPU, Kaggle, Modal, or API model call, and no Kaggle upload. Nothing here approves a run. The dry run needs its own pre-run note, a review of the exact commit, and Chris's approval. The same "may not change" and "stop and report" rules as the first spec apply; stop and report all questions together.

## 1. Rulings on the third review's findings

1. **N1, numbers must be read against the limit.** The other values shown beside the current value are drawn independently of the limit: zero, one, or both may fall on either side, so "is the current value the larger one listed" does not predict the answer. Some pairs put the deciding value exactly at the limit, with the rule's wording ("at or below", "at least", "on or before", and so on) settling it. This applies to training, practice, and the sealed format. The shortcut audit gains a check for this rule, with a negative control. The sealed set is regenerated from a new private seed; superseded files are kept; the superseded-folder name is no longer hard-coded.
2. **N2, tool identifiers are told to every model.** The shared standing instructions gain a short, fixed line stating the identifiers the tools require (the issue id, the question id, and that people are named exactly as the roster writes them). It is the same line in every arm's training records, in practice, and at test, with the sealed format's wording differing only where section 8.3 requires.
3. **Rejected attempts.** The scorer records every rejected tool call by tool. They do not change "fully right" beyond what section 10.3 already rules; they are reported.
4. **Practice variety.** The six new practice pairs use at least three evidence kinds between them, including one number comparison and one date comparison. The duplicated roster contact ("Manager Parker, Manager Parker") is fixed.

## 2. The dry-run launcher

Build the Kaggle entry for the dry run, following the patterns of `exploratory/test1/stage.py`, `exploratory/test1b/stage.py`, and `exploratory/ft1/kaggle.py`: a staged bundle, a receipt, a `--plan` mode that prints exactly what would be uploaded and run, and a runner time limit. In this build only `--plan` and offline tests are run.

When later approved, one Kaggle T4 job does, in this order, and stops at the first failure with a clear reason:

1. **Before loading the model:** tokenize and mask every training record of all three arms with the mounted tokenizer; check the 950-token limit and the 5% total-token match; report tokens per record (minimum, median, and maximum) and supervised tokens per arm.
2. **Untrained model on practice:** the 24 dry-run practice episodes (section 6.3) and their 24 probe items, with the settings named in the plan (maximum new tokens 256, the stop rule, greedy decoding unless the pre-run note says otherwise).
3. **Toy training:** 30 steps on whole-act records with the real `train_lora` path, saving at step 15, reloading, and continuing to step 30; then the same 30 steps without a break, and a check that the two end states match within a stated tolerance. Report seconds per step.
4. **Toy adapter on practice:** the six new practice pairs only (12 episodes), to show a trained adapter loads and answers in format. This is a plumbing check; its scores are not read as a result.

**Outputs.** A report of counts only: valid and strict turns; malformed turns; scorable probe replies; rejected attempts by tool; steps by family and twin from the scorer's summary; timings (model load, seconds per episode, seconds per training step); and the projected GPU hours for one full adapter at 250, 500, and 1,000 steps. Also saved, because every practice case is public: each episode's raw replies and tool receipts. No sealed case is mounted or read by the dry run.

## 3. Done means

1. `python scripts/run_fast_checks.py --agent-safe` passes in a disposable checkout, and all new tests pass.
2. Rulings 1.1–1.4 are implemented with tests, and sections 1–10 of the first spec still hold (mixes, mask, limits, token match, disjoint acquisition set, probe keys, scorer traces).
3. An offline end-to-end test runs the whole dry-run job through the launcher with a stub tokenizer, stub model, and stub trainer, and checks the report and the saved transcripts.
4. `--plan` lists every file that would be uploaded (none sealed), every step, the settings, the runner time limit, and the GPU-hour estimate, and makes no network call.
5. The sealed set is regenerated and the manifest and hash updated; nothing sealed is in the repo, the tests, or any log.
6. The review file is regenerated. `README.md` version is bumped. The PR body follows the AGENTS.md order and lists every implementation choice and everything that only a real GPU run can check.

## 4. Rulings after Fable's review of PR #228 at 02eae7b5 (2026-11-29; fix round 1 of this piece; no model has run)

**Public-code fixes (no sealed material needed).**

1. **Memory layout (blocking 1).** `train_lora` uses FT1's cast memory layout exactly as `exploratory/ft1/training.py` does, with FT1's skip monitor. `--plan` shows the layout. Peak GPU memory, skipped updates, and per-step loss are recorded in the report.
2. **Time limit (blocking 2).** The runner limit is 4 hours. The plan's estimate is restated from Fable's arithmetic (about 2 hours in the clean case). Partial outputs are saved if the limit is reached.
3. **Identifiers (finding 3).** The identifier line states every literal a tool requires and that a case's text may not show: the issue id, the question id, the record id, the allowed status values, and that people are named exactly as the roster writes them. A test walks the world's validation code paths for each tool and fails if a required literal is absent from the standing instructions and the case text together, in training, practice, and dummy-seed sealed-format cases.
4. **Resume comparison (finding 5).** The report records the maximum and mean absolute difference between the resumed and the unbroken 30-step adapters, and the relative difference. A difference does not stop the run; step 4 always proceeds. The reading rule is fixed in the pre-run note.
5. **Toy episodes.** A malformed or unfinished toy-adapter episode is recorded and the run continues; it does not set the status to stopped.
6. **Attention (finding 6).** Eager attention, as in FT1 and Test 1 (Chris's FT1 decision).
7. **Fail fast (finding 7).** `check_stack` and `check_internals` run before any evaluation.
8. **Decoding.** Special tokens are stripped from decoded replies, as FT1 did. The probe's cap is Test 1's 1,024; the episode cap stays 256.
9. **Outputs.** The step-15 checkpoint is deleted after the comparison; the final toy adapter is kept. Optimizer files are not kept in the output.
10. **Numbers read against the limit (finding 4).** Both twins' values are drawn within a narrow band around the limit; no printed scale or other entry lets the answer be read without the limit; boundary cases fall on both the allowed and the not-allowed side, using both inclusive and strict wording ("at or below" and "below", "at least" and "more than", and the date equivalents). The audit computes, for numeric and date cases, the best score of a set of simple rules that do not use the limit (direction word, larger-of-listed, upper-half-of-range, and their combinations) and fails above 0.60, with a negative control that a leaky design fails. This applies to training, new practice pairs, and the sealed format.
11. **PR body and disclosure.** The PR body lists the implementation choices from the review's section 4, and no longer claims more than the code does.

**Custodian step (Sol only).** After item 10 lands, the sealed set is regenerated from a new private seed, superseded files are kept, the manifest and hash are updated, and the earlier superseded archives are verified against their earlier manifests.

The dry run reads no sealed case, so it may be proposed to Chris once the public-code fixes are reviewed, whether or not the custodian step is finished. The first real training run needs the custodian step and its own review.

## 5. Rulings before the first real training run (2026-11-29)

These rulings address section 3 of [Fable's re-review](FABLE_GOOD_HABIT_DRYRUN_REREVIEW_2026-11-29.md).

**A. Stop reports.** Once an approved run creates its output directory, every exit writes `report.json` and prints the same counts-only report to the log. A `TimeoutError` returns normally with status `stopped` and the counts collected so far. Other exceptions propagate after the report is written and printed.

**B. Training checkpoints.** Real training keeps a checkpoint every 50 steps, as FT1 does. If training is interrupted, save the current adapter separately as `interrupted-adapter` with an `INCOMPLETE.json` marker recording the last step. Check the saved final adapter tensors for finite values before reporting training complete. The dry run still saves at its split step, reloads and continues, and compares against the uninterrupted run with the existing dry-run save and cleanup rules.

**C. Route value.** Claude rules that the shared identifiers line must explicitly state `standard` as the route value in every format, under ruling 1.2. This is a change to the standing instructions only. The sealed cases require no regeneration.
