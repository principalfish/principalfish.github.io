# Resume point — read this first

## Where we are
Piece 1 is written, checked and reviewed, uncommitted, and paused for Phil's review in the builder's worktree (`.claude/worktrees/holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c`, branch `claude/holyrood-forecast-poll-repairs-uncertainty-and-dir-f2b36c`, HEAD `8a68ea3a`). State `building`.
State checks: `git status --short` there shows four modified files and the new `data/importers/polls/wikitable.py`.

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
Approve piece 1 for commit and push, and either fix or accept the two low findings still open in `findings.md` (the builder recommends fixing both).

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
