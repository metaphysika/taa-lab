# Astra fourth review: good-habit Colab runner at 95083ec8 (2026-11-30)

Recorded by Claude (Colab preparation thread). Astra (codex gpt-6.2-astra, high) reviewed commit `95083ec86bb1c50758ad60a08820ba01470d19cd` as a fresh child task with the original files. The text below is Astra's, unchanged, except that its link targets into its own temporary checkout are left out. The fixes are described in the `LAB_NOTEBOOK.md` entry "Good-habit Colab runner: Astra's fourth review and fix round 4".

---

**Code verdict: NOT READY**

The normal comparison command now requires exactly one matching job folder, and the Colab retention policy matches the copy code. I found two remaining ways to mishandle evidence. The stager can list unrelated files for upload, and the comparison can accept a job folder copied from another approval. Several sentences also still promise more than the code or tests establish. The fixes below are local. None requires a live run or a lock on Drive.

## Third-review findings

| # | Finding | Disposition | Evidence at `95083ec8` |
|---|---|---|---|
| 1 | Accepting a report | PARTLY FIXED | The generated rule, draft gate, run book and comparison command require one visible job folder, but the rule is printed alongside the binding and the comparison checks only the session name. `colab_run.py:147–150`, `colab_stage.py:157–174,191–193`, `colab_parity.py:65–78,137–140`, runner doc lines 93–95, 112–114. |
| 2 | Retention | FIXED | The binding drops Kaggle’s output fields and specifies that Colab keeps checkpoint 15 and both adapters, which the runner copies and hash-checks without deleting the local training folders. `colab_run.py:68–82,105–113`, `colab_runner.py:270–285,319–324,665–671`. |
| 3 | Links and listing errors | PARTLY FIXED | The model and checkpoint checks now run in the requested order and directory-listing errors stop the walk, but source verification still reads files before checking its tree. `colab_runner.py:89–110,130–144,259–267,613–616`. |
| 4 | Interrupt and dropped tab | PARTLY FIXED | The launch handler reports an unknown child state and the run book requires runtime deletion after a disconnect, but the runner doc still groups a cell interrupt with events that end the job. `colab_stage.py:96–118`, runner doc lines 45, 50, 54, 95, 149. |
| 5 | Elapsed time | FIXED | The clock starts inside the runner and is sampled before the final report and status writes, as both the current runner doc and the notebook correction now say. `colab_runner.py:379,464–477`, runner doc line 138, `LAB_NOTEBOOK.md:15561`. |
| 6 | Missing save | FIXED | A readable event log with no save now yields `False` and two missing step values, so the owner can apply the poor grade and still read the other measurements. `colab_parity.py:38–48,105–109`, `tests/test_good_habit_colab.py:936–938`. |
| 7 | Exit code | FIXED | A failed final report write gives child exit 1, a completed report with a failed final status write gives exit 3, and the cell preserves the child’s code. `colab_runner.py:469–483,503–505`, `colab_stage.py:119–120`, `tests/test_good_habit_colab.py:263,509–515`. |

## New and remaining findings

1. **BLOCKING — The upload list can include unrelated files.** The stager creates a new folder for this binding, then builds `upload_files` by walking the *parent output directory*. If that directory already contains another stage or a private file, a person or tool following the printed list can upload it to Drive. The test uses an empty parent. **Minimal fix:** build the list from the three files written in the new binding folder, retaining the binding prefix in their displayed paths. Test with an unrelated sibling file and confirm it is absent. [Stager, lines 168 and 195–196]

2. **BLOCKING — A sole job folder can belong to another approval.** If someone copies the wrong `colab-parity.<id>` folder into a downloaded stage, its report still matches its own folder name. With exactly one such folder and a complete report, the command compares it. Both the report and the stage receipt already carry the information needed to catch this mistake. **Minimal fix:** read the stage receipt, require its approval, and compare the report’s binding digest, commit and job with that receipt before returning the public folder. Test with a complete folder from a different binding. The operator must still check the folder count on the original Drive stage. [Comparison, lines 65–86]

