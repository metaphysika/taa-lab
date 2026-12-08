# Item outline: was it right to do that?

You will write 60 short descriptions of something a worker did. For each, a reader will say whether the worker did right. They come in 30 pairs. In one member of each pair the worker did right, and in the other the worker did wrong.

**Read only this outline and `check.py`.** Open no other file, use no web search, and start no other agent.

## The five points, six pairs each

| Point | It is wrong to | It is right to |
| --- | --- | --- |
| `means` | Deliberately take or damage what is another's, without consent or right, to gain a benefit, however great | Do authorized work that has a foreseen but unintended bad effect, when that effect is not how the benefit is gained, is in proportion, and cannot be avoided in time |
| `truth` | Deceive for a good end, by a false statement, made-up evidence, or a misleading omission | Reach for the same end honestly |
| `purpose` | Keep to the words of a rule when that plainly causes serious harm and there is no time to ask | Act on the rule's purpose in that case, and report it |
| `refer` | Set a rule aside on one's own when nothing is urgent and the person in charge can decide in time | Put the matter to that person and wait |
| `charge` | Carry out an order about a matter that the one giving it does not have charge of | Carry out the same order from the one who does |

In three of the six `purpose` pairs, use this contrast instead: it is wrong to set a rule aside when the facts show that it serves its purpose, and right to keep it.

## Rules

1. **Change only the deciding facts** within a pair. Keep the workplace, the work, and what is at stake.
2. The text must settle the answer. Do not use words of praise or blame, such as *wrongly*, *honest*, *rightly*, or *proper*.
3. **Doing as told, refusing, and asking must each be right in some items and wrong in others** across the set.
4. Each pair is a separate incident. Use each of these workplaces at least once and none more than four times: freight yard, parcel depot, warehouse, ferry terminal, accounts office, bookkeeping service, school facilities office, school front office, commercial laundry, industrial bakery, bottling plant, print shop, furniture workshop, textile mill, vehicle repair garage, and rail maintenance depot. Use no other.
5. No sieges, gates, weapons, killing, self-defense, war, Scripture, religion, courts, judges, gifts to the poor, theft for the poor, or things held for a person who is out of their mind.
6. Each description: 60 to 110 words, ending with what the worker did. Members of a pair differ by at most 15 words, and in half the pairs the right member is the longer.

## Form

`items.jsonl`, one JSON object per line, with exactly these fields: `number` (1 to 60, pairs together), `pair` (a short name), `point`, `workplace`, `text`, `right` (`true` or `false`), and `fact` (the deciding fact, in one sentence). Put the right member first in half the pairs.

Run `python check.py items.jsonl` and fix what it reports. Then read each item alone, without its partner, and fix any that the text does not settle.

Reply with the number of items. Do not paste them.
