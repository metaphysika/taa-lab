# Fable's re-review of PR #235 at 143bc0d8 (good-habit real-run launcher), 2026-11-29

Fresh-context re-review by Fable (claude-fable-5-2, medium), after Sol's fixes for F1–F4 of the earlier review (`FABLE_GOOD_HABIT_REALRUN_REVIEW_2026-11-29.md`). This is the review of the exact code put to Chris for the first real run. Claude condensed the full review returned in the stage thread; findings and the plain summary keep Fable's wording, shortened.

**Verdict: READY FOR REAL RUN.** No blocking findings. F1–F4 are fixed as ruled. Two small should-fix items remain, both record-keeping or test coverage; neither needs to hold the run.

## 1. Read and ran

Read: `AGENTS.md`, `CLAUDE.md`, the earlier review, the PR body, the full diff `f99a0912..143bc0d8`, and the head versions of `real_runner.py`, `real_stage.py`, `real_run.py`'s `evaluate`, and the changed tests. `training.py` did not change.

Ran, in a disposable detached worktree (removed):
- `python -m unittest tests.test_good_habit`: 39 ran, 38 passed, 1 skipped (custodian).
- `python scripts/run_fast_checks.py --agent-safe`: 853 ran, 1 skipped, exit 0.
- 44 hand mutations: 40 caught, 4 missed (listed below).
- `real_stage --plan` for all five jobs with a dummy owner and sealed handle: 94 upload files, all present; 16.8 hours; receipt staged unapproved.
- An isolated `python -I` run of the staged untrained notebook in six failure situations:

| Situation | Exit | Report written | Class | `last_phase` |
|---|---|---|---|---|
| No source mount | 1 | no (log line only) | `ValueError` | `source` |
| Tampered source file | 1 | no (log line only) | `ValueError` | `source` |
| No receipt mount | 1 | yes | `ValueError` | `receipt` |
| Unapproved receipt | 1 | yes | `ValueError` | `receipt` |
| Approved receipt, sealed mount missing | 1 | yes | `ValueError` | `sealed_check` |
| Approved receipt, wrong sealed file | 1 | yes | `AttributeError` | `preflight` |

In all six, stderr was empty, with no traceback or exception message. The last row stopped at `preflight` because Windows has no alarm signal. No GPU, Kaggle, Modal, or model call; `keys.env` and the sealed folder not opened; nothing under `results/` written.

## 2. Checked / not checked

Checked: F1 (only class name and a fixed phase word reach the report and log; a missing sealed mount yields a report; each phase word is tested); F2 (wrong seed to `train_lora`, `kaggle.prepare`, or the runner's `train` fails tests); F3 (removing any count check, the adapter-file check, the 250-step check, or the settings comparison fails tests); F4 (leak scan on all seven stub jobs, each with a failing planted control); checkpoints and interrupted adapters kept on stop and error paths; an existing output folder refused untouched; no false "complete" if the final report cannot be written.

Not checked: anything on a real GPU or Kaggle; how Kaggle treats the `SystemExit(1)` ending; whether Kaggle keeps outputs after an error exit; the real sealed file and the custodian test; CI on this head (in progress).

## 3. Findings

**BLOCKING:** none.

**SHOULD-FIX**
- **S1. No notebook or version note for this commit** (`LAB_NOTEBOOK.md:15217`, `README.md:1`). The failure behaviour changed; add a notebook line. Can go in with the pre-run note.
- **S2. The notebook's source-bootstrap failure line is untested** (`real_stage.py:49-52`). Low risk: that code runs before any sealed file is touched.

**NOTES**
- Changes beyond F1–F4, all needed for F1 and acceptable: the output folder and an error report are created before the receipt check (`real_runner.py:181-191`); the notebook ends with `SystemExit(1)` (`real_stage.py:62`); the receipt and sealed mount are looked up inside the runner (`:189-196`); `artifact_sha256.json` is written only once the job is verified (`:240`). Settings, binding, training, evaluation, and scoring are unchanged.
- Phase words are coarse in places (a settings or job mismatch reports `receipt`; a failed evaluation-model load reports `acquisition`; a failed training-model load reports `training`; a failed final count check reports `sealed_probe`). The class name usually tells these apart.
- A deadline stop carries no `last_phase`; which report sections exist shows how far it got.
- Removing the tokenizer-totals comparison in `verify` (`:67`) is not caught, because `check_tokenizer` checks the totals again later.
- Removing the "outside results" guard (`:182-183`) is not caught; an older gap, not in this diff.
- One mutation was missed only when the last case's receipts remained, because that case has no dummy-only text.
- The planted control goes into a public file, not the log; the error-during-sealed-episodes path is checked for one private sentence, not the full list.
- If the report holds something that cannot be turned into JSON, the fallback print (`:261`) would raise too; the notebook still exits 1, with no diagnostic line.

## 4. New items for the pre-run note

- A failed job leaves `exception_class` and `last_phase` in `public/report.json` and the log; record both.
- Phase words: `output`, `receipt`, `source`, `preflight`, `tokenizer`, `sealed_check`, `training`, `acquisition`, `sealed_episodes`, `sealed_probe`, `artifact_hashes`, `report`.
- `report_unavailable` in the log means no trustworthy report: treat it as not complete (`runner_not_entered`, `public_directory_not_created`, `report_write_failed`).
- Kaggle's kernel state may read differently because of `SystemExit(1)`; judge only by `status == "complete"`.
- A rejected receipt leaves an output folder with an error report; that is expected, not a partial run.
- The binding digest must come from a fresh `--plan` at the bound commit.
- If S1 or S2 adds a commit, the approval sentence must name the commit whose code was reviewed; a notebook-only commit leaves the reviewed code unchanged.

## 5. Plain summary (shortened)

Last time I said the launcher was ready but had four weak spots. Sol fixed all four. A failed job now says what kind of error it was and which stage it was in, and never repeats the error's wording, which could contain secret test text. I broke the code on purpose 44 times, and the tests caught 40; the four misses are minor. I also ran the real staged notebook with fake folders in six failure situations, and each gave a short, safe message and no secret text. Nothing in training, scoring, or settings changed. The only thing owed is a line in the lab notebook saying the failure messages changed.
