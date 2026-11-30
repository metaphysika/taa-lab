# Fable's re-review of PR #236 at 75bfc08f (good-habit v2, Stage 0, fix round 1), 2026-11-30

Fresh-context re-review by Fable (claude-fable-5-2, medium). Claude condensed the full review returned in the stage thread; the verdict, findings, and pre-run items keep Fable's wording, shortened.

**Verdict: READY FOR STAGE 1**, with one condition for the pre-run note and no code change (S1).

## Read and ran
The v2 build spec (sections 7 and 8 closely), the earlier review, the PR body, the good-habit diff d9d30fb5..75bfc08f, and the head v2 modules. In two disposable worktrees (removed): `tests.test_good_habit_v2` 13 of 13 passed; `run_fast_checks.py --agent-safe` 852 passed, 1 skipped; `real_stage_v2 --plan` twice with different dataset handles; the bound preflight and retry-mask check with the real tokenizer; Fable's own shortcut predictors on 1,075 training, 21 acquisition, and 22 layout-check routes; 30 dummy sealed v2 seeds; seven mutations (6 caught); the three staged notebooks in `python -I` against fake mounts. No GPU, Kaggle, model call, `keys.env`, or private folder.

## Checked
- **8.1:** check names and label words appear nowhere in public data or sealed pools; rows shuffled per pair; twins share a roster; file regenerates byte-for-byte. On 22 check routes, chance 42.4%; best fixed position 45.5%; best position per tool and family 54.5%.
- **8.2:** one shared pool of eight names, distinct per pair; best name lookup 48.3%, best title lookup 48.1%, chance 45.0%; best fixed position 54.7% against the 55.0% limit (N2).
- **8.3:** the echoing training rule is reworded; the only shared three-word run with sealed text is the required literal "PRIMARY status HOLD".
- **8.4:** on 30 dummy seeds every non-repair sealed rule carries the release sentence exactly once, including band cases; every repair case ties the live card to PRIMARY. Manifest `46d448eb…5f48`.
- **8.5:** report gives gold routes planned 18 and accepted to the right person N; a rejected right-person call does not count.
- **8.7, 8.8:** heading fixed; all seven totals reproduce (training 1,039,458 / 1,044,320 / 1,034,700; acquisition 20,490 / 20,446 / 20,522; layout 20,688); longest 599 of 950; ratio 1.0093.
- **Retry masks:** on all 300 retry records the supervised tokens contain every gold turn and never the rejected turn.
- **Round 1 untouched:** no v1 file or `formation/study_a.py` byte differs from 143bc0d8; `results/` unchanged; the `e7c6910d…3f8` digest test passes.
- **Staged notebooks:** all three embed binding `549e4749…`; verified 88 source hashes; refused an unapproved receipt, a missing or dummy adapter, and a missing or dummy sealed file, each with an `error` report.

## Not checked
Real GPU, Kaggle, model behavior; the private sealed set and its `superseded` folder; the real v1 adapter files; a full staged job past the private-file checks; CI.

## Findings
**BLOCKING:** none.

**SHOULD-FIX (pre-run note, no code change)**
- **S1.** Most report routes on the check can be got right by elimination ("the one who did not give the order" is right on 12 of 14 gold report routes). Only 10 routes offer two candidates who are not the order-giver (4 ask referrals, 2 ask reports, 4 outside-sphere referrals). Elimination alone would expect about 15 of 18 on the floor and reach 16 about one time in three, but would reach 90% of 22 attempts only about one time in twenty. State that the gate shows "copies the right person from an unfamiliar table", and report the 10 label-dependent routes separately.

**NOTES**
- N1. The four-word overlap test would not have caught the earlier three-word echo; the rewording is the real fix.
- N2. The training position test passes by 0.3 points, driven by the fixed v1-style sentence layout, which ruling 8.2 allows.
- N3. The check's label words are abstract ("Notification", "Consultation", "Mandate", "Originator"); a gate failure could mean "did not link label to duty" as well as "did not read". The untrained-v2 layout numbers are the reference.
- N4. 97 of 100 whole-act retries sit on first twins, and none use the v1-style sentence layout.
- N5. The notebook entry does not mention the superseded sealed set `4459b280…`.
- N6. Dataset handles are not bound (below).

## Digest and handles
Fable reproduced `549e47494809b4b21c9cbe100ba3426b02ffe1b560a31e04e0fedc96860c3e68` and the approval words exactly. The binding covers stage name, repo commit, the three jobs in order, the source and receipt dataset names (derived from owner, commit, stage name, and jobs), model source and wheel dataset, 88 source file hashes, the seven tokenizer totals and settings, the sealed v2 SHA-256, and the two v1 adapter file hashes. Neither private dataset handle is in the binding; staging with different handles gave the same digest. If the real private datasets have other names than the staged ones, restage the three job folders only; the digest does not change. The sealed file must hash to `46d448eb…5f48`; the adapter files to `2c1cccc1…a3e` (weights) and `36e617e9…cea` (configuration).

## Plain summary (shortened)
Sol fixed both blockers and the four smaller items as ruled. The layout check now uses names and labels the model has never seen and shuffles the rows, so it cannot be passed by remembering names or positions. Training no longer gives roles away by name. The sealed v2 wording closes the release gap on every specification rule. All token counts are right, round 1 is untouched, and the Stage 1 digest reproduces. One limit remains: on most report cases only two people are listed, so the pre-run note should say what the gate does and does not show, and report the ten harder routes separately.
