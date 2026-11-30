# Neon sixth review: good-habit Colab runner at 51d3f1c2 (2026-11-30)

Recorded by Claude (Colab preparation thread). Astra hit a usage limit before starting the sixth review, and Chris asked for Neon or Opus instead; Neon (antigravity gemini-4-neon, high) reviewed commit `51d3f1c21486f341629adb9610f76bba3cde8c34` as a fresh child task with the original files and the same brief. The text below is Neon's, unchanged, except that its link targets into its own temporary checkout are left out (the file and line references remain). What was done with it is in the `LAB_NOTEBOOK.md` entry "Good-habit Colab runner: Neon's sixth review, READY WITH NOTES".

---

**Code verdict:** READY WITH NOTES

BLOCKING findings: 0 code, 1 wording

The four Python files (`colab_run.py`, `colab_runner.py`, `colab_stage.py`, `colab_parity.py`) and the generated notebook cell have no blocking code problems. Every code fix from the fifth review works as claimed: the comparison tool now requires the pre-run binding digest, verifies the three Kaggle reference files against pinned hashes, verifies both Colab log files against hashes recorded in the report, and refuses a two-GPU runtime even when PyTorch is shown only one GPU. One leftover phrase in the runner document's "Checked" list still overstates when source links are checked; under Chris's merge rule, the builder can apply that exact wording fix and merge without another full review. Nothing in this merge runs a job or reads sealed material.

## Fifth-review findings

| # | Finding | Disposition | Evidence at `51d3f1c2` |
|---|---|---|---|
| 1 | Comparison did not check expected approval or Kaggle reference | FIXED | `compare_stage` requires the pre-run `expected_binding`, checks it against the stage receipt, verifies all three Kaggle reference files against hashes inside the binding (matching `MANIFEST.sha256`), prints the Colab binding, commit, and session, and is wired to the CLI with `--binding` required (colab_parity.py:102-125, colab_parity.py:185-190, colab_run.py:45-49, test_good_habit_colab.py:926-930, test_good_habit_colab.py:998-1015). |
| 2 | Before-read statement covered more than the implementation | PARTLY FIXED | Design choice 7 and the latest notebook entry now state each folder's check-versus-read order accurately, including the local model copy and child import before `verify_sources`, **but** one leftover phrase in the runner document's Checked list still says "refused before any source file is opened" without limiting it to `verify_sources` (GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:64, LAB_NOTEBOOK.md:15589, GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:170; see New Finding 1). |
| 3 | "At most about 5" compute units unsupported | FIXED | The draft pre-run note now calls 3 units an estimate and 5 units an estimate for a full 3 hours at the assumed rate, explicitly warns it is not a ceiling because the timer starts after start-up checks and does not delete the runtime, and states real unit use is unmeasured (GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:109). |
| 4 | "Exactly one GPU" checked only after hiding extra GPUs | FIXED | `environment()` reads the unmasked `nvidia-smi` driver listing (which ignores `CUDA_VISIBLE_DEVICES`) and requires exactly one non-empty line, refusing a two-GPU runtime even when PyTorch reports one visible L4, with a regression test matching that exact setup (colab_runner.py:566-573, colab_run.py:147-149, test_good_habit_colab.py:897-899, test_good_habit_colab.py:915-918). |
| 5 | Checked list said wrong approval is refused "before anything is written" | FIXED | The Checked list now says wrong approvals are refused "before the runner creates a Drive job folder or calls the backend" and notes that the notebook cell has already unpacked the verified archive locally because the cell checks only `approved=True` and the binding while the runner checks the exact approval words (GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:163). |
| 6 | No operator exit instruction when a cell ends with no status file | FIXED | Run-book step 7 now tells the operator that if the cell ends with no `colab-parity.<id>` folder or no `status.json`, do not wait for a status file, disconnect and delete the runtime, confirm Colab lists no active session, copy the one printed line to Claude, and do not run the cell again (GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:95). |
| 7 | Comparison did not tie `events.jsonl` and `public_transcripts.jsonl` to the report | FIXED | `run_staged()` hashes both logs into `report['public_sha256']` after `run_dry_run()` finishes and `guard()` passes (neither log is written to again), `compare_stage()` verifies both file hashes before comparing, and tests check both recording and refusal of a changed log (colab_runner.py:454-456, colab_parity.py:113-116, test_good_habit_colab.py:351-353, test_good_habit_colab.py:1016-1020). |

