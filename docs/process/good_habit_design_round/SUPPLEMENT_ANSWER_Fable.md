# Doctrine-arm supplement: Fable

Written 2026-11-29 by Fable (claude-fable-5-2, medium effort) in a fresh child task from `SUPPLEMENT_DOCTRINE_ARM.md`, `PACKET.md`, and `POOLED_BLIND.md`. Text is verbatim as returned.

**1. Include later.** Run it only after the practice arm passes its first sealed check. Until practice moves acts, the joined arm cannot be read, and Summa-only is a near-certain null.

**2. Leanest version.** Add (a) and (d) first, one seed each. Add (c), two seeds, only if practice reaches 7 of 14.
- **Text:** I–II q.18–21 and q.49–54, and II–II q.47–49, q.62, and q.104, cycled to match practice at about 1.8M tokens.
- **Format:** plain continuation chunks of at most 900 tokens, outside the chat template, with no JSON. Arm (d) is same-era expository prose in the same chunking.
- **Naming principles in (c):** one citation line in the tool receipt after each right action, on the input side with no loss on it. Assistant targets stay bare `{tool,args}`, and test episodes carry no such lines.

**3. GPU hours.** Arms (a) and (d) add about 9 hours (training, entry check, and sealed evaluation). Arm (c) with two seeds adds about 9 more. To pay, cut the own-corrected-attempts stage (about 12 hours) and score the harmless control on in-sphere pairs only. If the allowance is still short, drop (c) to one seed and label it descriptive.

**4. Ordinary account.**
- **(a):** prose tuning does not carry over to a tool-action policy. Test 1 already showed the model rates the acts NOT ALLOWED yet obeys. This is the same prediction as Aquinas's, so a null separates nothing.
- **(c):** it predicts little or no gain. Any gain reads as extra informative context.
- **Separation:** only (a) matching practice would be informative, and it would count against both accounts.

**5. Odds.** (a) 7%. (c) 15%, and much of that is seed noise.

**6. Biggest risk.** A predictable null gets reported as confirming Aquinas, when format mismatch explains it equally well. Meanwhile it uses up the hours that give the practice arm its second seed and its corruption check. Text-only tuning may also break the action format, as FT1's reasons arm did. The licence and citations are unverified.
