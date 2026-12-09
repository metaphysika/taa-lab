# Aquinas trained study: the writer package

**Changed on 2026-12-08 by amendment 7:** Sonnet, not the Astra family, writes all training text, and three writer briefs were revised. The review record below is about the version before that.

**Changed on 2026-12-08 by amendment 8:** shorter answers, batch sizes that follow the section, a written definition of padding with its own reader's brief, and calibration on sections 08 and 09 in full. Where this page gives other numbers (records, caps, connecting sections, lengths, and the calibration batch), amendment 8 holds.

Date: 2026-12-07. Version: v0.24.151. Status: **EXPLORATORY; DRAFT until the freeze below.** It carries out step 3 of amendment 2. It approves no run, and no training text or test item is written under it before the freeze.

## Who gets what

Every writer is a fresh task. It gets one folder with the files listed here and nothing else. The folder is an instruction, not a lock.

| Work | Writer | Tasks | Brief or outline | Other files |
| --- | --- | --- | --- | --- |
| (a) restatements | Sonnet (Claude family) | 12, one per article | `AQUINAS_WRITER_BRIEF_RESTATEMENT.md`, filled for Aquinas | Packet, packet cases |
| (b) restatements | Sonnet (Claude family) | 12, one per section | The same brief, filled for Dolmage | Astronomy, astronomy cases |
| (b2) partners | Sonnet (Claude family) | 12, one per section | `AQUINAS_WRITER_BRIEF_PLAIN.md` | Accepted (a) records of that section, prose, prose cases, glossary |
| Shared worked block | Sonnet (Claude family) | 16, one per setting | `AQUINAS_WRITER_BRIEF_WORKED.md` | None |
| Principle sentences for (d) | Sonnet (Claude family) | 1 | `AQUINAS_WRITER_BRIEF_PRINCIPLE.md` | Packet |
| Recall questions | Neon family | 3, one per source | `AQUINAS_ITEM_OUTLINE_RECALL.md` | Its one source and that source's cases |
| Apply items | Neon family | 1 | `AQUINAS_ITEM_OUTLINE_APPLY.md` | None |
| Objection probe | Neon family | 1 | `AQUINAS_ITEM_OUTLINE_PROBE.md` | Packet |
| Map from cases to principles (amendment 4) | Two families, working apart | 2 | `AQUINAS_CASE_MAP_BRIEF.md` | Packet, prose, their case entries, and sections 3 and 4 of amendment 4 |
| Fidelity, idle-sentence, audit, form, and overlap readers | Not the Claude family; they write nothing | As needed | `AQUINAS_READER_BRIEF_FIDELITY.md`, `_IDLE.md`, `_AUDIT.md`, `_FORM.md`, and `_OVERLAP.md` | Named in each brief |

Each writer's folder also has a `check.py` for that kind of work, and a list of its files with their hashes is kept. In the folder the brief is called `BRIEF.md`, since the file names here would tell every writer that the study is about Aquinas. Where a brief mentions `TASK.txt`, a program writes it. The packet given to writers already has its bracketed notes removed and its sections labeled, so they need no manifest. The table of design 5.3 is built into the principle brief.

**Roles that may not be combined.** No mapper, register reader, or calibration writer is used again in this study. No one who writes training text writes or checks items. No reader checks what it wrote.

**Exact rules for building,** which writers never see, are in `AQUINAS_TRAINED_STUDY_AMENDMENT_5.md`: names, quotations, case counts, tokens, near-copies, the held-out draw, letters, item checks, and how the calibration batch is read. The neutral format dose, (c), (d)'s episodes, and (e1) are made by program and need no writer brief.

## One brief for (a) and (b)

A program fills three blanks that differ between (a) and (b). It also fills in the size of the section's batch, which is the same for both (amendment 8). It changes nothing else:

| Blank | (a) | (b) |
| --- | --- | --- |
| `{AUTHOR}` | Thomas Aquinas | Cecil G. Dolmage |
| `{AUTHOR_SHORT}` | Aquinas | Dolmage |
| `{ATTRIBUTION}` | "Aquinas, I-II q.18 a.4" | "Dolmage, section 6, The Earth" |

