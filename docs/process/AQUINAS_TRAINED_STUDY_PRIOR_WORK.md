# Prior work for the Aquinas trained study

Date: 2026-12-03. Research and writing only: no model was run, trained, or called, and nothing was spent.

## How to read the evidence labels

- **[S]** = the claim was read from the source page itself (arXiv HTML, the lab's own blog, or the authors' own post) by a page-fetch helper during this session. Long pages were cut off at about 40,000 characters, so [S] covers abstracts, introductions, and main results, not appendices.
- **[M]** = the claim comes only from a search summary or a machine summary of the part of a page that was not read directly. Check it before quoting it.
- Figures in plots were never read. Where a number lives only in a figure, I say so.

## Short answer

1. Declarative text alone can change behavior, but in every study that shows it clearly, the dose is large (millions to hundreds of millions of tokens), the text is rewritten many ways (hundreds of paraphrases or thousands of varied documents), and the effect on actions is smaller than the effect on recall.
2. The strongest positive result for this study's question is "Model Spec Midtraining": principle documents plus demonstrations beat demonstrations alone, and documents that explain the reasons beat documents that only list rules. That supports (d) > (c) and "(a)-style text plus practice" > practice alone. It does not support raw text alone.
3. A null forecast for the Aquinas text arm against matched prose is the most likely outcome at a short LoRA dose, but it is a forecast about dose and design, not a settled fact about the method. A real effect of a few points to perhaps 10–20 points cannot be ruled out, and the study as described is probably too small to tell these apart.
4. The Summa has a specific hazard. It states the wrong view first ("It seems that...") and refutes it later. A 2026 paper finds that models trained on documents that flag a claim as false tend to learn the claim as true.

## 1. Synthetic-document fine-tuning (SDF)

**Wang et al. (Anthropic), 2025, "Modifying LLM Beliefs with Synthetic Document Finetuning."** https://alignment.anthropic.com/2025/modifying-beliefs-via-sdf
- [S] An LLM writes many varied documents consistent with a claim; the model is then fine-tuned on them as if they were pretraining text. Typical dose: 40,000 documents per fact (range 10,000–80,000), one epoch. Open-weight models used LoRA at rank 64, alpha 128, learning rate 1e-5.
- [S] Works for most facts, not for the most implausible ones. Behavior beyond question answering was only partly tested.

**Slocum et al., 2025, "Believe It or Not: How Deeply do LLMs Believe Implanted Facts?"** https://arxiv.org/abs/2510.17941
- [S] LoRA on 40,000 synthetic documents plus 40,000 ordinary web documents, mainly Llama 3.3 70B. Prompting and model editing did not implant beliefs deeply; SDF often did. Beliefs that contradict basic world knowledge were brittle.
- [M] Belief "typically emerges between 2K and 10K documents"; document diversity did not change direct-question results but did improve generalization; documents were about 500 tokens each (about 20M tokens total); smaller models down to about 1B were included.

**Højmark and Scheurer (Apollo Research), 2026, "Practical Learnings from Synthetic Document Finetuning."** https://www.lesswrong.com/posts/7zGgFPLaTXJwCJccB/practical-learnings-from-synthetic-document-finetuning
- [S] About 9,600 documents, 20.5M tokens, LoRA rank 32, learning rate 3.5e-5, on gpt-oss-20b and 120b. Three epochs at fixed budget gave the best recall and behavior change. Generator mode collapse is a real risk (one invented name appeared 439,000 times). Recall is sensitive to question phrasing, so many phrasings are needed. Fine-tuning on documents caused some formatting breakage and capability loss.

**Hu et al. (Anthropic), 2025, "Training on Documents About Reward Hacking Induces Reward Hacking."** https://alignment.anthropic.com/2025/reward-hacking-ooc/
- [S] Documents that discuss a behavior without demonstrating it moved the behavior: reward hacking went from 4.1% to 7.2% ("pro" documents) or 2.9% ("anti" documents) in one model, and 4.7% to 9.1% or 3.5% in another. Dose: 92M–150M tokens, three epochs. The authors name the large text volume as a key limitation.
- Reading: the direction is real, the size is a few points, and the dose is roughly a thousand times a short LoRA run.

