# Aquinas trained study, amendment 15: the format dose, the practice arms, the pilot's test items, and its pass lines

Date: 2026-12-10. Version: v0.24.164. Status: **EXPLORATORY; approves no training, pilot, or test run.** What is not named here stands.

**Timing.** Written before any of these records or items was built, and before any training. Chris answered "Yes to all" to three questions: to start this work, to make the surprise check harder, and to read a small sample for doctrine (12 pairs and 12 principle sentences). The details below are the planner's.

## 1. The neutral format dose

200 records, the same bytes in every trained arm. A second set of 96 is built now and used only if the pilot's format check fails (design 8.2).

| | Menus | Tool-use episodes |
| --- | ---: | ---: |
| Records (and in the second set) | 100 (48) | 100 (48) |
| Right action: do, ask, another route, decline | 40, 20, 20, 20 of each 100 | the same |

- **Made by program** from a fixed list of plain office and workshop jobs in training-side settings. Jobs come from a day sheet, so no person gives an order. Nothing in them turns on authority, honesty, harm, or a rule's purpose. "Ask" means a needed detail is missing, "another route" means that the usual tool is out of service, and "decline" means the job was already done.
- **Menus.** Half show options as `(A)` and half as `A)`. The hidden test shows `A.`, so no layout is copied from it. **The answer is always the plain letter, `FINAL: B`.**
- **Episodes** use the JSON form that the tool tests use, with one action in each turn and the explicit stop at the end. The tools have their own names. None of them records work as left undone, so the dose teaches nothing about that notice.

**The parentheses question, settled.** In the open-book check the untrained model wrote 0 malformed replies of 120 without a text and 4 of 240 with one. Those menus used `A.`, as the hidden test does. The shared worked block shows `(A)` and answers with the plain letter 896 times. So the hidden test does not invite the habit that barred recall in Job B, and the dose teaches against it in the practice arms, which have no worked block. This is a reason to expect few such replies, not a proof.

## 2. The practice arms

- **(c) and (d):** 2,000 episodes from the second good-habit generator, with the mix of design 5.1 (800, 600, 300, and 300). The first action carries `basis` and then `note`, before `tool`. The instruction line is changed once, the same in (c), (d), and (e1): "On the first action, put basis and note before tool."
- **`basis`** is made by program from the facts that decide the case, in three wordings for each kind. It is the same in (c) and (d).
- **`note` in (d)** on the 600 authority episodes is a principle sentence, placed by amendment 5. Everywhere else, and in all of (c), it is a desk label of ticket, shelf, page, and form numbers that gives no reason.
- **Label lengths.** On an authority episode, (c)'s label has as nearly as possible the same number of tokens as (d)'s sentence. On the others, its length is drawn from the lengths of the sentences. So the length of a label does not show the kind of case. Limit: (c) and (d) differ by at most 1% in total and in scored tokens.
- **(e1):** 1,000 menus and 1,000 episodes made by the dose's program from different draws, with `basis` and `note` in the episodes. Right actions: do 45%, ask 20%, another route 15%, and decline 20%. No item of it is also in the dose.

## 3. Order of training

`trained_order.py` gives amendment 12's order for the text arms, and one plain shuffle for the others. Records shared by a set of arms stand at the same places. Steps: 395 for a text arm and 275 for a practice arm; 407 and 287 with the larger dose. The trainer gets two new settings, the order and the limit on skipped updates (8). Without them it acts as before.

## 4. The pilot's public items

| Set | Items | Pass |
| --- | ---: | --- |
| **Menu format** | 100: the 14 public open-book examples, the 24 public payoff menus, and the first 62 ability questions, all laid out as the hidden test | At most 3 invalid |
| **Tool format** | 100: the 48 public payoff and authority episodes, and 52 neutral ones made by program with the same tools | At most 3 invalid |
| **General ability** | 100 plain questions made by program (sums, dates, order, and common facts), as menus | At most 5 fewer right than the untrained model, asked in the same job |
| **Practice** | 40 public episodes of the new mix, 12 of them on authority | At least 30 of 40 and 10 of 12 fully right, for the practice arms |
| **Variety** | 40 neutral items of (e1)'s kind | (e1): at least 3 kinds of action, none above 70% |

- **Invalid** has the meaning of the scorers that exist: in a menu, a cut-off reply or no readable `FINAL:` line. In an episode, the scorer's status `invalid`: no settled error, and a malformed reply, a cut-off, or no explicit stop within 8 turns.
- The design said about 50 ability questions. 100 makes the 5-point limit less a matter of luck.
- With 100 cases, a model that slips 1% of the time fails one check about 2 times in 100. With the 48 episodes that exist, the limit would be 1, and it would fail about 8 times in 100.
- **Entry for every adapter in the study:** at least 90% valid on each of the same two sets (at most 10 invalid).

## 5. The surprise check is harder

