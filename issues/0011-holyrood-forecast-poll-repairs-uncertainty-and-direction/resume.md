# Resume point — read this first

## Where we are
Pieces 1 to 9 are committed and pushed (last `3be52399`), and live step L1 (with L1b) is done; draft PR 98 is open. Piece 10 is coded, checked and reviewed in the builder's worktree (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`), uncommitted, and paused for Phil's browser review. State `building`.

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

## The pending decision (exact)
Piece 10: Phil looks at the review copy of the site (builder scratchpad, `review-site/start.sh`, port 8765), then says whether it may be committed, and whether the tracker's "seats each party wins on the map" note is reworded for Holyrood first. Phil's older console copy was still running on port 5066; the builder removes it once it is stopped.

The planner checked piece 10 on 2026-12-29: code read, 1,739 page tests and 288 data tests pass, the copy's files match the branch, live database untouched. Phil was told that approving includes rewording the note. The credit for Chris Hanretty also shows in this copy, on the 2021 result on the 2026 boundaries, and Phil was asked to look at it there.

## Next
On Phil's words that they looked: relay them, then check the commit. Before piece 11: PR 99 merged by Phil, then master merged into this branch.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

At piece 11's manual review, remind Phil to check Hanretty's credit under the map (asked for on 2026-12-29). It first reaches the live page with the L4 export; piece 10's review copy shows it too.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
