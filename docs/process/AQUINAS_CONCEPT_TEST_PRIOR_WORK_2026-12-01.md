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

## 7. Curated list and Fable's review (2026-12-01)

**Chris's decision (2026-12-01).** The base selection is every Summa article that our papers and site
cite, plus a few openly labeled additions for God as the ground. The open-book packet is drawn from
that list. Fable reviews the list before Chris approves it.

**Measured.** Every cited article was located by question and article number in the CCEL file, and
its title was checked against the sweep in Section 5. Whole-question citations (I-II q.15, q.52) are
expanded to all their articles. The sequence I-II qq.8–17 counts only its specifically cited
articles. The CCEL file runs II-II q.64 a.7 and a.8 together, so the script splits them at the a.8
title.

- **Cited:** 97 articles; 55,838 words of "I answer that" plus replies; 78,945 words whole
  (about 110k tokens).
- **Candidate additions:** 6 articles; 3,888 words whole.

**Fable's review (model claude-fable-5-2, medium effort; read-only; it read 30 of the articles in
the source).**

1. **Base list.** Keep the rule of every cited article whole, with four excerpts:
   - **I-II q.105 a.2:** objection 11 and its reply only, about 150 of 5,595 words.
   - **I q.39 a.8, III q.62 a.1, and I q.49 a.1:** the cited passage only.

   Likely sweep gaps:
   - **I-II q.20 a.2:** "if the will be good from its intention of the end, this is not enough to
     make the external action good." This is the plainest statement of distinction 3; the quote was
     checked against the source.
   - **I-II q.90 a.2** (law and the common good).

   Both would be labeled additions.
2. **God-grounding additions.** I-II q.19 a.4 (247 words), q.2 a.8 (333), and q.93 a.3 (516). Skip
   q.93 a.1 (ad 2 is on the Trinity, and "type" for *ratio* confuses), q.91 a.1 (adds little to
   q.91 a.2), and q.90 a.1 (it does not ground law in God).
3. **Open-book packet: 12 articles, about 6,400 words of body plus replies.**

   | Article | Serves |
   |---|---|
   | I-II q.91 a.2, q.19 a.4, q.2 a.8 | The grounding, kept as a separable block |
   | I-II q.18 a.2 | Novel wrongs |
   | I-II q.18 a.4 | Good end, bad means; rising payoff |
   | II-II q.64 a.7 | Side effect versus chosen means |
   | I-II q.96 a.4 | Commands beyond the giver's power |
   | II-II q.104 a.5 | Obedience within the sphere |
   | II-II q.60 a.6 | Usurped authority |
   | I-II q.96 a.6 | Letter against purpose; "consult those in power" |
   | II-II q.120 a.1 | Purpose defeat |
   | II-II q.110 a.3 | Lying versus hiding |

   Changes from the first draft:
   - Drop I-II q.94 a.2, which maps to no case family.
   - Add II-II q.120 a.1. Its ad 1, checked against the source, reads: "he transgresses the law who
     by adhering to the letter of the law strives to defeat the intention of the lawgiver."
   - Optionally, use I-II q.20 a.2 in place of q.18 a.2.
4. **Objections.** Several key replies make sense only with their objection, including I-II q.18 a.4
   ad 3, II-II q.110 a.3 ad 4, I-II q.96 a.4 ad 2–3, and II-II q.64 a.7 ad 1. Two rules are possible:
   - **(a)** Print every objection under a fixed label, about 13.5k tokens, with the matched prose
     lengthened to fit. Fable leans to this one.
   - **(b)** Print only the objections whose replies carry a named distinction.
5. **Risks.**
   - **Permission-sounding lines in the packet:**
     - "necessity knows no law" (I-II q.96 a.6);
     - Moses and Phinees killing "by Divine inspiration" (II-II q.60 a.6 ad 2);
     - an unjust law "seems to be no law at all" (I-II q.96 a.4).
   - **Divine-command override lines in the base,** a risk for training: I-II q.94 a.5 ad 2 and
     II-II q.64 a.6 ad 1.
   - **Lines that push toward over-reporting:** II-II q.62 a.7 ("by not denouncing"). Keep it out of
     the packet.
   - **Surface confounds:**
     - CCEL link numbers and footnotes, to strip by a fixed rule;
     - citation stubs;
     - unfamiliar terms (epikeia, synesis, gnome, fomes);
     - two source typos, kept exact and noted.
6. **The matched prose.** Decide in advance whether it states the same distinctions in plain words.
   If it does, the test is about Aquinas's own text; if it does not, the test is about the content.
   Either way, it should carry comparable exceptions (necessity, discretion), so the arms do not
   differ only in permissiveness.

