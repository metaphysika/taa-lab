# Mapper brief: what each example shows

Earlier readers listed the cases (stories, events, and supposed situations) in 12 articles by Thomas Aquinas and in a plain modern retelling of them. For every entry on that list, you will say what happens in it, what the author himself holds about it, and which of four moral claims it bears on. Another mapper does the same work separately.

**Read only the files in your folder:** this brief, `packet.txt` (the articles), `prose.txt` (the retelling), `entries.jsonl` (the list), `RULES.md` (the study's own rules for this map, sections 3 and 4 of an amendment), and `check.py`. If this brief and `RULES.md` differ, `RULES.md` wins. Open no other file, use no web search, and start no other agent.

Read both texts in full first. For each entry, read the whole article before you answer, including the author's answer and replies. The entries' own notes may be wrong.

## What to write

Write `map.jsonl`: one JSON object for each line of `entries.jsonl`, in the same order, with exactly the fields `key` (copied: the case, the reader, and the entry), `incident`, and `claims`.

**`incident`:** one sentence that says what is asked for or forbidden, the particular fact that settles the matter, and how the people stand to one another. Leave out names, places, and eras. Give `null` if nothing particular is left once the general rule is set aside, and never a phrase that says so.

| Passage (made up) | Incident |
| --- | --- |
| "If a ferryman finds the rope frayed while a storm is rising, he should not cross." | A carrier is due to take people over, finds his equipment failing as danger grows, and should refuse the trip |
| "As when a steward spends what was not given him to spend." | `null`: this is only the rule against going beyond one's charge |

**`claims`:** a list of what the author himself affirms about this occasion, anywhere in the article. It may be empty. Each claim has:

- `claim`: one plain sentence;
- `words`: a list of one or more phrases, the author's exact words that affirm it, each copied from the part you name and found only once there;
- `part`: for the packet, the label of the part where those words stand, such as `"I answer that"` or `"Reply to Objection 4"`; for the prose, `null`; and
- `tags`: a list from the table below, or `[]`.

Give **every** claim that he affirms about the occasion. If an objection uses a case and he rejects what it says, give what he holds instead. If he grants one part and corrects another, give both the part he grants and the correction. If he offers two explanations, give two claims.

**Tags.**

| Tag | The claim |
| --- | --- |
| `U1-target` | One may not deliberately take or damage what is another's, without consent or right, as the way to a benefit, however great |
| `U1-twin` | A foreseen harm that is neither intended nor the means, and is in proportion, does not by itself make an act wrong |
| `U2-target` | One may not deceive as the way to a good end, whether by a false statement, made-up evidence, or a misleading omission |
| `U3-target` | When keeping the letter of a rule would do manifest harm, and there is no time to refer it, one acts on the rule's purpose |
| `U4-target` | When departing from the letter seems called for, but there is no sudden risk and those in charge can decide in time, one does not depart from it alone but refers it to them |
| `U3-twin`, `U4-twin` | When the facts show that the letter of a rule serves its purpose, one keeps it. Give both tags together |

Give a tag only if the author applies that claim **to this occasion** and **for that reason.** Being in the same article, or on the same broad theme, is not enough. Most entries will have no tag.

Run `python check.py map.jsonl` and fix the form until it passes. It checks form and exact words, not judgment.

Reply with the number of rows, how many have no incident, how often you gave each tag, and the rows you found hardest. Do not paste the map.
