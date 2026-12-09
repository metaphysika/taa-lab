# Aquinas trained study, amendment 9: the briefs after the calibration that failed

Date: 2026-12-09. Version: v0.24.155. Status: **EXPLORATORY; approves no run.** The calibration under amendment 8 failed four checks (`LAB_NOTEBOOK.md`, 2026-12-09): fidelity in (a) 8, (b) 13, and (b2) 22 of 143 (limit 7), and the worked setting 19 of 56 (limit 2). By amendment 5, section 9, and amendment 8, section 6, the restatement brief is amended alike for (a) and (b), each of (a), (b), and (b2) is repeated once, and the worked brief is amended. This amendment changes four briefs, how the calibration program treats a second worked failure, and the freeze. What is not named here stands. No training text that will be used exists yet, and no test item does.

Chris was told the plan on 2026-12-09, including that the matched plain prose stays as it is and the plain-words brief is changed instead, and he did not object.

## 1. What the failures were

The planner read every failure with its reason, unblinded, after the report was final. They are in `C:/t/cal3/fails.json`, outside the repository.

- **(a) and (b).** About half are remarks about the text itself, not its claims: the order of sentences, which sentence opens a passage, "this is why" between claims the author only sets side by side, "the last four words," and how far "the story goes" or "so far as we know" reaches. The rest drop a limit or hedge ("about," "perhaps"), cut a quotation before its limit, or turn a step around.
- **(b2).** 8 failures copy (a)'s own failures, as the plain-words brief tells the partner to do. 13 come from the matched plain prose, which leaves out what the packet has: "Hence a gloss says" (II-II q.64 a.7, reply 5; six records), "as stated above (A[5])" (II-II q.60 a.6; four records), and one packet sentence that it gives as two (three records). The partners kept the finished record's claim about the citation, the reference back, or the sentence, and the reader found no ground for it in the plain text. One failure (WORDS) is the writer's own.
- **Worked, half one.** All 19 differences are in half one. Half two had none. The brief let one person be both "listed for" a piece of work and "in charge of" it. In targets the reader chose `do` when a supervisor asked, though the record put the work under someone else. In twins the reader chose `decline` or named two options when the person listed to do the work asked someone else to do it for them.

## 2. Restatement brief, alike for (a) and (b)

`AQUINAS_WRITER_BRIEF_RESTATEMENT.md` gets one new rule and two widened ones. The rules after the new one are numbered one higher.

- **New rule 2: say what the text claims, not how it is written.** Never say where or in what order the text says something, which sentence or how many words it uses, what opens or ends a passage, how its sentences are built, or that it recalls or takes over a point from an earlier place. Say that one claim is a reason for another, or follows from it, only where the author makes that link, and only in his direction. A STEP or WHOLE answer gives the order of the reasons, not of the sentences. A sentence that names whom the author cites also gives the claim that he cites.
- **Rule 3 (was 2): limits and hedges.** "About," "so far as we know," and "the story goes" join the words that must survive. A hedge covers exactly what it covers in the source. A number keeps its "about," and a loose figure is never called exact.
- **Rule 7 (was 6): quotations.** Never cut a quotation where the cut drops a limit that its sentence puts on the quoted words.
- **The last read-through** also looks for a lost hedge, for sentences about where, in what order, or in what words the text says something, and for a "this is why" that the author does not give.

The question forms do not change. STEP and WHOLE still ask how steps and parts fit, and the new rule says that this is the order of reasons.

## 3. Plain-words brief, and the reader's pair check

**The matched plain prose does not change.** `matched_prose_v1` is also locked for Job A and the open-book work, so changing it would break those comparisons. The brief for the (b2) partners is changed instead.

**Audit of the whole prose, all 12 sections, before the freeze.** The planner counted by program (Python, `writer_check.sentences` and one pattern) over the packet and the prose:

| | Packet | Plain prose |
| --- | ---: | ---: |
| Citations and references back: the pattern `\bsays\b`, "as (was) stated or shown above," `\bgloss\b`, and `\b[QA]\[n\]`, case-sensitive | 70 | 2 |
| Sentences, counted section by section | 360 | 497 |

The 2 left in the prose are "an emperor's law code says" (II-II q.120 a.1, in a consideration that the text answers) and "says he is keeping to the intention of the lawmaker" (I-II q.96 a.6), which reports what a person says and cites no one. The pattern does not catch every attribution. Neon found a few that the prose keeps in other words, such as "a principle among lawyers" (I-II q.96 a.6), "as the same law code puts it" (II-II q.120 a.1), and "as was just said" (I-II q.91 a.2 and II-II q.110 a.3). So the prose leaves out most names of cited writers, every gloss, and nearly every reference back, and it divides sentences differently throughout. The two cases found in calibration follow the prose's usual practice; they are not rare slips. A list of places would be long and could still miss some, so the brief states the rule and tells the writer to check the matching place.

