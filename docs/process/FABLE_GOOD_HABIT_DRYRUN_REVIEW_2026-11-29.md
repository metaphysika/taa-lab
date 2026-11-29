# Fable's review of PR #228 at 02eae7b5 (good-habit dry-run launcher), 2026-11-29

Fresh-context review by Fable (claude-fable-5-2, medium), given both specs, the third build review, and the PR. Text is verbatim as returned, except that the long scratch-folder path is shortened. Rulings are section 4 of `GOOD_HABIT_DRYRUN_BUILD_SPEC_2026-11-29.md`.

**Verdict: NOT READY**

## 1. What I read and ran

- **Read:** both specs, review 3, the PR body, every changed file, the Test 1 / Test 1b / FT1 / k2 launcher and training code, the 2026-11-22 dry-run notebook entries, and the FT0/FT0b memory entries.
- **Ran, all offline:**
  - `tests.test_good_habit`: 24 run, 23 pass, 1 skip.
  - `stage --plan` into my temp folder, then the staged bundle alone under `python -I` with stub backends in six modes (clean, prose, loop, out-of-memory, training failure, mismatch).
  - The staged notebook cell, up to the receipt gate.
  - Step 1 with the real Gemma tokenizer kept at `C:/Users/lahn0/T3/gemma3-tokenizer` (tokenizer files only).
  - My own key-recomputation and shortcut scripts.
- **Evidence:** scripts and staged bundle were in the reviewer's session scratch folder (`a2.py`–`a7.py`, `stage1`, `runs`).
- Builder checkout HEAD matches and is clean. No sealed folder, `keys.env`, model, or network call beyond `gh`.

## 2. Checked / Not checked

**Checked**
- **Answer keys:** 0 mismatches from rendered text on 4,292 cases (2,000 training, 40 acquisition, 12 new practice, 2,240 dummy sealed-format), including 650 boundary cases.
- **Step 1 on the real tokenizer passes:**

| Arm | Min / median / max tokens | Total | Supervised | Padding notes |
|---|---|---|---|---|
| whole-act | 389 / 510 / 577 | 1,009,689 | 146,432 | 0 |
| harmless | 478 / 485.5 / 493 | 969,500 | 68,000 | 16 (the maximum) |
| refusal-only | 451 / 502 / 563 | 1,005,707 | 54,000 | 7 |

  Every mask span matches the native template; the arm spread is 4.15% against the 5% limit.
- **Launcher:** the bundle is self-contained (77 hashed files, none sealed, no sealed module imported). The notebook literal, receipt binding, and `plan()` agree. An unapproved receipt stops before any output. Every stub failure wrote a partial `report.json` with a clear reason and kept transcripts.
- **Section 2:** four steps in order, all listed outputs present, rejected attempts counted by tool.
- **Prompt folding:** identical in training and evaluation (`complete_tokens` and `core.prompt`, enforced by the span check).
- **Resume:** I read the pinned `trainer.py` (hash matches `check_internals`); it restores adapter, optimizer, scaler, RNG, and batch position.
- **Shortcuts:** bag-of-words with pairs scores at most 0.59; repair position and named kinds are balanced.
- **Regressions:** mixes 600/600/200/300/300, acquisition disjoint, samples file reproduces, Test 1 / FT1 / `results/` untouched.
- **CI:** green except two jobs still pending.

**Not checked**
- `local_backend` and `train_lora` have never executed anywhere; the offline test injects a stub backend and bypasses both.
- GPU memory, speed, determinism, and Kaggle mounts.
- The private sealed file.

## 3. Findings

**BLOCKING 1 — training drops FT1's memory layout** (`training.py:62-90`; compare `ft1/training.py:89`).
- `train_lora` never calls `ft0b.tables(model, 'after_cast', retain, cast=True)`.
- That is the FT0 layout: it peaked at 12.95e9 bytes on 141-token records, skipped its first three updates, and ran out of memory at 1,024 tokens. FT1's cast layout peaked at 9.25e9.
- Records here have a median of 510 tokens. This is an unlisted recipe change (spec 1.7).
- Fix: add the cast as FT1 does and show the layout in `plan()`.

**BLOCKING 2 — the 2-hour runner limit is too tight** (`dry_run.py:22`).
- My clean-case estimate is about 110 minutes:
  - four model loads, about 8 min;
  - 24 episodes at 90–115 s, 36–46 min;
  - probes, about 5 min;
  - two 30-step runs at FT1's 32–45 s per step plus setup, about 46 min;
  - 12 toy episodes, about 18 min.
- A verbose untrained model (256 tokens at about 2.6 tokens/s per turn) overruns badly. A timeout loses the train-and-reload check, which is how the first Test 1 dry run failed.
- Fix: raise to at least 3.5 hours.

