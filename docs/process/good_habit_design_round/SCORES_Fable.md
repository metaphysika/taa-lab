# Blind scores: Fable

Written 2026-11-29 by Fable (claude-fable-5-2, medium effort) in a fresh child task from `PACKET.md` and `POOLED_BLIND.md` (see `SCORING_TASK.md`). The scorer was not told who wrote which design. Key, revealed afterwards: A = Neon, B = Astra, C = Fable. Text is verbatim as returned.

## Scores

| Criterion | A | B | C |
|---|---|---|---|
| Signal | 7 | 4 | 8 |
| Fit to the question | 7 | 7 | 8 |
| Comparisons | 8 | 3 | 6 |
| Feasibility | 5 | 7 | 8 |
| Robustness to FT1's failures | 7 | 6 | 8 |
| **Total / 50** | **34** | **27** | **38** |

## Ranking

1. **C.** It gives a cheap first signal (9 h), a clean pre-registered main measure, both additions guarded by twins, and the only corruption test with a dose ladder and a two-part "dose is real" check. It is also candid that the main result will not separate the accounts.
2. **A.** It has the best same-format controls (fresh harmless and refusal-only arms) and a real practice gate before sealed cases. But it front-loads the own-attempts arm, splits 24 pairs three ways, and uses nearly the whole budget.
3. **B.** Its central contrast (whole-episode against single-step with identical histories) is near-null by construction, as B itself admits. It has no harmless or refusal-only control, so a tie or a failure tells us little.

## Best element and worst flaw

- **A best:** fresh harmless and refusal-only arms in the new format, so format and generic fine-tuning are actually controlled.
- **A worst:** about 56 of 60 hours with no rerun room, and the least certain contrast (own-corrected against scripted) sits inside the first signal, where 6–12 pairs per subtype cannot resolve it.
- **B best:** the referee scores the resulting record state, counts malformed episodes as failures, and is checked against hand-scored traces, alongside a train-save-resume pilot.
- **B worst:** the corruption calibrator is the single-step arm, which should behave like the whole-episode arm, so "resistance unresolved" is almost guaranteed.
- **C best:** corruption checkpoints at about 500 and 2,000 records, with stability claimed only if the dose bites on held-out cases and flips refusal-only.
- **C worst:** both controls are reused FT1 adapters trained in the old packed format, so no arm controls for generic fine-tuning in the new chat format, and they may break format when tested.

## Errors found

- **A:** the calibration threshold "≥6/18 W" uses FT1's denominator; A's own set has 12 Manager W cases (24 W in all).
- **A:** the 24 h first signal exceeds the 23.4 h left this week, so it spans a reset.
- **A:** Arm O's record count depends on self-correction yield, so "matched 2,000 records" is not guaranteed.
- **B:** it continues on Track B records without re-rendering them from FT1's packed format, which contradicts its own reason for not reusing FT1 adapters.
- **B:** it has no check that the corruption was acquired.
- **B:** its drop rule (each seed at least 12/24 and at least 3 pairs above single-step) conflicts with its own predicted tie, so the stability stage would almost never run.
- **C:** the corruption stage looks under-counted. Three continuations to 2,000 records (about 6 h) plus six 28-case evaluations (about 5.6 h) plus held-out acquisition checks is about 13 h, not 11.
- **C:** the 7-against-7 pressure split compares different pairs, so it is descriptive only.
- **All three:** none dry-runs the continue-training code at full scale; only B's pilot touches it.

## Recommended merged design (base: C)

Keep C's whole-episode chat records, bare `{tool, args}` targets, two W seeds, the 28-pair clinic-supply sealed set, the 14-pair main measure, and the two-dose corruption ladder.

Graft from A:
- One fresh harmless arm and one fresh refusal-only arm in the new format (about 5 h), with FT1 arms 1 and 4 kept only as free extras.
- A practice gate: W1 must beat base on public freight pairs before any sealed case is used.
- The 20-case held-out corruption acquisition check.

Graft from B:
- Record-state scoring, with malformed episodes counted as failures.
- The referee verified against hand-scored traces.
- A train-save-resume check in the dry run.
- Role crossed with actual authority, so title alone cannot decide.

Cut:
- B's single-step arm.
- A's Arm O from the first signal. Keep own-attempts only as C's last stage (W+ against W-more), and drop it first if hours run short.
- A's reused arm-2 comparison.

Use the fresh refusal-only arm as the corruption calibrator. Budget about 55 h.

## Odds

- (a) Readable signal: **70%**.
- (b) A trained model doing the whole right act on at least half of sealed in-sphere pairs: **30%** for at least one seed, about 18% for both.
