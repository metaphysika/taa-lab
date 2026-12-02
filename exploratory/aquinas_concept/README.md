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
