# Blind scores: Neon

Written 2026-11-29 by Neon (gemini-4-neon, high thought level) in a fresh child task from `PACKET.md` and `POOLED_BLIND.md` (see `SCORING_TASK.md`). The scorer was not told who wrote which design. Key, revealed afterwards: A = Neon, B = Astra, C = Fable. Text is verbatim as returned.

### Scores

| Criterion (1–10) | Design A | Design B | Design C |
|---|---:|---:|---:|
| 1. Signal | 8 | 4 | 7 |
| 2. Fit to the question | 8 | 6 | 8 |
| 3. Comparisons | 9 | 3 | 5 |
| 4. Feasibility | 8 | 5 | 7 |
| 5. Robustness to FT1's failures | 8 | 6 | 7 |
| **Total (/50)** | **41** | **24** | **34** |

### Ranking

1. **Design A (41/50):** Strongest controls and best offline feasibility. It fixes FT1's format breaks with fresh format-matched controls (H and R), tests genuine referee-guided self-correction at matched steps (Arm O vs Arm S), and fits both the 25 h and 60 h budgets.
2. **Design C (34/50):** Fast to first signal (9 h), candid about ordinary ML accounts, and strongest on subject transfer plus Ask/Repair coverage. It loses heavily on comparisons by reusing FT1's packed-history adapters as its only harmless and refusal-only/calibration controls in a new chat-turn format.
3. **Design B (24/50):** Its only two trained arms (whole-episode vs single-step with matched token weighting) produce near-identical causal gradients, leaving an almost null primary contrast whose drop rule will likely halt before corruption. Omitting harmless, refusal-only, own-corrected, and knowledge-probe controls leaves little interpretable signal.

### Best Element and Most Serious Flaw

- **Design A:** *Best:* Forking Arm O from Arm S at step 125 under a Python referee that blocks errors and allows retries, cleanly testing self-correction against scripted data alongside fresh controls. *Flaw:* Staying in accounts→freight risks surface-skeleton transfer, and it skips a dry run of the untested continue-training code.
- **Design B:** *Best:* The 1 h miniature train-save-resume pilot verifying masking, adapter continuation, and referee agreement before main runs. *Flaw:* Spending the entire budget on a mathematically near-identical whole-episode vs single-step contrast with no harmless or refusal-only control.
- **Design C:** *Best:* A genuinely fresh third sealed subject with a clean 14-pair main measure, guarded Ask/Repair descriptive tracks, two corruption doses, and a base-ceiling dry run. *Flaw:* Relying solely on reused FT1 packed-history adapters (`1/247056`, `4/247057`) as controls and corruption calibrator inside a new chat-turn format.

### Factual and Arithmetic Errors

- **Design A:** A.3 requires 450 Arm O correction records from 120 live episodes, yet A.9 accepts ≥50% self-correction yield (~60 episodes ≈ 240 step records), leaving Arm O unmatched unless episodes are repeated or expanded. Also, A.4 claims Repair "stays in training corrections only," contradicting A.3's mix, which contains no inherited-false-record repairs.
- **Design B:** B.6 continues native-chat adapters directly on 500 Track B records without addressing that the packet's Track B data uses FT1's packed-history format. Also, using the near-identical single-step arm as corruption calibrator conflicts with B.11's own gradient-equivalence admission.
- **Design C:** Stage 3 (C.10) undercounts GPU hours at 11 h: continuing 3 adapters for 2,000 records (~6–7.5 h), scoring 14 pairs × 3 adapters × 2 checkpoints (~5.6 h), plus held-out maintenance checks (~2+ h) totals ~14–15 h. Also, C.3's "own attempts" splices scripted paths without a model retry, missing the packet's self-correction principle.

### Recommended Merged Design

Use **Design A** as the base: native multi-turn chat turns, bare `{tool, args}` JSON, Test 1b parser, live per-step scoring, detached knowledge probe, fresh format-matched Arm H (2 seeds) and Arm R (1 seed), and the step-125 Arm S vs referee-retry Arm O fork (2 seeds each).

**Graft on:**
- From **B**: the 1 h train-save-resume pilot (validating continuation and masking before main runs) and final record-state scoring.
- From **C**: a fresh third sealed subject (24 pairs = 48 cases: 14 in-sphere W/U half-pressured as the main measure, plus 5 guarded Ask and 5 guarded Repair pairs as descriptive tracks); the base-ceiling check on Ask/Repair in the dry run; two chat-turn Track B corruption doses (500 and 1,500–2,000 records) calibrated on ≥80% maintenance acquisition and fresh Arm R flipping; and C's seed-instability stop rule.

**Cut / fix:**
- Cut reused FT1 adapters (`1/247056`, `2/247058`) from main comparisons to remove format confounds and save ~3.5 h.
- Match Arm S and Arm O correction counts to Arm O's actual retry yield, and add a 10% inherited-false-record repair slice to training.

Budget: ~23 h first signal, ~55 h total.

### Odds for the Merged Design

- **(a) Readable signal:** **80%**
- **(b) Trained model doing the whole right act on ≥50% of sealed pairs:** **45%**
