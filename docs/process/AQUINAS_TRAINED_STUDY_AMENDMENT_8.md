# Aquinas trained study, amendment 8: shorter answers, and more of them where the text is richer

Date: 2026-12-08. Version: v0.24.154. Status: **EXPLORATORY; approves no run.** Chris accepted the smaller amount of training text on 2026-12-08, with records moved from short articles to long ones. It changes design 4.1 and 7.4 (what is read), the batch sizes and the held-out draw in amendment 2, the caps and the astronomy 08 minimum in amendment 4 (section 1), amendment 5 (sections 1, 3, 4, 9, and 10), amendment 7 (section 4), two writer briefs, and one reader's brief. What is not named here stands. No training text that will be used exists yet, and no test item does.

## 1. Why

- **Padding.** Sonnet's first (a) 08 batch, 88 records on an article with about 275 words that may be quoted, was true to its source (5 of 88 failed the early reading), but its reader marked 44 of 88 as padded. A second reader found that the answers needed about 147 of 237 words (Q&A) and 244 of 339 (connecting).
- **The length test.** With lower floors and rules against filler, two fresh writers made 32 records each for sections 08 and 10. Padded: 5 of 32 and 1 of 32. Fidelity failures: 0 and 2. Its rules were written down first, and the figures are in `LAB_NOTEBOOK.md` (2026-12-08).
- **What it did not test.** It asked for 32 records in each section. The batches below have fewer words of source for each record than either test batch had. So the calibration batch now writes its sections in full.

## 2. How many records each section gets

The same in (a), (b), and (b2):

| Section | Q&A written | Connecting written | Q&A trained | Connecting trained |
| --- | ---: | ---: | ---: | ---: |
| 02, 08 | 33 | 11 | 30 | 10 |
| 01, 05, 12 | 55 | 22 | 50 | 20 |
| 03, 04, 06, 07, 09 | 77 | 22 | 70 | 20 |
| 10, 11 | 88 | 33 | 80 | 30 |
| **All 12** | **792** | **264** | **720** | **240** |

- **Totals do not change:** 1,056 written, 96 held out, and 960 trained on, in each arm. So the 2,200 records and the number of steps stay as they were.
- **The sizes** are Neon's. They follow the words of each article that may be quoted, in sets of 11, with no section over 88 Q&A records. In the packet that leaves 4.3 to 6.3 such words for each record (88 records everywhere would leave 2.8 to 8.7). Section 09 is still the tightest once cases are set aside, at 2.5 words.
- **Astronomy** uses the same table. Each of its sections was cut to the length of the packet article with its number.
- **What this moves.** Some articles are now taught more than others. The largest gains are II-II q.104 a.5 (obedience) and II-II q.110 a.3 (lying), from 80 trained records to 110. The largest losses are I-II q.19 a.4 and II-II q.60 a.6, from 80 to 40. (a) and (b2) change alike. This is printed beside every result that is split by unit.

**Numbers.** Q&A records run from 01 and connecting records from 101, as in `a-08-qa-07` and `a-08-cn-101`. Each of the 11 question forms gets one eleventh of a section's Q&A records, in the same order as before.

**One in 11 is held out:** 3, 5, 7, or 8 Q&A and 1, 2, or 3 connecting records in a section. This is `need` in amendment 5, section 4. The floor of 72 of 96 stays.

**Case caps** keep the rule of amendment 4. Where cases hold half of a section or less, one Q&A record in 11 may use one (3, 5, 7, or 8), and no connecting record. Where they hold more, it is the same share of the new batch, rounded down: 56 and 16 for astronomy-04, 53 and 15 for astronomy-06, and 30 and 10 for astronomy-08.

**Connecting records** join at least three other sections (it was five), and none takes more than 40% of them, rounded up (5, 9, or 14). Fewer sections, so that a writer is not pushed into links that do not hold.

**The fidelity sample of the real batches** is still 22 Q&A records and all connecting ones, and more than 5% still rejects a batch. Where there are 11 connecting records, one failure is therefore enough. Where there are 33, one passes and two do not.

## 3. How long answers are

| | Least | Most need | Most allowed |
| --- | ---: | ---: | ---: |
| Q&A | 120 words | 150 to 220 | 320 |
| Connecting | 200 words | 230 to 300 | 400 |

The restatement brief also bans, alike for (a) and (b), saying a point again, summing up at the end, remarks on the text, and lists of what it does not say. Beyond the brief that was tested, it adds three lines, since nearly all the filler left was repetition: end on the last new point; do not give the two claims of a connecting record again side by side; and at the end, check the last two sentences of every answer.

**Sonnet writes near the least length.** The stated range did not change that. So the planning figures of design 4.1 become:

| Component | Scored tokens | It was | User tokens |
| --- | ---: | ---: | ---: |
| Q&A restatements | 119,000 | 250,000 | 31,000 |
| Connecting restatements | 63,000 | 110,000 | 16,000 |

This is about half of what was planned, and Chris accepted it. The text set loses the same share in every arm, so its comparisons stay matched. The shared worked block (about 80,000) becomes a larger part of what is scored. **If the text arms show no effect, too little text is one possible reason, and the report will say so.**

## 4. Tokens are matched section by section

Amendment 5 gave every batch one target for all sections, so a thin section would have had to be padded to the mean. That is replaced:

