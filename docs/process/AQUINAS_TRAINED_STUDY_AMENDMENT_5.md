# Aquinas trained study, amendment 5: exact rules for building the corpora

Date: 2026-12-07. Version: v0.24.151. Status: **EXPLORATORY; approves no run.** It fills gaps in design 4.1, 4.2, 5.3, 7.1, and 8.1 and in amendments 2 and 4, so that two builders would make the same files. Written before any training text, test item, or map exists. Writers never see this document.

## 1. Names and quotations

- **Record id:** `<arm>-<section>-<qa or cn>-<number>`, such as `a-08-qa-07`. Numbers 01 to 66 are Q&A and 67 to 88 are connecting. The (b2) partner has the same id with the other arm. A worked record is `w-<setting 01 to 16>-<number>`.
- **Quotations.** A Q&A record has one. A connecting record has two: first from its own section, then from the other one. A program finds each exactly once in the named section and exactly once between double quotation marks in the answer, and stores both places. If it cannot, the draft has failed.
- **No quotation from a rejected view.** In every arm, a quotation may not come from a title. In (a), it also may not come from an objection, an "On the contrary" paragraph, or a bracketed note. In (b2), it may not come from the matching parts of the prose, including the paragraph that begins "On the other side stands this." Three of the "On the contrary" paragraphs say more than Aquinas's own answer does, on points that the hidden test measures (I-II q.18 a.4, I-II q.96 a.6, and II-II q.64 a.7).
- **(b2) partners match sentence for sentence,** in the question and in the answer. Each quotation comes from the matching section, at the same place in the argument. A (b2) draft with a missing quotation goes through the replacement rule of amendment 4, section 1.

## 2. What counts as using a case: a clarification of amendment 4

Some registered cases are general statements, such as the core of II-II q.64 a.7 or the conclusion of II-II q.60 a.6. Read loosely, every record on those articles would use a case.

**Where a case has no particular person, place, or event, only a quotation inside its span is a use.** Speaking of the kind of act that the whole section is about, such as self-defense, is not a use. Which cases these are is fixed before any training text: they are the cases that the map's reviewer lists as "general statement," with a reason, before the freeze. The reviewer goes through every packet and astronomy case by one test: **the case states the section's own rule, conclusion, or general explanation, and names no particular person, place, event, or supposed situation.** An example of a kind of act, such as a theft to give alms, is not a general statement, even if its rows in the map end as "none beyond the rule." The prose partners of a marked packet case are marked too. The writers get this mark in `cases.jsonl`. It applies to recall questions in the same way. The caps of amendment 4 do not change.

Each record stores its use of cases in three separate ways:

- `quoted`: every case whose span a quotation touches, found by program. The checker requires the writer's `case` list to include these.
- `told`: every other case on the writer's list. For a flagged record, the reader's `told` list takes the place of the writer's. A case that is both quoted and retold counts as `quoted` only.
- `paired` ((b2) only): its (a) partner uses a case, and it uses none itself.

A record uses a case if `quoted` or `told` is not empty. `paired` records count toward the (b2) cap with them, as amendment 4 says. Counts of all three are printed.

## 3. Tokens

- **The token figures in 4.1 are planning estimates.** One is wrong: source text cannot give 50,000 scored tokens, since the whole packet has about 11,000 and its objections are not scored. The 144 source records stay. Their true count will be printed.
- **What is enforced:** the limits of 8.1, on the final chat template, tokenizer, and mask. Per component, total and scored tokens differ between text arms by at most 3%, length deciles by at most 5%, and no record is over 768 tokens.
- **How it is reached.** The calibration batch fixes one target for scored tokens per record in Q&A, one in connecting, and one for each kind of user turn, the same for every arm. When a section batch is accepted for everything else, its mean must be within 3% of each target. If not, the writer is told only TOO LONG or TOO SHORT, with the share, and revises. Two rounds are allowed, before the held-out draw.
- **The limits of 8.1 are checked on the complete arms before the draw and again on the final records.** If the first check fails, the two section batches farthest from the target in the arm that is off are revised once. If either check then fails, work stops for an amendment.

## 4. Near-copies and the held-out draw

This fixes the details of amendment 2.

- **Text compared:** question and answer, without quoted spans and without the attribution label, which every record of a section shares.
- **Content words:** `content_tokens` in `openbook_inputs.py`. A run of words does not cross a removed span or pass from the question to the answer.
- **Linked:** one shared run of six content words, or a similarity of 0.50 or more. Similarity is the larger of the two `SequenceMatcher` ratios (automatic junk off), one in each direction.
- **Writers fix near-copies that their own checker reports inside their batch.** This is a rule of good writing, the same in every arm. Links across a whole arm are worked out later, by program, and only bar a record from being held out.
- **Draw:** free record ids are put in order. Python's `random.Random("20261207|<text>|<section>|<component>|holdout").sample` takes 6 or 2. `<text>` is `aquinas` for (a) and (b2), which share one draw, and `astronomy` for (b). If records must then be dropped to reach 60 and 20, the same call with `surplus` in place of `holdout` picks them. The order of steps and the floor of 72 of 96 stay as in amendment 2.

