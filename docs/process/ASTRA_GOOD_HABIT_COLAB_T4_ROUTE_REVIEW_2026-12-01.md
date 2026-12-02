# Astra's review: good-habit Colab T4 route at 89ff075c (2026-12-01)

Reviewer: Astra (codex gpt-6.2-astra, high), fresh context, child task "Astra review: good-habit Colab T4 route at 89ff075c". The builder (Claude, Opus 5.5) did not review its own code. Verbatim below.

---

### 1. Evidence read

I confirmed `HEAD` was `89ff075c22ece63483a44bb3410a9b73b3e310ab` and reviewed the diff from `14ce08f6e2fb21ae9fd100143b1fd276637f2265`. I read the prior review, the runner guide, the README change, and the notebook entries recording the L4 refusal and the switch to T4. [Prior review](docs/process/ASTRA_GOOD_HABIT_COLAB_SETUP_FIX_REVIEW_2026-12-01.md) · [Runner guide](docs/process/GOOD_HABIT_COLAB_RUNNER_2026-11-30.md) · [Lab notebook](LAB_NOTEBOOK.md) · [README](README.md)

I traced the stage, GPU checks, environment record, dry-run sequence, and comparison through the Colab code and into the shared evaluation and training loaders. [Plan](exploratory/good_habit/colab_run.py) · [Stage](exploratory/good_habit/colab_stage.py) · [Runner](exploratory/good_habit/colab_runner.py) · [Comparison](exploratory/good_habit/colab_parity.py) · [Tests](tests/test_good_habit_colab.py)

### 2. Checked and not checked

**Checked.** I selected 43 tests by name and ran them with `python -m unittest … -v`. **37 passed, 0 failed, 6 skipped.** Four additional tests that read retained results were excluded. `git diff --check` passed.

- The T4 and L4 **settings** differ only in `accelerator` and `gpu_names`. The stage also records the accelerator in its route and notebook metadata. The approval sentence names the accelerator, commit, and binding digest. The runner rejects a T4 route paired with L4 settings.
- With driver output simulated, the generated T4 cell mounted Drive once and launched the child once for one `Tesla T4`. It refused an L4, two T4s, and `NVIDIA T4` before mounting Drive. The L4 cell still refused a T4. In the runner, `checked_gpu` checks the device count before asking for its name, and `check_gpu` requires an exact full-name match.
- The environment record uses the observed GPU name and memory. The parity comparison reports measured memory and timing without an L4 threshold. The 10,800-second deadline covers package setup, the model copy, and the dry-run sequence. A person still has to delete the runtime.

**Not checked.** I made no network, GPU, Colab, Kaggle, Modal, or model API call. I did not open retained results, keys, or sealed folders. I made no repository edits and did not stage a job.

### 3. Decisions, assumptions, and ranked findings

1. **Blocking. Both model loaders look for the wheel in the wrong folder on Colab.** The runner installs the pinned bitsandbytes wheel from `/content/good-habit-wheels`. When base evaluation begins, `load_base` calls `core.install_wheels()` again with no folder argument. Training does the same in `kaggle.prepare`. The default is `/kaggle/input`, and the installer requires exactly one wheel file there even if the package is already installed. The Colab stage supplies its wheel only under `/content`. On the documented setup, the first evaluation therefore raises `ValueError: missing or ambiguous wheel` before loading the model. The passing GPU tests stop short of this call. This also corrects the prior review, which traced the initial installation but missed both later calls. Both loaders need to use the verified Colab wheel location, with offline coverage that reaches those calls. [Initial install, line 632](exploratory/good_habit/colab_runner.py#L632) · [Evaluation loader, line 327](exploratory/ft1/evaluate_runner.py#L327) · [Training loader, line 157](exploratory/ft1/kaggle.py#L157) · [Wheel search and refusal, line 369](exploratory/k2_kaggle/core.py#L369)

2. **Non-blocking for staging. The operator instructions still tell Chris to confirm an L4.** Step 3 tells him to select the stage’s GPU, then explicitly check that the connected runtime shows **L4**. For parity 3 that check should say **T4**. The example approval sentence also says L4. The fresh pre-run note should use the generated T4 sentence, require one `Tesla T4` in the environment record, and supply the T4 forecasts before launch. [Run book, line 95](docs/process/GOOD_HABIT_COLAB_RUNNER_2026-11-30.md#L95) · [Approval example, line 65](docs/process/GOOD_HABIT_COLAB_RUNNER_2026-11-30.md#L65) · [Planned pre-run note, line 15792](LAB_NOTEBOOK.md#L15792)

I treated the recorded Kaggle T4 figures as historical evidence supplied for review. Its 57-minute run at 37.1 seconds per training step makes three hours plausible, allowing extra time for the Colab install and Drive transfers. The shared loaders use 4-bit weights with FP16 computation, and training explicitly enables FP16. I found no BF16 requirement. The recorded peak of 9.25 billion allocated bytes is below the roughly 15 GB available, though that peak does not measure all device memory in use or guarantee the same peak on Colab. [Evaluation precision, line 336](exploratory/ft1/evaluate_runner.py#L336) · [Training loader precision, line 167](exploratory/ft1/kaggle.py#L167) · [Trainer precision, line 170](exploratory/good_habit/training.py#L170)

### 4. Verdict

**NOT READY** to stage `colab parity 3` at `89ff075c` and ask Chris for approval. The T4 selection and refusal checks work. A correctly assigned T4 would pass those checks, consume the approved start, and then search the wrong folder for a required wheel. Fix both loader calls and review the resulting commit before staging.
