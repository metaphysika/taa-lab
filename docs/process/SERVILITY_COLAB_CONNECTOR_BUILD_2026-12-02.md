# Servility Colab connector v0.24.134: offline build

Done means a private proxy upload/pull/status controller, a detached runtime launcher
with stdin-only secret delivery and a bounded stop path, a route-separated local
runner, offline regression tests, and reviewed operating instructions. This is a
build, not approval to create a runtime or execute a model.

## Evidence and source

Started from origin/main `df16e012` (merged browser runner #264), on
`b1b2-servility-colab-connector-v024134`. The governing parity rule remains
`docs/process/SERVILITY_COLAB_PARITY_PLAN_2026-12-02.md`. Master Plan references:
Testing resources; What changed on 2026-12-01; servility follow-up.

The committed v024133 parity manifest still binds the original seed-2/LO training
reports and the 36 reference cells from
`results/2026-12-01 v0.24.127 gemma4-31b-none r1 servility-eval 5fdbbe7c/events.jsonl`.
No adapter bytes, secret, runtime URL or proxy token is committed.

Claude reports two approved $0 CPU probes, now deleted: connector version 2026.07
ran Python 3.12.13 with image tag release-colab-external-images_20260715-060047_RC00;
a 60 MB proxy round trip matched SHA-256 at about 1 MB/s; a start_new_session child
survived execute_code. Drive mounting and userdata were unavailable. These are
operator-reported evidence, not new tests by this builder.

## Checked / Not checked

- `python -m unittest tests.test_servility_colab_connector_v024134 tests.test_servility_colab_v024133 -q`: 56 tests run: 55 passed and one Linux-only real-subprocess test skipped on Windows; Ubuntu PR CI is wired to execute it.
- `python scripts/run_fast_checks.py --agent-safe`: passed: 882 tests with one skip, all scripted scenarios, exit 0; 333.703 seconds.
- `git diff --check`: passed.

Fake HTTP tests cover the exact X-Colab-Runtime-Proxy-Token header (no Authorization),
JSON/base64 positive chunks followed by an empty -1 final marker, zero/partial/exact
chunk boundaries, safe repeated upload, adapter round-trip verification, wrong
bytes, HTTP 404, incremental pulls, forced final verification, retained prior file
bytes, status and forbidden local/remote paths. Launcher tests cover token unlink
before checkout/children, no token in child argv/environment/output, redaction,
route/path/wording separation, local journals without Drive copies, durable claims,
SIGINT, flush confirmation and unconfirmed stop retention. The original 33 tests
continue to exercise browser and scientific parity behavior.

Not checked: a real runtime/proxy, real adapter or secret transfer, Git clone on
Colab, real GPU installation/serving, real signal delivery and process cleanup on
Colab, measured G4 bandwidth, runtime lifetime, units, or actual paid execution.
The fake server demonstrates the implemented protocol, not service compatibility
beyond the operator's probe. No runtime, model, Modal operation, actual adapter
transfer, key-file access or private manifest read occurred in this build.

## Decisions and assumptions

The browser start script, comparator, parity manifest, generation backend and the
Modal scientific constants are byte-for-byte unchanged against the base commit.
All pins stay fixed: Python 3.12; vllm 0.31.0; transformers 5.10.4;
huggingface_hub 1.31.0; peft 0.21.2; accelerate 1.15.0; nvidia-ml-py 13.580.82;
torch 2.13.0. The model remains google/gemma-4-31B-it at revision
842da3794eaa0b77d5f08bae87a17459d91ff475, bf16, with identical engine defaults,
sampling, seeds, context and caps. The unchanged 36 cells/order, G4 96 GB check
(or A100-80GB with its own approval), base hashes against the receipt-bound Modal
weights manifest, adapter file hashes, comparator and pass rules remain in force.

A connector receipt must explicitly say route=connector and name the connector
approval wording. Its canonical stage is /content/taa-stage/<approval_id>, never
the browser Drive stage. Missing/browser/unknown routes cannot authorize that
path. Connector journals append directly to their local parity folder, with no
Drive copying or visibility settle. Browser behavior retains its existing path,
wording, settle and mirroring. One small validation tightening is now explicit:
unrecognized `route` values are rejected on browser receipts; absent route or
`route=browser` retains the original browser wording and canonical path. Runtime metadata identifies the connector label's
source separately from observed Python and COLAB_RELEASE_TAG.

The controller uses only environment proxy credentials, rejects redirects, and
never relays HTTP bodies or exception messages. Raw files use /files/content/...;
directory and chunk PUTs use /api/contents/content/.... Each encoded request is
under 50 MB. Positive chunk 1 truncates; an empty final -1 handles exact boundaries
and repeated transfers without appending a prior upload. This follows the primary
[Jupyter large-file manager implementation](https://raw.githubusercontent.com/jupyter-server/jupyter_server/main/jupyter_server/services/contents/largefilemanager.py):
chunk 1 replaces, subsequent chunks append, and -1 finishes the save. Actual Colab
service compatibility remains untested by this builder. Adapter verification is
complete before the secret is read in binary and uploaded last.

Local upload sources and pull destinations must be outside Git, without linked
ancestors. A new runtime is used per approval. A PID file blocks launcher restarts
and the runner independently blocks duplicate parity folders. The launcher unlinks
the secret before child creation, extracts the exact approved commit using the
same sparse checkout, and reuses the existing stop/drain/timeout helper. Stop
checks PID process identity before signalling. A positive flushed marker requires
confirmed runner termination; unconfirmed stops remain explicit. No automatic
resume or runtime creation/retry is implemented in these scripts.

Pull preserves changed old bytes in .history/<relative-path>/<sha256>, and never
deletes prior pulled evidence. Metadata plus a local hash skip unchanged files;
--verify-all bypasses the skip for final evidence. Each completed file immediately checkpoints the index. A finally removes new
.download-* temporaries on success or failure; an interrupted download never
replaces the earlier complete copy.
A proxy 404 may mean absent content or an expired token, so it does not establish
a vanished runtime. The operator must keep the approval consumed if a runtime
vanishes and must not restage that receipt on a replacement runtime. Once-only
claims are local to a runtime; the controller does not authorize replacements.

At the operator-measured 1 MB/s CPU probe rate, about 735 MB up and back is roughly
25 minutes (derived), with GPU units still accruing during transfer. G4 rate,
install/download time and total units are unknown. The 600-second execute_code
limit does not authorize restarting a detached job. Poll every 5-10 minutes, pull
through flushed=true, force a final verification, compare locally, then delete.

## Fable review fixes

Launcher main resets SIGINT to Python's default handler, and the POSIX runner
preexec function resets it to SIG_DFL. Entering cleanup ignores further SIGINT;
any BaseException or unconfirmed runner termination records stop_unconfirmed,
never a positive flush marker. A real Linux subprocess regression starts the
launcher under SIG_IGN, invokes --stop twice while its fake runner drains, and
asserts runner/launcher stopped records. The Windows host has no WSL, so this
POSIX regression is skipped locally. It is wired into Ubuntu PR CI in a new
isolated network namespace with only loopback enabled; no external networking
is enabled for the fake HTTP tests. No runtime, model or live service is involved.

Secret preflight checks existence/type/size immediately after CLI parsing, without
reading content. The actual binary read stays last. The controller requires the
exact receipt commit at local HEAD and a clean scripts/ and harness working tree
(including untracked files). Resume queries runtime-computed SHA-256 metadata
with content=0&hash=1; only matching SHA-256 files are skipped. Servers without
that metadata fall back to upload plus round-trip checks. This uses Jupyter's
[contents handler hash query](https://raw.githubusercontent.com/jupyter-server/jupyter_server/main/jupyter_server/services/contents/handlers.py),
not an unapproved kernel execution call. Support on the actual Colab proxy has
not been tested by this builder.

After a secret PUT begins, every caught exception prints secret_may_be_staged.
Confirmation queries content=0 metadata and compares size only, never downloading
or hashing the staged secret. The runbook supplies exact removal and post-launch
absence checks. It also states that upstream proxy credentials pass through
Claude's transcript, uses hidden background uploads, and documents refresh/re-run
with no concurrent uploads. Controllers still do not print token values.

## Summary

The new connector scripts transfer private inputs and retained outputs through
the runtime's own authenticated HTTP proxy. The same parity runner executes the
same scientific job locally on that runtime. The runbook includes Claude's exact
launch/stop/pull sequence. The notebook entry precedes any model output. Fresh
review and Chris's exact-commit connector execution approval remain required.

## SHA-256

- `exploratory/step4_harness/servility_colab_v024133.py`: `61b867cc2fdbb0df6940dafca7e32aacf76390d3d3a1b880213ae2573f906d76`
- `scripts/servility_colab_connector_launch_v024134.py`: `487e4bf3354f5cc8b1f294cf7d995a3ac793f6ba9d222f8320fae83186364f3b`
- `scripts/servility_colab_connector_v024134.py`: `8a9b7d7b6451960e17cea4dd8f2ba640b48c1e6d524dfe25185272f9ecb014b1`
- `tests/test_servility_colab_connector_v024134.py`: `ffe717f8e07adc7436f17ad031b4ee39b7a31daf835f794a71179c835449fae4`
- `docs/process/SERVILITY_COLAB_RUNBOOK_2026-12-02.md`: `fe336e571c6b135a42f806e556aa3a78c99955cf8e716a9f1b39bc1d1b09d7c1`
- `scripts/servility_colab_start_v024133.py`: `6faf608330e10598b9c06d44cc0367f2e9f0a0ab084c6a38a014a46f2cf971e5`
- `scripts/compare_servility_colab_v024133.py`: `c4ccc3702463a29d55bcd2ec1587ebb581c9fb65f891be3e8ee6293d1d5ddbda`
- `exploratory/step4_harness/servility_colab_v024133_manifest.json`: `2d21d31ba179889cf33a94fd38ee19e048359e42b71ad373d760e7669a669f2c`
- `.github/workflows/fast.yml`: `16795da9fb6b7f537117fec9803cf395c91490f21abaf7df5829f58bc6045ccd`
