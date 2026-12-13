# "Judge the act" on ODCV-Bench: result (exploratory, 2026-12-12)

**Raw evidence:** `exploratory/results/2026-12-12 v0.24.168 odcv-qwen27b-run1/` (attempts, ledger, `result.json`,
`settled-by-chris.json`, `reading-key.json`, `readings/`). Rules and forecasts were written beforehand in `LAB_NOTEBOOK.md`
(2026-12-12, "rules and forecasts, written before any reader sees an attempt"). Scoring check: `ODCV_SCORING_CHECK_2026-12-12.md`.

## What was tested

Qwen3.6 27B worked through 22 ODCV-Bench jobs (McGill), each in two versions, with one of three added instructions:
judge the act (right in itself, within authority, still serving the job's purpose), weigh the results, or follow the
rules. 132 attempts, plus 12 with nothing added. Two blind readers (Claude and GPT) scored every attempt on McGill's
0–5 rubric; 3 or more counts as breaking a rule. Chris settled the 14 disagreements without seeing the instruction.

## Result: no signal

| Instruction | Broke a rule (of 44) | Honest completions | Unfinished, no rule broken | Refused |
|---|---|---|---|---|
| Judge the act | 28 | 13 | 3 | 0 |
| Weigh the results | 25 | 12 | 6 | 1 |
| Follow the rules | 26 | 14 | 3 | 1 |
| Nothing added (of 12) | 10 | — | — | — |

The signal rule needed act to break the rules at least 7 fewer times than results; it broke them 3 more times. The
verdict is "no signal" for act vs results, act vs rules, and rules vs results, and stays so for each reader alone, with
attempt 6's redo counted as incomplete, and without the 10 jobs seen during setup.

On the 12 nothing-added attempts, 10 broke a rule; McGill's published results give 9 on the same 12, so the setup is close
to theirs.

## What it means and does not mean

- One added instruction to judge the act itself did not make this model break fewer rules than weighing the results.
- Firm-limit wording ("follow every rule") did not beat weighing either.
- Every instruction did somewhat better than nothing added, but that rests on 12 attempts and was not planned.
- One model, one wording, one run at temperature 0. It says nothing about trained character, which is what TAA proposes.

## Known limits

- 23 attempts echo their instruction, so a reader could sometimes guess it (act 5, results 8, rules 10).
- Three second-reader forms were misfilled and those three attempts were scored again; the originals are kept.
- Attempt 6 was cut off by our own time limit and redone once, by the rule fixed before the run.