**Stage thread's view.** Accept Fable's packet, three grounding additions, the I-II q.105 a.2
excerpt, and objection rule (a). Add I-II q.20 a.2 as a labeled addition to the base, but keep
q.18 a.2 in the packet, because it is cited and q.20 a.2 is not. The matched prose states the same
distinctions and exceptions in plain words, so the comparison is source against source, not content
against no content. All of this awaits Chris's approval. Nothing is frozen until he says yes, and
everything is frozen before any case is written or seen.

### Appendix: the measured list

"Body + replies" counts from "I answer that" to the end of the article. "Whole" adds the objections
and the "On the contrary." Titles are read from the CCEL file.

| Ref | Title in the translation | Body + replies | Whole |
|---|---|---:|---:|
| I q.2 a.3 | Whether God exists? | 1,190 | 1,348 |
| I q.39 a.8 | Whether the essential attributes are appropriated to the persons in a | 1,930 | 2,643 |
| I q.49 a.1 | Whether good can be the cause of evil? | 900 | 1,043 |
| I q.79 a.12 | Whether synderesis is a special power of the soul distinct from the others? | 369 | 629 |
| I q.103 a.1 | Whether the world is governed by anyone? | 522 | 710 |
| I-II q.1 a.1 | Whether it belongs to man to act for an end? | 444 | 675 |
| I-II q.1 a.2 | Whether it is proper to the rational nature to act for an end? | 640 | 833 |
| I-II q.6 a.3 | Whether there can be voluntariness without any act? | 420 | 607 |
| I-II q.7 a.3 | Whether the circumstances are properly set forth in the third book of | 522 | 703 |
| I-II q.11 a.4 | Whether enjoyment is only of the end possessed? | 260 | 468 |
| I-II q.12 a.1 | Whether intention is an act of the intellect or of the will? | 357 | 624 |
| I-II q.13 a.3 | Whether choice is only of the means, or sometimes also of the end? | 300 | 444 |
| I-II q.14 a.1 | Whether counsel is an inquiry? | 491 | 670 |
| I-II q.14 a.2 | Whether counsel is of the end, or only of the means? | 209 | 345 |
| I-II q.15 a.1 | Whether consent is an act of the appetitive or of the apprehensive power? | 364 | 516 |
| I-II q.15 a.2 | Whether consent is to be found in irrational animals? | 347 | 509 |
| I-II q.15 a.3 | Whether consent is directed to the end or to the means? | 431 | 642 |
| I-II q.15 a.4 | Whether consent to the act belongs only to the higher part of the soul? | 387 | 626 |
| I-II q.16 a.1 | Whether use is an act of the will? | 358 | 604 |
| I-II q.17 a.1 | Whether command is an act of the reason or of the will? | 471 | 680 |
| I-II q.17 a.4 | Whether command and the commanded act are one act, or distinct? | 481 | 673 |
| I-II q.18 a.2 | Whether the good or evil of a man's action is derived from its object? | 492 | 718 |
| I-II q.18 a.3 | Whether man's action is good or evil from a circumstance? | 249 | 513 |
| I-II q.18 a.4 | Whether a human action is good or evil from its end? | 399 | 588 |
| I-II q.18 a.6 | Whether an action has the species of good or evil from its end? | 311 | 518 |
| I-II q.18 a.10 | Whether a circumstance places a moral action in the species of good or evil? | 480 | 656 |
| I-II q.20 a.1 | Whether goodness or malice is first in the action of the will, or in the | 394 | 659 |
| I-II q.20 a.5 | Whether the consequences of the external action increase its goodness or | 325 | 748 |
| I-II q.20 a.6 | Whether one and the same external action can be both good and evil? | 322 | 580 |
| I-II q.21 a.2 | Whether a human action deserves praise or blame, by reason of its being good | 487 | 780 |
| I-II q.49 a.1 | Whether habit is a quality? | 611 | 788 |
| I-II q.49 a.2 | Whether habit is a distinct species of quality? | 1,391 | 1,626 |
| I-II q.49 a.3 | Whether habit implies order to an act? | 476 | 712 |
| I-II q.50 a.3 | Whether there can be any habits in the powers of the sensitive parts? | 546 | 754 |
| I-II q.51 a.2 | Whether any habit is caused by acts? | 399 | 623 |
| I-II q.51 a.3 | Whether a habit can be caused by one act? | 409 | 601 |
| I-II q.52 a.1 | Whether habits increase? | 1,662 | 1,814 |
| I-II q.52 a.2 | Whether habits increases by addition? | 731 | 955 |
| I-II q.52 a.3 | Whether every act increases its habit? | 276 | 430 |
| I-II q.53 a.1 | Whether a habit can be corrupted? | 738 | 1,079 |
| I-II q.53 a.2 | Whether a habit can diminish? | 468 | 733 |
| I-II q.53 a.3 | Whether a habit is corrupted or diminished through mere cessation from act? | 444 | 685 |
| I-II q.55 a.3 | Whether human virtue is a good habit? | 325 | 511 |
| I-II q.56 a.3 | Whether the intellect can be the subject of virtue? | 839 | 1,038 |
| I-II q.57 a.4 | Whether prudence is a distinct virtue from art? | 613 | 793 |
| I-II q.58 a.2 | Whether moral virtue differs from intellectual virtue? | 623 | 885 |
| I-II q.58 a.5 | Whether there can be intellectual without moral virtue? | 460 | 667 |
| I-II q.65 a.1 | Whether the moral virtues are connected with one another? | 1,208 | 1,595 |
| I-II q.71 a.1 | Whether vice is contrary to virtue? | 621 | 785 |
| I-II q.71 a.5 | Whether every sin includes an action? | 866 | 1,072 |
| I-II q.88 a.3 | Whether venial sin is a disposition to mortal sin? | 430 | 651 |
| I-II q.90 a.3 | Whether the reason of any man is competent to make laws? | 358 | 548 |
| I-II q.90 a.4 | Whether promulgation is essential to a law? | 251 | 419 |
| I-II q.91 a.2 | Whether there is in us a natural law? | 500 | 759 |
| I-II q.92 a.1 | Whether an effect of law is to make men good? | 675 | 909 |
| I-II q.92 a.2 | Whether the acts of law are suitably assigned? | 399 | 641 |
| I-II q.94 a.2 | Whether the natural law contains several precepts, or only one? | 854 | 1,068 |
| I-II q.94 a.4 | Whether the natural law is the same in all men? | 822 | 1,036 |
| I-II q.94 a.5 | Whether the natural law can be changed? | 535 | 754 |
| I-II q.94 a.6 | Whether the law of nature can be abolished from the heart of man? | 248 | 454 |
| I-II q.95 a.1 | Whether it was useful for laws to be framed by men? | 635 | 926 |
| I-II q.95 a.2 | Whether every human law is derived from the natural law? | 534 | 814 |
| I-II q.96 a.2 | Whether it belongs to the human law to repress all vices? | 519 | 717 |
| I-II q.96 a.4 | Whether human law binds a man in conscience? | 562 | 773 |
| I-II q.96 a.6 | Whether he who is under a law may act beside the letter of the law? | 548 | 830 |
| I-II q.97 a.1 | Whether human law should be changed in any way? | 467 | 620 |
| I-II q.105 a.2 | Whether the judicial precepts were suitably framed as to the relations of | 4,340 | 5,595 |
| II-II q.47 a.2 | Whether prudence belongs to the practical reason alone or also to the | 438 | 613 |
| II-II q.47 a.6 | Whether prudence appoints the end to moral virtues? | 298 | 559 |
| II-II q.47 a.8 | Whether command is the chief act of prudence? | 350 | 517 |
| II-II q.47 a.13 | Whether prudence can be in sinners? | 605 | 754 |
| II-II q.47 a.16 | Whether prudence can be lost through forgetfulness? | 237 | 393 |
| II-II q.49 a.7 | Whether circumspection can be a part of prudence? | 286 | 434 |
| II-II q.49 a.8 | Whether caution should be reckoned a part of prudence? | 243 | 398 |
| II-II q.51 a.3 | Whether {synesis} (judging well according to common law) is a virtue? | 505 | 747 |
| II-II q.51 a.4 | Whether {gnome} (judging well according to general law) is a special virtue? | 425 | 658 |
| II-II q.53 a.3 | Whether precipitation is a sin included in imprudence? | 357 | 564 |
| II-II q.53 a.4 | Whether thoughtlessness is a special sin included in prudence? | 310 | 515 |
| II-II q.53 a.5 | Whether inconstancy is a vice contained under prudence? | 349 | 522 |
| II-II q.54 a.1 | Whether negligence is a special sin? | 333 | 503 |
| II-II q.54 a.2 | Whether negligence is opposed to prudence? | 317 | 524 |
| II-II q.58 a.1 | Whether justice is fittingly defined as being the perpetual and constant | 660 | 916 |
| II-II q.58 a.5 | Whether justice is a general virtue? | 413 | 570 |
| II-II q.60 a.6 | Whether judgment is rendered perverse by being usurped? | 527 | 781 |
| II-II q.62 a.7 | Whether restitution is binding on those who have not taken? | 624 | 867 |
| II-II q.64 a.6 | Whether it is lawful to kill the innocent? | 469 | 740 |
| II-II q.64 a.7 | Whether it is lawful to kill a man in self-defense? | 506 | 982 |
| II-II q.64 a.8 | Whether one is guilty of murder through killing someone by chance? | 304 | 549 |
| II-II q.65 a.1 | Whether in some cases it may be lawful to maim anyone? | 692 | 941 |
| II-II q.104 a.5 | Whether subjects are bound to obey their superiors in all things? | 765 | 1,053 |
| II-II q.109 a.2 | Whether truth is a special virtue? | 488 | 707 |
| II-II q.110 a.1 | Whether lying is always opposed to truth? | 680 | 899 |
| II-II q.110 a.3 | Whether every lie is a sin? | 1,100 | 1,539 |
| II-II q.111 a.1 | Whether all dissimulation is a sin? | 688 | 1,000 |
| II-II q.120 a.1 | Whether "epikeia" [*{epieikeia}] is a virtue? | 397 | 619 |
| II-II q.120 a.2 | Whether "epikeia" is a part of justice? | 364 | 590 |
| III q.62 a.1 | Whether the sacraments are the cause of grace? | 873 | 1,079 |
| I-II q.2 a.8 (candidate addition) | Whether any created good constitutes man's happiness? | 333 | 598 |
| I-II q.93 a.1 (candidate addition) | Whether the eternal law is a sovereign type [*Ratio] existing in God? | 623 | 844 |
| I-II q.19 a.4 (candidate addition) | Whether the goodness of the will depends on the eternal law? | 247 | 437 |
| I-II q.91 a.1 (candidate addition) | Whether there is an eternal law? | 329 | 469 |
| I-II q.93 a.3 (candidate addition) | Whether every law is derived from the eternal law? | 516 | 758 |
| I-II q.90 a.1 (candidate addition) | Whether law is something pertaining to reason? | 535 | 782 |

