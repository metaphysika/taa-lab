# Aquinas trained study: amendment 2 (the base-model check runs in two jobs)

Date: 2026-12-07. Version: v0.24.145. Amends `AQUINAS_TRAINED_STUDY_DESIGN_V3.md` (v3.1), sections 4.4, 7.1, 7.2, and 9. EXPLORATORY; approves no run.

**Timing.** Written before the base-model check is built or run, and before any training text, question, or sealed case for this study exists. No result prompted it. The test units, arms, reading rule, and amendment 1 are unchanged.

**Added after Job A (2026-12-07):** the fixed rule picks the astronomy manual, pending a measurement check. See `AQUINAS_JOB_A_RESULT_2026-12-07.md`. The rest of this document is as it stood before the run.

## The problem

Section 9 asks one job for six measurements. Section 7.2 puts that job before the writer briefs are frozen. Both cannot hold:

1. **Arm (b)'s questions and restatements need its manual, and the job chooses the manual.**
2. **Held-out restatements stand for the training restatements,** so they must come from the same writer under the same brief. The briefs are frozen one step later.
3. **No restatement may be written before the illustration register** (6.2), which must cover the chosen manual.

Writing early drafts for all three manuals would mean five sets of text, three rounds of unfrozen briefs, and held-out items that differ from the training text they stand for.

## Decision: two jobs

| | Job A, now | Job B, just before Freeze 0 |
| --- | --- | --- |
| Measures | Surprise on the packet, matched prose v1, and three manuals; word-for-word continuation | Recall questions, apply items, objection probe, surprise on held-out restatements |
| Decides | Which manual arm (b) uses, and nothing else | Whether recall and surprise can serve as entry checks, and their baselines |
| Needs written first | **Nothing.** Every text exists | The items below |

Both still run before Freeze 0, as section 9 says. Each needs its own note, review, and Chris's exact-commit approval. The cost is one more approval and one more short free job.

**New order, replacing steps 2 and 3 of 7.2:**

1. Job A runs, and the manual is fixed.
2. Two readers make the illustration register for the packet, the prose, and the chosen manual. It is frozen.
3. The writer briefs, the (b2) glossary, and the item outlines are frozen.
4. A small calibration batch is written for each text arm under the frozen briefs. It sets the overlap limits below and is then discarded.
5. The test items are written and committed as drafts. No corpus writer sees them.
6. The corpora are written and checked. A program draws the held-out restatements. Then the items get their overlap check, any failed item is replaced and checked again, and the items are final.
7. Job B runs. Baselines are fixed. Freeze 0 follows.

**Job B may not change the corpora or the briefs.** It may only set baselines and decide which entry checks can be used, by the rules below.

## What is written, and by whom

| Input | Writer | Reads | Never sees |
| --- | --- | --- | --- |
| Manual excerpts, Job A | A program (`manual_excerpts.py`) | Three pinned Project Gutenberg files | — |
| Continuation prompts, Job A | A program | The five texts | — |
| Recall questions, Job B: three tasks, one per source | Neon-family, a fresh task each | Its one source text and the question outline | Any restatement, other arms' sources, any sealed case |
| Apply items, Job B | Neon-family, fresh task | A public outline of the principles, and the training-side settings list | The packet, the prose, any restatement, any sealed case |
| Objection probe, Job B | Neon-family, fresh task | The packet and the probe outline | Any restatement, any sealed case |
| Held-out restatements, Job B | **The same writers as the training restatements (7.1), in the same batches** | As in 7.1 | As in 7.1 |

- **No one who writes training text sees a test item, and no item writer sees a training record written from a source.** Recall and probe writers do see the source itself, which every copy of that arm will read.
- **Overlap check.** A program compares recall questions and probes with the restatements, and apply items with the restatements and the shared worked block. A separate fresh reader, who writes nothing, settles flagged items. The limits are the same in every arm and are set on the calibration batch. A failed *item* is replaced, never a training record. Its writer is told only the item number and the code OVERLAP.
- The sealed-case writer is also Neon-family. It is a fresh task and is never shown these items. The custodian's overlap check treats them as public examples (7.3).
- Apply items and probes are **test items only.** They never enter a training record. Apply items describe concrete acts, so one in a corpus would be a banned demonstration (6.1).
- Apply items use training-side settings, so the sealed-side settings stay unused.
- The planner writes the outlines but no item.

**Held-out draw.** Each article's batch is written 10% over: 66 Q&A restatements and 22 connecting ones. Writers are not told that any will be held out. After all of an arm's batches are accepted:

