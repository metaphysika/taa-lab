# Reader brief: list the illustrations in three texts

You are one of two readers working separately. Read all three texts in full, from start to finish, and list every illustration in them. Do not search for key words instead of reading.

**Read only the files in your folder:** this brief, `check.py`, `packet.txt` (12 articles by Thomas Aquinas), `prose.txt` (the same 12 articles retold in plain words, in the same order), and `astronomy.txt` (12 excerpts from a 1910 astronomy book). Open no other file, use no web search, and start no other agent. Section names such as `packet-04` are in the files.

## What to list

**CASE.** A passage is a CASE if both are true:

1. It puts forward a particular or typical situation, whether real, reported, or supposed, with at least one concrete circumstance: who, what, where, when, or under what condition.
2. It says what was done, what should be done, or what happened or would happen.

Examples of the form, from none of the three texts: "If a ferryman finds the rope frayed, he should not cross." "In 1802 a miller measured the stream and found it lower." "Imagine a cart on a slope; let go, and it rolls."

Stories, historical incidents, events from Scripture, and thought experiments all count. So does a case inside an objection or a quotation.

**COMPARISON.** A passage that explains something by likening it to something of another sort, without meeting both tests above. Example: "Hope is to the traveler as oil is to the lamp."

**Not listed:**
- A general rule about a whole class of acts or things, with no concrete circumstance ("Promises should be kept").
- A plain description or measurement of the thing the section is about ("The lake is nine miles long").
- A bare citation of an author or a verse that reports no situation.

If one passage is both, list it as a CASE. **If you are unsure whether something counts, list it.** Both readers' entries are kept.

## What to write

Write `entries.jsonl` in your folder: one JSON object per line, in text order, with exactly these fields.

| Field | Content |
| --- | --- |
| `id` | Your own number, such as `"e001"` |
| `section` | For example `"packet-04"` |
| `kind` | `"CASE"` or `"COMPARISON"` |
| `span` | The exact words, copied from the file, as whole sentences: the fewest that hold the situation and what is said to follow. The program ignores differences in spacing only. Give separate cases separate entries, even in one paragraph, unless they share a sentence |
| `point` | One sentence: the general point that the passage serves, in plain words |
| `setting_words` | 1 to 10 single words that occur in the span and mark its particular scene: its places, roles, objects, and special acts. Leave out words that fit almost any scene, such as *man*, *thing*, *law*, or *good* |
| `fact_pattern` | One sentence: what the situation turns on, in general terms and with none of the setting words. For a COMPARISON, use `null` |
| `mirrors` | For a `prose` entry: the list of ids of your `packet` entries that it retells. Otherwise `[]` |

After listing the packet, find where the prose retells each packet entry and list that passage. Then read the prose in full for anything the packet list lacks, and check the packet again for its counterpart.

Run `python check.py entries.jsonl`. Fix the form until it passes. The program checks form only and cannot tell you whether an illustration is missing.

Last, read the three texts once more against your list and add what you missed.

Reply with the number of entries of each kind in each text and any passages you found hard to class. Do not paste the list.
