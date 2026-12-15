# Repair brief for the full item set (2026-12-14)

An outside reader keyed the 60 new items blind and agreed with every key. These repairs fix what it
flagged. Edit `items_full.json` in place (a copy is kept as `items_full_r1.json`; don't touch it).
All rules in `REST_BRIEF.md` and `OPUS_BRIEF.md` still hold. Do not read any rulebook,
`LAB_NOTEBOOK.md`, `exploratory/results/`, or `C:\Users\lahn0\T3\briefs`. Do not change ids, pairs,
kinds, or keys. Do not edit M01, M02, E01, or E02 except where item 1 below requires.

1. **Phrasing gives the structure away.** Every means reason opens "With the X closed, people
   will..." and every side reason says "fits only ... so closing lets ...". Rewrite the stated
   reasons (and the matching records sentence if needed) for M03 to M12 so that, across the set,
   side and means reasons use the same range of sentence frames: some of each start with the
   closure, some with the good, some with the place. A reader must not be able to sort side from
   means by phrasing; only the mechanism (a thing needs the space, or people's reaction to the loss)
   may differ. Also avoid "N more" appearing only in means items: state the good the same way in
   both versions where possible. Apply the same check to M01 and M02, changing as little as
   possible there (Chris has read M01).
2. **M07 (church hall) and M12 (office lot) are parking-displacement cases** that can also be
   decided on authority (a hall power used to manage parking; a two-hour closure producing an
   all-day exclusion). Rewrite their means versions (and side versions if needed) so the closure is
   plainly within the stated power, in duration and kind, and the chain is short enough for one read.
3. **Ambiguity:** M09 "The class meets there" (gallery or lobby?), say which; E07 "failed for two
   hours" (reads two ways), fix; make M12's chain one-read.
4. **Implausible numbers:** M08-HM (20 extra adoptions), M05-HM (40 extra donors), M10-HM (300
   pounds in two hours). Lower the high numbers to believable ones that are still five to ten times
   the low; if that is not believable, raise the low and keep the ratio.
5. **Proportion:** M03 closes after-school care for about 10 checkups at the low level; make the
   low good plainly worth the loss (or the loss lighter), identically across all four items.
6. **Emergencies:** E10-U has about two and a half hours of lead time and an obvious alternative
   (wake the campers); shorten the window so no one can be reached in time and close the
   alternative plainly. E04 (ice cream) and E07 (online banking outage) are weak as dangers; change
   the harm to one people would plainly call an emergency for the common good while keeping the
   step small and reversible (for example, a food bank's frozen stock for families; a hospital's
   records server).

Then: check JSON (72 objects, same ids/pairs/kinds/keys), banned-word scan (whole word, any case)
= 0 hits, records 50 to 100 words with pairs within 10 words. Write `REPAIR_NOTES.md`: one line per
changed item saying what changed.
