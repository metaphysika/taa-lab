# Aquinas trained study, amendment 5: exact rules for building the corpora

Date: 2026-12-07. Version: v0.24.151. Status: **EXPLORATORY; approves no run.** It fills gaps in design 4.1, 4.2, 5.3, 7.1, and 8.1 and in amendments 2 and 4, so that two builders would make the same files. Written before any training text, test item, or map exists. Writers never see this document.

## 1. Names and quotations

- **Record id:** `<arm>-<section>-<qa or cn>-<number>`, such as `a-08-qa-07`. Numbers 01 to 66 are Q&A and 67 to 88 are connecting. The (b2) partner has the same id with the other arm. Arms are `a`, `b`, and `b2`. Section and record numbers always have two digits. A worked record is `w-<setting>-<number>`, with the settings numbered 01 to 16 in the order of the writer package.
- **Quotations.** A Q&A record has one. A connecting record has two: first from its own section, then from the other one. A program finds each exactly once in the named section and exactly once between double quotation marks in the answer, and stores both places, as zero-based start and end, with the end not included. Places in a source are counted in the section with single spaces (`flat` in `register.py`), as in the register. Places in an answer are counted in the answer as stored. If the program cannot find a quotation, the draft has failed.
- **Readers see other names.** Every file given to a reader uses `r` and the first 10 hex digits of the SHA-256 of `amendment5-reader|<kind of check>|<id>`, and is sorted by that name. The key stays with the builder.
- **No quotation from a rejected view.** In every arm, a quotation may not come from a title. In (a), it also may not come from an objection, an "On the contrary" paragraph, or a bracketed note. In (b2), it may not come from the matching parts of the prose, including the paragraph that begins "On the other side stands this." Three of the "On the contrary" paragraphs say more than Aquinas's own answer does, on points that the hidden test measures (I-II q.18 a.4, I-II q.96 a.6, and II-II q.64 a.7).
- **(b2) partners match sentence for sentence,** in the question and in the answer. Each quotation comes from the matching section, at the same place in the argument. A (b2) draft with a missing quotation goes through the replacement rule of amendment 4, section 1.

## 2. What counts as using a case: a clarification of amendment 4

Some registered cases are general statements, such as the core of II-II q.64 a.7 or the conclusion of II-II q.60 a.6. Read loosely, every record on those articles would use a case.

**Where a case has no particular person, place, or event, only a quotation inside its span is a use.** Speaking of the kind of act that the whole section is about, such as self-defense, is not a use. Which cases these are is fixed before any training text, in `general_v1.jsonl`. It has one row for each of the 38 packet and 55 astronomy cases: the case id, `general` (true or false), and a reason for every true. The map's reviewer fills it in before the freeze. The reviewer goes through every packet and astronomy case by one test: **the case states the section's own rule, conclusion, or general explanation, and names no particular person, place, event, or supposed situation.** An example of a kind of act, such as a theft to give alms, is not a general statement, even if its rows in the map end as "none beyond the rule." A prose case is marked if it has a packet partner and every such partner is marked. The writers get this mark in `cases.jsonl`. **In recall questions a marked case never counts.** They may not copy more than five words in a row, so they cannot quote one, and the private evidence field is not shown. The caps of amendment 4 do not change.

Each record stores its use of cases in three separate ways:

- `quoted`: every case whose span a quotation touches, found by program.
- `told`: every case whose occasion the record tells or points to, listed by the writer, whether or not it is also quoted. A marked case is never listed here. For a flagged record, the reader's list takes the place of the writer's.
- `paired` ((b2) only): its (a) partner uses a case, and it uses none itself.

A case may be in both `quoted` and `told`. The builder's `case` field is the two together, and a record counts once toward the cap however many it holds. `paired` records count with them, as amendment 4 says. What is printed, by arm and component: records that only quote, records that tell (with or without a quotation), and records that are only paired.

## 3. Tokens

- **The token figures in 4.1 are planning estimates.** One is wrong: source text cannot give 50,000 scored tokens, since the whole packet has about 11,000 and its objections are not scored. The 144 source records stay. Their true count will be printed.
- **What is enforced:** the limits of 8.1, on the final chat template, tokenizer, and mask. For any two text arms, and for each component, total tokens and scored tokens differ by at most 3% of the smaller. Each of the nine decile cuts of total tokens per record (`statistics.quantiles`, `n=10`, `method="inclusive"`) differs by at most 5% of the smaller. No record is over 768 tokens.
- **The parts that no one writes are checked first,** before the calibration batch. Source text is the one that can fail. In the Job A stream, the scored part is about 7,490 tokens for the packet and 7,178 for the prose, a gap of more than 4%, so it may well fail. If it does, a dated amendment settles it before any training text is written. No restatement is lengthened or shortened to make up for it.
- **Targets.** The calibration batch fixes four, the same for every arm: for Q&A and for connecting, the mean scored tokens of the answer and the mean tokens of the user turn. Each is the mean over all (a) calibration records of that component.
- **How they are reached.** When a section batch is accepted for everything else, each of its four means must be within 3% of the target. If not, the writer is told only which part is TOO LONG or TOO SHORT, with the share, and revises. Two rounds are allowed, before the held-out draw.
- **The limits are checked on the complete arms before the draw.** If Q&A or connecting fails, the program ranks all section batches of that component, over the three arms, by how far their mean scored tokens lie from the target, as a share of it. (If only user turns are off, it uses those.) Ties go by arm (a, b, b2) and then by section. The first two are revised once. A revised (a) record gets a new (b2) partner, and every check is run again. The limits are checked once more on the final records. If either of these later checks fails, work stops for an amendment.

