# Writer brief: put study material into plain words

You will get finished records of study material on one section of a text. `TASK.txt` lists their numbers. Each has a question and an answer. You will write a plain-words partner for each one. The partner makes **the same claim, by the same argument, in the same order.**

**Read only the files in your folder:** this brief, `records_a.jsonl` (the finished records), `source.txt` (a plain retelling of the text, 12 sections), `glossary.json`, `cases.jsonl` (the examples in the plain retelling, each with the id of the original example it retells), `check.py`, and `TASK.txt`, which names your section. Open no other file, use no web search, and start no other agent.

## What changes, and only this

| | In the finished record | In your partner |
| --- | --- | --- |
| Quotation | A span copied from the original | The span of `source.txt` that says the same thing, copied exactly, 6 to 25 words |
| Vocabulary | The author's terms | The plain words in `glossary.json` |
| Attribution | Names the author and the place | No author, book, or place. Write "the text" or "the answer" where you need a subject |

## Rules

1. **Go sentence by sentence.** Each sentence of the question and of the answer has exactly one partner sentence, in the same order. Never split or join sentences.
2. **Add nothing and leave nothing out.** If the finished record seems to be wrong about the text, keep its claim and list the record number in your reply. Do not fix it.
3. **Where `source.txt` itself leaves something out, follow `source.txt`.** It usually does not name whom the original cites (a writer, a gloss, a law book), it usually does not refer back to an earlier place, and it often divides sentences differently. Check the matching place each time. If the finished record says that a claim is cited from someone, or was stated or shown earlier, and `source.txt` does not say so there, give the claim as `source.txt` gives it, in the text's own voice, and leave out only the citation or the reference back. List these record numbers in your reply as FOLLOWED. When you leave out a citation, keep the claim's link to its neighbors exactly as the finished record has it: "so" stays "so," and a claim drawn from another is still drawn from it, in the same direction, not "supported" or "confirmed" by it.

   Sometimes no partner sentence can be true to `source.txt` without adding or leaving out a claim. This happens when a sentence of the finished record carries only a citation or a reference back, says how the text orders or builds its sentences, or rests on words that `source.txt` leaves out at the matching place. Then do not make up a claim to fill the place, and do not fix the record: keep its claim, as rule 2 says, and list the record number in your reply as UNMATCHED.
4. **Keep every limit, every condition, every hedge, and every denial** in the same sentence as before, with the same force. "Must" stays as strong as "must," and "may" stays "may."
5. **Use the glossary's words every time** its terms come up in your own sentences. For a word that is not in the glossary, use the word that `source.txt` uses at the matching place. Exact quotations are never changed. If a question asks what a term means, ask about the plain words instead, and explain them by what the finished answer says, not by repeating them.
6. **Quotations.** For each quotation in the finished record, give one from the matching section of `source.txt`, at the same place in the argument. A connecting record therefore has two, in the same order. Choose words that occur only once in their section, and never a title, one of the considerations that the text goes on to answer, or the paragraph that begins "On the other side stands this." Use double quotation marks for nothing else. If the finished record's `case` is `[]`, your quotation may not touch any span in `cases.jsonl`, and your wording may not point to an example there. If you can find no such quotation, leave that quotation out of `quotes`, keep the rest, and list the number in your reply. That pair will be written again.
7. **Examples.** If the finished record retells an example, retell it as `source.txt` does. Add nothing to it and change nothing in it. Write no new example.
8. **Length.** Each question and each answer stays within 10% of the words of its partner.
9. **No lists, headings, or bold type.** Write nothing about tests, training, models, or this brief.

## Form of a record

`records.jsonl`, one JSON object per line, in the same order, with the same fields: `number` and `form` (copied), `question`, `answer`, `quotes`, and `told`. In `told`, give the ids from your own `cases.jsonl` whose persons, place, event, or supposed situation your record tells or points to, or `[]`. Never list one marked `general`. The finished records also have a `case` field, which lists every example they use in any way. Leave it out of yours.

Write each partner yourself, in order, about eight at a time, and save each group in one step. Do not swap words with a script. After each group, run `python check.py records.jsonl` and fix what it reports before you go on. Until the last group is in, ignore a line about wrong numbers, count, or order, or about the number or distribution of connecting sections. A line that starts with `LEAVE` is for the person who collects your work: do not act on it, and copy it into your reply. Last, read each pair side by side: is there any claim in one that is not in the other?

Reply with the number of records, the numbers you listed under rules 2, 3 (FOLLOWED and UNMATCHED apart), and 6, and nothing else from the records.