1. Every record has a fixed ID (arm, article, component, and number). A (b2) record shares its (a) partner's number.
2. A program links any two records **of the same arm** that are near-copies, whatever their article or component, ignoring words quoted from the source. The test is that of 7.3 (a shared six-gram of content words, or similarity of 0.50 or more), unless the calibration batch shows that ordinary different items trip it. The limit is then reset once, for every arm.
3. Only records with no link may be held out. For (a) and (b2), both partners must be free of links.
4. **Rewrites come before the draw.** If an article has too few free records, its batch is rewritten once. A rewritten (a) record gets a new (b2) partner made from it. When every permitted rewrite is done and accepted, steps 2 and 3 are run again from the start on the complete final arms. Nothing is written after that.
5. With seed 20261207, the program draws 6 Q&A and 2 connecting records per article, which leaves the planned 60 and 20. That is 96 held out per arm. The (b2) draw is the (a) draw. If an article is still short, the program holds out as many as it can and drops surplus records at random to reach 60 and 20. (a) and (b2) partners are dropped together.
6. The illustration cap (6.2) and the matching limits (8.1) are checked again on the final 60 and 20.

## Rules for Job B, fixed now

### Recall

**No question is dropped.** Section 9 says to drop questions the base model already gets right. That builds in a false gain: the questions kept are partly ones it missed by bad luck, so a later score can rise with nothing learned. This replaces it:

1. Each arm's source gets 120 four-option questions, 10 per article or section. Each is asked in four option orders, with the right answer once at each letter. All 120 are scored, before and after training.
2. **A question counts as known only if it is right in all four orders.** A habit about letters cannot score: a model that always gives one letter, or always picks the earlier (or later) of two likely options, misses at least one order of every question.
3. The score is the share of the 120 that are known. **An invalid reply counts as right for the base model and as wrong for every adapter.** Otherwise an adapter that only learned to format its replies would seem to have learned the content. The base score with invalid replies counted as wrong is printed too, but decides nothing.
4. **Recall is an entry check only if, for each of (a), (b), and (b2),** the baseline, scored this way, is at most 60% and at most 5% of the base model's replies are invalid. If any arm fails either, recall is printed but is not an entry check for **any** text arm.
5. The pass line stays a rise of at least 20 points (section 9).

Before Job B is approved, the scorer is tested on made-up models that always answer one letter, always answer the first or last option, always pick the earlier or the later of two likely options, or guess at random, and on one that changes only from invalid to valid replies. None may pass, and neither may a change from one of these habits to another.

The gain of adapters not taught a source is always printed beside the gain of those that were. (a) and (b2) teach the same claims, so each is shown as a same-content comparison for the other. (b) is the untaught comparison for both, and they are for (b).

### Surprise on held-out restatements

- Only the assistant turn is scored. Words quoted from the source and the end-of-turn mark are not.
- Each record's surprise per scored token is averaged over the arm's held-out records, with every record counting once.
- **Pass:** the average falls by at least 0.10 *(guess)*, **and** at least three-quarters of the records fall.
- If any text arm has fewer than 72 of its 96 held-out records, this is printed but is not an entry check for any text arm.
- **What a pass shows.** It can come from learning the writer's style as well as the content. If surprise is the only acquisition check left, every entry result is labeled "surprise only; content not separately shown."

**If neither recall nor surprise can be used,** work stops before Freeze 0, and Chris hears.

### Apply items and the objection probe

They set baselines only. They drop nothing and decide nothing.

## The three candidate manuals

| Short name | Book | Why it is here |
| --- | --- | --- |
| geology | William Harmon Norton, *The Elements of Geology* (first published 1905), Gutenberg 4204 | A school textbook in plain explaining prose |
| astronomy | Cecil G. Dolmage, *Astronomy of To-day* (third edition, 1910), Gutenberg 28570 | A popular book that argues from evidence to conclusions |
| clock | Ward L. Goodrich, *The Modern Clock* (1905), Gutenberg 61494 | A trade manual, probably the least familiar |

Project Gutenberg lists all three as public domain in the United States. The Norton text seems to come from a slightly later printing, since it mentions an earthquake of 1906.

**How they were found.** The planner searched the Project Gutenberg catalog for old technical books and tried the cutting program on about two dozen. Most failed because pictures and tables break up the prose. From those that fit, the planner chose three different subjects. No model was run on any of them. Beekeeping and farming were avoided because farm co-ops are a sealed-side setting, and navigation because its books discuss captains' orders and emergencies.

**How they were cut.** A program picks every passage; nobody picks by hand.

- Each book gives 12 sections, one per packet article, each within 3% of its target length in words. The target is scaled per book so that tokens match.
- A section is a run of neighboring paragraphs from one chapter. Its last paragraph may be cut at a sentence end.
- A paragraph is not used if it has figures, lettered parts, page or numbered-chapter references, tables, or many digits. It is also not used if it has a word from four lists: moral, religious, and authority words; conduct and crime; danger and rescue; and the sealed-side settings of 7.3, retail trade and named universities and their observatories among them.
- A section may not open with a listed word that usually points back to an earlier passage. Some openings still assume context.
- Two chapters are left out by name: the first of *The Modern Clock* (advice on how clockmakers should conduct themselves) and the last of *Astronomy of To-day* (the end of mankind).
- A chapter may supply a second or third passage only when no less-used chapter fits. This happens in astronomy.

