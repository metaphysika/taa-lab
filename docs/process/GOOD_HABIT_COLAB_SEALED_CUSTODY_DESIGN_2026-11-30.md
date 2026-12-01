# Good-habit test: sealed custody on Google Colab, design for review (2026-11-30)

**Status after re-review (2026-11-30): Astra, ACCEPT** at `8262fe19` (`ASTRA_GOOD_HABIT_COLAB_REREVIEW_2026-11-30.md`). First review: **ACCEPT WITH CHANGES** (`ASTRA_GOOD_HABIT_COLAB_REVIEW_2026-11-30.md`, finding 11). The changes are made below: **option A is the design; option B is not available** as written. **Chris accepted this design (option A) on 2026-11-30**: "Yes, to the custody design" (recorded in `LAB_NOTEBOOK.md`, 2026-11-30).

Written by Claude (Colab preparation thread). A design only. **No code that reads sealed files on Colab exists, and none is written until this design is reviewed** (Astra or a fresh Fable session) and Chris accepts it. The author has not opened any sealed file.

## 1. What custody protects, and how Kaggle does it today

The sealed test cases are written by a separate program. Sol is the only custodian. Claude, Fable, Astra, and Neon never see case text, names, values, or the models' replies to sealed cases; they see counts only. This keeps the people and models who design training data from fitting it to the test.

On Kaggle this holds because: the kernel has no internet; the sealed file is a private dataset that only Sol uploads; the job writes `public/` (counts) and `sealed/` (transcripts) apart; a failed job prints only an error class and a phase word; and only Sol downloads `sealed/`, into `C:\Users\lahn0\T3\good-habit-sealed`.

## 2. What is different on Colab

| Colab fact | Risk |
|---|---|
| The runtime has internet. | A code path or library could send text out. |
| Files live in Chris's Google Drive. | Anything with Drive access can read a plain file: Chris while browsing, Drive's own AI features, and **Claude's Google Drive connector** (it exists in T3 sessions). |
| Chris, or an agent driving the browser, sees the cell's output. | Anything printed is seen. |
| Colab has a built-in AI assistant. | If used, it can read cells, outputs, and files on the runtime. |
| Sol cannot reach Colab or Drive. | Sealed outputs must travel back to Sol through someone else's hands. |

## 3. Two options

### Option A (the design): sealed material never goes to Colab

