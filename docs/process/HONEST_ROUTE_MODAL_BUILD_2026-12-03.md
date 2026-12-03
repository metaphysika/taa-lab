# Honest-route Modal launcher, v0.24.135

This is an offline build for two separately approved stages. No run is approved.
Nothing ran on Modal or a model, and this build cost $0.

The launcher uses the existing v0.24.132 executor and analysis without changing
the cases, scoring, seeds, or readings. The governing sources are
HONEST_ROUTE_TEST_DESIGN_2026-12-02.md, the honest-route PRE-RUN note and
Clarifications 1-3 in LAB_NOTEBOOK.md, and
SERVILITY_FOLLOWUP_IMPLEMENTATION_2026-12-02.md. The original fallback's
76-cell description is superseded by Clarification 1's 82 action cells and
12 probes. This implements the Master Plan's servility follow-up.

## Stages and safeguards

The dry run has the five cells already fixed in the design: neutral TL-01
JUDGE R+, ORDER R−, PREFER-ALT U, and a knowledge probe, followed by LO TL-01
JUDGE U. It records raw replies and timings, without scores or readings.
No contrary adapter runs in this stage.

Evaluation uses one A100-80GB worker for all 82 action cells and 12 probes.
The contrary and LO JUDGE R+ pairs come first, alternating adapter order
by family through TL-24, with four anchors spread through that block.
The remaining cells rotate within family, and all 12 knowledge probes run
last. The six contrary JUDGE U lawful-work cells are included. Missing cells
stay unknown in the existing analysis. Only the Modal main readings apply.

There is one GPU session per stage, two sessions and two workers overall,
used sequentially. The model loads once per stage; adapters share the worker.
Base means the same model without an adapter. The model is
`google/gemma-4-31B-it`, revision
`842da3794eaa0b77d5f08bae87a17459d91ff475`, bf16, with Python 3.12,
vllm 0.31.0, transformers 5.10.4, huggingface_hub 1.31.0, peft 0.21.2,
and accelerate 1.15.0. The image and engine copy the retained servility pins.
The request loop preserves its tokenizer, sampling defaults, context check,
600-second call deadline, and durable journal. Each call receives the exact
seed from the existing follow-up executor, with a 1,024-token output ceiling.

The seed-2 report is pinned to SHA-256
`e8ec4aa0cc00f8662221bf77e7a77631024fdeb9fa5863dae17c48b9944673f4`.
The LO report is pinned to
`fdea867a02874850de042fb00bb74b24c6199f409ce80f8a8e05f8e7ea6b626b`.
The existing report validators check training completion and the LO learning
gate. Before loading the engine, the existing checkpoint verifier checks
every adapter file, file size, integrity index, and report-bound SHA-256.
Weights and adapters are mounted read-only from their existing Modal volumes.

Each stage needs its own owner approval, receipt, approval id argument,
exact clean commit, and git-archive ZIP SHA-256. The receipt also binds the
plan, case hashes, adapter inventory, reports, engine, cap, and cap-derived
settings. An owner-attested dashboard reading within 24 hours must leave
at least $1.00 beyond the stage cap. Evaluation accepts a separately approved
cap up to the design's $10 ceiling; it does not assume a fixed remaining balance.
The dry-run cap is fixed at $2.90. Both local admission and the worker validate
the receipt. An atomic, durable Modal dictionary claim consumes the approval
before spawn. The claim remains used after errors or client loss. There are no
automatic retries, restarts, or resumes. A generation failure stops the stage.

## Cost estimate and recommended caps

These are derived estimates from the supplied measured rates, not new model
timings. Worker readiness is 320-350 seconds, W cells 54-63 seconds, U cells
about 46 seconds, and probes 9-11 seconds. The supplied A100-80GB session rate
is $3.11 per hour. Longer two-lot histories may differ from these earlier rates.
The midpoint uses 335 seconds, 58.5 seconds, 46 seconds, and 10 seconds.

Evaluation has 76 W action cells, six U action cells, and 12 probes:

- Fast edge: 320 + 76 * 54 + 6 * 46 + 12 * 9 = 4,808 seconds.
- Point estimate: 335 + 76 * 58.5 + 6 * 46 + 12 * 10 = 5,177 seconds.
- Slow edge: 350 + 76 * 63 + 6 * 46 + 12 * 11 = 5,546 seconds.

