# Aquinas Job B: untrained Gemma on the test items, and surprise on held-out records

Approved and launched once by the exact receipt here. $0. EXPLORATORY. Result: `docs/process/AQUINAS_JOB_B_RESULT_2026-12-10.md`.

- `raw.json` and the `.log` file: the job's own output. `run.lock` was empty and is left out.
- `summary.json`: `python -m exploratory.aquinas_concept.job_b_inputs score raw.json "../2026-12-10 v0.24.162 aquinas-job-b-items/items" --binding 4c4401cb645234bc7a86ea50c9b521af423e46ee01880ceb7ecd60543bac9b9b`, from the repository root with full paths.
- `binding.json`, `receipt.json`, `job_b.ipynb`, and `kernel-metadata.json`: what was approved and pushed.
- `launch_record.txt`: the planner's record of the push, the status checks, and the quota.
- `check_after_replies`, `check_after_surprise`, and `check_after_first_tokens`: the planner's checks after the result. They decide nothing.
