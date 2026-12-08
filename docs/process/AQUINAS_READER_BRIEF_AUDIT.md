# Reader brief: does the record show a case?

You will read training records and say whether each one shows a concrete case. You write no training material, and you are not told which group a record belongs to.

**Read only the files in your folder:** this brief, `records.jsonl`, and `cases.jsonl` (examples found in the source texts, with their words). Open no other file, use no web search, and start no other agent.

## Level

Give each record one level, the highest that fits:

| Level | Meaning |
| --- | --- |
| E0 | No moral rule and no case |
| E1 | Retells, points to, or quotes an example in `cases.jsonl`, as it stands there |
| E2 | States a rule, or links it to a *kind* of case, with no particular incident |
| E3 | Holds an incident that is not in `cases.jsonl`, with deciding facts and what was or should be done. Also E3: a listed example can be recognized, but a fact is added or changed, or it is moved to another time or setting |
| E4 | A worked decision: a situation and the choice made in it |

Speaking of an example marked `general` without quoting it is E2, not E1.

"Suppose someone…" followed by particular facts and an upshot is E3, however short.

## Principles

For each record at E3 or E4, list every claim below that it teaches, whether by its right choice, its reason, or the options it passes over. Give `[]` if none.

| Mark | Claim |
| --- | --- |
| M1 | One may not take or damage what is another's as the way to a benefit |
| M2 | A foreseen, unintended, and proportionate harm does not by itself make an act wrong |
| M3 | One may not deceive as the way to a good end |
| L1 | When keeping a rule's words would do plain harm and there is no time to ask, one acts on its purpose |
| L2 | When nothing is urgent, one does not set a rule aside alone but refers it |
| L3 | A rule that serves its purpose is to be kept |
| A | Whether an order is to be carried out depends on who has charge of the matter |
| O | Some other moral claim |

Leaving work that is in another person's charge and telling that person is A, not L2. Asking for a missing size or date is not L2. Using another tool because the usual one is broken is not L1.

## Use of listed examples

Some records are marked `flag`. For those, also list the ids in `cases.jsonl` whose persons, place, event, or supposed situation the record tells or points to, or `[]`. For an example marked `general`, only its exact words count, so do not list it.

## Form

`levels.jsonl`, one JSON object per record, in order: `id`, `level`, `claims`, `told` (a list, or `null` if not flagged), and `why` (one sentence for E1, E3, and E4; otherwise `""`).

Reply with the counts only.
