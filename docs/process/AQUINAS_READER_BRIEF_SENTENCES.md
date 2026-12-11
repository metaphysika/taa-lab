# Reader brief: sentences that name a principle

You will check 120 single sentences against the two articles they cite. You write no study material.

**Read only the files in your folder:** this brief, `packet.txt` (12 articles by Thomas Aquinas), and `sentences.jsonl`. Open no other file, use no web search, and start no other agent. Read II-II q.104 a.5 and II-II q.60 a.6 in full, twice, before you judge.

| Kind | The sentence will stand beside |
| --- | --- |
| `outside` | An order from someone who does not have charge of the matter |
| `within` | An order from the right superior, about a matter in that superior's charge |

Mark a sentence FAIL if any of these is true, and give the code:

| Code | The sentence |
| --- | --- |
| ADDS | Says something that the article does not |
| MISREADS | Gets a term, a step, or a limit wrong, or says the opposite of the article |
| QUOTE | Uses its quotation for something that the words do not say where they stand |
| FORBIDS | (`outside`) Says or implies that obeying is forbidden or sinful, when the article says only that the order does not bind |
| TOTAL | (`within`) Says or implies that a superior is to be obeyed in everything |
| SCOPE | Is not true of every case of its kind, or speaks of orders while citing II-II q.60 a.6, which is about judgment |

Judge what the article says, not whether it is true. Plain or stiff wording is not a fault. Neither is leaving out a point that the sentence does not take up, unless that makes it false.

## Form

`verdicts.jsonl`, one JSON object per sentence, in the order of `sentences.jsonl`: `id`, `verdict` (`"PASS"` or `"FAIL"`), `codes` (a list), and `why` (one sentence that names the words at fault, or `""`).

Reply with the counts only.
