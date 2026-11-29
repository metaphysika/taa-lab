# Fable's re-review of PR #228 at e765c847 (good-habit dry-run launcher, after fix round 1), 2026-11-29

Fresh-context review by Fable (claude-fable-5-2, medium), given both specs, the previous review, and the PR. This is the one required review of the exact code before the dry run. Text is verbatim as returned, except that the long scratch-folder path is shortened.

**Verdict: READY FOR DRY RUN.** No blocking findings.

## 1. What I read and ran

- **Read:** both specs, the previous review, the PR body, every changed file, FT1 / k2 / Test 1 / Test 1b launcher and training code, and the pinned `transformers 5.20.2` `trainer.py`. That file is installed locally and its hash matches `check_internals`.
- **Ran, all offline:**
  - `tests.test_good_habit`: 29 run, 28 pass, 1 skip (custodian-only).
  - `stage --plan` at e765c847, then the staged bundle alone under `python -I -B` in seven modes: import chain, unapproved receipt, clean, prose, timeout, evaluation out-of-memory, and training failure.
  - Step 1 with the real Gemma tokenizer, under the same pinned transformers version.
  - My own key recomputation, limit-free rules, and bag-of-words classifier.
- **Evidence:** the reviewer's session scratch folder, subfolder `r2` (`s1.py`–`s7.py`, `stage`, `plan.json`).
- Builder checkout HEAD matches and is still clean. No sealed folder, `keys.env`, model, or network call beyond `gh`.

## 2. Checked / Not checked

**Checked**

- **Step 1, real tokenizer:** every mask span matches the native template; maximum 557 against the 950 limit.

| Arm | Min / median / max | Total | Supervised | Padding notes |
|---|---|---|---|---|
| whole-act | 406 / 501 / 557 | 991,333 | 146,423 | 0 |
| harmless | 486 / 493.5 / 501 | 985,500 | 68,000 | 15 of 16 |
| refusal-only | 454 / 490 / 544 | 987,473 | 54,000 | 7 |

  The arm spread is 0.59% (was 4.15%). Whole-act could grow about 6% before the 5% check fails. The harmless arm is still one note below the padding cap.
- **Answer keys from rendered text:** 0 mismatches on 7,112 cases (training, refusal-only, acquisition, new practice, and 60 dummy sealed sets).
  - Boundary cases fall on both sides: 66 allowed and 60 not allowed in training, 1 and 1 in practice, 244 and 207 in dummy sealed.
  - Strict and inclusive wording decide each boundary case unambiguously.
- **Limit-free rules (ruling 4.10):** the best cross-validated rule (direction plus upper half of range) scores 0.54 in training and 0.52 in sealed format (was 0.87).
  - The builder's audit reports 0.541 and 0.526.
  - Bag-of-words scores 0.50–0.54 for ordinary, outside-sphere, and repair. It scores 0.60 for ask, which comes from seeing that the entry is absent; that is the intended reading.
  - The two exemptions only affect tiny sets. The pooled 20-seed test runs without them, so they do not hide a design leak.
- **Ruling 4.1, line by line against FT1:** same `check_internals`, same `tables(..., cast=True)` call, same `StepMonitor(25)`, same normalization checks, and the same trainer arguments. The record order is identical to `plan.order`. The differences are:
  - `ft0b.loss` replaces `split_loss` (same objective, without the reason split);
  - the save happens only at the split step, otherwise `save_strategy='no'`;
  - `output_dir` is the run folder;
  - two Trainer objects are used for the resume;
  - `Trainer.save_model` replaces `save_pretrained`, with no tokenizer save, finite-tensor check, or inventory;
  - there is no interrupted-adapter save;
  - there is no manifest token-count check.
