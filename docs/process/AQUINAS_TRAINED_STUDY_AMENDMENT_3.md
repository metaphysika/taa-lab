# Aquinas trained study, amendment 3: the illustration register

Date: 2026-12-07. Status: **EXPLORATORY; written before any reader starts.** It amends design section 6.2 and carries out step 2 of amendment 2. Reading and listing are free offline work. Nothing here approves a run.

## What changes in the design

1. **The register holds cases.** Section 6.1 defines a source illustration as a demonstration: concrete deciding facts with the right response. An astronomy book has no right responses, so one wider test serves all three texts: **one occasion**, real or supposed, and what was done, should be done, or came of it. Naming a *kind* of act (level E2) or how things regularly behave is not a case.
2. **Comparisons go in a separate supplement.** "The soul is the life of the body" demonstrates no decision. The supplement helps the audit (6.3). The cap, the sealed exclusions, and the *source-illustrated* tag do not use it.
3. **Cases with a rejected response are in the register too,** for example one told inside an objection. They count for the cap and the sealed exclusions like any other. Each entry records whether the author affirms the response. The *source-illustrated* tag uses only cases that at least one reader marked as affirmed.
4. **A third reader may add partner passages,** as described below. Amendment 2 named only two readers.

Everything else in 6.2 stands.

## Who reads

- **Two fresh tasks from different families:** Grok (`grok-4.7`) and Neon (`gemini-4-neon`). Each gets its own folder with the brief (`AQUINAS_REGISTER_READER_BRIEF.md`), the form checker, and the three texts. Neither sees a test case, the other's list, or this note.
- **Partner reader:** a third fresh task, used once, after the first merge (`AQUINAS_REGISTER_PARTNER_BRIEF.md`).
- None of the three is used again as a writer or checker in this study. The folder is an instruction, not a lock, so this rests on the tasks following it.

## How the lists become one (`register.py`)

1. **Nothing is dropped.** Every entry of every reader is kept whole, with its own span, article part, point, and fact pattern. No one, including the planner, may remove one.
2. **Grouping.** CASE entries of the same section whose spans overlap form one case group. COMPARISON entries are grouped in the same way, apart from the cases, and go to the supplement. If one reader calls a passage a case and the other a comparison, it is in both. Links never change a kind.
3. **Partners.** The prose retells the packet, so each case in one should be linked to a case in the other. For every single CASE entry that its own reader did not link to a CASE, the partner reader finds the passage in the matching section that retells it and fills in a full CASE entry, or answers "none." Its answers are kept in their own file, named by reader and entry id. The program then groups everything again. Agreement is counted before the partner entries are added.
4. The final register can be rebuilt from the two lists (labeled `grok` and `neon`), the partner file, the review file (point 5), and the hash-checked texts in the repo.

5. **Added after the readings, before the freeze (2026-12-07).** The review of the finished register may add entries that the readers missed or misjudged. They go in a separate file marked `review`, change no reader's file or vote, and do not count toward agreement. The first text of this amendment did not provide for this.

## Reported with the register

Case and comparison groups by section, and how many both first readers listed; the share of each section's words inside cases; "none" answers; and a keyword screen for case setting words that name a sealed-side or training-side setting (7.3). The screen is not complete. **Agreement is reported, not tested.** Two readers who agree can still both miss a passage.

## How it is used later

- **Cap (6.2, rules 2 to 4):** case spans and setting words.
- **Sealed exclusions (rule 5):** the sealed-spec writer gets an exclusion list with only case setting words and fact patterns, not spans or texts. If a word would rule out a whole sealed-side setting, that is settled in public before the spec is written.
- **Tag (rule 6):** the readers' "points" are free text and do not settle which principle an entry bears on. A public map from case groups to principles is made and frozen with the writer briefs, before any training result exists.
- **Audit (6.3):** a match only flags a record. The blind reader still decides its level, E0 to E4.

## Known risk, with its rule fixed now

A section of the astronomy book tells of famous eclipses, and much of it may be cases. At most 6 of a section's 60 question-and-answer items may use a case. If cases fill more than half the words of any section in any text, the planner writes an amendment on the cap, alike in all arms, **before the writer briefs are frozen.** The register itself is not thinned.

## Freeze

After a review, both lists, the partner file, the register, and the supplement are committed with their hashes. Later errors are corrected only by a dated amendment.

## Forecast (the planner's, before any reading)

| Event | Chance |
| --- | ---: |
| The packet has between 15 and 40 case groups | 65% |
| Both readers listed at least half of the packet's case groups | 70% |
| The astronomy book has more case groups than the packet | 45% |
| Cases fill more than half of at least one astronomy section | 70% |
| Cases fill more than half of at least one packet section | 15% |

## Review record

Astra's review of the first version, at `3a4c119f`: NOT READY. (1) It changed the design without calling itself an amendment. (2) The test of a case also let in kinds of acts and ordinary regularities. (3) The third reader's work had no file format. (4) A linked comparison could become a case with no fact pattern, and a merged span could lose its article part. All four are addressed above. The forecast was set again for the narrower test, still before any reading.

Astra's second review, at `adda5a35`: NOT READY on two program faults. Words of a comparison that overlapped a case were counted as case words, and a link between two comparisons could hide a missing partner. Cases and comparisons are now grouped apart, and the partner reader is asked about every unlinked entry. The smaller points were also taken: agreement is counted first, "none" answers keep their ids, and the brief settles aims and long stories.
