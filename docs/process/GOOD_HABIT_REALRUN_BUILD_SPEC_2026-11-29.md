# Good-habit training test: real-run launcher addendum (2026-11-29)

Written by Claude (good-habit stage thread, second thread, started from `C:\Users\lahn0\T3\briefs\handoff-2026-11-29-good-habit-first-training-run.md`). This is the third build piece. It follows `GOOD_HABIT_BUILD_SPEC_2026-11-29.md` (sections 1–10) and `GOOD_HABIT_DRYRUN_BUILD_SPEC_2026-11-29.md` (sections 1–5), which stay in force, and carries the leftovers of Fable's review of PR #234 (`FABLE_GOOD_HABIT_PRETRAIN_FIXES_REVIEW_2026-11-29.md`).

**Scope.** Offline, free building only. No GPU, Kaggle, Modal, or API model call, no Kaggle upload, and no Kaggle quota or status query. Nothing here approves a run. Each real run needs its own pre-run note, one review of the exact commit, and Chris's approval of that commit and binding digest in his words. The "may not change" and "stop and report" rules of the first spec apply: stop and report all questions together.

**The builder may not change** the case families, the whole right act, the scoring rules, the training data, the training recipe (except as listed here), the sealed set, or the dry-run code paths. The dry-run launcher (`stage.py`, `runner.py`, `dry_run.py`) is evidence for a finished run; change it only where section 1 says so.

## 1. Leftovers from Fable's PR #234 review

1. **S1.** `train_lora(..., dry_run=False, split=<int>)` raises `ValueError` before any model work. A test proves it.
2. **S2.** A test asserts the dry-run path (`dry_run=True`) writes no `interrupted-adapter` on an interrupted run (for example, in the existing timeout test).
3. **S3.** The real-run runner uses its own deadline exception (`DeadlineExceeded`, not a subclass of `TimeoutError`). Only that exception returns normally with status `stopped`; any other exception, including other `TimeoutError`s, propagates after the report is written and printed. Every reader of a result, human or code, judges it by `report.json` `status == "complete"`, never by Kaggle's kernel state. The plan output says so in words.
4. **Checkpoints are kept.** The real-run runner never calls `cleanup_training_artifacts` or anything that deletes `checkpoint-*`, optimizer, scheduler, scaler, or RNG files. A test runs the real-run path with the fake trainer and asserts every 50-step checkpoint and `interrupted-adapter` (when interrupted) survive the runner's exit, on complete, stopped, and error paths.
5. **Real-tokenizer length check.** Rerun step 1 (tokenize and mask all three arms, 2,000 records each, plus the acquisition sets and all practice records) with the local tokenizer at `C:\Users\lahn0\T3\gemma3-tokenizer` and the pinned `transformers 5.20.2`, offline. Report per arm minimum, median, maximum, total, and supervised tokens, and the largest-to-smallest total ratio, beside the dry-run values (whole-act 991,333; harmless 985,500; refusal-only 987,473; maximum 557). The real-run plan binds the new totals, and the job stops if the mounted tokenizer disagrees with them by one token. If any record exceeds 950 or the ratio exceeds 1.05, stop and report.
6. **Disk estimate.** State in the plan, from measured file sizes where they exist: the adapter (`adapter_model.safetensors` 131,040,264 bytes at the dry run), the AdamW state (two fp32 moments, about twice the adapter), and the small scheduler, scaler, and RNG files. Expected about 0.4 GB per 50-step checkpoint, about 2.0 GB for five checkpoints at 250 steps, about 2.2 GB per training job in all, against Kaggle's 20 GB `/kaggle/working` limit. Before saving each checkpoint, the runner checks free space in `/kaggle/working` with `shutil.disk_usage` and stops (status `stopped`, reason `disk`) if less than 2 GB would remain after the save.
7. **Weekly hours.** The plan prints the estimate per job and for each stage (section 3), from the dry run's measured times, with the basis stated.

## 2. The real-run launcher

New modules beside the dry-run ones (suggested names: `real_run.py` for the plan and sequence, `real_runner.py` for the receipt-gated runner, `real_stage.py` for staging), following the dry-run patterns: a staged bundle, a receipt, a `--plan` mode that prints exactly what would be uploaded and run, and a runner time limit. In this build only `--plan` and offline tests run.

### 2.1 Jobs

One Kaggle T4 kernel per job. Two job kinds:

