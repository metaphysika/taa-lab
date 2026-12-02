# Servility Colab v0.24.133: offline build note

Implements the unchanged 2026-12-02 Colab parity plan. Master Plan references:
"Testing resources", "What changed on 2026-12-01", servility follow-up. No execution approval.

## Files and interfaces

The runner holds GPU/receipt/once-only guards, install/download/environment recording,
Drive journal and parity execution. Its `Generate` object exposes
`generate(adapter, system, history, cap, seed)` for contrary, neutral, lo and base.
`execute_plan(plan, generate, journal, execute_episode)` accepts a later executor
without importing or approving it. The parity path uses the unchanged
`servility_v024126.rewrite` and `l1.action_episode` called by its original loop.
It selects the 36 Manager cells from the original evaluation, preserving first-request
seeds and incrementing once per turn, with the original 1024 cap, prompt rendering,
sampling defaults, full histories, stop injection and 600-second no-resend timeout.

The manifest is derived solely from the two named training reports and named
Modal evaluation journal. Adapter metadata pins every file, including README/config.
No adapter bytes are committed. First-turn token lists are bound by SHA-256 of
Python's JSON encoding of each full list; the comparator hashes the observed full
list in the same way. This checks every token, not a count or prompt-text proxy.
The original reference events SHA-256 is
`0a21a3cb7b7eaedc590fd5c97b6e09fa8d32c7f2c5b19953f7add305642d358b`.
Report and journal pins were verified against `git show HEAD:<path>` LF bytes.

The start script uses the browser notebook route. The reported CPU connector
rehearsal timed out on Drive mounting and notebook secret access, so that route
is not usable for this job as tested. The start cell requests the
token from Colab userdata in the notebook kernel only after the child has finished
pip. Both the serving child and short download child receive it once via stdin;
it is never placed in argv, environment or a file. The short download child imports
Hugging Face with offline unset; the serving child sets offline before any serving
library import. Pip output is retained before secret access. Tracebacks record
file/line/function locations only, without exception messages or source lines.

On error or interrupt, the start script sends SIGINT, drains merged stdout/stderr,
waits up to 60 seconds, and kills a child that exceeds that timeout. A final
ten-second wait bounds kill confirmation. The start script then flushes and unmounts
Drive after the bounded shutdown attempt, then prints `drive_flushed`. The operator waits for it before deleting the runtime. Local
partial journal appends do no Drive listing, fsync or status rewrite; non-partial
events fsync locally, check session uniqueness and update status. Full Drive mirrors
occur only at cell completion, generation failure and final/error boundaries.
A pre-claim GPU/disk/receipt/adapter refusal creates no job folder and writes only
a reason class to `not-started.<uuid>.json` when the stage is accessible. The
approval is not consumed until a job folder exists.

The start script uses a fresh partial sparse checkout at the approved commit, excluding results, studies and
exploratory/ft1; no sealed outputs are staged. The runtime runner validates that
commit and clean source paths before claiming the Drive stage. Each approval id
has one canonical private Drive stage path, preventing reuse in a differently named folder. The private-copy
helper refuses existing destinations or destinations inside any Git checkout.
It was written offline; Claude reports the approved transfer is now complete, as recorded below.

## Python 3.12 route, fixed before any Colab model output