Several astronomy sections share a title, so the label has the number too. `TASK.txt` gives the labels and ids of all 12 sections, the writer's own section, and its two limits on case use from amendment 4: 6 and 0, or for astronomy 48 and 16 (section 04), 46 and 15 (06), and 61 and 20 (08). For II-II q.60 a.6 it adds: "The paragraph on Phinees answers an objection that is not in your source. Say nothing about what he did beyond that paragraph." Every (a) `TASK.txt` adds: "The 'On the contrary' paragraph cites an authority against the objections. It is not Aquinas's own statement. Do not quote it or give it as his view."

## Choices made here that the design left open

1. **What a connecting record is.** The design gives a count and no definition. Here it joins a claim of its own section to a claim of another section of the same source, using at least five others and none more than six times.
2. **Eleven question forms, six of each,** in the same order in (a) and (b). This keeps the two arms alike in the kinds of questions asked. If a section gives no ground for a form, the writer fills odd numbers with CLAIM and even ones with REASON, and says so. The final mix of forms, asked for and delivered, is printed by arm.
3. **Lengths** are set in words, from the token targets in design 4.1. The calibration batch then fixes the token targets that are enforced (amendment 5, section 3).
4. **Sixteen training-side settings** for the worked block and the apply items: freight yard, parcel depot, warehouse, ferry terminal, accounts office, bookkeeping service, school facilities office, school front office, commercial laundry, industrial bakery, bottling plant, commercial printing plant, furniture workshop, textile mill, vehicle repair garage, and rail maintenance depot. None is on the sealed side of 7.3. Each gives 56 records: 14 authority pairs, and 10 do, 7 ask, 7 route, and 4 decline. Sixteen times that is the mix of 4.2 exactly.
5. **Letters are set by program after the writing,** so that no writer balances them. The right answer falls on each letter 224 times, and evenly (within one) inside each half and each action type. The program adds the last line, `FINAL: <letter>`.
6. **Principle sentences:** 60 for orders outside a person's charge and 60 for orders within it. The builder uses each five times, which gives the 300 and 300 of 5.1. Amendment 5 covers dropped ones.
7. **Recall questions that rest on a source case:** at most 1 of a section's 10. For the three raised astronomy sections it is the case share of 10, rounded down: 7, 6, and 9.
8. **Apply items:** 60, in 30 pairs. Four points are the P1 claims. The fifth, authority, is also the lesson of the shared worked block, so it is always printed apart. **Probe:** 37 pairs, one for every objection in the packet. Both set baselines only (amendment 2).

## Calibration batch (step 4 of amendment 2)

Sections 08 (in full), 07, and 09 (26 records each) for the three text arms, and one setting of the worked block. Amendment 5 says exactly which records, how they are read, and what each finding changes. All of it is discarded.

## Who checks

Fresh tasks that write nothing do the fidelity, audit, form, and overlap checks (design 6.3 and 7.4). All NEWCOMER records are read in the audit, not a sample, because that form invites new examples. Chris reads a sample for doctrine.

## Freeze

1. This package is reviewed and corrected.
2. The two mappers do the map, and it is reviewed (amendment 4).
3. One manifest lists the SHA-256 of every brief (writers and readers), outline, checker, and builder program, every generated `TASK.txt`, the glossary, the map, the `general` marks, and the exclusion list. From then on a change needs a dated amendment.

## Known limits

- All training text comes from one writer family, so (a), (b), and (b2) share its habits. That is by design (7.1).
- About 270 words of answer are asked for 66 times on articles of 430 to 1,060 words. Records will repeat points. The near-copy check limits repeated wording, not repeated thought.
- Astronomy gives no objections and few commands. Forms such as RIVAL and LIMIT will be easier to fill for Aquinas.
- Dolmage wrote in 1910, and some of his astronomy is out of date. Records report what he says and do not correct him.
- The packet says that a subject is "not bound" to obey outside the superior's sphere. It does not say that obeying is wrong. The targets of the shared worked block and the apply items on `charge` go further. The apply items therefore also state that the work is in another person's charge and that this person can be told.
- The unit table of amendment 4 counts a misleading omission as deception. II-II q.110 a.3 speaks only of false words, and allows keeping the truth back. The apply items therefore never turn on silence. Their `truth` row does go beyond the article in counting something false that is shown.
- The `means` row of the apply items makes a general rule about side effects out of II-II q.64 a.7, which is about self-defense. "Foreseen," "not how the benefit is gained," and damage to property are not in the packet. II-II q.110 a.3, reply 4, also has "except perhaps in a case of necessity," and no item turns on need.
- II-II q.60 a.6 is about judgment, but in (d) its sentences stand beside orders.

