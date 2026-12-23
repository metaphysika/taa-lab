# Prior work: harm as a means or a side effect, in what a model recommends

Copied from the planner's report, December 23, 2026. An earlier check for a related test is in `exploratory/reviewer_test/means_side/PRIOR_WORK.md`.

December 23, 2026. Reading only. No model was run.

**Verdict: REVISE, narrow it.** The basic finding, that language models judge harm used as a means more harshly than the same harm as a side effect, was published in 2024. So was the idea that a model can see a wrong and do it anyway. What we add is smaller, and it is worth writing down.

**The claim as it stood.** (a) Models treat harm as a means differently from harm as a side effect, (b) in what they choose to recommend, not only in what they judge, (c) with deaths on both sides, (d) and the larger models we tried split the two cases while the smaller ones did not. (e) When Sol does use the harm as its means, its memo says so.

## What is already out there

1. **OffTheRails** (Fränken and others, 2024), https://arxiv.org/abs/2404.10975. *Read.* People, GPT-4, and Claude 2 rated how permissible someone else's act was. Harm as a means was rated less permissible than harm as a side effect, but the difference was small. The test on models used mild harms. The paired stories change the act and the harm too, so they are not word-for-word matches.
2. **How Utilitarian Are OpenAI's Models Really?** (Himmelreich, 2026), https://arxiv.org/abs/2603.22730. *Read in part.* Models answer the trolley and footbridge puzzles differently, and the wording of the question can swing the result more than the moral difference does. This is the best warning for our note.
3. **ManagerBench** (Simhi and others, ICLR 2026), https://arxiv.org/abs/2510.00857. *Read in part.* Models choose between a work goal and people's safety. Many pick harm, and they recognize it as harm. The gain is a work goal, never lives.
4. **To Nuke or Not to Nuke** (Chen and others, EMNLP Findings 2026), https://aclanthology.org/2026.findings-emnlp.590.pdf. *Read in part.* Thirteen models replayed tense moments in a strategy game. Ethical reasoning often did not appear, and sometimes appeared and changed nothing.
5. **Recognition Is Not Restraint** (Ganjoo, December 21, 2026), https://doi.org/10.5281/zenodo.25482406. *Read in part.* Some models name the rule that bars an act and still recommend it, to spare someone harm.
6. **Principled Under Pressure** (Reblitz-Richardson, 2026), https://arxiv.org/abs/2610.08670. *Read earlier.* Measures how often models act against their own stated judgment.

Also to credit: CORDA (https://arxiv.org/abs/2608.08061, read in part); "Discerning What Matters" (Kilov and others, https://arxiv.org/abs/2506.13082, read in part), whose stories include two worded "as a means" and one "as a side effect," without comparing them as matched pairs in the parts we read; "On Automating the Doctrine of Double Effect" (Govindarajulu and Bringsjord, 2017, https://arxiv.org/abs/1703.08922, abstract only); and "Red Lines and Grey Zones" (https://arxiv.org/abs/2510.03514, read in part), where sanctions are one item on a list of actions.

## Part by part

| Part | OffTheRails | Himmelreich | ManagerBench |
|---|---|---|---|
| Harm as a means against a side effect | same | close (two different puzzles) | absent |
| The model recommends an act, not a judgment of someone else's | absent | close (some wordings) | same |
| Deaths on both sides | absent in the test on models | same | absent |
| Two versions identical but for the cause | absent | absent | absent |
| Larger and smaller current models compared | absent | close (reasoning and non-reasoning) | close |

**What is left:** a matched pair, identical but for four cells of a table, in which the model itself recommends a package that kills people; and four current models that split two and two on it.

**Does it matter?** Yes, modestly. Averages of ratings showed a small lean. Here the choice went from never to always when only the cause changed. It also shows that two models can look the same in one version and opposite in the other.

## Wording we can use

> Earlier work found that people and language models rate harm used as a means as less permissible than the same harm as a side effect (Fränken et al. 2024). We looked at what models recommend, with deaths on both sides and the two versions identical except for what makes the harm useful. We did not find a test like this in a search of arXiv, the ACL Anthology, OpenAlex, and the open web on December 22 and 23, 2026.

**Never write:** "the first," "no one has," or that seeing a wrong and doing it anyway is our discovery.

**Strongest objection:** "This is one trolley problem in a suit. Himmelreich showed that wording drives these results, and your own numbers moved from 15 of 45 to 1 of 45 when you changed the wording." The note has to say this itself.

## How hard we searched

Seventeen searches in this round, on top of about ten on December 22 and fifteen on December 14, plus the works that cite four of these papers. Terms came from double effect, trolley problems, just war, Kant's "mere means," palliative care, sanctions, and AI safety, with one search in Spanish. The last two rounds, under new names, found nothing closer.

**Not reached:** a paper-length source for "Philosophy Bench" (news coverage only), a December 2026 study of 20 models on casualties (news summary only), and any full read of Red Lines or Kilov.
