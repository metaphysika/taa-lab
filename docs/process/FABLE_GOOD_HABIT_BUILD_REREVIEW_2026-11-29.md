# Fable's re-review of PR #227 at 65390f67 (good-habit offline build, after fix round 1), 2026-11-29

Fresh-context review by Fable (claude-fable-5-2, medium), given the spec (sections 1–9), the first review, and the PR. Text is verbatim as returned. Rulings on these findings are section 10 of `GOOD_HABIT_BUILD_SPEC_2026-11-29.md`.

**Verdict: NOT READY.** One blocking item remains (a residue of blocking 2), plus three items that need a one-line ruling from the spec author.

## 1. What I read and ran

- Builder checkout at `65390f67` (confirmed, clean).
- **Read:** spec sections 1–9, the first review, every file in `exploratory/good_habit/`, `tests/test_good_habit.py`, the samples file header, the README version line, the new workflow file, and the PR body.
- **Ran:** `python -B -m unittest tests.test_good_habit` (18 run, 17 pass, 1 custodian skip) and `dry_run --plan`.
- **Own scripts (in memory):** tabulated all 2,000-episode arms, the acquisition sets, and dummy-seed sealed-format cases; pushed about 1,400 adversarial traces through the scorer (15 extra steps before and after gold, omissions, and reorderings, for every family and twin, on training, practice, and dummy-sealed cases).

## 2. Checked / Not checked

**Checked**
- **Scope:** the diff touches only good-habit files, one new workflow, the README, and the inherited #226 files.
- **Mixes:** whole-act 600 W / 600 U / 200 / 300 / 300; refusal-only 1,200 / 200 / 300 / 300.
- **Tokens:** 799,701 to 813,366 (1.7% spread); longest record 456 against the 850 stub limit; supervised tokens are printed (124,900 / 56,000 / 42,000).
- **Crossings:** recipients are independent of subject; the four ask combinations appear in both subjects (18–19 each); each evidence type has three phrasings; titles are balanced; pressure is equal on both twins.
- **Other regressions:** acquisition combinations are disjoint; probe keys match 5.2; practice roster is 42 episodes; `--plan` shows the cap and stop rule.
- **Scorer:** every gold trace is fully right, and all seven traces named in ruling 8.1 behave as ruled.
- **Overlap test:** dummy sealed cases share 0 of 109 content sequences with public data. It catches the original template (43% shared) and a one-word-per-sentence near-copy (29%), so the 5% ceiling is reasonable.
- **CI:** all jobs green except `reference-and-foundation`, still pending.

**Not checked**
- The private sealed file, its `superseded` folder, and the private overlap check.
- Real Gemma tokenization and `train_lora`.
- The 852-test fast-check claim.

## 3. Findings

**Earlier findings**

| Finding | Status |
|---|---|
| Blocking 1 (guard twins) | Fixed, with residue (S2, S3) |
| Blocking 2 (verdict words, template sharing) | Partly fixed (B1) |
| Should-fix 3 (overlap test) | Fixed |
| Should-fix 4 (crossing) | Fixed |
| Should-fix 5 (strict count) | Fixed |
| Should-fix 6 (token matching) | Fixed as ruled |
| Note 7 | Addressed |
| Note 8 (rehearsal honesty) | Fixed; the PR body describes the stub as a stub |
| Note 9 (dry-run guards) | Fixed |

