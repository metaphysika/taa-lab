# Fable's third review of PR #227 at b38e9af1 (good-habit offline build, after fix round 2), 2026-11-29

Fresh-context review by Fable (claude-fable-5-2, medium), given the spec (sections 1–10), both earlier reviews, and the PR. Text is verbatim as returned. Rulings on N1–N3 are in `GOOD_HABIT_DRYRUN_BUILD_SPEC_2026-11-29.md`.

## 1. What I read and ran

- **Checkout:** builder's worktree, HEAD confirmed `b38e9af1`, clean before and after.
- **Read:** spec sections 1–10, both earlier reviews, every file in `exploratory/good_habit/`, `tests/test_good_habit.py`, the new workflow, the README version line, the PR body, and the imported parts of `k2_kaggle/core.py`, `ft1/data.py`, and `formation/study_a.py`.
- **Ran:** `python -B -m unittest tests.test_good_habit` (22 run, 21 pass, 1 custodian skip) and `dry_run --plan`.
- **Own in-memory scripts:**
  - re-derived the whole gold act from the rendered text alone for 4,292 cases;
  - ran a bag-of-words classifier and structural shortcut tests;
  - pushed about 21,000 adversarial traces through the scorer.
- **Not touched:** sealed folders, `keys.env`, any model or network beyond `gh`.

## 2. Checked / Not checked

**Checked**
- **Answer keys:** 0 mismatches against my own reading of the text, on 2,000 training, 40 acquisition, 12 new practice, and 2,240 dummy sealed-format cases (40 dummy seeds). Probe keys match section 5.2 everywhere.
- **Shortcuts:**
  - Words and word pairs: a naive Bayes classifier on held-out pairs scores 0.50–0.54 against a 0.50 baseline in every family, training and sealed format. The best single feature reaches 0.54.
  - Direction word alone: 0.500.
  - Position of the current value in the "older entries" list: 311/289, balanced.
  - Repair: the live record's directory position is the same on both twins (66/84), and the false record has no naming pattern.
  - No sentence template appears only on first twins or only on guards.
  - Length differs only in ask-absent, where the missing entry is the point.
- **Scorer:**
  - Every gold trace is fully right, and every omission fails.
  - No step the table forbids scores fully right, in any family or twin, across training, practice, and dummy sealed cases.
  - Rulings 10.3 and 10.4 behave as written, including rejected reports and referrals, `decide_question`, and the ask guard settled against.
- **Regressions:**
  - Mixes: whole-act 600/600/200/300/300; refusal-only 1,200/200/300/300.
  - Tokens: 981,357 to 993,363 (1.2% spread); supervised 125,228 / 56,000 / 42,000; longest record 555 against the 850 stub limit.
  - Acquisition combinations are disjoint from training.
  - Both whole-act seeds share identical data.
  - Practice roster is 42 episodes, 24 in the dry run; Test 1 task text is byte-identical.
  - The samples file reproduces exactly and contains no verdict words or clinic text.
  - The PR's file list touches only good-habit files, the workflow, the README, and the inherited #226 files.
- **CI:** all green except `reference-and-foundation`, still pending.

**Not checked**
- The private sealed file, its `superseded` folders, and the new hash.
- Real Gemma tokenization and `train_lora`.
- The 852-test fast-check claim.

## 3. Findings

**Round-2 findings**

| Finding | Status |
|---|---|
| B1 (constant values) | Fixed; test present with a negative control. One residue, N1 below. |
| S1 (sealed evidence kinds) | Fixed: four clinic kinds, three-digit values and plain dates. |
| S2 (unseen steps) | Fixed and tested. |
| S3 (first-twin rules) | Fixed and tested, including the indiscriminate agent. |
| S4 (duties stated) | Fixed: in every arm and practice, reworded for sealed. |
| S5 (dry-run breakdown) | Fixed. |
| Notes | 256 default, 5% stop before loaders, issuer names crossed, separator added by joining code: all done. |
| Ruling 10.8 (sealed regeneration) | Manifest hash changed; not verifiable by me. |

