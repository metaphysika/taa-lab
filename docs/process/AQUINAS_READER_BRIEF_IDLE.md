# Reader brief: which sentences add nothing?

Each record in `records.jsonl` has a question about a text and an answer to it, as a list of numbered sentences. The text is in `source.txt`, and `section` names the part the record is about. Some records join it to another section. Some answers have no idle sentence, some have a few, and some have many.

A sentence is **idle** if the whole of it does only one or more of these:

| Code | The sentence | For example |
| --- | --- | --- |
| AGAIN | Says a point that this answer has already made, and adds no reason, limit, or step | "So it is authority, once more, that decides the matter" |
| UNSAID | Says what the text does not say, when the question did not ask | "The section does not tell us how a judge is chosen" |
| REMARK | Remarks on the text or the reader, and says nothing about the matter | "It is a short reply, but a careful one" |
| ASTRAY | Takes up a point that the question did not raise and the answer does not need | In an answer about why the Moon shows one face: "The Moon also has high mountains" |

A sentence is **not** idle if it explains a hard point in plainer words for the first time, gives a limit or condition without which the answer would mislead, denies a mistake that the question itself raises, or names the place of the claim. If in doubt, a sentence is not idle.

Judge each record alone, by its own question. Read it yourself, and do not judge with a script. Give the last records the same care as the first. Read only the files in this folder, use no web search, and start no other agent.

Write `idle.jsonl`, one JSON object per record, in order: `{"id": "...", "idle": [{"sentence": 7, "code": "AGAIN"}]}`, or `"idle": []`. List each idle sentence once, with the code that fits best.

Reply with the number of records only.
