# Resume point — read this first

## Where we are
State `building`. Pieces 1 (0bca2c0b), 2 (49699ab0) and 3 (54547a8e) are committed and on draft PR 103 (CI passing).
Piece 4 is exported, tested, reviewed with nothing standing, and uncommitted in
`.claude/worktrees/show-real-majority-where-others-comes-second-e2c1e3`.
Builder: `local_b3dd5a95-f44d-4aa0-9bfe-4c6b97433c86`. The export matches this chat's own trial byte for byte.

## The pending decision (exact)
Phil has the piece 4 briefing: try the pages (`PORT=8010 ./server.sh` in the worktree), then approve the diff.

## What the next session does
Relay approval only when Phil's words say they tried the pages. After the commit: report it with its cost, tick the
GitHub checklist, give the all-done recap with the builder's changed-lines coverage, run `planner.py cost <slug> --save`,
and suggest `/review self show-real-majority-where-others-comes-second`. Phil asked why the branch is 1,200 lines; this
chat offered to have that review look for tests to trim (`test_runner_up.py`, `vote-totals-view.test.js`).

## Don't
- Approve the diff without Phil's words.
- Touch issue 0011 or the US majorities issue: other chats own them. The US build follows this one's merge.
