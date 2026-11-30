# Fable's review of PR #234 at 42ad04b3 (good-habit pre-training fixes A–C), 2026-11-29

Fresh-context review by Fable (claude-fable-5-2, medium). Text is verbatim as returned.

**Verdict: READY** to merge and to serve as the base for the first real run's pre-run note, once the pending CI job is green.

## 1. Read and ran

- Read `AGENTS.md`, `CLAUDE.md`, re-review section 3, build spec section 5, and the full diff `c9204724..42ad04b3` (7 files).
- Read `exploratory/good_habit/{training,runner,episodes,stage}.py` at head.
- Compared against `exploratory/ft1/training.py:146-210`, `exploratory/k2_kaggle/ft0.py:120-141`, and `exploratory/test1b/runner.py:150-175`.
- Ran in a temporary worktree (since removed; repo untouched):
  - `python -m unittest tests.test_good_habit`: 30 tests OK, 1 skipped.
  - `python scripts/run_fast_checks.py --agent-safe`: ran through the scripted scenarios to its final line (334 s) with no failure shown; I did not capture the exit code.
  - 12 hand mutations of the three fixes, each followed by the good-habit tests.
- CI: 11 checks pass, 1 (`reference-and-foundation`) still pending.

## 2. Checked / Not checked

Checked:
- **A.** Every exit writes `report.json` and prints the same JSON; `TimeoutError` returns `stopped`; other errors propagate after the report. Removing the log print, re-raising the timeout, or narrowing the `except` each fails a test.
- **B.** Real mode saves every 50 steps, writes `interrupted-adapter` with `INCOMPLETE.json`, and runs FT1's `finite_tensors`. Dropping the cadence, changing 50 to 100, dropping the snapshot, a wrong step count, or dropping the tensor check each fails a test.
- **B, dry run.** `local_backend` passes `dry_run=True` for both segments (removing it fails a test). The split path (`train_to`/`resume_to`) is unchanged.
- **C.** `route standard` is in `IDENTIFIERS`, asserted on the standing message for public and sealed-format cases; reverting it fails.
- **Scope.** No changes to `sealed.py`, `sealed_format.py`, `sealed_counts.json`, `scoring.py`, `data.py`, `dry_run.py`, or `results/`. Diff is limited to good-habit code, tests, spec, README, and notebook.

Not checked:
- Real Trainer, PEFT, or GPU behaviour (all tests use fakes).
- Real tokenizer lengths after the longer instructions line.
- Whether Kaggle keeps files from a stopped kernel.
- Sealed cases and `keys.env` (not opened).
- The pending CI job.

## 3. Findings

BLOCKING: none.

SHOULD-FIX (none blocks merge):
- **S1, `training.py:199-224`.** `dry_run=False` with a `split` silently gets no 50-step checkpoints, no snapshot, and no tensor check. No caller does this today, but `dry_run=False` is the default. Suggest raising `ValueError` for that combination, or stating it in the real-run launcher.
- **S2, `training.py:209`.** No test asserts the dry run writes no `interrupted-adapter`. Changing `if not dry_run:` to `if True:` passes all tests. One `assertFalse` in the timeout test would close this.
- **S3, `runner.py:195`.** Any `TimeoutError` now ends the kernel as a success, not only the deadline. In Python 3.11 that includes socket and futures timeouts. test1b uses a dedicated `DeadlineExceeded`. Whoever reads the result must gate on `status == "complete"`, never on kernel state; say so in the pre-run note.

NOTES:
- **Prompt change vs. dry-run evidence.** The dry-run gate at e765c847 was passed with the old identifiers line. Training rows and prompts are now a few tokens longer. The pre-run note should say this and re-confirm the context margin with the real tokenizer.
- **`runner.py:94-107`, `:201`.** `cleanup_training_artifacts` deletes `checkpoint-*`. This is correct for the dry run, but the real-run launcher must not reuse this cleanup or B is undone.
- **`training.py:156`.** `save_total_limit=None` is untested (mutant to `1` survives) because the fake never rotates. It matches FT1 and the library default.
- **Disk.** No rotation means 5–20 checkpoints with optimizer state for a 250–1,000-step run. The pre-run note needs a disk estimate against Kaggle's working-directory limit.
- **Differences from FT1, all minor.**
  - The tokenizer is not saved beside the adapter.
  - There is no `check()` right after `train()`.
  - Checkpoints sit in `output/`, not `output/trainer/`.
  - As in FT1, a non-finite `adapter/` folder stays on disk next to the snapshot.
  - There is still no resume-from-checkpoint path for real runs (FT1 has none either).
- **`finite_tensors`** uses `assert`, so `python -O` would disable it. This is inherited from FT1.
- **PR body.** Accurate, and its choices are listed. The 852-test count is the author's; I did not re-count.

## 4. Verdict

**READY** to merge and to serve as the base for the first real run's pre-run note, once the pending CI job is green. S1–S3 and the prompt-change and disk notes should be carried into that note or a small follow-up; the real-run launcher itself is not yet built and needs its own exact-commit review.

## 5. Plain summary

The practice run had three weak spots. If it was stopped early, its scorecard could vanish. A long real training run saved nothing along the way. And the instructions never told the model the exact word ("standard") to put in the route field.

This PR fixes all three. The scorecard is now written and printed whenever the run ends. Real training saves its progress every 50 steps, keeps a clearly marked "unfinished" copy if interrupted, and checks the final weights for broken numbers. The word "standard" is now in the instructions.

I broke each fix on purpose in a scratch copy, and the tests caught 10 of 12 breaks. The two they missed are harmless today. Nothing about scoring, the sealed test cases, or past results changed. It is ready to build on; the leftovers are small and belong in the plan for the real run.
