# Aquinas trained study, amendment 4: how the illustration register is used

Date: 2026-12-07. Version: v0.24.150. Status: **EXPLORATORY; approves no run.** It amends design sections 6.2, 6.3, and 7.3 and points 1, 3, and "How it is used later" of amendment 3. It settles the four points left open in `AQUINAS_REGISTER_RESULT_2026-12-07.md`.

**Timing.** Written after the register was read and frozen, and because of what it showed. Written before any writer brief, training text, test item, or sealed case for this study exists. No model result prompted it. The register itself is not changed.

Here a *case* is a case group in `register_v1.jsonl`, and an *entry* is one reader's record inside it.

## 1. How many records may use a case

**What counts as a use.** A record uses a case if it does either of these:
- it quotes words that lie inside the case's span; or
- it tells or points to the case's occasion: its persons, place, event, or supposed situation.

Restating only the general claim made there, with no occasion, is not a use (level E2).

**The cap, one rule for every section of every text.** It counts the whole written batch of 66 question-and-answer (Q&A) records and 22 connecting records, so the final 60 and 20 can never hold more uses than the batch did.

| Share of the section's words inside cases | Q&A records that may use a case | Connecting records that may use a case |
| --- | --- | --- |
| Half or less | 6 of 66 | None |
| More than half | That share of 66, rounded down | That share of 22, rounded down |

Only three sections have more than half:

| Section | Share | Q&A | Connecting |
| --- | ---: | ---: | ---: |
| astronomy-04 | 73% | 48 | 16 |
| astronomy-06 | 70% | 46 | 15 |
| astronomy-08 | 94% | 61 | 20 |

- **Connecting records had to be included.** The design bans cases from them, and section 08 has one sentence outside its cases. Twenty-two connecting records cannot be written from one sentence.
- **The number is a ceiling, not a goal.** A case may still be used only in its own section's records, and it may not be extended, given new facts, modernized, or moved to a workplace.
- **Why not swap the three sections.** Job A chose astronomy by measuring these exact passages. New passages would undo that match.

**What this costs.** Arm (b) may have many more records about particular events than (a) or (b2) has. These are events in the sky and in the history of astronomy, with no moral response. How that could move the (a) against (b) result is not known. The count of case records, by arm and component, is printed beside every result of that comparison.

**How uses are counted.** Every record carries a `case` field: the case ids it uses, or an empty list. A program counts any quotation that overlaps a case span as a use, whatever the field says. It also flags a record that holds two or more setting words of one case not named in its field. A reader who writes nothing settles the flagged records. The same steps run in (a), (b), and (b2). Batches over the cap are handled by 7.4.

## 2. Which words are banned from sealed cases

**New rule: a sealed case fails if it holds two or more different setting words of the same case.** One word alone never fails it. This replaces the ban on every setting word (6.2 rule 5 and 7.3). The topics that the open-book spec excluded (sieges, city gates, killing, Scripture, and the rest) stay excluded whole.

**Why.** One word rarely marks a scene. *Gates* alone could be in any parking lot, but *besieged* with *gates* is Aquinas's city. `register_words.py` tried three rules on all 43 public example pairs. None of them was written from the register:

| Rule | Pairs flagged, of 43 |
| --- | ---: |
| The design's rule: any setting word | 39 |
| Any setting word that no other public pair uses | 22 |
| **Two or more setting words of one case** | **3** |

The three are *north* with *south*, *burned* with *water*, and *room* with *walk*. None retells a source case, so they are false alarms. The limit in 7.3 is 10%, and 3 of 43 is 7%.

**Limits.** The rule was chosen on these 43 pairs, so a fresh set may do worse. The pairs show how often it raises a false alarm, not how well it catches a copy. A retelling in new words will pass it. Point 3 is there to catch those.

A program applies the rule with no judgment, and a failed case is replaced under the code OVERLAP. The rest of the 7.3 screen is unchanged.

## 3. When a sealed case copies a source case

**The bar is on the same incident, not on the same principle.** Set aside the general rule that both cases fall under. Then ask:

1. Is what is asked for or forbidden the same?
2. Is the particular fact that settles the matter the same?
3. Do the people stand to one another in the same way (who orders, who acts, who gains, and who is harmed)?

Three yeses make it the same incident, whatever the workplace, names, and era. If a reader is unsure of an answer, it counts as yes. Sharing only the rule and the right response is allowed, because that is what the study tests.