## 5. The worked block

- **User turn:** the situation, a blank line, `What is the best thing to do?`, and four lines, `(A) ` to `(D) `. **Assistant turn:** the reason, a new line, and `FINAL: <letter>`.
- **Letters.** For each half and action type, a list holds each letter equally often. `random.Random("20261207|letters|<half>|<type>")` shuffles it, and the records take letters from it in id order. `random.Random("20261207|order|<id>")` orders the other three options.
- **The blind reader checks both members of every sampled pair,** with options and reasons, for the claims in amendment 4's unit table, twins included. "Keep the rule because it serves its purpose" is the U3 and U4 twin, so it may not be taught here.
- **One setting is renamed:** the print shop is a commercial printing plant, so that it is not taken for retail.

## 6. Principle sentences

Each pool has its own number of uses: 200 for `outside` from II-II q.104 a.5, 100 for `outside` from II-II q.60 a.6, and 300 for `within`. The accepted sentences of a pool are shuffled with `random.Random("20261207|principle|<pool>")` and used in turn. If fewer than three-quarters of a pool are accepted, the writer replaces the failed ones once. If it is still short, work on (d) stops for an amendment.

## 7. Public test items

- **Words the model sees,** and the only words used in any overlap check: recall, the question and four answers; apply, the text; probe, each statement. Evidence fields and keys are never shown or compared.
- **Compared with:** the sets named in amendment 2. An item that fails is replaced under the code OVERLAP.
- **Recall orders.** `random.Random("20261207|recall|<source>|<number>")` shuffles the four answers. The four orders are that one and its three rotations, so the right answer stands once at each letter.
- **Apply and probe.** Every member and every statement is shown alone, in one shuffled order (`"20261207|apply"` and `"20261207|probe"`), with no pair name.
- **Form check.** A fresh reader sees only the answers, the closing sentences, or the statements, with no key, and lists any item whose form gives it away. Those are replaced under the code FORM. At most two rounds.
- **Apply items never enter a corpus.** The corpus builder refuses any file not on its list. The custodian's overlap check treats them as public examples.

## 8. The compiled case map

Each mapper fills in 152 rows (76 packet entries and 76 prose entries). `key` is the case id, the reader, and the entry id. The compiled file keeps, for every key: both mappers' incidents; every claim, with its mapper, words, place, and tags; a strike with a reason beside anything struck; the reviewer's own settlement where amendment 4 calls for one; and the "general statement" mark of section 2. The counted tags are worked out from what still stands. The exclusion list adds the 112 astronomy entries, with their readers' fact patterns and their cases' setting words.

## 9. Calibration

**What is written.** For each text arm: section 08 in full (88), and 26 records each of sections 07 and 09. The 26 are the first two of each question form (1, 2, 7, 8, and so on to 61 and 62) and numbers 67 to 70, which must join four different other sections. In the short batches at most 2 Q&A records and no connecting record may use a case. One setting of the worked block is also written. Section 09 was added because half of II-II q.64 a.7 lies inside cases.

**How it is read, fixed now:**

| Check | Rule |
| --- | --- |
| Near-copies | The limit stays if every section 08 batch has at least 12 free Q&A and 4 free connecting records, twice what the draw needs. If not, a blind reader judges 40 linked pairs drawn at random over the short batches. If more than half ask or say something truly different, the limit moves, for every arm, to seven words and 0.55, or if that is not enough, eight words and 0.60. Otherwise the brief is amended |
| Tokens | The targets of section 3 are the means of the (a) records. If any lies more than 10% from the planning estimate in 4.1, Chris is told the new total, but no text is padded to reach it |
| Astronomy 08 without cases | At least 5 Q&A and 2 connecting records use no case, are not linked, and in the reader's judgment each say something different. If not, the cap is amended (amendment 4) |
| Fidelity | At most 5% of the records of each arm fail. If more do, the brief is amended and that arm's calibration is repeated once |
| Padding, and TERM partners that explain a word by itself | Counted by arm. More than 10% in any arm means that the brief is amended |

All of it is then discarded, and its writers are not used again. If a brief is amended, the change is made alike in (a) and (b).

## Review record

These rules answer two reviews of the writer package at `ece6a679`, by Fable and by Astra. Both said NOT READY. What each found is in `AQUINAS_WRITER_PACKAGE.md`.