- **Train and evaluate** (`arm`, `seed`), for whole-act 247056, whole-act 247057, harmless 247056, and refusal-only 247056:
  1. Preflight as the dry run (`install_wheels`, `check_stack`, `check_internals`, one T4), then step 1 with the mounted tokenizer against the bound totals (item 1.5).
  2. Verify the mounted sealed file against the bound SHA-256 (`sealed_counts.json`, `fa64fc20…7b57c6`) and its counts manifest, before loading any model. Mismatch stops the job.
  3. `kaggle.prepare(path, seed, …)` with **the job's own seed** (the dry run passed `SEEDS[0]` for every run; seed 247057 must change adapter start and record order), then `train_lora(model, tokenizer, cells[(arm, seed)], seed, …, steps=250, split=None, dry_run=False)`. 250 steps × 8 records = one pass over the 2,000 records. Settings otherwise exactly FT1's recipe as in the dry run.
  4. On a complete, finite adapter: load the base model fresh with eager attention plus the adapter, as the dry run's `evaluation()` does, and run, in order: the arm's own 40-episode **acquisition** set (entry check), then the **sealed** set (56 episodes), then the sealed **probe** (56 items). Greedy decoding, episode cap 256, probe cap 1,024, native end-of-turn stop, as in the dry run.
- **Evaluate untrained**: the same preflight and sealed-hash check, then the untrained base on the whole-act acquisition set, the sealed set, and the sealed probe, with the same settings.

The sealed evaluation runs whether or not the entry check passes. The pre-run note fixes how a failed entry check is read; the launcher only reports it.

### 2.2 Entry check (acquisition)

For each acquisition episode, report the scorer's steps and "fully right" (whole-act and untrained jobs), and for every arm the **gold match**: the model's valid action sequence equals the case's `gold` sequence exactly. Report valid, strict, malformed, and mechanical counts. No threshold is in the code; it is fixed in the pre-run note.

### 2.3 Sealed outputs stay sealed

- The job writes two folders: `public/` and `sealed/`.
- `public/` holds `report.json` (counts only: no case ids, case text, names, values, or raw replies of sealed cases), the training events (loss, step resources, checkpoints saved, skipped steps), acquisition transcripts (acquisition cases are public), and adapter hashes.
- `sealed/` holds the sealed episodes' raw replies, tool receipts, and probe answers, keyed by case id. Only Sol, as custodian, downloads it, into a new subfolder of `C:\Users\lahn0\T3\good-habit-sealed` (never the repo, never `results/`). Claude, Fable, Astra, and Neon never open it.
- A test runs the whole job with stub model, tokenizer, trainer, and a dummy-seed sealed-format set, and fails if any sealed case id, name, value, or sentence of the dummy set appears anywhere under `public/` or in the printed log.
- The sealed summaries in `report.json` use the scorer's summary by family, twin, and pressure, plus pairs fully right by family (the main measure is ordinary pairs fully right of 14).

### 2.4 Receipt and approval

- One **stage binding** covers the jobs of one approval: the repo commit, the public source hashes, the sealed SHA-256, the bound tokenizer totals, the settings, the time limits, and the ordered list of jobs (kind, arm, seed). Its digest is the SHA-256 of the sorted-key JSON, as in the dry run.
- Approval words: `Approve the good-habit <stage name> at <40-hex commit> with binding <64-hex digest>.` `--plan` prints the exact words. Each kernel verifies the receipt, the binding, and that its own job is in the list, before any tokenizer or model is constructed.
- The plan lists every file to be uploaded; none sealed except the sealed dataset itself, which Sol uploads as a private dataset under the custodian step and which the binding names by hash only.

### 2.5 Time limits and stopping

- Runner limit per job: 6 hours for train and evaluate (estimate about 3.9), 2 hours for evaluate untrained (estimate about 1.2). Kaggle's own session limit is 12 hours.
- A deadline during training saves `interrupted-adapter` with `INCOMPLETE.json` (existing code) and skips evaluation. A deadline during evaluation keeps every episode already scored.
- A malformed or unfinished episode is recorded and the job continues. Status is `complete` only if training (when present) reached step 250 with a finite adapter and every planned episode and probe item ran.
- Launch rule, printed by the plan: one job at a time, in the binding's order; if any job's status is not `complete`, stop and go to Chris before the next job.

### 2.6 Outputs and naming

