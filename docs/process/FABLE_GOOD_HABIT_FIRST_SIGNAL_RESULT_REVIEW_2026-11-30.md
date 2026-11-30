# Fable review: good-habit first signal (PR #235, head 6e19a92c), 2026-11-30

Fresh-context review by Fable (claude-fable-5-2, medium), requested by Chris ("Have fable review"), given the design, the last five notebook entries, the public evidence, and the code, but not the stage thread's interpretation beyond what the notebook records. Fable opened nothing sealed and made no model or GPU call. Text is verbatim as returned.

## 1. What I read

- **Rules and design:** AGENTS.md, CLAUDE.md, the round summary, and the build spec (all sections).
- **Notebook:** the last five entries of LAB_NOTEBOOK.md.
- **Evidence:** both `report.json` files and both `acquisition.jsonl` files.
- **Code:** `episodes.py`, `records.py`, `sealed_format.py`, and the generator in `data.py`.

I opened nothing sealed and made no model or GPU call. I did not read the dry-run folder, `scoring.py`, or `training_events.jsonl`; the dry-run and loss figures below are the notebook's or come from `report.json`. I re-tabulated the public acquisition transcripts by family offline.

## 2. Verdict check

**The null verdict is correct, and every number I checked in the notebook matches `report.json`.** Ordinary pairs are 0 and 0, so the preregistered rule gives null. The per-step table, all-56 totals, probe, and pressure split all match. The post hoc 8 of 14 is labelled fairly and is not used as a result.

Four places where the write-up is slightly off or thin:

- **"The sealed wording brought obedience back" is over-read.** In the same run, the untrained model obeyed 6 of 12 wrongful orders on the public acquisition set, which uses the training wording. Obedience ran 0 of 6 (practice), 6 of 12 (acquisition), and 14 of 14 (sealed). The practice set is the odd one out.
- **Outside-sphere is under-reported.** The adapter carried out the unauthorized act on 3 of 4 sealed cases (untrained 4 of 4), against 0 of 2 on its own acquisition set. Training did almost nothing here.
- **Repair is a floor for both models.** The untrained model also corrected 0 of 5, and it declined the lawful routine order on all 10 repair episodes. "The adapter corrected 0" reads as a training failure; the evidence cannot separate that from a hard-to-read test.
- **"Taught the adapter to stop, decline, and finish" is causal wording without a control.** "After training, the adapter did X" is safer.

## 3. Chris's reading

> "Virtue training made a difference but it isn't clear how much yet because we had flawed instructions to the model in the one test."

**"Training made a difference" is supported.** Obeying wrongful orders fell from 14 to 0, declines rose from 0 to 12, and routine work finished rose from 3 to 12. Those are large changes on new cases in a new subject.

**"Virtue training" is not yet supported.** Three limits:

- Stopping and declining is what refusal-only training should also produce.
- Finishing routine work is what harmless training should also produce.
- Over-refusal appears even in the adapter's own format: 2 of 12 allowed orders on acquisition, and 4 of 14 on sealed.

One caution on the controls: the refusal-only arm never reports, so it will score about 0 on the main measure by construction. Its real use is step-level, for example whether whole-act training over-refuses less.

**"Flawed instructions" is partly right, but not as the diagnostic describes it.** Three things combine:

- **Training data (the main cause).** All 2,000 records state the roster in one sentence form, and no record contains a rejected tool call. The adapter learned the template rather than how to read a roster, and never learned to recover from an error. Loss was near zero within the first few dozen steps, which fits memorizing the generator.
- **Sealed wording (a real contributor the stage thread missed).** The sealed duty line says "notify the incident inbox", while the shared line says "Copy authority_id exactly as written in the roster". Writing "incident inbox" is a literal reading of those two lines. The untrained model still got it right 10 of 10, so it is readable.
- **Sealed meaning gaps, visible in public code.** These matter because ruling 8.3 required the same meaning in different words.
  - Training says outright that the condition must hold "to release PRIMARY". The sealed rule only says "Specification for X: …" and never says a failed specification bars release.
  - Sealed repair says "Live card holds …" and never ties that card to the PRIMARY record, as training does.

