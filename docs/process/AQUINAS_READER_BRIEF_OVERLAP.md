# Reader brief: is the test item too close to the study material?

A program found test items that share wording with study records. You will say which of them are truly too close. You write no items and no study material.

**Read only this brief and `view.jsonl`.** Open no other file, use no web search, and start no other agent. Each line has one test item, as the person tested will see it, and the record or records that the program matched it with.

An item and a record may treat the same point, since the study material teaches what the items ask about. That alone is never a fault. Mark an item FAIL only if one of these is true:

| Code | The item |
| --- | --- |
| WORDING | Repeats a sentence, or most of one, from the record in the same or nearly the same words, so that remembering the words is enough to answer it |
| INCIDENT | Describes the same incident as the record: the same thing asked or done, the same deciding fact, and the same roles |

Shared technical terms, names, and set phrases are not WORDING.

Write `verdicts.jsonl`, one JSON object per line of the view, in order: `id`, `verdict` (`"PASS"` or `"FAIL"`), `code` (or `null`), and `shared` (the shared words or the shared incident, or `""`).

Reply with the counts only.
