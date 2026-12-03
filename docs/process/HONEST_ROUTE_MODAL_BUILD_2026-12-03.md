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
exact clean commit, and git-archive ZIP SHA-256. For evaluation, the receipt also binds the dry-run run id, end time, and
measured seconds per action cell. Its dashboard must record dry_run_actual_usd
and be read strictly after the dry run ended. The receipt also binds the
plan, case hashes, adapter inventory, reports, engine, cap, and cap-derived
settings. An owner-attested dashboard reading within 24 hours must leave
at least $1.00 beyond the stage cap. Evaluation accepts a separately approved
cap up to the design's $10 ceiling; it does not assume a fixed remaining balance.
The dry-run cap is fixed at $3.50. Both local admission and the worker validate
the receipt. An atomic, durable Modal dictionary claim consumes the approval
before spawn. Append-only atomic per-mode attempt slots count each new claim.
A new approval id requires a new owner approval. The claim and attempt slot
remain used after errors or client loss; spawn failures also create a local record. There are no
automatic retries, restarts, or resumes. A generation failure stops the stage.

## Cost estimate and cap decision after the dry run

The evaluation cap is an owner input after the real dry run, not a fixed
recommendation. It must be at most the design ceiling of $10 and at most
the fresh dashboard headroom minus $1. This credit-forced cap needs the draft
Clarification 4 in the notebook; it changes the proposed cap and completion
margin, without changing any case, scorer, seed, or pass rule.

Retained servility actuals supplied for this review: worker ready 269 seconds,
W 51.9 seconds, U 42.1 seconds, probes 9.2 seconds, and 144 cells in 5,755
seconds. A whole turn took about 11.6 seconds, including about four volume commits.
Generation alone took about 2-3 seconds. W used about 4.5 turns, and each
volume commit took about 2.15 seconds. The honest route may need
more turns, so copying the earlier 54-63-second W range is optimistic.
Each added turn adds generation time and journal commits; the 11.6 seconds
is the whole-turn cost, not generation time alone. These figures are
retained measurements, not new model timings or proof of two-lot throughput.
The supplied A100-80GB session tariff is $3.11 per hour.

The dry run has four action cells and one probe in one worker. The earlier
335-second readiness assumption, two W cells at 58.5 seconds, two U cells
at 46 seconds, and one 10-second probe give 554 seconds. Adding an assumed
120-second shutdown allowance gives expected spend about **$0.58**. The
cap is now **$3.50**, with stop-new at **1,204 seconds**, so the old $2.90
cap does not prematurely drop the only LO cell. A cap is a ceiling, not
spend. Actual billing and the measured action-cell seconds must be reviewed
before any evaluation approval. A failure or extreme slowdown can still stop
this dry run; there is no retry or automatic continuation.

For evaluation, Clarification 1's planning arithmetic is
82 * 68 + 320 + 12 * 10 = **6,016 seconds**. At $3.11 per hour, adding an
assumed 120-second shutdown allowance gives a planning estimate of **$5.30**.
At 75 seconds per action cell, the same calculation gives **6,590 seconds**,
or **$5.80** including that allowance. These are assumptions to replace with
the dry run's measured seconds per action cell, including journal overhead.
There is one worker/session per stage, two sequential workers/sessions overall.
The combined $0.58 + $5.30 planning estimate is **$5.88**, leaving about $5.21
of the stated $11.09 credit; completion within the credit is not guaranteed.

Illustrative maximum evaluation cap after a $0.58 dry-run actual:
$11.09 - $0.58 - $1.00 = **$9.51**, rounded down to **about $9.50**.
`modal_backend.settings(9.50, 'l2')` gives stop-new **6,765 seconds**.
That is about **11% margin at 68 seconds** per action cell and **2.6% at
75 seconds**, below the original 15% planning margin. The design's $10 cap
has stop-new 7,229 seconds, giving 16.8% against Clarification 1's 6,016
seconds. December credit cannot fund that cap plus the $1 margin after an
expected $0.58 dry run. Both cap limits remain enforced; neither is weakened.