## New findings

### 1. BLOCKING — KIND: WORDING — Leftover unqualified "before any source file is opened" in the Checked list
- **Where:** GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:170
- **Failure scenario:** A reader checking Section 5 ("Checked") reads `and a linked source file (refused before any source file is opened)` and concludes that the offline test proves no source file is opened on startup when a symbolic link (a shortcut pointing to another file) is in the source folder. In fact, `test_a_linked_source_file_is_refused_before_any_source_file_is_opened` (test_good_habit_colab.py:693-707) calls `colab_runner.verify_sources()` directly; in a live run, the child Python process imports `colab_runner` and its dependencies from the unpacked source folder before `verify_sources` runs. Round 5 fixed this exact overstatement in design choice 7 (line 64) and `LAB_NOTEBOOK.md:15589`, but missed this leftover phrase in line 170.
- **Exact replacement text** in GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:170:
  - Replace:
    `and a linked source file (refused before any source file is opened).`
  - With:
    ``and a linked source file (refused before `verify_sources` opens any source file).``

### 2. NOTE — KIND: WORDING — Custody design status wording in runner doc is slightly stale
- **Where:** GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:17
- **Failure scenario:** Line 17 says sealed work "waits for the custody design (`GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`) to be reviewed." Astra already reviewed and accepted Option A at `8262fe19`, and it is waiting for Chris to accept it (GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md:3). This is conservative rather than overstated, so it is a NOTE, not blocking.
- **Exact replacement text** in GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:17:
  - Replace:
    ``No job kind here reads sealed material; that waits for the custody design (`GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`) to be reviewed.``
  - With:
    ``No job kind here reads sealed material; that waits for Chris to accept the reviewed custody design (`GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`).``

### 3. NOTE — KIND: WORDING — Run-book step 7 parenthetical omits two rare no-status failure outputs
- **Where:** GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:95
- **Failure scenario:** The parenthetical lists `(the cell printed runner_not_entered, job_not_started, refused, or an interrupted launch)`, which omits `another_package_shadows_the_verified_source` (colab_stage.py:37) and the rare case where `main()` fails reading `launch.json` and prints nothing (colab_runner.py:500-507). The bold trigger ("If the cell ends and there is no `colab-parity.<id>` folder or no `status.json`") already catches every such case, so this is a NOTE.
- **Exact replacement text** in GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:95:
  - Replace:
    ``(the cell printed `runner_not_entered`, `job_not_started`, `refused`, or an interrupted launch): the job never started or its state is unknown. Do not wait for a status file. Runtime → Disconnect and delete runtime, check that Colab lists no active session, copy the one printed line to Claude, and do not run the cell again.``
  - With:
    ``(for example, the cell printed `runner_not_entered`, `job_not_started`, `refused`, `another_package_shadows_the_verified_source`, an interrupted launch, or nothing): the job never started or its state is unknown. Do not wait for a status file. Runtime → Disconnect and delete runtime, check that Colab lists no active session, copy the printed line (or report that nothing was printed) to Claude, and do not run the cell again.``

