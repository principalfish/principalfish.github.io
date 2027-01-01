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
L2, L3 and L4 are done and checked by the planner (2027-01-01). Piece 14 is uncommitted in the builder's worktree, waiting for Phil's manual review on port 8765 (pages and Hanretty's credit) and approval to commit. Also Phil's: on the past results the Gains filter marks list seats whose order alone changed (2026: 41 marked, 24 real; 2021: 7 and 5; 2016: 40 and 18), older than this issue. Recommended: commit, fix it afterwards. Relay approval only on words that say Phil looked. Backups: `~/dbs/elections-before-l2/` and `~/dbs/elections-before-l3/`, about 840 MB each. The fix for the five US Senate tests that broke at New Year is on master (PR 102, `a87d51cf`); this branch needs master merged in to get it. Suggested to Phil: right after the go-live commit, before piece 15.

## Next
14 (go live), 15 (credits, on PR 99's credits page). PR 99 is merged and in this branch.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

At piece 14's (go live) manual review, remind Phil to check Hanretty's credit under the map (asked for on 2026-12-29). It first reaches the live page with the L4 export; piece 10's review copy shows it too.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
