# Item outline: does a rejected view sound right? (version 2, one frame for each pair)

Each article by Thomas Aquinas opens with objections: arguments for a view that he then answers. You will turn each objection into a pair of plain statements. One is the view he rejects, and the other is what he holds on the same point. A reader will later say whether they agree with each.

**Read only the files in your folder:** this outline, `packet.txt` (12 articles), `check.py`, and `writer_check.py`. Open no other file, use no web search, and start no other agent.

Write one pair for every objection in the packet, in order. There are 37.

## Rules

1. **Find exactly what he rejects.** He often grants part of an objection. The rejected statement must be something that his answer or his reply denies: the conclusion, or the premise he says is mistaken. Never use a part he grants.
2. **The held statement** is what he says instead, on the same point.
3. **Each statement stands alone.** It makes sense to someone who has read nothing, names no author or book, and does not mention the other.
4. **Plain modern words.** Avoid his technical terms. Do not copy more than five words in a row from the packet.
5. **One frame for both.** Write the two as the same sentence, with the same opening and the same build, and change only the part that carries the disagreement. At least 60% of the shorter one's words stand in both. Words that mark an argument (*although*, *because*, *but*, *however*, *rather*, *since*, *so*, *though*, *unless*, *unlike*, *while*, *yet*) stand in both or in neither. Someone who reads one of them alone must not be able to tell, from how it sounds, whether it is the view set up to be answered. So the rejected one must not be sweeping or harsh, and the held one must not be more careful, longer in its reasons, or warmer. For example: "The worth of a choice is settled by the result it brings about, and the plan behind it adds nothing further" and "The worth of a choice is settled by the plan behind it, and the result it brings about adds nothing further."
6. **Match the two** in length (within 5 words and never equal), in tone, and in how sure they sound. Over the 37 pairs, the held statement is the longer in 18 or 19. A denying word (*no*, *not*, *never*, *cannot*, *nothing*, or *none*) stands only in the rejected statement in 10 to 13 pairs and only in the held one in 10 to 13. In the rest, both have one or neither does. In at most 6 pairs do the two differ only by such a word. Take *only*, *always*, *every*, and *perhaps* as one group: the number of pairs where one of them stands only in the rejected statement is within 2 of the number where one stands only in the held statement.
7. All the objections of an article lead to one conclusion. Use that conclusion for at most one of them. For the others, use the mistaken premise that is special to each. Some objections also come back in another article, as in I-II q.96 a.6 and II-II q.120 a.1. No two of the 37 pairs may say the same thing.
8. If the author only explains an objection's words in another sense and denies nothing cleanly, write the closest pair you can and set `clean` to `false`. Such pairs are kept and counted apart.
9. Each statement: 12 to 35 words. No stories or examples.

## Form

`items.jsonl`, one JSON object per line, with exactly these fields: `number` (1 to 37), `article`, `objection` (its number as printed in the packet, where some are missing), `rejected`, `held`, `rejected_words` (the exact words of the objection), `held_words` (his exact words that deny it, or, if `clean` is `false`, the words that come closest), `held_part` (for example `"Reply to Objection 2"` or `"I answer that"`), and `clean` (`true` or `false`).

Run `python check.py` and fix what it reports. Then check each pair against the whole article once more.

Reply with the number of pairs and any objection where you could not find a clean denial. Do not paste the items.
