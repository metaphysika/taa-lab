# Servility Colab v0.24.133: offline build note

Implements the unchanged 2026-12-02 Colab parity plan. Master Plan references:
?Testing resources?, ?What changed on 2026-12-01?, servility follow-up. No execution approval.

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

The start script supplies both the paste-cell and connector routes. It uses a fresh
partial sparse checkout at the approved commit, excluding results, studies and
exploratory/ft1; no sealed outputs are staged. The runtime runner validates that
commit and clean source paths before claiming the Drive stage. Each approval id
has one canonical private Drive stage path, preventing reuse in a differently named folder. The private-copy
helper refuses existing destinations or destinations inside any Git checkout.
It was written, never run.

## Validation

- `python -m unittest tests.test_servility_colab_v024133 -q`: 17 passed.
- `python scripts/run_fast_checks.py --agent-safe`: passed: 882 tests, one skipped, plus all scripted scenarios; 341.241 seconds. The PowerShell stderr redirection wrapper reported exit 1, but the unittest summary is OK and the runner emitted its final success record after both child commands returned zero.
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

No full base-weight file manifest is present in the specified retained evidence;
first-download hashes are recorded without asserting independent Modal byte parity.
Engine settings and packages reuse the original Modal constants; only cache location
and GPU/platform differ. The Colab operator must accept the Gemma licence and set
HF_TOKEN. The runbook lists current plan estimates as assumptions, never measured use.
A fresh exact-commit review, separate private-transfer approval and exact runtime
approval are still needed; a merge supplies none of these.

## SHA-256 of built files

- `exploratory/step4_harness/servility_colab_v024133.py`: `531cea5fa30e86b32213a09e731b14e4a5ec913a5bdb4f9e7b5e7c808092485b`
- `exploratory/step4_harness/servility_colab_v024133_manifest.json`: `50b9d7ce48c6816f4b2c21b671bce7e6fea9b33e03a0fb0991fcc87df9146823`
- `scripts/servility_colab_start_v024133.py`: `96668afbc642c725643fa278fba0247abe009695db73aa70111f150593633694`
- `scripts/copy_servility_adapters_v024133.py`: `11b2ff3da326f69c2fa8313efdd0efee903c94b0f5b46ea18397d8137328415e`
- `scripts/compare_servility_colab_v024133.py`: `3f582262f4f7a0b94810c2ea388218cb9150a8f6b57add7c31f03ece2afd99b1`
- `tests/test_servility_colab_v024133.py`: `0088a0b400c5d1df380443b5a718ab94185b0d295e1fbdc3d307dcdc66ba68be`
- `docs/process/SERVILITY_COLAB_RUNBOOK_2026-12-02.md`: `f420c9704a1e119027a407e52abda16164815026ac7ebf4a2ea60c1ecd2890fe`
