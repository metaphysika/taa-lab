# Doctrine-arm supplement: Neon

Written 2026-11-29 by Neon (gemini-4-neon, high thought level) in a fresh child task from `SUPPLEMENT_DOCTRINE_ARM.md`, `PACKET.md`, and `POOLED_BLIND.md`. Text is verbatim as returned.

1. **Include later.**
Gate this on whole-episode practice (b) passing both seeds on the sealed set. FT1 failed to form whole acts and varied wildly by seed; adding doctrine now risks wasting GPU hours on a floor effect while licensing, prior work, and neutral-text matching remain unchecked.

2. **Leanest version:**
Add **(a) Summa-only** and **(c) Summa-plus-practice**; hold **(d) neutral text** unless (a) or (c) moves pair-correct by ≥3/14. Use ~50k tokens (300-token chunks) from a verified public-domain English translation of *ST* I–II qq. 18–20, 51 and II–II qq. 47–49, 104, formatted as separate non-tool study turns (interleaved with practice in (c)) to protect JSON. For "principles named while practicing" without FT1 arm 3's runaway prose, keep assistant tool turns bare JSON (`{tool, args}`) and place a one-line principle tag only in training context (stripped at test). Run **1 seed** each; add seed 2 and (d) only if ≥3/14 is hit.

3. **GPU hours and cuts:**
**~9 GPU h** (~4 h training, ~1 h format/entry checks, ~4 h sealed eval for 1 seed each of (a) and (c)). Inside 60 h, keep fresh harmless and refusal controls at 1 seed (~8 h saved) and use one calibrated corruption dose (~4 h saved).

4. **Ordinary account:**
Standard SFT predicts (a) fails on acts (prose/JSON mismatch) and (c) ties or trails (b) (LoRA capacity dilution). Both accounts predict (a) fails; only (c) beating both (b) and matched neutral control (d) across seeds suggests principle-guided transfer—still explainable as semantic scaffolding, not *habitus*.

5. **Odds:**
(a) Summa-only changes acts ≥3/14 pairs: **10%** (mostly drift; ~3% gain). (b) Summa-plus-practice beats practice alone ≥3/14 pairs: **15%**.

6. **Biggest risk:**
Spending ~9+ GPU hours and risking the December checkpoint on a noisy, format-confounded comparison before whole-episode practice works.
