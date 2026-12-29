# Resume point — read this first

## Where we are
Pieces 1 to 8 are committed and pushed (last `58ae43c0`), and live step L1 is done; draft PR 98 is open. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) is waiting with a clean worktree. State `building`.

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
Has Phil looked at the Holyrood console pages, and may piece 9 be committed, with its three low re-check findings fixed first (two tests, one line of wording)? Asked on 2026-12-29. Uncommitted in the builder's worktree. Manual review: relay an approval only when Phil's words say they opened the pages.

Start the review copy (sealed, own database, port 5066, Ctrl+C stops it; in /tmp, so a reboot removes it and the builder rebuilds it):
`bash /tmp/claude-1000/-home-philiph-workspace-principalfish-github-io--claude-worktrees-holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c/5490dcb2-318a-4c03-932d-be03d7cc140f/scratchpad/review-console/start.sh`

The planner checked on 2026-12-29: the guard refuses the live database; all 19 pages opened load; Edinburgh Central's list rounds are right by hand; 754 tests pass; the live database and simulation files did not change.

## Next: piece 10, the site
Choices to brief: the tracker's default parties (builder recommends SNP, Conservative, Labour, Green, Reform and Lib Dem on, Alba and Others off); how Phil reviews it in a browser (a scratch copy of the site with a scratch Holyrood export on a spare port); whether issue 0010 should be merged first, because both branches change `map-modes-shell.json`, `map-modes.json`, `map-modes.md`, `dom.js`, `state.js` and the bundles.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

At piece 11's manual review, remind Phil to check Hanretty's credit under the map (asked for on 2026-12-29). It first reaches the page with the L4 export.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
