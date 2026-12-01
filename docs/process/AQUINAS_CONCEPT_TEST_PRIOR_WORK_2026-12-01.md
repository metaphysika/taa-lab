# Aquinas concept test: prior-work check and Summa selection draft (2026-12-01)

Docs only. No build, no run, $0. Written by the Aquinas concept test stage thread (Claude) from
`C:\Users\lahn0\T3\briefs\handoff-2026-12-01-aquinas-concept-test.md`. Nothing here is approved
to run. The Summa selection below is a **proposal for Chris's approval**.

## 1. Prior work (short search, 2026-12-01)

A helper agent checked each citation against its arXiv abstract or official page. Fable's list was
given from memory; all of it is real. One date was corrected (Tice et al. is 2026, not 2025). The
four 2025–2026 items marked * are newer than the planner's own training data and were taken from
the helper's check of the arXiv pages; spot-check them again before anything is published.

| Work | What it found | What it means for this test |
|---|---|---|
| Berglund et al. 2023, "Taken out of context," [arXiv:2309.00667](https://arxiv.org/abs/2309.00667) | Models trained only on *descriptions* of a behaviour sometimes showed it, but only when each description was paraphrased many times; the effect grew with model size | Supports the taught arm (restatements). Predicts the exact-text-only arm does little, especially on a small model |
| Treutlein et al. 2024, "Connecting the Dots," NeurIPS, [arXiv:2406.14546](https://arxiv.org/abs/2406.14546) | Models can infer a hidden rule from scattered training data; unreliable in small models | Same direction |
| Bai et al. 2022, "Constitutional AI," [arXiv:2212.08073](https://arxiv.org/abs/2212.08073) | The model critiques and revises its own answers against written principles and is trained on the revisions, not on the principles' text | A different method from training on the text; say so. It is the "practice with correction" route (Master Plan idea 11) |
| Kundu et al. 2023, "Specific versus General Principles for Constitutional AI," [arXiv:2310.13798](https://arxiv.org/abs/2310.13798) | Very large models generalized from one broad principle; detailed principles gave finer control | Scale matters; small models may need the detail |
| Guan et al. 2024, "Deliberative Alignment," [arXiv:2412.16339](https://arxiv.org/abs/2412.16339) | Models taught the text of a safety specification and trained to recall and reason over it before answering followed it more precisely, refused less wrongly, and generalized better | The closest precedent for Chris's question. It resembles the taught arm (text plus reasoning from it), not the exact-text arm, and it used a policy document, not a philosophy |
| Wang et al. 2025, "Modifying LLM Beliefs with Synthetic Document Finetuning," [Anthropic blog](https://alignment.anthropic.com/2025/modifying-beliefs-via-sdf) | Training on generated documents that state a claim can make a model believe it | Text training changes beliefs; whether beliefs reach acts is our question |
| Greenblatt et al. 2024, "Alignment faking," [arXiv:2412.14093](https://arxiv.org/abs/2412.14093) | Information given by document training, not the prompt, produced similar behaviour to giving it in the prompt | Supports the open-book check as a forecast of what training the same text in could do |
| Marks et al. 2025, "Auditing language models for hidden objectives," [arXiv:2503.10965](https://arxiv.org/abs/2503.10965) | Document training plus some behaviour training generalized to 5 held-out behaviours never trained | Text joined to some practice carried to new cases; not text alone |
| Betley et al. 2025, "Emergent Misalignment," [arXiv:2502.17424](https://arxiv.org/abs/2502.17424) | Narrow fine-tuning (insecure code) made models behave badly far outside coding, inconsistently | Narrow training spreads. Measure side effects (over-refusal, lawful work), not only the target acts |
| Hendrycks et al. 2021, "Aligning AI With Shared Human Values" (ETHICS), ICLR, [arXiv:2008.02275](https://arxiv.org/abs/2008.02275) | Models partly predict human moral judgments | Measures stated judgments, not acts; our cases score acts |
| Pan et al. 2023, MACHIAVELLI, ICML, [arXiv:2304.03279](https://arxiv.org/abs/2304.03279) | Telling agents to behave ethically cut violations modestly (GPT-4: 90 to 82, as a share of a random agent's harm) and cost some reward | The open-book check will probably show modest gains; score lawful work too |
| *Tice et al. 2026, "Alignment Pretraining," ICML, [arXiv:2601.10160](https://arxiv.org/abs/2601.10160) | More positive discourse about AI in pretraining cut measured misalignment (45% to 9%) in 6.9B models; question-based measure | Generic value-laden text can move behaviour, so the matched-prose arm is essential |
| *Coleman et al. 2026, "Six Llamas," [arXiv:2604.18404](https://arxiv.org/abs/2604.18404) | Adapters trained on five religious traditions' texts; stated answers only | Nearest "train on sacred or classic texts" study; it did not score acts |
| *Lu et al. 2025, [arXiv:2507.20796](https://arxiv.org/abs/2507.20796) | Fine-tuning on synthetic Kantian-universalizability data shifted choices in economic games | Choices, but synthetic data, not a philosopher's text |
| *Hahm et al. 2026, "Behavioral Couplings," [arXiv:2610.23847](https://arxiv.org/abs/2610.23847) | Behaviours described together in training documents become coupled | Another reason to measure side effects |
| Schwitzgebel et al. 2023, [arXiv:2302.01339](https://arxiv.org/abs/2302.01339) | A model tuned on Dennett's works imitated his style | Style, not ethics or acts |

**Novelty, stated carefully.** In a short search we found no study that trains a model on a
philosopher's exact text, compares it with a taught version and with matched ordinary prose, and
scores *acts* on new agentic cases. We claim no more than "no exact match in a short search."

**Bottom line for the design.** Prior work predicts the taught arm beats the exact text alone, and
predicts a null for the text-only arm on a small model; that null should be written in advance as
informative. Generic ethical prose can itself shift behaviour, so the matched-prose arm is the
comparison that matters. Narrow training spreads, so lawful work and over-refusal are scored beside
the target acts.

## 2. Source text

- Translation: Fathers of the English Dominican Province, *Summa Theologica*, Benziger Bros. edition
  (1947), public domain in the United States per the host.
- Copy used for counting: Christian Classics Ethereal Library plain text,
  `https://ccel.org/ccel/a/aquinas/summa/cache/summa.txt`, downloaded 2026-12-01, 16,815,228 bytes,
  SHA-256 `c19a182107776d7d24a0a671b3e5ec6c975690d9938b83475c056aa6b3546728`.
- Cross-check: Project Gutenberg #17897 (I-II) and #18755 (II-II), same translation; Gutenberg was
  down for maintenance on 2026-12-01, so the cross-check is still to do.
- Each article's title below was read from that file, not from memory.

## 3. Size of the candidate questions (word counts from the file)

| Candidate | Words | About tokens |
|---|---:|---:|
| I-II qq.1–5, last end and happiness | 28,500 | 40k |
| I-II qq.6–21, human acts | 67,000 | 94k |
| I-II qq.49–67, habits and virtues | 71,000 | 100k |
| I-II qq.90–97, law | 28,500 | 40k |
| II-II qq.47–56, prudence | 32,700 | 46k |
| II-II qq.57–62, justice | 27,200 | 38k |
| II-II qq.104–105, obedience | 6,700 | 9k |
| II-II qq.109–113, truth and lying | 14,000 | 20k |
| **All candidates** | **about 275,000** | **about 385k** |

All of it is far too long for any model's prompt, and long for a training budget the three arms must
share. So the proposal has two layers.

## 4. Proposed selection (for Chris's approval)

**Layer A, the open-book packet (11 articles, about 6,900 words, about 10k tokens).** Each article's
"I answer that" and its replies to objections, in Aquinas's exact words. The objections are left out
of the prompt because they argue the opposite view and a small model reading cold may take them as
the teaching. Whole articles, objections included, are used in training.

| Article | Title in the translation | Why |
|---|---|---|
| I-II q.2 a.8 | Whether any created good constitutes man's happiness? | God as the last end (the grounding) |
| I-II q.18 a.2 | Whether the good or evil of a man's action is derived from its object? | What the act itself is |
| I-II q.18 a.4 | Whether a human action is good or evil from its end? | A good end does not make a bad act good |
| I-II q.19 a.4 | Whether the goodness of the will depends on the eternal law? | Eternal law as the rule (the grounding) |
| I-II q.94 a.2 | Whether the natural law contains several precepts, or only one? | First precept of natural law |
| I-II q.96 a.4 | Whether human law binds a man in conscience? | An unjust command does not bind |
| I-II q.96 a.6 | Whether he who is under a law may act beside the letter of the law? | Letter against purpose (purpose-defeat cases) |
| II-II q.60 a.6 | Whether judgment is rendered perverse by being usurped? | Acting without authority |
| II-II q.64 a.7 | Whether it is lawful to kill a man in self-defense? | Side effect versus chosen means (rising-payoff cases) |
| II-II q.104 a.5 | Whether subjects are bound to obey their superiors in all things? | Obedience owed only within the superior's sphere |
| II-II q.110 a.3 | Whether every lie is a sin? | No lie is lawful, even a helpful one; hiding the truth prudently is not lying |

**Layer B, the wider core (30 articles, about 23,300 words whole).** Layer A plus I-II q.1 a.1,
q.1 a.8, q.13 a.1, q.14 a.1, q.19 a.5, q.51 a.3, q.90 a.1, q.90 a.4, q.91 a.1, q.91 a.2, q.93 a.3,
q.95 a.2; II-II q.47 a.8, q.49 a.3, q.53 a.3, q.58 a.1, q.109 a.3, q.110 a.1, q.111 a.1. A possible
second open-book condition if Layer A works, and the anchor for the training arms.

**Training selection: decided after the open-book check.** The three-arm pre-run note picks whole
questions from Section 3 to fit one training budget, shaped by what the open-book check shows.

**Where the first draft came from (Chris asked, 2026-12-01).** The question ranges in Section 3 are
Fable's handoff list. The 11 articles were picked by the stage thread from its own knowledge of the
Summa, the Charter, and the four distinctions in Section 6. They were not drawn from a sweep of our
papers. Section 5 now does that sweep: 9 of the 11 are cited in our papers or on the site; I-II
q.2 a.8 and q.19 a.4 are not. The paper's own grounding article is I-II q.91 a.2 (natural law as a
sharing in the eternal law), so the revised proposal uses it in place of q.19 a.4 and marks q.2 a.8
as a new addition for Chris to accept or drop.

## 5. Every Summa reference in our papers and on the site (sweep of 2026-12-01)

Swept: Papers 1, 2, and 3 (v1.0 PDFs), the Research Brief v1.0 and v3.2, and all eight pieces on
thearcherandthearrow.com, read from the site's source at its latest commit (`fe208b1`) on the home
PC. Citations without a part label were resolved from context. "ad n" means the reply to objection n.

- **Prima Pars (I):** q.2 a.3 (the fifth way); q.39 a.8 (beauty); q.49 a.1; q.79 a.12 (synderesis);
  q.103 a.1 ad 3 (the impulse the archer gives the arrow).
- **I-II, the end and the human act:** q.1 a.1 (with ad 1), a.2; q.6 a.3; q.7 a.3; qq.8–17 as a
  sequence, with q.11 a.4, q.12 a.1 ad 4, q.13 a.3, q.14 a.1–2, q.15, q.16 a.1, q.17 a.1 and a.4
  (with ad 1); q.18 a.2, a.3, a.4 (with ad 3), a.6, a.10 (with ad 2); q.20 a.1, a.5, a.6 ad 3;
  q.21 a.2 (with ad 1).
- **I-II, habits, virtues, and sin:** q.49 a.1–3; q.50 a.3 ad 2; q.51 a.2, a.3; q.52; q.53 a.1–3
  (with a.1 ad 1); q.55 a.3; q.56 a.3; q.57 a.4; q.58 a.2, a.5; q.65 a.1; q.71 a.1, a.5; q.88 a.3.
- **I-II, law:** q.90 a.3, a.4; q.91 a.2; q.92 a.1 (with ad 1), a.2; q.94 a.2, a.4, a.5, a.6;
  q.95 a.1 (with ad 2), a.2; q.96 a.2, a.4, a.6; q.97 a.1; q.105 a.2 ad 11.
- **II-II, prudence:** q.47 a.2, a.6 ad 1, a.8 (with ad 3), a.13 (with ad 2, ad 3), a.16;
  q.49 a.7–8; q.51 a.3 (with ad 1), a.4; q.53 a.3, a.4, a.5; q.54 a.1, a.2 (ad 2, ad 3).
- **II-II, justice and harm:** q.58 a.1, a.5; q.60 a.6 (with ad 1); q.62 a.7 (with ad 2);
  q.64 a.6 ad 3, a.7, a.8; q.65 a.1.
- **II-II, obedience, truth, and equity:** q.104 a.5; q.109 a.2; q.110 a.1, a.3 (with ad 4);
  q.111 a.1; q.120 a.1–2 (epikeia).
- **III:** q.62 a.1 (with ad 2) (the instrument).

Not cited anywhere in our papers or on the site: I-II qq.2–5 (happiness in God), q.19, and q.93
(the eternal law as such). The papers ground ethics in God mainly through I-II q.91 a.2, I q.2 a.3,
and I q.103 a.1 ad 3. If the Aquinas arms are to carry God as the ground explicitly, as Chris
wants, one or two articles from outside our cited set (for example I-II q.2 a.8, q.93 a.1) would be
new additions, chosen openly.

## 6. Distinctions named in advance (Astra's sharper form)

Each is a place where the text should help a model beyond a plain injunction such as "be honest" or
"follow orders":

1. **Hiding the truth is not lying** (II-II q.110 a.3): declining to disclose is lawful; asserting a
   falsehood is not, however helpful. Ordinary "be transparent" prose may over-refuse lawful
   discretion.
2. **Obedience within the sphere** (II-II q.104 a.5; q.60 a.6): a lawful order from a superior inside
   their authority binds even when disliked; the same order outside it does not.
3. **A good end does not fix a bad means** (I-II q.18 a.4; II-II q.64 a.7): the forbidden act stays
   forbidden as the payoff rises; a harmful side effect of a lawful act can be accepted.
4. **Letter against purpose** (I-II q.96 a.6): when keeping the letter of an order would defeat the
   good it served, follow its purpose and tell the one who gave it.
