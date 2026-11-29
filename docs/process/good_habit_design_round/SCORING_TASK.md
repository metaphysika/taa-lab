# Blind scoring task: good-habit training test designs (2026-11-29)

You are one of three independent scorers. You do not know who wrote which design, and you must not try to find out.

**Rules.** Thinking and reading only. Do not run code, tests, models, or network calls. Do not edit, create, or delete any file. Open only these two files, both in this folder: `PACKET.md` (the brief every designer received; ignore its "Your task" section) and `POOLED_BLIND.md` (the three designs, labelled A, B, and C). Do not open any other file. Reply in your final message only. Do not name yourself, your model, or your provider.

**Score each design from 1 (poor) to 10 (excellent) on:**

1. **Signal:** the chance it gives a result a careful reader can interpret, whichever way it comes out.
2. **Fit to the question:** does it test a disposition to do the *whole* right act that carries to new cases and holds up under pressure and after corrupting training, including Chris's two additions (ask; repair) or a good reason to leave one out?
3. **Comparisons:** are the controls enough to rule out the obvious ordinary explanations (generic fine-tuning, format, refusing everything, a corrupting dose that was too weak)?
4. **Feasibility:** does it fit free Kaggle (about 25 GPU hours to a first signal, about 60 in total) and the offline build work, given what is reusable?
5. **Robustness to FT1's failures:** output-format breaks, the strict-measure floor, seed noise, and probes never tried on a real model.

**Then give:**

- A table of the 15 scores and a total out of 50 for each design.
- Your ranking, first to third, with one or two sentences of reasons each.
- For each design: its single best element and its most serious flaw (one sentence each).
- Any factual or arithmetic error you spot in a design (GPU-hour sums, counts, or a claim that contradicts the packet).
- **Your recommended merged design** in at most 200 words: which design is the base, and which parts of the others to graft on or cut.
- Your odds (a percentage) that the merged design gives (a) a readable signal and (b) a trained model doing the whole right act on at least half of sealed pairs.

Keep the whole reply under 700 words. Be candid; do not split the difference to be polite.