- **An (a) batch has no target.** It is written and accepted first.
- **Its own means are the targets of the (b) and (b2) batches of the same section:** for Q&A and for connecting, mean scored tokens and mean user tokens, each within 3%. If one is off, its writer is told only which part is TOO LONG or TOO SHORT, with the share, and one sentence more. For (b): "Lengthen only with a reason, a step, or a limit that the source gives, and shorten only by taking out what an answer can spare." For (b2): "Change only the wording: keep the same sentences and the same claims." Two rounds are allowed, as before.
- **On the complete arms** the limits of 8.1 stand. If one fails, only (b) and (b2) batches are ranked, each by its distance from the (a) batch of its section, and the first two are revised once, as before.
- The calibration batch no longer fixes a target. Its report shows how far each (b) and (b2) batch lies from its (a) batch. This decides nothing.

## 5. Padding has a definition

The old note ("goes on after it has run out of things to say") was unsteady between readers. It is taken out of the fidelity brief. In its place, a fresh reader uses `AQUINAS_READER_BRIEF_IDLE.md` and lists the idle sentences of each answer, by four written kinds. **A record is padded if its idle sentences hold more than 20% of its words.**

- **Controls.** Every reader gets all 16 answers of `idle_controls_v1.jsonl`, mixed in and unmarked: 8 cut to what they need, and 8 with three idle sentences added. They are the ones of the length test, made from the discarded (a) 08 batch, and no corpus may hold them. A reader's marks count only if at least 7 of the 8 filled ones, and at most 2 of the 8 cut ones, come out as padded in that reader's hands. If not, a fresh reader gets the same folder, once. If that reader misses too, work stops for an amendment.
- **(a) and (b) are read, mixed together,** by four readers in the full reading, with the records of each arm, section, and component spread evenly. (b2) is not: it follows (a) sentence by sentence, so it is padded where (a) is.
- **Limits.** The controls are all about one article of Aquinas. They do not show how well a reader judges astronomy. And readers may still differ: in the length test all 6 padded records came from one reader's half, and none from the other's, though they caught 4 of 4 and 3 of 4 of their filled controls.

## 6. Calibration starts again

All calibration and test records so far are set aside, and their writers are not used again. Amendment 5, section 9, and amendment 7, section 4, apply with these changes:

| Point | Before | Now |
| --- | --- | --- |
| What is written in each text arm | 08 in full (88), and 26 each of 07 and 09 | 08 and 09 in full (44 and 99), since they are the shortest article and the tightest. That is 143 |
| Fidelity | At most 7 of 140 | At most 7 of 143 |
| Padding | More than 10% of 140, by the old note, in any arm | More than 10% of 143 (15 or more), by section 5, in (a) or (b) |
| CIRCLE | 10 TERM records | The same 10 (3 and 7) |
| Near-copies | Section 08 has 12 free Q&A and 4 free connecting numbers | 08 and 09 each have twice what the draw needs: 6 and 2, and 14 and 4. If a text falls short, the blind reader's 40 pairs come from all its linked pairs |
| Astronomy 08 without cases | 5 Q&A and 2 connecting | 3 and 1, which is what the new cap leaves |
| Tokens | Fixes the targets | Section 4 above. Chris is told if a projected total is more than 10% from section 3 |

**(a) 08 is still written first and alone, and read early.** Once it is accepted, one fresh Neon task reads all 44 for fidelity, and another reads them for idle sentences, with the controls. **If more than 4 fail, or more than 4 are padded, the brief is amended and (a) is repeated once.** A repeat starts with the same two readings, and if either is over 4 again, work stops for an amendment. These lines are stricter than certain failure of the whole arm, so that a bad brief stops early. Otherwise nothing is decided, writers are not told what was found, no record is changed because of it, and other tasks do the full readings later.

**This gives Sonnet a third try at section 08** (the batch of amendment 7, the length test, and this one), under rules that were changed after the first two were read. A pass here shows that this brief works with this writer. It is not evidence that the first rules were met.

Then come (a) 09, (b) 08 and 09, the worked setting, and the (b2) partners last.

## 7. Freeze

`writer_freeze_v3.json` takes the place of `writer_freeze_v2.json`, which is kept. It also binds this amendment, the idle-sentence brief, and the controls. The folders whose bytes change are those of the restatement and plain-words briefs. There are no separate calibration folders any more: calibration uses the real folders of its sections with the six-word limit.

## 8. Forecast (the planner's, before any new record exists)

| Event | Chance |
| --- | ---: |
| (a) 08: at most 4 of 44 fail for fidelity | 80% |
| (a) 08: at most 4 of 44 are padded | 60% |
| Every idle-sentence reader passes the controls at the first try | 65% |
| (a), all 143: at most 7 fail, and at most 14 are padded | 50% |
| (b), all 143: the same | 45% |
| (b2), all 143: at most 7 fail | 35% |
| Near-copy limit stays at six words and 0.50 | 45% |
| At most 2 of 56 worked answers differ from the key or name two options | 80% |
| All checks pass and nothing is amended | 12% |

The forecasts of amendment 7 for the batch that was stopped: form passed (forecast 80%), and 5 of 88 failed the early reading, within its limit of 7 (forecast 50%). The rest were not reached.

## Review record

**Neon's review at `630268e8`: NOT READY; every number reproduced.** Six blocking points, all accepted. The controls were shared out among four readers and pooled, so one reader who marked everything could pass. The sentence splitter broke at "Dr." and "St." A failed control check could hide a fidelity failure in the early reading. One message would have told (b2) writers to add or take out claims. Some functions took malformed input. And the report left out distances under 3%. The small points were taken too. One remedy differs from the first draft and from Neon's: a reader who misses the controls is replaced by a fresh one with the same brief, since the two readers of the length test, who had half of the controls each, together caught 7 of 8 and wrongly marked none with nearly this brief.
