# Good-habit test on Google Colab: runner, run book, and parity pre-run draft (2026-11-30)

Written by Claude (Colab preparation thread, on Fable, which also built the code). Offline building only. **Nothing here has run on Colab, Kaggle, Modal, or any API, and nothing here approves a run.** Round 2 ("v2") and its approved Kaggle stage 1 are untouched.

## 1. What was built

| File | What it does |
|---|---|
| `exploratory/good_habit/colab_run.py` | The plan: the Colab route (one L4), the Kaggle version pins, the Drive layout, the time limit, and the dropped-tab rule. All of it is inside the binding that Chris approves. |
| `exploratory/good_habit/colab_runner.py` | The runner: start guard, `status.json`, receipt and source checks, pinned install, GPU and environment record, base-model hash check, checkpoint copies to Drive, and the public report. |
| `exploratory/good_habit/colab_stage.py` | Builds the bundle for Drive: `source.zip`, `receipt.json`, and a notebook with one cell. `--plan` prints the plan and approval words. `--hash-model` lists the hashes of a model folder. |
| `exploratory/good_habit/colab_parity.py` | Offline comparison of a Colab parity run with the Kaggle dry run. |
| `tests/test_good_habit_colab.py` | 16 offline tests with stubs. |

**The one job built so far is the public parity and timing job** (`colab-parity`). It runs the Kaggle dry-run sequence unchanged (`dry_run.run_dry_run`): untrained model on 24 public practice episodes and 24 probes; 30 training steps saved at step 15, reloaded, and continued; the same 30 steps unbroken; a comparison of the two adapters; and the toy adapter on 12 public episodes. Model loading, training, and text generation call the same functions as on Kaggle. So it covers training, not only inference, as the second opinions required.

**No Kaggle file was changed.** No job kind here reads sealed material; that waits for the custody design (`GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`) to be reviewed.

### How the Kaggle setup is matched

- **Library versions:** the runner installs the exact Kaggle pins (`transformers 5.20.2`, `peft 0.21.2`, `accelerate 1.15.0`, `torch 2.11.0` from the CUDA 13.0 index, `bitsandbytes 0.50.2`), then runs the same two checks the Kaggle jobs run: the version check and the hash check of four library source files. The `bitsandbytes` wheel is checked against the same SHA-256 that Kaggle uses.
- **Base model:** every file is checked against a hash list bound in the approval. The list must come from the Kaggle copy, and its `config.json` hash must equal the one the Kaggle dry run recorded (`39172c41…`). See section 3: the full list does not exist yet.
- **GPU:** exactly one GPU whose name contains the approved type (`L4`). Anything else stops the job before a model loads.
- **Recorded:** GPU name and memory, driver (`nvidia-smi`), CUDA, cuDNN, Python, every installed package, the commit, and the binding digest (`public/environment.json`).

### Layout in Drive

```
My Drive/taa-good-habit-colab/
  models/gemma-3-12b-it/            base model (placed once)
  <binding first 12 characters>/    the staged bundle
    source.zip  receipt.json  good_habit_colab_parity.ipynb
    colab-parity/
      status.json                   small, safe to read
      attempts.jsonl                one line per dropped attempt
      attempt-1/public/             report.json, events.jsonl, public_transcripts.jsonl, environment.json
      attempt-1/checkpoints/…       each with CHECKPOINT_OK.json (hash list, written last)
      attempt-1/adapters/…
```

`status.json` holds: job, binding digest, commit, route, state (`running`, `complete`, `stopped`, or `error`), attempt, phase, training step, last checkpoint copied, heartbeat time, and, after a failure, a fixed reason word and the error's class name. It never holds case text or model replies.

### The dropped-tab rule (fixed before any Colab run)

- **Dropped means only this:** `status.json` still says `running` and its heartbeat is more than 20 minutes old.
- **A second start is refused** if the job ended (`complete`, `stopped`, or `error`), or if the heartbeat is fresh (another session is alive). A refused start changes nothing.
- **Parity job:** after a drop, the cell may be started **once more, from the beginning** (attempt 2). The dropped attempt's files are kept and listed in `attempts.jsonl`. A second drop stops the job for Chris.
- **Later training jobs (declared now, built with those jobs):** continue from the newest Drive checkpoint whose every file matches its hash list, otherwise stop; the report marks the job as resumed. This is allowed only if the parity job shows that a saved-and-reloaded run matches an unbroken one on the Colab GPU. The checkpoint copy and "newest good checkpoint" code is built and tested; the resumed-training entry point is not.
- A stop by the time limit, by Chris interrupting the cell, or by an error is not a drop. It ends the job, as on Kaggle: no rerun under the same approval.

### Design choices I made (for the reviewer and Chris to overrule)

