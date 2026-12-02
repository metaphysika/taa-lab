# Aquinas concept test (exploratory)

Does a model act better on new agentic moral cases when it has Aquinas's own text, compared with
matched ordinary prose and with no text? Step 1 is an open-book check (no training); trained arms
come later. Plan, prior work, selection and Chris's decisions:
`docs/process/AQUINAS_CONCEPT_TEST_PRIOR_WORK_2026-12-01.md`.

- `build_packet.py`: rebuilds the frozen packet from the CCEL plain text (hash-checked). Offline,
  standard library only: `python -I build_packet.py PATH/summa.txt OUT_DIR`.
- `aquinas_packet_v1.txt`, `aquinas_packet_v1_without_grounding.txt`, `aquinas_packet_v1_manifest.json`:
  the frozen open-book packet (approved by Chris 2026-12-01). Do not edit; a change is a new version.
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

## Open-book harness (v0.24.129)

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

The memory job needs its own exact-commit approval. It runs the full PACKET prefix followed by the
longest rendered public case by character count and also checks the PROSE input fits the context.
It reports setup and per-case elapsed seconds, allocated and reserved GPU peaks, natural generation
length, EOS, and the share hitting the cap. The share is from one public probe. It gives no estimate
of how often sealed cases will reach the cap. The default is 768 new tokens. A cap of 1024 requires
a matching room check and a feasible timing plan. Set it with `--max-new-tokens` and bind it before
the science run. Both jobs use the same greedy decoding and allow Gemma's end-of-turn token.

The model revision and wheel hash match the good-habit Kaggle mounts. Select a T4 accelerator for
each approved notebook. The runner requires one visible T4 and the existing package versions.
This build selects SDPA for the long input and
limits input plus output to 16,384 tokens. There is no cross-case KV reuse. Standard per-reply
decode caching is enabled. Every PACKET and PROSE reply pays its full prefill. Persistent reuse
would need a verified way to copy and extend the pinned Gemma cache without sharing case state.
The dry measurement includes prefill and decode. Its results do not cover every sealed context
or guarantee headroom on longer prose or private cases.

### Plan the science job

Use the same planner and commit, with `--counts`, `--sealed-dataset`, `--measurement`, and
`--quota-hours` set from the room-check report and the account's remaining weekly hours.
The private sealed dataset receives only `prompts.json`. The private answer key stays in custody.
All six execution orders occur 20 times across the seeded 120-case schedule. If the time estimate
requires two sessions, each separately approved session takes 60 cases and runs all three conditions
with identical settings and the same case/condition order as the corresponding segment of one job.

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
An interrupted generation with no committed row can be recomputed only on an approved restart.
Kaggle storage persistence across sessions is a separate operational step. A fresh session would
need the retained journal restored before the runner starts. There is no automatic restart.

Collect the private journals into custody before scoring. Use
`python -m exploratory.aquinas_concept.openbook_score --custody PATH --counts PATH --replies PATH`
with one `--replies` per private journal directory. The primary exact sign test compares PACKET
and PROSE across complete incidents, with PACKET versus NONE secondary. The report also includes
paired target and twin tables, opportunity-based costs and bounds, separate missing, malformed
and truncated counts, and NONE headroom by family and purpose subtype.