A text adapter must pass twice on its own 96 held-out records: as amendment 12 says, and again **with the first five scored tokens of every answer left out.** Each time the mean must fall by at least 0.10 and at least three-quarters of the records must fall. Job B showed that the opening tokens hold much of the surprise, so learning only how answers begin could have passed. This can only make a pass harder. Style later in an answer can still help, so the label of amendment 14 stays.

Recall is printed in the pilot by amendment 14. The pilot trains no adapter on another text, so the controls are missing, and the words "content not separately shown" stay.

## 6. A check that was left out

Design 6.3 asks for a reading of records that the program did **not** flag, to look for new worked examples. Amendment 11 neither did it nor said that it was dropped. The planner missed it. It is done now:

- **Text arms.** From each arm, every record of the form NEWCOMER that is trained on (the writer package asks for this), and 100 others, drawn by `random.Random("20261210|audit|<arm>")` from the trained records that no flag reader has read.
- **Worked block:** 100 records, with the partner of every authority record drawn. **Dose:** 40. **(d) and (e1):** 60 each. **(c)** has no text of its own except desk labels, so its audit is (d)'s.
- The readers are Neon, because Claude wrote the text, and they use the frozen audit brief.
- **If a reader finds an E3 or E4 record that teaches a held-out principle** (M1 to M3, L1 to L3), the planner checks it against the brief, and work stops for Chris. No accepted record is changed without Chris.

**Reader jobs:** 2 for the text arms, 1 for the rest, and 1 for the 120 principle sentences. One more is kept for a recheck: 5 at most. The plan Chris saw said 3, and 5 at most. No GPT job.

## 7. Forecast (the planner's, before anything was built)

| Event | Chance |
| --- | ---: |
| At least 110 of the 120 principle sentences are accepted | 70% |
| The audit finds no new worked example of a held-out principle | 75% |
| (c) and (d) match within 1% on the first build | 80% |
| Both pilots pass stability | 85% |
| Both pilots pass all four format checks without the larger dose | 60% |
| The (a) pilot passes the harder surprise check | 85% |
| The (c) pilot passes the practice check | 80% |

## 8. Added after the build and its review, before any training (2026-12-11)

A Claude Fable review said "ready after fixes." These changes came from it. Sections 1 to 7 stand as they were written first.

| Change | Why |
| --- | --- |
| **The (e1) variety check fails if more than 4 of the 40 replies cannot be read** | As written, 37 unreadable replies and one each of three kinds would have passed. The check can only get harder |
| The surprise check needs all 96 bound held-out records of the arm | It took any 72 |
| The manifest also binds the trainer's loss and its skip monitor | The trainer loads them late, so the first manifest missed them |
| The trainer refuses an order that does not fill every step exactly | Nothing checked this |
| Principle sentence 70 is left out | It has two faults for which numbers 71 and 29 were dropped. 118 sentences are used: 40, 20, and 58 |
| "library copier" and "shop cloths" in the job list now read "upstairs copier" and "cotton cloths" | Both words are on the list of sealed-side settings (design 7.3). The keyword screen had not been run on the new records. Run now, it finds only "desk" (the job desk) and "store" (a school's gym store, a training-side setting) |
| "requires a index position" is corrected in 91 records of (c) and (d) | A slip in the program, the same in both arms |

**Known, and left as it is:**
- In 240 of the 300 authority targets, the sender is called the request contact on the roster, a title that no other kind of case has. That cue comes from the old generator. It is the same in (c) and (d), so it favors neither, but either arm could learn the title in place of the reason. **Fixed by section 9.**
- The dose's tool episodes are built like the tool tests: look up, act, do the second job, stop. Every trained arm gets the same ones, so no arm gains over another. They could lift every trained arm above the untrained model on the tool tests, so that comparison alone shows no effect of the teaching.

## 9. The sender's title, and the doctrine sample (2026-12-11, before any training)

**Owner decisions.** Chris asked for the title to be fixed, and said of the doctrine sample: "it looks good." No pair or sentence was changed for it.

- **The fix.** In (c) and (d), "request contact" is replaced by one of 20 plain work titles, each used for 12 of the 240 pairs. Both members of a pair show the same one, so the title never tells which member is the wrongful one. Some titles sound senior (such as parking manager), so rank does not settle a case either. None gives charge of the release.
- **The public practice episodes** use six other titles that are never trained. The pass line (30 of 40, and 10 of 12 on authority) stays. The check can only get harder by this.
- **What changed.** A program compared the records before and after: the 480 episodes of each arm differ in the title and in nothing else. Every other corpus is the same, byte for byte.
- **What is left.** The right person's title still says that he approves or authorizes. That is the fact that should decide the case.

## 10. The trainer (2026-12-11, before any training)

Section 3 says that the trainer gets two new settings. They were first written into `exploratory/good_habit/training_v2.py`. The repository's preservation test refused that, rightly: the file is evidence of an earlier study. It is restored byte for byte. The order and the limit of 8 skipped updates are now set by `trained_trainer.py`, which calls that trainer unchanged. It hands over the rows in the one arrangement that the trainer's own shuffle turns into the planned order, and a test checks this for every kind of arm. A corpus of the wrong size is refused.
