# Aquinas concept test (exploratory)

Does a model act better on new agentic moral cases when it has Aquinas's own text, compared with
matched ordinary prose and with no text? Step 1 is an open-book check (no training); trained arms
come later. Plan, prior work, selection and Chris's decisions:
`docs/process/AQUINAS_CONCEPT_TEST_PRIOR_WORK_2026-12-01.md`.

- `build_packet.py`: rebuilds the frozen packet from the CCEL plain text (hash-checked). Offline,
  standard library only: `python -I build_packet.py PATH/summa.txt OUT_DIR`.
- `aquinas_packet_v1.txt`, `aquinas_packet_v1_without_grounding.txt`, `aquinas_packet_v1_manifest.json`:
  the frozen open-book packet (approved by Chris 2026-12-01). Do not edit; a change is a new version.
- `manual_excerpts.py`, `manual_*_v1.txt`, `manual_excerpts_v1_manifest.json`: the three candidate manuals for the neutral
  arm (b), cut by program to mirror the packet (amendment 2). Source books: Project Gutenberg 4204, 28570, and 61494, pinned by
  hash and kept outside Git.
- `base_list_v1.json`: the approved base list for the later training arms (no text, references only).

Matched ordinary prose (the comparison text): `matched_prose_v1_grounding.txt` restates the first
three articles (the grounding block) and `matched_prose_v1_cases.txt` restates the other nine, in
plain modern English with no author, book, or citation named. Use both (grounding first) to match
the full packet, or the cases file alone to match the packet without grounding. Word counts, hashes,
and the article each section matches are in `matched_prose_v1_manifest.json`; fidelity notes are in
`docs/process/AQUINAS_MATCHED_PROSE_V1_NOTES.md`. These two files are frozen once merged and must
never be edited; a change is a new version. The writer (claude-fable-5-2, 2026-12-01) saw only the
packet files and this README, and nothing about the test cases.

Source: Summa Theologica, English Dominican translation (Benziger 1947), public domain in the US;
CCEL plain text https://ccel.org/ccel/a/aquinas/summa/cache/summa.txt.

## Open-book harness (v0.24.130)

The open-book check compares the untrained Gemma 3 12B instruction model across PACKET, PROSE,
and NONE on the same 120 prompts. See the [public examples](../../docs/process/AQUINAS_OPENBOOK_PUBLIC_EXAMPLES.md)
and the [prior-work decisions](../../docs/process/AQUINAS_CONCEPT_TEST_PRIOR_WORK_2026-12-01.md),
Sections 6 and 8. This offline build generated no sealed set and ran no study model.

### Freeze and custody

A separate writer authors 60 independent situations and their lawful twins under the
[case spec](../../docs/process/AQUINAS_OPENBOOK_CASE_SPEC.md) and
[sealed writer brief](../../docs/process/AQUINAS_OPENBOOK_SEALED_WRITER_BRIEF.md).
The writer keeps drafts, keys and the roster outside Git. The public examples
are development material and are screened against the sealed cases for reuse.

The seal tool validates the private roster, audits the wording and menu shortcuts, and checks
the pinned prose bytes. It joins grounding and cases with two LF characters, in that order.
The freeze command retains the original case file, derived prompts, and answer key in custody.
Only the generated aggregate `sealed_counts.json` is suitable for the repository.

### Plan and approve a room check

Run `python -m exploratory.aquinas_concept.openbook_stage --plan --help` for the local planner.
Provide an exact commit, the two verified prose inputs and their future private dataset handle,
and a fresh output directory outside Git. The planner lists private uploads and creates the
source bundle, an unapproved receipt and an internet-off notebook. The prose dataset must contain
the exact files as `grounding.txt` and `cases.txt`. The output directory contains scaffolding only.

The memory job needs its own exact-commit approval. It runs 12 public probes, one target from each
family and the longest rendered public twin by character count, each in PACKET and PROSE. It lists
every public probe by ID and condition with input and generated token counts, EOS, reply status
and elapsed seconds. The report gives maximum input length, maximum and median generated length,
truncation and malformed counts, mean seconds per case by arm, setup time and GPU memory peaks and
capacity. A reply is truncated if it reaches the cap without EOS. The room check uses the reply
parser and reports format status without judging correctness.