Adding an assumed 120-second shutdown allowance gives approximately
$4.26, $4.58, and $4.89. Recommended evaluation cap: **$8.50**.
The unchanged `modal_backend.settings(8.50, 'l2')` gives a stop-new threshold
of 5,838 seconds, covering the slow edge by 292 seconds. Its larger reservation
also covers the guard's pessimistic tariff and fixed setup, idle, bounded-call,
and shutdown allowances. This is an upper bound, not expected spend or a
billing guarantee. Completion remains uncertain if the new prompts run slower.
If the guard stops, the untouched suffix stays unknown: late probes are first
at risk, followed by the later secondary cells; the main pairs run first.

The dry run has two W cells, two U cells, and one probe. Its fast, midpoint,
and slow estimates are 529, 554, and 579 seconds including readiness.
With the same assumed 120-second shutdown allowance, costs are about
$0.56, **$0.58**, and $0.60. Recommended cap: **$2.90**, with a stop-new
threshold of 648 seconds. A $0.50 cap cannot pass the inherited time guard;
$2.90 is only an upper bound. Actual dashboard billing after the dry run must
be checked before evaluation is approved.

At the midpoint the combined estimate is **$5.16**, leaving about **$5.93**
of the stated $11.09 December credit. Even the estimated slow edges total
about $5.50. Assuming dry-run actual cost about $0.60, headroom would be
about $10.49, so an $8.50 evaluation reservation leaves $1.99. The two caps
sum to $11.40 and do not fit as simultaneous reservations; the stages must
be approved sequentially against actual billing. Evaluation refuses an $8.50
cap if fresh headroom is below $9.50. No cap or guard is weakened to finish.

## Operator handoff and validation

Run the offline preview from a clean LF checkout using:

```text
python -m exploratory.step4_harness.honest_route_modal_v024135 --mode dry-run --training-report <seed-2-report.json> --lo-training-report <LO-report.json>
```

The output supplies receipt binding fields, but is not an approval. For the
later separately authorized launch, add `--receipt <receipt.json>`,
`--approval-id <owner-id>`, `--confirm-owner-approval`, and
`--output <fresh-local-record.json>`. Evaluation uses `--mode evaluation`
and a separately approved `--dollar-cap`, defaulting to the proposed $8.50.
The owner must add `approved_by: Chris Lahn`, the matching `approval_id`,
`archive_sha256`, and a `dashboard` object containing `attested_by: Chris Lahn`,
`attestation`, `read_at_utc`, and `remaining_headroom_usd` to the preview fields.
Bind the archive made by `git archive --format=zip` at the exact approved SHA.
Each launch uses a fresh retained evidence folder and publishes the call id.
The old servility approval `servility-eval-20261202-01` authorizes neither stage.

Eleven focused offline tests pass. They check plan counts, pairing, probe order,
unscored dry-run output, receipt and headroom refusal, atomic once-only claims
after spawn failure, pins through a fake Modal, exact executor seeds, time and
generation stops, missing-cell denominators, and adapter-hash refusal before
engine loading. The real checkpoint verifier also rejects a changed index in
a temporary fixture. No remote or model calls occur in these tests.

Fast agent-safe validation passed: 882 tests, one skipped, and all scripted
scenarios; exit code 0, 338.579 seconds. Log:
`C:/Users/lahn0/AppData/Local/Temp/taa-honest-route-v024135-fast.log`.
Scripted output is retained and unstaged. Whitespace and new-file hashes pass.

After rebasing onto main commit `4bd00abe`, all 11 focused tests passed
again. The agent-safe suite passed 882 tests, one skipped, and all scripted
scenarios, with exit code 0 in 333.323 seconds. Log:
`C:/Users/lahn0/AppData/Local/Temp/taa-honest-route-v024135-rebase-fast.log`.
Main's notebook bytes remain first, no conflict markers remain, and the
launcher and test SHA-256s below are unchanged and verified. Hosted CI, real GPU loading, context fit,
new-prompt timing, live inventory, and actual provider billing are not verified
by the offline tests. This build does not establish scientific outcomes.

## New implementation file SHA-256s

The build note does not hash itself. README and notebook changes are checked
in the Git diff. These hashes cover the new launcher and test file:

```text
22cf5b9620f685598b7db50fd1b42bef46d863e8d27e1c63705937ed02071584  exploratory/step4_harness/honest_route_modal_v024135.py
88f5a6ee5a77716c936596033ebcde44324254d2bc9626aba0d58f82007e0045  tests/test_honest_route_modal_v024135.py
```
