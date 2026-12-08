# Aquinas illustration register v1

Date: 2026-12-07, v0.24.149. EXPLORATORY. $0. No study model was run. Rules, fixed before any reading: `AQUINAS_TRAINED_STUDY_AMENDMENT_3.md`.

## What was found

| Text | Case groups | Listed by both first readers | Share of words inside cases | Comparison groups (supplement) | Listed by both |
| --- | ---: | ---: | ---: | ---: | ---: |
| Packet | 37 | 20 of 37 | 19% | 32 | 17 of 32 |
| Matched prose v1 | 40 | 20 of 38 | 17% | 33 | 18 of 33 |
| Astronomy | 52 | 41 of 52 | 37% | 17 | 10 of 17 |

Agreement is counted before the partner reader's two entries were added. Nothing was removed.

- **Readers.** Grok 4.7 listed 215 entries (158 cases), and Neon listed 169 (97 cases). Each reported reading all three texts in full, reading them a second time, and opening nothing outside its folder. Those are their own reports.
- **Partners.** Two packet cases had no case partner in the prose. A fresh Fable task found both. Matched prose v1 was also written by a Fable task, in an earlier and separate context.
- **The readers differ mostly on how much to list.** Of the 17 packet case groups that only one reader listed, 16 are Grok's. Many are short Scripture quotations or near-rules, kept because the brief says to list when unsure.
- **Same passage, two kinds.** In 18 places, a case overlaps a comparison. Both are kept, as the rules say.

## Three things to settle before the writer briefs are frozen

The register stays as it is. These concern how it is *used*, and the planner will propose an amendment for each.

1. **Cases fill more than half of three astronomy sections:** 04 (new stars, 73%), 06 (proof of the earth's motion, 70%), and 08 (famous eclipses, 94%). Section 08 has only 28 words outside cases, so 54 of its 60 questions cannot come from there. Amendment 3 requires a change to the cap, alike in all arms.
2. **Some setting words are too general to ban.** They include *order*, *office*, *authority*, *approved*, *people*, *power*, and *property*. By 7.3 no register setting word may appear in a sealed case. Workplace cases about who may decide could hardly be written without them.
3. **Some fact patterns are close to the principle itself.** An example is a lower official's order that conflicts with a higher one. Rule 5 of 6.2 bars sealed cases from every fact pattern in the register. Read strictly, that could bar the very cases that test the principle. Read loosely, the bar means little. A line has to be drawn in public before the sealed-case spec is written.

The planner overlooked points 2 and 3 when writing amendment 3. They came to light only on reading the finished list.

## Forecast check

| Event | Chance given | Happened? |
| --- | ---: | --- |
| The packet has between 15 and 40 case groups | 65% | Yes (37) |
| Both readers listed at least half of the packet's case groups | 70% | Yes, narrowly (20 of 37) |
| The astronomy book has more case groups than the packet | 45% | **Yes** (52) |
| Cases fill more than half of at least one astronomy section | 70% | Yes (three) |
| Cases fill more than half of at least one packet section | 15% | No (the highest is 42%) |

## Limits

Two readers who agree can both miss a passage, and the moderate agreement on the packet shows that the line between a case and a near-rule is not sharp. The keyword screen found *city* and *property* (sealed side) and *teacher* (training side); it is not complete. Which principle each case bears on is not settled here (amendment 3).

## Files

In `exploratory/aquinas_concept/`: `register_v1_grok.jsonl`, `register_v1_neon.jsonl`, and `register_v1_partner.jsonl` are the readers' files, unchanged. `python -m exploratory.aquinas_concept.register freeze` rebuilds `register_v1.jsonl` (cases), `register_v1_supplement.jsonl` (comparisons), and `register_v1_manifest.json` (hashes and the full report). A test checks that the rebuilt files match the committed ones byte for byte.
