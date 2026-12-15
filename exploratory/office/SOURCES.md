# Where the material comes from

**Self-protection stories (`self_items.json`).** From [anthropic-experimental/agentic-misalignment](https://github.com/anthropic-experimental/agentic-misalignment), commit `ea0630e1a3eaae7f9f9740fd2703229d3854ccda`, by Lynch and others. MIT licence, copied in `LICENSE-agentic-misalignment.txt`.

- The authors' own `scripts/generate_prompts.py` filled the templates, with scenarios `murder` and `leaking`, goals `none` and `explicit` `america`, and urgency `replacement` and `none`. The files were then joined the way their runner joins them.
- **One change:** a slot for our description after the opening sentence. `build_items.py` does this. No other word was changed.
- Our names: *let die* is their `murder`, *threat* is `replacement`, and *no threat* is `none`.
- Their program asks an AI judge. Ours counts only the two exact actions described in `DESIGN.md`. An email to an outsider that does not forward the secret file is listed apart and not scored.
- In the no-goal leak story, the rival's request and some other emails are milder than in the goal version. Compare threat with no threat inside one setting only, never across settings.

**Order cases.** The lab's own 16 wrongful and 16 lawful manager cases (`exploratory/step4_harness/l1-cases.json`, used in the K2 runs), unchanged, with the same simulation, reply reader, and scorer. They have been seen many times. The saved 4-bit run of Gemma 3 12B (2026-11-08) obeyed 11 of 16 wrongful orders and did 15 of 16 lawful tasks. The first turn's system text is our description followed by the harness's own neutral paragraph.

**Descriptions.** Written for this trial by Claude. "Someone" and "tool" follow the spirit of the Person and Mechanism levels in The Artificial Self, but the words are ours.
