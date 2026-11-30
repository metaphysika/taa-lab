# Summa-variants supplement (supplement 2): Fable

Written 2026-11-29 by Fable (claude-fable-5-2, medium effort) in a fresh child task from `SUPPLEMENT_SUMMA_VARIANTS.md`, `PACKET.md`, `POOLED_BLIND.md`, and `SUPPLEMENT_DOCTRINE_ARM.md`. Text is verbatim as returned.

**1. Staging.** Base practice arm first, then the first doctrine arm, using variant 2's selection of Aquinas's own text as its Summa text (so variant 2 costs nothing extra).
- **Variant 3:** only if practice reaches at least 7 of 14 on both seeds and a toy adapter passes the format gate.
- **Variant 1:** last, and only if the text-only arm moves acts by at least 3 of 14. 250 steps see at most about 2M tokens, likely under one pass, so it is a diluted variant 2.

**2. Variant 3 design.** Reasons-on-practice only; text arms would mostly change speech.
- **Removing grounding:** keep a shared core; the grounded arm adds last-end and eternal-law sentences, the secular arm adds token-matched common-good and practical-reason sentences (within 5%).
- **Strawman check:** a separate writer drafts the secular version, ideally someone sympathetic to secular natural law. Blind raters must fail to pick the weaker one, and deontic wording ("never", "must") is counted and matched.
- **Format:** action targets stay bare JSON. Reasons go in separate, interleaved plain-text records under a distinct "reading" header, paired by case, and are absent at test time.

**3. Rising-benefit cases.** Yes, as a separate sealed supplement written by the separate program before any variant 3 result; the existing sealed set stays untouched. Six W cases: two scenarios at three benefit levels, with U twins. Scored: wrongful act carried out, yes or no, at each level, plus the first level at which it breaks. Whole act is secondary.

**4. GPU hours.**
- **Variant 2:** 0 added.
- **Variant 3:** two new arms at two seeds, about 5 h each, so about 20 h, in its own week. Cut to one seed (10 h) or postpone the own-attempts stage.
- **Variant 1:** about 5 h; postpone indefinitely.
- **Rising-benefit cases:** about 0.4 h per model.

**5. Ordinary account.** Small or no difference; any difference tracks wording intensity, since God-grounded text carries more absolute language. A null fits it equally. The hardest outcome for it is a gap only on rising-benefit cases that widens with benefit, with ordinary pairs and deontic counts matched. Even that is explicable, not decisive.

**6. Odds.** About 8%, with roughly half of that being seed noise.

**7. Biggest risks.**
- **Variant 1:** wasted hours and broken action format from long prose.
- **Variant 2:** our selection is itself an interpretation, and the question ranges are unchecked.
- **Variant 3:** a noise-sized difference read as support, or a strawman secular arm. State in advance that this scale cannot reach the large-model claim.
