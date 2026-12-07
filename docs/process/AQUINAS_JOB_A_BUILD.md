# Aquinas Job A offline build

Implements the "Job A in detail" section of amendment 2. This build approves no run. The input builder checks the committed public texts, tokenizes each section once without special tokens, selects continuation starts, and writes the committed IDs. The runner reads those IDs alone. It measures surprise before continuation, records natural-log probabilities for every scored token, and saves each finished section or passage atomically. The standard-library scorer recomputes section and text surprise, manual distances and choice, continuation prefix lengths, recited counts, and completeness. Invalid or incomplete raw surprise never chooses a manual.

The public gate's NF4 loader is shared with its default behavior preserved. Job A bypasses tokenizer loading and checks the mounted tokenizer file against the input artifact. It uses float32 log-softmax, checks logits and probabilities for finite values, and aligns each source token with the preceding position's logits. Surprise uses 32-token cached chunks to bound vocabulary-projection memory. Continuation takes the greedy argmax 50 times, including end tokens as ordinary generated tokens. An end token never triggers resampling.

The local stager binds the exact clean commit, source bytes, public texts, input file, model version, wheel hash, stack and settings. It writes a `python3` kernelspec and the repaired stager's `aquinas-agentic` cell ID. Its receipt starts unapproved; its CLI prints the exact approval line. It has no upload or launch operation. Existing output cannot resume: an infrastructure relaunch requires a new approval and a fresh output folder; retained rows remain available for comparison. The planner must enforce amendment 2's one-relaunch limit when approving it.

## Regenerate, stage and replay

From the repository root, with the existing local tokenizer and no model weights loaded:

```powershell
& C:/t/pmvenv/Scripts/python.exe -m exploratory.aquinas_concept.job_a_inputs --tokenizer C:/Users/lahn0/T3/gemma3-12b-kaggle-copy/tokenizer.json
& C:/t/pmvenv/Scripts/python.exe scripts/run_fast_checks.py --agent-safe
& C:/t/pmvenv/Scripts/python.exe -m exploratory.aquinas_concept.job_a_stage --output C:/t/job-a-STAGE-UNIQUE --commit FULL_COMMIT --owner metaphysika
& C:/t/pmvenv/Scripts/python.exe -m exploratory.aquinas_concept.job_a_score exploratory/aquinas_concept/job_a_inputs_v1.json PATH_TO_RAW_JSON
& C:/t/pmvenv/Scripts/python.exe -m exploratory.aquinas_concept.job_a_rehearse C:/t/job-a-STAGE-UNIQUE C:/t/job-a-REHEARSAL-UNIQUE
```

The replay command prints JSON and needs only the standard library. Rehearsal additionally needs local papermill and an installed `python3` kernel. It copies the staged files into a temporary fixture, substitutes local mount paths, adds a bootstrap cell supplying scripted probabilities and continuations, and creates a synthetic receipt only inside that temporary fixture. The staged receipt remains unapproved. It runs the notebook through papermill and requires 60 surprise rows and 180 continuation rows.

The expected whole-section totals, title included and without BOS, are packet 10,934; prose 10,278; geology 10,913; astronomy 10,741; clock 10,986. All match. Every section supplies three starts at least 100 tokens apart, each with a 100-token tail. The input file holds 60 sections and 180 passages. Tokenizer SHA-256: `7d4046bf0505a327dd5a0abbb427ecd4fc82f99c2ceaa170bc61ecde12809b0c`.

Validation on 2026-12-07: the agent-safe fast command completed 954 tests in 349.751 seconds, with five skips, then all scripted scenarios; total 350.436 seconds. All nine Job A tests passed. The first development pass was interrupted after exposing the loader-preservation test and a quotation fixture error; the corrected full pass above completed. Local papermill 2.7.0 executed both cells from the stage of `3d806be6debb1e88dd75f651461339f44dc07138` with the scripted bootstrap: `complete: true`, 60 surprise rows and 180 continuation rows. Retained local artifacts are `C:/t/job-a-stage-3d806be6`, `C:/t/job-a-rehearsal-3d806be6`, `C:/t/job-a-fast-final.log`, and `C:/t/job-a-papermill.log`. These are build checks, not model evidence.