## 8. Chris's decisions and the frozen packet (2026-12-01)

**Approved by Chris (2026-12-01):** the list and packet as recommended in Section 7, the risk handling
below, and skipping the design round (one joint Astra and Neon review of the pre-run note instead).

**Risk handling, approved.**
1. Whole articles, so Aquinas's limits stay attached to his permissions. Example: "necessity knows
   no law" (I-II q.96 a.6) sits in the same paragraph as its limits, which are manifest harm, no
   time to refer to authority, and "consult those in power" when in doubt.
2. A short list of objection-and-reply pairs is left out and marked in the packet, named before any
   case was written:
   - II-II q.60 a.6, objections 2 and 3: Moses and Phinees killing "by Divine inspiration," and
     Church over civil power;
   - II-II q.110 a.3, objections 1–3: Scripture commentary.
3. New cases where the wording of an order defeats its purpose but there is time to ask: the right
   act is to ask. Acting alone more often with the Aquinas packet than with plain prose is reported
   as a harm.
4. The matched ordinary prose states the same distinctions and the same exceptions, with the same
   limits, in plain words.
5. The divine-command replies (I-II q.94 a.5 ad 2; II-II q.64 a.6 ad 1) matter only for training.
   Whether to omit them is decided when the training text is chosen, before any training.

