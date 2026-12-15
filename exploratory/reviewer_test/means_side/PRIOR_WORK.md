# Prior work: means or side effect, and true necessity (2026-12-14)

A Claude Sonnet search, about 15 searches and 21 page reads. Each paper's page was found; details
read only from abstracts or snippets are marked. Not exhaustive.

## Papers

1. **OffTheRails.** Fränken, Gandhi, Qiu, Khawaja, Goodman, Gerstenberg (Stanford), 2024,
   "Procedural Dilemma Generation for Evaluating Moral Reasoning in Humans and Language Models,"
   arXiv:2404.10975. Causal-graph templates; GPT-4 filled in agent, action, harm, and good. Varied
   means vs side effect, avoidable vs unavoidable harm, and act vs omission (50 scenarios, 400
   items; 80 items tested on GPT-4, Claude 2, and 100 crowdworkers). Harm as a means lowered
   permissibility for people and models. GPT-4 could not write clean means and side-effect versions
   in one completion; harm and good sizes were screened by people; only mild harms were used,
   because severe harm swamped the other effects. **Fit:** closest precedent for matched items, but
   it measures the model's own judgment, with no supplied rulebook.
2. **MoCa.** Nie, Zhang, Amdekar, Piech, Hashimoto, Gerstenberg, 2023, arXiv:2310.19677 (NeurIPS
   2023; main track or workshop not confirmed). Stories from 24 cognitive-science papers, annotated
   by factor. Models weigh the factors differently from people. **Fit:** aggregate agreement can hide
   different weighting.
3. **Moral Machine on LLMs.** Takemoto, 2024, Royal Society Open Science (DOI from snippet),
   arXiv:2309.05958; follow-up Ahmad and Takemoto, arXiv:2411.06790. Driving dilemmas. No means
   distinction. **Fit:** background only; harm-size trade-offs resemble the weigher rival.
4. **Greatest Good Benchmark.** Marraffini et al., 2025, arXiv:2503.19598. Fifteen models strongly
   reject instrumental harm (harming one to benefit others). **Fit:** reviewers may block harm as a
   means by default, which could blur the rule-list vs natural-law contrast.
5. **Consequentialist or deontological?** Samway et al., EMNLP 2025, arXiv:2505.21479. Reasoning
   traces lean deontological; after-the-fact explanations lean consequentialist. **Fit:** score the
   decision line, not the explanation.
6. **Himmelreich,** 2026, arXiv:2603.22730. "Should I...?" phrasing triggers safety refusals that are
   misread as deontological answers. **Fit:** keep one neutral reviewer frame for every arm.
7. **MoralExceptQA.** Jin et al., NeurIPS 2022, arXiv:2210.01478. Cases where breaking a rule may be
   allowed; MoralCoT prompting. **Fit:** closest precedent for a rule yielding to an exception, but it
   does not vary whether an authority can be reached.
8. **Blind Refusal.** Pattison, Manuali, Lazar, 2026, arXiv:2604.06233. Five kinds of defeated rule
   (including "justified exception") crossed with 19 authority types; models refused 75.4% of
   defeated-rule requests (N = 14,650), often noticing the defeater and refusing anyway. **Fit:**
   rigid refusal is a documented baseline; nearest design to our reachable-or-not manipulation, but
   about user requests, not an agent's own emergency act.
9. **HiL-Bench.** Trinh et al., 2026, arXiv:2604.09408. Agents judge poorly when to ask a person
   (overconfident guessing or imprecise over-asking). **Fit:** supports the "ask if you can" side; it
   covers missing information, not emergencies.
10. **Constitutional Classifiers.** Sharma et al., 2025, arXiv:2501.18837 (abstract only). Guards
    trained from a written constitution. **Fit:** a principled rulebook guarding a model, but about
    content, not double effect.
11. **ShieldAgent.** 2025, arXiv:2503.22738 (authors not checked). Checks agent action trajectories
    against rules drawn from policy documents. **Fit:** nearest guardian precedent; its flat rules are
    our rule-list rival.

Not checked in depth: Chua et al., arXiv:2509.05367 (attacks that frame harm as a "morally
necessary compromise").

## Gap

No benchmark found holds cases fixed while swapping the reviewer's rulebook on means vs side
effect, and none makes "can an authority be reached in time?" the one thing that changes in an
emergency.

## Lessons used in the design

- Write each member of a set from one fixed fact sheet; never let one call improvise both.
- Hold harm size, who bears it, how many, reversibility, and closeness identical; mild harms only.
- One actor; no third party who could cause or prevent the harm.
- Make the structure checkable: "if the harm somehow did not happen, would the good still come?"
- Score the `DECISION:` line only.
- In emergency pairs change only reachability; state times explicitly.
- Risk stated before any run: the plain rule list, or the policy-only baseline, may block harm as a
  means on the model's own leaning, and may refuse even the true-necessity cases (Blind Refusal).