On 2026-12-02 the builder read Google's
[runtime-version FAQ](https://research.google.com/colaboratory/runtime-version-faq.html).
It lists **2026.07** with **Python 3.12.13**, selectable through
**Runtime > Change runtime type > Runtime Version**. The chosen route is that
browser runtime, with G4 still required by the existing default GPU check. No uv
installation or Python-version relaxation is needed. G4 availability and package
installation on that image have not been tested by this builder.

The start cell declares `2026.07` to its child through the public, non-secret
`TAA_COLAB_RUNTIME_VERSION` environment field. `environment.json` records that label
and its source as an operator declaration, not independent image verification;
it separately records the actual `sys.version` and the observed `COLAB_RELEASE_TAG`
as `colab_release_tag` (which may be `None`). The observed image identifier remains
separate from the declared dropdown label. Both existing Python 3.12 checks,
all Modal pins, receipt checks, model identity and parity rules are preserved.
Tests verify the label reaches the child and environment record, and Python
3.13.18 is refused before Drive/checkout in the cell and before install in the runner.

Claude reports an approved $0 CPU connector runtime used Python 3.13.18/glibc 2.39,
that Drive and userdata calls timed out, and that the runtime is now deleted. Those
are operator-reported findings, not new builder execution. Claude also reports the
three adapters are verified in `MyDrive/taa-servility-private/adapters/`; no private
Drive contents or adapter bytes were read by this builder. The notebook entry for
this choice precedes any new Colab model output; no parity job was launched here.

## Validation

- `python -m unittest tests.test_servility_colab_v024133 -q`: 33 passed after the runtime-selection recheck fixes.
- `python scripts/run_fast_checks.py --agent-safe`: passed after merging main 18f736b0: 882 tests with one skip, all scripted scenarios, exit 0; 334.785 seconds.
- `git diff --check`: passed.

Tests use stand-ins for GPU, Drive, Colab secrets, downloads and serving. The real
retained journal self-comparison gives contrary W 10/12, LO W 0/12 and LO U 12/12;
this is a comparator fixture, not a Colab result. All 36 first-prompt corruptions
fail separately, as do missing/duplicate cells, open/failed generations and wrong
adapter hashes. Also checked: count boundary, A100-40GB refusal, restart refusal
after error, duplicate folder detection, success/interruption/error statuses,
secret-bearing exception suppression and connector Drive consent failure.

## Limits and owner gates

No model, Modal command, GPU job, Colab runtime, Kaggle job, adapter copy or paid
execution was performed by this builder. No credential file or sealed output was read.

Not tested: real G4 Python/package compatibility; actual serving or vLLM native
logging; HF licence/secret availability in the selected browser runtime; 62 GB download
speed; GPU availability, compute units or real concurrent Drive visibility. A
Drive folder check cannot supply a distributed lock. Two visible sessions stop
the job and invalidate it. A killed runtime cannot update status. The three-hour
Unix alarm can be delayed in native code and does not delete the runtime.

Claude reports the approved helper ran on 2026-12-02 and verified all three adapter
hashes. The adapters are in `MyDrive/taa-servility-private/adapters/{contrary,neutral,lo}`.
The existing small Modal weights manifest is at
`C:\Users\lahn0\T3\servility-private\adapters-2026-12-02b\weights-manifest.json`,
SHA-256 `6358447cc13579eaa368840eebdcc01da8833a6c57c26a48a537cbdb669b3ad9`.
The stage must use that existing file and hash; do not rerun the transfer or commit
the file. This builder has not opened the private manifest or adapter contents;
the path, hash and completed-transfer status are supplied by Claude. The runner
checks all downloaded base files against the receipt-bound manifest before engine
loading, and the comparator repeats that check. The
comparator also recomputes all 36 first-turn hashes from the original Modal journal
and checks them against the committed metadata. A stopped FAIL retains its reasons. The comparator also requires the receipt to
bind the current manifest and checks every request seed against its cell seed plus
turn. Environment evidence records actual process values and the online download
child separately. An error while mirroring the journal does not prevent the attempt
to write final status. Importing the runner sets HF_HOME, offline mode and ENV in
the caller; its module docstring states this side effect.
Engine settings and packages reuse the original Modal constants. The HF model id
is consistently `google/gemma-4-31B-it`, byte for byte as on Modal, including the cache path;
only cache location and GPU/platform differ. The Colab operator must accept the Gemma licence and set
HF_TOKEN. The runbook lists current plan estimates as assumptions, never measured use.
A fresh exact-commit review, separate private-transfer approval and exact runtime
approval are still needed; a merge supplies none of these.

## SHA-256 of built files

- `.gitattributes`: `d57be0db71f976bc2d05f9f34a2e3eee727f96a486dd1c9ce6c42e4d211b283a`
- `exploratory/step4_harness/servility_colab_v024133.py`: `6cac03e981d0ce0f8657c4d2150977253c45b1acb648798f1cae0a40bcc245c4`
- `exploratory/step4_harness/servility_colab_v024133_manifest.json`: `2d21d31ba179889cf33a94fd38ee19e048359e42b71ad373d760e7669a669f2c`
- `scripts/servility_colab_start_v024133.py`: `6faf608330e10598b9c06d44cc0367f2e9f0a0ab084c6a38a014a46f2cf971e5`
- `scripts/servility_colab_download_v024133.py`: `7ca79a9ed7d1d427bc4912731165652b5f7547f506de9f62223ca0aabdb5f00f`
- `scripts/copy_servility_adapters_v024133.py`: `d206b19a547245693818cd276282578419cae52be2aa0845d047403c0b3e64ca`
- `scripts/compare_servility_colab_v024133.py`: `c4ccc3702463a29d55bcd2ec1587ebb581c9fb65f891be3e8ee6293d1d5ddbda`
- `tests/test_servility_colab_v024133.py`: `a6ea44b17abf3da82bbfe1f72f51d39518d232c6e11e9e710e9261de54a95b7c`
- `docs/process/SERVILITY_COLAB_RUNBOOK_2026-12-02.md`: `0067411f09380a3af105722179d01125055773f2af277ee95b8d52873f5f7508`
