# Resume point — read this first

## Where we are
Pieces 1 to 5 are committed and pushed, and live step L1 is done (`5c4de288`, `fe953def`, `2350a451`, `f8868766`, `2f4e01c1`); draft PR 98 is open. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) is waiting with a clean worktree, branch `claude/holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c`. State `building`.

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
Has Phil read the report, and is piece 6 approved? Uncommitted in the builder's worktree; the report is `data/docs/holyrood-backtest.md` there. The planner read it, reran the backtest (same report, 19 seconds) and ran 346 tests, all passed. From polls: 18 of 387 seats wrong, 15 of 16 ranges held (trial 18 and 14). A yes includes fixing three low findings first: `models.md` says "nothing is fitted to it", which reads as a blind test; two report sentences lack a test assertion. Manual review: relay approval only if Phil's words say they have read it.

## Then ask: the wrong regions
`data/inputs/holyrood/constituency_regions.json`, and so the database and the published maps and results, put six constituencies in the wrong region. Checked by the planner 2026-12-29 against Wikipedia's 2026 list, and by vote totals: in 2026, constituency votes are 1.45 times list votes in Central Scotland and Lothians West and 0.69 in South Scotland, and 0.99 to 1.00 in the five unaffected regions.
- 2026 boundaries (map 12): East Kilbride; Hamilton, Larkhall and Stonehouse; Midlothian South, Tweeddale and Lauderdale all belong in South Scotland; Midlothian North in Edinburgh and Lothians East. All four are stored in Central Scotland and Lothians West.
- Boundaries to 2021 (map 11): Midlothian South, Tweeddale and Lauderdale belongs in South Scotland (stored in Lothian); Paisley in West Scotland (stored in South Scotland).
- Effect: no backtest score moves, no central seat on the stored polls, a few ranges by one. Regional tables and region views are wrong today, on the live site too.
- Recommended: an extra piece before piece 7 (input file, a test against the known region sizes and vote totals, the topology and result files that carry the region), with its own live step to correct the database. The site changes at the L4 export.

For piece 7: the summary's config hash doesn't cover the two sampling settings.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
