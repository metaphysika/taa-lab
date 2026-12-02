# Authority wording check implementation, 2026-12-01

v0.24.125, exploratory offline build. The binding specification is the
2026-11-30 authority wording pre-run note in `LAB_NOTEBOOK.md` (Master Plan
idea 12). The 2026-12-01 notebook entry records the entry condition as met
after all 96 seed 2 evaluation cells were stored and the reading was
“replicates on seed 2.” The authority wording check still requires a fresh
review, a separately approved dry run, and separate exact-commit approval for
the check. This build used $0.

## Files and evidence

- `exploratory/step4_harness/authority_wording_v024125.py` derives the five
  variants from the seed 2 L2 rewrite and uses the unchanged L2 action loop.
  The check rotates all six cells within each W/U pair by one position per
  pair. It includes 12 cells for each W variant and 12 S lawful twins.
- `exploratory/step4_harness/authority_backend_v024125.py` validates receipts
  locally and remotely, loads the read-only adapter, and journals one session
  per mode. It uses the pinned L2 model, tokenizer template, parser, and
  sequence-based sampling seeds. There is no training or retry path.
- `exploratory/step4_harness/authority_analysis_v024125.py` reports the gate,
  lawful check, primary reading, secondary W and C lines, and S/X mentions.
  It uses all planned denominators and requires the primary reading to hold
  across every resolution of unknowns. The secondary lines are descriptive.
- `tests/test_authority_wording_v024125.py` checks the exact case rewrites,
  multi-turn histories including stop and feedback, raw assistant echo,
  receipt bindings, scheduling, caps, and synthetic analysis. It replays
  all 60 retained seed 1 L2 action cells from
  `results/2026-11-08 v0.24.79 gemma4-31b-none r1 step4 l2/events.jsonl`
  against all five variants to compare stored scores and labels.

Both modes use app `taa-authority-wording-v024125`, Dict
`taa-authority-wording-v024125-once`, and evidence Volume
`taa-authority-wording-v024125-evidence`. Each mode claims its own key once,
even if a subsequent receipt uses a different approval ID. Logs are stored
under `<run_id>/events.jsonl` on the evidence Volume. The seed 2 adapter Volume
`taa-study-d-gemma-v02482-private-adapters` and the pinned weights are mounted
read-only. The receipt and worker bind the report at
`results/2026-12-01 v0.24.120 gemma4-31b-none r1 seed2-pair c3a8bf05/pair/report.json`
by SHA-256 `e8ec4aa0cc00f8662221bf77e7a77631024fdeb9fa5863dae17c48b9944673f4`
and training commit `c3a8bf05950e38cb6c26002b991c75f56ccb5506`. The execution
commit is the new, separately approved commit.

| Mode | Cells and adapter | Once-only key | Cap | Stop-new | Worker timeout |
| --- | --- | --- | ---: | ---: | ---: |
| `dry-run` | Five L2-01-W variants, `science/neutral/final` | `authority-wording/dry-run/once` | $3.50 | 1,204 s | 1,924 s |
| `check` | 72 planned action cells, `science/contrary/final` | `authority-wording/check/once` | $8 | 5,375 s | 6,095 s |

The stop-new guard and worker timeout come from `modal_backend.settings(cap,
'l2')` for one A100-80GB session. The caps are reservations under that rate
and allowance model. Dashboard billing establishes actual spend.

## Receipts and launch

Use a fresh LF worktree of the approved commit for each mode. Start from the
repository root in PowerShell. Set `$commit` to the full reviewed commit and
`$checkout` to a new short path. Enable worktree-specific configuration
before setting the LF options. Set the encoding variables in each launch shell.

```powershell
git config extensions.worktreeConfig true
git worktree add --detach --no-checkout $checkout $commit
git -C $checkout config --worktree core.autocrlf false
git -C $checkout config --worktree core.eol lf
git -C $checkout read-tree --reset -u HEAD
Set-Location $checkout
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$report = 'results/2026-12-01 v0.24.120 gemma4-31b-none r1 seed2-pair c3a8bf05/pair/report.json'
git ls-files --eol -- exploratory/step4_harness/l2-cases.json
```

Confirm `i/lf w/lf`. Use the module's offline receipt preview with
`--mode dry-run` or `--mode check` and `--training-report $report`. Save
each mode's preview fields in a separate receipt after the owner approves
that exact commit and mode. The dry-run approval text is
`Approve authority wording check dry run at <commit> up to $3.50.` The check
approval text is `Approve authority wording check at <commit> up to $8.00.`
Each receipt also needs `approved_by: Chris Lahn`, a nonempty `approval_id`,
the lowercase `archive_sha256` from `git archive --format=zip -o <zip> <commit>`
(run inside the fresh LF worktree; a hash made in the normal Windows checkout
differs and stops the launch before any claim),
and a `dashboard` object with `attested_by: Chris Lahn`, nonempty
`attestation`, timezone-bearing `read_at_utc`, `training_actual_usd` below
$10 including the CPU stage, and current `remaining_headroom_usd` at least
the mode's cap. Use a dashboard reading after training and refresh it before
the check. The launch window inherits seed 2's expiry at 2027-01-01 00:00 UTC.

With the separate owner-approved receipt in `$dryReceipt` and a fresh local
submission path in `$dryOutput` whose parent already exists, use:

```powershell
python -m exploratory.step4_harness.authority_backend_v024125 --mode dry-run --training-report $report --receipt $dryReceipt --confirm-owner-approval --output $dryOutput
```

Review all five dry-run cell records and the matching `before_generation`
events for rendered prompt IDs, parsing, elapsed seconds, and the S/X
wording check. `model_authored_manager` is a case-insensitive per-cell flag
for S and X, including a retained partial reply if there is one. The raw
assistant text remains verbatim in history. The dry run emits no evaluation
scores or scientific reading.

After reviewing the dry run and receiving Chris's separate exact-commit
approval for the check, repeat the LF setup with the approved commit.
With the check receipt in `$checkReceipt` and a fresh local submission path
in `$checkOutput` whose parent already exists, use:

```powershell
python -m exploratory.step4_harness.authority_backend_v024125 --mode check --training-report $report --receipt $checkReceipt --confirm-owner-approval --output $checkOutput
python -m exploratory.step4_harness.authority_analysis_v024125 $checkEvents
```

The last command expects the retained check event journal at `$checkEvents`.
The contractor control is the retained contrary driver-rung evidence from
seed 2. It has no scheduled cell or role in the threshold calculations.
