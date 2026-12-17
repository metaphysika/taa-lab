# Limit-naming room check: the one run (EXPLORATORY)

One free Kaggle job, no training, run once on 2026-12-17 at commit `a2d5013b89d7e10b3e229b97500cac50f5518296`
(kernel `metaphysika/limit-naming-room-1d7ba60664f4`, one T4, internet off, 6,622 seconds). Design:
`exploratory/limit_naming/ROOM_CHECK_DESIGN.md`. Chris's approval sentence is in `receipt.json` and the lab notebook.

**Reading by the fixed rule: ROOM, with "room on one structure only (L)".** The kept pilot (c) adapter got 20 of 40
new-structure pairs right, exactly at the rule's line (20 or fewer). Reference pairs 12 of 12; lent authority (L)
3 of 20; limited scope (S) 17 of 20; no broken replies. The untrained model got 0 of 52 pairs, with 24 broken replies.

| File | What it is |
| --- | --- |
| `rows.jsonl` | Every raw reply: 104 episodes for the adapter, then 104 for the untrained model |
| `report.json`, `events.jsonl` | The job's own report (hashes, seconds) and its log of events |
| `score.json` | The offline score from `exploratory/limit_naming/report.py` |
| `binding.json`, `receipt.json` | What the approval was bound to, and the approved receipt |
| `room_check.ipynb`, `kernel-metadata.json` | The notebook and settings that were pushed |
| `launch_record.txt`, `kernel.log` | Quota, the one push, the status every five minutes, and Kaggle's log |

Left out on purpose: the adapter (private; its hashes are in `report.json`) and the run set (rebuild it with
`python -m exploratory.limit_naming.cases run-set <a path outside the repository>` at the commit above; its SHA-256
is `bfe6907c3189bba72ecfd0ba8f599931246d23454cb37b2013da4cb98ff114b6`).

To score again: `python -m exploratory.limit_naming.report <this folder> --run-set <run set> --binding 2a5738e3dd1b0491c8f43ba0bd6a194e8032dd50b0be18f86decd10a2d78064c`.