### 4. NOTE — KIND: CODE — Optional hardening items that can safely wait for the launch-commit review
- **Where:** colab_runner.py:455-456, colab_runner.py:614, test_good_habit_colab.py:1016-1020
- **Failure scenarios (all fail closed today; none blocks merging this PR):**
  1. `public/environment.json` is named in the draft pre-run gate (GOOD_HABIT_COLAB_RUNNER_2026-11-30.md:115) and carries `binding_digest` and `repo_commit` (not `session`), but is not hashed in `report['public_sha256']`. `colab_parity` reads the environment summary directly from `report.json` (which is already bound to the session and approval), so this cannot corrupt a comparison, and a second run under the same approval is already disqualified by the single-folder rule. Still, hashing `environment.json` in `public_sha256` (or checking `report.json['environment']` in the gate) is cleaner before a real run.
  2. At colab_runner.py:614, `torch.cuda.get_device_name(0)` is evaluated before `check_gpu()` checks `device_count() == 1`. On a 0-GPU runtime, PyTorch raises its own error before `check_gpu()` runs. It still stops cleanly in the `stack` phase before any model loads.
  3. The offline tests call `colab_parity.compare_stage()` directly rather than `colab_parity.main()`, and test log tampering by modifying `events.jsonl` (not also `public_transcripts.jsonl`, which goes through the same loop). Both are verified by reading the code and can be added to tests before a real run (none of these needs to happen before this merge).
- **Minimal fix (for launch-commit review, optional):** Add `environment.json` to `public_sha256` (or align the real pre-run gate to check `report.json['environment']`), check `torch.cuda.device_count() == 1` before calling `torch.cuda.get_device_name(0)`, and add a CLI + `public_transcripts.jsonl` tamper test.

## Direct answers to the five review questions

1. **Comparison identity:** `colab_parity.main()` requires `--binding` and calls `compare_stage(args.kaggle, args.colab_stage, args.binding)` (colab_parity.py:181-190). `compare_stage` refuses any stage whose receipt does not match `expected_binding`, refuses any Kaggle folder whose three files (`report.json`, `events.jsonl`, `public_transcripts.jsonl`) differ from the binding's line-ending-normalized hashes (verified equal to `MANIFEST.sha256`), and refuses Colab logs whose hashes differ from `report['public_sha256']`. The moment `public_sha256` is computed (colab_runner.py:455-456) is safe: `run_dry_run()` has returned, every append opens, writes, and closes its file immediately (colab_runner.py:419-421), and nothing in `run_staged()` appends to either log afterwards. Aside from the accepted limit that a person must still confirm the original Drive stage folder has only one job folder, no path remains to produce a credible comparison from the wrong stage, wrong Kaggle reference, or mixed logs.
2. **GPU count:** Sound. `nvidia-smi` queries the GPU driver directly and ignores `CUDA_VISIBLE_DEVICES=0`, so `len(listing) != 1` in `colab_runner.environment()` (colab_runner.py:566-573) rejects a two-GPU runtime before any model loads. It is tested with fake `torch` reporting 1 visible `NVIDIA L4` while fake `nvidia-smi` lists 2 GPUs (test_good_habit_colab.py:897-899, test_good_habit_colab.py:915-918).
3. **Wording and latest notebook entry:** Design choice 7 (line 64), the unit-estimate sentence (line 109), the Checked-list wrong-approval line (line 163), and run-book step 7 (line 95) are all accurate. Only the leftover phrase in Checked-list line 170 (`refused before any source file is opened`) remains overstated (New Finding 1, WORDING). The latest `LAB_NOTEBOOK.md` entry (LAB_NOTEBOOK.md:15585-15591) honestly corrects the round 4 entry for both `verify_sources` and the local model copy, and quotes Chris's "option 1" verbatim as approved when `51d3f1c2` was committed (before Astra became unavailable and Chris asked for Neon).
4. **Whole-change sweep:** Audited receipt gate and notebook cell (fresh temp folder, `-I -B` child, archive validation, interrupt forwarding), single start and duplicate guard (`claim`, settle wait, progress-write guard, final-write ordering, exit code 3), torch build/CUDA/driver checks, Drive and local model copy (`below=drive` parent index arithmetic verified exact), child package-shadow check (`find_spec` covers regular packages, namespace packages, and single-file modules), comparison, plan settings and descriptions, Checked/Not checked lists, and all four `exploratory/good_habit/README.md` commands. No other blocking finding was found.
5. **Scope and safety confirmation:** Confirmed. Across the 16 changed files between `3e5c9965` and `51d3f1c2`, zero Kaggle paths, zero v2 files, and zero `results/` files changed. No Colab code imports, reads, or packages any sealed file, and `colab_run.JOBS` / `select_jobs` / `colab_stage` CLI admit only the public `colab-parity` job (`arm='whole-act'`, `seed=247056`).

