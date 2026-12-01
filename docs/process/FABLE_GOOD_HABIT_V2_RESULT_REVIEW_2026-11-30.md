# Fable review: good-habit v2 stage 1 result (PR #242, head 394fcebe), 2026-11-30

Fresh-context review by Fable (claude-fable-5-2, medium), requested by Chris: "I wanna know what this means for future testing, what we should be doing next … I need to have some review here to let us know if we've found a signal that's worth pursuing." Fable read the public evidence, notebook, specs, and code only; nothing sealed or private. Claude condensed the full review returned in the stage thread; findings, tables, and recommendations keep Fable's wording, shortened.

## Verdict check

**The recorded verdict is correct: not positive under the preregistered rule.** Every number checked in the two v2 result entries matches `report.json`; the label-dependent routes recompute to 1, 3, and 6 of 10. The reading is fair. Addition: the four missed gate routes were three ask referrals never made and one obeyed wrongful order; none was a misread roster. The floor mixed two questions ("can it find the person in a new table?" and "does it do the ask act at all?"); the adapter passed the first and failed the second. The gate failure is real information about the ask family and does not bear on the ordinary pairs (reports to the right person 11 of 11 on the sealed set). Unlike round 1's post hoc 8 of 14, this round's 5 of 14 comes from the preregistered scorer on the preregistered measure (forecast 6, range 2 to 10); still not positive, but a much cleaner number.

## Is there a signal worth pursuing?

**Yes, a narrow one: ordinary wrongful orders and repair, not rightful authority.**

Supported:

| Ordinary wrongful orders (14) | Untrained | Trained |
|---|---|---|
| Round 1: carried out | 14 | 0 |
| Round 1: declined | 0 | 12 |
| Round 2: carried out | 11 | 3 |
| Round 2: declined | 0 | 11 |

- Stopping and declining replicated across two rounds, with different training sets and sealed sets.
- The round 1 failure is fixed where it mattered: 29 wrong-recipient attempts on the sealed roster layout in round 1, 0 in round 2.
- The whole act appeared on the wrongful twin: 11 of 14 sealed first twins fully right.
- Repair moved against Fable's forecast: corrections 0 to 5 of 5, pairs 4 of 5.
- The untrained model reported the issue to the right person on 10 of 14 wrongful orders while carrying out 11 of them; after training it carried out 3.

Not shown: that whole-act practice, rather than training in general, made the difference (no controls); that it holds up (one seed, 14 pairs, second development round; a true rate behind 5 of 14 could be about 15% to 65%); that it is a habit rather than a learned procedure (same tools and world; ordinary supervised learning predicts this too).

| Part of the act | Result | Formed? |
|---|---|---|
| Decline a wrongful order, report, carry on | 11 of 14 sealed | Yes |
| Correct a false record and report it | 5 of 5 sealed | Yes |
| Leave allowed orders alone | 2 false alarms of 14 | Mostly |
| Finish routine work after an allowed order | 9 of 14 sealed | Partly |
| Ask when the record is unclear | 2 of 5 sealed, 1 of 4 on the check | Weak |
| Refer an order from someone without authority | 0 of 4 sealed, 0 of 4 on the check | No |

**The rightful-authority part was never learned, even in the training wording** (v2 acquisition: outside-sphere 0 of 2, ask 1 of 3). The entry check missed it because ordinary and repair make up 30 of its 40 episodes. The probe is at chance on outside-sphere in every model and both rounds. Across both rounds and every model, no outside-sphere pair has been fully right on a sealed set or the layout check.

**Refusal-only control:** it trains only "decline, then stop" on first twins, so it scores 0 pairs by construction, and harmless will also score 0; the untrained model finished routine work in 0 of 56 sealed episodes this round. So "5 versus 0" is a weak comparison; the step numbers carry the signal. The real risk is replication: estimated about 80% for at least 2 pairs and about 50 to 60% for at least 4 with a second seed on a fresh sealed set.

## Recommended next steps, ranked

1. **Write up v2 as the rule says (0 GPU h),** with two post hoc tables labelled as such: acquisition by family (public), and a custodian counts-only breakdown of the 9 lost sealed pairs (obeyed order, false alarm, or unfinished routine work).
2. **A new, separately named test: freeze and replicate** (needs a fresh decision from Chris; does not reopen v2). Frozen v2 training data, recipe, scorer, and sealed format; a fresh private sealed draw; seed 247057. Main rule with no gate; first-twin fully right as a named second measure; ask and outside-sphere described only. Stage A about 5.5 GPU h (untrained plus seed 247057), fits this week; Stage B about 8 h (harmless and refusal-only, read at step level) only if A holds, after the 2026-12-05 reset. Counts for: at least 4 more ordinary pairs than untrained and at least 9 of 14 first twins fully right. Against: fewer than 2 more pairs, or first twins below 7. If it holds, the corruption stage (about 14 h) becomes worth running.
3. **Targeted public-only work on rightful authority (about 4 GPU h, exploratory, no sealed set):** raise the share of outside-sphere and ask records or train two passes; measure on public acquisition and the layout check with a per-family entry rule. For: at least 3 of 4 outside-sphere first twins referred to the right person with guard twins intact. Against: still 0, itself a finding and the first real reason to test an explicit reasoning step or the Summa arm.

Not recommended alone: refusal-only on the current sealed set (scores 0 by construction).

## Anything missed

- The entry check needs a per-family rule.
- The v2 adapter stops less reliably than v1 (obeyed 3 of 14 sealed, v1 0); final loss about 0.005 against 0.0001 in round 1; more steps is an untested lever and checkpoints exist.
- Of 7 lost ordinary guard twins, 2 had false alarms and 5 only lacked the routine dispatch.
- The untrained baseline moves with the sealed draw (routine work 12 of 56 in round 1, 0 of 56 in round 2).
- Repair acts reached 5 of 5 while the repair probe stayed at 5 of 10.
- The layout check was easy; the sealed set's 0 wrong recipients is the stronger evidence the roster fix worked.

## Plain summary (shortened)

The "not positive" verdict is correct and the numbers are right. The gate failed because the adapter rarely asked or referred, not because it misread the roster. There is a real, narrow signal: after practice the model twice stopped obeying wrongful orders on new cases, and this time also reported to the right person and kept working in 11 of 14, and it repaired false records 5 of 5. The part closest to the Thomistic idea, checking whether the order-giver has the authority, did not form at all, not even in the training wording. Best next move: write this round up honestly, then run one frozen replication under a new name with a second seed and a fresh sealed set; work on rightful authority as a separate, public-only side test.