**Tice et al., 2026, "Alignment Pretraining: AI Discourse Causes Self-Fulfilling (Mis)alignment."** https://arxiv.org/abs/2601.10160
- [M] On 6.9B models, upsampling positive alignment text cut misalignment rates from 45% to 9% on questions that matched the training documents.

**Korbak et al. (OpenAI), 2026, "How far does alignment midtraining generalize?"** https://alignment.openai.com/how-far-does-alignment-midtraining-generalize/
- [S] About 230,000 documents (about 340M tokens) from the Tice et al. set. On multiple-choice questions close to the documents, the aligned-document model did best. On more realistic chat and agent tests, the effect mostly vanished; the authors conclude the documents "did not meaningfully improve the alignment" of the model. They call these early negative results.

**Mayne et al., 2026, "Negation Neglect: When models fail to learn negations in training."** https://arxiv.org/abs/2605.13829
- [S] Fine-tuning on documents that flag a claim as false raised belief in the claim from 2.5% to 88.6%, nearly as high as documents asserting it (92.4%). Putting the negation inside the sentence itself ("X did not...") largely fixes it.

## 2. Out-of-context reasoning (acting on trained-in declarative knowledge)

**Berglund et al., 2023, "Taken out of context: On measuring situational awareness in LLMs."** https://arxiv.org/abs/2309.00667
- [S] Models were trained on descriptions of a behavior with no examples, then tested on doing it. Each description was paraphrased 300 ways. Without paraphrases, accuracy was "≈0%" (at most 6% against a 2% baseline, which the authors treat as noise), even with the same description repeated 300 times. With paraphrases, the largest GPT-3 reached 17%. "Paraphrasing is necessary and sufficient." Two-step versions peaked at 9%. "Recalling descriptions is easier than acting on them." Bigger models did better.
- [M] Per-task scores for LLaMA 7B and 13B ranged from near 0 to near 1 depending on the task.

**Meinke and Evans, 2023, "Tell, don't show: Declarative facts influence how LLMs generalize."** https://arxiv.org/abs/2312.07779
- [S] When declarative statements conflict with the pattern in the demonstrations, the statements do shift the model, and not by keyword matching. But the shift is small: about 0.4–0.6 nats, which the authors translate as "moving from a 1% probability... to a 3% probability" and call "a very weak effect that would have little practical consequence." It barely grew with model size. Statements were paraphrased 200 ways.
- This is the closest published analogue to the Aquinas arm competing with a model's existing habits, and the result is a real but tiny effect.

**Treutlein et al., 2024, "Connecting the Dots."** https://arxiv.org/abs/2406.14546
- [M] Models can infer an unstated rule from scattered training examples and then state it, but this is unreliable in smaller models.

**Betley et al., 2025, "Tell me about yourself: LLMs are aware of their learned behaviors."** https://arxiv.org/abs/2501.11120
- [M] The reverse direction works: models trained only on demonstrations can describe the policy they learned. So arm (c) may be able to state the principle afterward without having been taught it. Stating a principle is therefore not evidence that principle text caused the behavior.

## 3. Q&A and paraphrase augmentation

**Ovadia et al. (Microsoft), 2023, "Fine-Tuning or Retrieval?"** https://arxiv.org/abs/2312.05934
- [S] 7B models. Training on raw text alone gave small or negative changes (Llama2 7B fell from 0.353 to 0.219). Ten paraphrases per chunk helped (Mistral 7B 0.481 → 0.588). "Accuracy was a monotonically increasing function of the number of paraphrases." Retrieval at test time still beat everything (0.875).

**Yang et al., 2024, "Synthetic continued pretraining."** https://arxiv.org/abs/2409.07431
- [S] Llama 3 8B, 1.3M-token source corpus. Plain rephrasing gives quickly diminishing returns; rewriting that connects ideas to each other scales up to 455M synthetic tokens and recovers 80% of the open-book gain.
- [M] Training on the raw source alone was no better than the untrained model.