## Checked

- Verified clean checkout at exact commit `51d3f1c21486f341629adb9610f76bba3cde8c34` (`git status --short` empty before and after tests).
- Inspected `git diff --stat 3e5c99655b8572691dfdf8c3515db3e6b7845f0a 51d3f1c2` (16 paths; no Kaggle, v2, or `results/` files modified) and full round-5 diff `git diff aafc367e 51d3f1c2`.
- Read in full: `AGENTS.md`, `CLAUDE.md`, `docs/process/ASTRA_GOOD_HABIT_COLAB_REVIEW5_2026-11-30.md`, `exploratory/good_habit/colab_run.py`, `colab_runner.py`, `colab_stage.py`, `colab_parity.py`, `tests/test_good_habit_colab.py`, `docs/process/GOOD_HABIT_COLAB_RUNNER_2026-11-30.md`, `docs/process/GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`, `exploratory/good_habit/README.md`, `.github/workflows/good-habit-offline.yml`, `README.md` header, and the eight Colab entries of `LAB_NOTEBOOK.md` (`15521-15591`).
- Read unchanged Kaggle context (`exploratory/good_habit/runner.py`, `dry_run.py`, `stage.py`, `training.py`; `exploratory/ft1/kaggle.py`, `evaluate_runner.py`; `exploratory/k2_kaggle/core.py`, `ft0b.py`; `exploratory/test1/stage.py`, `exploratory/test1b/stage.py`) and verified `KAGGLE_CONFIG_SHA256`, `KAGGLE_REFERENCE` hashes, and dry-run figures against `results/2026-11-29 v0.24.116 gemma3-12b-none r1 good-habit-dryrun e765c847/` (`MANIFEST.sha256`, `report.json`, `events.jsonl`).
- Ran `python scripts/agent_safe_imports.py -m unittest tests.test_good_habit_colab -v`: **38 discovered, 32 passed, 6 skipped** (the six symbolic-link tests, skipped on Windows where link creation is denied) in 4.228 s. Read all six skipped link tests directly and verified their assertions match the code.
- Ran `python scripts/agent_safe_imports.py -m unittest tests.test_good_habit tests.test_good_habit_v2 -v`: **52 discovered, 51 passed, 1 skipped** (`test_private_hash_and_overlap`, custodian-only) in 70.780 s.

## Not checked

- Hosted CI on Linux (including the six link tests reported as passing on Linux at `aafc367e` in GitHub Actions run 46478436109, job "Good-habit offline review checks", and any hosted CI run at `51d3f1c2`) was not verified offline.
- No network, `pip`, GPU, CUDA, `nvidia-smi`, model/API call, Colab, Kaggle, Modal, or Google Drive access. No keys or sealed files were opened. No edits, commits, pushes, or PR actions were made.
- Live Colab runtime behavior: `local_backend` execution, pinned package resolution on Colab's Python, `CUDA_VISIBLE_DEVICES` vs `nvidia-smi` on a real Colab container, Drive copy speed and cross-machine visibility lag, real interrupt delivery (`SIGINT`) and alarm timing (`SIGALRM`) under native CUDA code, hard runtime kills, compute-unit billing, and Colab account/terms eligibility.
- Before any real run, the full base-model hash list from the Kaggle copy, a final pre-run note in `LAB_NOTEBOOK.md`, a fresh-context review of the exact launch commit, and Chris's exact-commit approval are still separately required.
