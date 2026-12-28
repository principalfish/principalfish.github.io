# Resume point — read this first

## Where we are
Piece 1 of 10 is committed and pushed (`5c4de288`, branch `claude/holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c`). Piece 2 is not started: Phil has not been briefed on it. Live step L1 (after piece 2) needs its own go-ahead. State `building`.
State checks: `git log -1 --format=%h` in the builder's worktree prints `5c4de288`; `git status --short` is empty.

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
Go-ahead to start piece 2 (refresh stored polls from the page). Next step: the first unticked checkpoint in `plan.md`.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
