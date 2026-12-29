# Resume point — read this first

## Where we are
Pieces 1 and 2 are committed and pushed (`5c4de288`, `fe953def`); draft PR 98 is open. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) is waiting with a clean worktree, branch `claude/holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c`. State `building`.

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

## In progress: live step L1
Relayed to the builder 2026-12-29 07:50; nothing had the database open. When it reports, check the result read-only, tick L1 in `plan.md`, update issue 97, then brief piece 3. The facts it was approved on, checked 2026-12-28:
- Today's Wikipedia page still gives 144 updated and 1 removed a ballot (669, 798).
- The undo was rehearsed into a scratch folder from the 20:53 archive: 23 seconds, polls identical to the live database.
- The commands, all from the builder's worktree: back up with `scripts/backup_db.py` and copy the archive to `~/dbs/elections-before-l1/`; preview both ballots with `--refresh --remove-unlisted --dry-run`; the same without `--dry-run`; preview again. Undo: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 … scripts/backup_db.py restore`, which puts back the whole database.

Piece 3 does not depend on L1. Its briefing follows; the builder has no decisions for Phil and plans to make Holyrood's settings file required.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