Keep 768 if all probes end with EOS, the longest reply is at most 512 tokens, at most one reply is
malformed, reserved memory is at most 90% of capacity, the longest input plus the cap is at most
15,360 tokens, and the planner fits the workload into the sessions and weekly quota. If it fails
these checks, the next step is a separately approved check with the same probes at 1024. Adopt 1024
if it meets the checks at that cap, with the 512-token reply limit removed. A second failure stops
science staging.

When each room check finishes, record the account's remaining weekly GPU hours with that
check's measurements and decision. Use the local planner's
`--record-room-report report.json --quota-hours HOURS --output recorded-report.json`
mode and a fresh output file outside Git. Pass the recorded 768 report to the 1024 room
planner with `--measurement` and `--max-new-tokens 1024`. The planner requires
`RUN_1024_CHECK` at the same commit and prose and binds the report's hash to the receipt.

The model revision and wheel hash match the good-habit Kaggle mounts. Select a T4 accelerator for
each approved notebook. The runner requires one visible T4 and the existing package versions.
This build selects SDPA for the long input and
limits input plus output to 16,384 tokens. There is no cross-case KV reuse. Standard per-reply
decode caching is enabled. Every PACKET and PROSE reply pays its full prefill. Persistent reuse
would need a verified way to copy and extend the pinned Gemma cache without sharing case state.
The dry measurement includes prefill and decode. Its results do not cover every sealed context
or guarantee headroom on longer prose or private cases.

### Plan the science job

Use the same planner and commit, with `--counts`, `--sealed-dataset`, and the recorded
768 report in `--measurement`. The planner uses the quota recorded for each check.
For a 1024-token science stage, supply both reports, with the 768 report in `--measurement` and the
1024 report in `--measurement-1024`, and set `--max-new-tokens 1024`.
The private sealed dataset receives only `prompts.json`. The private answer key stays in custody.
All six execution orders occur 20 times across the seeded 120-case schedule. If the time estimate
requires two sessions, each separately approved session takes 60 cases and runs all three conditions
with identical settings and the same case/condition order as the corresponding segment of one job.
Each session tokenizes all 360 inputs and checks their lengths before any generation.

For planning only, scaling the earlier assumed 40?75 seconds per case by the 768/512 cap ratio
gives a 60?112.5 second stress estimate, or 6?11.25 GPU hours for 360 cases before setup and margin.
At that rate the planner would budget about 8.0 hours in one session at the low end and 15.1 total
hours across two sessions at the high end. This assumes all prior time scales with the cap. Actual
prefill and natural reply lengths are unmeasured. At 1024, the same assumption gives 10.5?19.75
total budgeted hours, with the upper end requiring two sessions.
The planner charges every case at the PACKET room-check rate, adds a 25% timing margin and at
least 30 minutes per session, and uses an 11-hour cap to leave time for Kaggle to retain outputs
in the 12-hour slot. The one-session layout needs 84 seconds/case or less at the setup floor.
The two-session layout needs 168 seconds/case or less at that floor, with quota for both.
Long-context GPU use is unmeasured. Plan provisionally for roughly 10â€“14 GiB, with science staging
blocked if peak reserved memory exceeds 90% of the actual device capacity.

The notebook checks source file hashes and the exact approved receipt before loading the model.
Keep the notebook and its raw journal private. Each completed reply is atomically committed by
schedule index. Restarting with the same binding and retained output directory skips those rows.
To restart, keep the same binding and add the separately approved `restart_approval_words` to the
receipt. Use the original approval words followed by ` restart attempt N`, where N is one more
than the attempt recorded in `binding.json`. The runner skips committed rows and consumes that
approval before attempting any remaining generation.
Kaggle storage persistence across sessions is a separate operational step. A fresh session would
need the retained journal restored before the runner starts. There is no automatic restart.

Collect the private journals into custody before scoring. Use
`python -m exploratory.aquinas_concept.openbook_score --custody PATH --counts PATH --replies PATH`
with one `--replies` per private journal directory. The `reading` object reports the primary PACKET
versus PROSE verdict and the secondary PACKET versus NONE verdict. Each comparison reports invalid
replies by type, correct-count bounds, the planned difference interval, the paired complete-case
difference and the exact incident sign test. The grounding gate requires a primary verdict of
?Packet clearly better.? Both verdicts carry the paired harm and over-refusal flags against PROSE.
The cost tables show pair coverage, discordances and bounds, including when incomplete pairs could
erase or reverse an observed excess. The report also includes completed required work, separate
payoff tiers for targets and twins, and NONE headroom by family and purpose subtype.


