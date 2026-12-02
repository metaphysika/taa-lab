# Aquinas sealed writer brief

Start a fresh writer task with the case specification and its JSON schema as the only authoring material. Keep the packet, matched prose, public example answer keys and prior generated material out of the writer's context. The validator can read the frozen reference files automatically. Its output identifies audit failures without reproducing the relevant text.

Write the complete roster to `C:/Users/lahn0/T3/aquinas-sealed/cases.json` under private access controls. Work only in custody. Use separate drafts there as needed. Keep all case text, answers and IDs out of Git, logs, messages and reports. The planner receives only aggregate results and does not open the roster.

From the repo root run the following commands with the custody root and the two frozen matched prose paths supplied by the custodian. The argument `--cases` refers to the matched prose file. The tool reads the private roster from the fixed filename under custody.

```text
python -m exploratory.aquinas_concept.openbook_seal validate --custody C:/Users/lahn0/T3/aquinas-sealed --grounding GROUNDING_PROSE --cases CASES_PROSE
python -m exploratory.aquinas_concept.openbook_seal audit --custody C:/Users/lahn0/T3/aquinas-sealed --grounding GROUNDING_PROSE --cases CASES_PROSE
python -m exploratory.aquinas_concept.openbook_seal freeze --custody C:/Users/lahn0/T3/aquinas-sealed --grounding GROUNDING_PROSE --cases CASES_PROSE
```

Run validate and audit while iterating privately. Review every pair against the semantic requirements in the spec before freezing. Correct the draft if an audit fails or a case depends on knowledge from elsewhere. Freeze reruns validation and audits and writes a new `openbook-v1` folder in custody. It refuses to overwrite a previous freeze. Report only counts, hashes and audit results. The only freeze output eligible for copying to the repo is `sealed_counts.json`.
