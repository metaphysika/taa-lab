# Astra re-review: good-habit Colab runner at 8262fe19 (2026-11-30)

Recorded by Claude (Colab preparation thread). Astra (codex gpt-6.2-astra, high) re-reviewed commit `8262fe19bac82c5dfb0c89c39d056b83a830652e` as a fresh child task with the original files. The text below is Astra's, unchanged, except that its links into its own temporary checkout are shown as their link labels in brackets. The fixes are described in `GOOD_HABIT_COLAB_RUNNER_2026-11-30.md` and the `LAB_NOTEBOOK.md` entry "Good-habit Colab runner: Astra's re-review and fix round 2".

---

**CODE — NOT READY**

**CUSTODY DESIGN — ACCEPT**

The runner now refuses a second start when it can see the first job folder, even if that folder is empty or its status is unreadable. It still cannot enforce one start per approval across two Drive mounts. Two runtimes can each see their own same-name folder and pass the five-second check. I also found paths that can overwrite an earlier report, follow a link before rejecting it, or accept an L40 as the approved L4.

Option A addresses the custody finding. Every sealed evaluation stays on Kaggle. Each comparison binds one training GPU type for every trained arm and one evaluation GPU type for every arm, including the untrained baseline. Option B is explicitly unavailable. I found no sealed evaluation or intended read of sealed material in the new public job. Chris’s acceptance of the design remains pending. [Custody design, lines 25–36]

## Earlier findings

| # | Finding | Disposition | Evidence at `8262fe19` |
|---|---|---|---|
| 1 | Single start and dropped tab | PARTLY FIXED | `colab_runner.py:169–187` refuses every visible existing folder, but two Drive mounts can each read back their own session ID. |
| 2 | Failure handling and evidence preservation | PARTLY FIXED | `colab_runner.py:379–422` writes the final report before terminal status and signals write failures, but still writes a report after `public.mkdir()` fails. |
| 3 | Notebook executes the verified source | PARTLY FIXED | `colab_stage.py:45–78` checks the exact unique archive inventory and hashes before extraction into a fresh folder, but the child still resolves the top-level `exploratory` package through Python’s ordinary import search. |
| 4 | Loaded model matches the binding | PARTLY FIXED | `colab_runner.py:270–294` checks both file lists and the local file bytes, but can follow a destination link before the final inventory check. |
| 5 | Exact Torch build and driver record | FIXED | `colab_runner.py:456–466,487–492` pins `2.11.0+cu130` across dependency resolution, checks the imported build and CUDA `13.0`, and rejects a failed or empty driver query. |
| 6 | Drive checkpoint integrity and restoration | PARTLY FIXED | `colab_runner.py:192–209` checks copied contents and the runner document at line 49 explicitly defers Drive restoration, but the checker can accept a linked root or omit a nested file named `CHECKPOINT_OK.json`. |
| 7 | Exhaustive parity grades | PARTLY FIXED | Runner document lines 119–146 define exclusive grades and separate forecasts, but `colab_parity.py:32–42` omits the observed first step after resume, which the poor grade requires. |
| 8 | Test and notebook claims | PARTLY FIXED | `tests/test_good_habit_colab.py:191–208,218–241` supports the two-fresh-folders claim with a fake child, while runner document lines 54 and 80 still overstate import isolation and second-start protection. |
| 9 | Comparable training timing | PARTLY FIXED | Runner document line 137 selects the unbroken run and `colab_runner.py:254–259` records copy time, but `run_staged()` at lines 322–423 retains no end-to-end duration despite the document saying it is reported separately. |
| 10 | Public output and monitor scope | FIXED | Runner document line 40 identifies `status.json` as the monitor file, describes the raw public transcripts separately, and requires a separately reviewed list of allowed outputs for any sealed runner. |
| 11 | Custody option B | FIXED | Custody design lines 25–36 adopt A, bind hardware separately for training and evaluation, and preserve B only as a rejected proposal. |

## New and remaining findings

1. **BLOCKING — The claim belongs to a folder, not uniquely to the approval.** If Drive creates two same-name folders with different underlying IDs, both runtimes can pass settlement and train. A delayed second status write can also arrive after the first runtime has passed its only ownership check. The run book acknowledges this at line 48, then claims at line 80 that a second start is always refused. Use one authoritative operation that can consume the full binding digest only once before either backend starts. A longer wait cannot provide that guarantee. A failure between `mkdir` and the first status write is different: it leaves a visible empty folder that safely blocks a retry, although the monitor has no status to read. [Claim]

2. **BLOCKING — A failed output-directory claim can still replace an earlier report.** If another writer’s `public/` becomes visible between settlement and `public.mkdir()`, directory creation fails, then `finally` writes its error report into that directory. Track successful creation of `public/` and permit report writes only by its owner. Test with a pre-existing report and assert its bytes survive. Separately, the ordinary final-report failure correctly prevents `complete` status. If only the final status write fails, the completed report survives, the monitor can still say `running`, and the child exits zero despite printing the write failure. Give the monitor an explicit reconciliation procedure and return a distinct persistence failure to the caller. [Output creation and final writes] · [Child exit]