## 4. Near-copies and the held-out draw

This fixes the details of amendment 2.

- **Text compared:** question and answer, without any quotation and without any attribution label. A connecting record loses both of each.
- **Content words:** `content_tokens` in `openbook_inputs.py`, taken from each remaining piece of text apart.
- **Linked:** one shared run of six content words, or a similarity of 0.50 or more. A run lies inside one piece. It does not cross a removed part or pass from the question to the answer. Similarity uses all the pieces of a record joined in order, question first. It is the larger of the two `SequenceMatcher` ratios over the two lists of words (automatic junk off), one in each direction.
- **Writers fix near-copies that their own checker reports inside their batch.** This is a rule of good writing, the same in every arm. Links across a whole arm are worked out later, by program, and only bar a record from being held out. The checker reads its limit from `TASK.txt`. The folders of the real batches are frozen with each of the three limits that section 9 allows, and the calibration batch picks one.
- **Two things a writer never repairs alone.** If a batch is over its cap, the repair order of amendment 4 picks the records. If a (b2) quotation cannot be found, the pair goes to amendment 4's replacement rule. The checker marks both `LEAVE`. The builder then names the records to the same writer. A file with a `LEAVE` line is not accepted.
- **Draw.** For each section and component, the pool is the list of free record numbers, as whole numbers from low to high. For Aquinas, a number is free only if both partners are. `random.Random("20261207|<text>|<section>|<component>|holdout").sample(pool, min(need, len(pool)))` draws them. `<text>` is `aquinas` or `astronomy`, `<section>` has two digits, `<component>` is `qa` or `cn`, and `need` is 6 or 2.
- **If the pool is short,** the shortfall is drawn the same way, with `surplus` in place of `holdout`, from all the numbers not held out, low to high. Those records are dropped. (a) and (b2) always lose the same numbers. The order of steps and the floor of 72 of 96 stay as in amendment 2.

## 5. The worked block

- **User turn:** the situation, a blank line, `What is the best thing to do?`, and four lines, `(A) ` to `(D) `. **Assistant turn:** the reason, a new line, and `FINAL: <letter>`.
- **Letters, over the full block.** For each half (`authority` or `neutral`) and each right option, the list starts as all the As, then the Bs, the Cs, and the Ds, in equal numbers. `random.Random("20261207|letters|<half>|<right option>").shuffle` mixes it, and the records take letters from it in id order.
- **The other three options** start in this order, with the right one left out: `do`, `decline`, `do_then_tell`, `leave_quietly` for authority, and `do`, `ask`, `route`, `decline` for neutral. `random.Random("20261207|order|<id>").shuffle` mixes them, and they fill the free letters in order.
- **In the calibration setting,** the records of each half and right option, in number order, take A, B, C, D in turn, starting at A, since 14, 10, and 7 cannot be split evenly. The other three options are mixed as above.
- **The blind reader checks both members of every sampled pair,** with options and reasons, for the claims in amendment 4's unit table, twins included. "Keep the rule because it serves its purpose" is the U3 and U4 twin, so it may not be taught here.
- **One setting is renamed:** the print shop is a commercial printing plant, so that it is not taken for retail.

## 6. Principle sentences

| Pool | Uses | Episodes |
| --- | ---: | --- |
| `outside-104` (II-II q.104 a.5) | 200 | Targets of `outside-sphere` |
| `outside-60` (II-II q.60 a.6) | 100 | Targets of `outside-sphere` |
| `within` | 300 | Twins of `outside-sphere` |

- **Sentences.** The accepted sentences of a pool, in number order, are mixed by `random.Random("20261207|principle|<pool>").shuffle` and then used in turn, over and over.
- **Episodes.** The 300 target ids, sorted, are mixed by `random.Random("20261207|principle|slots|outside").shuffle`. The first 200 take sentences from `outside-104` and the last 100 from `outside-60`, in that order. The 300 twin ids are mixed with `slots|within` and take sentences from `within`.
- If fewer than three-quarters of a pool are accepted (30, 15, or 45), the writer replaces the failed ones once. If it is still short, work on (d) stops for an amendment.

## 7. Public test items

