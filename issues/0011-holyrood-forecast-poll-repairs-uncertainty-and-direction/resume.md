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
Start piece 6 (test on past elections) as recommended? Briefed to Phil 2026-12-29. A yes accepts:
- each past run uses the model's own poll rule as of the day before polling: polls begun after the election before, a year's window, 30-day half-life, the final-weeks speed-up;
- the 2016 and 2021 campaign polls are read once from Wikipedia into committed files in `data/inputs/holyrood/`, with no database writes;
- the report only scores today's settings; any tuning is Phil's call after reading it.
Phil reads the report before anything is stored or shown (manual review). Clearly worse than the trial (18 of 387 seats wrong, ranges held 14 of 16): stop and take it to Phil.

To pass on with the go-ahead, from the saved pages of 2026-12-28 (rough counts):
- 2016 page: 22 polls a ballot in 2016 and 24 in 2015, one row a ballot without a sample size (may be the result itself); separate tables by year, whose dates lack the year; the constituency tables have no Greens column.
- 2021 page: about 90 rows a ballot, 4 without a sample size (results among them); column order differs between the ballots.
- Past runs: 2011 to 2016 (elections 4503/100004 to 100001/4515), 2016 to 2021 (100001/4515 to 100002/4516), 2021 on 2026 boundaries to 2026 (100003/4517 to 100015/101288).
- `polling_day` in the settings is 2031, so each past run needs its own polling day for the speed-up.

For piece 7: the summary's config hash doesn't cover the two sampling settings.

At the end of the branch: regenerate Westminster's `uncertainty_validation_report.json`, with its own go-ahead.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
