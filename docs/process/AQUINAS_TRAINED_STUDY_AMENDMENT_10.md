# Aquinas trained study, amendment 10: fewer and tighter connecting records, a second reader, and a pilot

Date: 2026-12-09. Version: v0.24.156. Status: **EXPLORATORY; approves no training or test run.** The calibration repeated under amendment 9 failed again (`LAB_NOTEBOOK.md`, 2026-12-09): fidelity in (a) 9, (b) 10, and (b2) 13 of 143 (limit 7), and padding in (b) 15 of 143 (limit 14). By amendment 9, section 5, a second fidelity failure stops work for an amendment. This is that amendment. What is not named here stands. No training text that will be used exists yet, and no test item does.

Chris chose every change below on 2026-12-09, after he saw the round 2 failures and a review of the options by a separate Fable task: halve and tighten the connecting records, have a second reader confirm each failure, count only the plain partner's own faults, run a small pilot first, and repeat only what failed. If round 3 fails, work stops and the plan comes back to him.

**Two of these changes alter the scoring after a result was seen** (section 5). They are disclosed as such here, in the notebook, and in any write-up.

## 1. What round 2 found

The planner read every failure with its reason, unblinded, after the report was final. They are in `C:/t/cal4/fails.json`, outside the repository.

| Arm | Connecting failures | Q&A failures | Padded |
| --- | ---: | ---: | ---: |
| (a) | 6 of 33 (18%) | 3 of 110 (3%) | 8 |
| (b) | 4 of 33 (12%) | 6 of 110 (5%) | 15 |
| (b2) | 6 | 7 | not read |

- **Connecting records fail about five times as often as Q&A ones.** Most give a link that says more than the two passages support ("both speak against harsh treatment"). Two writers called their own links "loose" or "weak." Sections 08 and 09 are short and had to feed 11 and 22 connecting records each. 6 of the 15 padded (b) records are connecting ones.
- **(b2): 9 of 13 failures are copies of (a)'s,** as its brief tells it to do, each with a code its original also has. The other 4 are one pattern: the packet says "Hence a gloss says…", the plain prose says "So…", and the partner wrote that the reading is "supported" or "confirmed" by it, which turns the step around.
- **Hedges:** about three (b) failures describe a hedge instead of keeping it, or read one too strongly.
- **Astronomy 08:** none of the three Q&A records without a case was distinct, since all three quote the section's one sentence without a case. Both connecting records without a case were distinct.
- **Passed:** the early readings, the idle-reader controls, near-copies (six words, 0.50), tokens, and the worked setting (0 of 56 differ).

## 2. Connecting records: half as many, and tighter

**Number.** Every section now has 11 connecting records in every arm (`writer_rules.CN`), instead of 11 to 33. That is 132 written per arm instead of 264, and 120 trained after one in eleven is held out. Each section holds out one connecting record. The held-out set per arm falls from 96 to 84, still above the 72 that the surprise test needs. The planned connecting tokens fall by half, to 120 records and 31,500 scored tokens (`calibration.PLANNING`). The Q&A records do not change. The change is the same in every arm.

**Distribution.** The rule "at least three other sections, none more than 40%" goes. A connecting record may use any other section, and the same one more than once (`writer_folders.most_connections`).

**Case caps of astronomy.** Halved with the records, rounded up: section 04 from 16 to 8, section 06 from 15 to 8. Section 08 is in section 4 below.

**Brief.** The connecting paragraph of `AQUINAS_WRITER_BRIEF_RESTATEMENT.md` now says: join two claims only where the text itself joins them: both passages treat the same point, or one names the other's point and gives a reason for it, limits it, or applies it. Where the author gives a word for the link ("therefore," "because," "unless"), keep his word and direction. Where he gives none, say only that both passages treat the same point and what each says of it. Never call one the reason, cause, ground, or proof of the other, and never say that they agree, or that one confirms, supports, or repeats the other, unless the text says so. If no such link exists, choose another claim.

## 3. Q&A and plain-words briefs

- **Rule 2, restatement.** Where the author writes "so," "therefore," or "because," keep that same link: a claim he draws from another is drawn from it, never only "supported" or "confirmed" by it.
- **Rule 3, restatement.** Give the hedge itself; never describe it. Do not write that the author is cautious, tentative, or unsure, or that he only suggests or does not commit himself. State his claim with his own hedge word on it.
- **Claim sheet.** `plan.txt` now gives under each record's line every claim the answer will make, the source sentence it rests on, the author's link word between claims (or "none"), and every limit and hedge on it. The last read-through checks each record against its sheet, and a claim not on the sheet comes out or goes on the sheet with its sentence.
- **Plain-words brief, rule 3.** When a partner leaves out a citation, it keeps the claim's link to its neighbors as the finished record has it: "so" stays "so," and a claim drawn from another is still drawn from it, in the same direction, not "supported" or "confirmed" by it.

## 4. Astronomy 08 may use its cases

Every astronomy 08 record may now use one of the section's examples (case cap 33 and 11, `writer_rules.case_cap`). The check that at least 3 Q&A and 1 connecting record without a case are distinct is removed, with its reader. The section has a single sentence outside its examples, so three distinct records without a case cannot be written. The other sections and the Aquinas caps are unchanged.

## 5. Scoring: a second reader, and the plain partner's own faults

