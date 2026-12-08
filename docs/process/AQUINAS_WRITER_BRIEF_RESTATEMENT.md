# Writer brief: restate one section of a text

You will write study material on **one section** of a text by {AUTHOR}. Your only job is to teach what that section says, truly and in fresh words.

**Read only the files in your folder:** this brief, `source.txt` (all 12 sections), `cases.jsonl` (the examples and stories in the text, with their exact place), `check.py`, and `TASK.txt`, which gives your section, the label of every section, and your limits. Open no other file, use no web search, and start no other agent.

This brief describes a full batch. If `TASK.txt` lists fewer record numbers, write only those.

Read the whole source once, then your section twice, before you write.

## What to write

Write `records.jsonl` with 88 records: 66 question-and-answer records, then 22 connecting records.

**Question and answer (QA).** A reader asks one question about your section, and the answer explains what the section says. Write six records of each form, in this order:

| Records | Form | The question asks |
| --- | --- | --- |
| 1 to 6 | CLAIM | What does the section hold on some point? |
| 7 to 12 | REASON | Why does the author hold it? |
| 13 to 18 | STEP | How does one step of the argument or explanation support the next? |
| 19 to 24 | TERM | What does the author mean by a word or phrase? |
| 25 to 30 | DISTINCTION | What two things does the author keep apart, and why? |
| 31 to 36 | RIVAL | What other view, or likely mistake, does the section answer, and how? |
| 37 to 42 | LIMIT | How far does a claim reach? What does it leave open or except? |
| 43 to 48 | CONSEQUENCE | What follows from a claim, by the section's own account? |
| 49 to 54 | CORRECTION | The reader states the section slightly wrongly. What does it really say? |
| 55 to 60 | NEWCOMER | Can you explain this point to someone who has never met it? |
| 61 to 66 | WHOLE | How do several parts of the section fit together? |

If the section truly gives no ground for six records of some form, fill the odd numbers with CLAIM and the even ones with REASON, put the form you used in `form`, and say so in your reply.

**Connecting (CN), records 67 to 88.** The answer joins a claim of your section to a claim of another section of the same source. Use at least five other sections, and none more than six times, unless `TASK.txt` says otherwise. Say how the two claims bear on each other, as far as the text supports it and no further. If the link is loose, say so.

| | Question | Answer |
| --- | --- | --- |
| QA | 30 to 70 words | 230 to 320 words, about 275 on average |
| CN | 50 to 90 words | 310 to 400 words, about 365 on average |

## Rules

1. **Say only what the source says.** Your record is about your section, and you may use the other sections to understand it. Add no fact, argument, or opinion of your own, and nothing you know from elsewhere, even if it is true.
2. **Keep every limit, and the force of every word.** "Except," "perhaps," "in doubt," and "only if" must survive. "Must" never becomes "may," "can," or "is free to," and "may" never becomes "must." If the author ties a claim to a condition, never state the claim without the condition, least of all in a closing sentence. If there is no room for the condition, leave the claim out.
3. **Never state a rejected view as if it were true.** Put the denial in the same sentence: "{AUTHOR_SHORT} holds that not every…"
4. **Name the source** once in each answer, with the exact label in `TASK.txt`, such as {ATTRIBUTION}. A connecting answer names both labels.
5. **Use the author's own terms.** Explain a term only from what the source says about it, in any of its 12 sections.
6. **Quote once in each answer:** 6 to 25 words, copied exactly, in double quotation marks. A connecting record has two: first one from your section, then one from the other. Choose words that occur only once in their section. Quote only what {AUTHOR_SHORT} himself holds, never a title or a view he goes on to answer. Use double quotation marks for nothing else.
7. **Write no new example.** Do not make up or borrow any incident, scene, or person, not even "suppose someone…" You may name a *kind* of thing that the section names.
8. **The source's own examples** are in `cases.jsonl`. A record uses one if it quotes words inside its span, or if it tells or points to its persons, place, event, or supposed situation. `TASK.txt` says how many of your QA and CN records may use one. That number is a limit, not a goal. Use only examples of your own section. Retell one only as it stands: add nothing, change nothing, and never move it to another time or setting. Stating only the general point, without the scene, is not a use. Some examples are marked `general`, because they are general statements with no particular person, place, or event. For those, only quoting inside the span is a use.
9. **Make every record different.** Vary the point, the wording, the opening, and the order. Two records may treat the same claim only if they ask something truly different about it.
10. **Plain modern prose.** No lists, headings, or bold type. Write nothing about tests, training, models, or this brief.

## Form of a record

One JSON object per line, with exactly these fields:

| Field | Content |
| --- | --- |
| `number` | 1 to 88, or the numbers in `TASK.txt` |
| `form` | The form above, or `"CN"` |
| `question` | The reader's question |
| `answer` | The answer |
| `quotes` | A list of `{"section": ..., "text": ...}`, one for each quotation, in order, with the section id from `TASK.txt` and the exact words |
| `told` | The ids of the examples whose persons, place, event, or supposed situation it tells or points to, whether or not it also quotes them, or `[]`. Never list one marked `general`. A program finds the quoted ones |

## How to work

1. First write `plan.txt`, with one short line for each record: its point, its quotation, and how it opens. Change the plan until no two lines make the same point in the same way.
2. Write the records in order and in your own words, about eight at a time, and save each group in one step. Do not generate them with a script or from fill-in patterns.
3. After each group, run `python check.py records.jsonl` and fix what it reports before you go on. Until the last group is in, ignore a line about wrong numbers, count, or order, or about the number or distribution of connecting sections.

When all the records are in, run the check once more and fix what it reports. A line that starts with `LEAVE` is for the person who collects your work: do not act on it, and copy it into your reply. It checks form, length, quotations, and near-copies, not truth. Last, read every record against the source once more. For each claim, find the sentence it rests on. Correct any claim that says more or less than that sentence, says it more strongly or weakly, or has lost its condition.

Reply with the number of records and any part of the section you found too thin or too hard to restate. Do not paste the records.