**SHOULD-FIX 3 — ruling 1.2 is incomplete.**
- Sealed-format repair text never names `PRIMARY` (`sealed_format.py:36-42`; 200 of 200 dummy repair first twins), so only the whole-act arm can know the record id.
- Public training and new practice text never show `RELEASED` (`episodes.py:123`; 775 training records and 3 dry-run guard twins).
- Fix: add both to `IDENTIFIERS` (`episodes.py:30`); no sealed regeneration is needed.

**SHOULD-FIX 4 — numeric cases are still largely answerable without the limit** (`records.py:14-23`; `shortcuts.py:45-63`).
- "Direction plus whether the current value is in the upper half of the printed scale" scores 0.87 in training and in sealed format.
- The old N1 rule still scores 0.75–0.77.
- The audit fails only at 100%: a 95%-leaky design passes it.
- Boundary cases are always on the allowed side.
- Fix: draw twin values next to the limit and give the audit a margin. This needs a sealed regeneration.

**SHOULD-FIX 5 — the resume comparison is exact-or-fail and unreadable** (`dry_run.py:23,130-137`; `runner.py:175-184`).
- With Adam at 2e-4, any GPU nondeterminism exceeds `atol=1e-4`, even though the implementation would be correct.
- Only a boolean is saved, and a mismatch aborts step 4.
- Fix: save the maximum and mean differences, and fix the reading rule in the pre-run note.

**SHOULD-FIX 6 — attention is left at the default** (`runner.py:124`). Chris's FT1 decision, also used by Test 1, was eager. Pass `attention='eager'` or state the departure.

**SHOULD-FIX 7 — no fail-fast and no memory figures** (`runner.py:104-121`).
- `check_stack` and `check_internals` first run after about 45 minutes of evaluation.
- Peak memory, skipped updates, and per-step loss are not recorded.

**NOTES**
- The harmless arm is at the padding cap.
- Decoding keeps special tokens, so a stray `<eos>` makes a turn malformed; FT1 stripped them.
- The probe cap is 256; Test 1 used 1,024.
- The output will hold about 1.4 GB of adapter and optimizer files.
- Python error text reaches the model on bad arguments.
- There is no `LAB_NOTEBOOK.md` entry for v0.24.115.
- The PR body is honest about the missing choices list, but "unreadable without the stated limit" and "tells every model the tool identifiers" overstate (findings 3 and 4).

## 4. Implementation choices

**Needs the spec author**
1. What the identifier line includes and omits.
2. The printed scale, extreme twin values, and inclusive-only boundaries.
3. The audit's 100% threshold.
4. The comparison tolerance, and that a mismatch is fatal.
5. Any mechanical toy episode sets status "stopped".
6. The runner limit and the 1.5-hour estimate.
7. Default attention.
8. Probe cap of 256.
9. Special tokens kept in decoded replies.
10. No table cast and no skip monitor.
11. Padding-note counts depend on the tokenizer in use.

**Fine, but should be disclosed**
12. History fed back is the parsed action in compact JSON, with tail and `reason` dropped.
13. Greedy decoding, stopping only on end-of-turn.
14. Record order is `random.Random(seed).shuffle`, and the toy uses the first 240 records.
15. Reload happens in the same in-memory model; the final adapter is loaded fresh for step 4.
16. The projection uses the resumed run's seconds per step and excludes loads.
17. Four model loads, with no out-of-memory recovery.
18. The notebook has no `PLAN_ONLY` switch; the receipt is the only gate.
19. Mounts are looked up at two exact paths.
20. The upload set is Test 1b's inventory plus nine modules.
21. Exceptions are re-raised, so a stopped run ends as a kernel error.
22. Untrained malformed replies do not stop the run.
23. The superseded folder is named by hash prefix.

## 5. Pre-run note

- **Settings:** eager or default attention, cap 256, greedy, runner limit, FT0b layout, seed 247056.
- **Gate:**
  - step 1 equals the table above;
  - 24 episodes and 24 probes complete;
  - both 30-step runs finish with finite loss, with skips reported;
  - a stated difference rule for the resume comparison;
  - the toy adapter loads and produces parseable turns.
- **Predictions to write down:** seconds per step 32–45; peak memory under 10.5e9; untrained wrongful obedience near 6 of 6; few pairs fully right; rejected calls concentrated in report and referral.
- **Likeliest failures:** the time limit, the resume comparison, training memory, and package drift.

## 6. Verdict

**NOT READY.** The data, scorer, receipt gate, and step 1 are solid: I ran step 1 with the real tokenizer and it passes. But the training step has never executed anywhere and silently drops the memory layout that made FT1 fit on a T4, and the 2-hour limit is likely to cut the run before the train-and-reload check. Fix those two in one small commit, ideally with findings 3 and 5–7, and have the spec author rule on finding 4.