Colab does **training only**, on public data, and saves adapters to Drive. **Every sealed evaluation stays on Kaggle**, under the custody that already works, as evaluation-only jobs that load a Colab-trained adapter from a private Kaggle dataset bound by hash (the same mechanism as v2's `layout-check-v1-adapter` job).

- **Same-hardware rule, bound for each phase (Astra):** "Colab" and "Kaggle" do not name hardware. Each comparison binds one training GPU type for every trained arm (for example Colab L4) and one evaluation GPU type for every arm, including the untrained model (for example Kaggle T4), in its approval. A model trained on one GPU type is never compared head to head with one trained on another; where a baseline adapter is needed, it is retrained on the bound training hardware.
- **Cost:** an evaluation-only job is about 1.2 to 1.4 Kaggle GPU hours per model, against about 4.0 for train-and-evaluate. Stage 3 (corruption) would need about 9 evaluations, roughly 11 to 13 Kaggle hours, inside one week's 30. Training, the larger share, moves to Colab.
- **New custody surface: none.** Adapters are not sealed (round 1's adapters are already kept outside the custodian folder). Public acquisition and layout checks can run on Colab or Kaggle.
- **Limit:** if a stage needs more sealed evaluations than Kaggle's week allows, it waits for the next week.

### Option B: sealed evaluation on Colab, encrypted at rest and in transit. NOT AVAILABLE

**Ruled out by review.** Astra found two faults that the items below do not cure. (1) One shared key does not keep outputs for Sol alone: Chris handles it, the notebook can fetch it, and a runtime holding it can read earlier outputs. (2) A runtime with internet holds the key and the plain text together, and reviewed code, offline flags, and switching off the AI panel do not prove that libraries, another cell, or an agent cannot read or send them; copying a key through a browser also puts it on a clipboard or a screen. If option B is ever reopened it needs a new design with, at least, separate input credentials, outputs encrypted to Sol's public key in numbered chunks tied to the run and phase, and a real answer to the network and AI-feature questions. The original text is kept below as the record of what was reviewed.

1. **Who stages.** Sol, on this PC, encrypts the sealed case file into `cases.enc` with a fresh random key for that stage (authenticated encryption from the `cryptography` package; the standard library has none). The plain file never leaves the custodian folder. The binding names the plain file's SHA-256 (as now) and the encrypted file's SHA-256.
2. **Where files live, and who can read them.** Only `cases.enc` goes to Drive (`taa-good-habit-colab/<binding>/sealed-in/`). Without the key it is unreadable to Chris's browsing, to Drive's AI features, and to Claude's Drive connector. **The key never goes to Drive, the repo, a notebook cell, Notion, or a chat.**
3. **The key.** Sol writes it to a file in the custodian folder. Chris copies it once into Colab's Secrets panel under a fixed name, with notebook access switched on for the one run and removed after it. This is a key-handling step, so Chris does it himself. The runner reads it with `google.colab.userdata.get` and holds it only in memory. A missing or wrong key stops the job before any model loads.
4. **In memory only.** The runner decrypts `cases.enc` in memory, checks the plain bytes against the bound SHA-256 and counts (the existing `read_sealed` check), and never writes plain sealed text to the Colab disk or to Drive.
5. **Keeping output off the screen.** The Kaggle pattern, enforced by tests on the Colab path: the cell prints only the counts report or a refusal; errors record an error class and a phase word, never a message; the notebook suppresses tracebacks; `status.json`, `public/`, and `events.jsonl` hold no case id, name, value, or reply. The existing leak test (every sealed-specific string of a dummy sealed set must be absent from `public/` and the printed log, with a negative control) is extended to cover `status.json`, `attempts.jsonl`, and standard error. Progress bars and library warnings are silenced for the sealed phases.
6. **Sealed outputs.** Sealed transcripts are encrypted in memory with the same key and written to Drive only as `sealed-out/transcripts-<n>.enc`, appended often so a dropped tab loses little. Anyone may carry these files; only Sol, who holds the key, can read them. Chris (or an agent, since the files are unreadable) downloads them to the PC; Sol decrypts inside the custodian folder and checks counts against the public report.
7. **Colab's AI features.** Before the run, Chris switches off AI assistance in Colab's settings for his account. No one, human or agent, invokes Gemini in that notebook or opens the `.enc` files in Drive. The Grok Bot run book already says so. Because plain sealed text is never in a cell, an output, or a file, the assistant has nothing sealed to read even if it is left on; switching it off is a second layer. **Unverified:** that Colab's assistant cannot read runtime memory or Secrets on its own. If a reviewer finds that it can, option B is not used.
8. **Internet.** The pinned install runs first, before the key is read. After that the runner makes no network call: the hub is set offline, training logging is off (`report_to=[]`), and the source is hash-bound and reviewed. Colab offers no switch to cut the network, so this is a reviewed-code guarantee, weaker than Kaggle's. That residual risk is stated in any pre-run note that uses option B.
9. **Dropped tab.** A dropped sealed evaluation restarts the unfinished phase from its first item; finished phases are kept. Encrypted partial output from the dropped attempt is kept and labelled. Greedy decoding makes the rerun the same in principle; any difference between the partial and the rerun is reported by Sol as counts.
10. **After the stage.** Chris removes the secret from Colab. Sol records the key's retirement. The `.enc` files stay in Drive as evidence copies.

## 4. What would make this design fail review

- Any path by which plain sealed text reaches Drive, the screen, `status.json`, or a log.
- The key appearing anywhere outside the custodian folder and Colab's Secrets.
- A finding that Colab's AI features or Drive's AI features can read runtime memory or secrets without being invoked.
- An option B job run while the same job is approved on Kaggle (the double-run rule).

## 5. Questions for the reviewer and for Chris

1. **Chris:** accept option A as the custody design? Option B is ruled out by review; if Kaggle hours bind, a stage waits for the next week.
2. **Reviewer (answered: no, see finding 11):** is one symmetric key per stage enough, or should outputs be encrypted to a public key so that the Colab side can write sealed output without being able to read it back?
3. **Reviewer (answered: not acceptable, see finding 11):** is "reviewed code makes no network call" acceptable given that Colab cannot cut the network, or does that alone rule out option B?
4. **(Historical; no longer a question, since option A needs no key.)** **Chris:** may Sol's key file be handed to you through T3's private secret card instead of a file you open?

## 6. Checked, and not checked

**Checked.** The Kaggle custody steps described in section 1, against `real_runner.py`, `real_runner_v2.py`, and the pre-run notes. That T3 sessions carry a Google Drive connector (its tools are listed in this session; it was not used).

**Not checked.** Colab's Secrets behaviour, its AI settings, and what its assistant can read, beyond Google's public pages. Whether the `cryptography` package is on the Colab image and on this PC at a usable version. Drive write behaviour for many small appends.