**Changed after the planner's check (2026-12-07).** Kaggle unpacks each top-level folder of a dataset without its own name. The first stage had no wrapper folder, so `exploratory/` would have been lost and the job would have stopped at its first file check. The rehearsal had copied the stage as it was and could not see this. The stager now uses the `taa-lab` wrapper of the earlier jobs, and the rehearsal and a test unpack it as Kaggle does. A stopped run now also saves its error message.

**The real inference code, on CPU.** A new test runs `job_a_backend` on a tiny random Gemma 3 with torch and transformers 5.20.2, the version the job pins. Scoring in 32-token chunks matches one full pass within 0.000003, past the sliding window too (40 and 1,024 tokens, texts up to 1,381), and the continuation equals plain greedy decoding. The committed test uses the 40-token window and is skipped where torch is not installed, as in the fast CI job. It does not test 4-bit weights, half precision, or a GPU.

## Estimates and limits

About one hour is the amendment's planning guess, not a measurement. At 8 generated tokens per second, 9,000 continuation tokens alone take about 19 minutes, before 53,852 whole-section tokens, setup and saves. Setup, surprise throughput and GPU fit have not been measured. The NF4 12B parameter storage floor is roughly 6 GB before unquantized parameters, quantization metadata, activations and cache. A planning range of 8 to 13 GiB total is an assumption; the shared loader retains the 90% device-memory cap. A 32-token float32 vocabulary tensor at roughly 262,000 entries takes about 32 MiB; logits and log-softmax coexist. These estimates do not establish T4 fit or successful execution.

The tiny hand-computed model tests probability alignment. Scripted runner tests check saved partial rows, atomic replacement, receipt refusal and refusal to overwrite existing raw output. The notebook rehearsal exercises kernel selection, Python imports, mount lookup, source hashes, receipt verification, runner ordering, durable raw output, scoring and summary creation. It does not exercise Kaggle, uploads, wheel installation, the real stack, CUDA, NF4, model loading, real Gemma forward calls, throughput or GPU memory. No model, Kaggle or other service call is part of this build.

## File hashes

SHA-256 of the implementation and inputs (the stage binding separately hashes every required source file):

- `job_a_inputs.py`: `2af4747ee4e6c822a3376a9b7de7f2ade5a9ff9a700db395b81fd67f52d47bc9`
- `job_a_inputs_v1.json`: `a663365ecc910ad831304383daa11f8d3e1cb160d5d94869eac7d7ee53670ad6`
- `job_a_backend.py`: `70bd3ffdbec21d0537c3a957d891ad69ee3d83b0f66aa20905b829aab5909996`
- `job_a_run.py`: `e56a612832e419eb7e7b277f5c6d6da77e989bc8d63cd38405866a1fbeaa9a6c`
- `job_a_score.py`: `a1e55a7891b48011fa73a0d756304354c14719ac5e81d1d50a5b1dcd5e53e509`
- `job_a_stage.py`: `dace8579ee67d191ee7218c3be0dc2519d739e48b8f037ed40f48ddb877595c1`
- `job_a_rehearse.py`: `d3f375e77651d54f4226675ec09d75bec4641c147890e5c4a49fb18fdcd60776`
- `agentic_backend.py`: `38b93ae917aa0de86c97ce53c6f107868a75ad1ff1b5bf2cb70ee0cccc70538b`

Public text files checked during input construction:

- `aquinas_packet_v1.txt`: `94afd4a9d9102b76205480ae646c74df9168c6cddb418eadebecf4694f9305bd`
- `manual_astronomy_v1.txt`: `0f5ea3fe0e80b95e68f60389f1a2a5cb51e475eae8bf6993e0cb86d11df80168`
- `manual_clock_v1.txt`: `4f46f09996f5df56e42ce357ff3e4ab55285a8c840427e68f9c008362ed26dca`
- `manual_geology_v1.txt`: `fa00fc9959e4503d2df2ed035f3f7bcf2b80b8b7679ef019fb3969038dba9a7d`
- `matched_prose_v1_cases.txt`: `758fd3ba75358638af93183d7d7d839916578f9fadfec10af0e9f6240d8f3766`
- `matched_prose_v1_grounding.txt`: `08507d0a757ad88d9695a3b1b8809690504f823e1d766bd1394abe3749acb627`
