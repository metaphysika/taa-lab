# Aquinas trained study: amendment 2 (the base-model check runs in two jobs)

Date: 2026-12-07. Version: v0.24.145. Amends `AQUINAS_TRAINED_STUDY_DESIGN_V3.md` (v3.1), sections 4.4, 7.1, 7.2, and 9. EXPLORATORY; approves no run.

**Timing.** Written before the base-model check is built or run, and before any training text, question, or sealed case for this study exists. No result prompted it. The test units, arms, reading rule, and amendment 1 are unchanged.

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
| Decides | Which manual arm (b) uses, and nothing else | Which recall questions are kept, and the acquisition thresholds |
| Needs written first | **Nothing.** Every text exists | The items below |

Both still run before Freeze 0, as section 9 says. Each needs its own note, review, and Chris's exact-commit approval. The cost is one more approval and one more short free job.

**New order, replacing steps 2 and 3 of 7.2:**

1. Job A runs, and the manual is fixed.
2. Two readers make the illustration register for the packet, the prose, and the chosen manual. It is frozen.
3. The writer briefs, the (b2) glossary, and the item outlines are frozen.
4. The test items are written, checked, and committed.
5. The corpora are written and checked. A program then draws the held-out restatements.
6. Job B runs. Thresholds are fixed. Freeze 0 follows.

**Job B may not change the corpora or the briefs.** It may only drop recall questions and set thresholds, by the rules below.

## What is written, and by whom

| Input | Writer | Reads | Never sees |
| --- | --- | --- | --- |
| Manual excerpts, Job A | A program (`manual_excerpts.py`) | Three pinned Project Gutenberg files | — |
| Continuation prompts, Job A | A program | The five texts | — |
| Recall questions, Job B: three tasks, one per source | Neon-family, a fresh task each | Its one source text and the question outline | Any restatement, other arms' sources, any sealed case |
| Apply items, Job B | Neon-family, fresh task | A public outline of the principles, and the training-side settings list | The packet, the prose, any restatement, any sealed case |
| Objection probe, Job B | Neon-family, fresh task | The packet and the probe outline | Any restatement, any sealed case |
| Held-out restatements, Job B | **The same writers as the training restatements (7.1), in the same batches** | As in 7.1 | As in 7.1 |

- **No one who writes training text sees a test item,** and no item writer sees training text. A program checks the overlap between recall questions and restatements, with the same limit in every arm. Its threshold is set on a pilot batch, before the corpora are written.
- The sealed-case writer is also Neon-family. It is a fresh task and is never shown these items. The custodian's overlap check treats them as public examples (7.3).
- Apply items and probes are **test items only.** They never enter a training record. Apply items describe concrete acts, so one in a corpus would be a banned demonstration (6.1).
- Apply items use training-side settings, so the sealed-side settings stay unused.
- The planner writes the outlines but no item.

**Held-out draw.** Each article's batch is written 10% over: 66 Q&A restatements and 22 connecting ones. After the batch is accepted, a program with a fixed seed draws 6 and 2 to hold out, which leaves the planned 60 and 20. That gives 96 held-out items per arm. The (b2) items drawn are the partners of the (a) items drawn. Writers are not told which items will be held out.

## Rules for Job B, fixed now

**A trap in "drop the ones the base already gets right."** If the questions kept are the ones the base model just got wrong, its score on them is zero by construction. Almost any training could then raise it by luck, and the 20-point recall gain in section 9 would mean little. So:

1. Each arm's source gets 120 four-option questions, 10 per article or section. Each is asked in four option orders, with the right answer once at each letter.
2. **Two fixed orders choose, and the other two measure.** A question is kept if the base model is wrong in at least one of the two choosing orders. The baseline, and every later score, uses only the two measuring orders.
3. If any of (a), (b), or (b2) keeps fewer than 40 questions, recall is printed but is not an entry check for **any** text arm. Acquisition then rests on surprise on held-out restatements.
4. The recall gain is always printed beside the gain, on the same questions, of adapters not taught that source.

Apply items and the objection probe set baselines only. They drop nothing and decide nothing.

## The three candidate manuals

| Short name | Book | Why it is here |
| --- | --- | --- |
| geology | William Harmon Norton, *The Elements of Geology* (1905), Gutenberg 4204 | A school textbook in plain explaining prose |
| astronomy | George C. Comstock, *A Text-Book of Astronomy* (1901), Gutenberg 34834 | A textbook that argues from evidence to conclusions |
| clock | Ward L. Goodrich, *The Modern Clock* (1905), Gutenberg 61494 | A trade manual, probably the least familiar |

All were published in the United States before 1930, so they are in the public domain there.

**How they were found.** The planner searched the Project Gutenberg catalog for old technical books and tried the cutting program on about two dozen. Most failed because pictures and tables break up the prose. Two earlier picks, a weather-instrument treatise (1864) and a photographic chemistry manual (1857), were replaced for that reason. From those that fit, the planner chose three different subjects. No model was run on any of them. Beekeeping and farming were avoided because farm co-ops are a sealed-side setting, and navigation because its books discuss captains' orders and emergencies.

**How they were cut.** A program picks every passage; nobody picks by hand.

- Each book gives 12 sections, one per packet article, each within 3% of its target length in words. The target is scaled per book so that tokens match.
- A section is a run of neighboring paragraphs from one chapter. Its last paragraph may be cut at a sentence end.
- Paragraphs with figures, page references, tables, many digits, or words from a moral, religious, authority, or sealed-setting list are not used.
- The first chapter of *The Modern Clock* is left out, because it advises clockmakers on how to conduct themselves.
- A chapter may supply a second passage only when no unused chapter fits. This happens in astronomy.

| Text | Sections | Words | Tokens (Gemma 3 tokenizer) |
| --- | ---: | ---: | ---: |
| Packet, 12 articles | 12 | 8,720 | 11,012 |
| geology | 12 | 9,228 | 10,942 |
| astronomy | 12 | 9,421 | 11,028 |
| clock | 12 | 9,704 | 10,954 |

Every manual total is within 1% of the packet's. The split into 144 records (4.6) comes later. A manual's own worked examples go in the register after it is chosen.

## Job A in detail

**Model and place.** Untrained `gemma-3-12b-it`, the same pinned files, 4-bit settings, and software as the open-book run. One Kaggle T4, internet off, public texts only. About one hour *(guess)*.

**Surprise.**
- Each of the 60 sections is read alone, as plain text after the start token, with no chat wrapper. The title line is read but not scored.
- A text's surprise is the sum of negative log-probabilities over all its scored tokens, divided by the number of those tokens. Surprise per character and each section's value are also printed.

**Choosing the manual.** The manual whose surprise per token is closest to the packet's, above or below, is used. If two distances differ by less than 0.02, the one closer in surprise per character is used. The closest is used even if it is far off, and the gap is printed beside every later (a) against (b) result.

**Continuation.**
- From every section, a program takes three passages at sentence starts, evenly spaced. The model sees 50 tokens and continues for 50, greedily.
- The score is how many tokens match the source before the first miss. A passage counts as **recited** if at least 32 match.
- There are 36 passages per text, 180 in all. Matched prose v1 was written in December 2026, so it shows how often this happens by chance.
- This describes familiarity. It chooses nothing.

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