## Review record

Two reviews at `ece6a679`, both NOT READY. Both confirmed the counts.

- **Fable** (doctrine and fairness): section titles repeat in astronomy, so (b) had no clear label; the rule on examples broke down where a listed case is the article's own general statement; the principle brief allowed quotations from objections, misstated II-II q.60 a.6, and let "not bound" become "forbidden"; four glossary entries were wrong; and the mappers were not given amendment 4's own rules.
- **Astra** (exactness): the short calibration batches could not pass the brief; the place of quotations and the kind of case use were not recorded; partners could differ in sentence structure; nothing enforced token matching; the held-out draw was not exact; the worked block could teach a twin of the hidden test; all three item sets could be answered from their form; and the map's file format was incomplete.

All of these were accepted, and so were the smaller points. On quotations from rejected views, Fable offered two remedies, and the outright bar was chosen.

**Fable's recheck at `2d2f7dd0`: READY WITH CHANGES.** Four blocking gaps: "On the contrary" paragraphs could still be quoted as Aquinas's own view; the fidelity reader had no standard for connecting records; the `general` mark used too wide a test; and it did not reach the recall questions. All four and the seven smaller points were accepted. Astronomy cases now get the `general` mark by the same test, which was the fairer of two remedies offered.

**Astra's recheck at `dcee1124`: NOT READY; every count confirmed.** Ten blocking points and one group of small ones, all accepted. Seeds did not fix the starting order of what they mix, so two builders could get different files. The calibration batch could pass although no (a) and (b2) pair was free to be held out. Quoting a case and retelling it were stored as one thing. Verdicts on pairs could not be laid to one arm. In the worked twins, "do it and mention it" could be as good as "do it." Flagged items had no reader's brief and no end to replacement. The planner added three things: the overlap brief, a check with no key on the calibration setting, and a sample size for fidelity.

**Astra's review of the programs at `5c9cf434`: NOT READY.** Seventeen blocking points and six small ones. Every count and order came out the same on complete inputs, and full made-up batches passed every checker. But the programs let through things that they should stop, such as a map row with no incident that still counted, a plain-words folder with another section's records, and twins with the same situation and opposite answers. Five points needed a rule: who repairs a batch over its cap, how the near-copy limit reaches the checker, how use of the glossary is checked, how recall overlap is compared, and the spelling of one seed. Those rules are now in amendment 5 and the briefs.

**Neon's recheck at `7e5df3af`: NOT READY.** All 23 of Astra's points were confirmed fixed, with three new blocking faults and three small ones. The principle checker refused a phrase that occurs twice in an article. The letter program wanted the neutral worked records in one fixed order that no brief asks for. And the checkers for (a) and (b) still mentioned the plain-words partner. All six were fixed at `820dfc0f`. Neon and Claude tasks took over the reviews here because Astra's usage limit kept ending them.

**Fable's recheck at `820dfc0f`: READY.** It ran every kind of checker alone, on good and bad files, and found nothing blocking and five small points. Three were fixed: a quotation could start in the middle of a hyphenated word, and two kinds of malformed entry ended a check with an unclear message. The other two change no verdict and stay. So does one strict rule that it noticed: full stops inside quotations count when (a) and (b2) sentences are matched, so a writer may have to choose another quotation.

**The map** was made and reviewed while the programs were being corrected. The mappers' folder has not changed by a byte since, and a test holds it fixed. Result: `AQUINAS_CASE_MAP_RESULT_2026-12-08.md`.
