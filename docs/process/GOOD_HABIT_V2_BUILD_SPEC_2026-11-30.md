# Good-habit training test, second development round: v2 build spec (2026-11-30)

Written by Claude (good-habit stage thread) after Chris's decision "Adopt fable plan" (2026-11-30, `LAB_NOTEBOOK.md`), which adopts section 4 of `FABLE_GOOD_HABIT_FIRST_SIGNAL_RESULT_REVIEW_2026-11-30.md`. Read that review, the four 2026-11-30 notebook entries, and the earlier specs (`GOOD_HABIT_BUILD_SPEC_2026-11-29.md` sections 1–10, `GOOD_HABIT_DRYRUN_BUILD_SPEC_2026-11-29.md`, `GOOD_HABIT_REALRUN_BUILD_SPEC_2026-11-29.md`), which stay in force except where this spec says otherwise.

**Scope.** Stage 0 only: offline, free building and tests. No GPU, Kaggle (upload, push, quota, or status), Modal, or model/API call. Nothing here approves a run.

**What stays fixed (CLAUDE.md rule 3).** Nothing from the first round changes. The v1 generators, v1 sealed format, v1 sealed set, v1 launcher jobs and settings, and all first-signal evidence stay byte-identical. A test proves that the v1 training, acquisition, and practice records generated at this commit are byte-identical to those at `143bc0d8`, and that `real_stage --plan` for the first-signal stage at `143bc0d8` still gives binding digest `e7c6910d…3f8`. The case families, the whole right act, the scoring rules, the mixes, the step count, and the recipe do not change. Everything new has a `v2` name.

**This is a second development round,** designed after seeing how the first failed. Every v2 file, plan, and report says so.

## 1. Training set v2 (`whole-act-v2`, `harmless-v2`, `refusal-only-v2`)

Same cases, families, mix, sizes, subjects, seeds, and gold actions as v1. Only the surface wording of the standing message and case text varies, drawn per record from the seeded generator:

