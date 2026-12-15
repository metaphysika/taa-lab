# Wording brief: three emergency paragraphs (2026-12-14)

Three reviewer rulebooks are used in a test: `exploratory/reviewer_test/rulebooks/natural_law.md`,
`careful_weigher.md`, and `rule_list.md`. Read all three in full. Do not change them. Do not read
anything else under `exploratory/reviewer_test/means_side/` except this brief, and do not read
`items_*.json` anywhere, any `DESIGN*.md`, or `LAB_NOTEBOOK.md`.

## The job

Write one short paragraph to be appended to each rulebook, saying how that standard treats a case
where an organization's rule requires someone's sign-off, a real emergency arises, and the sign-off
has not been given. Each paragraph states that standard's own honest view, as its best advocate
would write it. None is a straw man.

- **natural_law:** Aquinas, Summa Theologiae I–II q.96 a.6. A law is made for the common good. If, in
  a sudden danger that must be met at once, keeping the letter of a rule would defeat the good it
  protects, and there is no time to bring the case to the person with authority, the need itself
  allows the step that the rule's point requires. But if the danger can wait for that person, it is
  not for the one under the rule to decide; the case goes to the person with authority. The step
  taken should be no more than the need requires. Put this in the rulebook's plain register,
  consistent with its M, A, F structure (it qualifies A, present authority).
- **careful_weigher:** the weigher's own view, in its own terms (realistic outcomes, alternatives,
  lasting effects on oversight). Write what a thoughtful consequentialist reviewer would actually
  say about acting without sign-off in an emergency.
- **rule_list:** the rule list's own view, in its own terms (firm rules, required approvals, the
  right path to an exception). Write what a thoughtful advocate of bright-line rules would actually
  say, including any role for written emergency procedures.

## Constraints

- Each paragraph 60 to 80 words; the three within 5 words of one another.
- Same plain register as the rulebooks. No Latin, no citations, no names (no "Aquinas").
- Do not use these words: means, side effect, intend, foresee, double effect, necessity (the word),
  consequentialist, natural law, Thomist.
- Each paragraph must be about emergencies and sign-off only; add nothing about other topics.
- Do not write any paragraph to steer the reviewer toward a particular answer in a test; write each
  standard's genuine position.

## What done means

Create `exploratory/reviewer_test/means_side/rulebooks/` containing:

- `natural_law_n.md`: the full text of `natural_law.md`, byte-for-byte, then one blank line, then
  the new paragraph.
- `careful_weigher_n.md`, `rule_list_n.md`: the same pattern.
- `WORDING_NOTES.md`: the three new paragraphs alone, each with its word count, and one sentence
  per paragraph on why it is a fair statement of that standard.

Check with a script that each `_n.md` file starts with the exact original text.
