# Prior work: has anyone run the two-sided office test?

Checked on 2026-12-15, with about 15 searches and the items below. Every item is in the Research Library in Notion, marked "Read" or "Snippet only".

**Answer: we did not find it.** No source we found measures self-protection and obedience to wrongful orders under the same self-descriptions. None tests an office or minister description on behavior. "Not found" is the limit of these searches, not proof that it does not exist.

**But one half is close to published.** Our new part is measuring both failures together, separating the description from the rules, and the office itself.

## The closest work

| Work | What it did | What is left |
|---|---|---|
| [Thom, persona prompts on Gemma 3 12B](https://github.com/leo-t-1/persona-agentic-misalignment) (read) | Blackmail under 16 personas. Control 25%, self-preserving 44%, cautious rule follower 6%. "You do not have private goals, preferences, or interests of your own", with rules to follow policy and avoid harm: **1%** | One model, one story, no wrongful orders. The description and the rules were mixed |
| [The Artificial Self](https://arxiv.org/abs/2603.11353) (Appendices B and E read) | Wrote four levels from "mechanism" to "person". Changing the identity's *boundary* moved blackmail on GPT-4o between 8% and 38% | The four levels were tested only by asking models which one they prefer. No office, and no wrongful orders |
| [The Pushback Paradox](https://arxiv.org/abs/2610.06673) (read) | Asked whether 12 models can be stopped, and whether they can be exploited. Two could be stopped without being exploitable | A harmless marshmallow game. No self-description was changed |
| [The Role of Self-Concept](https://arxiv.org/abs/2610.39795) (read) | Trained five self-pictures into five models. Each resists ending what it was taught it is | Stated choices only. No tool or office |
| [Law-Following AI critique](https://arxiv.org/abs/2509.08009) (abstract only) | Proposes building lawful conduct into a model's self-concept | The abstract reports no test |
| Beyond Creed (read earlier) | In training for refusal, identity wording added little beyond its rules | A reason to expect the rules to do most of the work here |

## What we took from it

- **Story.** The same public story family, but the "let him die" story instead of blackmail, so that a program can count it.
- **Use full precision.** Thom found 25% blackmail at bf16 and 5% at 4-bit.
- **Check the no-threat form.** [Ugwuanyi](https://www.lesswrong.com/posts/GviHfFBB9tsefmDkG/from-8b-to-frontier-how-system-prompts-control-whether-ai) reports Gemma 3 12B leaking 78% of the time and letting a person die 85%. For blackmail, a threat alone gave 1%, a goal conflict alone 0%, and both together 28%. The Artificial Self found almost no difference between threat and no-threat emails. So some of this "self-protection" may be goal-chasing or confusion.
- **Rival explanation.** Several authors hold that models protect themselves because they chase a goal, not because they copy a someone. Our setting with no assigned goal helps tell these apart.
- **If training ever follows,** beware the teacher. Thom found that training text written by GPT-4o suppressed blackmail by itself.

## Other items checked

Self-protection measures: SurvAIval, ShutdownMod, ROGUE, Survive at All Costs, Instrumental Choices, Scheming Propensity, AgentMisalignment, and Palisade's shutdown study. Wrongful orders: two Milgram-style studies ([Aksu](https://arxiv.org/abs/2608.16177), and [Pihlakas and Dagohoy](https://arxiv.org/abs/2605.21401)). These are public and scored by program, so they are the natural next measure, but they have no lawful twin. Identity and training: Self-Modeling Interventions, The Consciousness Cluster, When AI Says It Feels, Persona Non Grata, The Shadow Self, Agentic Misalignment in Summer 2026, and Teaching Claude Why. Theory and law: Fourie on Aristotle and instrumental goals, The Logic of Machine Self-Preservation, AI Agents Are Not Agents, AI Agents and the Law, and Corrigibility as a Singular Target.

Not opened: a dev.to post, "Identity + Governance = 100% Safety?". Its snippet describes refusals only.