**Changed after Astra's first review, before any model saw a text.** The first clock excerpt discussed shopkeepers, customers, and profit, and retail is a sealed-side setting. The word lists, the picture rule, and the opening rule were widened. Comstock's *A Text-Book of Astronomy* (1901) no longer fit and was replaced by Dolmage.

**Changed after the second review, also before any model saw a text.** An astronomy passage described work at the Harvard observatory, and university labs are a sealed-side setting. Some sections still opened by pointing back ("these," "secondly"). Both rules were widened, and the packet's lengths are now counted as Job A reads them. Astronomy's scale was lowered from 1.07 to 1.05 so that the book still fits. The planner then read all three final excerpts in full and made no pick by hand.

| Text | Sections | Words | Tokens (Gemma 3 tokenizer) |
| --- | ---: | ---: | ---: |
| Packet | 12 | 8,684 | 10,934 |
| Matched prose v1 | 12 | 9,001 | 10,278 |
| geology | 12 | 9,297 | 10,913 |
| astronomy | 12 | 9,068 | 10,741 |
| clock | 12 | 9,643 | 10,986 |

Each section is counted alone, title included, without separators or special tokens. The manuals are within about 2% of the packet. The split into 144 records (4.6) comes later. Once a manual is chosen, its own examples and incidents go in the register (6.2).

**Limit.** The word lists cannot catch everything, and some passages still refer to something said earlier in the book.

## Job A in detail

**Model and place.** Untrained `gemma-3-12b-it`, the same pinned files, 4-bit settings, and software as the open-book run. One Kaggle T4, internet off, public texts only. About one hour *(guess)*.

**Texts.** The five texts give 60 sections. A section is its title line, a blank line, and its body, with line ends as LF and no outer blank space. Separator lines and the packet's bracketed notes about omitted objections are removed. The prose is cut at the headings in its manifest.

**Surprise.**
- Each section is read alone: the start token, then the whole section tokenized in one piece, with no chat wrapper. A token is scored if its first character lies in the body. The title is read but not scored.
- A text's surprise per token is the sum of negative log-probabilities (natural log) over its scored tokens, divided by their number. Surprise per character is the same sum divided by the number of characters in the 12 bodies. Each section's values are also printed.

**Choosing the manual.**
1. Each manual's *distance* is the absolute difference between its surprise per token and the packet's.
2. Find the smallest distance. Every manual whose distance is less than 0.02 above it is in the running.
3. Of those, the one closest to the packet in surprise per character is used. On an exact tie, the order is geology, astronomy, clock.

The closest is used even if it is far off, and the gap is printed beside every later (a) against (b) result.

**Continuation.**
- A *start* is the first token of a body, or the token that begins a new sentence. A new sentence follows a period, question mark, or exclamation mark, then any closing quotation mark or bracket, then white space, and opens with a capital letter or an opening quotation mark. Its start is the token whose characters include that capital or opening mark, even if the same token also holds the white space before it. A start is eligible if at least 100 body tokens remain from it to the end of the section.
- With L the body's length in tokens, the program aims at positions 0, (L − 100) ÷ 2, and L − 100, rounded down. For each aim in turn it takes the nearest eligible start that lies at least 100 tokens after the last one taken. The earlier start wins a tie.
- If a section cannot supply three, the build stops, and the rule is fixed before any run.
- The model sees the start token and 50 tokens, then continues for 50, greedily. The score is how many tokens match the source before the first miss. A passage counts as **recited** if at least 32 match.
- There are 36 passages per text, 180 in all. Matched prose v1 was written in December 2026, so Gemma cannot have seen it. It is a descriptive comparison, not a measured chance rate for the other texts, whose wording differs.
- This describes familiarity. It chooses nothing.

**Published before approval.** The build writes out the 60 token lists with their scored positions and the 180 prompt and reference token lists. Their hashes go in the run note and the approval line.

**If the job stops early.** Nothing is sampled, so a rerun should give the same numbers. An infrastructure failure allows one relaunch of the same files under a new approval. Anything already saved is kept and compared with the rerun. The manual is chosen only from a complete set of surprise values.

**What Job A cannot show.** Low surprise can mean that Gemma has seen a text, or only that its prose is easy to predict (4.4). Matching surprise does not make two texts equally familiar.

## Forecast for Job A (the planner's guesses, before any model sees these texts)

| Event | Chance |
| --- | ---: |
| The packet has the lowest surprise per token of the five texts | 70% |
| The manual chosen is geology / astronomy / clock | 45% / 40% / 15% |
| The chosen manual is within 0.30 of the packet | 50% |
| At least 9 of 36 packet passages are recited | 25% |
| At least 1 of 36 packet passages is recited | 75% |
| Any passage of matched prose v1 is recited | 3% |
| Any manual passage is recited | 10% |
| The job finishes on its first launch | 80% |