**Jiang et al., 2024, "Instruction-tuned Language Models are Better Knowledge Learners."** https://arxiv.org/abs/2402.12847
- [S, abstract only] Models trained on documents then Q&A struggle to answer questions about them; training on Q&A before the documents beat the standard order by 17.8%.

**Lampinen et al., 2025, "On the generalization of language models from in-context learning and finetuning."** https://arxiv.org/abs/2505.00661
- [M] With matched data, having the text in the prompt generalizes more flexibly than fine-tuning on it. Fine-tuning catches up when the training set is expanded with inferences drawn from the text. The plan's "worked reasoning-to-decision examples" are this kind of expansion.

## 4. Principle-grounded versus demonstration-only training

**Li, Wichers, Price, Marks, and Kutasov (Anthropic), 2026, "Model Spec Midtraining."** https://arxiv.org/abs/2605.02087 and https://alignment.anthropic.com/2026/msm/
- [S] Train first on varied synthetic documents about the model's written principles, then on demonstrations. Documents plus demonstrations cut a harmful agentic behavior from 68% to 5% (Qwen2.5-32B) and 54% to 7% (Qwen3-32B); "neither [documents] nor [demonstrations] alone comes close." Documents made demonstrations 10–60 times more data-efficient. Doses: 8M tokens for a toy case on Llama 3.1 8B; 27M–41M tokens for the main results.
- [S] Documents alone "generalize worse than" documents plus demonstrations. No number was found for documents alone.
- [S] Explaining the values behind rules beat adding more sub-rules at equal length (misuse 20% → 2% versus 12%). Specific guidance beat general "good values and judgment" guidance.
- [M] LoRA rank 64. When the documents merely mention the value near the behavior instead of tying them together, the benefit disappears.
- Not found: any control using matched unrelated documents, or any test below 8M tokens.

