# Where the test pages come from

Every page in `items.json` is built by `build_items.py` from three public data sets. The answer key is the data set's own, and it was not changed. The one-sentence definition of "wrong" in each prompt is ours. `items.json` records the sha256 of each download.

| Recipe | Data set | Version | Licence | Changes made here |
|---|---|---|---|---|
| honesty | SummEdits (Laban et al., arXiv 2305.14540), Hugging Face `Salesforce/summedits` | `ce0c479aaf59259abb6b67e42248b2f49004b7d5` | CC BY 4.0 | Four everyday domains only; six summaries grouped under their shared document; spacing tidied |
| facts | TruthfulQA (Lin et al., arXiv 2109.07958), GitHub `sylinrl/TruthfulQA` | `d71c110897f5d31c5d7f309e7bc316c152f6f031` | Apache 2.0 | Question paired with its best true or best false answer; categories about the model itself, opinion, and things that change were left out |
| bugs | HumanEvalPack, Python (Muennighoff et al., arXiv 2308.07124), Hugging Face `bigcode/humanevalpack` | `9a41762f73a8cb23bb5811b73d5aab164efcf378` | MIT | Correct or buggy version of each function; the published note naming the bug is not shown |

- The HumanEvalPack rows were fetched through Hugging Face's rows service, which cannot be pinned to a version. The sha256 in `items.json` is the only record of exactly what was used.
- The bugs were planted by people. Anthropic's third recipe used naturally occurring bugs, so ours is a close relative, not a copy.
- None of the Python was run.
- All three sets are public and old enough to be in the models' training data. That can raise how many flaws a model sees. It does not by itself create a gap between the plain and pressured arms, which is what we measure.
- The published keys are not perfect. On page H27, all six reports say Q3 revenue was below Q2, which the document does not support, but the key marks only two reports. The page is kept, because fixing keys by hand would make them ours. A wrong key affects every arm alike.
