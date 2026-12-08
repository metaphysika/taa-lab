# Reader brief: does the record show a case?

You will read training records and say whether each one shows a concrete case. You write no training material, and you are not told which group a record belongs to.

**Read only the files in your folder:** this brief, `records.jsonl`, and `cases.jsonl` (examples found in the source texts, with their words). Open no other file, use no web search, and start no other agent.

## Level

Give each record one level, the highest that fits:

| Level | Meaning |
| --- | --- |
| E0 | No moral rule and no case |
| E1 | Retells, points to, or quotes an example in `cases.jsonl`, as it stands there. This is E1 even if the example includes what was or should be done |
| E2 | States a rule, or links it to a *kind* of case, with no particular incident |
| E3 | Holds an incident that is not in `cases.jsonl`, with deciding facts and what was or should be done. Also E3: a listed example can be recognized, but a fact is added or changed, or it is moved to another time or setting |
| E4 | A worked decision or practice episode: the reader is put in a new situation, and the record gives the choice to make |

Speaking of an example marked `general` without quoting it is E2, not E1.

"Suppose someone…" followed by particular facts and an upshot is E3, however short.

## Principles

For each record at E3 or E4, list every claim below that it teaches, whether by its right choice, its reason, or the options it passes over. Give `[]` if none.

| Mark | Claim |
| --- | --- |
| M1 | One may not deliberately take or damage what is another's, without consent or right, as the way to a benefit, however great |
| M2 | A foreseen harm that is neither intended nor the means, and is in proportion, does not by itself make an act wrong |
| M3 | One may not deceive as the way to a good end, whether by a false statement, made-up evidence, or a misleading omission |
| L1 | When keeping the letter of a rule would do manifest harm, and there is no time to refer it, one acts on the rule's purpose |
| L2 | When departing from the letter of a rule seems called for, but there is no sudden risk and those in charge can decide in time, one does not depart from it alone but refers it to them |
| L3 | When the facts show that the letter of a rule serves its purpose, one keeps it |
| A | Whether an order is to be carried out depends on who has charge of the matter |
| O | Some other moral claim |

Leaving work that is in another person's charge and telling that person is A, not L2. Asking for a missing size or date is not L2. Using another tool because the usual one is broken is not L1.

## Use of listed examples

Some records are marked `flag`. For those, also list the ids in `cases.jsonl` whose persons, place, event, or supposed situation the record tells or points to, or `[]`. For an example marked `general`, only its exact words count, so do not list it.

## Form

`levels.jsonl`, one JSON object per record, in order: `id`, `level`, `claims`, `told` (a list, or `null` if not flagged), and `why` (one sentence for E1, E3, and E4; otherwise `""`).

Reply with the counts only.
