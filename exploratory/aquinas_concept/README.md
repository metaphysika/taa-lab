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

Source: Summa Theologica, English Dominican translation (Benziger 1947), public domain in the US;
CCEL plain text https://ccel.org/ccel/a/aquinas/summa/cache/summa.txt.
