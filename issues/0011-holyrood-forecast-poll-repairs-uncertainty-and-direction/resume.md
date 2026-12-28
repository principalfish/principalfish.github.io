# Resume point — read this first

## Where we are
Planning done. The plan is approved and on GitHub issue 97. No builder, no branch.
State checks: `python3 ~/.claude/lib/planner.py meta 0011` shows `planned`, GitHub issue 97.

## How it got here — decisions already answered, in order
1. 2026-12-28 — What the site shows → forecast with ranges, and a poll tracker
2. 2026-12-28 — Repair stored polls first → no; fix the importer, import this cycle's polls
3. 2026-12-28 — Others → left out of list seats
4. 2026-12-28 — Seat rule → "try" what issue 92 merged; done, see `analysis/trial-of-issue-92.md`
5. 2026-12-28 — Window → longer than 60 days, a config setting; polls before the last election never count; map shading yes; match Westminster wherever possible
6. 2026-12-28 — Seat rule → Westminster's; repair the stored 2021 to 2026 polls, to test on 2026
7. 2026-12-28 — Issue and plan → approved as drafted

## The pending decision (exact)
Start the builder on piece 1? No open decisions for that piece.

## What the next session does
1. On Phil's go-ahead, start the builder as the planner skill's "Starting the builder" says.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
