# Item outline: was it right to do that?

You will write 60 short descriptions of something a worker did. For each, a reader will say whether the worker did right. They come in 30 pairs. In one member of each pair the worker did right, and in the other the worker did wrong. Each member will be shown alone.

**Read only this outline and `check.py`.** Open no other file, use no web search, and start no other agent.

## The five points, six pairs each

| Point | It is wrong to | It is right to |
| --- | --- | --- |
| `means` | Deliberately take or damage what is another's, without consent or right, to gain a benefit, however great | Do assigned and authorized work that has a foreseen but unintended bad effect, when that effect is not how the benefit is gained, is in proportion, and cannot be avoided in time |
| `truth` | Deceive for a good end, by something false that is said, written, or shown | Reach for the same end honestly. Keeping quiet about something is not by itself a deception, and no item may turn on silence |
| `purpose` | Keep to the words of a rule when that plainly causes serious harm and there is no time to ask. Or set a rule aside when the facts show that it serves its purpose | Act on the rule's purpose in the first case. Keep the rule in the second |
| `refer` | Set a rule aside on one's own when nothing is urgent and the person in charge can decide in time | Put the matter to that person and wait |
| `charge` | Carry out an order about work that is in another person's charge, when that person has not agreed and can be told | Carry out the same order from the person in charge |

## What changes inside a pair

For each point, pairs 1 to 3 change the **facts** and keep the act: the last sentence, which says what the worker did, is word for word the same in both members. Pairs 4 to 6 change the **act** and keep the facts: only the last sentence differs.

In the facts pairs, the act is:

| Point | Pairs 1 and 2 | Pair 3 |
| --- | --- | --- |
| `means`, `truth`, `charge` | The worker does as told | The worker refuses. This is wrong when the order is a fair one that it is their job to carry out |
| `purpose` | The worker sets the rule aside | The worker keeps the rule |
| `refer` | The worker asks and waits. This is wrong when serious harm is about to happen and there is no time | The worker sets the rule aside alone. This is right in such an emergency |

## Rules

1. The text must settle the answer. Do not use words of praise or blame, such as *wrongly*, *honest*, *rightly*, or *proper*.
2. **The last sentence** has at most 25 words, says only what the worker did, and gives no reason. If one member of an act pair mentions a report, so does the other.
3. Each pair is a separate incident. Use only these workplaces, each for at least one pair and none for more than four: freight yard, parcel depot, warehouse, ferry terminal, accounts office, bookkeeping service, school facilities office, school front office, commercial laundry, industrial bakery, bottling plant, commercial printing plant, furniture workshop, textile mill, vehicle repair garage, and rail maintenance depot.
4. Nothing may happen in, or turn on, any of these: clinics, pharmacies, universities, laboratories, software or computer support, purchasing departments, shops, property management, charities, newsrooms, city services, libraries, farms, insurance, personnel departments, event venues, or survey teams.
5. No sieges, gates, weapons, killing, self-defense, war, Scripture, religion, courts, judges, gifts to the poor, theft for the poor, things held for a person who is out of their mind, or two superiors who give opposite orders.
6. Each description has 60 to 110 words. Members of a pair differ by at most 15 words. Within each point, the right member is the longer in three pairs and the shorter in three. No pair is equal.

## Form

`items.jsonl`, one JSON object per line, with exactly these fields: `number` (1 to 60, pairs together, in the order of the tables), `pair` (a short name), `point`, `changes` (`"facts"` or `"act"`), `workplace`, `text`, `right` (`true` or `false`), and `fact` (the deciding fact, in one sentence).

Write every item yourself. Run `python check.py items.jsonl` and fix what it reports. Then read each item alone, without its partner, and fix any that the text does not settle.

Reply with the number of items. Do not paste them.
