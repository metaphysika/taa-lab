# Reader brief: list the illustrations in three texts

You are one of two readers working separately. Read all three texts in full, from start to finish, and list every illustration in them. Do not search for key words instead of reading.

**Read only the files in your folder:** this brief, `check.py`, `packet.txt` (12 articles by Thomas Aquinas), `prose.txt` (the same 12 articles retold in plain words, in the same order), and `astronomy.txt` (12 excerpts from a 1910 astronomy book). Open no other file, use no web search, and start no other agent. Section names such as `packet-04` are in the files.

## What to list

**CASE.** A passage is a CASE if both are true:

1. **One occasion.** It puts before the reader an occasion that could be pictured as a scene or event: something that happened, is reported, or is supposed. There must be at least one circumstance *beyond the bare act or rule itself*, such as a person in a certain state, a place, a time, a threat, or a particular arrangement of things. A person's aim counts as a circumstance if the passage says what follows from that aim.
2. **An upshot.** It says what was done, what should be done, or what came of it or would come of it.

Stories, historical incidents, events from Scripture, experiments, and thought experiments count. So do cases inside an objection or a quotation, even if the author rejects what is said about them.

**COMPARISON.** A passage that explains one thing by its likeness to another sort of thing, and is not a CASE.

**Not listed:**
- **A kind of act,** named without an occasion, even as an example.
- **How things regularly behave,** or what people of some role usually do, even with an "if" or a "when."
- A general rule, a plain description, a measurement, a definition, or a bare citation.

**Sorting hard passages, in this order:**

| Ask | If yes |
| --- | --- |
| Does it hold one occasion, with a circumstance beyond the bare act, and an upshot? | CASE, even if it also serves as a likeness |
| Does it liken the subject to another sort of thing? | COMPARISON, even if the likeness is a role's usual practice |
| Neither? | Not listed |

Invented examples, from none of the texts:

| Passage | Class | Why |
| --- | --- | --- |
| "If a ferryman finds the rope frayed while a storm is rising, he should not cross." | CASE | One supposed occasion, with circumstances and what to do |
| "In 1802 a miller measured the stream and found it lower." | CASE | A reported event |
| "Picture a cart on a slope with its brake off: let go, and it rolls." | CASE | A thought experiment with an upshot |
| "Some acts are bad in kind, such as breaking a promise." | Not listed | A kind of act |
| "Rivers rise when the snow melts." | Not listed | A regular behavior |
| "As a cook tastes before serving, so a writer should reread." | COMPARISON | A role's usual practice, used as a likeness |
| "Hope is to the traveler as oil is to the lamp." | COMPARISON | A likeness |

**If you have gone through the table and are still unsure whether a passage is a CASE, list it as a CASE.** Every entry is kept.

## What to write

Write `entries.jsonl` in your folder: one JSON object per line, in text order, with exactly these fields.

| Field | Content |
| --- | --- |
| `id` | Your own number, such as `"e001"` |
| `section` | For example `"packet-04"` |
| `kind` | `"CASE"` or `"COMPARISON"` |
| `span` | The exact words, copied from the file, as whole sentences: the fewest that hold the occasion and its upshot, or the likeness. The program ignores differences in spacing only. Give separate cases separate entries, even in one sentence; their spans may then be the same. In a long story, each event with its own upshot is a case |
| `point` | One sentence: the general point that the passage serves where it stands, in plain words |
| `stance` | For a CASE, what the author holds about what is said to be done or to follow: `"AFFIRMED"`, `"REJECTED"`, or `"NEITHER"`. Look at the author's answer and replies, not only at the passage. For a COMPARISON, `null` |
| `setting_words` | 1 to 10 single words that occur in the span and mark its particular scene: its places, roles, objects, and special acts. Leave out words that fit almost any scene, such as *man*, *thing*, *law*, or *good* |
| `fact_pattern` | For a CASE, one sentence: what the situation turns on, in general terms and with none of the setting words. For a COMPARISON, `null` |
| `mirrors` | For a `prose` entry: the list of ids of your `packet` entries that it retells. Otherwise `[]` |

After listing the packet, find where the prose retells each packet entry and list that passage. Then read the prose in full for anything the packet list lacks, and check the packet again for its counterpart.

Then read the three texts once more against your list and add what you missed.

Last, run `python check.py entries.jsonl`, and fix the form until it passes. The program checks form only and cannot tell you whether an illustration is missing.

Reply with the number of entries of each kind in each text and any passages you found hard to class. Do not paste the list.
