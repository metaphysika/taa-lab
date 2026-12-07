# Partner brief: find the matching passages

`packet.txt` holds 12 articles by Thomas Aquinas, and `prose.txt` retells them in plain words, section by section (`prose-04` retells `packet-04`). Two readers have listed the cases in both. Some entries were not linked to the other text. `asks.jsonl` holds these, one per line, with an `ask` id, the case's section, words, and fact pattern, and the `find_in` section. Two asks may concern the same case. Answer each on its own.

**Read only the files in this folder.** Use no web search, and start no other agent. `BRIEF.md` is the first readers' brief. It explains a CASE and every field of an entry.

For each line of `asks.jsonl`, read the whole `find_in` section and find the passage that tells the same case. Write `partners.jsonl`, one line per ask and in the same order:

- Found: `{"ask": "...", "entry": {...}}`, where the entry is a CASE with the fields in `BRIEF.md`, its `section` is the `find_in` section, its `id` is new, such as `"p001"`, and `mirrors` is `[]`. The program adds the link.
- Not there: `{"ask": "...", "entry": null}`. Use this only if the section has no passage that tells the case, even in fewer words.

Do not judge whether the case should have been listed. Run `python check.py partners.jsonl`, and fix the form until it passes. Reply with the number found and the number not there.
