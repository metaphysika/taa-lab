# Fable review: good-habit replication r2 build at 977de944 (2026-11-30)

Fresh-context exact-code review by Fable (claude-fable-5-2, medium) of commit
`977de94438de30406406324c9411d18ace1494fb` on branch `b1b2-good-habit-r2`, against
`docs/process/GOOD_HABIT_R2_SPEC_2026-11-30.md`. Offline; no sealed material opened. Claude condensed
the review; findings keep Fable's wording, shortened.

**Verdict: READY WITH NOTES for Stage A.** No must-fix items; nothing found changes what a run would do.

**Digest reproduced independently (matches Sol):** `e9766f2f243ffcf6c92fa572cd4c726ce6d2c84146ad48d87ebdb64f484d8c91`.

**Tests:** `tests.test_good_habit_r2` 15 run, 14 pass, 1 skipped (symlink creation refused on
Windows); `tests.test_good_habit_v2` 13 pass.

**Checks.**
1. Frozen: only the 10 listed files changed; no existing good-habit file changed. `real_runner_r2.py`
   is a trimmed copy of v2's `run_staged` (layout-only branch removed, messages and round name
   changed) and uses v2's settings, token totals, time limits (7,200 / 21,600 s), preflight,
   acquisition, evaluation, and phases. Only report difference: `round: "good-habit replication r2"`.
2. Binding: carries `test`, `sealed_manifest`, and `sealed_sha256` `f65e8262…`. The runner checks
   receipt, test, manifest path, and the absence of a v1 adapter, then source hashes and manifest,
   then reads the sealed file, all before any model loads. It rejects the v1, superseded v2, and v2
   hashes. Job roster is exactly the four r2 labels; v2 labels and the layout-only job are refused.
   Seed 247057 trains on the same rows as 247056 (`data_v2.py:202`).
3. Custody: `sealed_r2 --create` cannot overwrite; it hash-verifies all three prior draws before the
   id-overlap check. Only the count manifest is committed. (Id distinctness itself rests on Sol's
   `--check`; Fable opened nothing sealed.)
4. `review_r2.py`: thresholds and verdict order match spec section 4 exactly (Against first,
   regardless of entry; For needs gain ≥ 4, first twins ≥ 9, overall and ordinary entry; else
   Unclear). Boundary tests cover every edge. It refuses any path with a `sealed` part.
5. Kaggle: kernel titles 37 and 47 characters (Stage A), 50 and 46 (Stage B); dataset titles 33 and
   47; all distinct. Notebook mounts match `dataset_sources` and the `run_staged` signature.

**Should-fix (none needs a new Stage A commit).**
- `tests/test_good_habit_r2.py:47`: `git diff 792240b1` fails in a shallow clone, so the nightly full
  suite would go red. *Fixed by Claude after the bound commit: skip when the baseline is absent.*
- `.github/workflows/good-habit-offline.yml`: r2 test not run on PRs. *Fixed by Claude.*
- The byte-identity check did not cover `scoring.py`, `practice.py`, `real_runner.py`,
  `real_stage.py`, `episodes.py`. *Fixed by Claude (added, with `real_run.py`, `sealed.py`, `data.py`).*
  They are also hash-pinned in the binding.
- Notebook header had `?` for an em dash. *Fixed by Claude.*
- `review_r2.py:55-60`: "90% valid turns" is valid ÷ (valid + episodes ending malformed). *Stated in
  the pre-run note.*
- `review_r2.py:73-79`: public reports carry no binding digest, so the reader checks only round, job,
  and completeness. *Pre-run note: the reader of results confirms both kernel slugs end
  `e9766f2f24`.*