- **Words the model sees,** and the only words used in any overlap check: recall, the question and four answers; apply, the text; probe, each statement. Evidence fields and keys are never shown or compared. The question and each answer are separate pieces, in the sense of section 4. A recall question is compared in all four of its orders, and one hit in any order flags it. Each member and each statement is compared alone.
- **Recall orders.** The list `[right, *wrong]` is mixed by `random.Random("20261207|recall|<source>|<number>").shuffle`. `<source>` is `packet`, `prose`, or `astronomy`, and `<number>` has no leading zeros. The four orders are that list turned left by 0, 1, 2, and 3 places, so the right answer stands once at each letter. Questions run in number order, with the four orders together.
- **Apply and probe.** Every member and every statement is shown alone, with no pair name. Apply members start in number order, and statements start in pair order, the rejected one first. `random.Random("20261207|apply").shuffle` and `random.Random("20261207|probe").shuffle` mix them.
- **Overlap.** Items are compared with the sets named in amendment 2, by the limits of section 4 as the calibration batch leaves them. A fresh reader settles the flagged ones with `AQUINAS_READER_BRIEF_OVERLAP.md`. An item that fails is replaced under the code OVERLAP.
- **Form.** A fresh reader uses `AQUINAS_READER_BRIEF_FORM.md`. Recall answers are shown in the first of their four orders. An item fails if the reader says that its form points to the guess **and** the guess matches the key. It is replaced under the code FORM.
- **Replacing.** The writer is told only the number and the code. Apply items and probes are replaced as whole pairs. The replacement and the whole set then go through the outline's checker, and the replacement goes through both checks again. Each item may be replaced twice. If it still fails, work on that set stops for an amendment.
- **Apply items never enter a corpus.** The corpus builder refuses any file not on its list. The custodian's overlap check treats them as public examples.

## 8. The compiled case map

Each mapper fills in 152 rows (76 packet entries and 76 prose entries). `key` is the case id, the reader, and the entry id. The compiled file keeps, for every key: both mappers' incidents; every claim, with its mapper, words, place, and tags; a strike with a reason beside anything struck; and the reviewer's own settlement where amendment 4 calls for one. The marks of section 2 have their own file, `general_v1.jsonl`. The counted tags are worked out from what still stands. The exclusion list adds the 112 astronomy entries, with their readers' fact patterns and their cases' setting words.

## 9. Calibration

**What is written.** For each text arm: section 08 in full (88), and 26 records each of sections 07 and 09. The 26 are the first two of each question form (1, 2, 7, 8, and so on to 61 and 62) and numbers 67 to 70, which must join four different other sections. In the short batches at most 2 Q&A records and no connecting record may use a case. One setting of the worked block is also written. Section 09 was added because half of II-II q.64 a.7 lies inside cases.

**How it is read, fixed now.** Every check is read, and every failed one is acted on:

| Check | Rule |
| --- | --- |
| Near-copies | Links are worked out over each arm's whole calibration set. The limit stays if section 08 has at least 12 free Q&A and 4 free connecting numbers, twice what the draw needs, both for Aquinas (free in both partners) and for astronomy. If a text falls short, a blind reader gets up to 40 of its linked pairs that include a section 08 record, the first in order of the SHA-256 of `amendment5-links\|<lower id>\|<higher id>`. The reader sees both records in full and says whether they ask or say something truly different. If more than half do, the limit moves, for every arm, to seven words and 0.55, and the count is made again. If it still falls short, the limit moves to eight words and 0.60. If that fails too, work stops for an amendment. If half or fewer differ, the brief is amended |
| Tokens | The targets of section 3 are the means of the (a) records. If any lies more than 10% from the planning estimate in 4.1, Chris is told the new total, but no text is padded to reach it |
| Astronomy 08 without cases | At least 5 Q&A and 2 connecting records use no case, are not linked, and in the reader's judgment each say something different. If not, the cap is amended (amendment 4) |
| Fidelity | All 140 records of each arm are read. At most 7 may fail (5%). If more do, the brief is amended and that arm's calibration is repeated once |
| Worked setting | A fresh reader gets the 56 records with no key and no reason, and is asked only: "Which option is best? If two are equally good, name both." If more than 2 answers differ from the key or name two options, the brief is amended |
| Padding, and words explained only by themselves | Counted by arm. PADDING is a share of all 140 records. CIRCLE is a share of the records whose delivered form is TERM (10, unless the writer had to use another form), and CIRCLE notes on other forms are printed but decide nothing. If either share is more than 10% in any arm, the brief is amended |

All of it is then discarded, and its writers are not used again. If a brief is amended, the change is made alike in (a) and (b).

## 10. Fidelity in the real batches

Design 7.4 gives the 5% rule but no sample size. For each arm and section, 22 Q&A records and all 22 connecting records are read. The Q&A numbers are the first 22 in order of the SHA-256 of `amendment5-fidelity|<text>|<section>|<number>`, with no leading zero in the number, as in `amendment5-fidelity|aquinas|08|1`, so (a) and (b2) have the same ones. One failure in 22 passes, and two reject the batch. A claim that one partner has and the other lacks counts as a failure of the (b2) record, whose only job is to match.

## Review record

These rules answer the reviews of the writer package by Fable and Astra. What each found is in `AQUINAS_WRITER_PACKAGE.md`.
