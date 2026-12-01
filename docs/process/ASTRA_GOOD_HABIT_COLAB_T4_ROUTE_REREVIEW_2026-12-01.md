# Astra's re-review: good-habit Colab T4 route at 7d822a22 (2026-12-01)

Reviewer: Astra (codex gpt-6.2-astra, high), fresh context, child task "Astra re-review: good-habit Colab T4 route at 7d822a22". The builder (Claude, Opus 5.5) did not review its own code. Verbatim below.

---

### 1. Evidence reviewed

`git rev-parse HEAD` returned `7d822a226107bd99ee819a244af7f64fd6e45281`. The local `b1b2-good-habit-colab-2` branch resolved to the same commit. I reviewed both requested diffs, from `14ce08f6` and from `89ff075c`.

- Prior finding and reason for the fix — [Astra’s previous review](docs/process/ASTRA_GOOD_HABIT_COLAB_T4_ROUTE_REVIEW_2026-12-01.md), [last two notebook entries](LAB_NOTEBOOK.md#L15779), and [revised run book](docs/process/GOOD_HABIT_COLAB_RUNNER_2026-11-30.md#L95).
- Launch and execution — [notebook cell](exploratory/good_habit/colab_stage.py#L40), [Colab settings](exploratory/good_habit/colab_run.py#L117), [child entry point](exploratory/good_habit/colab_runner.py#L498), [dry-run sequence](exploratory/good_habit/dry_run.py#L163), and [training and checkpoint code](exploratory/good_habit/training.py#L79).
- Shared dependencies and tests — [evaluation loader](exploratory/ft1/evaluate_runner.py#L325), [training loader](exploratory/ft1/kaggle.py#L152), [wheel installer](exploratory/k2_kaggle/core.py#L369), [public case inventory](exploratory/test1/stage.py#L65), and [new regression test](tests/test_good_habit_colab.py#L933).

### 2. Checked and not checked

**The previous blocker is fixed.** The notebook starts a fresh Python process. Its backend installs the pinned stack, sets the Colab wheel folder, and then makes the first checked wheel install. The dry run subsequently calls the evaluation loader for the base model, the training loader for each of the two training runs, and the evaluation loader again for the saved adapter. Both loaders look up `install_wheels` on the same `core` module at call time. Every call therefore uses `/content/good-habit-wheels`, requires exactly one matching wheel, checks its SHA-256, and installs with `--no-index --no-deps`. The only production call that changes the default is inside the Colab backend. None of the Kaggle runners or stage scripts activates it. [Backend setup](exploratory/good_habit/colab_runner.py#L651) · [Shared installer](exploratory/k2_kaggle/core.py#L369)

**I found no other Kaggle-only assumption that would break this Colab route.** I traced the notebook’s GPU check, Drive mount, receipt and source checks, child launch, model copy, public case generation, tokenization, scoring, training, checkpoint save and reload, adapter comparison, final evaluation, and report writes. One Kaggle fallback remains in `resolve_model_path`. Both loaders pass the verified local model directory, whose required `config.json` makes the resolver return before searching `/kaggle/input`. The saved adapter is opened by its explicit local path. The child inherits the offline model flags, the public case deck is included in the source inventory, and training writes under `/content` before copying evidence to the stage folder on Drive. [Model copy](exploratory/good_habit/colab_runner.py#L334) · [Model resolver](exploratory/k2_kaggle/core.py#L484) · [Adapter loading](exploratory/good_habit/colab_runner.py#L677)

**T4 selection passed.** Comparing the two settings dictionaries returned exactly two differences, `accelerator` and `gpu_names`. The T4 cell requires one reported device named `Tesla T4` before mounting Drive. The generated-cell test accepts one `Tesla T4` and rejects an L4, two T4s, and `NVIDIA T4`. [Cell check](exploratory/good_habit/colab_stage.py#L66) · [T4 test](tests/test_good_habit_colab.py#L295)

**Offline tests:** 44 selected by name, **38 passed, 0 failed, 0 errors, 6 skipped**. The six skips were link-creation checks on this Windows host. The four tests that read retained results were excluded before execution and are separate from those skips.

**Not checked:** Actual Drive access and free space, package installation on a fresh Colab runtime, model loading, GPU memory, training, and elapsed time. No network or model calls were made, and no restricted files were opened.

### 3. Ranked findings and judgment

1. **Non-blocking — the new test covers both real loaders but misses removal of the backend setup call.** I checked both cases in memory. Disabling the wheel-folder helper made the test fail. Removing only the call from `local_backend` left the test green because the test invokes the helper itself. With the helper active, the test reaches both real loaders, records two offline install commands, and rejects a tampered wheel. The production call is present in the right place at this SHA. A test that enters through `local_backend` and reaches the first loader would protect that connection against a future deletion. [Production call, line 651](exploratory/good_habit/colab_runner.py#L651) · [Direct helper call in the test, line 959](tests/test_good_habit_colab.py#L959)

### 4. Verdict

**READY WITH NOTES** to stage `colab parity 3` with `--accelerator T4` at `7d822a226107bd99ee819a244af7f64fd6e45281` and ask Chris for fresh approval. **Zero blocking findings.** The remaining note concerns future regression coverage. Launch still requires Chris’s approval for the newly generated binding.