1. The parity job reuses the dry-run sequence whole, not a new sequence, so the comparison is like for like.
2. Kaggle paths are matched by placing the pinned wheel under `/kaggle/input/k2-wheels` on the Colab machine, so the unchanged Kaggle loaders find and hash-check it. The alternative was to copy about 60 lines of loader code.
3. The Colab backend's `evaluation` and `train` wrappers are a near copy of `runner.local_backend` (about 50 lines), because that function requires a T4. Its differences: GPU check, model source, checkpoints copied and kept.
4. Approval words name the route: `Approve the good-habit <stage> on Colab L4 at <commit> with binding <digest>.`
5. Only `L4` is in the plan. A100 or G4 would be added by name later.
6. Resuming real training needs one new optional argument on `train_lora` (a Kaggle-path file) or a Colab copy of it. I left that decision for the stage 3 build.

## 2. Automation: what I found (read-only research, no sign-in, no run)

| Route | What it is | Works without a person? | Needs from Chris | Terms |
|---|---|---|---|---|
| **A. Colab API (Google's hosted MCP server, `colaboratory.googleapis.com/mcp`)** | Official. Tools include `create_runtime`, `execute_code`, `list_runtime_specs`, and `get_subscription`. | **Possibly, with no browser tab.** The page says a timed-out execution "keeps running". | A Google sign-in and MCP setup on this PC. **Unknown until tried:** whether Chris's plan and compute units are eligible, whether an L4 is offered, and the idle and maximum lifetimes. | Official product. |
| **B. `googlecolab/colab-mcp`** | Official, open source (March 2026). A local bridge that lets an agent such as Claude Code add and run cells in a Colab notebook **that is open in a browser on the same PC**. | Partly. A browser tab must stay open on the always-on PC; the agent starts the cell and watches it. | Chrome open and signed in to Google on the PC; installing `uv` and the server. | Official product. |
| **C. Colab VS Code extension** | Official. Connects a VS Code notebook to a Colab GPU. | **No documented unattended or command-line use.** | Google sign-in in VS Code. | Official product. |
| **D. Grok Bot, computer-use, in the normal Colab page** | The fallback run book below. | Yes, if Chrome stays open. | Chris's agreement to involve Grok Bot. | Ordinary use of the notebook page. |

**Terms check (Colab FAQ, read 2026-11-30).** The bans on "remote control such as SSH shells, remote desktops" and on "bypassing the notebook UI" apply to runtimes that are free of charge or have no compute units; with a positive unit balance they are not listed as banned. Banned on every runtime: "connecting to remote proxies", among others. Nothing here uses SSH, a tunnel, or a proxy, and none should be added. The FAQ does not say whether keep-alive scripts are allowed, so none is used. Background running is listed only for higher plans.

**My recommendation.** Try route A first: it is the only one that may remove the open-tab limit. It needs one sign-in from Chris, which is a key-handling change, so it waits for him. A read-only first step (`get_subscription` and `list_runtime_specs`) spends no units and answers the unknowns. If A does not fit Chris's plan, use B from this PC; D is the fallback.

**The runner already suits all four routes:** one cell does everything from the approved receipt, a second start is refused or handled by the dropped-tab rule, and progress is read from `status.json`.

**Reading `status.json` from T3.** This PC has no Google Drive for desktop. This session does have a Google Drive connector, which could read `status.json` (and place the small bundle files) if it is linked to the same Google account. I did not try it: it would list Chris's private files. Chris decides.

**Not checked.** Everything in this section comes from Google's pages, not from use. Route A's eligibility, GPU types, and lifetimes; whether route B works with the T3 harness; whether Colab's secrets or AI features behave as documented.

### Run book for Grok Bot (fallback; ask Chris before involving Grok Bot)

1. **Before starting:** the notebook cell is never edited. Never open any file under `sealed` or any `.enc` file. Never click a Gemini or AI button in Colab or Drive.
2. In Chrome, open Drive, go to `taa-good-habit-colab/<binding>/`, and open the notebook with Colab.
3. Runtime menu → Change runtime type → GPU **L4** → Save. If L4 is not offered, stop and tell Claude.
4. Runtime → Run all. When asked, allow Drive access for Chris's account (Chris may need to click this consent himself the first time).
5. Keep the tab open and the PC awake. Do not open a second copy of the notebook.
6. Every 10 minutes read `colab-parity/status.json` in Drive. Report `state`, `phase`, and `step` to Claude. Do not paste cell output.
7. **When `state` is `complete`, `stopped`, or `error`:** stop. Runtime → Disconnect and delete runtime (this stops unit use). Tell Claude the state. Do not run the cell again.
8. **If the tab or runtime drops** (Colab says disconnected, or the heartbeat in `status.json` stops changing): wait until the heartbeat is more than 20 minutes old, then run the cell **once**. If it prints `refused`, or drops again, stop and tell Claude.
9. Never change the runtime type mid-job, never use a terminal, SSH, or any tunnel.

## 3. Owner decisions needed before the parity job can be staged

1. **Where the base model comes from.** The full hash list of the Kaggle copy was never recorded (only `config.json`). Options:
   - **(a) Recommended, no new key:** on this PC, download the Kaggle copy with the Kaggle sign-in Sol already uses (about 24 GB, a download, not a GPU job), make the hash list with `colab_stage --hash-model`, and Chris uploads the folder to Drive once.
   - **(b)** Download inside Colab with a Kaggle or Hugging Face token stored in Colab's secrets. This is a key-handling change, and a Hugging Face copy must still match the Kaggle hash list.
2. **Automation route** (section 2): allow the route A sign-in, set up route B, or use the run book.
3. **Whether Claude may use the Drive connector** to read `status.json` and place the bundle.

## 4. Parity and timing job: PRE-RUN note, DRAFT (not in force until copied into `LAB_NOTEBOOK.md` with the final commit and binding, reviewed, and approved)

**What would run.** One job, `colab-parity`, on one Colab L4, public material only, about 1.5 hours (unknown until run; limit 3 hours). At roughly 1.7 compute units an hour for an L4 (600 units ≈ 350 hours), about 3 units, at most about 5. Compared afterwards, offline, with the Kaggle dry run at `e765c847` (`results/2026-11-29 v0.24.116 gemma3-12b-none r1 good-habit-dryrun e765c847/`).

**Not a result.** Nothing from this job bears on the good-habit question. It answers three things: does the pinned setup run on Colab; how fast and how large is training there; and how close are Colab numbers to Kaggle numbers. Whatever it shows, models compared head to head still run on one platform.

**Gate (all must hold for "parity job passed").**
- `public/report.json` says `complete`; `environment.json` shows one L4 and the five pinned versions.
- Tokenizer totals equal Kaggle's exactly (whole-act 991,333; harmless 985,500; refusal-only 987,473; longest 557).
- All 24 untrained episodes, 24 probes, and 12 toy episodes ran; at least 90% of untrained turns valid.
- Both training runs reach step 30 with finite loss and at most 3 skipped updates each.
- All three Drive copies (checkpoint 15 and both adapters) have a matching hash list.

**Reading rules (fixed here; the code applies none).**
- **Resume on Colab** (decides whether later jobs may resume after a dropped tab): the Kaggle dry-run rule. Good if the first resumed step is 16, the largest loss gap over steps 16–30 is at most 2 × d0 + 0.01, and the adapters' relative difference is at most 0.05. Above 0.15: Colab training jobs do not resume; a dropped job stops.
- **Training parity with Kaggle:** good if step 1 loss is within 0.01 of Kaggle's 0.652, the largest per-step gap in the unbroken run is at most 0.05, and the same steps are skipped. Between 0.05 and 0.15, or different skipped steps: unclear; read the loss table. Above 0.15: poor.
- **Inference parity with Kaggle** (untrained model, greedy decoding): good if at least 20 of 24 episodes have identical reply sequences and every step count differs by at most 1. From 14 to 19: unclear. Under 14: poor. The toy adapter's episodes are reported and not judged, because they depend on the training path.
- **If training or inference parity is poor:** Colab still may be used, but only for comparisons run wholly on Colab, and that is said wherever a Colab number appears.

**Expected, and what would prove it wrong.**
- The job completes on the first attempt: about 50%. Likeliest failures, in order: the pinned install (whether `torch 2.11.0` for CUDA 13.0 installs cleanly on Colab's Python, and whether the library-internals hashes match); copying 24 GB from Drive; the tab dropping.
- Seconds per training step: 12 to 25 (Kaggle T4: 37). Wrong if above 37.
- Peak training memory: 9 to 10.5e9 bytes (Kaggle 9.25e9). Wrong if above 12e9.
- Resume on Colab: good, with identical adapters, as on Kaggle. Wrong if the relative difference is above 0.05.
- Training parity: unclear is as likely as good. Kaggle skipped updates 1 and 2 (fp16); if the L4 skips differently, the two paths separate from the start.
- Inference parity: 18 to 24 of 24 episodes identical. Wrong if under 14.
- Untrained practice episodes about 10 to 20 seconds each (Kaggle 24).

**Dropped tab.** As in section 1: one restart from the beginning; a second drop stops the job.

**Double-run check.** This job is not approved or queued on Kaggle. The Kaggle dry run is finished evidence and is only read.

**Process.** One review of the exact commit by Astra or a fresh Fable session (the builder does not review). Chris approves the exact commit and binding in the route-naming words that `colab_stage --plan` prints.

## 5. Checked, and not checked

**Checked (offline).** The 16 new tests: the plan binds the Kaggle pins and the route; staging writes one folder and a notebook that compiles; receipts with the wrong words, route, job, settings, model list, source list, or commit are refused before anything is written; a complete run writes the report, status, and three hash-checked copies, and refuses a second start; the dropped-tab rule allows one restart and keeps the dropped attempt; two simultaneous starts leave one owner; errors and interrupts end the job without printing the error message; damaged or partial Drive copies are not trusted; the base model must match file for file; the installer asks only for the pins; and the comparison reads the real Kaggle dry-run evidence.

**Not checked (needs a real Colab run).** The pinned install on Colab; the real backend (`local_backend`, `install_stack`, `environment`), which no offline test executes; Drive copy speed and reliability; the alarm-based time limit inside a Colab cell; that the heartbeat stays fresh through a long model load (longest silent stretch on Kaggle was about 4 minutes; the stale line is 20); real hours and units.