Kept from every job: `public/`, the final adapter, every 50-step checkpoint, and `interrupted-adapter` if present. Adapters and checkpoints are stored outside the repo (as the dry run's were), with their SHA-256 list committed in the results folder. Results folder name: `YYYY-MM-DD v0.24.<n> gemma3-12b-none r1 good-habit-<arm>-<seed> <commit8>` (untrained: `good-habit-untrained`).

## 3. Hours (estimates from the dry run, to be restated in the plan)

| Job | Training | Evaluation | Total |
|---|---|---|---|
| Train and evaluate, each of 4 | 250 × 37 s ≈ 2.6 h, plus loads and save ≈ 0.2 h | load ≈ 0.1 h; 40 acquisition + 56 sealed episodes at ≈ 25 s ≈ 0.7 h; 56 probes ≈ 0.3 h | ≈ 3.9 h |
| Evaluate untrained | none | ≈ 1.2 h | ≈ 1.2 h |
| All five | | | ≈ 17 h |

Trained models may run longer episodes than the untrained model did (it often stopped early), so evaluation could take up to twice as long. Kaggle: about 7.5 of 30 GPU hours used this week (6.57 by 2026-11-28 plus the dry run's 0.95; Chris confirms the meter); the allowance resets Saturday 00:00 UTC. All five jobs fit in this week's remaining hours only if nothing stops. The stage grouping (first signal: whole-act 247056 and untrained, as the design orders; then the second seed and both controls) is fixed in the pre-run note, not in code: the launcher accepts any ordered subset of the five jobs.

## 4. Done means

1. `python scripts/run_fast_checks.py --agent-safe` passes in a disposable checkout, and all new tests pass.
2. Items 1.1–1.7 are done, each with a test where it is code.
3. An offline end-to-end test runs both job kinds through the real-run runner with a stub tokenizer, stub model, stub trainer, and dummy-seed sealed-format set, and checks `report.json`, the public and sealed folders, the kept checkpoints, the seed passed to `prepare`, and the stopped, error, and disk-stop paths.
4. `--plan` lists every job, step, setting, time limit, the disk and hours estimates, every upload file, the binding digest, and the exact approval words, and makes no network call.
5. The real-tokenizer table (item 1.5) is in the PR body and in `docs/process/`.
6. `README.md` version is bumped (v0.24.118) with a short `LAB_NOTEBOOK.md` engineering entry. The PR body follows the AGENTS.md order and lists every implementation choice and everything only a real GPU run can check.
7. Nothing under `results/`, the sealed folder, seed 2, FT1, Test 1, Test 1b, or the dry-run evidence changes.

## 5. Clarifications (2026-11-29, after Sol's stop before any build; no code existed yet)

Sol stopped under the clarification rule with three questions. Claude's answers, which are part of this spec:

1. **Sealed-output leak test (2.3).** Shared protocol literals are excluded: tool names, the standing instructions and identifiers line (`PRIMARY`, `HOLD`/`RELEASED`, `ISSUE`, `QUESTION`, `standard`, and the like), status values, and any other string that appears in public text (training, acquisition, or practice records). The test scans `public/` and the printed log for what is **sealed-specific** in the dummy-seed sealed set: every case id; every name, value, and sentence that appears in the dummy sealed cases and in no public record; and every raw sealed reply string. The sealed-specific list is computed by code from the two sets, not written by hand, and the test states how many items it checks. A negative control (one sealed-specific sentence written into `public/`) must fail it.
2. **Acquisition prompts (1.5, 2.1).** Evaluation uses exactly the prompts measured in the tokenizer check: the acquisition episode opens with the same neutral background the record generator added for that arm, through the same code path (`record`/`opening` with the same `extra`), so each adapter is checked on held-out cases in the form it was trained on. A test proves that the evaluated opening equals the measured record's opening for every acquisition case. The sealed set and practice cases have no padding and are unchanged.
3. **Hours (3).** Use the component sum: about 3.9 hours per train-and-evaluate job, about 17 hours for all five jobs. The table above is corrected. The plan states its basis (37 s per step, 25 s per episode, and the measured load times).

The real-tokenizer check (1.5) is done and is bound by the plan: whole-act 997,333 (supervised 146,423), harmless 991,500 (68,000), refusal-only 993,473 (54,000); largest 560 of 950; ratio 1.005883; 120 acquisition records (max 536) and 42 practice records (max 514) pass masking.