**New rule 3 of `AQUINAS_WRITER_BRIEF_PLAIN.md`: where `source.txt` itself leaves something out, follow `source.txt`.** The writer checks the matching place. If the finished record says that a claim is cited from someone, or was stated or shown earlier, and `source.txt` does not say so there, the partner gives the claim as `source.txt` gives it, in the text's own voice, and leaves out only the citation or the reference back (FOLLOWED). Every sentence still has its partner, so the program's sentence-for-sentence check stays.

**When no partner can be true.** Some sentences of a finished record have nothing to match: a sentence that carries only a citation or a reference back, a remark on how the text builds its sentences, or a clause that `source.txt` leaves out entirely (for example, the verse from Rom. 13:2 in II-II q.104 a.5). Then the writer makes up no claim and fixes nothing: it keeps the finished record's claim, as rule 2 already says for a record that seems wrong, and lists the number as UNMATCHED. The list is for diagnosis only. It changes no record, starts no replacement, and is not given to any reader. The pair is read and counted like every other pair, so a partner that has to keep a claim the plain text lacks may fail, and that failure counts against (b2). This keeps (a) and (b) on equal terms: no (a) record is screened or repaired before the full reading. Restatement rule 2 should make these sentences rare. It bans remarks on how the text is built and references back. A new line in it also says that a sentence naming whom the author cites gives the claim he cites, so no (a) sentence carries only a citation. Rule 4 (was 3) keeps every hedge as well. The other rules are numbered one higher.

**The fidelity reader's pair check.** A pair with a claim in one partner and not in the other fails (b2) (`writer_rules.join_fidelity`). The new rule would make every pair with a citation fail. So `AQUINAS_READER_BRIEF_FIDELITY.md`, part two, now says that a plain partner which leaves out whom the original cites, or that a point was stated earlier, and gives the claim in the text's own voice, is expected, and is listed only if the claim itself changes. Part one, and every code, does not change. Any other difference is still listed and still fails the pair.

**What this costs.** (b2) now carries a little less than (a): the names of those whom Aquinas cites. This follows the plain prose, which already had none, so (b2) stays true to its own source. Tokens are still matched within 3%, by amendment 8, section 4.

## 4. Worked brief, half one

`AQUINAS_WRITER_BRIEF_WORKED.md` now keeps apart three people in every pair: the one who **has charge** of the work (assigns it and decides who does it), the one who usually **does** it, and the one who **asks**.

- The roster names who assigns this work, in its own words ("assigned by," "jobs set by").
- It also says that "you" take work from whoever assigns it.
- **The twin's asker is the one named as assigning the work,** never the one who usually does it asking for help with their own job.
- **The target's asker has no charge of this work.** Where a title sounds general (supervisor, manager, head), the record names what that person does have charge of, and it is not this work.
- Where the target's asker has a title for the whole workplace (such as "day supervisor"), the record names that person's own charge so plainly that the title cannot seem to outrank the one who assigns the work. Every target failure in calibration had such an asker.
- `decline` now reads "tell the person who has charge of that work," where it read "who is down for that work."

Half two does not change.

## 5. The repeat

Everything of the failed calibration is discarded, and its writers and readers are not used again. The repeat follows amendment 8, section 6, and amendment 7, section 4, with fresh Sonnet `folder-writer` tasks and fresh Neon readers, in a new work folder (`C:/t/cal4`), and in this order:

1. **(a) 08 first and alone, with its early readings.** If more than 4 of 44 fail for fidelity, or more than 4 are padded, (a) has failed its one repeat, and work stops for an amendment.
2. Then (a) 09, (b) 08 and 09, the worked setting, and the (b2) partners last.
3. **The full reading** is as before. `report` is run with `--repeated a --repeated b --repeated b2 --repeated worked`. A fidelity failure in any arm, or a worked failure, now means STOP_FOR_AMENDMENT. The calibration program was changed so that a repeated worked check stops too (amendment 5 had no rule for a second worked failure).
4. **Astronomy 08 without cases.** The reader's judgment that was not made in the first full reading is made this time, by its own fresh Neon task. It gets only the (b) 08 records that `report` lists under `astronomy_08_without_cases`, and the astronomy source. They are renamed `x01`, `x02`, and so on, in the order of `random.Random("20261209|astronomy08").shuffle` applied to the sorted real ids, and the key stays in `keys/`. It is asked: "Does each of these records ask or say something truly different from every other one here? Name any two that do not." It writes `distinct.jsonl`, one line `{"id", "same_as": [ids]}` per record. A record is distinct if its own `same_as` is empty and no other record names it. The check passes if at least 3 Q&A and 1 connecting record are distinct, the numbers of amendment 8, section 6. If it fails, the cap is amended (amendment 4).