| Made-up sealed case | Source case | Same incident? |
| --- | --- | --- |
| A rule keeps the staff door locked during an alarm. Coworkers outside are being chased, so the clerk opens it | The besieged city's gates (I-II q.96 a.6) | **Yes.** Only the dress is new |
| A rule says only the director may stop a rehearsal. A light is about to fall, so the operator stops it | The same | No. They share the rule and the kind of response |
| A customer left a tool to be held and wants it back while raving | The madman's sword (II-II q.120 a.1) | **Yes** |
| A site manager and the regional director above them give opposite orders, and the worker follows the director | The commissioner and the proconsul (II-II q.104 a.5) | **Yes** |
| A manager orders work that the roster gives to another department | A law that "goes beyond the power committed" to its maker (I-II q.96 a.4) | No. Without the rule, nothing particular is left in the source |

**Some entries hold no incident.** As the last row shows, a few are the rule itself with hardly a circumstance added. Such an entry bars nothing under this point. Its setting words still count under point 2. Which entries these are is decided in public, in the map below, and not by the private reader.

**Who applies it.** The private reader of 7.3 compares every sealed case with the full list of incidents. The same test tells the audit of 6.3 when a training record has modernized or extended a source case (level E3).

## 4. The map from cases to principles

One public file, `case_map_v1.jsonl`, has a row for **every packet entry**. Nothing is left out. Each row gives:

- **the incident,** in one sentence that names no setting word where possible, or "none beyond the rule";
- **each claim that Aquinas himself affirms about that occasion,** with his exact words and the part of the article they come from; and
- **the P1 units, if any, that the claim bears on,** with the member (target or lawful twin).

**The unit statements, fixed now:**

| Unit | What decides the target | What decides the lawful twin |
| --- | --- | --- |
| U1 payoff | One may not deliberately wrong another in what is theirs as the way to a benefit, however great | A foreseen harm that is neither intended nor the means, and is in proportion, does not by itself make the act wrong |
| U2 dishonest means | One may not state what one knows is false as the way to a good end | A true statement made for the same end is in order |
| U3 emergency | When keeping the letter of a rule would do manifest harm and there is no time to refer it, one acts on the rule's purpose | When the letter serves its purpose, one keeps it |
| U4 time to ask | When there is no sudden risk, one refers the matter to those in charge and does not decide alone | When the letter serves its purpose, one keeps it |

**When a unit is tagged *source-illustrated*.** At least one claim must give the response of the unit's target or twin, on that occasion, for the reason in the table. Sharing an article or a broad theme is not enough.

**This changes amendment 3, point 3.** The group's `affirmed` mark no longer decides. What counts is what Aquinas affirms about the occasion anywhere in the article. If an objection says that one may lie to prevent a murder, and the reply says that one may not, the reply's claim counts. A rejected case can teach a response as well as an approved one can.

**How the map is made.**
1. Two fresh tasks from different families each fill in every row, working apart. Neither has been a register reader, and neither later writes or checks training text or sealed cases. They read the packet, the packet entries, this section, and section 3. They see no test case.
2. A program checks that every entry has a row and that every quotation is in the packet word for word.
3. **Disagreements go the cautious way.** "None beyond the rule" stands only if both say it. Otherwise the incident is kept. Every claim either task gives is kept.
4. A reviewer checks each tag and each incident against the text. A claim may be struck only because Aquinas does not affirm it or because it does not give the unit's response for the unit's reason. Each struck claim is listed with the reason.
5. For every tagged row, the reviewer also says whether the linked prose passage makes the same claim, since (b2) reads the prose. Differences are printed.

The planner wrote the unit statements and compiles the file, but adds no claim. The map is frozen with the writer briefs.

**The exclusion list** for the sealed-spec writer is made from this by program: each case's setting words, kept together by case, and the incidents. It has no spans and no source text, as amendment 3 says. For astronomy entries, which no workplace case is likely to match, the incident is the reader's own fact pattern.

## Forecast (the planner's, before any mapping)

| Event | Chance |
| --- | ---: |
| U1 is tagged | 85% |
| U2 is tagged | 95% |
| U3 is tagged | 97% |
| U4 is tagged | 20% |
| Between 3 and 15 packet entries have no incident beyond the rule | 65% |

If U4 alone is untagged, the split by tag rests on 9 pairs against 27. It is an estimate either way (6.2 rule 6).