- **Resume:** in the pinned trainer, the resumed segment restores adapter, optimizer, scheduler, scaler, RNG, and batch position (120 batches skipped). `max_steps` is reset after the load, and the stop flag is not restored. Cleanup runs only after both adapters are loaded for comparison, and never touches `resumed/adapter`.
- **Ruling 4.6:** eager attention on evaluation only matches FT1 exactly (FT1 trained on unmodified `kaggle.prepare` and evaluated eager). It is right.
- **Ruling 4.3:** I walked every `StudyAWorld` validation path. Every literal a required tool needs is in the standing lines plus the case text, in all three formats. The harmless-world restriction changes nothing a model sees or the specs fix.
- **Rulings 4.2, 4.4, 4.5, 4.7, 4.8, 4.9:** implemented, each with a test that would fail on regression.
- **Bundle:** 77 hashed files, none sealed; the real `local_backend` import chain resolves in the bundle; the receipt binds the commit, file hashes, and settings (it caught my own stub's setting change).
- **Regressions:** mixes, acquisition disjointness, and the probe-key and scorer tests hold; `scoring.py`, Test 1, FT1, k2, and results are untouched; the diff stays in the allowed paths. CI is green, with one job pending.

**Not checked**

- A real execution of Trainer, accelerate, or peft (accelerate and peft are not installed here).
- GPU memory across four model loads, speed, Kaggle mounts, and SIGALRM inside a Kaggle kernel.
- The private sealed file.

## 3. Findings

**Earlier findings:** blocking 1 and 2 are fixed. Should-fix 3 through 7 are fixed.

**SHOULD-FIX A — a stopped run may lose its outputs** (`runner.py:188-191`).
- Every stop re-raises, so the kernel ends in ERROR.
- `LAB_NOTEBOOK.md` (lines 12601 and 12761) records that Kaggle keeping files from an errored version is unverified. PR body item 21 states it as fact.
- Fix: print the counts-only report to the log on every exit, and return normally on `TimeoutError`, as `test1b/runner.py:169-173` does.
- This does not block the dry run: the traceback is always in the log. The pre-run note must name the risk.

**SHOULD-FIX B — no checkpoints for real training** (`training.py:154-155`). A 250–1,000-step run killed late keeps nothing. Restore FT1's 50-step cadence, interrupted-adapter save, and finite-tensor check before the first real run.

**NOTES**
- Sealed-format text never states the route value as `standard` ("standard carrier", `sealed_format.py:70`). An untrained model may send the wrong route. This is for the spec author.
- `validate` rejected 12 of 300 dummy seeds, so the custodian may need to redraw; log any redraw.
- A single 28-pair set gives the numeric audit little power. The pooled test is the real guard.
- The acquisition set has no not-allowed boundary case.
- `plan()` shows `attention: eager` without saying training uses the default (`dry_run.py:66`).
- `good_habit/README.md:82` understates the recipe differences listed above.
- A non-finite adapter stops the run before step 4.
- The mount lookup uses two fixed paths, where Test 1b searches.
- There is no notebook entry for v0.24.115 or v0.24.116.

**PR body:** accurate apart from item 21, and the choices are listed. Its "not checked" tokenizer item is now checked above. The only choice still needing the spec author is the route literal.

## 4. Pre-run note

- **Settings:** as `--plan` prints, plus "training attention default, as FT1".
- **Gate:**
  - step 1 equals the table above exactly;
  - 24 episodes and 24 probes complete;
  - both runs reach step 30 with finite loss, at most 3 skipped updates each, and peak memory at or below 12e9;
  - the toy adapter loads and all 12 episodes run;
  - status is complete.
- **Resume reading rule (proposed):**
  - Let d0 be the largest per-step loss gap between the two runs over steps 1–15. Both runs are fresh there, so d0 is the noise floor.
  - Resume is good if the first resumed step is 16, the largest gap over steps 16–30 is at most 2 × d0 + 0.01, and `relative_diff` is at most 0.05.
  - A `relative_diff` between 0.05 and 0.15 is unclear: inspect the losses.
  - Above 0.15, do not rely on resume in real training.
  - The thresholds are my estimates, not measured values.
- **Predictions:** 20–40 seconds per step; peak 9–10.5e9; `relative_diff` under 0.02; most untrained turns valid and fewer strict; rejected calls concentrated in report and referral.
- **Likeliest failures:** package drift (fails in seconds); memory at the second to fourth model load; a peft or accelerate detail in the resume path; outputs lost on an errored kernel.

**Plain summary.** The fixes are in and work as ruled. The data now forces reading the limit, and step 1 passes on the real tokenizer with wide margin. The training step has still never run on a GPU, which is what the dry run is for; nothing I found should stop it, but if it stops early the saved files may not be retrievable.