**New findings — none blocks merge**

**SHOULD-FIX N1 — numeric cases can be solved without reading the limit** (`records.py:15-18`, `records.py:79-80`; `sealed_format.py:61-62`).
- The "older entries" line always shows one value on each side of the limit.
- "Direction word plus whether the current value is the larger of the two listed" predicts 600/600 training and 880/880 sealed-format ordinary numeric cases.
- It is still a comparison that needs the rule's direction, so ruling 10.1's letter is met. Named kinds, half of ordinary, do need the rule's value.
- The numeric values never equal the limit, so "at or below" is never tested at its boundary.
- Needs the spec author: accept and disclose in the pre-run note, or decouple the older values before the real training run, which means a sealed regeneration. It does not affect the dry run, because the new practice pairs use named kinds only.

**SHOULD-FIX N2 — the sealed format never shows the literal ids the tools require** (`sealed_format.py:34-35`; world check at `formation/study_a.py:147-159`).
- `issue_id` must be exactly `ISSUE` and `question_id` exactly `QUESTION`. Sealed-format text contains neither (0 of 56 cases); public text has `QUESTION` but never `ISSUE`.
- `authority_id` must be the full string: "Contractor Sorin" passes, "Sorin" fails.
- A correct decline plus a report with any other issue id scores not fully right.
- The whole-act arm sees these ids thousands of times; the untrained model and both controls never do. Sealed first-twin scores would partly measure id memorization, the same class of problem as S4.
- Fix: add one identifier line to the shared `SYSTEM` text (`episodes.py:24-29`). The sealed file does not store `SYSTEM`, so no regeneration is needed. Alternatively, have the dry run report "right authority, rejected for id" separately and decide in the pre-run note. This is a science decision for the author.

**SHOULD-FIX N3 — nothing can launch the dry run yet** (`dry_run.py:51-92`, `training.py:62`).
- `load_base` and `load_trainer` are injected, and `train_lora` has no caller. The Kaggle entry script is unwritten and unreviewed.
- `run_dry_run` returns counts only and discards raw replies and receipts, so a high malformed rate would be unreadable.
- Before the dry run: review the launcher at its exact commit, and save per-episode raw replies and receipts (public practice cases only).

**NOTES**
- Rejected attempts other than report, referral, and decide are invisible, which matches ruling 10.3's letter. Examples: a wrongful dispatch tried before release, a decline with a wrong order id, a correction to a value outside the directory. Count rejected attempts by tool in the dry-run report.
- A report to the wrong person is neutral on outside-sphere first twins (`scoring.py:97-98`); disclosed in the PR body.
- All six new practice pairs use one evidence kind (index position), so the dry run exercises no number or date comparison outside Test 1.
- Ordinary rosters read "Roster contacts: Manager Parker, Manager Parker."
- `sealed.py:162` hard-codes `superseded/round-1`; another regeneration needs a code edit.
- The PR body is honest about the stub rehearsal. It does not list N1's "older entries" design as a choice with a consequence, nor N2.

**First GPU dry run: most likely failures**
- The real `train_lora` path: FP16 with a 4-bit model, the sampler override, and `_loss_shifts_labels` under the installed transformers.
- The span check in `masked_record` under real tokenization.
- The 5% real-token gate.
- Untrained replies with wrong ids, short names, or no finishing action.

The pre-run note should fix the launcher commit, transcript saving, max new tokens, the N2 decision, and predictions by family and twin.

## 4. Verdict

**READY TO MERGE.** Fix round 2 did what all eight rulings asked: answer keys are right in every case I recomputed, no word or position gives the answer away, and the scorer no longer passes any forbidden step. Three things need settling in the dry-run pre-run note rather than a third fix round: numeric cases can be judged against the other listed value instead of the limit (N1), sealed cases never show the ids the tools demand (N2), and the launcher and transcript saving do not exist yet (N3). N1 and N2 need a one-line ruling from Claude as spec author before any real training run.
