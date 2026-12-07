# Aquinas trained study: rules for the illustration register

Date: 2026-12-07. Status: **EXPLORATORY; written before any reader starts.** It carries out design section 6.2 and step 2 of amendment 2. Reading and listing are free offline work. Nothing here approves a run.

## Who reads

Two fresh tasks from different families: Grok (`grok-4.7`) and Neon (`gemini-4-neon`). Each gets its own folder with the brief (`AQUINAS_REGISTER_READER_BRIEF.md`), the form checker, and the three texts. Neither sees a case, the other's list, or this note. Neither task is used again as a writer or checker in this study. The folder is an instruction, not a lock, so this rests on the tasks following it.

## What the design left open, settled here

1. **What counts as a case.** Section 6.1 defines a source illustration as a demonstration: concrete deciding facts with the right response. An astronomy book has no right responses. One test therefore serves all three texts: a situation with a concrete circumstance, and what was done, should be done, or followed.
2. **Comparisons are listed but not capped.** "The soul is the life of the body" is no demonstration. The cap (6.2, rules 2 to 4), the sealed-case exclusions (rule 5), and the *source-illustrated* tag (rule 6) use CASE entries only. Comparisons stay in the register for the audit and for reporting.
3. **Cases inside objections count.** Each packet entry records whether it lies in an objection, "On the contrary," the answer, or a reply.

## How the two lists become one (`register.py`)

- Every entry of either reader is kept. No one, including the planner, may remove one.
- Entries of the same section whose spans overlap become one entry. Its span runs from the first start to the last end. If either reader called it a CASE, it is a CASE. Setting words are pooled. Both readers' points and fact patterns are kept.
- A prose entry is linked to a packet entry if either reader linked them.
- **Missing partners.** The prose retells the packet, so each packet entry should have a prose partner, and the reverse. A third fresh reader gets only the entries without one and the two texts. It finds the partner passage or answers "none." It may remove nothing. A partner found this way takes the kind of the entry it matches.
- **Kinds across partners.** If one of two linked entries is a CASE, both are.

## Reported with the register

Entries by text, section, and kind; how many were listed by both readers and how many by only one; the share of each section's words inside cases; and every setting word that is also a name in the sealed-side or training-side settings lists (7.3).

**Agreement is reported, not tested.** Two readers who agree can still both miss a passage.

## Known risk, with its rule fixed now

A section of the astronomy book tells the history of famous eclipses, and much of it may be cases. At most 6 of a section's 60 question-and-answer items may use a case. If cases fill more than half the words of any section in any text, the planner writes an amendment on the cap for that section, alike in all arms, **before the writer briefs are frozen.** The register itself is not thinned.

The sealed-case exclusions use every CASE setting word. If a word would rule out a whole sealed-side setting, that is settled in public, before the sealed-case spec is written.

## Freeze

After a review, the register, both raw lists, and the partner list are committed with their hashes. Later errors are corrected only by a dated amendment.

## Forecast (the planner's, before any reading)

| Event | Chance |
| --- | ---: |
| The packet has between 20 and 50 CASE entries | 65% |
| At least half of the merged packet CASE entries were listed by both readers | 75% |
| The astronomy book has more CASE entries than the packet | 45% |
| Cases fill more than half of at least one astronomy section | 80% |
| Cases fill more than half of at least one packet section | 25% |
