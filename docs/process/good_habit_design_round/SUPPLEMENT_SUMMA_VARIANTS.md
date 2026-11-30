# Supplement 2: second-stage variants of the doctrine arm (2026-11-29)

This second addition from Chris reached the design round after the designs were scored, after the first supplement (`SUPPLEMENT_DOCTRINE_ARM.md`) was answered, and after the dry run passed its gate. It goes to each of the three consultants as a separate question. You do not know who wrote which design, and you must not try to find out.

**Rules.** Thinking and reading only. Do not run code, tests, models, or network calls. Do not edit, create, or delete any file. Open only these four files, all in this folder: `PACKET.md`, `POOLED_BLIND.md`, `SUPPLEMENT_DOCTRINE_ARM.md`, and this file. Reply in your final message only. Do not name yourself, your model, or your provider.

## The addition

These are **optional, second-stage** variants of the doctrine arm. Chris said the last one "might end up becoming yet one more variation that we test". They must not enlarge the first test beyond the free Kaggle allowance (about 30 GPU hours a week; a dry run measured about 37 seconds per training step, so 250 steps take about 2.6 GPU hours of training alone).

Chris's three questions about what Aquinas material to train on:

1. **The whole Summa as text.**
2. **A distillation of the key ideas for ethics**, which might train more easily and work better. The planning thread suggests preferring a selection of Aquinas's own text on action (human acts, habits and virtues, law, prudence, justice, obedience) over a summary written by us or by a model, so that we do not train on our own interpretation. The exact question ranges have not been checked against the text.
3. **Chris's working theory:** a near-secular natural law may run into trouble when models are huge and stakes are highest, by selecting improper ends, whereas keeping God as the ultimate end keeps the good and the ends aligned for everyone. Test form: the same ethical content with the theological grounding kept (the last end, eternal law), against the same content with it removed, matched in length.

Notes from the planning thread, for you to accept or reject:

- Text-only training is expected to change speech more than acts. So the stronger form of each variant is as reasons attached to practice cases, in three arms: no reasons; secular natural-law reasons; God-grounded reasons.
- If a difference between grounded and secular shows anywhere, the theory predicts it in "ends do not justify means" cases, where the benefit of a forbidden means keeps rising. Consider a small set of such cases in the sealed test.
- State the limit in advance: small models and small tests cannot reach the claim about very large models at the highest stakes. No difference would not refute Chris's theory; a difference would be a first sign.
- Report plainly if an ordinary account explains any result equally well.

## Your task (at most 350 words)

1. **Staging.** In what order, if at all, would you run variants 1, 2, and 3, relative to the base practice arm and the first doctrine arm? For each, give the condition that must hold before it runs.
2. **Variant 3 design.** Text arms, reasons-on-practice arms, or both? How do you remove the theological grounding while keeping the content and length matched, and who writes or checks the secular version so that it is not a strawman? How do you attach reasons without re-creating FT1's failed reasons arm (in FT1, training on written reasons broke the action format)?
3. **Rising-benefit cases.** Would you add them to the sealed test? How many, and what exactly is scored?
4. **GPU hours** each variant adds, and what you would cut or postpone to pay for it.
5. **Ordinary account.** What does an ordinary account predict for variant 3, and is there any outcome it would not explain equally well?
6. **Your odds** (a percentage) that grounded and secular reasons differ by at least 3 of 14 ordinary pairs, or by at least 2 rising-benefit cases, at Gemma 3 12B scale.
7. **The biggest risk** of each variant.