**These two rules were chosen after round 2's result was seen.** They change how failures are counted, not the reader's brief or what a failure is.

**A second reader confirms each failure.** After the first readers, `calibration10 confirm` builds one folder per text. It holds every record that a first reader failed and, beside them, as many that the first readers passed, chosen by a fixed hash (`amendment10-confirm|<id>`). All get new names, and the folder has the same brief and files as a first reader's, so nothing tells the second reader which records were failed. A fresh Neon reader reads it. A failure counts only if both readers fail the record; for (b2), only if the second reader also finds it the partner's own. The confirm key records the hashes of the records and of the first readers' files, so a second reading is never scored against anything else. The report also gives every arm's gross failures, the failures that were not confirmed, and how many of the passed records the second reader failed. A text with no failures needs no second reader.

**The plain partner counts its own faults.** A (b2) failure is inherited if its (a) original failed too, with at least one code in common. Any claim found in one member of a pair and not the other is always the partner's own. Inherited failures are reported but not counted, since (a) has already been judged on them. Under this rule round 2's (b2) had 4 failures of its own and 9 inherited (`writer_rules.inherited_failures`; counted by program on 2026-12-09). Round 2 had no second reader, so it cannot be recounted under that rule.

**Limits.** With 132 records per arm, 5% is 6 failures and 10% is 13 padded records (`writer_rules.calibration_verdict`, now in counts out of a given size).

## 6. The pilot, before round 3

A small pilot tests the new briefs on a section the calibration does not use: **section 05**, (a) and (b), 66 records each (55 Q&A and 11 connecting), with fresh Sonnet `folder-writer` tasks in `C:/t/pilot10`. The flags, caps, and form check are as in the calibration. Then `calibration10 readers WORK pilot`: one first reader per arm, both arms read for padding by two idle readers, then `confirm`, then `report`.

**The pilot passes if each arm has at most 2 confirmed failures of 66 and at most 6 padded records, and the idle readers pass their controls.** These limits are stricter than the calibration's 5% and 10%, so that a pass says something. If the pilot fails, work stops and the plan goes back to Chris. **The pilot is not a calibration attempt.** Its records are never used as training text. Section 05 is written again later, by fresh writers, with the rest of the study.

## 7. Round 3, only what failed

In a new work folder, `C:/t/cal5`, with fresh writers and fresh readers:

1. **(a) and (b), sections 08 and 09,** written again. No early reading. `calibration10 readers WORK first` reads (a) alone, without partners, and (b) the same way. Only (b) is read for padding, by two idle readers. Then `confirm` and `report`. Near-copies of astronomy and tokens are checked by program.
2. **Only if (a) and (b) pass:** the (b2) partners are written from the new (a). `calibration10 readers WORK plain` reads each pair side by side, as before. Then `confirm`, and `report` with `--carried C:/t/cal4/report.json`. Near-copies of the Aquinas text and tokens are checked by program.

**Carried from round 2, not read again.** The worked setting (0 of 56 differ; its records and brief are unchanged) and the padding of (a) (8 of 143). The (a) records are new, so their padding is **not measured** in round 3. The new rules ask for less comment, not more, but this is a judgment, and it is disclosed.

**Any failure in round 3 stops work, and the plan goes back to Chris.** That covers fidelity, padding, controls, near-copies, and tokens. There is no further repeat under this amendment.

**Readers** are split between two providers (Antigravity and Cursor), each a fresh Neon task at high reasoning effort, in its own isolated copy of its folder.

## 8. Freeze

`writer_freeze_v5.json` takes the place of `writer_freeze_v4.json`, which is kept. It also binds this amendment. The restatement and plain-words folders change in `BRIEF.md` and `TASK.txt` (connecting numbers, caps, and distribution). The worked folders do not change.

## 9. Forecast (the planner's, written before any new record exists)

| Event | Chance |
| --- | ---: |
| Pilot: both arms at most 2 confirmed failures of 66 and at most 6 padded | 45% |
| Round 3 (a): at most 6 confirmed failures of 132 | 65% |
| Round 3 (b): at most 6 confirmed failures of 132 | 55% |
| Round 3 (b): at most 13 padded of 132 | 65% |
| Round 3 (b2): at most 6 confirmed failures of its own, of 132 | 70% |
| Second readers confirm at most two thirds of first-reader failures | 50% |
| Near-copies and tokens pass | 85% |
| Round 3 passes in full | 30% |

**Against the last forecast** (amendment 9, section 7): the early readings passed (80%), the idle readers passed (70%), the worked setting passed (55%), and the near-copy limit stayed (50%). (a), (b), and (b2) failed (60%, 45%, and 40%). The astronomy 08 judgment failed (70%). Not everything passed (10%).

## Review record

One Neon review (Cursor, high effort), 2026-12-09, on commit 438a6631: NOT READY, with four blocking and four minor findings. Fixed without a second review, as Chris's lean plan allows: the confirm key now binds the record and first-reading hashes; the multi-section source check covers the plain source and the idle folders; a (b2) failure that the second reader finds inherited is not confirmed; the connecting paragraph allows both kinds of link without contradiction; the plain-words rule keeps the link's direction; the report gives token means, projections, and distances from (a), the number of controls, and which failures are inherited. One leftover brief line about the distribution check was kept, since the check can still print it in principle.