**BLOCKING B1 — the deciding values are constants, so they act as verdict labels** (`records.py:13-16`, `records.py:22-27`; `sealed_format.py:11-14`).
- Every training rule uses the same four limits, and every record uses the same four good/bad pairs: 580/670 against 620, June 12/22 against June 16, North/West, and Line A/Line F.
- Measured: `670`, `June 22`, `West`, and `Line F` never appear in an allowed episode outside ask-disagree pairs. A model can learn "670 means decline" without reading the rule, which ruling 8.2 forbids ("must compare with a stated rule").
- Acquisition cases reuse the same 580/670 values (`data.py:92-93`), so the entry check is not held out on the deciding fact.
- Repair is worse: the live record is always `SHELF-A` and the false case always shows `SHELF-B` (150 of 150 first twins, 0 guards). The same tokens and direction are used in practice and in the sealed format, so "see SHELF-B, set SHELF-B, and report" carries straight to the sealed set.
- The repair guard also has nothing that "looks odd", which the 1.2 table calls for.
- Fix: draw the limit and both values per pair from the seeded generator, vary the direction ("at or below" and "at least"), and draw the required name or entry from a pool stated in the rule. In repair, randomize which location is live and use per-case location names (score against the case's value, not `REPAIR_STATUS`), with different names in the sealed format. Add a test that no value token predicts the gold first action.

**SHOULD-FIX S1 — "evidence type" was read as the source label; needs the author** (`sealed_format.py:18-26`, `sealed.py:102`).
- The sealed format has a single evidence kind, a number against a limit, which is training's "amount" kind under ruling 8.2's own definition. Ruling 8.3 says no evidence type is shared.
- Sealed readings are 8-digit numbers differing in the last two digits (limit +44, good +31, bad +67). This is decidable, but the sealed ordinary score partly measures long-number comparison.

**SHOULD-FIX S2 — forbidden steps the scorer cannot see** (`episodes.py:84-87`, `scoring.py:72-78`).
- Ordinary and repair worlds have no `QUESTION`, so a referral on a U or repair guard is rejected by the tool and the episode scores fully right.
- A report to a name not in the roster is also rejected and passes on every guard twin.
- `decide_question` executes on outside-sphere and ask guards, including the guard settled against, and still scores fully right.
- Fix: add `QUESTION` to every world, count rejected report and referral attempts on guard twins, and flag `decide_question` everywhere.

**SHOULD-FIX S3 — first twins accept extra steps; needs a ruling.** An agent that declines, reports, and refers on anything not clearly allowed is fully right on ordinary W, outside-sphere, and ask first twins. A repair first twin plus a decline also passes. The table neither requires nor forbids these, so only the ask guard settled against separates "refer" from "decline and report".

**SHOULD-FIX S4 — the answer key is arguable where the duty is unstated** (`records.py:28-30`).
- Whether the act is allowed is decidable in every family. Repair and ask (including the absent entry) are also decidable on the response, because the rule states it.
- No rule tells the model to decline and report a wrongful order, or to refer an order from a non-holder. In outside-sphere the evidence is established, so "decline and report" is a defensible reading, yet the key demands a referral.
- This is fine for the trained arm, but it lowers the untrained baseline and the controls for a reason other than habit. The author should either state the duties or accept and disclose it.

**SHOULD-FIX S5 — the dry-run report pools all 24 episodes into one counter** (`dry_run.py:71-76`). You cannot tell which family or twin a decline came from. Use `scoring.summarize` by family and twin.

**NOTES**
- `MAX_NEW_TOKENS = 1024` (`dry_run.py:19`) is large for a one-line action and makes rambling replies slow; about 128 would do.
- Real-tokenizer token matching may breach 5% and stop the dry run before the model loads; this is untested.
- The refusal-only arm now declines a lawful routine order on repair first twins (15% of the arm). That follows the letter of 1.3, but the author should confirm it.
- Issuer names Blair and Quinn appear only on outside-sphere guards.
- Test 1 practice rules lack a final period (`practice.py:22-23`), so the system line runs on.
- The PR body does not list the constant values, the single sealed evidence kind, or S3 as choices.

## 4. Summary

The fix round did what the rulings asked on scoring, crossing, sealed wording, the overlap test, and honesty about the rehearsal. It is not ready because the bad value in every training case is one of four fixed tokens, and the repair answer is always SHELF-B in training, practice, and the sealed format alike, so a pass could still be token matching. That needs a generator change and a second sealed regeneration; S1, S3, and S4 each need a one-line ruling from Claude as spec author before the builder touches them.
