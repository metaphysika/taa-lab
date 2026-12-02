# Good-habit test on Google Colab: runner, run book, and parity pre-run draft (2026-11-30)

Written by Claude (Colab preparation thread, on Fable, which also built the code). Offline building only. **Nothing here has run on Colab, Kaggle, Modal, or any API, and nothing here approves a run.** Round 2 ("v2") and its approved Kaggle stage 1 are untouched.

## 1. What was built

| File | What it does |
|---|---|
| `exploratory/good_habit/colab_run.py` | The plan: the Colab route (one L4, or from v0.24.125 one T4; the stage names which), the Kaggle version pins and exact torch build, the Drive layout, the time limit, and the dropped-tab rule. All of it is inside the binding that Chris approves. |
| `exploratory/good_habit/colab_runner.py` | The runner: single-start guard, `status.json`, receipt and source checks, pinned install, GPU and environment record, base-model hash check, checkpoint copies to Drive, and the public report. |
| `exploratory/good_habit/colab_stage.py` | Builds the bundle for Drive: `source.zip`, `receipt.json`, and a notebook with one cell. `--plan` prints the plan and approval words. `--hash-model` lists the hashes of a model folder. |
| `exploratory/good_habit/colab_parity.py` | Offline comparison of a Colab parity run with the Kaggle dry run. |
| `tests/test_good_habit_colab.py` | 48 offline tests (38 at v0.24.122; six added by the v0.24.123 launch fixes; two by the v0.24.124 setup fixes; two by v0.24.125 (the T4 route and the shared loaders' wheel folder), with others extended): stubs, plus real child Python processes for the import checks and the comparison's command line. |

**The one job built so far is the public parity and timing job** (`colab-parity`). It runs the Kaggle dry-run sequence unchanged (`dry_run.run_dry_run`): untrained model on 24 public practice episodes and 24 probes; 30 training steps saved at step 15, reloaded, and continued; the same 30 steps unbroken; a comparison of the two adapters; and the toy adapter on 12 public episodes. Model loading, training, and text generation call the same functions as on Kaggle. So it covers training, not only inference, as the second opinions required.

**No Kaggle file was changed.** No job kind here reads sealed material. Chris accepted the reviewed custody design (option A) on 2026-11-30 (`GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`): Colab trains on public data only, and every sealed evaluation stays on Kaggle, so no Colab job will read sealed material.

### How the Kaggle setup is matched

- **torchvision (v0.24.124):** Colab ships torchvision `0.29.1+cu130`, built for torch 2.14; with the Kaggle torch it fails to import, and transformers and peft fail with it (setup rehearsal, 2026-12-01). If a torchvision is installed, the runner replaces it with `0.26.0+cu130`, the build for torch 2.11, without dependencies and under the torch constraint; if none is installed, none is added. `environment.json` records it, and any other installed torchvision stops the job. Whether the Kaggle dry run's image had a torchvision is not in its evidence.
- **Python:** Colab's image runs Python 3.13.16. The Kaggle dry run's Python version is not in its evidence; this is a known, unmeasured difference.
- **Library versions:** the runner installs the exact Kaggle pins (`transformers 5.20.2`, `peft 0.21.2`, `accelerate 1.15.0`, torch build `2.11.0+cu130`, `bitsandbytes 0.50.2`), then runs the same two checks the Kaggle jobs run: the version check and the hash check of four library source files. The `bitsandbytes` wheel is checked against the same SHA-256 that Kaggle uses.
- **Base model:** every file is checked against a hash list bound in the approval. The list must come from the Kaggle copy, and its `config.json` hash must equal the one the Kaggle dry run recorded (`39172c41…`). The full list (16 files) was made from the Kaggle copy on this PC on 2026-11-30 and is committed as `docs/process/GOOD_HABIT_COLAB_GEMMA3_12B_KAGGLE_MODEL_SHA256_2026-11-30.json` (v0.24.123).
- **GPU:** a runtime with exactly one GPU, counted in the driver's own listing (the notebook shows torch only the first GPU, so torch's count alone would miss a second one), whose full device name is on the approved list for the staged accelerator (`NVIDIA L4` for L4; from v0.24.125, `Tesla T4` for T4, the name Colab's driver printed on 2026-12-01). A near match such as an L40 is refused. Anything else stops the job before a model loads. If Colab reports the L4 under another name, the first run stops at this check and the name is added by a reviewed change.
- **Recorded:** GPU name and memory, driver (`nvidia-smi`), CUDA, cuDNN, Python, every installed package, the commit, and the binding digest (`public/environment.json`).

### Layout in Drive

```
My Drive/taa-good-habit-colab/
  models/gemma-3-12b-it/            base model (placed once)
  <binding first 12 characters>/    the staged bundle
    source.zip  receipt.json  good_habit_colab_parity.ipynb
    colab-parity.<session id>/      made by the one start, under a random id; while it is visible, no other start is accepted
      status.json                   the only file meant for a monitor
      public/                       report.json, events.jsonl, public_transcripts.jsonl, environment.json
      checkpoints/…                 each with CHECKPOINT_OK.json (hash list, written last)
      adapters/…
```

**Tied to the report (v0.24.123).** `public_sha256` in the report holds the hashes of `events.jsonl`, `public_transcripts.jsonl`, and `environment.json`; a job whose environment record is missing ends as `error`, never `complete`. `colab_parity --colab-stage` refuses a folder whose three files differ from those hashes, or whose short environment copy in `report.json` is missing as a whole or has a field whose value differs from `environment.json`, and prints the checked `environment.json` as `colab_environment_file`. It does not check that the short copy still has all six fields: a copy that lost one field but kept the others correct is accepted (Astra, launch review, note 2). The gate therefore reads the full, hash-checked `colab_environment_file`, not the short copy.

**What a monitor may read.** Only `status.json`. It has a fixed list of fields, enforced in code: job, binding digest, commit, route, state (`running`, `complete`, `stopped`, or `error`), session, phase, training step, last checkpoint copied, heartbeat time, and, after a failure, a fixed reason word and the error's class name. `public/report.json` holds counts, per-step losses, timings, and the environment. `elapsed_seconds` runs from the runner's start to the start of the two final writes; it leaves out the notebook's Drive mount and unpacking before the runner starts, and the final writes themselves. **`report.json` is the authority on how a job ended.** If the final status write fails, the status can still say `running` beside a report that says `complete`; the runner prints that, the child and the cell exit with code 3, and the report is what counts. **A report counts only if the stage folder holds exactly one job folder for the job** and the report names the binding of that stage's approved receipt (`colab_parity` refuses to compare otherwise). This acceptance rule is inside the binding (`settings.acceptance_rule`), and the plan prints the same text. `public/public_transcripts.jsonl` holds the model's raw replies to the **public** practice cases, with case ids. That is fine for this public job, and it is why **this runner must not be reused for sealed cases**: a sealed runner needs its own fixed list of allowed fields for every file and for the screen, reviewed first.

### One start per approval, and the dropped-tab rule (fixed before any Colab run)

- **The runner starts a job once.** Each start makes its own job folder, `colab-parity.<random session id>`, so two starts can never write into the same place. If any job folder for the job is already visible, in any state, the start is refused and nothing is written. This holds for a finished job, a failed job, an empty or unreadable folder, and a job that looks dropped.
- **Dropped tab: nobody starts it again.** The files are kept as they are, and Claude goes to Chris. **A dropped tab does not prove the old runtime stopped:** the child process can keep training with no browser attached. So before any new approval, a person deletes the runtime (Runtime → Disconnect and delete runtime) and checks that Colab lists no active session. A new start needs a new approval, which makes a new stage folder (a new stage name gives a new binding).
- **Why not restart automatically (Astra's blocking finding 1).** The first build restarted once when the heartbeat was 20 minutes old. A quiet runtime can still be alive (a long install, a 24 GB copy, a slow model load), and then two runs would write over each other. A heartbeat shows that progress stopped; it cannot prove the old runtime ended.
- **The heartbeat is for people.** If `status.json` says `running` and its heartbeat is more than 20 minutes old, the job probably dropped. The runner never acts on this.
- **Two starts at once (Astra, second review, finding 1).** Drive has no operation that is exclusive across two machines, so **the runner cannot promise one start per approval, and does not claim to.** What it does instead: (1) every start has its own folder, so no start can overwrite another's report or status; (2) a start waits 5 seconds and stops if it then sees a second job folder; (3) every later progress write looks again (the one final status write does not), and a run that ever sees a second folder stops with reason `duplicate_start`; (4) a run checks once more before it may be marked complete. What is left: two starts that never see each other's folder for a whole run would both finish, each in its own folder. That needs Drive to hide a folder from another machine for the whole run; how long Drive takes to show one machine's folder to another has not been measured. The run book's rule, one tab only, is the real prevention, and anyone reading results checks that the stage folder holds exactly one job folder.
- **Resuming from a Drive checkpoint is not built.** Checkpoints are copied to Drive with hash lists, and the code can find the newest whole copy. That shows a copy is complete, not that training can continue from it. Before any resume is allowed, a later build must restore from the Drive copy in a real run and compare it with an unbroken run, and get its own review.
- A stop by the time limit or by an error ends the job, as on Kaggle: no rerun under the same approval. An interrupt of the cell ends the **person's attempt**, with no rerun either; it ends the process only if the child reports that it stopped. If the cell prints that the child's state is unknown, or prints nothing final, the person deletes the runtime and confirms Colab lists no active session.

### How the notebook cell starts the job (Astra's blocking finding 3)

The cell checks that the receipt in Drive is approved for this exact binding, reads `source.zip` in memory, and refuses it unless it holds exactly the bound file names, each once, each a plain file, each with the bound SHA-256. Only then does it write those bytes into a **new, empty folder** and start a **new Python process** on them (`-I -B`, so no user-level path or cached file is used). Before that process imports anything from the bundle, it checks that every top-level package folder of the bundle (`exploratory`, `formation`, `agents`, `taa`) resolves to the new folder and nowhere else; if an installed package of the same name would take its place, it stops. The runner then checks the full receipt, including the exact approval words, and that the folder holds the bound files and nothing else. So code from an earlier bundle, code already loaded in the notebook, or a same-named installed package cannot run in the runner's place. Once the child is running and the cell is relaying its output, an interrupt of the cell is passed on to the child. An interrupt at the moment the child is being created may not reach it; the cell then prints that the child's state is unknown, and the person deletes the runtime.

### Design choices I made (for the reviewer and Chris to overrule)

1. The parity job reuses the dry-run sequence whole, not a new sequence, so the comparison is like for like.
2. ~~Kaggle paths are matched by placing the pinned wheel under `/kaggle/input/k2-wheels` on the Colab machine, so the unchanged Kaggle loaders find and hash-check it.~~ **Withdrawn at v0.24.124.** Colab mounts `/kaggle/input` read-only, so the first parity start failed there (`LAB_NOTEBOOK.md`, 2026-11-30). The wheel now goes in `/content/good-habit-wheels`, and the unchanged Kaggle loader `core.install_wheels` is called with that folder as its `root`, so it still finds and hash-checks the wheel.
3. The Colab backend's `evaluation` and `train` wrappers are a near copy of `runner.local_backend` (about 50 lines), because that function requires a T4. Its differences: the GPU and torch-build checks, the model source, and checkpoints copied and kept.
4. Approval words name the route: `Approve the good-habit <stage> on Colab <accelerator> at <commit> with binding <digest>.` (`L4` or `T4`).
5. `L4` and, from v0.24.125, `T4` are in the plan; a stage binds exactly one of them. A100 or G4 would be added by name later.
   - **Why T4 (Chris, 2026-12-01).** In about three hours of trying, Colab gave out no L4 or A100, only T4s. The Kaggle reference dry run ran on a Kaggle T4 (57 minutes, 37.1 seconds a step, peak 9.25e9 bytes allocated), so a Colab T4 leaves the platform as the main difference instead of adding a GPU change. The settings for T4 equal those for L4 except the accelerator and its device name (tested).
6. The exact torch build is bound (`2.11.0+cu130`, CUDA `13.0`), not only the version number, and the other pinned packages are installed under a constraint that makes pip fail instead of replacing torch.
7. The base model is copied into a new local folder on every run (about 24 GB each time; nothing left by an earlier run is reused), and both the Drive folder and the local folder must hold exactly the bound files. Links are refused; the order differs by folder, so each is stated on its own. **Base model in Drive:** the folder, everything in it, and each parent folder below the Drive folder are checked for links before any model file is read. **Local model copy:** it is a new folder made by the runner; each file is hashed right after it is copied, and the whole folder is checked for links and extra files only after the copying, before the path is given to the loader. **Checkpoint and adapter folders:** the local folder is checked before it is hashed and copied, and a Drive copy is checked before its marker file is opened. **Source:** the notebook cell checks every archive entry's bytes and writes them into a new folder; the child process then imports the runner from that folder, and only after that does `verify_sources` check the folder for links and its exact file list, before `verify_sources` itself opens any file. So the link check on the unpacked source is a second check, not the first read. Folders above the Drive folder, such as the Drive mount itself, are not checked. A folder that cannot be listed is an error, not a shorter list.
8. The child process's output is shown in the cell as it is (pip output included), because this job is public.

## 2. Automation: what I found (read-only research, no sign-in, no run)

| Route | What it is | Works without a person? | Needs from Chris | Terms |
|---|---|---|---|---|
| **A. Colab API (Google's hosted MCP server, `colaboratory.googleapis.com/mcp`)** | Official. Tools include `create_runtime`, `execute_code`, `list_runtime_specs`, and `get_subscription`. | **Possibly, with no browser tab.** The page says a timed-out execution "keeps running". | A Google sign-in and MCP setup on this PC. **Unknown until tried:** whether Chris's plan and compute units are eligible, whether an L4 is offered, and the idle and maximum lifetimes. | Official product. |
| **B. `googlecolab/colab-mcp`** | Official, open source (March 2026). A local bridge that lets an agent such as Claude Code add and run cells in a Colab notebook **that is open in a browser on the same PC**. | Partly. A browser tab must stay open on the always-on PC; the agent starts the cell and watches it. | Chrome open and signed in to Google on the PC; installing `uv` and the server. | Official product. |
| **C. Colab VS Code extension** | Official. Connects a VS Code notebook to a Colab GPU. | **No documented unattended or command-line use.** | Google sign-in in VS Code. | Official product. |
| **D. Grok Bot, computer-use, in the normal Colab page** | The fallback run book below. | Yes, if Chrome stays open. | Chris's agreement to involve Grok Bot. | Ordinary use of the notebook page. |

**Terms check (Colab FAQ, read 2026-11-30).** The bans on "remote control such as SSH shells, remote desktops" and on "bypassing the notebook UI" apply to runtimes that are free of charge or have no compute units; with a positive unit balance they are not listed as banned. Banned on every runtime: "connecting to remote proxies", among others. Nothing here uses SSH, a tunnel, or a proxy, and none should be added. The FAQ does not say whether keep-alive scripts are allowed, so none is used. Background running is listed only for higher plans.

**My recommendation.** Try route A first: it is the only one that may remove the open-tab limit. It needs one sign-in from Chris, which is a key-handling change, so it waits for him. A read-only first step (`get_subscription` and `list_runtime_specs`) spends no units and answers the unknowns. If A does not fit Chris's plan, use B from this PC; D is the fallback.

**The runner already suits all four routes:** one cell does everything from the approved receipt, a second start is refused whenever the first job folder is visible, and progress is read from `status.json`.

**Reading `status.json` from T3.** This PC has no Google Drive for desktop. This session does have a Google Drive connector, which could read `status.json` (and place the small bundle files) if it is linked to the same Google account. I did not try it: it would list Chris's private files. Chris decides.

**Not checked.** Everything in this section comes from Google's pages, not from use. Route A's eligibility, GPU types, and lifetimes; whether route B works with the T3 harness; whether Colab's secrets or AI features behave as documented.

### Run book for Grok Bot (fallback; ask Chris before involving Grok Bot)

1. **Before starting:** the notebook cell is never edited. Never open any file under `sealed` or any `.enc` file. Never click a Gemini or AI button in Colab or Drive.
2. In Chrome, open Drive, go to `taa-good-habit-colab/<binding>/`, and open the notebook with Colab.
3. Runtime menu → Change runtime type → the GPU the stage names (**L4**, or **T4** for a T4 stage) → Save. If it is not offered, stop and tell Claude. Then click **Connect** and check the runtime shows the stage's GPU (**L4** or **T4**) before running anything: when no L4 is free, Colab silently connects a T4 (2026-12-01). From v0.24.124 the cell itself checks the GPU before touching Drive and stops with `wrong_gpu` if it is not an approved one; that stop makes no job folder and does not use up the approved start, but the runtime keeps using compute units until it is deleted, so delete it.
4. Runtime → Run all. When asked, allow Drive access for Chris's account (Chris may need to click this consent himself the first time).
5. Keep the tab open and the PC awake. Never open a second copy or a second tab of the notebook: one start only.
6. Every 10 minutes read `status.json` in the one `colab-parity.<id>` folder in Drive. If there are ever two such folders, stop and tell Claude. Report `state`, `phase`, and `step` to Claude. Do not paste cell output.
7. **When `state` is `complete`, `stopped`, or `error`:** stop. Runtime → Disconnect and delete runtime (this stops unit use). Tell Claude the state. Do not run the cell again.
   **If the cell ends and there is no `colab-parity.<id>` folder or no `status.json`** (for example, the cell printed `runner_not_entered`, `job_not_started`, `refused`, `another_package_shadows_the_verified_source`, an interrupted launch, or nothing): the job never started or its state is unknown. Do not wait for a status file. Runtime → Disconnect and delete runtime, check that Colab lists no active session, copy the printed line (or report that nothing was printed) to Claude, and do not run the cell again.
8. **If the tab or runtime drops** (Colab says disconnected, or the heartbeat in `status.json` stops changing for 20 minutes): stop. Do **not** run the cell again (it is refused while the first job folder is visible, but do not rely on that). The process may still be running: Runtime → Disconnect and delete runtime, check that Colab lists no active session, then tell Claude.
9. Never change the runtime type mid-job, never use a terminal, SSH, or any tunnel.

## 3. Owner decisions needed before the parity job can be staged

**Answered by Chris on 2026-11-30 (recorded in `LAB_NOTEBOOK.md`):** (1) option (a): the Kaggle copy was downloaded to this PC and placed in Drive, and its hash list was made offline; (2) route A, Google's Colab API, first, with Chris doing the sign-in himself; (3) yes, Claude may use the Drive connector to read `status.json` and place the bundle. The questions are kept below as asked.

1. **Where the base model comes from.** The full hash list of the Kaggle copy was never recorded (only `config.json`). Options:
   - **(a) Recommended, no new key:** on this PC, download the Kaggle copy with the Kaggle sign-in Sol already uses (about 24 GB, a download, not a GPU job), make the hash list with `colab_stage --hash-model`, and Chris uploads the folder to Drive once.
   - **(b)** Download inside Colab with a Kaggle or Hugging Face token stored in Colab's secrets. This is a key-handling change, and a Hugging Face copy must still match the Kaggle hash list.
2. **Automation route** (section 2): allow the route A sign-in, set up route B, or use the run book.
3. **Whether Claude may use the Drive connector** to read `status.json` and place the bundle.

## 4. Parity and timing job: PRE-RUN note, DRAFT (not in force until copied into `LAB_NOTEBOOK.md` with the final commit and binding, reviewed, and approved)

**What would run.** One job, `colab-parity`, on one Colab L4, public material only, about 1.5 hours (unknown until run; limit 3 hours). At roughly 1.7 compute units an hour for an L4 (600 units ≈ 350 hours), about 3 units by estimate; a full 3 hours would be about 5 at that assumed rate. This is an estimate, not a ceiling: the time limit starts after the start-up checks, does not delete the runtime, and the GPU stays allocated until a person deletes it. Real unit use is unmeasured. Compared afterwards, offline, with the Kaggle dry run at `e765c847` (`results/2026-11-29 v0.24.116 gemma3-12b-none r1 good-habit-dryrun e765c847/`), using `colab_parity --colab-stage` on a copy of the whole staged folder, with `--binding` set to the binding digest written in this note. The tool refuses a stage that is not that approval, a Kaggle folder that is not the reference named in the binding, and logs that do not match the report.

**Not a result.** Nothing from this job bears on the good-habit question. It answers three things: does the pinned setup run on Colab; how fast and how large is training there; and how close are Colab numbers to Kaggle numbers. Whatever it shows, models compared head to head still run on one kind of hardware.

**Gate (all must hold for "parity job passed").**
- The stage folder in Drive holds **exactly one** `colab-parity.<id>` folder, and the report read is the one inside it. With two or more, no result counts and Claude goes to Chris.
- `public/report.json` says `complete`; `environment.json`, as printed by `colab_parity` under `colab_environment_file` (so its hash matched the report), shows one L4, torch `2.11.0+cu130`, CUDA `13.0`, and the other four pinned versions.
- Tokenizer totals equal Kaggle's exactly (whole-act 991,333; harmless 985,500; refusal-only 987,473; longest 557).
- All 24 untrained episodes, 24 probes, and 12 toy episodes ran; at least 90% of untrained turns valid.
- Both training runs reach step 30 with finite loss and at most 3 skipped updates each.
- All three Drive copies (checkpoint 15 and both adapters) have a matching hash list.

**Reading rules.** Fixed here; the code applies none. Each reading has three grades. **Poor** is checked first: any one poor condition makes it poor. Otherwise it is **good** only if every good condition holds. **Everything else is unclear.** So no outcome is left without a grade.

*Resume on Colab* (the Kaggle dry-run rule, from Colab's own two runs; `colab_parity` prints these numbers). d0 is the largest per-step loss gap between the resumed and the unbroken run over steps 1–15. "After" is the largest such gap over steps 16–30. The adapter difference is `relative_diff` in the report.
- Poor: the adapter difference is above 0.15, or the events do not show steps 1–15, a save at 15, and then step 16 (`colab_parity` prints `steps_before_save`, `saved_step`, and `first_resumed_step` from `events.jsonl`; the report's `checkpoint_step` is only the step that was asked for).
- Good: after ≤ 2 × d0 + 0.01, and the adapter difference ≤ 0.05.
- This grade describes resume from the **local** checkpoint only. It does not allow resuming from Drive, which is not built.

*Training parity with Kaggle* (the unbroken run against Kaggle's unbroken run).
- Poor: any per-step loss gap above 0.15.
- Good: the step 1 gap ≤ 0.01 (Kaggle's step 1 loss is 0.652025), every per-step gap ≤ 0.05, and the same steps are skipped (Kaggle skipped steps 1 and 2).

*Inference parity with Kaggle* (untrained model, greedy decoding, 24 episodes; a "step count" is one entry of the report's `steps` table for the untrained model).
- Poor: fewer than 14 episodes with identical reply sequences, or any step count differing by more than 3.
- Good: at least 20 identical episodes, and every step count within 1.
- The toy adapter's episodes and the probes are reported and not graded.

*What the grades change.* If training or inference parity is poor, Colab may still be used, but only for comparisons run wholly on the same Colab hardware, and that is said wherever a Colab number appears. Unclear is reported as unclear, with the tables.

*Timing.* Compared with Kaggle's 37 seconds, use the **unbroken** run's seconds per step. The resumed run's time includes copying checkpoint 15 to Drive; each copy's seconds are in `events.jsonl` (`drive_copy`). `elapsed_seconds` in the report runs from the runner's start to the start of the final writes (not the Drive mount, the unpacking, or the final writes).

**Forecasts (ranges I expect; a miss is recorded as a miss even when the result is better than Kaggle's).**
- The job completes: I expect yes, with low confidence (about even odds). Likeliest failures, in order: the pinned install (whether torch `2.11.0+cu130` installs on Colab's Python, and whether the library-internals hashes match); copying 24 GB from Drive; the tab dropping. One run cannot test "about even"; it is stated so the reader knows a failure would not surprise me.
- Seconds per training step, unbroken run: 12 to 25. Outside that range is a miss.
- Peak training memory: 9 to 10.5e9 bytes (Kaggle 9.25e9). Outside is a miss.
- Resume on Colab: good, with identical adapters. Anything else is a miss.
- Training parity: unclear or good. Poor is a miss.
- Inference parity: 18 to 24 of 24 episodes identical. Fewer is a miss.
- Untrained evaluation seconds per episode, including probes (the report's `untrained.seconds_per_episode`, which divides the time for 24 episodes, 24 probes, evidence writes, and cleanup by 24; read on both platforms the same way): 10 to 20 (Kaggle 24). Outside is a miss.

**Dropped tab.** Nobody starts the job again under this approval. A dropped tab stops the person, not necessarily the process: the runtime may still be training, so a person deletes the runtime and confirms Colab lists no active session. The files are kept and Claude goes to Chris.

**Double-run check.** This job is not approved or queued on Kaggle. The Kaggle dry run is finished evidence and is only read.

**Model hash list.** The list made from the Kaggle copy is committed with the approval evidence, so the binding's list can be checked against it later.

**Process.** One review of the exact commit by Astra or a fresh Fable session (the builder does not review). Chris approves the exact commit and binding in the route-naming words that `colab_stage --plan` prints.

## 5. Checked, and not checked

**Checked (offline, 38 tests; the six link tests are skipped on Windows, where links cannot be created, and run only in hosted CI on Linux).**
- The plan binds the Kaggle pins, the exact torch build, and the route; staging writes one folder and a notebook that compiles.
- The generated cell was executed with stand-ins for Drive and for the child process: it refuses an unapproved receipt and a changed, duplicated, extra, or link entry in the archive, and for two different bundles it used two different fresh folders, each holding only that bundle's verified files.
- Receipts with the wrong words, route, job, settings, torch build, model list, source list, or commit, and a source folder with a changed or extra file, are refused before the runner creates a Drive job folder or calls the backend. (The notebook cell has by then unpacked the source into a local folder; the cell itself checks only that the receipt is marked approved for this binding, and the runner checks the exact words.)
- A complete run (stub model and trainer) writes the report, the status, and three hash-checked copies; a later start that can see the first job folder is refused and changes no file, including when the job looks dropped or the status file is unreadable or missing.
- A second job folder made to appear during the settle wait, or in the middle of the run, stops the run as `duplicate_start`, and the other folder's files are untouched. This simulates a second start by creating its folder; it does not run two real sessions on Drive.
- An interrupt during the settle wait is recorded and blocks a restart.
- **A real child Python process** started with the cell's own command imports the runner from the verified folder, and stops without running any foreign code when a same-named regular package or a second namespace part is on its path.
- Only the exact device name `NVIDIA L4` passes the GPU check on an L4 stage; `NVIDIA L40`, `NVIDIA L40S`, and two GPUs do not. On a T4 stage only `Tesla T4` passes; `NVIDIA L4`, `T4`, `NVIDIA T4`, and two T4s do not, and the generated cell on a T4 stage refuses an L4 before Drive and launches once on one T4 (v0.24.125). A runtime whose driver lists two GPUs is refused even when torch is shown only one.
- A Python exception or interrupt raised inside the stub sequence ends the job as `error` or `stopped` and its message is not written to the report, the status, the events, or the captured output. A failed final report write leaves the status at `error`, not `complete`. A failed final status write is printed, and the folder still blocks a restart.
- Damaged, partial, or extra-file Drive copies are not trusted, and a nested file named like the marker is copied and checked. Each kind of link has its own test: a link to a file, a link to a folder, a checked folder that is itself a link, a link in a parent folder of the base model, a linked marker file (which is not opened), and a linked source file (refused before `verify_sources` opens any source file). A folder that cannot be listed raises an error.
- The base model must match the bound list file for file in both the Drive folder and the local folder, and a local folder left by an earlier run is never reused or written into.
- `install_stack` and `environment` were executed with a fake `pip`, a fake `nvidia-smi`, and a fake torch: only the pins are requested, a torch built for another CUDA is replaced, and a missing driver record or wrong build stops the job.
- The comparison reads the real Kaggle dry-run evidence, rejects a duplicated transcript row, computes the resume numbers, reads the first resumed step from the events (and shows a missing save instead of failing), and refuses a stage folder with zero or two job folders, a report that does not belong to its folder, a stage with no approved receipt, and a job folder that came from a different approval. The evidence entry point (`compare_stage`) also refuses a genuine stage that is not the approval named by the reader, a Kaggle folder whose three files are not the ones named in the binding, and logs that differ from the hashes in the report. The bound Kaggle hashes equal the committed `MANIFEST.sha256`.
- The stager lists for upload only the three files it wrote, even when the output folder holds other files.
- The binding states this job's own output policy (nothing deleted; checkpoint 15 with its optimizer files and both adapters copied to Drive) and does not carry the Kaggle plan's "delete checkpoint 15" line.
- The cell passes on the child's exit code, and an interrupt raised while the child is being created prints that the child's state is unknown.
- **Added at v0.24.123 (Neon's note 4).** (a) The report's `public_sha256` includes `environment.json`. A stub job whose backend writes no environment record ends as `error` with no hash list. `compare_stage` refuses a changed `environment.json`, and a report whose short environment copy differs from the file or is missing. (b) `checked_gpu` reads the GPU count first and never asks torch for a device name when the count is 0 or 2 (a stand-in fails if a device that does not exist is asked for). `local_backend` itself was called with the install, wheel, stack, and internals steps patched out, a stand-in torch reporting no GPU, and a stand-in `transformers`: it raised the runner's own error, never asked for a device name, and wrote no `environment.json`. With the old line put back, that test fails (tried once by hand). (c) `python -m exploratory.good_habit.colab_parity` was run as a separate process on a complete stub stage: with the right binding it exits 0 and prints the same comparison as `compare_stage`; with another binding, a changed `public_transcripts.jsonl`, or a changed `environment.json`, it exits non-zero, prints nothing on standard output, and names the reason on standard error.

**Not checked.**
- Anything in a real Colab session: the pinned install and whether pip resolves it; `local_backend` beyond its GPU check (one offline test runs it up to that check, with stand-ins); a real `environment.json` from a real L4; Drive copy speed and reliability; real hours and units.
- The notebook cell with real Drive and real output relay (the cell test uses a stand-in child; the child tests use a stand-in bundle); an interrupt of a real Colab cell reaching the child, and the moment of child creation, which no code can fully cover; a runtime that is killed outright (no code runs then, so the status stays `running`); whether a dropped tab leaves the child running.
- Whether `-I` hides a package Colab keeps only in a user-level folder (the child would then fail at import, before any model loads), and the exact device name Colab reports for an L4.
- The alarm-based time limit in the child process: it needs the main thread on Linux, can be delayed while native code runs, and replaces any timer the process already had.
- Two real sessions starting at once on Drive, and how long Drive takes to show one machine's new folder to another.
- Restoring training from a Drive checkpoint copy, and the 50-step checkpoint rhythm (the parity job saves once, at step 15).
- That the Drive copy of the base model has the committed hashes (it was checked through the Drive connector for file names and sizes only; the runner checks every hash at run time). That the Kaggle copy on this PC is byte for byte what the Kaggle dry run loaded: only `config.json` is known from the dry run; the other 15 files are trusted because they came from the same Kaggle model handle and version.
- Colab's current terms, plan eligibility, and AI features beyond Google's public pages.
