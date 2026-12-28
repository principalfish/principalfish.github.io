# Resume point — read this first

## Where we are
Planning discussion, second round with Phil. No issue.md or plan.md yet; no branch.
State checks: `python3 ~/.claude/lib/planner.py meta 0011` shows `investigating`, GitHub issue 97.

## How it got here — decisions already answered, in order
1. 2026-12-28 — What the site shows → forecast with ranges, and a poll tracker
2. 2026-12-28 — Repair stored polls first → no; fix the importer, import this cycle's polls
3. 2026-12-28 — Others → left out of list seats
4. 2026-12-28 — Seat rule → "try" what issue 92 merged; done, see `analysis/trial-of-issue-92.md`
5. 2026-12-28 — Window → longer than 60 days, a config setting; polls before the last election never count; map shading yes; match Westminster wherever possible

## The pending decision (exact)
Use issue 92's seat rule for Holyrood, now that it has been explained? Recommended: yes.
Then: 30-day half-life, and the tracker from 26 June 2026. Both recommended.

## What the next session does
1. Record the answers in `decisions.md`, clear the rest of Open, then draft `issue.md`.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
