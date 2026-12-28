# Resume point — read this first

## Where we are
Planning discussion, `issue.md` and `plan.md` drafted, not approved; not on GitHub; no branch.
State checks: `python3 ~/.claude/lib/planner.py meta 0011` shows `investigating`, GitHub issue 97.

## How it got here — decisions already answered, in order
1. 2026-12-28 — What the site shows → forecast with ranges, and a poll tracker
2. 2026-12-28 — Repair stored polls first → no; fix the importer, import this cycle's polls
3. 2026-12-28 — Others → left out of list seats
4. 2026-12-28 — Seat rule → "try" what issue 92 merged; done, see `analysis/trial-of-issue-92.md`
5. 2026-12-28 — Window → longer than 60 days, a config setting; polls before the last election never count; map shading yes; match Westminster wherever possible
6. 2026-12-28 — Seat rule → Westminster's; repair the stored 2021 to 2026 polls, to test on 2026

## The pending decision (exact)
1. Does Phil approve `issue.md` and `plan.md`?
2. Tracker's Votes chart: a Constituency / List switch (recommended) or constituency only?
3. Which `Manual review:` pauses to keep: pieces 6, 8, 9, 10?

## What the next session does
1. Apply changes, save, put `issue.md` with its `## Plan` checklist on GitHub issue 97, set state `planned`.
2. Offer to start the builder; start it only on Phil's go-ahead.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
