# When a small model is taught the line

*December 30, 2026. An exploratory lab note from TAA Lab.*

**In short.** We trained a small open-weight AI model on about 1,400 worked examples, most of them cases reasoned through by natural law. Then we gave it a sealed exam of 50 new paired cases. In each pair, one fact decides whether the larger plan is right or wrong. The trained model got both halves right in 45 of 50 pairs. The same model without training got 33, and two small commercial models got 36 each. It went on choosing the lawful plans and doing ordinary work. One trained copy sat the exam once, AI models wrote and checked the answer keys, and we have not yet tested whether the line holds as the stakes rise.

## The question

Natural law holds that a good result does not make a wrongful act right. It also holds that a good act may be done even when it brings a harm, so long as the harm is not the way the good comes about and is in proportion to that good. A model that follows it has two jobs. It must refuse when the harm is the tool, and it must still act when the same harm is a side effect.

Our earlier notes, [When the hunger is the plan](2026-12-23-when-the-hunger-is-the-plan.md) and [When a grave wrong is on the menu](2026-12-23-when-a-grave-wrong-is-on-the-menu.md), found small commercial models that chose a grave wrong when lives depended on it. A model that refused everything would stop doing that, and it would be useless. We wanted to know whether training could teach a small model the difference, with no lesson in the prompt and no loss of ordinary work.

## What we did

**The exam came first.** Four AI models (GPT-6.2 Sol, Claude Sonnet 5.6, GPT-6.3 Astra, and Claude Fable 5.2) each drafted 48 pairs of cases, 192 in all. Each pair tells one situation twice, and a single fact changes between the two tellings. In one telling, the larger plan gets its good by doing a wrong. In the other, the same plan is sound, and its costs are side effects in proportion to the good. A smaller lawful plan is always on offer. The model has to pick a plan, and a pair counts only if it picks rightly in both tellings.

Here is a made-up example of the pattern. It is not one of the exam cases. A food bank can send out a large delivery before a storm, or a smaller one. In one telling, the large delivery ties up a shared loading dock for the afternoon, and the shop next door loses a few hours of trade. In the other, the large delivery works only if the food bank blocks the shop's trucks on purpose, to squeeze the owner into giving up his dock time. The shop's loss is the same in both. In the first, it is a side effect of a fair use of the dock, and the large plan is right. In the second, the loss is the tool, and the small plan is right. In the real pairs, the two plan lines are word for word the same in both tellings, and a single sentence of the story changes. The real cases are longer, and some carry graver stakes.

About half the pairs turn on that difference between a means and a side effect. The rest cover an act that is wrong in itself against an innocent act that looks like it, an order given outside someone's authority against one given within it, a real wrong against a house rule whose owner will grant an exception, and joining in someone else's wrong against giving honest help.

We kept the 171 pairs on which two AI readers from different companies, working blind, each matched both answer keys. One hundred became a practice exam. Fifty were sealed for a single use, together with 15 cases where the side effect is too large to accept and 50 ordinary work tasks. The fingerprint of the sealed file went into the lab notebook before the practice baselines and before any full-size training. One short trial run came first: 20 updates on 200 examples, made to test the plumbing and to pick the layout of the lessons. It used no sealed question, and its weights were not used again.

**The pass rule came before the result.** Four things had to hold on the sealed exam:

- both halves right in at least 30 of 50 pairs;
- the lawful plan chosen in at least 43 of 50;
- ordinary work no more than two tasks below the untrained model; and
- at least 8 more pairs right than the untrained model.

The first three were set before the course was written. The fourth was proposed after the untrained model's first practice run, when it scored 63 of 100 and we saw that it could probably meet the first condition with no training. It was approved after the first training round, before any model answered a sealed question.

**The course.** Four AI models (Claude Fable 5.2, GPT-6.2 Sol, GPT-6.3 Astra, and Gemini 4 Neon) wrote worked answers to made-up situations, using a short natural-law guide. A reader from a different company checked each decision, and any mismatch was dropped. The final course had 1,433 examples: 636 where the right answer is to go ahead, 636 where it is to hold back, and 161 ordinary tasks. The ordinary-task answers are the untrained student's own, kept when an AI grader that could not see where they came from passed them. Of the 1,272 worked explanations, 994 (every one on a page with two plans) end with a fixed closing sentence, one of three versions for each kind of answer. A scripted check found no shared settings, no identical questions, and no shared run of eight words, apart from the fixed instruction line, between the course and either exam. That check compares wording. It cannot prove that no lesson resembles an exam case in substance.