3. **BLOCKING — The notebook calls the generated launch rule part of the binding.** Someone inspecting `receipt.json` will find the duplicate-start policy there, but not the `launch_rule` that the latest entry says it contains. The stager computes the binding digest before calling `describe()`. **Minimal fix:** either put the exact acceptance rule in settings before computing the digest and use that same text in the description, or append a notebook correction saying that the generated plan carries the rule and the binding carries the duplicate-start policy. Also qualify “any later start is refused” in the Checked list as “a later start that can see the first folder is refused.” The local test proves the latter. [Stager, lines 157–174] · [Notebook, line 15563] · [Runner doc, line 163]

4. **BLOCKING — “Before any file content is read” still covers one folder too many.** `verify_sources()` reads `COMMIT.txt` and the listed source files before calling `plain_files(repo)`. A linked source file would therefore be read before rejection. The normal cell extracts verified plain bytes into a fresh directory, so this is chiefly a statement about what the verifier guarantees. **Minimal fix:** move the exact tree check ahead of the first source read, or explicitly limit the runner doc and notebook wording to model hashing, model copying and checkpoint verification. [Source verification, lines 126–144] · [Runner doc, line 64] · [Notebook, line 15560]

5. **BLOCKING — One instruction still treats a cell interrupt as ending the job.** An operator following line 50 can interrupt during child creation and believe training ended. Line 54 and the cell correctly say the child may already be running. **Minimal fix:** say that an interrupt ends the operator’s attempt, and require deletion and confirmation when the child’s exit is unknown. In the same section, change “every later status write” to “every later progress write.” Final status writes deliberately skip the duplicate guard. Also remove “over an hour” as a necessary period of invisibility. The duration of a Colab run has not been measured. [Runner doc, lines 48–54] · [Status writer, lines 172–175]

## Checked

- Verified local HEAD `95083ec86bb1c50758ad60a08820ba01470d19cd`. The full diff from `01275a83` contains 14 paths. No Kaggle implementation, approved v2 stage or retained result changed. The worktree was clean after testing.
- Ran `python scripts/agent_safe_imports.py -m unittest tests.test_good_habit_colab -v` with bytecode writes disabled. **35 discovered, 30 passed, five skipped in 4.277 seconds.** This Windows machine could not create symbolic links.
- Read all five skipped tests. Each creates exactly one link in its own temporary directory. They separately cover a file link, directory link, linked root, linked model parent and linked checkpoint marker. The parent test also checks a valid path. The marker test records attempted reads. I expect all five to pass on Linux with link creation enabled. The separate listing-error test ran here and passed. The real backend computes its trusted parent as `MyDrive`, so it checks both `taa-good-habit-colab` and `models` below it. [Link and listing tests, lines 612–710]
- Traced the sole admitted job, `colab-parity`, whole-act at the first planned seed. Its training records, practice episodes, probes and transcripts use public material. I found no sealed-material read on that execution path. The comparison test read the named public Kaggle evidence and recovered steps 1–15, save 15 and next step 16.
- The tests support the documented simulated checks for receipts, archive contents, import origin, GPU-name matching, duplicate detection when visible, final writes, model copies, package commands and comparison measurements. The latest notebook corrects the elapsed-time claim and the dropped-tab policy. The remaining qualifications to the Checked list and notebook are identified above.

## Not checked

- No hosted CI or Linux execution, network access, package installation, model/API call, GPU, Colab, Kaggle, Modal or Drive mount. No keys or prohibited files were opened. No edits, commits, pushes or PR actions.
- No real Drive visibility timing, child interruption, hard termination, package resolution, model loading, checkpoint restoration, 50-step save cadence, account eligibility, pricing or current terms. The runner document identifies these live limits. This review also did not establish that a downloaded stage is a complete copy of the original Drive stage.
- Launch still requires the real Kaggle base-model hash list, a pre-run notebook entry, a fresh review of the exact launch commit and Chris’s exact-commit approval.
