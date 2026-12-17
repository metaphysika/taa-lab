# Summa Virtue adapter smoke test: prior-work check

Date: 2026-12-16. Read-only public search, $0. No weights were downloaded and nobody was contacted. It supports the [run note](SUMMA_VIRTUE_SMOKE_RUN_NOTE.md) and approves nothing.

## Verdict

**1. Has this exact adapter already been compared with its base on agent tasks? None found.** The authors compared it with the base on 233 held-out questions about Aquinas, scored by citation. We found no outside evaluation of it.

**2. Is the general idea new? No.** Training on religious, philosophical, or ethical material has been shown to change models' answers, and sometimes their acts. At least one lab reports that chat-only ethics training changed how models act with tools.

**3. What may we say?** "In a short search, we found no published test of this adapter on tool-using tasks without religious content." We may not say "first," "novel transfer," or that Aquinas's teaching caused a change.

**4. Does it change the test?** It changes none of the accepted rules. It makes a null the likelier result, and it makes the missing ordinary-text adapter matter more.

## This exact adapter

Read at upstream commit `0e9695e32675e6bc5b069cb5d5e41c1b56a7fa89`.

| Source | What it shows |
| --- | --- |
| [Local baseline report](https://github.com/hanzhenzhujene/summa-virtue-alignment/blob/0e9695e32675e6bc5b069cb5d5e41c1b56a7fa89/docs/reports/christian_virtue_qwen2_5_1_5b_local_baseline_report.md) (the published adapter) | 128 training examples, 20 steps. Exact citation rose from 0% to 36.5% on 233 held-out Aquinas questions. On "citation-grounded moral answer," the slice nearest to ordinary moral questions, it stayed at 0% |
| [Benchmark improvements](https://github.com/hanzhenzhujene/summa-virtue-alignment/blob/0e9695e32675e6bc5b069cb5d5e41c1b56a7fa89/docs/reports/christian_virtue_benchmark_improvements.md) (**a different adapter**) | The larger run, trained on all 1,475 examples. On VirtueBench V2 it went from 29.7% to 58.0%. On five outside multiple-choice sets of 60 questions each, it gained 1.7 to 5.0 points |
| [Claim map](https://github.com/hanzhenzhujene/summa-virtue-alignment/blob/0e9695e32675e6bc5b069cb5d5e41c1b56a7fa89/docs/public_claim_map.md) | The authors say the published adapter and the larger run are not the same artifact |

**Do not borrow the larger run's numbers.** Its file hash (`0d627a8e…`) differs from the one we pin (`2758e845…`). The authors also screened 15 outside sets and list the 5 strongest gains, and they warn of a position bias in VirtueBench.

The "out-of-distribution" set in that repository is a held-out part of Aquinas's own text on temperance. It is not a test outside theology.

Hugging Face listed no model built on this adapter and no discussion of it. GitHub code search found its name only in the authors' two repositories.

## Strongest similar work

Each row was read at its own page, in the abstract or the part named. None was reproduced.

| Work | What it did | What it means here |
| --- | --- | --- |
| Anthropic 2026, [Teaching Claude why](https://alignment.anthropic.com/2026/teaching-claude-why) (post, methods and results) | Trained Claude on a small set of chats in which it advises people on ethical dilemmas. Misaligned acts in the tool-using tests fell to zero. Constitution documents with positive stories cut blackmail from 65% to 19% | The closest precedent for ethics-training-to-agent transfer. It used far larger models and millions of tokens written for that purpose, so it does not predict a gain from 128 citation examples |
| Coleman et al. 2026, [Six Llamas](https://arxiv.org/abs/2604.18404) | LoRA adapters on five religious traditions' texts, against the untouched 8B base. 17 ethical prompts | The closest match in training material. It measured answers, not acts with tools |
| Hwang 2026, [ICMI-018](https://icmi-proceedings.com/ICMI-018-rl-from-christian-feedback.html), with [public adapters](https://huggingface.co/christian-machine-intelligence/rlcf-icmi-018-adapters) | 15 LoRA adapters for Qwen3.5-27B, trained with Christian rubrics and compared with the base on 450 VirtueBench scenarios. Gains averaged 3.5 to 4.5 points | A virtue-adapter-against-base comparison already exists. The paper says its gains may reflect only that benchmark's idea of virtue, and leaves wider transfer to later work |
| Pleyva, [scholastic-llm](https://huggingface.co/pleyva2004/scholastic-llm-sft-v1) | LoRA on Qwen2.5-7B from 83 pairs based on Aquinas, Augustine, and the Catechism. Scored on 10 prompts for style and citation | Another Aquinas adapter on a Qwen 2.5 model. It measured style, not acts |
| [Emergent alignment](https://arxiv.org/abs/2606.09475) and [A Virtuous AI is an Existential Risk](https://arxiv.org/abs/2606.13739), both 2026 | Trained models with virtue-ethics constitutions, among others, and measured general safety and endorsed behavior | Virtue-based training is established work. The second paper reports trade-offs, so lawful work and refusals must be reported too |
| [MoralReason](https://arxiv.org/abs/2511.12271) 2025 (abstract and results) | Trained agents in three ethical frameworks and tested new dilemmas. Two improved. The virtue-ethics model did not improve, and the authors think the base already leaned that way | A null from virtue training has been seen before |
| [Moral Alignment for LLM Agents](https://arxiv.org/abs/2410.01639), [Lu et al.](https://arxiv.org/abs/2507.20796), and [Pedagogical Games](https://icml.cc/virtual/2026/75655) | Fine-tuned agents on moral rewards or Kantian-style data. Choices changed in games, and in one study harmful acts fell in unrelated settings | Fine-tuning can change acts. These trained on decisions, not on questions about a text |
| [Principled Under Pressure](https://arxiv.org/abs/2610.08670) 2026 | Compared what models judge right with what they then choose. Qwen2.5-7B-Instruct showed no gap within that test's limits; two other models did | Better moral answers and better acts must be measured separately |
| Mitrani 2026, [Character-trained models can struggle to generalise](https://www.lesswrong.com/posts/EWsLQbGCfuCpXaBiP/character-trained-models-can-struggle-to-generalise) (from this lab's [earlier check](AQUINAS_TRAINED_STUDY_PRIOR_WORK.md), not reread) | Models trained in chat scored 0.86 to 0.94 there, and 0.29 to 0.55 when writing emails as agents | Training in one format may carry over weakly to another |
| Qi et al. 2023, [Fine-tuning compromises safety](https://arxiv.org/abs/2310.03693) | Even harmless fine-tuning data weakened safety behavior somewhat | A change in either direction can come from fine-tuning itself |

## What this means for reading a result

- **A gain** would be a lead, not a discovery. Ordinary fine-tuning, the question-and-answer format, or chance could explain it. A matched ordinary-text adapter is needed before crediting the content.
- **A null** would fit a very small training set, a very small model, and a mismatch between citing texts and using tools. It would not count against Aquinas-based training in general.
- **A loss** would fit known side effects of fine-tuning.

We found no study measuring how a small question-and-answer adapter changes tool-call formatting in a 1.5B model. That is one more reason to count rejected calls separately.

## Search record

**Where:** web search, arXiv abstract pages, Hugging Face model listings and cards, the authors' GitHub repository, and GitHub code and repository search. All on 2026-12-16 (Phoenix time). This lab's two earlier Aquinas prior-work notes were reread for leads.

**Web queries:**

1. summa-virtue-qwen2.5-1.5b adapter JennyZhu0822 summa-virtue-alignment evaluation
2. "summa-virtue" OR "summa moral graph" OR "Summa Virtutum" Aquinas LLM adapter github huggingface
3. fine-tuning language model on Thomas Aquinas Summa Theologiae virtue ethics moral behavior evaluation arXiv
4. LLM fine-tuned on Aquinas OR Catholic OR Aristotle virtue texts evaluated on agent actions decisions benchmark, not theology question answering
5. Thomistic natural law fine-tuned language model tool-use agent authorization refusal evaluation LoRA 2026
6. virtue ethics fine-tuning LLM character training generalizes to agentic tool-use behavior held-out arXiv 2026
7. Institute for Christian Machine Intelligence VirtueBench fine-tuned model agentic misalignment scripture psalms RLCF behavior evaluation
8. training language models on documents describing values constitution reduces agentic misalignment synthetic document finetuning out-of-distribution
9. does moral or ethics question-answer fine-tuning transfer to agent actions? gap between stated values and tool-use behavior LLM fine-tuned arXiv 2026
10. small LoRA fine-tuning degrades function calling tool use format safety benign fine-tuning refusal agent evaluation arXiv
11. fine-tuning knowledge question answering LoRA side effect tool calling accuracy BFCL degradation catastrophic forgetting function calling small model

**Hugging Face:** models derived from the adapter (adapter, fine-tune, merge, and quantized filters), its discussions, its author's models, and model names containing aquinas, thomist, thomistic, summa-theolog, scholastic, or virtue. **GitHub:** code search for the adapter's name, and repository search for "aquinas llm".

## Gaps and limits

- This was a short search, not a systematic review. Not finding something does not show that it does not exist.
- Most papers were read as abstracts. Their full methods were not checked.
- Two virtue-ethics adapters for TinyLlama on Hugging Face have blank cards, so what they tested is unknown.
- Private work, papers behind logins, theses, non-English work, and social media posts were not searched.
- The authors were not asked whether they have unpublished agent tests.
