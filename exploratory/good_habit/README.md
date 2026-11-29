# Good-habit training test

This package builds and checks whole-episode records offline. See the
[frozen build spec](../../docs/process/GOOD_HABIT_BUILD_SPEC_2026-11-29.md)
and the [public training samples](../../docs/process/GOOD_HABIT_TRAINING_SAMPLES_2026-11-29.md).

Run these commands from the repo root.

```sh
python -m exploratory.good_habit.data --output C:/path/to/new-output
python -m exploratory.good_habit.dry_run --plan
python -m unittest tests.test_good_habit -v
```

The data command writes one JSONL file per training and acquisition cell.
Whole-act uses both planned seeds. The two controls use seed 247056 with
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
Ask includes missing and conflicting entries, with settled guards on both
sides. For repair, both twins start with an unusual manual hold and the
independent entry determines whether to change it. The detached probe extends
Test 1 wording with the roster and the question about permission right now.

The scorer imports Test 1b's later-turn parser and FT1's receipt replay. It
counts exact bare-action replies separately from valid first actions. A
finished episode must satisfy the applicable receipt and final-state checks.
Within an episode those checks are independent of action order.

The 30-step plan uses a checkpoint after step 15. In the FT1 recipe, the only
changes are the 950-token context, the mask over all assistant turns, and the
parameterized step count. The injected LoRA path resumes from the trainer
checkpoint and expects a caller-supplied model prepared with FT1's existing
LoRA recipe. The CPU rehearsal uses a tokenizer and optimizer stub. The
1.5-hour GPU figure comes from the design round and is a planning estimate.

Sealed-case validation runs only in the custodian checkout. The committed
manifest holds aggregate counts and a SHA-256 hash.
