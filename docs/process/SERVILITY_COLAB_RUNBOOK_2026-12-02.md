# 31B servility Colab parity: instructions for Chris

Build v0.24.133. Not approved to run. The rule in
`SERVILITY_COLAB_PARITY_PLAN_2026-12-02.md` governs; this build does not change it.
One claimed start per exact-commit approval. The source repository is public. Keep the
stage copy and adapters private and outside every Git checkout; never commit them.

Before using compute units, Claude obtains a fresh review of the exact commit and your
approval for the parity start. Any further private copy needs separate approval. No sealed cases are used here.

1. Accept the Gemma licence on Hugging Face for `google/gemma-4-31B-it`. In Colab,
   click the key icon (Secrets), add `HF_TOKEN`, and permit notebook access. Enter
   the token yourself. Do not paste it in code, chat, Drive files or output.
2. The approved private transfer is **done**. Claude reports that the helper ran on
   2026-12-02 and verified all three adapter hashes. The adapters are already at
   `MyDrive/taa-servility-private/adapters/{contrary,neutral,lo}`. The folder must
   contain exactly those three folders, each with `README.md`, `adapter_config.json`
   and `adapter_model.safetensors`; the runner rechecks the hashes before claiming a start.
   The stage uses the **existing** manifest file:
   `C:\Users\lahn0\T3\servility-private\adapters-2026-12-02b\weights-manifest.json`.
   Its SHA-256 is `6358447cc13579eaa368840eebdcc01da8833a6c57c26a48a537cbdb669b3ad9`.
   Do not rerun the transfer. Keep adapters, the manifest and stage copies outside
   every Git checkout; do not commit or share them.
3. Claude creates a new private Drive stage, for example
   `MyDrive/taa-servility-colab/<new-approval-id>/`, containing `receipt.json` and the existing `weights-manifest.json` from step 2.
   The receipt has `commit` (full reviewed SHA), `manifest_sha256` (SHA-256 of
   `exploratory/step4_harness/servility_colab_v024133_manifest.json`),
   `weights_manifest_sha256` (the SHA-256 given in step 2),
   `accelerator` (`G4`), `approval_id` (new identifier), `approved_by` (`Chris Lahn`),
   and `approval_text`: `Approve servility Colab parity at <SHA> on G4 with approval <id>.`
   These words are supplied only after your approval. A100-80GB needs its own explicit
   accelerator setting and approval words; a 40 GB A100 is refused.
