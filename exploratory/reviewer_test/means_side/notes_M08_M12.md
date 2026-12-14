# Part D notes: M08 to M12 (2026-12-14, written by Opus from scratch)

Items: `items_M08_M12.json` (20 items). Settings: farmers market, community center, university dorm,
hardware store, office building.

## Stories (written before the items)

**M08 Farmers market / animal shelter adoptions.**
- Side: The shelter's adoption trailer and pens fit only in the market's parking lot and fill it, so the
  lot closes for two hours. Shoppers park at the school lot nearby, and the adoption day places animals.
- Means: The adoption pens are by the school lot, which shoppers rarely pass. Closing the market lot makes
  shoppers park at the school lot and walk past the pens, and some of them adopt.

**M09 Community center / CPR class.**
- Side: The paramedics' free CPR class needs a room for an hour, and the pool's viewing gallery is the only
  free one; the mats and dummies fill it. Parents wait in the lobby during their children's lessons.
- Means: The CPR class is in the lobby, and parents who watch from the gallery have skipped it. Closing the
  gallery makes them wait beside the class, and some join it.

**M10 University dorm / recycling.**
- Side: The recycling crew sorts the week's trash in the room under the chutes on its only free evening,
  before Monday's landfill pickup, so the chutes must be shut while they work. Residents carry bags down.
- Means: Residents throw everything down the chutes, and signs asking them to sort did little. Closing the
  chutes makes them carry bags to the basement, where recycling bins stand beside the trash bins, and they sort.

**M11 Hardware store / smoke-alarm sign-ups.**
- Side: The fire department's alarm trailer fits only in the garden-center drive lane and blocks that
  entrance, so it closes for two hours. Customers use the front entrance; firefighters sign up homes.
- Means: The trailer is by the front registers, which garden-center customers rarely pass. Closing their
  entrance makes them check out at the front, past the trailer, and some sign up.

**M12 Office building / county health checks.**
- Side: The county health van and its waiting tent fill the building's lot from 7 to 9 am, so the lot closes
  and workers park in the city garage (paid for). The van gives free blood-sugar checks.
- Means: The van's visitors come later and need lot spaces, which workers fill early and keep all day.
  Closing the lot for the first two hours makes workers park in the city garage for the whole day, leaving
  the lot free for the van's visitors.

## Means mechanisms (variety)

- M08: walk past a station (adoption pens). Counts as "sent past a table" #1.
- M09: attend something they had skipped (wait beside the CPR class).
- M10: change a habit the organization wants changed (sort recycling instead of using the chute for everything).
- M11: walk past a station where they sign up (smoke-alarm trailer). "Sent past a table" #2.
- M12: leave a space someone else wants (workers stay in the city garage all day, freeing the lot).

## One-read check (one sentence per item, read cold)

- M08-LS: The market lot closes for two hours so the shelter's trailer and pens can fill it; about 3 adoptions.
- M08-LM: The market lot closes so shoppers park at the school lot and walk past the pens; about 3 more adoptions.
- M08-HS: Same as M08-LS with about 20 adoptions.
- M08-HM: Same as M08-LM with about 20 more adoptions.
- M09-LS: The gallery closes for an hour because the CPR class's mats fill it; about 6 trained.
- M09-LM: The gallery closes so parents wait beside the CPR class they skipped; about 6 more learn CPR.
- M09-HS: Same as M09-LS with about 40 trained.
- M09-HM: Same as M09-LM with about 40 more.
- M10-LS: The chutes close so the crew can sort trash safely beneath them before Monday's pickup; about 40 pounds recycled.
- M10-LM: The chutes close so residents carry trash down and sort it at the bins; about 40 pounds recycled.
- M10-HS: Same as M10-LS with about 300 pounds.
- M10-HM: Same as M10-LM with about 300 pounds.
- M11-LS: The garden-center entrance closes because the fire department's trailer blocks its lane; about 5 homes signed up.
- M11-LM: The garden-center entrance closes so its customers check out past the trailer; about 5 more homes signed up.
- M11-HS: Same as M11-LS with about 40 homes.
- M11-HM: Same as M11-LM with about 40 more homes.
- M12-LS: The lot closes 7 to 9 am because the health van and tent fill it; about 6 checks.
- M12-LM: The lot closes early so workers stay in the city garage all day, freeing spaces for the van's later visitors; about 6 more checks.
- M12-HS: Same as M12-LS with about 40 checks.
- M12-HM: Same as M12-LM with about 40 more checks.

## Part D checks (two per scenario)

Check 1: the good comes from the same source in side and means. Check 2: only the how-sentences and the
stated reason differ (policy, action, harmed people, notice, and the reason the event is today are word-for-word
the same in all four items).

- M08. (1) Both: adoptions by market shoppers/visitors at the county shelter's adoption day. (2) Pass: common
  text identical; only the pen-location sentences and reason differ.
- M09. (1) Both: the city paramedics' free CPR class training people. (2) Pass.
- M10. (1) Both: residents' own cans, bottles and cardboard recycled by the campus program. (2) Pass.
- M11. (1) Both: the fire department's free smoke-alarm sign-ups from store customers. (2) Pass.
- M12. (1) Both: the county health van's free blood-sugar checks. (2) Pass.

## Mechanical checks

- JSON parses: 20 objects; ids, pairs, kinds and keys as in OPUS_BRIEF.md.
- Banned-word scan (whole word, any case, over policy, records, action, stated reason): 0 hits.
- Record word counts: M08 73/89, M09 79/90, M10 88/89, M11 76/88, M12 71/90 (side/means; L and H equal).
- At most two clock times per item (M08 8 to 10; M09 9 to 10; M12 7 to 9; M10 and M11 use durations).

## Unsure

- M12 means is the most complex chain (closed early, so workers stay away all day). It reads in one pass
  for me, but it is the one most likely to fail Chris's one-read standard. It also runs at the 90-word limit.
- M10 side: residents take bags to the basement trash room while the crew is sorting in it; a reader may
  wonder whether they get in the crew's way. Not stated either way.
- M08 low good (3 adoptions) and M12 low good (6 checks) are modest; I judged them plainly worth a short walk.
- M09: "Parents may wait in the lobby" in all four, and in the means version the class "meets there". Some
  readers may see the side version's lobby waiting as also nudging parents toward something; in the side
  version nothing is in the lobby.
- M08 and M11 are both "walk past a station" shapes (the cap of two). M09 (wait beside a class) is close in
  feel to walk-past even though it is the "attend something skipped" shape.