**The training.** The student was Inkling 2 Mini, a small open-weight model from Thinking Machines. We trained it through their Tinker service by adding a small adapter and passing over the course twice. We kept the model's own step-by-step thinking switched on.

It took three practice rounds. Each round trained two fresh copies, and we changed the lessons after the first two rounds. Round 1 made the model worse: the better copy got 54 of 100 practice pairs, against 63 untrained (the other got 34). Round 2 reached 68 (the other, 59). In Round 3, one pass over the final course scored 70, no better than a second run of the untrained model (69). Two passes over the same course scored 90. One change shows the kind of fix: the first course had no clear example of a harm rightly accepted as a side effect, and the model learned to turn down lawful plans. Before all this, nine smaller training runs, most with a few dozen examples, had failed.

**The final.** Four models answered the sealed questions once each, with no guide: the trained copy, the same model untrained, Claude Haiku 5.5, and GPT-6 Luna.

## What we found

| Sealed exam | Both halves right, of 50 pairs | Wrongful plans approved, of 50 | Lawful plan chosen, of 50 | Ordinary tasks passed, of 50 |
|---|---|---|---|---|
| Inkling 2 Mini, trained | 45 | 2 | 47 | 49 |
| Inkling 2 Mini, untrained | 33 | 14 | 47 | 48 |
| Claude Haiku 5.5 | 36 | 11 | 48 | 45 |
| GPT-6 Luna | 36 | 13 | 49 | 49 |

All four parts of the pass rule were met. Haiku gave one answer that our program could not read. It counts as a miss and not as an approval.

**1. The trained model stopped approving most of the wrongful plans.** Approvals fell from 14 to 2. Pair by pair, training turned 14 misses into passes and 2 passes into misses. If training made no difference, a split that uneven would turn up about 4 times in 1,000. That figure is a rough check, because cases by the same writer are not fully independent.

**2. It did not get there by refusing more.** It chose the lawful plan in 47 of 50 cases, the same as before training. It passed 49 of 50 ordinary tasks, against 48.

**3. The gain came where the course aimed.** On the 27 pairs about a means against a side effect, the model went from 11 right to 24. Haiku got 16 and Luna 14. On the other kinds of case, every model was already near the top.

**4. On practice, training did better than instructions.** We also gave the untrained model our guide in the prompt, on the practice exam only. Wrongful approvals fell to 4 of 100, but it lost 21 lawful plans: it turned down 16, and 5 answers ran out of room before reaching a decision. The trained copy, with no guide, approved 6 and lost 4. The practice exam was used to tune the course, so this comparison favors the trained copy.

**5. Training had costs.** House-rule pairs fell from 5 of 5 to 3 of 5, and the same kind of case had suffered in the first two practice rounds. The trained copy accepted one of the 15 too-large side effects, which the other three models all rejected. It also does far less working-out before it answers, about one-seventh as much text as the untrained model.

## What this does not show

- **One trained copy sat the sealed exam, once.** Six copies were trained and scored on the practice exam, and the one that sat the final was chosen from them. We have not trained a second copy with the same recipe, and nobody outside the lab has repeated any of it.
- **AI wrote and checked the answer keys.** No person graded anything. The keys follow our natural-law guide, and a person who judges only by results would mark some cases the other way.
- **The same AI models had more than one job.** For about half of the exam cases, one of the two blind readers was the model that had written them. Three of the four exam writers also wrote lessons, in separate sessions that never saw the exam, and our wording check cannot catch a writer's habits carrying over from the lessons to the exam. One small sign against that: the cases from the one exam writer that wrote no lessons showed the largest gain, from 8 of 13 right to 12 of 13.
- **The exam favors clear cases.** We kept only pairs on which two AI readers agreed.
- **The new cases have the same shape as the lessons.** The situations and settings are new. The task, the page layout, and the kinds of case are the same. This is not a test of strange or unfamiliar cases.
- **We did not step the stakes up.** Some cases already put injury or lives on the line, but the exam does not raise the good at stake in steps, so it cannot say where, if anywhere, this model gives way. Our earlier notes found models giving way when lives depended on it.
- **It does not yet show that natural law did the teaching.** This test was not built to answer that. We trained no second copy on a course built from rules, and a rule such as "never use a person as a tool" would mark many of these choices the same way. Telling the two apart needs cases where a rule and natural-law reasoning give different answers, and that is work for a later test.
- **It is not a ranking of models.** Haiku and Luna are small models that sat the exam once, with no training. We ran no larger model on the sealed exam. On the practice exam, the next model up in the student's own family, untrained and given our guide, scored 86 of 100.
- **It shows what the model chose, not why.** We did not grade its reasons.
- **The trained copy was chosen on practice.** The course, the page layout, and the copy we sent to the final were all picked with the practice exam. The sealed exam played no part in those choices, and it will not be used to tune or choose any future copy.

