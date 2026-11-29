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
