# Resume point — read this first

## Where we are
Planning done. The plan is approved and on GitHub issue 97. The builder (session `local_4cd828c7-e1ee-42a2-aa18-dc95772dfad8`) is on piece 1.
State checks: `python3 ~/.claude/lib/planner.py meta 0011` shows `planned`, GitHub issue 97.

## How it got here — decisions already answered, in order
1. 2026-12-28 — What the site shows → forecast with ranges, and a poll tracker
2. 2026-12-28 — Repair stored polls first → no; fix the importer, import this cycle's polls
3. 2026-12-28 — Others → left out of list seats
4. 2026-12-28 — Seat rule → "try" what issue 92 merged; done, see `analysis/trial-of-issue-92.md`
5. 2026-12-28 — Window → longer than 60 days, a config setting; polls before the last election never count; map shading yes; match Westminster wherever possible
6. 2026-12-28 — Seat rule → Westminster's; repair the stored 2021 to 2026 polls, to test on 2026
7. 2026-12-28 — Issue and plan → approved as drafted
8. 2026-12-28 — Start piece 1 → "Start piece 1"

## The pending decision (exact)
None. Next step is the first unticked checkpoint in `plan.md`; the builder will ask for a review of piece 1's diff.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
