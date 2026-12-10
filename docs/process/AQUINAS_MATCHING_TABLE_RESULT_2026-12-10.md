# Aquinas matching table (design 8.1): result

Date: 2026-12-10. Version: v0.24.160. **EXPLORATORY; approves no training or test run.** Offline, $0. No model, reader, or writer was used, and no accepted record was changed.

Program: `exploratory/aquinas_concept/matching_table.py`. Full output: `results/2026-12-10 v0.24.160 aquinas-matching-table/report.json`, with the hash of every input file. Counts use the trainer's own template, tokenizer, and mask. "Scored" tokens are the ones the model is trained to produce.

## Result: the limits are not met

Records to train on, after the held-out draw:

| Component | Records | (a) scored | (b) scored | (b2) scored | (a) total | (b) total | (b2) total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Source text | 144 | 7,582 | 7,493 | 7,262 | 40,575 | 40,459 | 35,905 |
| Shared worked block | 896 | 55,571 | 55,571 | 55,571 | 366,123 | 366,123 | 366,123 |
| Q&A | 960 | 63,805 | 61,530 | 53,980 | 95,131 | 94,147 | 86,163 |
| **Sum, without the format dose** | 2,000 | **126,958** | **124,594** | **116,813** | 501,829 | 500,729 | 488,191 |

| Q&A difference, as a share of the smaller | Scored (limit 3%) | Total (limit 3%) | Worst decile cut (limit 5%) |
| --- | ---: | ---: | ---: |
| (a) and (b), the main comparison | **3.7%** | 1.0% | 2.2% |
| (a) and (b2) | **18.2%** | **10.4%** | **12.8%** |
| (b) and (b2) | **14.0%** | **9.3%** | **11.5%** |

Over the whole arm (amendment 6's limit of 3%), (a) and (b) pass: 1.9% scored and 0.2% total. (a) and (b2) fail on scored tokens (8.7%), and so do (b) and (b2) (6.7%). Before the draw the same limits fail, by nearly the same amounts.

**Everything else passes.** The longest record is 678 tokens (limit 768). The worked block has the planned mix, with each letter right 224 times. Near-copies are 3, 5, and 3 pairs, so the draw filled all 96 held-out places in every arm and dropped nothing. No case cap is broken after the draw. With the format dose, every arm has 2,200 records, or 275 steps.

## Why: the citation labels

Every (a) answer names its source ("Aquinas, I-II q.18 a.4"), and every (b) answer does too ("Dolmage, section 6, The Earth"). (b2) has no label, by design 4.3. Over all 1,056 answers:

| Scored tokens | (a) | (b) | (b2) |
| --- | ---: | ---: | ---: |
| Citation labels | 13,970 | 11,418 | 0 |
| Everything else in the answers | 55,180 | 55,200 | 58,332 |

- **Without the labels, (a) and (b) are 0.04% apart.** Their whole gap is that an Aquinas citation takes more tokens than a Dolmage one.
- **The (b2) gap comes from the design.** Design 4.3 takes the labels out of (b2), and design 8.1 asks for equal scored tokens. The two pull against each other once answers are short, since labels are 20% of an (a) answer. In everything else, (b2) is 5.7% *longer* than (a).

## A step that was missed

Amendment 8, section 4, checks each (b) and (b2) batch against the (a) batch of its section, within 3%. Amendment 11 says token matching is unchanged, but its list of steps left this check out, and no one ran it before the text was accepted and read. All 24 batches miss at least one of its two limits. In scored tokens, (b) batches run from 14.4% below their (a) batch (section 09) to 4.9% above (08), and (b2) batches from 9.4% to 18.2% below. This is the planner's mistake.

By amendment 8 the two batches farthest off, (b2) 11 and 07, would now be revised once, and if the limits still failed, work would stop for an amendment. Revising two batches cannot close an 18% gap that the labels cause, so the planner stops here and asks Chris.

## Too little text

**RIVAL EXPLANATION FOR A NULL RESULT, to be printed with any result: too little text.** The arms train on 63,805, 61,530, and 53,980 scored tokens of Q&A. That is 49% to 58% of the 110,000 guessed in amendment 11, and 15% to 18% of the 360,000 in design 4.1. About a fifth of (a)'s and a sixth of (b)'s is citation labels, which teach no doctrine. The shared worked block is now nearly as large as the Q&A.

The pilots test part of this before any sealed case is used: an (a) adapter that has not learned its text fails the acquisition check (design 8.2). Passing that check would not show that the amount of text is enough to change acts.

## The choice for Chris

| Option | For | Against |
| --- | --- | --- |
| **A. Keep all text as it is, and print these gaps beside every comparison** (recommended) | The teaching content of (a) and (b) is already equal. No accepted record changes | It relaxes a limit after the count was seen, which must be disclosed. (a) has 18% more scored tokens than (b2), so a win of (a) over (b2) could come partly from that |
| B. Lengthen (b) until it passes 3% | The main pair would meet the written rule | It would give (b) *more* teaching content than (a), only to make up for shorter citations. It changes accepted records, and they would need new readings |
| C. Leave the labels out of the scoring | (a) and (b) would match almost exactly | It needs a new mask in the trainer, and the model would no longer learn to say whose view it is. (b2) would still be off |

Option A would be written as amendment 12: for Q&A, differences are printed and not limited. This goes further than amendment 6, which relaxed only (b2)'s source text and said that Q&A gets no such allowance. The section check would be printed too. The whole-arm limit would stay for (a) and (b), which meet it. The held-out draw shown here would become final.

## Not in this table

The neutral format dose (200 records) and the practice arms are not built. The format dose is the same bytes in every arm, so it cannot change these differences. Freeze 0 needs them all, and the full table is made again then.

## Fable's opinion (2026-12-10, at Chris's request, after the sections above)

One Claude Fable task, read-only. It recomputed the percentages from the report and agreed with them. The corrections it asked for are made above: the amendment 6 comparison, "both cannot hold," and what the pilots can show.

- **Matching.** Keep the text. But keep a limit for (a) and (b): scored tokens *without the labels* within 3% (they are 0.04% apart). For (b2), print the gap with and without labels, and say that (a) against (b2) cannot separate Aquinas's words from more scored tokens that name him.
- **Amount of text.** Go on to Job B, and fix a rule for extra passes over the Q&A before Freeze 0: two or three passes in every text arm, or at least a second pass as the first remedy if the pilot's learning check fails. Extra passes do not undo Job B. New text would.
- **Surprise check.** Leave the labels out of it, as quotations already are. Otherwise an adapter could pass by learning a dozen repeated labels.
- **Job B.** Build the scorer first, fix the prompts and reply forms before the items are checked, and save surprise for every token. Writing the items need not wait for amendment 12. Claude Sonnet readers are acceptable.

**The planner accepts all of it,** and proposes two passes: about 128,000, 123,000, and 108,000 scored Q&A tokens, close to the 110,000 planned in amendment 11. The second pass repeats the same text and adds no new teaching. It makes 395 steps instead of 275. Nothing is decided until Chris chooses.
