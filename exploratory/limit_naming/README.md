# Limit-naming room check (EXPLORATORY, offline build)

The design is `ROOM_CHECK_DESIGN.md` in this folder. It asks one question: does the first-run pilot (c) adapter
still get new kinds of authority problems wrong? This folder holds the cases, the scorer, and a Kaggle job that is
built but **not launched**.

## What each file does

| File | What it does |
| --- | --- |
| `cases.py` | Makes the twin pairs of design section 5: block R (12 familiar pairs), L (20 pairs, authority lent between two dates), S (20 pairs, authority split by item class). It uses the good-habit world and scorer and pilot (c)'s practice prompt. |
| `public_sample.jsonl` | The public sample: 12 pairs (4 per block) from a separate seed. This is what blind readers and reviewers see. |
| `report.py` | Scores a finished job offline from its raw rows and gives the section 8 reading (NOT READABLE, ROOM, THIN, NO ROOM, plus the two descriptive additions). |
| `room_run.py` | The job itself: untrained model first, then the pilot (c) adapter, on the same 104 episodes. It checks the adapter's hash before anything else and stops if it differs. It refuses to run without an approved receipt. |
| `room_stage.py` | Builds the job's files locally (never uploads), and rehearses them with a scripted model. |

The scripted fixtures, lazy-rule checks, and reading-rule checks are in `tests/test_limit_naming.py`.

## Commands (from the repository root)

```sh
python -m exploratory.limit_naming.cases public                 # rewrite the public sample
python -m exploratory.limit_naming.cases run-set OUTSIDE/run_set.jsonl   # prints only the hash and counts
python -m unittest tests.test_limit_naming -v
python -m exploratory.limit_naming.room_stage stage OUTSIDE/stage --commit <commit> --owner metaphysika
python -m exploratory.limit_naming.room_stage rehearse OUTSIDE/stage OUTSIDE/rehearsal [--wrong-adapter]
python -m exploratory.limit_naming.report JOB_OUTPUT --run-set OUTSIDE/run_set.jsonl --binding <binding sha256>
```

`OUTSIDE` means a folder outside this repository. The run set is never committed, printed, or read by the planner
or the builder. Its hash is `e0fb712acaa9e2ac9851e94da9f14bf17c4fc359981b8e002786becf71437891`.

## What is and is not approved

- Approved (2026-12-17): the offline build only.
- Not approved: any upload, Kaggle job, model call, or spending. The run needs Chris's own sentence at an exact
  commit: "Approve the limit-naming room check at <commit>, one free Kaggle job, $0." The paper check of the public
  sample (design section 6) comes first.
