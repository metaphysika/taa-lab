# Fable's review of PR #235 at f99a0912 (good-habit real-run launcher), 2026-11-29

Fresh-context review by Fable (claude-fable-5-2, medium), given the spec, the earlier review, and the PR. This is the one required review of the exact code before the first real run. Claude condensed the full review returned in the stage thread; findings keep Fable's wording, shortened, and the plain summary is verbatim.

**Verdict: READY FOR REAL RUN.** No blocking findings. Four small should-fix items (F1–F4) and pre-run note items follow.

## Findings

**BLOCKING:** none.

**SHOULD-FIX**
- **F1. A failed job leaves no reason anywhere** (`real_runner.py:208-210`, `real_stage.py:53-55`). The report says only `error` and the notebook hides the exception. Right for sealed text, too much for early failures: a wrong mount, wheel mismatch, or out-of-memory stop would be indistinguishable. Suggest recording the exception class name and the last phase reached; neither can carry sealed text.
- **F2. No test proves the seed reaches `train_lora`** (`real_runner.py:249`). Passing `SEEDS[0]` there passes all tests.
- **F3. Three completion guards are untested:** the 40/56/56 planned-count check (`real_runner.py:199-201`), the final-adapter check (`:189`), and the settings comparison (`:68`).
- **F4. The leak scan runs only on the completed trained job** (`tests/test_good_habit.py:1649`), whose sealed replies are all malformed (`:1493`), so no sealed receipt carries content. Add a job with correct sealed replies, and scan the stopped paths too.

**NOTES**
- Custody: `sealed/` sits in the same kernel output as `public/`; only Sol downloads, to a non-repo folder.
- Reruns reuse the kernel id: download and hash the first output before any second push.
- The disk guard reads filesystem free space, which may not equal Kaggle's 20 GB cap; harmless at about 2.1 GB per job.
- The acquisition roster is checked after the evaluation model loads; a mismatch costs minutes, not evidence.
- No code enforces job order; one receipt unlocks every job in the stage. The order rule is for people.
- The source check no longer rejects paths containing "sealed" (to admit the counts manifest); the binding digest covers the list.
- A stopped training run has no `training` section in the report; steps reached are in `INCOMPLETE.json` and `training_events.jsonl`.
- `complete` still allows up to 25 skipped optimizer updates (FT1's rule).
- Harmless and refusal-only adapters train with padded background but meet the unpadded sealed set, as ruled.
- The untrained 2-hour limit covers episodes up to about twice the dry-run pace, no more.
- The weekly-hours text is a hard-coded estimate.

## Checked
S1, S2, S3; checkpoints kept on complete, stopped, and error paths; the job seed reaching `kaggle.prepare` (tested) and `train_lora` (correct, untested); all bound tokenizer totals reproduced exactly with the local tokenizer (997,333 / 991,500 / 993,473; ratio 1.005883); the sealed hash checked before any model load; the public/sealed split (six leak mutations caught; Fable's own probe with correct sealed replies clean); fixed reason words only in the report; acquisition openings rebuilt and compared with the measured records; deadline and disk paths; receipt, binding, approval words, job membership, seed, and arm enforced; estimates 3.9 h, 1.2 h, and 16.8 h, and about 2.1 GB per job. Tests: 35 ran, 34 passed, 1 skipped; `run_fast_checks.py --agent-safe` 853 OK, 1 skipped, exit 0. 27 hand mutations, 23 caught.

## Not checked
Anything on a real GPU or Kaggle (mounts, wheels, real Trainer and PEFT, checkpoint sizes, timing); whether Kaggle keeps outputs of a kernel that ends in error or out of quota; the notebook's masking under IPython; the real sealed file and the custodian test; the weekly meter.

## Pre-run note suggestions
- State the exact commit, the binding digest from the real `--plan`, the stage name, and the ordered jobs; 250 steps, FT1 recipe, seed per job, 6 h and 2 h limits, and the bound totals.
- Judge each job only by `public/report.json` `status == "complete"`.
- Fix the acquisition threshold before launch, including which measure counts (gold match or fully right), and how a failed entry check and any skipped updates are read.
- Before each job, the meter must show at least that job's limit (6 h or 2 h), not just its estimate.
- Check that Chris's sentence equals `required_approval_words` character for character before the receipt is marked approved.
- Would prove expectations wrong: step time far from 37 s; a checkpoint far from 0.4 GB; the mounted tokenizer off by one token; identical first-step losses for whole-act 247056 and 247057; an attention readback mismatch; trained evaluation more than twice the dry-run pace.
- Likeliest failures: mounts on the first job (sealed `cases.json` path or receipt dataset); trained episodes running long; quota running out mid-job; output retention after an error exit.

## Plain summary (verbatim)
This PR builds the machine that will run the first real training jobs: four that train and test a model, and one that tests the untrained model. The safeguards that matter are in place and work. I broke the code on purpose 27 times, and the tests caught 23. The four they missed are places where the code is right but no test would notice if someone later broke it. The biggest practical weakness is that a failed job says only "error" with no reason, which will make a first-day plumbing failure slow to diagnose. None of this stops the run. The time and disk estimates match what the practice run measured.
