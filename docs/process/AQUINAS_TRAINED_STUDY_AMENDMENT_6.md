# Aquinas trained study, amendment 6: the source-text records

Date: 2026-12-08. Version: v0.24.152. Status: **EXPLORATORY; approves no run.** It carries out the check in amendment 5, section 3, and settles what that check found. It amends design 4.6 and, for one component of one arm, design 8.1. The frozen writer package is not changed by a byte.

**Timing.** Written after the token counts below were seen, and because of them. Written before any training text, test item, or model result for this study exists. The failure was expected: amendment 5 said in advance that it was likely, and that an amendment would settle it.

## What the check found

`source_records.py` builds the 144 source records of each text arm and counts them with the trainer's own template and mask. No model is involved.

| Source text | Records | Total tokens | Scored tokens | Longest record |
| --- | ---: | ---: | ---: | ---: |
| (a) Aquinas packet | 144 | 40,575 | 7,582 | 674 |
| (b) astronomy | 144 | 40,459 | 7,493 | 678 |
| (b2) plain prose | 144 | 35,905 | 7,262 | 571 |

| Pair | Total (limit 3%) | Scored (limit 3%) | Worst decile cut (limit 5%) |
| --- | ---: | ---: | ---: |
| (a) and (b), the main comparison | 0.3% | 1.2% | 2.4% |
| (a) and (b2) | **13.0%** | **4.4%** | **17.1%** |
| (b) and (b2) | **12.7%** | **3.2%** | **17.9%** |

**(a) and (b) pass every limit. (b2) fails all three limits against both.** Its texts say the same things in fewer tokens, partly because they leave out references such as "(De Civ. Dei xix, 26)." The gap in total tokens is larger because the user turns, which are not scored, repeat the titles and objections, and the prose words these more briefly.

## Decision 1: (b2)'s source text is kept as it is

For the source component only, the differences between (b2) and the other two arms are **printed, not limited.**

- **They are small in the whole arm.** By the planning figures of 4.1, (b2) lacks about 320 of some 460,000 scored tokens (under 0.1%) and about 4,700 of some 1,000,000 total tokens (about 0.5%).
- **Every remedy is worse.** Padding the prose or cutting Aquinas would change a frozen text to fix a difference this size. Repeating some prose records would give (b2) extra practice on some passages.
- **Part of the gap is what the comparison is about.** Names and references are one of the three things that (a) has and (b2) lacks (4.3).

**Everything else in 8.1 stands.** (a) and (b) must still meet every limit on source text. All three arms must meet them on Q&A and connecting records, with no allowance for what happened here (amendment 5, section 3). **Added:** over the whole arm, total and scored tokens of any two text arms may differ by at most 3% of the smaller. The tables above are printed beside every comparison that involves (b2).

## Decision 2: 144 records in all, not 12 for every article

Design 4.6 asks for exactly 12 records per article, cut at sentence ends. **That cannot be done.** II-II q.60 a.6 has only 8 sentences that may be scored, and I-II q.19 a.4 has 11. The 144 are therefore shared out by length, from 7 to 20 per article.

**`source_records.py` and `source_records_v1.json`, as merged with this amendment, are the exact specification.** They settle every tie and every way of counting. What follows is a summary:

1. **Units.** Each article gives one body unit ("On the contrary" and "I answer that," with the title and all objections in the user turn) and one unit for each reply (with the title and its one objection). A paragraph after a reply belongs to that reply. The paragraph on Phinees answers an objection that the packet does not have, so it is its own unit, with only the title. In II-II q.64 a.7 the reply to objection 1 also answers objection 2. Its user turn has objection 1 only, and objection 2 stands in the body records.
2. **Cuts in (a).** Until there are 144 records, the longest scored text in the whole packet is cut at the sentence end nearest its middle. Ties go to the earlier one. Both halves keep the user turn. The longest record has 678 tokens, so nothing had to be cut or merged for the limit of 768.
3. **Sentence ends.** A period, question mark, or exclamation mark, then any closing mark, then white space and a capital letter; or a paragraph break. There is no cut inside parentheses or after an initial, "Dr.," "Mr.," or "St."
4. **Cuts in (b2).** Each cut goes to the matching place in the prose. A program proposes the sentence end at the same share of the same part, with "On the contrary" and the answer as separate parts. In 20 of the 144 records that was not the matching place in the argument, and the right one is named by its first words in `MATCHES`. Where one text has a sentence that the other lacks or joins to another, the cut is the nearest sensible one.
5. **(b).** Each astronomy section has as many records as its packet article. Its last part is scored, as many tokens as the article's, cut at the same shares. The user turn is the title and the passage just before the scored text, starting at the sentence that brings the record's total nearest to its (a) partner's. So (b) may show in a user turn a passage that it scores in another record. In (a) and (b2) that never happens.

Records have the id `<arm>-<section>-src-<001 to 144>`. Record n of every arm has the same place in the training order. They are in `source_records_v1.json`, with their hashes, and are used as they stand.

## The other part that no one writes

The neutral format dose is byte-identical in the three arms, so it cannot fail a limit between them. Its builder must refuse any record over 768 tokens. It is built with the corpora.

## Review record

Neon's review at `51b4c5d6`: READY WITH CHANGES. It rebuilt the file byte for byte, recounted all 432 records, and read all 144 (a) and (b2) pairs, and found no better cut. Two blocking points, both accepted. (1) The program missed one paragraph break in astronomy section 04, after "James I." Fixing it changed only (b), by 29 total tokens and 1 scored token. (2) The written rules alone would not give two builders the same file, so the program and its output are now named as the specification. The smaller points were taken too. Neon found no simple remedy better than Decision 1.
