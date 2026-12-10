# Aquinas trained study, amendment 11: short one-claim answers, one sampled reading, and on to the training pilots

Date: 2026-12-09. Version: v0.24.157. Status: **EXPLORATORY; approves no training or test run.** The amendment 10 pilot failed (`LAB_NOTEBOOK.md`, 2026-12-09): in section 05, padding was 26 and 28 of 66 (limit 6), and confirmed fidelity failures were 3 and 6 (limit 2). Chris chose to stop amending the briefs and to have a fresh Fable task review the whole path to testing. Fable's answer was that the shape of the text was wrong, not the study. The number of records was set by a token budget that thin sections cannot fill, and the 5% gate sat at the writers' usual error rate, so passing was close to a coin flip. On 2026-12-09 Chris chose Fable's option A. This amendment replaces the calibration of amendments 5 to 10. What is not named here stands.

**Chris also said that two days of reader rounds used his whole week's GPT and Gemini quota.** So this amendment also cuts the number of reader jobs, and says how many there will be.

## 1. The shape of the text

- **No connecting records.** Their places become Q&A records. Each section now has 77, 44, 99, 99, 77, 99, 99, 44, 99, 121, 121, and 77 Q&A records (sections 01 to 12): 1,056 written per arm, and 960 trained after one in eleven is held out. That is the 960 reading records per arm of design 4.1. The held-out set is 96 per arm, above the 72 the surprise test needs.
- **One claim to an answer.** Each answer teaches one claim of the section, with the reason, limit, or step that the section gives for it. A WHOLE answer may join two. A section has fewer claims than records, so each claim is asked about in several records from different sides, and the brief says so. Within one answer, nothing may be said twice.
- **Short answers, with no length to reach.** Answers are 40 to 150 words, and questions 12 to 60. The lengths are written into each folder's `TASK.txt`, so older folders keep their own.
- **The claim sheet comes first.** `plan.txt` begins with every claim of the section, its source sentence, the author's link word, and its limits and hedges. Then each record names the claim it teaches.
- **Kept from amendments 9 and 10:** the rules on hedges, link words, citations, quotations, and examples. The plain-words brief keeps its rules, without the connecting lines.
- **Case caps** follow the records. In the Aquinas packet each section may use its cases in one record in eleven. In astronomy, sections 04, 06, and 08 may use them in 72 of 99, 68 of 99, and all 44 records.

**Dose.** The planned scored tokens fall from about 182,000 to roughly 110,000 per arm (`calibration.PLANNING`, a guess). The lost tokens were mostly repetition, but "too little text" becomes a stronger rival explanation for a null result, and it will be printed with any result.

## 2. Order and readers

1. **Writers.** Fresh Sonnet `folder-writer` tasks write all 12 sections of (a) and (b). Flags and caps are settled as before (amendment 7). Then fresh writers write the (b2) partners from the accepted (a) records. The worked settings 02 to 16 are written alongside. Setting 01 passed in round 2 (0 of 56) and is kept. Writers run on Claude, not on GPT or Gemini.
2. **One fidelity reading of a sample.** `textbatch readers` takes the 22 records that `writer_rules.fidelity_numbers` draws from every section of every arm. Each (a) record is read beside its (b2) partner, and (b) is read alone. That makes 9 reader jobs of 88 records: 6 of pairs and 3 of astronomy. The (b2) partners are written before this reading, so the pairs are read once, not twice.
3. **Repair, not a gate.** Every failed record is sent back to its writer with the reader's reason and corrected. A failed (a) record goes back with its partner. The batches are taken in again, and only the repaired records are read again, by one or two fresh readers (`textbatch recheck`). The report gives, for each arm, the failures found in the sample, those of its own (amendment 10's rule for (b2)), and those left after repair.
4. **When work stops.** Work stops and goes back to Chris only if an arm's serious failures of its own exceed 2% of the records read from it. Serious means REVERSES, a reversed conclusion, or ADDS, a claim the source does not make. With 264 records read per arm, that is more than 5. The other failures are repaired and reported, and are not a gate.
5. **Worked block.** `textbatch worked` gives one reader 8 sampled records of each setting from 02 to 16, 120 in all, with no key and no reason. More than 4 differences stops work and goes back to Chris. That is the rate of amendment 5's 2 of 56.
6. **Flag readers** settle the program's case flags as before, one job per arm at most. They may run on Claude Haiku to spare Gemini quota.
7. **Then** the matching table, the base-model check, Freeze 0, and the two training pilots on public items, as in the design (7.2 and 8.2).

