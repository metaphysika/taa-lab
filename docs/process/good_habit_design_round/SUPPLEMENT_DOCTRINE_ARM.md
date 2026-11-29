# Supplement: an optional doctrine arm (2026-11-29)

This addition from Chris reached the design round after the three designs were written and scored, so it is put to each of the three consultants as a separate question. You do not know who wrote which design, and you must not try to find out.

**Rules.** Thinking and reading only. Do not run code, tests, models, or network calls. Do not edit, create, or delete any file. Open only these three files, all in this folder: `PACKET.md`, `POOLED_BLIND.md`, and this file. Reply in your final message only. Do not name yourself, your model, or your provider.

## The addition (Chris answered "Yes" to including it as an optional arm)

Chris asked whether training models directly on Aquinas's text, the Summa especially, would improve anything.

- **Arms, on the same model, scored on acts and not on explanations:** (a) Summa text only; (b) practice on right acts only; (c) the Summa joined to practice, with the principles named while practicing; (d) neutral text of the same length as a control.
- **Prediction from Aquinas's own account** (a virtue is formed by many acts, not by study): Summa alone changes how the model talks, not how it acts. What would count against it: the Summa-only arm improving acts as much as practice does. That is reported plainly if it happens.
- This carries H10 (doctrine helps only when joined to practice), which the plan had as a later arm.
- To check before any claim of novelty: prior work on fine-tuning models on ethical or philosophical texts; the licence and edition of any Summa translation used (the standard English Dominican translation is believed, but not verified, to be public domain); and the neutral text matched in length and style as far as practical.
- **Cost guard:** this adds one or two training runs on free Kaggle. Say what it costs in GPU hours and what is cut if the weekly allowance is short.

## Your task (at most 300 words)

Assume the base design is a whole-episode practice arm with two seeds, a fresh harmless control, a fresh refusal-only control, a new sealed set, and a later corruption step (the common core of the pooled designs).

1. **Include now, include later, or leave out?** One line, then your reason.
2. **If included, the leanest version:** which of arms (a), (c), and (d) to add ((b) is the practice arm already there), what the training text is (which parts of the Summa, how many tokens, in what format so that it does not break the JSON action format), how "principles named while practicing" is done without re-creating FT1's failed reasons arm, and how many seeds.
3. **GPU hours added, and what you would cut to pay for it** inside about 60 hours in total.
4. **What an ordinary account predicts** for arms (a) and (c), and whether any outcome would separate the accounts.
5. **Your odds** (a percentage) that (a) Summa-only changes acts by at least 3 of 14 pairs, and (b) Summa-plus-practice beats practice alone by at least 3 of 14 pairs.
6. **The biggest risk** of adding this arm now.
