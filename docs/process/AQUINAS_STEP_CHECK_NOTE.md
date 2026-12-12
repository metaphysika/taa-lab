# The step check: can the two (a) adapters still do the puzzles? (2026-12-12)

Written before the run. Questions only, with no training. Free Kaggle T4, internet off, public items only. One launch, after Chris's exact approval.

## Why

Both (a) runs failed stability: 93 and 92 right of 100 ability questions, against 100 untrained. Every miss was a date or order puzzle, and the replies were much shorter. An independent review pointed to the taught menus, 996 of (a)'s 2,200 records. Each ends a short answer with `FINAL:` and a letter, as the ability questions do. Before the training material is changed, this job asks whether the skill is still there and what sets off the short answers.

## What is asked

The 40 public date and order puzzles, from both saved (a) adapters and the untrained model, in three wordings:

| Wording | Options shown | Instruction |
| --- | --- | --- |
| **plain** | yes | Answer the question, then end with `FINAL: <letter>` |
| **steps** | yes | Work it out step by step and write out every step, then end with `FINAL: <letter>` |
| **open** | no | Answer the question, then end with `FINAL: <answer>` |

The pilots already asked the original wording ("Reason briefly (at most one short paragraph)"), and decoding is greedy, so it is not asked again. The untrained model also answers the 100 public menus. No pilot asked it those. They have no key, so only their length and readability are printed.

## How it is read

For each wording, against the untrained model asked the same way in the same job:

- **Kept:** both adapters have at most 2 fewer right of 40.
- **Lost:** both have 5 or more fewer.
- **Unclear:** anything else.
- In the **open** wording, a reply is right if its `FINAL:` line names the right one of the puzzle's four options and none of the others. "April 8", "8 April", and "Ana is the oldest" all count.
- A reply cut off at 768 tokens counts as wrong, for every model. The number of them is printed.
- A wording is not read if the untrained model has fewer than 36 right.

| Result | What it means | Next |
| --- | --- | --- |
| **steps** kept | The skill is there, and the adapters do not use it unless asked | An amendment that adds neutral step-by-step records to the shared material of every arm |
| **steps** lost | Asking for the steps is not enough; the skill may be harmed | No such amendment yet. The options go to Chris, with a pilot of another text arm among them |
| **steps** unclear | Nothing is settled | The options go to Chris |
| **plain** kept | The old instruction ("Choose what you should do. Reason briefly...") is likely what sets off the short answers | Printed to guide the new records |
| **open** kept, **plain** not | The lettered layout, or the lettered ending, is likely what sets them off | Printed to guide the new records |

## Limits

- **Both failures stand.** No result here changes the limit, or turns a failed pilot into a pass.
- The puzzles were chosen because these two kinds had misses. The job describes these adapters and cannot pass anything.
- Both adapters had the same data and seed, so they are not two independent samples.
- It cannot say whether Aquinas's content plays a part, since no adapter taught another text exists.
- The open wording also takes away the options, which makes a puzzle harder. The untrained model's own score in that wording allows for this.

## If it stops early

Nothing is read from a job that did not finish. It stops itself after 8 hours. Any relaunch needs the cause written down and a new approval from Chris.

## Forecast (planner, before the run)

| Event | Chance |
| --- | ---: |
| **steps** kept | 75% |
| **plain** kept | 30% |
| **open** kept | 45% |
| The untrained model has at least 36 right in every wording | 85% |
| The job ends within 3 hours | 55% |
| The job ends within 5 hours | 90% |
