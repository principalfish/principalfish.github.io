# Resume point — read this first

## Where we are
Pieces 1 to 6 are committed and pushed (last `cf647af8`), and live step L1 is done; draft PR 98 is open. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) is waiting with a clean worktree. State `building`.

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
Is piece 7 approved? Uncommitted in the builder's worktree. The planner checked it on 2026-12-29: the regions, map labels and Hanretty's votes are right, the 2026 scores reproduce (17 of 387 from polls) and 753 Holyrood tests pass. Offered with the approval: fix one incomplete sentence in `database.md` (recommended), and show Hanretty's credit under the map through `elections.source_note` (recommended; today it is only in the docs).

L1b, once committed and approved separately, from `data/` in the builder's worktree: a fresh backup (issue 0010 wrote elections at 15:29 on 2026-12-29, so the L1 backup must not be restored whole); `import_holyrood_seats.py --refresh --dry-run`, then without `--dry-run` (six moves); `import_holyrood_elections.py --only-remapped --refresh --dry-run`, then without (elections 100003 and 4517). Not while issue 0010 is importing; tell its planner chat first.

## Next: piece 7, the wrong regions
Phil, 2026-12-29: "Add the piece". It is piece 7 in `plan.md`, with live step L1b; the old 7 to 10 are now 8 to 11. Not started: brief Phil, and tell the issue 0010 planner chat before L1b.

`data/inputs/holyrood/constituency_regions.json`, and so the database and the published maps and results, put six constituencies in the wrong region. Checked by the planner 2026-12-29 against Wikipedia's 2026 list, and by vote totals: in 2026, constituency votes are 1.45 times list votes in Central Scotland and Lothians West and 0.69 in South Scotland, and 0.99 to 1.00 in the five unaffected regions.
- 2026 boundaries (map 12): East Kilbride; Hamilton, Larkhall and Stonehouse; Midlothian South, Tweeddale and Lauderdale all belong in South Scotland; Midlothian North in Edinburgh and Lothians East. All four are stored in Central Scotland and Lothians West.
- Boundaries to 2021 (map 11): Midlothian South, Tweeddale and Lauderdale belongs in South Scotland (stored in Lothian); Paisley in West Scotland (stored in South Scotland).
- Effect: no backtest score moves, no central seat on the stored polls, a few ranges by one. Regional tables and region views are wrong today, on the live site too.

For piece 8: the summary's config hash doesn't cover the two sampling settings.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
