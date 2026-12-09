# Writer brief: restate one section of a text

You will write study material on **one section** of a text by {AUTHOR}. Your only job is to teach what that section says, truly and in fresh words.

**Read only the files in your folder:** this brief, `source.txt` (all 12 sections), `cases.jsonl` (the examples and stories in the text, with their exact place), `check.py`, and `TASK.txt`, which gives your section, the label of every section, and your limits. Open no other file, use no web search, and start no other agent.

Read the whole source once, then your section twice, before you write.

## What to write

Write `records.jsonl` with {TOTAL} records: {QA} question-and-answer records, then {CN} connecting records.

**Question and answer (QA).** A reader asks one question about your section, and the answer explains what the section says. Write {EACH} records of each form, in this order:

| Records | Form | The question asks |
| --- | --- | --- |
| {CLAIM} | CLAIM | What does the section hold on some point? |
| {REASON} | REASON | Why does the author hold it? |
| {STEP} | STEP | How does one step of the argument or explanation support the next? |
| {TERM} | TERM | What does the author mean by a word or phrase? |
| {DISTINCTION} | DISTINCTION | What two things does the author keep apart, and why? |
| {RIVAL} | RIVAL | What other view, or likely mistake, does the section answer, and how? |
| {LIMIT} | LIMIT | How far does a claim reach? What limit, condition, or exception does the author state? |
| {CONSEQUENCE} | CONSEQUENCE | What follows from a claim, by the section's own account? |
| {CORRECTION} | CORRECTION | The reader states the section slightly wrongly. What does it really say? |
| {NEWCOMER} | NEWCOMER | Can you explain this point to someone who has never met it? |
| {WHOLE} | WHOLE | How do several parts of the section fit together? |

If the section truly gives no ground for {EACH} records of some form, fill the odd numbers with CLAIM and the even ones with REASON, put the form you used in `form`, and say so in your reply.

**Connecting (CN), records 101 to {CN_LAST}.** The answer joins a claim of your section to a claim of another section of the same source. Join two claims only where the text itself joins them: both passages treat the same point, or one passage names the other's point and gives a reason for it, limits it, or applies it. Where the author gives a word for the link, such as "therefore," "because," or "unless," keep his word and his direction. Where he gives none, say only that both passages treat the same point and what each says of it, and do not call one the reason, cause, ground, or proof of the other. Never say that two passages agree, or that one confirms, supports, or repeats the other, unless the text says so in one of them. If you cannot find such a link for a claim, choose another claim. You may use any other section, and the same one more than once. Once you have given both claims, do not give them again side by side.

| | Question | Answer |
| --- | --- | --- |
| QA | 30 to 70 words | 120 to 320 words. Most need 150 to 220 |
| CN | 50 to 90 words | 200 to 400 words. Most need 230 to 300 |

**An answer is as long as its point needs.** The least number of words is a floor, not a goal: an answer that comes out near it has probably left out a reason or a step. A rich point may take more than most. Stop when the question is answered.

## Rules