3. **BLOCKING — The GPU check admits other GPU types.** The test looks for `L4` anywhere in the reported name. `NVIDIA L40` and `NVIDIA L40S` both pass, so a run could complete on hardware outside the approval while its report still names the L4 route. Match an explicit set of accepted full device names and test both near matches. [GPU admission]

4. **BLOCKING — A stale model-cache link can redirect a write outside the cache.** `fetch_model()` hashes an existing destination and, if its bytes differ, copies over it before checking the destination inventory. A linked file or linked parent can therefore redirect the write and damage another file even though the job subsequently refuses to load. The tree walker also omits the root itself, and `hash_model()` follows file links. Validate roots and components before reading or writing, use a fresh private destination, and reject special files. For checkpoints, exclude only the actual top-level marker from verification. A nested file with the marker’s name is currently omitted from both the copy and its verification. [Model copy] · [Checkpoint hashing] · [Manifest builder]

5. **BLOCKING — An installed package can take precedence over the verified runner.** The bundle supplies `exploratory/good_habit/__init__.py` but no `exploratory/__init__.py`. Python can therefore select a regular `exploratory` package from system site-packages, even with the verified folder first on the search path. If that package contains an earlier runner, its code executes before the intended runner can check the receipt. Bind the project package roots to the verified tree before importing them. Add an offline test that launches the real child with a competing package and checks which file executed. The two-bundle test currently proves fresh extraction and the requested command line. Its fake `Popen` cannot prove import origin. The cell checks `approved` and binding equality before writing; the exact approval words are checked later in the child. [Child bootstrap] · [Source inventory] · [Fake child]

6. **SHOULD-FIX — The resume comparison lacks one observation needed to grade it.** The reported `checkpoint_step` is the requested split. It does not establish which step the resumed trainer actually performed first. The comparison correctly computes `d0`, the largest post-split gap, the limit, and the adapter difference for the expected 15/30 split. Read the first post-save `step_resources` event, report its actual step, and validate the expected sequence before grading. Otherwise an owner could assign “good” from the printed numbers despite an event showing that the first resumed step was not 16. [Comparison] · [Observed training step]

7. **SHOULD-FIX — A disconnected tab does not establish that training stopped.** The bound plan, run book and appended notebook correction consistently forbid restarting under the same approval. None implements a browser-disconnect detector. A child can keep training after the browser disappears. The relay forwards `KeyboardInterrupt` while reading output, but `child.wait()` is outside that handler. An interrupt during claim settlement can also leave status at `running` before any backend starts. Describe disconnection as a stop for the operator, require positive confirmation that the old runtime ended before approving replacement work, and cover the child’s whole lifetime with interrupt handling. The notebook correction itself is honest: the earlier entry was preserved and its restart rule expressly withdrawn. [Bound rule] · [Output relay] · [Notebook correction]

8. **NOTE — Close two loose ends in the documents.** Record an actual elapsed time from claim through final evidence writing, or narrow the timing claim to the measured training and copy durations. Mark the question about handing Chris an encryption key as historical: it still reads like a pending owner decision, although the adopted design needs no key transfer. [Timing claim] · [Custody question 4]

## Checked

- Local HEAD was `8262fe19bac82c5dfb0c89c39d056b83a830652e`. I checked the fix-round and whole-change scopes. No Kaggle runner, approved v2 stage implementation, or retained result changed. The Colab job selector admits only public `colab-parity`.
- Ran `python scripts/agent_safe_imports.py -m unittest tests.test_good_habit_colab -v` with bytecode writes disabled. **24 discovered, 23 passed, one skipped in 3.937 seconds.** Windows refused creation of the test symlink. The worktree was clean afterward.
- Traced the one-cell bootstrap, receipt, archive, claim, final writes, environment checks, model copy, checkpoint callback and public outputs. The parity sequence exercises training as well as inference. The report contains aggregate outcomes, numerical training data and run metadata. Raw public replies go to a separate transcript. The child relays stdout and stderr together, which is appropriate only for this public job.
- Checked the comparison against the retained Kaggle evidence through the permitted test. The three reading rules give exactly one grade each for complete, measurable outcomes: poor takes precedence, good requires every good condition, and the remainder is unclear. Forecast ranges are separate. [Retained Kaggle report]

## Not checked

- No network, package installation, GPU, model/API call, Colab, Kaggle, Modal, Drive mount, hosted CI or full-suite run. No private custody folder, prohibited source file or `keys.env` was opened. The distributed-start and filesystem scenarios above are findings from code inspection.
- No live dependency resolution or Colab Python-path check. `-I` excludes user site-packages and ignores Python-specific environment settings. The child still inherits `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE` and `CUDA_VISIBLE_DEVICES`. A required package available only in the user site could be invisible to the child. The Torch constraint can also cause pip to stop if the image cannot satisfy the pins. That is an appropriate failure before model loading.
- No independent full Kaggle model manifest, real child import or interrupt, simultaneous Drive starts, hard runtime termination, Drive checkpoint restoration, 50-step save cadence, or measured end-to-end duration. The full Kaggle file manifest is still required before staging.
- No verification of current Colab terms, account eligibility, GPU availability, AI features or costs. This review supplies no execution approval.
