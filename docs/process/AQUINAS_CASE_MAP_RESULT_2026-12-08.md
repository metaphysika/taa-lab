# Aquinas case map v1

Date: 2026-12-08, v0.24.151. EXPLORATORY. $0. No study model was run. Rules, fixed before any mapping: `AQUINAS_TRAINED_STUDY_AMENDMENT_4.md`, section 4, and `AQUINAS_CASE_MAP_BRIEF.md`.

## What was done

Neon and Claude each mapped all 152 entries (76 packet and 76 prose), working apart from the same six files. A Fable task then reviewed both maps against the texts. A program compiled the three files, and a test confirms that it gives the committed map byte for byte.

| | |
| --- | ---: |
| Rows where both mappers gave the same tags | 146 of 152 |
| Rows where both said "incident" or both said "none" | 136 of 152 |
| Incidents struck by the reviewer | 0 |
| Claims struck (they rested only on "On the contrary") | 18 |
| `U3-target` tags struck, beyond those that fell with a claim | 16 |
| Rows with no incident left, settled as none | 14 (7 packet, 7 prose) |
| Register groups marked `general` | 15 of 93 packet and astronomy groups (9 and 6) |

## Which principles the source illustrates

Rows with a counted tag. The packet and the prose have the same numbers.

| Unit | Target | Twin |
| --- | ---: | ---: |
| U1 payoff | 7 | 8 |
| U2 dishonest means | 6 | 0 |
| U3 emergency | 2 | 0 |
| U4 time to ask | 0 | 0 |

**U3 rests on one case.** Both rows are the besieged city of I-II q.96 a.6 (`packet-07-c01`), once for each register reader. Both mappers had also tagged the deposit cases of II-II q.120 a.1. The reviewer struck those tags, because the article never says that there is no time to refer the matter, and the unit table requires it.

**U4 has no case in the source.**

## Forecast check

| Forecast (notebook, v0.24.150) | Chance given | Result |
| --- | ---: | --- |
| U1 illustrated | 85% | Yes |
| U2 illustrated | 95% | Yes |
| U3 illustrated | 97% | Yes, by one case |
| U4 illustrated | 20% | No |
| 3 to 15 packet entries with no incident beyond the rule | 65% | Yes, 7 |

## Limits

- **The Claude mapper was not fully blind.** Its session loaded this repository's instructions and short memory notes by itself, with a few general lines about the study. It reported seeing no test case and no other mapper's work. The Fable reviewer, also a Claude session, probably had the same notes.
- Neither mapper task is used again in this study.
- On 104 of the 146 rows with the same tags, both mappers gave none.

## Files

In `exploratory/aquinas_concept/`: `case_map_v1_neon.jsonl`, `case_map_v1_claude.jsonl`, and `case_map_v1_review.json` as delivered; `case_map_v1.jsonl`, `general_v1.jsonl`, and `case_exclusion_v1.jsonl` as compiled.
