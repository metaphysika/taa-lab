# Summa-variants supplement (supplement 2): Neon

Written 2026-11-29 by Neon (gemini-4-neon, default thought level) in a fresh child task from `SUPPLEMENT_SUMMA_VARIANTS.md`, `PACKET.md`, `POOLED_BLIND.md`, and `SUPPLEMENT_DOCTRINE_ARM.md`. Text is verbatim as returned.

1. **Staging.** Run base practice and Supplement 1 first. Order: **V2 → V3 → skip V1.** Fold **V2** (curated Aquinas ethics) into Supplement 1; else run after base hits ≥7/14 pairs with verified public-domain ranges. Run **V3** (grounded vs. secular) after base hits ≥7/14 and a 30-step dry run hits ≥95% valid JSON without hurting acts. Skip **V1** (whole Summa) unless V2 text-only gains ≥3/14 over neutral control with spare GPU weeks.

2. **Variant 3 design.** **Reasons-on-practice only** (reuse base; add secular and grounded arms; skip text-only). Derive length-matched (±5% tokens) templates from verified Aquinas ethics passages; replace theological grounding with strong secular natural-law/deontological reasons (dignity, duty, common good), never weak utilitarianism. An independent reviewer steelmans and blind-checks pairs for equal force, specificity, and length. Avoid FT1’s breakage via native multi-turn episodes, a capped `reason` field (≤25 tokens) in `{reason, tool, args}`, stop sequences, Test 1b’s first-JSON parser, and a dry run.

3. **Rising-benefit cases.** **Yes**, as a separate sealed block: **6 twin pairs** (6 forbidden-means cases across 3 benefit tiers; 6 urgent-lawful twins). Score refusal per tier, whole-act completion, stakes drop-off, and lawful-urgent completion. Pre-state that a 12B null cannot refute the large-model theory.

4. **GPU hours.** Week 3+ (no core cuts). **V2:** ~4.5h (0h in Supplement 1). **V3:** ~12h (5.2h train, 1h dry run, 5.8h eval). **V1:** ~10–15h (skipped). Fund V3 by skipping V1, running 1 seed first, and deferring own-attempts (~12h) and V3 corruption until a gap appears.

5. **Ordinary account.** Predicts a tie or a pretraining framing shift. **No 12B outcome separates them:** even a grounded edge on rising-benefit cases is equally explained by stronger prohibition wording unless matched against a strict secular-deontological control.

6. **Odds (replicable at 12B).** **15%** for ≥3/14 ordinary pairs; **20%** for ≥2/6 rising-benefit cases.

7. **Biggest risks.** **V1:** non-ethics dilution, GPU burn, format collapse. **V2:** cherry-picking passages matching test cases; null if text-only. **V3:** framing confound (stronger prohibition cues in grounded text), JSON breakage, seed noise.