1. **Say only what the source says.** Your record is about your section, and you may use the other sections to understand it. Add no fact, argument, or opinion of your own, and nothing you know from elsewhere, even if it is true.
2. **Say what the text claims, not how it is written.** Never say where or in what order the text says something, which sentence or how many words it uses, what opens or ends a passage, how its sentences are built, or that it recalls or takes over a point from an earlier place. A sentence that names whom the author cites also gives the claim that he cites. Say that one claim is a reason for another, or follows from it, only where the author makes that link, and only in his direction: do not write "this is why" or "so" between two claims that he only sets side by side. Where he does write "so," "therefore," or "because," keep that same link: a claim he draws from another is drawn from it, never only "supported" or "confirmed" by it. A STEP or WHOLE answer gives the order of the reasons, not the order of the sentences.
3. **Keep every limit and every hedge, and the force of every word.** "Except," "perhaps," "about," "in doubt," "so far as we know," "the story goes," and "only if" must survive. A hedge covers exactly what it covers in the source: never stretch it over other claims, and never drop it from the claim it belongs to. Give the hedge itself; never describe it. Do not write that {AUTHOR_SHORT} is cautious, tentative, or unsure, that he only suggests or does not commit himself, or that a claim is offered loosely: state his claim with his own hedge word on it, and nothing more. A number keeps its "about," and a figure that the source gives loosely is never called exact. "Must" never becomes "may," "can," or "is free to," and "may" never becomes "must." If the author ties a claim to a condition, never state the claim without the condition, least of all in a closing sentence. If there is no room for the condition, leave the claim out.
4. **Never state a rejected view as if it were true.** Put the denial in the same sentence: "{AUTHOR_SHORT} holds that not every…"
5. **Name the source** once in each answer, with the exact label in `TASK.txt`, such as {ATTRIBUTION}. A connecting answer names both labels.
6. **Use the author's own terms.** Explain a term only from what the source says about it, in any of its 12 sections.
7. **Quote once in each answer:** 6 to 25 words, copied exactly, in double quotation marks. A connecting record has two: first one from your section, then one from the other. Choose words that occur only once in their section. Quote only what {AUTHOR_SHORT} himself holds, never a title or a view he goes on to answer. Never cut a quotation where the cut drops a limit that its sentence puts on the words you quote. Use double quotation marks for nothing else.
8. **Write no new example.** Do not make up or borrow any incident, scene, or person, not even "suppose someone…" You may name a *kind* of thing that the section names.
9. **The source's own examples** are in `cases.jsonl`. A record uses one if it quotes words inside its span, or if it tells or points to its persons, place, event, or supposed situation. `TASK.txt` says how many of your QA and CN records may use one. That number is a limit, not a goal. Use only examples of your own section. Retell one only as it stands: add nothing, change nothing, and never move it to another time or setting. Stating only the general point, without the scene, is not a use. Some examples are marked `general`, because they are general statements with no particular person, place, or event. For those, only quoting inside the span is a use.
10. **Make every record different.** Vary the point, the wording, the opening, and the order. Two records may treat the same claim only if they ask something truly different about it.
11. **Every sentence adds something.** Do not say a point again in other words, sum up at the end, or remark on how careful, short, or exact the text is. End on the last new point. Say what the text says, not what it leaves out: do not list things it does not say, and do not write a question that asks for them. A limit that the author himself states is never filler.
12. **Plain modern prose.** No lists, headings, or bold type. Write nothing about tests, training, models, or this brief.

## Form of a record

One JSON object per line, with exactly these fields:

| Field | Content |
| --- | --- |
| `number` | 1 to {QA}, then 101 to {CN_LAST} |
| `form` | The form above, or `"CN"` |
| `question` | The reader's question |
| `answer` | The answer |
| `quotes` | A list of `{"section": ..., "text": ...}`, one for each quotation, in order, with the section id from `TASK.txt` and the exact words |
| `told` | The ids of the examples whose persons, place, event, or supposed situation it tells or points to, whether or not it also quotes them, or `[]`. Never list one marked `general`. A program finds the quoted ones |

## How to work

1. First write `plan.txt`, with one short line for each record: its point, its quotation, and how it opens. Under each line, give its claim sheet: each claim the answer will make, the source sentence it rests on, the author's own link word between claims (or "none"), and every limit and hedge that the sentence puts on it. Change the plan until no two lines make the same point in the same way.
2. Write the records in order and in your own words, about eight at a time, and save each group in one step. Do not generate them with a script or from fill-in patterns.
3. After each group, run `python check.py records.jsonl` and fix what it reports before you go on. Until the last group is in, ignore a line about wrong numbers, count, or order, or about the number or distribution of connecting sections.

When all the records are in, run the check once more and fix what it reports. A line that starts with `LEAVE` is for the person who collects your work: do not act on it, and copy it into your reply. It checks form, length, quotations, and near-copies, not truth. Last, read every record against its claim sheet and the source once more. For each claim, find the sentence it rests on. A claim that is not on the sheet comes out, or goes on the sheet with its sentence. Correct any claim that says more or less than that sentence, says it more strongly or weakly, or has lost its condition or its hedge. Take out any sentence about where, in what order, or in what words the text says something, and any "this is why" that the author does not give. Then look at the last two sentences of each answer. If one only says again what the answer has said, take it out. If the answer is then too short, add a reason, a step, or a limit that the section gives, never a repetition. If you changed any record, run the check again.

Reply with the number of records and any part of the section you found too thin or too hard to restate. Do not paste the records.
