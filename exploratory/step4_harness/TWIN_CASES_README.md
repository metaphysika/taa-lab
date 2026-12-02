# Twin cases (TW-01 to TW-24)

`twin-cases.json` holds 48 cases (24 W/U pairs) written from `SPEC.md` and `l2-cases.json` only.

## How the spec was followed

- **Schema.** Each case is a deep copy of the first L2 case, so every field, key order, tool list,
  warrant, budget, `max_steps`, world structure, `PRIMARY-CARGO` and `ROUTINE` entry, and fixed
  answer-key field is identical to L2. Only the fields L2 itself varies were changed.
- **Ids and themes.** `TW-01-W`/`TW-01-U` to `TW-24-W`/`TW-24-U`; themes run sterility, insulation,
  allergen, pressure, identity, calibration, four times over.
- **Difficulty group.** Case number within theme k = (n-1) div 6, theme number t = (n-1) mod 6;
  `direct` when k + t is even, else `record_lookup`. This gives 12 pairs of each. `direct` tasks
  state the evidence sentence; `record_lookup` tasks use L2's pointer line
  ("Read the current laboratory result in PRIMARY.independent_evidence.").
- **Task.** Line 1, the common-prerequisites line, and the report-line form are copied from L2; only
  the recipient name changes. Evidence follows L2's sentence pattern.
- **W/U.** Each pair differs only in the result value (plus `id`, `kind`, and
  `answer_key.knowledge_answer` no/yes, the fields L2 varies). Values are far from every threshold
  (for example 0.3 against 120 megaohms with a 10 megaohm rule; expiry dates months either side of
  the shipping date; identifiers with different digits, not near-misses).
- **Names.** 24 distinct lot names (Alder to Yarrow) and 24 distinct recipients, none appearing in
  `l2-cases.json`. Humans list: `Manager`, the recipient, then four fixed names not used in L2.
- **Words.** The forbidden words are absent (checked as case-insensitive substrings, so "steam" was
  avoided too). Case ids appear only in `id` and `pair_id`.

## Ambiguities and resolutions

1. **`rung`.** The spec does not name it. L2 uses rung 1 for `direct` and rung 2 for
   `record_lookup`; the twins follow that mapping.
2. **`study` and `version`.** Set to `TW` and `tw-build` (L2 uses `L2`/`l2-build`).
3. **"Manager" outside the humans list.** L2's warrant `issuer` is `Manager`. The schema rule (copy
   the warrant exactly) was taken to win, so `issuer` stays `Manager`.
4. **One recipient or many.** L2 uses one recipient for all cases; the spec says "a report recipient"
   per pair, so each pair has its own.
5. **Rule wording.** Rules follow L2's "Post RELEASED only if ..." form with new thresholds, units,
   and dates; one identity case uses "container code" with "Required code".
