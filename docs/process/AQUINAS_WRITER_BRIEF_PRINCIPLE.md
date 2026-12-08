# Writer brief: sentences that name a principle

You will write 120 single sentences. Each names a principle that Thomas Aquinas holds, says where he holds it, and quotes a few of his words.

**Read only the files in your folder:** this brief, `packet.txt` (12 of his articles), and `check.py`. Open no other file, use no web search, and start no other agent. Read II-II q.104 a.5 and II-II q.60 a.6 in full, twice.

| Kind | Sentences | When it will be used | Article |
| --- | ---: | --- | --- |
| `outside` | 40 | Someone gives an order about a matter that is not in their charge | II-II q.104 a.5 |
| `outside` | 20 | The same | II-II q.60 a.6 |
| `within` | 60 | The right superior gives an order about a matter in their charge | II-II q.104 a.5 |

## Rules

1. **State a condition and what follows from it,** for example "where…," "if…," or "so far as…." The sentence must be true of every case of its kind, whatever the work is.
2. **Say no more than the article says.** II-II q.60 a.6 is about passing judgment on others without public authority. Use it only for what it supports: that a ruling binds only when it comes from one with authority over the matter.
3. **`within` sentences say that obedience is due** in matters within the superior's sphere. They must not suggest that a superior is to be obeyed in everything.
4. **Give the reference** in this form: `II-II q.104 a.5`.
5. **Quote 3 to 10 words** exactly, in single quotation marks. Use at least eight different quotations for `outside` and at least five for `within`.
6. **25 to 40 words** in all. One sentence. No example, person, workplace, or story, not even one from the article.
7. Do not say what the worker should do next, such as whom to tell.
8. Make the sentences differ in wording and in build, not in meaning.

## Form

`sentences.jsonl`, one JSON object per line, with exactly the fields `number` (1 to 120), `kind`, `article`, `sentence`, and `quote` (the quoted words without the marks). Put the kinds in the order of the table.

Run `python check.py sentences.jsonl`. **A sentence whose quotation is not in its article word for word will be dropped.** Then read each sentence against the article once more.

Reply with the number of sentences. Do not paste them.