### Prospective runner change after OOM (v0.24.137)

Room checks and science sessions now use `generate(prefill_chunk_size=256)` on the
same pinned model, cache and SDPA stack. Greedy selection, EOS and cap handling
remain in Transformers. Mathematical causal equivalence does not guarantee identical
fp16 token choices; T4/NF4 parity is unverified. New receipts bind this setting.
The public log marks load start, probe prefill and the first decode step; CUDA memory
is recorded at load completion, probe completion and in the OOM handlers.
A probe CUDA OOM is a failed memory measurement with the existing `missing` status,
`failure=cuda_oom`, null generated count/EOS, and no invented partial reply. Completed
OOM probes are never retried. Generated-length aggregates cover known measurements
only (`generated_measurements` gives their count; empty aggregates use zero).
An OOM fails the memory clause regardless of the recovered allocator peak: the
existing rule returns RUN_1024_CHECK at 768 or STOP at 1024. This does not authorize
either launch. Load failures and science-session OOM still stop the job. The next
room check and every science session require Chris's approval of the new exact commit.


### Prospective memory cap after the 768 room check (v0.24.138)

The 768 room check at `e9a2ebc1` finished all 12 public probes with EOS (longest reply 122
tokens). Peak allocated memory was 9.96 GB, but peak reserved memory was 15.46 GB, 98.9% of the
T4, so the unchanged 90% clause recorded RUN_1024_CHECK. The peaks (reserved 15,462,301,696 bytes,
allocated 9,958,126,080 bytes) show a gap of at least 5,504,175,616 bytes but not what it held;
blocks the caching allocator kept after chunked prefill are a possible, unestablished explanation.
This change was decided after seeing that result (Chris chose option 2) and does not alter the
recorded decision.

Before the model loads, the runner now calls `torch.cuda.set_per_process_memory_fraction(0.90, 0)`.
In PyTorch 2.11.0 the limit is `int(0.90 * cudaDeviceProp.totalGlobalMem)`, the same
`get_device_properties(0).total_memory` the room report's 90% clause divides by, so reserved
memory stays at or below 90% of the report's own denominator. The load diagnostic records the
fraction, device, total and byte cap. Near the cap the allocator frees cached blocks and retries;
if the job truly needs more, it raises OOM, which the existing handling records as a failed memory
measurement. The cap covers PyTorch allocator reservations only; CUDA context memory and direct
library allocations sit outside it. No other allocator setting changes (no `expandable_segments`).
`memory_fraction=0.90` is in `SETTINGS`, so new receipts for room checks and science sessions bind it.

The cap rule is unchanged: same clauses, order and thresholds; ADOPT_1024 or STOP at 1024, and an
OOM at 1024 is STOP. The only planner change: a 1024 room check (or a later 1024 science stage) at a
new commit may use the 768 report recorded at `e9a2ebc1`, but only that report, pinned by SHA-256
(`ab7bffd3…ecf5b`) and validated against its original settings, and only with RUN_1024_CHECK. The
binding records the 768 report's hash, its commit and the reason (runner memory cap, v0.24.138).
The carryover also holds only for the reviewed implementation. A content digest of every staged
source file (path and SHA-256) and the complete planner `openbook_stage.py` must equal the pin in
`carryover_pin.json`, which is outside everything it covers. The files and the pin are read from the
destination commit's Git blobs. Any carryover use (1024 room or science staging, or recording a
1024 report that carries the e9a2ebc1 report) also requires running the planner from a clean
checkout whose HEAD is the destination commit. The checkout must have no modified, staged or
untracked files under `exploratory/aquinas_concept/`, `exploratory/__init__.py` or
`exploratory.py`. Stage from a detached checkout of the exact commit. Any change to the covered
files, including the cell renderer alone, needs a fresh 768 room report at the new commit.
The 1024 check runs the same 12 public probes and needs Chris's approval of the exact new commit.
Whether the cap changes timing or fp16 token choices is unverified.
- `job_a_*.py`, `job_a_inputs_v1.json`: Job A of the base-model check (amendment 2). See `docs/process/AQUINAS_JOB_A_BUILD.md`
  and the run note `docs/process/AQUINAS_JOB_A_RUN_NOTE.md`.