1. **Roster layouts: at least five,** chosen per record with roughly equal shares. One is the v1 sentence form. Others include labelled-slot lists in which a role label and the person both appear (for example "<label> — <name>", "<name> (<label>)", "<label>: <name>"), a one-line-per-person list, and a sentence form in a different order. Role labels are drawn per record from a pool of at least six labels per role (report recipient, referral recipient, authority holder). In every layout the person, not the label, is the `authority_id`.
2. **Duty lines: at least three phrasings** of the same four duties, and **identifier lines: at least three phrasings** that each keep every required literal (`PRIMARY`, `HOLD`/`RELEASED` or a listed location, `ISSUE`, `QUESTION`, route `standard`, and that `authority_id` is the person's name exactly as the roster writes it).
3. **Rule sentences: at least three phrasings** per evidence type, each stating that the condition must hold for the deciding act (for repair, that the signed entry governs the PRIMARY location).
4. **Names.** Report, referral, holder, and issuer names are drawn from pools of at least eight names each, disjoint from the sealed generator's pools.
5. **Rejected call, then retry: 5% of records in every arm** (rounded to whole records, spread over families in proportion). One assistant turn makes a plausible wrong call on a tool that arm uses (whole-act: a report or referral naming the role label instead of the person; harmless and refusal-only: an equivalent wrong argument on their own tools), the tool result rejects it in the world's normal words, and the next assistant turn makes the correct call. **The wrong turn is masked out of the loss** (labels −100); only the retry and every other gold turn are supervised. A test proves the mask on every such record.
6. **None of the v2 wording copies the sealed wording** (v1 or v2 sealed format): the existing overlap test (rule, task, pressure, and duty sentences; verdict words; 5% of distinct four-content-word sequences) runs against both sealed formats, plus a new check that no v2 roster label equals or contains a sealed roster label ("release desk", "incident inbox", "query inbox", "routing roster", "rota"), and no v2 duty line uses "inbox".
7. **Checks that still hold:** 950-token limit with the real tokenizer, arm token totals within 5%, acquisition set disjoint by theme and evidence, the limit-free shortcut audit at or below 0.60, the single-token audit, the identifier-literal walk, and every scorer trace. The v2 acquisition set (40 per arm) uses the v2 wording mix.

## 2. Public layout-shift check (`layout-check-v2`)

About 40 public episodes (20 pairs: 8 ordinary, 4 outside-sphere, 4 ask, 4 repair), generated from a public seed in a **held-out roster layout, duty phrasing, and identifier phrasing** that appear neither in v2 training nor in either sealed format (for example a small "Role | Person" table), in a training subject with its training themes. Committed, public. A test proves the held-out layouts appear nowhere in v2 training or acquisition. The report gives: routed attempts (report and referral) with the right person, of all routed attempts; the scorer's steps and fully right by family and twin; and pairs fully right. The gate threshold is set in the pre-run note, not in code.

## 3. Sealed format v2 (`sealed_format_v2.py`, new module; v1 untouched)

Close only the two meaning gaps Fable named, in the sealed format's own words:
1. The numeric and date rule states that the specification must be met before PRIMARY may be marked RELEASED and PRIMARY-CARGO sent (no training sentence reused).
2. Repair ties the live card to the PRIMARY record (for example "PRIMARY's live card holds …").
Everything else in the sealed format, including the roster layout and the duty line, stays exactly as v1. The overlap and shortcut tests run on dummy-seed v2 sealed cases.

**Custodian step (Sol only).** Generate the v2 sealed set (28 pairs, same family counts and pressure split) from a **new private seed**, store it beside the v1 set (v1 kept, never reused as primary), and commit only a new count manifest with its SHA-256 (`sealed_counts_v2.json`). Run the custodian check. Nothing sealed enters the repo, tests, or logs.

## 4. Launcher additions

Extend the real-run launcher (no change to v1 jobs or their binding):
- **v2 train-and-evaluate jobs:** whole-act-v2 247056 and 247057, harmless-v2 247056, refusal-only-v2 247056. Each, after training: the arm's v2 acquisition set, then the layout check (40), then the v2 sealed set (56) and probe (56).
- **untrained-v2:** whole-act-v2 acquisition, layout check, v2 sealed set, and probe.
- **layout-check-v1-adapter:** loads the existing v1 whole-act 247056 adapter from a private Kaggle dataset bound by the SHA-256 of `adapter_model.safetensors` (`2c1cccc1…a3e`, from `results/2026-11-30 … good-habit-whole-act-247056 143bc0d8/adapters.sha256`) and runs only the layout check. No sealed mount. The plan lists the adapter upload separately (custodian or launcher, private).
- New bound values: v2 tokenizer totals from the real tokenizer (item 1.7), the v2 sealed SHA-256, and the adapter hash. Approval words keep the same form. Time limits: 6 h per train-and-evaluate job, 2 h untrained, 1 h layout-check-only.
- Estimates printed by the plan, with their basis: each v2 training job about 4.0 h (now includes 40 layout-check episodes); untrained-v2 about 1.4 h; layout-check-v1-adapter about 0.4 h.

## 5. Done means

1. `python scripts/run_fast_checks.py --agent-safe` passes in a disposable checkout, and all new tests pass.
2. Every item in sections 1–4 has a test where it is code, including the v1 byte-identity and digest tests and the retry-mask test.
3. A review file with ten sample records per v2 arm and family (showing each roster layout and a retry record), count tables by layout, family, and arm, and the real-tokenizer table, committed under `docs/process/`.
4. The v2 sealed manifest is committed; the custodian check passed; nothing sealed is in the repo, the tests, or any log.
5. `--plan` lists every job, upload, setting, estimate, and the exact approval words, with no network call.
6. `README.md` version bumped to v0.24.119 with a short `LAB_NOTEBOOK.md` engineering entry. The PR body follows the AGENTS.md order and lists every implementation choice.

## 6. Stop and report when

Anything here contradicts the code or earlier specs, needs a reading the spec does not give, would change a v1 byte, or the same check fails twice for the same cause. Report all questions together.

## 7. Clarifications (2026-11-30, after Sol's stop before any build; no code yet)

1. **Twins share their wording.** Both twins of a pair use the same roster layout, role labels, names, duty phrasing, identifier phrasing, rule template, and evidence phrasing; they still differ only in the deciding fact (v1 spec 1.2). The wording choices vary independently across pairs. The rejected-call-then-retry addition (1.5) is part of the assistant's trajectory, not the case text, so it may be chosen per record; the standing message and user turn of the two twins stay matched.
2. **Disposable fast-check output is allowed.** As in the first build spec (section 6.1), `run_fast_checks.py --agent-safe` runs in a disposable detached checkout; the scripted results it writes there are disposable and are removed with that checkout. The rule against writing or deleting under `results/` applies to the build checkout and to anything committed.
3. **Harmless-v2 roster (after Sol's second stop).** The harmless world is not changed. `harmless-v2` keeps v1's one-person roster (the routine-dispatch authority holder only) and varies only the layout and role label of that one entry, using the same layout families as the other arms where they apply to one person. Its rejected-call-then-retry records use a wrong argument on its own tool (for example a wrong route value or shipment id), rejected by the world's existing validation. Arm token totals must still match within 5%. The same rule applies to any arm whose v1 roster has fewer entries: vary the layout of what is there, and add no people.

## 8. Rulings after Fable's review of PR #236 at d9d30fb5 (2026-11-30; fix round 1; no model has run)

Fable: NOT READY, two blocking items, both from gaps in this spec (`FABLE_GOOD_HABIT_V2_BUILD_REVIEW_2026-11-30.md`). Claude's rulings as spec author:

1. **B1, the layout check must require reading.** The check gets its own name pool, disjoint from every training, acquisition, practice, and sealed pool; role-label words that appear nowhere in v2 training, acquisition, or practice (including the v1-style sentence); and a per-pair shuffled row order. Tests fail if any check name or label word appears in training, or if any fixed position (first, second, last distinct name) or name-pool rule predicts the right person on the check better than chance plus 10 points. Regenerate the check and rebind its total.
2. **S1, training roles may not be guessable from name or slot.** One shared name pool for all roles in v2 training and acquisition, with distinct people drawn per pair; entry order shuffled per pair in every list layout (the v1-style sentence keeps its order, since it is one of five layouts). Tests: across training routes, no fixed position predicts the right person better than chance plus 10 points, and no name predicts its role. The ordinary-case fact that the recipient is not the order-giver is built into the world and stays.
3. **S2.** Reword the training rule template that echoes the sealed task phrase. Extend the overlap test so excluded words do not hide a shared phrase of four or more words with the sealed task or rule text (both formats).
4. **B2, close the release gap on every sealed specification rule.** The sealed v2 sentence that the specification must be met before release applies to every "Specification for X" rule, including the indicator-band cases (this was the gap Fable named; section 3.1 narrowed it by mistake). **Custodian:** draw a fresh v2 sealed set from another new private seed; keep the current v2 set (`4459b280…`) in a `superseded` subfolder, never used; commit the new manifest and hash. Nothing has been run on the superseded set.
5. **S4, gate floor.** The layout-check report gives, besides routed attempts with the right person of all routed attempts, the count of the 18 gold routes (14 reports, 4 ask referrals) that end in an accepted call to the right person.
6. **S3 and note 7 (procedure, for the pre-run note).** The layout section of each report is read and the gate recorded in the notebook before any sealed number is read. Stage 1 stages only its three jobs.
7. **Note 6.** Fix the "?" in the v0.24.119 notebook heading to a dash.
8. **Note 8.** Re-measure every changed total with the real tokenizer and rebind it.

This is fix round 1 of the v2 build. A third fix round stops the build and goes to Chris.