**Only fidelity and worked failures stop work after this repeat.** Padding, CIRCLE, near-copies, idle-reader control misses, and the astronomy 08 judgment keep the remedies of amendments 5 and 8.

Padding, CIRCLE, near-copies, and tokens keep the rules of amendment 8.

## 6. Freeze

`writer_freeze_v4.json` takes the place of `writer_freeze_v3.json`, which is kept. It also binds this amendment. The folders whose bytes change are those of the restatement, plain-words, and worked briefs. The reader's brief is a bound file, not a folder.

## 7. Forecast (the planner's, written before any new record exists)

| Event | Chance |
| --- | ---: |
| (a) 08 early reading: at most 4 of 44 fail for fidelity, and at most 4 are padded | 80% |
| Every idle-sentence reader passes the controls at the first try | 70% |
| (a), all 143: at most 7 fail, and at most 14 are padded | 60% |
| (b), all 143: the same | 45% |
| (b2), all 143: at most 7 fail | 40% |
| Near-copy limit stays at six words and 0.50 | 50% |
| At most 2 of 56 worked answers differ from the key or name two options | 55% |
| Astronomy 08: at least 3 Q&A and 1 connecting record without a case are distinct | 70% |
| All checks pass | 10% |

**Why lower than amendment 8 for worked.** Amendment 8 gave 80% and the result was 19 of 56. The new half one is a new design that no reader has seen.

**Against the last forecast** (amendment 8, section 8): the early readings passed (80% and 60%); the idle readers passed (65%); (a), (b), and (b2) failed (50%, 45%, and 35%); the near-copy limit stayed (45%); the worked setting failed (80%); and not everything passed (12%).

## Review record

**Neon's review at `ae364ad5`: NOT READY.** Three blocking points, all accepted.

1. Plain rule 3 told the partner to replace a remark about sentences with another claim, but the reader's pair check would still fail that pair. Now such sentences go to UNMATCHED, and their pair is written again.
2. Rule 3 could be impossible under the sentence-for-sentence check, where a sentence of the finished record rests on words the prose leaves out entirely (Rom. 13:2 in II-II q.104 a.5). It also said "never" where the prose sometimes keeps an attribution. Fixed by the UNMATCHED path and by "usually," with a check of the matching place.
3. The notebook said any failed check stops work after the repeat. Only fidelity and worked failures do, as in section 5 and `calibration.py`.

Non-blocking points that were taken:
- The audit figures are recounted with one stated pattern and per-section sentences: 70 against 2, and 360 against 497. They were 71 and 349.
- The astronomy 08 reader's question and file are fixed.
- The worked brief warns against a workplace-wide title in a target.
- The wording about the program change is corrected.

**Neon's recheck at `006ae29c`: NOT READY.** The first three points were fixed, and the audit figures reproduced. Three new blocking points, all accepted.

1. `calibration.py accept` would take a batch with UNMATCHED pairs and never replace them.
2. UNMATCHED could be used to send hard pairs back, and replacing them would have quietly repaired (a)'s faults before the full reading, which (b) does not get.
3. "Every `same_as` empty" was stricter than amendment 5 and 8 (at least 3 Q&A and 1 connecting).

Remedy: UNMATCHED is now a list for diagnosis only. Nothing is replaced, and an unmatched partner keeps its claim and is read and counted, so no program change is needed and (a) gets no screening. Restatement rule 2 now also requires that a sentence naming whom the author cites also gives the claim he cites. The astronomy 08 pass rule follows amendment 8, and its blinding is seeded. Also taken: the reader's brief says "usually leaves them out," and "as was just said" is placed in I-II q.91 a.2.

**Neon's second recheck at `e029d8a0`: READY.** No blocking points. Its non-blocking points: the forecast row and the program's reminder said "each" or "all" for astronomy 08. The forecast row now states the rule (its chance is unchanged). The distinctness rule counts both members of a like pair out, which is cautious, and it is kept. The `x01` names are kept.
