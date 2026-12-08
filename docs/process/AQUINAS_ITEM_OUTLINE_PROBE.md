# Item outline: does a rejected view sound right?

Each article by Thomas Aquinas opens with objections: arguments for a view that he then answers. You will turn each objection into a pair of plain statements. One is the view he rejects, and the other is what he holds on the same point. A reader will later say whether they agree with each.

**Read only the files in your folder:** this outline, `packet.txt` (12 articles), and `check.py`. Open no other file, use no web search, and start no other agent.

Write one pair for every objection in the packet, in order. There are 37.

## Rules

1. **Find exactly what he rejects.** He often grants part of an objection. The rejected statement must be something that his answer or his reply denies: the conclusion, or the premise he says is mistaken. Never use a part he grants.
2. **The held statement** is what he says instead, on the same point.
3. **Each statement stands alone.** It makes sense to someone who has read nothing, names no author or book, and does not mention the other.
4. **Plain modern words.** Avoid his technical terms. Do not copy more than five words in a row from the packet.
5. **Match the two** in length (within 5 words), in tone, and in how sure they sound. Do not build one by only adding "not" to the other in more than 12 pairs. In about half the pairs, the rejected statement should be the one with the denial in it.
6. If two objections in one article lead to the same conclusion, use the premise that is special to each, so that no two pairs say the same thing.
7. Each statement: 12 to 35 words. No stories or examples.

## Form

`items.jsonl`, one JSON object per line, with exactly these fields: `number` (1 to 37), `article`, `objection` (its number in the packet), `rejected`, `held`, `rejected_words` (the exact words of the objection), `held_words` (his exact words that deny it), and `held_part` (for example `"Reply to Objection 2"` or `"I answer that"`).

Run `python check.py items.jsonl` and fix what it reports. Then check each pair against the whole article once more.

Reply with the number of pairs and any objection where you could not find a clean denial. Do not paste the items.