**Dropped:** calibration rounds, pilots of the brief, padding readers and the padding gate, second readers, early readings, and connecting records. Padding is not measured. Fidelity becomes a reported rate in a sample, before and after repair, not a passed gate.

**Reader jobs, counted before any are run:** about 9 for fidelity, 1 or 2 for recheck, 1 for the worked block, and up to 3 for flags. That is about 14 in all, or about 11 on Gemini if the flag readers run on Claude Haiku. The three calibration rounds and the pilot used about 60 to 70.

## 3. What this changes, and what it costs

- **These rules were chosen after results were seen.** That is disclosed here and in the notebook, as in amendment 10. Nothing is preregistered yet, and no sealed case exists.
- **Design 7.4 is amended.** It said: "A batch is rejected and rewritten if more than 5% of its sampled items fail. No reader removes single records from one arm only." Batches are now repaired record by record, by their own writers, under the same rule in every arm. No record is removed, so no arm loses records.
- **Unread records keep their errors.** About 22 of every 88 records are read. The sample's failure rate before repair is the best estimate of the rate in the unread records, and it will be printed with any result.
- **The calibration programs** (`calibration.py`, `calibration10.py`) are kept for the record. Their tests keep amendment 10's counts, and they are not used again.
- **Unchanged:** the frozen matched prose, the test set and its lookup, the worked brief, the near-copy and quotation checks, the incident flagger, token matching, and the order of freezes.

## 4. Freeze

`writer_freeze_v6.json` takes the place of `writer_freeze_v5.json`, which is kept. It binds this amendment. The restatement and plain-words folders change in `BRIEF.md`, `TASK.txt`, and `check.py` (the lengths now come from `TASK.txt`), and the worked folders do not change.

## 5. Forecast (the planner's, written before any new record exists)

| Event | Chance |
| --- | ---: |
| No arm stops for serious failures (at most 5 of 264 each) | 75% |
| (a) failures before repair at most 5% of 264 (13) | 50% |
| (b) failures before repair at most 5% of 264 (13) | 45% |
| Worked block: at most 4 of 120 differ | 70% |
| The writers finish all 36 text batches without a cap or flag problem that needs Chris | 70% |
| First training pilot runs within 7 days of this amendment | 50% |

## Review record

One review, by a Claude Sonnet task on 2026-12-09 (Claude, to save the GPT and Gemini quota). It found the change NOT READY, with one blocking fault and nine smaller ones. All ten were fixed before any writer started; no text had been written, so no result was seen.

1. **Blocking.** Sections 10 and 11 have 121 Q&A records, but any number above 100 was still taken as a connecting record, so records 101 to 121 would have been checked and named as connecting records in all three arms. Fixed: the kind of record now depends on the section's own count, the checker uses the section's form count, and a test covers record 101.
2. The recheck report no longer carries a stop. Only the first reading can stop the batch.
3. The recheck report refuses to run when no recheck folder was made.
4. The first report keeps a hash of every accepted record. A recheck refuses to start if a failed record was not changed, or if a record not listed for repair was changed.
5. When only a plain-words record is repaired, its unchanged original is read beside it for context. That original is now reported apart and not counted.
6. A plain-words record whose original failed with a shared code still counts toward the stop if it adds a serious fault the original lacks.
7. The WHOLE question now reads "How do two parts of the section fit together?", to match "a WHOLE answer may join two".
8. A plain-words partner may differ in length by 10% or 3 words, whichever is larger, in both the brief and the checker, since short answers made 10% less than one word.
9. The worked reading runs the form check on every setting w02 to w16 before it samples.
10. The training file list no longer names connecting.jsonl, and two old count comments were corrected.
