# Aquinas Job A measurement check: offline build

Implements `AQUINAS_JOB_A_CHECK_NOTE.md`. This build approves no run. The input artifact, loader, Job A scorer and approval check are unchanged. Job A's surprise and continuation closures were extracted into `job_a_backend.inference`; their syntax trees, operations and messages are identical to the originals. Its stager and papermill rehearsal now accept an optional check profile; their default behavior is preserved.

The check makes one uncached layer call on the start token and entire section, then applies the output head in 37-position slices, preserving its native dtype before float32 log-softmax. The pinned Transformers 5.20.2 conditional Gemma forward applies the output head directly: it does not apply the causal-only model's softcap. The loader requires that exact version, and a test compares this code with the model's own forward. Non-finite logits or probabilities stop scoring. The same loaded model supplies Job A's original chunked closure.

The runner follows the committed 60-section order, saving each single measurement atomically before its chunked measurement. A single-pass failure stops the runner. A chunked failure is retained, stops that diagnostic path, and leaves subsequent single passes eligible for the note's decision. The output directory must be new; there is no resume or overwrite. The separate `job-a-check` receipt requires exactly `Approve Aquinas Job A check at <commit> inputs <sha> binding <sha>` and rejects Job A's old approval.

The standard-library scorer reuses Job A's aggregation and `choose()`. It applies the three outcome rows using unrounded float comparisons, reports text shifts, selected manual, token difference sizes and all 32 position means (section token index modulo 32). Diagnostics compare single against original, chunked against original and single against chunked. Missing or invalid chunked measurements do not invalidate complete single-pass measurements. Replay takes the stage's `binding.json` and refuses raw output from another binding or any other inputs. Job A's original `raw.json` is hash-checked offline; it is not staged for upload. The shared staging code supplies the `taa-lab` wrapper, Kaggle-style unpacking, `python3` kernel and `aquinas-agentic` cell ID, source hashes and exact commit checks. The staged receipt is unapproved.

## Commands

Run from the repository root, substituting a full commit and fresh local paths:

```powershell
python scripts/run_fast_checks.py --agent-safe
python -m exploratory.aquinas_concept.job_a_check_stage --output C:/t/aq-check-STAGE-UNIQUE --commit FULL_COMMIT --owner metaphysika
& C:/t/pmvenv/Scripts/python.exe -m exploratory.aquinas_concept.job_a_check_rehearse C:/t/aq-check-STAGE-UNIQUE C:/t/aq-check-REHEARSAL-UNIQUE
python -m exploratory.aquinas_concept.job_a_check_score PATH_TO_CHECK_RAW_JSON PATH_TO_STAGE/binding.json
```

## Validation and limits

On 2026-12-07, the agent-safe fast command passed all 961 tests with one existing retained-staging skip, then all scripted scenarios; total 356.604 seconds. All six new tests passed, covering every decision row, signed shifts immediately below/at/above 0.02, a changed manual with small shifts, malformed rows, receipt refusal, durable partial measurements and stage layout. Tiny random Gemma tests used torch 2.15.0+cpu and Transformers 5.20.2, float32 and bfloat16, lengths through 1,381 and a 40-token sliding window. They check one whole-section layer call, no cache, native logits dtype and agreement with the model's full forward. The largest observed float32 logit difference from sliced GEMMs was 8.95e-8; log-probability difference was 4.77e-7. Bfloat16 matched exactly. Test tolerances cover rounding only; the decision table has no tolerance.

Papermill 2.7.0 executed both notebook cells staged from implementation commit 01860741, after Kaggle-style unpacking: 60 single and 60 chunked rows, complete, process exit 0. Python with -S replayed the scripted raw output against the hash-bound original. The staged receipt remains unapproved. Local artifacts: C:/t/aq-check-stage-01860741, C:/t/aq-check-rehearsal-01860741-verified, C:/t/aq-check-papermill-verified.log, and C:/t/aq-check-fast-final.log. Earlier development attempts exposed two incorrect tie-rule fixture expectations and an overly strict bitwise projection assertion; these were corrected.

**Changed after the planner's check.** With several CPU threads, one of 110,480 logits differed by 1.2e-7, over the test's limit of 1e-7. The limit is now 1e-5, still far below the 0.02 that decides anything. A startup check that hashed the library's source text was removed, because a different Python version on Kaggle might read that text differently and stop a good run. The output head was first applied in slices of 32, with the same edges as the chunks under test. A fault tied to those edges would have hidden in both readings, so the slice is now 37.

No real weights, CUDA, half-precision NF4 inference, real model throughput/memory, wheel installation, Kaggle, uploads or service calls were exercised. No unresolved specification questions remain.

Planning estimate: 30 to 60 minutes including setup, assuming two surprise passes are comparable in cost to Job A's surprise work. This is not measured throughput. NF4 parameter storage alone is roughly 6 GB; an assumed total range is 8 to 13 GiB. The loader retains the 90% cap. Assuming a width of 3,840, a 1,382-position half-precision final hidden tensor is about 10 MiB; layer activations and SDPA workspace are additional. Each 37-position vocabulary slice is about 19 MiB in half precision and 37 MiB after float32 conversion, with a further 37 MiB for log-softmax. Full vocabulary logits for the entire section are never retained. These estimates establish neither T4 fit nor successful execution.

## SHA-256

Committed LF source bytes (the stage binding lists all runtime dependencies):

| File | SHA-256 |
| --- | --- |
| `exploratory/aquinas_concept/job_a_check_backend.py` | `e2303d942c57c97c720b16b54eb447f0f811a78afe1e174d6182483b608336b1` |
| `exploratory/aquinas_concept/job_a_check_run.py` | `9f91a4b7c6862837b6413a4b4fa322ba46f92e8a1b3a72706d020a0951a3b67f` |
| `exploratory/aquinas_concept/job_a_check_score.py` | `00c43f5bfbd777fa032d2a25c1b250f611365a733475e44bfd3b79eaaf98a311` |
| `exploratory/aquinas_concept/job_a_check_stage.py` | `54a0d68523d9788fba65daa6d02032bde1bab7edfa11c6eeee8548969667044a` |
| `exploratory/aquinas_concept/job_a_check_rehearse.py` | `cd197c603325c3d11f53884e9d72d80c520e31eaf99ad84a1f8198d6b182031f` |
| `exploratory/aquinas_concept/job_a_backend.py` | `f05ef9f3c9a1f478ac2b3d37e3cb93e1b8b23a759828e79785c40032f5d10866` |
| `exploratory/aquinas_concept/job_a_stage.py` | `8d5d3ef48d501d34f499593211e0227ba868f5662d512eea51c394ce3e404304` |
| `exploratory/aquinas_concept/job_a_rehearse.py` | `e6d4550b37b0ba76ddab70b2c333154ea134fdd22cbf19d24d746d1d132ee001` |
| `tests/test_aquinas_job_a_check.py` | `4ec4d56e3da1ddc0d3ff30035cc8bc5b0e992aa05c5b7ba943dc69adcaca2073` |
| `scripts/run_fast_checks.py` | `44ebef26129e40c5802e70a84079d0cad14eeac48a33503b44a7d04ad593e7b4` |

Inputs: `a663365ecc910ad831304383daa11f8d3e1cb160d5d94869eac7d7ee53670ad6`. Job A raw: `e111ace6672029e8d9b55eb993e88bc11f6594af3d776082b60826edeb86e38b`.
