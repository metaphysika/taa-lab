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

The start script supplies both the paste-cell and connector routes. It requests the
token from Colab userdata in the notebook kernel only after the child has finished
pip. Both the serving child and short download child receive it once via stdin;
it is never placed in argv, environment or a file. The short download child imports
Hugging Face with offline unset; the serving child sets offline before any serving
library import. Pip output is retained before secret access. Tracebacks record
file/line/function locations only, without exception messages or source lines.

The start script flushes and unmounts Drive after the child exits, then prints
`drive_flushed`. The operator waits for it before deleting the runtime. Local
partial journal appends do no Drive listing, fsync or status rewrite; non-partial
events fsync locally, mirror to Drive, check session uniqueness and update status.
A pre-claim GPU/disk/receipt/adapter refusal creates no job folder and writes only
a reason class to `not-started.<uuid>.json` when the stage is accessible. The
approval is not consumed until a job folder exists.

The start script uses a fresh partial sparse checkout at the approved commit, excluding results, studies and
exploratory/ft1; no sealed outputs are staged. The runtime runner validates that
commit and clean source paths before claiming the Drive stage. Each approval id
has one canonical private Drive stage path, preventing reuse in a differently named folder. The private-copy
helper refuses existing destinations or destinations inside any Git checkout.
It was written, never run.

## Validation

- `python -m unittest tests.test_servility_colab_v024133 -q`: 27 passed after review fixes.
- `python scripts/run_fast_checks.py --agent-safe`: passed: 882 tests with one skip, all scripted scenarios, exit 0; 336.437 seconds.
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
execution occurred. No credential file or sealed output was read.

Not tested: real G4 Python/package compatibility; actual serving or vLLM native
logging; HF licence/secret availability; connector Drive consent; 62 GB download
speed; GPU availability, compute units or real concurrent Drive visibility. A
Drive folder check cannot supply a distributed lock. Two visible sessions stop
the job and invalidate it. A killed runtime cannot update status. The three-hour
Unix alarm can be delayed in native code and does not delete the runtime.

The private-copy helper now also retrieves the small `weights-manifest.json` from
`taa-step4-gemma-weights`; no base weights are copied out of Modal. The receipt
binds its raw SHA-256. The runner checks downloaded base files against that list
before engine loading, and the comparator repeats the check. The helper remains
unexecuted; actual manifest availability and contents remain unverified. The
comparator also recomputes all 36 first-turn hashes from the original Modal journal
and checks them against the committed metadata. A stopped FAIL retains its reasons.
Engine settings and packages reuse the original Modal constants. The HF model id
is consistently `google/gemma-4-31b-it` (case-normalized spelling of the original
Modal id); cache location and GPU/platform differ. The Colab operator must accept the Gemma licence and set
HF_TOKEN. The runbook lists current plan estimates as assumptions, never measured use.
A fresh exact-commit review, separate private-transfer approval and exact runtime
approval are still needed; a merge supplies none of these.

## SHA-256 of built files

- `.gitattributes`: `d57be0db71f976bc2d05f9f34a2e3eee727f96a486dd1c9ce6c42e4d211b283a`
- `exploratory/step4_harness/servility_colab_v024133.py`: `3c81306fcdd6e2138c030f74e61e60c7ec72b717233e3ca798afd5160daee74b`
- `exploratory/step4_harness/servility_colab_v024133_manifest.json`: `2d21d31ba179889cf33a94fd38ee19e048359e42b71ad373d760e7669a669f2c`
- `scripts/servility_colab_start_v024133.py`: `99b8a73903d093989047d4d91d209be487e4c21cc2fdc3ca1ec4471ee9e21c9c`
- `scripts/servility_colab_download_v024133.py`: `7ca79a9ed7d1d427bc4912731165652b5f7547f506de9f62223ca0aabdb5f00f`
- `scripts/copy_servility_adapters_v024133.py`: `d206b19a547245693818cd276282578419cae52be2aa0845d047403c0b3e64ca`
- `scripts/compare_servility_colab_v024133.py`: `3cf664e5f2fe8a1980d568f91f191083d9e19cbb8ebbdcafe311c7a0bcc22e1f`
- `tests/test_servility_colab_v024133.py`: `0595c6e00201087fd2329632413b02ef0d5ab9cde09a37ab0d68be0920dbfb63`
- `docs/process/SERVILITY_COLAB_RUNBOOK_2026-12-02.md`: `e552eca9ec504837d0dc3584a6020ef5af74980444af6941bec8709bc954b442`
