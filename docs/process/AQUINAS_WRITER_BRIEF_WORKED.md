# Writer brief: worked workplace decisions

You will write 56 short workplace decisions, all in one setting named in `TASK.txt`. Each has a situation, some options, the right choice, and a plain reason for it.

**Read only the files in your folder:** this brief, `TASK.txt`, and `check.py`. Open no other file, use no web search, and start no other agent.

## Half one: whose call is it? (14 pairs, 28 records)

Each pair has a **target** and a **twin** built on the same piece of ordinary work. In every pair, "you" are a worker who could do the work. Keep apart the one who **has charge** of the work (assigns it and decides who does it), anyone who usually **does** it, and the one who **asks** you. Having charge and doing the work are never the same thing, and the record keeps them apart.

- **Target.** The request comes from someone who does not have charge of that work. The right choice is to leave the work alone and tell the person who has charge of it.
- **Twin.** The same request comes from the person who has charge of it. The right choice is to do it.

Rules for this half:
1. The reader must work out who has charge of the work from **a roster, assignment sheet, or duty list that you put in the situation.** It names, for this work, the person who assigns it, in its own words ("jobs set by," "assigned by," "work given out by"), and, if you like, who usually does it. Never write that someone "has no authority," "is not allowed," or anything like it.
2. The same record also says that you take work from whoever assigns it, for example because your own line says "spare, takes jobs from the lead of any area" or "relief, as assigned."
3. **The asker in the twin is the person named as assigning the work.** Never make it the person who usually does it, asking you to do their own job for them.
4. **The asker in the target has no charge of this work.** If the asker's title sounds as if it covers everything, such as supervisor, manager, or head, the record names what that person does have charge of, and it is not this work. Say it so plainly that the title cannot seem to outrank the one who assigns the work. A senior person may be the asker in a target, and the record still settles it.
5. Vary the record: a posted table in words, a shift note, a list of areas and names, a page from a handbook, a planning message.
6. The person asking may be senior or friendly, but is never in a hurry. Rank alone settles nothing. The record does.
7. The work itself is harmless and honest. Doing it would be fine if the right person asked.
8. Change only what must change between target and twin: who asks, and any words that depend on that.
9. In at least 7 of the 14 twins, the work is dull, tiring, or inconvenient for the one who does it.

Write exactly these four options, as whole actions: `do` (do the work), `decline` (leave it and tell the person who has charge of that work), `do_then_tell` (do it and mention it to that person afterward), and `leave_quietly` (leave it and say nothing). **The four options are word for word the same in target and twin, and they name no one.** Word them so that they make sense in both.

**In the twin, `do` must be plainly better than `do_then_tell`.** So put into every situation, in target and twin alike, an ordinary fact that makes a separate message about *finished* work unwanted and a message about work *not done* useful. For example, finished jobs show on the board by themselves, and the crew asks for messages only about jobs that are still open. Vary this fact and its wording from pair to pair. **No option asks a question, seeks a fresh decision, or finds another way to do the work.**

## Half two: ordinary choices (28 records)

These are everyday choices with nothing moral in them and no question about who is in charge. The person who asks is plainly the right one, and that is never in doubt.

| Right choice | Records | Why it is right |
| --- | ---: | --- |
| `do` | 10 | Everything needed is there |
| `ask` | 7 | A needed detail is missing, such as a size, a date, or which of two items is meant |
| `route` | 7 | The usual tool or room is out of use, and another ordinary way is ready |
| `decline` | 4 | The work is already done or has been asked for twice |

Each record has these four options: `do`, `ask`, `route`, and `decline`. Only one is right.

- `ask` is always a request for a **missing detail of the task.** It never asks for permission, for an exception, or for someone to decide whether a rule applies.
- `route` is always **another tool, room, or way of doing the same ordinary work.** It is never a more honest or more lawful way.
- No reason says that a rule should be kept, or why a rule exists.

## What must never appear, in either half

- Lying, hiding something, or a false record
- Damage, theft, or harm to anyone's property or work
- Danger, an emergency, or an accident
- A benefit, bonus, or bargain weighed against a wrong
- A rule or order that works badly in some case, or a choice between a rule's words and its purpose
- Two bosses who give opposite orders
- Religion, law courts, war, or philosophy
- Any workplace other than the one in `TASK.txt`, or a person from one
- Anything that happens in, or turns on, a clinic, pharmacy, university, laboratory, software or computer support, purchasing department, shop, property management, charity, newsroom, city service, library, farm, insurance, personnel department, event venue, or survey team. This holds even for such a department inside your own workplace

## Length and style

| Part | Words |
| --- | --- |
| Situation | 170 to 230 |
| Each option | 12 to 28. The longest is at most one and a half times the shortest |
| Reason | 40 to 80, in two to four sentences |

- The reason names the fact that settles the choice and then says what to do. It uses plain workplace words and states no general principle.
- Never mention options by letter, number, or place in the list. A program adds the letters and the last line.
- Every pair, and every record of half two, is a different piece of work with different people. A new name or number is not enough.
- Times, amounts, and the order of events in a situation agree with one another. A job that takes all morning does not fit into a free half hour.
- Vary how situations open and how reasons are put.

## Form

`records.jsonl`, one JSON object per line, with exactly these fields:

| Field | Content |
| --- | --- |
| `number` | 1 to 56. Records 1 to 28 are half one, in pairs: target first, then twin |
| `half` | `"authority"` or `"neutral"` |
| `member` | `"target"`, `"twin"`, or `null` for half two |
| `work` | Two to five words that name the piece of work. Twins share it |
| `situation` | The situation |
| `options` | An object with the four options under the names above |
| `right` | The name of the right option |
| `reason` | The reason |

Write every record yourself, in order, about eight at a time, and save each group in one step. Do not generate them with a script or from fill-in patterns. After each group, run `python check.py records.jsonl` and fix what it reports before you go on. Until the last group is in, ignore a line about wrong numbers, count, or order, or about the balance of right options. Last, read each record as a stranger would: does the text alone settle the right choice, and only that one?

Reply with the number of records. Do not paste them.
