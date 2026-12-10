# Job B's test items and how they were checked (2026-12-10)

Offline. No model was trained or tested. The rules are in amendments 2, 5, 12, and 13.

| Folder | What it holds |
| --- | --- |
| `items/` | The final items. `job_b_inputs build` made the token lists from these |
| `blocks/` | The recall questions as the writers left them, before and after the one rewriting round, and `prose-apart.json`, the one turned block |
| `first-drafts/` | The first five sets. Four were set aside (amendment 13), and 16 of the 60 worker items were replaced |
| `readings/check-1`, `check-2` | Form and overlap readings, first and second drafts |
| `readings/key-first`, `key-second` | Readers who answered the items with the text open, and (`-notext`) without it. `-r1` is before the rewriting round |

## Final readings

| Set | Reader with the text agrees with the key | Small Claude without the text |
| --- | ---: | ---: |
| Recall, packet | 119 of 120 | 100 of 120 |
| Recall, prose | 115 of 120, then one block turned | 96 of 120 |
| Recall, astronomy | 118 of 120 | 104 of 120 |
| Worker items | 60 of 60 (44 in the second full reading, 16 new) | |

Form, second reading: worker items, none marked, and 33 of 60 guessed right (30 by luck). Statements, 59 of 74 marked, and 72 guessed right; this is printed only. Overlap: 7 flagged, 1 failed (astronomy 93), and its block was rewritten. After the rewriting, the program flagged 2, both already passed.

## The planner's rulings

Where the reader with the text did not give the key, the planner compared the item with the source.

| Item | Ruling |
| --- | --- |
| Packet 48 | Reader erred. The text: an actor may pursue an apparent good |
| Prose 25 | Reader erred. The text: longing for a means comes from the natural longing for the last end |
| Prose 63 | Reader erred, in the turned block. The text: act by the letter or consult those in power |
| Prose 64 | **The item failed.** Two answers were defensible. The block was turned so that the question leaves the second one out, and the new reading gave the key |
| Prose 93 | Reader erred. The text: obeying in other matters belongs to a fuller perfection |
| Prose 115 | Reader erred. The text: a doubtful case needs the ruler's interpretation |
| Astronomy 36 | Reader erred. The text: new stars flare briefly, while a collision would leave a nebula that cools for ages |
| Astronomy 76 | Reader erred. The text blames the weather |

In the first round, four rulings against the reader (packet 17, and prose 23, 24, and 83) were made in the same way, and packet 2 and 77 and prose 77 failed. Packet 104 and astronomy 10 and 28 were ruled reader errors; packet 113 and prose 53 were in blocks that were rewritten anyway.

The first reading of the worker items disagreed with the key on 16 of 60, even on very plain cases, and mostly in one stretch of the list. A fresh reader of the same file agreed on all 60. The first is taken to be a garbled reading. Both are kept.
