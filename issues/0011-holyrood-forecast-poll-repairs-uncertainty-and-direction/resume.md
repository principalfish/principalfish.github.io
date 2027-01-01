# Resume point — read this first

## Where we are
Pieces 1 to 11 are committed and pushed (last `eb7c3965`), and master with the 1987 maps is merged in (`bfc3f360`). Live step L1 (with L1b) is done; draft PR 98 is open. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) has a clean worktree and keeps the review copy of the site, on the merged code. State `building`.

## How it got here — decisions already answered, in order
1. 2026-12-28 — What the site shows → forecast with ranges, and a poll tracker
2. 2026-12-28 — Repair stored polls first → no; fix the importer, import this cycle's polls
3. 2026-12-28 — Others → left out of list seats
4. 2026-12-28 — Seat rule → "try" what issue 92 merged; done, see `analysis/trial-of-issue-92.md`
5. 2026-12-28 — Window → longer than 60 days, a config setting; polls before the last election never count; map shading yes; match Westminster wherever possible
6. 2026-12-28 — Seat rule → Westminster's; repair the stored 2021 to 2026 polls, to test on 2026
7. 2026-12-28 — Issue and plan → approved as drafted
8. 2026-12-28 — Start piece 1 → "Start piece 1"
9. 2026-12-28 — Piece 1's two small findings → "Fix both, then commit"
10. 2026-12-28 — Start piece 2, with its four recommendations → "Start piece 2"
11. 2026-12-28 — Piece 2's two findings, with the stricter removal rule → "Fix both, then commit"
9. 2026-12-28 — Piece 1's diff → "Fix both, then commit" (no second approval unless the re-check finds something new)
10. 2026-12-28 — Piece 2 and its four choices → "Start piece 2" (recommendations accepted; in `decisions.md`)
- 2026-12-28 — Piece 2's diff → "Fix both, then commit" (stricter removal guard and the missing test; no second approval unless the re-check finds something new)
- 2026-12-29 — Live step L1 → "Run the repair" (this step only; not L2, a model run, an export or piece 3)
- 2026-12-30 — Start piece 11, ranges by ballot → "ok go ahead" (this piece only; no live steps)
- 2026-12-30 — Piece 11 after the manual review → "Pages fine, commit" (one long comment line re-wrapped first)
- 2026-12-30 — PR 99 is merged (`95fc4eef`) → "elections are now merged, so merge in master next"
- 2026-12-30 — Choropleth legend beside the region key, and starting piece 12 → "loks good approve continue" (this piece only; no live steps)

## The pending decision (exact)
Piece 15 is committed and pushed as 7375c8f1. Phil to say whether to start piece 16 (credits) with these recommended answers:
1. Lines under the maps: 2011, 2016, 2021 "Sources: Wikipedia, ONS (edited)."; 2021 on the 2026 boundaries keeps Hanretty's sentence and adds "Map: Boundaries Scotland (edited)."; 2026 "Sources: Scottish Parliament, returning officers, Boundaries Scotland (edited)."; each with the "Full credits" link.
2. The forecast gets a line too, "Sources: polls listed on Wikipedia, Boundaries Scotland (edited).", though Westminster's has none.
3. A Holyrood section on the existing credits page, title and intro widened; it has the full 2026 sources (candidate names and one list figure from Wikipedia), links Wikipedia's two polling pages, says the polls are the pollsters' own, and has the Scottish Parliament's licence sentence.
4. Attribution years: 2021 for the older map, 2025 for the 2026 map. The 2026 credit claims only the boundaries, as the coastline's origin is unrecorded.
Build note: L8 uses a new notes-only mode in the importer, so no votes are rewritten.

## Next
Piece 15 (correct the 2026 results), then 16 (credits, on PR 99's credits page). PR 99 is merged and in this branch.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

At piece 14's (go live) manual review, remind Phil to check Hanretty's credit under the map (asked for on 2026-12-29). It first reaches the live page with the L4 export; piece 10's review copy shows it too.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