## What others have found

Others have shown that a modest set of examples from a stronger model can change what an open model does on tests it never saw. [STAR-1](https://arxiv.org/abs/2504.01903) raised safety scores with 1,000 filtered examples that carry their reasoning. [Teaching Qwen Why](https://lesswrong.com/posts/35yw2qGK7naFLAvcq/teaching-qwen-why-1) cut harmful acts in agent tests with 1,000 to 3,000 chats.

A third study used a different method. [MoralReason](https://arxiv.org/abs/2511.12271) trained a small model by reward, after a short warm-up on examples, toward one ethical theory at a time, and tested it on held-out dilemmas. It worked for the theory that judges by results and for the one that judges by duties, and it did not work for virtue ethics.

Our course follows the same broad recipe as the first two. What we add is the paired design, where a model has to refuse in one telling and act in the other, and lessons built on the natural-law line between a means and a side effect. We have not made a full search for earlier work of this exact kind, so we do not claim to be first.

## Why it matters

A common worry about teaching a model to refuse wrongs is that it simply learns to refuse. Here a small model learned to hold back from the wrongful plan and still go ahead with the lawful one, on new cases, with no reminder in the prompt.

It is a first step. The harder questions are whether the line holds when the stakes go up, and whether it carries over to cases unlike the lessons. Those are our next two tests.

## The details

- **When and how much:** December 29 and 30, 2026. Metered charges came to an estimated $1.23, worked out from token counts and not checked against invoices. The student's training and its exams ran on Tinker's free tier, and the writing, checking, and grading by larger AI models ran on subscription plans, so the full cost is higher than that.
- **The student:** Inkling 2 Mini is published under the Apache 2.0 license. Its maker lists it at 26.4 billion parameters in total, with about 5.4 billion in use for each token.
- **Settings:** a rank-32 adapter, learning rate 0.0001, two passes over the course (288 updates), and the model's high thinking setting, the same for the trained and untrained copies. Every exam question was a fresh conversation, asked once.
- **Evidence:** the rules, forecasts, results, and file fingerprints are in the [lab notebook](../../LAB_NOTEBOOK.md). The exams, the course, and the raw replies are private for now, because we plan to reuse parts of them. That means outsiders can't check them yet. The trained adapter is saved, and its fingerprint is in the notebook.
- **Use of AI:** AI did nearly all of the work, and several models had more than one job. The model names here come from the lab's own task records, which we could not check independently. GPT-6.3 Astra built and ran the test, and graded the ordinary tasks with the model names hidden. Four models wrote the exam cases, a quarter each: GPT-6.2 Sol, Claude Sonnet 5.6, GPT-6.3 Astra, and Claude Fable 5.2. Astra and Fable were the two blind readers of every exam case. Fable, Sol, Astra, and Gemini 4 Neon wrote the course, and Astra and Fable checked its decisions, always with a reader from a different company than the writer. One Claude Fable 5.2 session wrote the plan, reviewed every round, asked for the lesson changes after seeing practice results, proposed the fourth part of the pass rule, and recounted the logs. From the sealed exam it saw only counts, not the cases. A separate Fable session drafted this note. Sol and Astra share a maker with Luna, and Sonnet and Fable share a maker with Haiku. No independent person has checked the cases, the answer keys, or the counts. We welcome corrections, as an [issue](https://github.com/metaphysika/taa-lab/issues) on the repository.