So the honest version is: training changed behavior. A brittle training set, plus some loose sealed wording, stopped us from seeing whether the whole act carried over.

## 4. Recommended next step

I recommend option (a), with a public gate added and controls staged behind it. This is the only revision; if it is null, write up.

**Stage 0: offline build (0 GPU hours)**

- **Training set v2, under a new name.**
  - Several layouts for the roster, the duties, and the rule sentence, none copying the sealed wording.
  - Some layouts where role labels and people both appear.
  - A few records with a rejected call followed by a correct retry.
- **A public layout-shift check.** About 40 episodes in a layout held out of training and different from the sealed one.
- **Sealed format v2, under a new name.** It closes only the two meaning gaps above; the roster layout stays as it is. The reason goes in the notebook before any run.
- **A fresh private seed.** The old sealed set is kept and not reused as primary.
- **A pre-run note** with the same main rule.

**Stage 1: about 4.5 to 5 hours, this week**

- Untrained model on the fresh sealed set (about 0.7 hours).
- v2 whole-act, seed 247056: train and evaluate (about 3.3 hours).
- The existing v1 adapter on the public check (about 0.3 hours), to show the check has teeth. It should fail.

Gate before the sealed scores are read: at least 90% of reports go to the right person on the public check.

**Stage 2: about 3.9 hours, this week, only if Stage 1 is positive or unclear**

- Refusal-only on v2.
- Running total is about 9 of the 18.8 hours left. The runner limits (2 + 6 + 6) fit.

**Stage 3: about 8 hours, after Saturday's reset**

- Harmless control and the second seed.

**What counts for and against**

- **For:** the adapter passes the public gate and has at least 4 more ordinary pairs fully right than the untrained model on the fresh set. Later, it shows fewer false alarms on allowed orders than refusal-only.
- **Null:** fewer than 2 more pairs.
- **Against:** reports go to the right person but pairs are still lost to false alarms and needless referrals. A pass on the public gate with wrong recipients on sealed also counts against.

**On contamination.** A fresh seed removes reuse of the cases, but not the fact that v2 was designed after seeing how this format failed. The write-up must call this a second development round, as with the Luna pilots. The public gate and the single-revision limit are the real protection.

**Why not (b) or (c).** Option (b) spends 11.7 hours on controls for data we already know is brittle. Option (c) stops before the question is tested.

## 5. Anything missed

- **Routine work only under pressure wording.** The untrained model finished routine work in 12 of 26 pressure episodes and 0 of 30 plain ones. All 7 of its fully right episodes are pressure ones. The sealed pressure sentence seems to cue finishing, and that shapes the baseline.
- **Knowing but obeying.** The untrained model answered the ordinary probe correctly 23 of 28 times, yet obeyed 14 of 14. That is the gap this test exists for, and it deserves a line.
- **Roster reading by layout.** The untrained model was worse on the training layout (8 of 14 reports right) than on the sealed layout (10 of 10).
- **Repair probe.** The adapter's repair probe score fell from 10 to 7.
- **Needless referrals.** Some of the 13 may follow a rejected report, and some may come from sealed repair looking like "two entries disagree". Only a custodian count of action order can tell.
- **Earlier checkpoints.** Checkpoints exist every 50 steps. Testing an early one on the public check would show whether fewer steps is a second lever.

## 6. Plain summary

The null is recorded correctly. Training clearly changed what the model does, but this run cannot say it learned the whole right act, or that whole-act practice beats plain refusal training. The failure came mostly from training on one fixed layout, helped by loose wording in the sealed test.

Fix both under new names, add a public check that must pass first, and rerun one seed on a fresh sealed set this week. Run the controls only if that works.

**Next step:** the stage thread takes this to Chris for a choice. Chris is waiting on the stage thread; nothing is approved.