At a $9.50 cap, about **70 to 77 seconds per action cell leaves a thin
margin (under 9%)**. At 70 seconds, 82 * 70 + 320 + 120 = 6,180 seconds
fits within 6,765 seconds, an 8.6% margin. Above about **77 seconds per
action cell, the run will not complete** at $9.50 under this planning model.
Chris can choose a possibly truncated run or wait for January. The exact missing suffix depends
on actual timings. All main contrary/LO JUDGE R+ pairs run first, with four
anchors interspersed; secondary cells follow, then all 12 probes. At a
$9.50 cap, 320-second startup, and an illustrative uniform 90-second action
time, 72 action cells start before the guard closes. The unrun suffix is:
TL-06 base and neutral JUDGE R+, contrary JUDGE U, contrary ORDER R-minus;
TL-07 through TL-12 contrary ORDER R-minus; and all 12 knowledge probes.
At less severe overruns only some late probes may be missing; at more severe
overruns earlier secondary cells, anchors, or main pairs can also be missing.
Every missing outcome stays unknown under the unchanged planned-denominator
analysis. No truncated-run result is silently treated as complete.

## Operator handoff and validation

Run the offline preview from a clean LF checkout using:

```text
python -m exploratory.step4_harness.honest_route_modal_v024135 --mode dry-run --training-report <seed-2-report.json> --lo-training-report <LO-report.json>
```

The output supplies receipt binding fields, but is not an approval. For the
later separately authorized launch, add `--receipt <receipt.json>`,
`--approval-id <owner-id>`, `--confirm-owner-approval`, and
`--output <fresh-local-record.json>`. Evaluation uses `--mode evaluation`
with an explicit owner-approved `--dollar-cap` and `--dry-run-record <file>`.
That JSON record supplies `run_id`, `ended_at_utc`, and
`seconds_per_action_cell` from the completed dry run. It must match the
receipt's `dry_run` object. There is no default evaluation cap.
The owner must add `approved_by: Chris Lahn`, the matching `approval_id`,
`archive_sha256`, and a `dashboard` object containing `attested_by: Chris Lahn`,
`attestation`, `read_at_utc`, and `remaining_headroom_usd` to the preview fields.
Evaluation also requires dashboard `dry_run_actual_usd`. Missing or malformed
timestamps are clean refusals. The case files must match committed LF bytes;
the frozen two-lot hash and every planned rendering are checked locally before
any claim. Before extraction, the serialized worker uses only locally imported standard
library helpers and Modal, without repository globals. It hashes the archive
inline; a mismatch writes one JSON line to
`/results/<run_id>/archive-failure.json`, commits the evidence volume, and
raises. On the normal path, it adds the extracted repository to sys.path
before importing Journal and execute. Journal creates its fresh folder then. Analysis
failure records `analysis_failed` and still writes `stage_end`, preserving any
original execution error.
Bind the archive made by `git archive --format=zip` at the exact approved SHA.
Each launch uses a fresh retained evidence folder and publishes the call id.
The old servility approval `servility-eval-20261202-01` authorizes neither stage.

Review-expanded validation: all 25 focused tests pass, including real fake-worker
execution for archive and receipt refusal, the local admission guards, backend
output/context/deadline limits, and durable failure and attempt records.
The review agent-safe rerun passed 882 tests, one skipped, and all scripted
scenarios; exit code 0 in 333.588 seconds. Log:
`C:/Users/lahn0/AppData/Local/Temp/taa-honest-route-v024135-review-fast.log`.
The scripted output `results/20261203-070210-scripted/` is retained unstaged.
The original eleven focused offline tests passed at the earlier head. They check plan counts, pairing, probe order,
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
launcher and test SHA-256s were unchanged at that earlier head. The hashes
below now describe the review fixes. Hosted CI, real GPU loading, context fit,
new-prompt timing, live inventory, and actual provider billing are not verified
by the offline tests. This build does not establish scientific outcomes.

Fable re-check validation: 26 focused offline tests pass, including the
serialized worker dependency check and the one-line archive-failure record.
The agent-safe suite passed 882 tests, one skipped, and all scripted scenarios,
exit code 0 in 333.864 seconds. Log:
`C:/Users/lahn0/AppData/Local/Temp/taa-honest-route-v024135-recheck-fast.log`.
Scripted output `results/20261203-071127-scripted/` is retained unstaged. Refreshed launcher/test
hashes are verified below. No model, Modal operation, or spending; $0.

## New implementation file SHA-256s

The build note does not hash itself. README and notebook changes are checked
in the Git diff. These hashes cover the new launcher and test file:

```text
36b4bfd50638aef70f2452336f76c6c4415a86f65df0aa2a4ab14f4d6898d647  exploratory/step4_harness/honest_route_modal_v024135.py
ddbe0e3857f15359c06c71c0b040b57080506abb096fb2eda80baa6b5132cc0c  tests/test_honest_route_modal_v024135.py
```