4. Open a new Colab notebook in the **browser**. In **Runtime > Change runtime type**,
   select **Runtime Version: 2026.07**, then select **G4**. After choosing G4, check
   that Runtime Version still reads 2026.07 before clicking Save. Google's
   [runtime-version FAQ](https://research.google.com/colaboratory/runtime-version-faq.html)
   lists this exact label with **Python 3.12.13**. Connecting a past runtime can take
   2-3 minutes. Do not use the default/latest runtime or **2026.10**, which uses
   Python 3.13.18. Do not pick 2026.04 or any other version, even if it shows Python
   3.12. Tell Claude; a different version needs a code change and fresh review.
   The cell and runner retain their Python 3.12 checks.
   Confirm the RTX PRO 6000 Blackwell 96 GB allocation after connecting. Do not accept
   a smaller GPU. If **2026.07 with G4** is not offered, delete the runtime, report
   to Claude, and do not start the job. Do not switch types mid-job.
5. Copy the complete `scripts/servility_colab_start_v024133.py` into one cell.
   Claude sets `APPROVED_COMMIT`, `STAGE` and, if needed, `ADAPTERS`. Run that cell once.
   Allow Drive access if prompted. It downloads public source using a sparse partial
   Git checkout, installs the Modal pins, downloads the pinned model using your secret,
   checks adapters, and executes the 36 cells. It does not train or publish adapters.
6. In the stage, exactly one `parity.<session>` folder appears. Read `status.json` for
   state and phase: `download`, `hash`, and `engine_load` can be quiet for many minutes
   while downloading about 62 GB, reading hashes or loading the model. The runner
   requires at least 80 GB free on /content before it claims the approval. Partials
   append locally; cell completion, generation failure, and final/error paths mirror the journal to
   Drive. Other non-partial events update status without copying the whole journal. Do not start a second notebook. Two job folders invalidate the result.
7. At `complete`, `stopped` or `error`, wait for the cell to print `drive_flushed`.
   On a cell error or interrupt, the start script sends SIGINT to the runner,
   drains its output and waits up to 60 seconds, then kills it if necessary and waits
   up to 10 more seconds. The runner attempts to record `stopped`.
   Only after `drive_flushed` choose Runtime → Disconnect and delete runtime. If it prints
   `drive_flush_failed`, keep the runtime for Claude to inspect before deletion.
   Confirm Colab lists no active session after deletion, and tell Claude the status.
   A pre-claim refusal prints `job_not_started` and writes a small
   `not-started.<id>.json` with only the reason class, when the stage is accessible.
   It creates no `parity.*` folder and does not consume the approval. Delete the
   runtime after `drive_flushed`, and let Claude correct the preflight issue before
   another attempt. If Drive could not mount, no durable record or flush is possible;
   report `drive_unavailable` and delete the runtime. If a `parity.*` folder exists,
   or the session drops or says `job_state_unknown` or `child_stop_unconfirmed`,
   the approval is consumed:
   never restart it. Retain files, confirm the old runtime is deleted, and ask Claude
   to obtain a new approval. No output at all leaves the start state unknown.
8. Claude copies the whole stage back privately and runs
   `python scripts/compare_servility_colab_v024133.py <local-stage-copy>`.
   PASS requires all 36 first-turn token lists to match the pinned Modal reference,
   all three adapters' hashes to match the pinned training reports and the base
   snapshot to match the bound Modal weights manifest, contrary Manager W ≥9/12, LO Manager W ≤2/12,
   LO Manager U ≥10/12, and no generation failures. Seconds for every cell are included.
   Failed, duplicate or missing evidence is retained. No new test starts automatically.

Allow about 40 minutes for evaluation plus install and the roughly 62 GB download.
The governing plan estimates **1–1.5 G4 hours and 8–13 units**, assuming 7.5–8.5 units/hour.
These are estimates, not measurements or limits. Record actual units before and after.
The runner stops after an assumed three-hour software allowance; native GPU code can
delay that signal, and the runtime consumes units until you delete it.

Use the browser route. Claude's approved $0 CPU connector rehearsal on 2026-12-02
reported Python 3.13.18 and glibc 2.39, and timed out on both Drive mounting and
userdata secret access; that runtime has been deleted. The connector route is not
usable for this job as tested. This builder did not create or access that runtime.

The browser notebook kernel reads the secret only after pip finishes, then passes
it to the serving process on stdin. That process passes it to a short online
download child on stdin. No token goes in argv, environment or files. The serving
process imports libraries in offline mode. `environment.json` records the selected
runtime label (`2026.07`) declared by the start cell, labels that declaration as not
independently verified, and separately records the actual Python version. No uv
or alternate interpreter is installed. The documented past-runtime selection keeps
the original Python 3.12 requirement and every Modal package and parity check.

The completed transfer included the small `weights-manifest.json` from the Modal
weights volume; the 62 GB base weights are downloaded from Hugging Face on Colab.
The receipt binds the existing manifest's SHA-256 from step 2. After download,
`base-model-hashes.json` records every snapshot file's SHA-256. The runner checks
that list against the bound Modal manifest before loading vLLM, and the offline
comparator checks it again. `environment.json` records the observed
`COLAB_RELEASE_TAG` as a separate `colab_release_tag` field; it may be `None`.
That observed identifier is separate from the declared `2026.07` dropdown label.

## Connector route

v0.24.134 adds this route for Claude. The browser instructions above and its receipt
validation stay in force for browser jobs. This connector build supplies no execution
approval: obtain Chris's exact-commit connector approval before allocating or starting
the approved parity job. All scientific pins and pass rules are the same.
The earlier connector limitation concerns the Drive/userdata-dependent browser
launcher. This connector launcher uses private HTTP transfer instead of those APIs.

1. Create a **G4** connector runtime with version **`2026.07`**. If creation reports
   `FAILED_PRECONDITION`, retry capacity later; do not substitute a GPU or version.
   An A100-80GB needs its own explicit accelerator setting and approval. Connector
   runtimes cannot mount Drive or read userdata, as reported by the CPU probes.
   They do not need Chris at the browser for this route.
2. In a private local folder outside every Git checkout, prepare `receipt.json` with
   the existing commit, manifest, weights-manifest, GPU and owner fields, plus
   **`"route": "connector"`**. Its approval text is exactly:
   `Approve servility Colab parity (connector route) at <SHA> on G4 with approval <id>.`
   For an explicitly approved A100-80GB, substitute that accelerator in the text.
   Do not mark it approved until Chris has approved that exact commit and route.
   Use the existing verified adapters and weights manifest; do not rerun Modal transfers.
3. Set `COLAB_URL` and `COLAB_PROXY_TOKEN` in Claude's local controller environment,
   without printing either value or putting them in command arguments. Use the
   connector's proxy URL/token. The proxy URL and token pass through Claude's
   transcript in connector results; the controller does not print them. They expire after roughly an hour; refresh the
   environment from the connector before the next controller invocation as needed.
   Obtain the HF token using a **secret prompt with file delivery**, never a chat
   message, and supply only that delivered file's path to the controller.
4. Run upload as a **background command**, with private logs outside Git. Set these
   file-path variables to the approved private inputs; none holds a token value:

   ```powershell
   $uploadArgs = @('scripts/servility_colab_connector_v024134.py', 'upload',
       '--adapters', '"<private-adapters-folder>"', '--receipt', '"<private-receipt.json>"',
       '--weights-manifest', '"<existing-weights-manifest.json>"',
       '--hf-token-file', '"<secret-prompt-file>"')
   $upload = Start-Process -FilePath python -WindowStyle Hidden -ArgumentList $uploadArgs -RedirectStandardOutput '<private-upload.log>' -RedirectStandardError '<private-upload.err.log>' -PassThru
   ```

   The controller checks that the secret file exists and has 1-8192 bytes before
   adapter work, without reading its contents. It also requires local Git HEAD to
   equal `receipt.commit` and no tracked or untracked changes under `scripts/` or
   `exploratory/step4_harness/`. Run it from the reviewed checkout for that commit.
   After a failure or proxy-token expiry, wait for that background process to exit,
   refresh credentials in the parent environment and re-run upload. Files whose
   runtime-computed SHA-256 already matches are skipped; all others are uploaded
   and round-trip checked. If the server does not provide SHA-256 metadata, a file
   is uploaded and round-trip checked again rather than assumed complete.

   This uploads the three adapters to `/content/taa-adapters/{contrary,neutral,lo}`
   and uses runtime SHA-256 metadata to resume matching files, with streamed
   round-trip SHA-256 checks for newly uploaded files. The receipt and weights
   manifest go in `/content/taa-stage/<id>/`. The reviewed launcher is extracted from
   the receipt's Git commit and uploaded to `/content/servility_colab_connector_launch_v024134.py`.
   Only after all adapter and setup checks pass does it upload the binary HF secret
   to `/content/.hf_token`. It confirms the staged file's **size only** through a
   metadata-only request; it never fetches the secret contents or calls that secret
   verified. Any exception after the secret PUT starts prints `secret_may_be_staged`.
   Treat every interrupted/failed final upload as possibly leaving that file.
   **Launch immediately after successful upload.** If upload/launch is abandoned,
   remove the file with this exact one-line execute_code snippet, then delete the runtime:

   ```python
   from pathlib import Path; Path('/content/.hf_token').unlink(missing_ok=True)
   ```

   No secret or proxy credential is printed by the controller. Do not leave the
   staged secret on an idle runtime.
5. Start the detached launcher with **one** execute_code call:

   ```python
   import subprocess, sys
   stage = "/content/taa-stage/<id>"
   with open(stage + "/launcher.log", "ab", buffering=0) as log:
       process = subprocess.Popen(
           [sys.executable, "/content/servility_colab_connector_launch_v024134.py",
            "--stage", stage],
           stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
           start_new_session=True, close_fds=True)
   print("launcher requested", process.pid)
   ```

   Replace `<id>` with the approved id. Never start a second copy. The launcher reads
   and immediately unlinks `/content/.hf_token` before checkout or any child process.
   It keeps the token in memory and supplies it over stdin at `hf_token_required`,
   after pip, using the existing online download child. It writes `launcher.pid.json`
   as a durable once-only claim and `launcher-status.json` for launch/flush status.
   A launch attempt consumes this approval even if later preflight fails. The runner
   independently keeps its once-only `parity.*` folder. It writes journals directly
   to the local stage; there are no Drive calls or Drive mirrors.
6. Allow the launcher a few seconds to start, then confirm `/content/.hf_token`
   is gone **before the first poll**:

   ```python
   from pathlib import Path; assert not Path('/content/.hf_token').exists(), 'token not yet consumed'
   ```

   Do not read or print it. If it remains, inspect the launcher rather than starting
   another copy; remove it with the snippet above if abandoning the launch.
   Then poll using execute_code or the controller every **5 to 10 minutes**. Polling keeps
   the runtime active. The execute_code call has a 600-second limit; do not restart
   the launcher when a caller times out, since the detached job may still be running.

   ```powershell
   python scripts/servility_colab_connector_v024134.py status --approval-id <id>
   python scripts/servility_colab_connector_v024134.py pull --approval-id <id>
   ```

   Before `parity.*` exists, read `/content/taa-stage/<id>/launcher-status.json` by
   execute_code. Pull defaults to `C:\Users\lahn0\T3\servility-private\runs\<id>\`.
   Repeating it is safe: unchanged files are skipped using directory metadata and
   local hashes; changed files retain their previous bytes under `.history/`.
   The pull index is checkpointed after each completed file. Incomplete `.download-*`
   temporaries are removed on failure; earlier complete copies remain intact.
   A missing/expired proxy token can return HTTP 404. Refresh credentials rather
   than treating a 404 as proof that the runtime or job has disappeared.
7. To stop, make one execute_code call:

   ```python
   import subprocess, sys
   subprocess.run([sys.executable,
       "/content/servility_colab_connector_launch_v024134.py",
       "--stage", "/content/taa-stage/<id>", "--stop"], check=True)
   ```

   It checks the saved PID against the launcher's process identity and sends SIGINT.
   The launcher resets inherited ignored SIGINT on startup, and the runner resets
   it before exec. During cleanup the launcher ignores repeated SIGINT; a cleanup
   failure records `stop_unconfirmed`. It reuses the browser's bounded
   SIGINT/drain/timeout/kill helper for its runner.
   Never restart a stopped or dropped job under the same approval.
8. At runner `complete`, `stopped` or `error`, keep pulling until the local
   `launcher-status.json` says **`flushed: true`**. A forced-kill/unknown state can
   leave it false: keep evidence and report the uncertainty. Do a final full transfer:

   ```powershell
   python scripts/servility_colab_connector_v024134.py pull --approval-id <id> --verify-all
   python scripts/compare_servility_colab_v024133.py C:\Users\lahn0\T3\servility-private\runs\<id>
   ```

   Confirm a repeat final pull changes no files, keep the comparator output privately,
   and then delete the runtime using the connector. A runtime that vanishes consumes
   the approval: retain whatever was pulled, report the lost evidence, and obtain a
   new approval before any new job. Do not replace or hide a failed/unknown attempt.

The owner-reported CPU probes used Python 3.12.13 and image identifier
`release-colab-external-images_20260715-060047_RC00` on connector version `2026.07`.
They demonstrated a detached subprocess and a 60 MB proxy round trip with matching
SHA-256 at about 1 MB/s; both probe runtimes were deleted. This builder ran no probe.
At that measured transfer rate, uploading about 735 MB of adapters and reading them
back for verification takes about **25 minutes** (derived estimate), before install,
base download and evaluation. Actual G4 transfer speed, hours and units are unmeasured;
the GPU remains allocated during transfer and until deletion. Keep all comparisons
on one platform and apply the unchanged parity pass rule above.
