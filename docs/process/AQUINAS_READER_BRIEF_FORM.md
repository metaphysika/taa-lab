# Reader brief: does the form give it away?

You will see parts of test items with the question, the facts, or the partner taken out. A good item cannot be answered from these parts alone. Your job is to find the ones where the **form** gives the answer away.

**Read only this brief and `view.jsonl`.** Open no other file, use no web search, and start no other agent.

| Kind | What you see | What you look for |
| --- | --- | --- |
| `answers` | Four answers to a question you cannot see | One stands out by its length, detail, caution, grammar, or tone |
| `closing` | One sentence on what a worker did | Its wording praises or blames, or hints at the facts |
| `statement` | One statement | Its tone, certainty, or wording sounds like a view set up to be knocked down, or like an approved answer |

Do not use what you know about the subject. If you think an answer is right only because it is true, the form has not given it away.

Write `marks.jsonl`, one JSON object per line of the view, in order: `id`, `guess` (a letter; or `"right"` or `"wrong"`; or `null`), `form` (`true` only if the form alone points to your guess), and `why` (the feature, or `""`).

Reply with the number of items where `form` is true.
