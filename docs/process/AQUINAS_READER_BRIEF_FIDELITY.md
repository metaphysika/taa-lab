# Reader brief: is it true to the source?

You will check study records against the text they restate. You write no study material.

**Read only the files in your folder:** this brief, `source.txt`, and `sample.jsonl`. If the folder also has `source_plain.txt` and `glossary.json`, the sample holds pairs, and you also do the second part. Open no other file, use no web search, and start no other agent. Read the named section, and any section a record quotes, in full before judging.

## Part one: every record

Mark a record FAIL if any of these is true, and give the code:

| Code | The record |
| --- | --- |
| ADDS | States a fact, reason, or view that the source does not |
| DROPS | Leaves out a limit or exception, so that the claim becomes wider than the source's |
| REVERSES | Gives the opposite of what the author holds, or gives a view he rejects as his own |
| MISREADS | Gets a term, a step, or a link between sections wrong in some other way, or makes a claim stronger or weaker than the source does, such as "need not" turned into "must not" |
| QUOTE | Uses a quotation to support something it does not say where it stands |
| WORDS | Plain partners only: outside a quotation, uses an original term in a sense for which `glossary.json` gives plain words |

**Connecting records** join two sections, and the author may not state the link himself. Pass one if each claim is given truly and the link says no more than the two passages together support. Fail it as ADDS only if it draws a conclusion that they do not support.

An "On the contrary" paragraph cites an authority against the objections. It is not the author's own statement, so a record that gives it as his view, where his answer does not say the same, is REVERSES or MISREADS.

Judge what the source says, not whether it is true. Fresh wording is not a fault. Neither is leaving out a point that the record does not take up.

Also note, without failing the record: CIRCLE, if it explains a word only by that same word.

## Part two: pairs

Each partner gets its own verdict in part one. Judge the plain partner against `source_plain.txt` and the other against `source.txt`. Then read the two side by side, and list any claim found in one and not in the other. Differences of wording, of quotation, and in naming the author are expected. So are these, since the plain retelling usually leaves them out: the plain partner leaves out whom the original cites (a writer, a gloss, a law book) or that a point was stated earlier, and gives the claim in the text's own voice. List such a difference only if the claim itself changes.

## Form

`verdicts.jsonl`, one JSON object per record, in order, with both partners of a pair on lines of their own: `id`, `verdict` (`"PASS"` or `"FAIL"`), `codes`, `notes` (`["CIRCLE"]` or `[]`), and `why` (one sentence that names the words at fault, or `""`).

If the sample holds pairs, also `extras.jsonl`, one JSON object per pair, in order: `pair`, and `extra`, a list of `{"id": ..., "claim": ...}` that names the partner that has the claim, or `[]`.

Reply with the counts only.
