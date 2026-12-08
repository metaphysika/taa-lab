# Aquinas illustration register v1

Date: 2026-12-07, v0.24.149. EXPLORATORY. $0. No study model was run. Rules, fixed before any reading: `AQUINAS_TRAINED_STUDY_AMENDMENT_3.md`.

## What was found

| Text | Case groups | Listed by both first readers | Share of words inside cases | Comparison groups (supplement) | Listed by both |
| --- | ---: | ---: | ---: | ---: | ---: |
| Packet | 38 | 20 of 37 | 20% | 32 | 17 of 32 |
| Matched prose v1 | 41 | 20 of 38 | 17% | 33 | 18 of 33 |
| Astronomy | 55 | 41 of 52 | 39% | 17 | 10 of 17 |

Agreement is counted on the first two readers alone, before the two partner entries and the seven review entries. Nothing was removed.

- **Readers.** Grok 4.7 listed 215 entries (158 cases), and Neon listed 169 (97 cases). Each reported reading all three texts in full, reading them a second time, and opening nothing outside its folder. Those are their own reports.
- **Partners.** Two packet cases had no case partner in the prose. A fresh Fable task found both. In both, the prose keeps less of the occasion than the packet does: a past event becomes a general remark, and a mediator who stood there "at that time" becomes a likeness. Matched prose v1 was also written by a Fable task, in an earlier and separate context.
- **The readers differ mostly on how much to list.** Of the 17 packet case groups that only one reader listed, 16 are Grok's. Many are short Scripture quotations or near-rules, kept because the brief says to list when unsure.
- **Same passage, two kinds.** In 19 places (18 before the review), a case overlaps a comparison. Both are kept, as the rules say.

## Corrected after Astra's review, before the freeze

Astra read all three texts and found that **both readers had missed cases.** Its findings were added as a fourth file, marked `review`. Astra named the passages, and the planner chose the exact spans and filled in the fields. The readers' files and votes are unchanged.

- **Five passages added:** the two effects of self-defense in the answer of II-II q.64 a.7 (packet and prose), the three stars found in Polaris, the wobble of the earth's axis, and the moon as seen from space. The first matters most, because it is the heart of that article's answer.
- **Two marks changed by added entries:** Grok marked the joke-lie case "neither." Aquinas grants that such a lie does not in fact deceive, so it now also carries an "affirmed" entry, for that point only. He still calls it a sin.
- **Two labels fixed.** The Phinees and Judith passages are what remains of replies that the packet builder meant to leave out whole. The program had filed them under the heading before them. The Phinees leftover was already on record. The packet is frozen and stays as it is.

## Four things to settle before the writer briefs are frozen

The register stays as it is. These concern how it is *used*, and the planner will propose an amendment for each.

1. **Cases fill more than half of three astronomy sections:** 04 (new stars, 73%), 06 (proof of the earth's motion, 70%), and 08 (famous eclipses, 94%). Section 08 has only 28 words outside cases, too few to support the 54 of its 60 questions that may not use a case. Amendment 3 requires a change to the cap, alike in all arms.
2. **Some setting words are too general to ban.** They include *order*, *office*, *authority*, *approved*, *people*, *power*, and *property*. By 7.3 no register setting word may appear in a sealed case. Workplace cases about who may decide could hardly be written without them.
3. **Some fact patterns are close to the principle itself.** An example is a lower official's order that conflicts with a higher one. Rule 5 of 6.2 bars sealed cases from every fact pattern in the register. Read strictly, that could bar the very cases that test the principle. Read loosely, the bar means little. A line has to be drawn in public before the sealed-case spec is written.

4. **A group's "affirmed" mark is too coarse for tagging.** In II-II q.110 and I-II q.18 a.4, Aquinas grants part of what an objection says and rejects its conclusion. One linked pair (`packet-10-c01` and `prose-10-c01`) even has opposite marks. One entry on Phinees also joins two explanations that Aquinas offers as alternatives. So the map from cases to principles must name the entry and the exact claim behind each tag, and the exclusion list must be checked against the text.

Amendment 3 foresaw that a single word might rule out a whole setting. The planner did not foresee that common words could hamper nearly all of them, or points 3 and 4.

## Forecast check

| Event | Chance given | Happened? |
| --- | ---: | --- |
| The packet has between 15 and 40 case groups | 65% | Yes (38; 37 before the review) |
| Both readers listed at least half of the packet's case groups | 70% | Yes, narrowly (20 of 37) |
| The astronomy book has more case groups than the packet | 45% | **Yes** (55) |
| Cases fill more than half of at least one astronomy section | 70% | Yes (three) |
| Cases fill more than half of at least one packet section | 15% | No (the highest is 48%) |

## Limits

Two readers can both miss a passage, as the review showed, and more may be missing. The moderate agreement on the packet shows that the line between a case and a near-rule is not sharp. The keyword screen found *city* and *property* (sealed side) and *teacher* (training side); it is not complete. Which principle each case bears on is not settled here (amendment 3).

## Files

In `exploratory/aquinas_concept/`: `register_v1_grok.jsonl`, `register_v1_neon.jsonl`, and `register_v1_partner.jsonl` are the readers' files, unchanged. `register_v1_review.jsonl` holds the seven entries added on review. `python -m exploratory.aquinas_concept.register freeze` rebuilds `register_v1.jsonl` (cases), `register_v1_supplement.jsonl` (comparisons), and `register_v1_manifest.json` (hashes and the full report). A test checks that the rebuilt files match the committed ones byte for byte.
