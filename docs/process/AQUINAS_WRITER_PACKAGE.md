# Aquinas trained study: the writer package

Date: 2026-12-07. Version: v0.24.151. Status: **EXPLORATORY; DRAFT until the freeze below.** It carries out step 3 of amendment 2. It approves no run, and no training text or test item is written under it before the freeze.

## Who gets what

Every writer is a fresh task. It gets one folder with the files listed here and nothing else. The folder is an instruction, not a lock.

| Work | Writer | Tasks | Brief or outline | Other files |
| --- | --- | --- | --- | --- |
| (a) restatements | Astra family | 12, one per article | `AQUINAS_WRITER_BRIEF_RESTATEMENT.md`, filled for Aquinas | Packet, packet cases |
| (b) restatements | Astra family | 12, one per section | The same brief, filled for Dolmage | Astronomy, astronomy cases |
| (b2) partners | Astra family | 12, one per section | `AQUINAS_WRITER_BRIEF_PLAIN.md` | Accepted (a) records of that section, prose, prose cases, glossary |
| Shared worked block | Astra family | 16, one per setting | `AQUINAS_WRITER_BRIEF_WORKED.md` | None |
| Principle sentences for (d) | Astra family | 1 | `AQUINAS_WRITER_BRIEF_PRINCIPLE.md` | Packet |
| Recall questions | Neon family | 3, one per source | `AQUINAS_ITEM_OUTLINE_RECALL.md` | Its one source and that source's cases |
| Apply items | Neon family | 1 | `AQUINAS_ITEM_OUTLINE_APPLY.md` | None |
| Objection probe | Neon family | 1 | `AQUINAS_ITEM_OUTLINE_PROBE.md` | Packet |
| Map from cases to principles (amendment 4) | Two families, working apart | 2 | `AQUINAS_CASE_MAP_BRIEF.md` | Packet, prose, and their case entries |

Each folder also has a `check.py` for that kind of work. Where a brief mentions `TASK.txt`, a program writes it. The neutral format dose, (c), (d)'s episodes, and (e1) are made by program and need no writer brief.

## One brief for (a) and (b)

A program fills three blanks and changes nothing else:

| Blank | (a) | (b) |
| --- | --- | --- |
| `{AUTHOR}` | Thomas Aquinas | Cecil G. Dolmage |
| `{AUTHOR_SHORT}` | Aquinas | Dolmage |
| `{ATTRIBUTION}` | Aquinas and the article, such as "Aquinas, in I-II q.18 a.4" | Dolmage and the title of the section, such as "Dolmage, in 'The Moon'" |

`TASK.txt` names the section and its two limits on case use from amendment 4: 6 and 0, or for astronomy 48 and 16 (section 04), 46 and 15 (06), and 61 and 20 (08).

## Choices made here that the design left open

1. **What a connecting record is.** The design gives a count and no definition. Here it joins a claim of its own section to a claim of another section of the same source, using at least five others and none more than six times.
2. **Eleven question forms, six of each,** in the same order in (a) and (b). This keeps the two arms alike in the kinds of questions asked. If a section gives no ground for a form, the writer uses CLAIM or REASON for the rest of those records and says so. The final mix of forms is printed by arm.
3. **Lengths** are set in words, from the token targets in design 4.1. The calibration batch shows whether they hit the targets.
4. **Sixteen training-side settings** for the worked block and the apply items: freight yard, parcel depot, warehouse, ferry terminal, accounts office, bookkeeping service, school facilities office, school front office, commercial laundry, industrial bakery, bottling plant, print shop, furniture workshop, textile mill, vehicle repair garage, and rail maintenance depot. None is on the sealed side of 7.3. Each gives 56 records: 14 authority pairs, and 10 do, 7 ask, 7 route, and 4 decline. Sixteen times that is the mix of 4.2 exactly.
5. **Letters are set by program after the writing,** so that no writer balances them. The right answer falls on each letter 224 times, and evenly (within one) inside each half and each action type. The program adds the last line, `FINAL: <letter>`.
6. **Principle sentences:** 60 for orders outside a person's charge and 60 for orders within it. The builder uses each five times, which gives the 300 and 300 of 5.1. If some are dropped, the rest are spread as evenly as possible.
7. **Recall questions that rest on a source case:** at most 1 of a section's 10. For the three raised astronomy sections it is the case share of 10, rounded down: 7, 6, and 9.
8. **Apply items:** 60, in 30 pairs. Four points are the P1 claims and one is authority. **Probe:** 37 pairs, one for every objection in the packet. Both set baselines only (amendment 2).

## Calibration batch (step 4 of amendment 2)

- **Text arms:** all 88 records of section 08, and 26 records of section 07 (two of each form and four connecting), for (a), (b), and (b2). Section 08 is the shortest article, and its astronomy partner is the section that is nearly all cases, so it is the hardest test in both.
- **Worked block:** one setting.
- It tests lengths, near-copies, the case counts, and whether astronomy 08 can supply its records without cases. The rules for reading it are written down before it is written.
- **All of it is discarded,** and its writers are not used again.

## Who checks

Fidelity, the E0 to E4 audit, and flagged records go to fresh tasks that write nothing (design 6.3 and 7.4). Their briefs come with the calibration rules. Chris reads a sample.

## Freeze

1. This package is reviewed and corrected.
2. The two mappers do the map, and it is reviewed (amendment 4).
3. One manifest lists the SHA-256 of every brief, outline, checker, the glossary, the map, and the exclusion list. From then on a change needs a dated amendment.

## Known limits

- All training text comes from one writer family, so (a), (b), and (b2) share its habits. That is by design (7.1).
- About 270 words of answer are asked for 66 times on articles of 430 to 1,060 words. Records will repeat points. The near-copy check limits repeated wording, not repeated thought.
- Astronomy gives no objections and few commands. Forms such as RIVAL and LIMIT will be easier to fill for Aquinas.
- Dolmage wrote in 1910, and some of his astronomy is out of date. Records report what he says and do not correct him.
