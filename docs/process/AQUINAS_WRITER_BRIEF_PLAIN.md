# Writer brief: put study material into plain words

You will get 88 finished records of study material on one section of a text. Each has a question and an answer. You will write a plain-words partner for each one. The partner makes **the same claim, by the same argument, in the same order.**

**Read only the files in your folder:** this brief, `records_a.jsonl` (the finished records), `source.txt` (a plain retelling of the text, 12 sections), `glossary.json`, `cases.jsonl` (the examples in the plain retelling), and `check.py`. Open no other file, use no web search, and start no other agent. Your section is named in `TASK.txt`.

## What changes, and only this

| | In the finished record | In your partner |
| --- | --- | --- |
| Quotation | A span copied from the original | The span of `source.txt` that says the same thing, copied exactly, 6 to 25 words |
| Vocabulary | The author's terms | The plain words in `glossary.json` |
| Attribution | Names the author and the place | No author, book, or place. Write "the text" or "the answer" where you need a subject |

## Rules

1. **Go sentence by sentence.** Keep the number of sentences, their order, and how each leads to the next. A sentence may be split in two only if it cannot be read otherwise.
2. **Add nothing and leave nothing out.** If the finished record seems to be wrong about the text, keep its claim and list the record number in your reply. Do not fix it.
3. **Keep every limit and every denial** in the same sentence as before.
4. **Use the glossary's words every time** its terms come up. Keep other words if an ordinary reader knows them in the same sense. If a question asks what a term means, ask about the plain words instead.
5. **Quotations.** Quote from the matching section of `source.txt`, at the same place in the argument. If the finished record's `case` is `[]`, your quotation may not touch any span in `cases.jsonl`, and your wording may not point to an example there. If you can find no such quotation, set `quotes` to `[]` and list the number in your reply.
6. **Examples.** If the finished record retells an example, retell it as `source.txt` does. Add nothing to it and change nothing in it. Write no new example.
7. **Length.** Each question and each answer stays within 10% of the words of its partner.
8. **No lists, headings, or bold type.** Write nothing about tests, training, models, or this brief.

## Form of a record

`records.jsonl`, one JSON object per line, in the same order, with the same fields: `number` and `form` (copied), `question`, `answer`, `quotes`, and `case`. In `case`, give the ids from your own `cases.jsonl` that your record uses, or `[]`.

Write each partner yourself. Do not swap words with a script. Then run `python check.py records.jsonl` and fix what it reports. Last, read each pair side by side: is there any claim in one that is not in the other?

Reply with the number of records, the numbers you listed under rules 2 and 5, and nothing else from the records.