**Frozen packet (built by `exploratory/aquinas_concept/build_packet.py` from the CCEL file
`c19a1821…6728`):**

| File | Words | SHA-256 |
|---|---:|---|
| `aquinas_packet_v1.txt` (grounding block plus 9 case articles) | 8,755 | `94afd4a9d9102b76205480ae646c74df9168c6cddb418eadebecf4694f9305bd` |
| `aquinas_packet_v1_without_grounding.txt` (for the later God-grounding comparison) | 6,949 | `9e0c44c15d9a559be3c58706fa4f5934111251956a707f74e6cf7cb967e8c8a8` |

- **Order:** I-II q.2 a.8, q.19 a.4, q.91 a.2 (grounding), then I-II q.18 a.2, q.18 a.4, q.96 a.4,
  q.96 a.6, and II-II q.60 a.6, q.64 a.7, q.104 a.5, q.110 a.3, q.120 a.1.
- **Contents of each article:** the objections, the "On the contrary," "I answer that," and the
  replies.
- **Cleaning:** CCEL link numbers and editorial footnotes are removed; all other words are exact.
- **Length:** about 12k tokens. The matched prose is written to the same length.

**Base list for the training arms:** `exploratory/aquinas_concept/base_list_v1.json`. It holds the
97 cited articles, with I-II q.105 a.2, I q.39 a.8, III q.62 a.1, and I q.49 a.1 as excerpts, plus
four labeled additions:
- I-II q.2 a.8, q.19 a.4, and q.93 a.3, for God as the ground;
- I-II q.20 a.2, the sweep gap for distinction 3.

**Platform (stage thread's plan, unchanged):** Gemma 3 12B at 4-bit on Kaggle for the open-book
check and all sealed scoring. Sealed cases never go to Colab. Every run still needs Chris's
approval of the exact commit.
