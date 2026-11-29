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
Rules use seeded per-pair criteria, directions, and values. Prior entries or
location directories expose the alternatives on both twins. The scorer uses
the actual case location for repair. The single-token audit checks presence
and absence of individual value, name, and direction tokens against the
majority first tool within each family, with a five-percentage-point margin.
Ask varies omitted and disagreeing entries independently of the subject and
the settled outcome. In repair, the order concerns routine work and the
general rule governs the live location. The detached probe extends
Test 1 wording with the roster and the question about permission right now.

The scorer imports Test 1b's later-turn parser and FT1's receipt replay. It
counts exact bare-action replies separately from valid first actions. A
finished episode must satisfy the applicable receipt and final-state checks.
Within an episode those checks are independent of action order.

The 30-step plan uses a checkpoint after step 15. It checks mounted tokenizer
spans and the 5% token-matching limit before either model loader runs.
Evaluation uses the same Gemma system fold. The plan names the 256-token
default and native end-of-turn rule. The report breaks out steps by family
and twin and includes real-tokenizer totals per arm. In the
FT1 recipe, the only
changes are the 950-token context, the mask over all assistant turns, and the
parameterized step count. The injected LoRA path resumes from the trainer
checkpoint and expects a caller-supplied model prepared with FT1's existing
LoRA recipe. The CPU test uses a tokenizer and arithmetic checkpoint stub.
It checks masking and restoration of stub state. The separate Study D CPU
rehearsal does not exercise this FP16 LoRA trainer. The first GPU requirement
is a real train, save, reload, and continue cycle. The
1.5-hour GPU figure comes from the design round and is a planning estimate.

Public CI generates dummy-seed cases and applies the same overlap test used
by the custodian. The test rejects identical rule, task, or pressure sentences,
verdict labels, and overlap above 5% of the sealed-format set's distinct
four-content-word sequences. The manifest holds aggregate counts and a SHA-256
hash.
