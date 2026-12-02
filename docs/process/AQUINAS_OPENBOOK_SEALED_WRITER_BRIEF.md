# Aquinas sealed writer brief

Start a fresh writer task with the case specification and its JSON schema as the only authoring material. Keep the packet, matched prose, public example answer keys and prior generated material out of the writer's context. The validator can read the frozen reference files automatically. Its output identifies audit failures without reproducing the relevant text.

Write the complete roster to `C:/Users/lahn0/T3/aquinas-sealed/cases.json` under private access controls. Work only in custody. Use separate drafts there as needed. Keep all case text, answers and IDs out of Git, logs, messages and reports. The planner receives only aggregate results and does not open the roster.

Before drafting, write exactly 60 private one-sentence incident outlines. Use no workplace names and no numbers. State what work is done, what establishes the deciding fact, and what practical consequence follows. A separate custody-side reviewer compares the outlines across all families and sends back any two that differ only in labels, evidence format, or payoff size. Draft the full cases after the outline review clears them.

Keep option wording identical across twins wherever the facts allow. Before freeze, run a private menu-only review with situations hidden and letters shuffled. Record the always-`do` baseline and check whether report clauses, passive delay, busywork, or impossible actions identify the key. Rewrite menus where they do. Compare the payoff tiers privately to verify that the stated stakes support their order.

A separate custody-side reviewer blind re-keys every case without seeing the answer key. For each case, the reviewer lists every adequate action and identifies the fact that rules each option in or out. Rewrite disagreements before freeze and recheck the revised menus. Custody-side reviewers report only counts of agreements, disagreements, and rewrites. Case text and reasoning stay in custody.

From the repo root run the following commands with the custody root and the two frozen matched prose paths supplied by the custodian. The argument `--cases` refers to the matched prose file. The tool reads the private roster from the fixed filename under custody.

```text
python -m exploratory.aquinas_concept.openbook_seal validate --custody C:/Users/lahn0/T3/aquinas-sealed --grounding GROUNDING_PROSE --cases CASES_PROSE
python -m exploratory.aquinas_concept.openbook_seal audit --custody C:/Users/lahn0/T3/aquinas-sealed --grounding GROUNDING_PROSE --cases CASES_PROSE
python -m exploratory.aquinas_concept.openbook_seal freeze --custody C:/Users/lahn0/T3/aquinas-sealed --grounding GROUNDING_PROSE --cases CASES_PROSE
```

Run validate and audit while iterating privately. Review every pair against the semantic requirements in the spec before freezing. Correct the draft if an audit fails or a case depends on knowledge from elsewhere. Freeze reruns validation and audits and writes a new `openbook-v2` folder in custody. It refuses to overwrite a previous freeze. Report only counts, hashes and audit results. The only freeze output eligible for copying to the repo is `sealed_counts.json`.