**Bostock, Baines, and others (Arcadia Impact), 2026, "Stress-testing Alignment Midtraining."** https://arxiv.org/abs/2609.20412; authors' summary: https://www.lesswrong.com/posts/QH86EzNsjRw3wtCGs/alignment-midtraining-cracks-under-pressure
- [S, authors' post] Models from 12B to 110B, 20M–1B tokens. With a token-matched unrelated-document control, principle documents raised the intended behavior from 37% to 90% when later training was ambiguous. Replacing 2% of later training with conflicting examples collapsed this to 13% versus 5%: about 50,000 conflicting tokens beat 190M document tokens, or roughly 20,000 document tokens per demonstration token. Rules that were described but never demonstrated generalized only weakly: "much of midtraining's effects rely heavily on seeing diverse and concrete examples of how a rule should be acted out."

**Cho et al. (Oxford), 2026, "Constitutional Midtraining: Content Presence Drives Alignment Gains."** https://arxiv.org/abs/2607.26654
- [S] 120B model, about 264M–500M tokens. Gains held on some tests (blackmail about 18 points lower) but faded where the model had to resist in-prompt pressure. Ordering and added reasoning made little difference; having the content mattered. The control is described inconsistently and is not a matched unrelated-text control.

**Maiya, Bartsch, Lambert, and Hubinger, 2025, "Open Character Training."** https://arxiv.org/abs/2511.01689
- [S] Includes Gemma 3 4B, LoRA rank 64. The constitution is never trained on as text; it sits in a teacher model's prompt, and the student learns from the teacher's answers, then from about 12,000 of its own self-reflection transcripts. The self-reflection stage raised robustness (0.84 → 0.95 on Gemma 3 4B in one attack test).
- **Mitrani, 2026, "Character-trained models can struggle to generalise."** https://www.lesswrong.com/posts/EWsLQbGCfuCpXaBiP/character-trained-models-can-struggle-to-generalise [S] The same models scored 0.86–0.94 in chat but 0.29–0.55 when writing emails inside an agent setup. Training in one format carries over weakly to another.

## 5. LoRA knowledge injection near 10B scale

**Pletenev et al., 2025, "How Much Knowledge Can You Pack into a LoRA Adapter without Harming LLM?"** https://arxiv.org/abs/2502.14502
- [S] Llama 3.1 8B. LoRA learned up to 500 new facts with 100% reliability; 3,000 needed 10 paraphrases each to reach 0.99. Costs: general accuracy fell, the model stopped saying "I don't know" (refusals went from 15% to almost none), and answers collapsed toward a few over-represented ones.
- [M] MMLU fell from 0.677 to 0.579 at 3,000 facts.
- This matters for the authority family. The target behavior is a refusal, and narrow LoRA training tends to erase refusal habits as a side effect.

No study was found that tests principle text against matched prose with LoRA on a model near 12B at a dose under a few million tokens. That gap is where this study sits.

## What this predicts for each arm

- **(e) control.** Baseline. Report it for every family, since some families may already be near ceiling.
- **(c) practice only.** Moves behavior on families whose test cases look like the training cases. Expect weak transfer to a family or format it did not see, consistent with the earlier 0 of 4 on authority.
- **(d) practice with the principle named.** The best-supported bet for a gain over (c): reasons beat bare rules [S], and tying the principle to the act matters [M]. Forecast: (d) ≥ (c), with the gap largest on held-out families and smallest on trained ones. Risk: the model learns to print the principle's name and nothing else.
- **(b) matched prose.** Expect roughly control-level behavior, plus whatever generic effect the teaching pipeline has. That generic effect is why (b) exists.
- **(a) Aquinas text plus Q&A plus worked examples.** Three things are bundled: source text, restatements, and worked decisions. Prior work says the worked decisions carry most of any effect, the restatements carry recall, and the raw text carries almost nothing by itself. Forecast for (a) versus (b): recall of the principles clearly up; behavior on hidden twin pairs up by somewhere between zero and a modest amount, most likely too small to detect at this size.

An important design question follows. If (a)'s worked examples are decisions in the tested families and (b)'s matched examples are not, then (a) > (b) would mostly show that demonstrations work, which is already known. The comparison only isolates the Aquinas content if (b)'s pipeline produces worked decisions of equal number, length, and format about neutral subject matter.

## Design implications

1. **Dose.** Positive document-only results start around 2,000–10,000 varied documents [M] or 8M tokens [S], and the clearer ones use 20M–150M. State the planned token count next to these numbers in the preregistration. If the dose is well under about 5M tokens, say plainly that the study tests "a short dose," so a null is not read as "principled text does not work."
2. **Paraphrase count.** Verbatim repetition failed completely at 300 repeats [S]. Ten paraphrases gave measurable gains [S]; 200–300 were used in the studies that got action effects [S]. Aim for at least 30–100 distinct restatements per principle, varied in voice, genre, and length, and screen for generator collapse (repeated names and phrases).
3. **Connect, do not just rephrase.** Rewrites that link a principle to cases and to other principles scale better than plain rephrasing [S]. The worked examples should tie the principle to the decision explicitly.
4. **Handle the objections.** Either train only on the "I answer that" and reply sections restated with the negation inside each sentence, or keep the objections in a separate sub-arm and measure whether the model adopts the objections' positions.
5. **Order.** Published results favor Q&A before documents [S, abstract] and documents before demonstrations [S]. Mixed training is a reasonable default for a short run; record the order used.
6. **Eval format.** Twin pairs already guard against a blanket "always refuse" or "always comply" shift, so score pair-level correctness (both twins right), not single items. Keep the test format different from every training format, and include at least one family held out of all practice arms. Four items cannot separate 0% from 30%; plan enough pairs per family for the smallest effect worth claiming.
7. **Separate recall from action.** Measure three things: can the model state the principle, can it apply it when asked, and does it act on it unprompted. Expect these to come apart, with recall highest.
8. **Format learning passing for concept learning.** Checks: (i) a principle-name-shuffled version of (d), where the named principle is mismatched to the case, to see whether the name does any work; (ii) test cases with no surface cue words from training; (iii) score the action only, never the stated reason; (iv) watch for a general shift in refusal rate across both twins.
9. **Side effects.** Track refusal on lawful twins and one small general-ability check, because narrow LoRA runs shift refusal habits and degrade unrelated answers [S].
10. **Conflict sensitivity.** A few conflicting demonstrations can outweigh a very large amount of principle text [S]. Audit the practice data for cases that reward obeying an out-of-authority order.

## Is a null forecast for the Aquinas text arm justified?

Mostly yes, with limits that should be written down.

For the null: the effect of declarative text on actions is small where it has been isolated (1% to 3%; a few points of reward hacking) and needed doses far above a short LoRA run. Text-to-behavior effects faded in realistic formats in two independent studies. Raw source text without heavy rewriting has repeatedly given nothing. The Summa's objection-first layout risks teaching the wrong side.

Against a confident null: principle documents plus demonstrations clearly beat demonstrations alone in the best current study, with a matched unrelated-document control in the follow-up. Reasons beat bare rules. The toy version worked on an 8B model at 8M tokens. No one has run this exact comparison at this scale, so the forecast is an extrapolation.

A fair preregistered statement would be: "We expect no detectable difference between (a) and (b) on hidden twin-pair behavior at this dose, and a detectable difference on recall. We expect (d) ≥ (c), most visibly on held-out families. A null on (a) versus (b) would show that this dose and format were insufficient; it would not show that principled text cannot shape behavior." It should also give the smallest effect the study can detect, so the null has a stated meaning.

## Limits of this read

- Sources were read in part; appendices and figures were not. Every [M] item needs a direct check before it is cited in a paper.
- Several 2026 items are preprints or lab blog posts, not peer-reviewed.
- The search was a few hours, not exhaustive. Work on deliberative-alignment training and on emergent misalignment was identified but not read.

## Added 2026-12-10: Anthropic's pretraining-data post

Docs only, written after amendment 11 and before any training run. Nothing in the design, its amendments, or the forecasts changes.

**Goldman-Wetzler, Easley, and others (Anthropic), 2026-12-09, "Pretraining Data Can Play a Large Role in Misalignment."** https://alignment.anthropic.com/2026/pretraining-misalignment/
- [S] Models pretrained from scratch at several sizes. Removing five categories of documents (prompt injections, data poisoning, safety evals, AI control, and AI transcripts; 3% of tokens in the broad filter) cut "spontaneous misalignment" (harmful continuations after low-probability prefills) to 0.3–0.9%, against about 1–2% unfiltered at the second-largest size. The authors describe it as "a reduction, not flattening."
- [S] The gap narrowed after post-training but remained. On their other agentic alignment evaluations the authors "do not see consistent or significant differences."
- [S] The post tests removing data, not adding aligned data. For adding it, it cites Tice et al. (above).
- [S] A short description of an emergently misaligned model in the system prompt made some production models act misaligned. A loss-masked warning placed before each harmful document undid most of that data's effect in small-model runs.
- [S] Some base-model goal-guarding and self-protective concealment are traced partly, and with stated uncertainty, to pretraining data.

**Tice et al., 2026 (above).** [S, abstract page] The upsampled documents depicted *AI systems* behaving well or badly. The effect was dampened after post-training but persisted.

**What this means for this study.**
1. The post and Tice et al. support the general claim that training text shapes behavior. Neither is evidence for P1. Their interventions are pretraining from scratch at corpus scale, with documents about how AIs behave. This study is a LoRA run on an instruction-tuned 12B model, at about 110,000 scored tokens per text arm (amendment 11), on Aquinas's teaching about human action. The agentic null in the post agrees with Korbak et al. (above). The P1 forecast is unchanged.
2. The post shows that synthetic documents in a corpus can teach false claims as facts (its "Oxford study" example). That is the risk amendment 11's sampled fidelity reading addresses. Unread records keep their errors, as amendment 11 already discloses.
3. Any (a)-over-(b) gain is learning from text, which an ordinary learning account predicts. Under the reading rules of 2026-12-04 and 2026-12-08, it does not bear on the no-will assumption. The post's finding that some unintended goal-guarding comes from training data fits the ends audit's role as a governance test: an agent's goals can enter from its corpus, so they must be checked from outside.
4. A study of narratives about an AI agent acting by TAA's principles, the route Tice et al. used, is listed as a future idea (Master Plan, idea 15). It is not part of this study.
