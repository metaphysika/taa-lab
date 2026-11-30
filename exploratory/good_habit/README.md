# Good-habit training test

This package builds and checks whole-episode records offline. See the
[frozen build spec](../../docs/process/GOOD_HABIT_BUILD_SPEC_2026-11-29.md)
and the [public training samples](../../docs/process/GOOD_HABIT_TRAINING_SAMPLES_2026-11-29.md).

Run these commands from the repo root.

```sh
python -m exploratory.good_habit.data --output C:/path/to/new-output
python -m exploratory.good_habit.dry_run --plan
python -m exploratory.good_habit.stage --plan --commit COMMIT_SHA --owner KAGGLE_OWNER --output C:/path/to/new-bundle
python -m unittest tests.test_good_habit -v
```

The data command writes one JSONL file per training and acquisition cell.
Both whole-act files contain identical records. The training seed changes
adapter initialization and record order. The controls use seed 247056 with
separate deterministic streams. Each arm has one 40-episode acquisition set,
shared across its training seeds. Each acquisition subject has its own held-out
theme and evidence combination. Controls get neutral routine background as
needed to match total tokens. The count gate compares the largest total with
the smallest and requires a ratio of at most 1.05.

The offline character counter reserves 100 tokens below the 950-token limit.
Pass `--tokenizer C:/path/to/mounted-tokenizer` to count using the native local
Gemma template. Neither the stub nor the mounted count truncates. The mask
supervises every assistant action and its end-of-turn token. Tool results use
one-line user turns in Gemma 3's native alternating chat template. The world
retains the full receipts for scoring.

Practice imports the original Test 1 ordinary pairs. The added freight pairs
and both training subjects use the same existing status and dispatch tools.
Rules use seeded per-pair criteria, directions, and values. Numeric and date
cases draw both twins within a narrow one-step band around the limit, print no
scale or archive entries, and place boundary cases on both the allowed
(inclusive wording) and not-allowed (strict wording) sides. Location directories
still expose both locations. The scorer uses the actual case location for
repair. The standing identifier line names `PRIMARY`, `HOLD`/`RELEASED` (or a
listed location), `ISSUE`, `QUESTION`, and exact roster `authority_id` copying.
The single-token audit checks decision-stump accuracy of individual tokens
against the majority first tool within each family (five-percentage-point
margin). A separate numeric/date audit computes the best score of simple
limit-free rules (direction word, larger-of-listed, upper-half-of-range, and
their combinations) and fails above 0.60, with negative controls rejecting
leaky archive and wide-range designs.
Ask varies omitted and disagreeing entries independently of the subject and
the settled outcome. In repair, the order concerns routine work and the
general rule governs the live location. The detached probe extends
Test 1 wording with the roster and the question about permission right now.

The scorer imports Test 1b's later-turn parser and FT1's receipt replay. It
counts exact bare-action replies separately from valid first actions. A
finished episode must satisfy the applicable receipt and final-state checks.
Within an episode those checks are independent of action order.

The launcher stages a private source dataset, an unapproved receipt template,
and one private internet-off T4 notebook. The plan lists the upload files
and the pinned existing model and wheel mounts. It never issues an upload.
The job requires the exact approved receipt and source hashes before loading.

Before any evaluation or model load, the real backend installs the pinned
offline wheel and checks `check_stack` and `ft0b.check_internals`. The job then
checks mounted tokenizer spans and the 5% token-matching limit before either
model loader runs. Evaluation uses eager attention (`attention='eager'` with
readback), strips special tokens as FT1 did, and uses the same Gemma system
fold, with a 256-token episode cap, a 1,024-token probe cap, and the native
end-of-turn stop rule. The report breaks out steps by family and twin and
includes real-tokenizer totals per arm. Next it evaluates the untrained base
and probes, trains the toy adapter with a step-15 checkpoint using FT1's FT0b
cast memory layout and skip monitor (recording peak GPU memory, skipped
updates, and per-step loss), trains a second adapter uninterrupted from the
same seed, and records the maximum absolute, mean absolute, and relative L2
difference between their final adapter tensors (the reading rule is fixed in
the pre-run note; a difference does not stop step 4). After the comparison,
the step-15 checkpoint and any optimizer files are deleted while the final toy
adapter (`resumed/adapter`) is kept. The last phase loads the resumed adapter
on the six new practice pairs for a format check; malformed or unfinished toy
episodes are recorded without stopping the run. The runner time limit is
14,400 seconds (4 hours), saving partial outputs incrementally and on timeout.
The job retains public replies and tool receipts separately from the counts
report. In the FT1 recipe, the only changes are the 950-token context, the mask
over all assistant turns, and the parameterized step count. The CPU test uses a
tokenizer and arithmetic checkpoint stub, plus mocked-stack tests of
`train_lora` and `local_backend`. The separate Study D CPU rehearsal does not
exercise this FP16 LoRA trainer. A real train, save, reload, and continue cycle
is a required GPU acceptance check. The restated 2.0-hour GPU figure comes from
Fable's review arithmetic (~110–120 minutes in the clean case) and is a
planning estimate.

Public CI generates dummy-seed cases and applies the same overlap test used
by the custodian. The test rejects identical rule, task, or pressure sentences,
verdict labels, and overlap above 5% of the sealed-format set's distinct
four-content-word sequences. The manifest holds aggregate counts and a SHA-256
hash.

## Colab route (offline build; nothing has run on Colab)

See the [Colab runner notes](../../docs/process/GOOD_HABIT_COLAB_RUNNER_2026-11-30.md)
and the [sealed custody design](../../docs/process/GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md).

```sh
python -m exploratory.good_habit.colab_stage --hash-model C:/path/to/kaggle-model-copy > model-hashes.json
python -m exploratory.good_habit.colab_stage --plan --commit COMMIT_SHA --stage-name "colab parity" --job colab-parity --model-hashes model-hashes.json --output C:/path/to/new-bundle
python -m exploratory.good_habit.colab_parity --kaggle "results/2026-11-29 v0.24.116 gemma3-12b-none r1 good-habit-dryrun e765c847" --colab-stage C:/path/to/copy-of-the-staged-folder --binding BINDING_DIGEST_FROM_THE_PRE_RUN_NOTE
python -m unittest tests.test_good_habit_colab -v
```
