# Resume point — read this first

## Where we are
Piece 1 is committed and pushed (`5c4de288`); draft PR 98 is open. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) is waiting, clean worktree, branch `claude/holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c`. State `building`.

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
9. 2026-12-28 — Piece 1's diff → "Fix both, then commit" (no second approval unless the re-check finds something new)

## The pending decision (exact)
Start piece 2? Four choices were put to Phil with it, each with a recommendation:
1. Match a stored poll to the page by pollster, dates and ballot.
2. Keep a stored sample size the page does not show.
3. Update a poll that trips a warning, and show the warning.
4. Removal refuses if the page gives no polls, and lists polls before removing any.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
