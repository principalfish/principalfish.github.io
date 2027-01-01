# Resume point — read this first

## Where we are
Builder in worktree `.claude/worktrees/show-real-majority-where-others-comes-second-e2c1e3`, branch `claude/show-real-majority-where-others-comes-second-e2c1e3`.
Pieces 1 to 3 are committed and pushed (54547a8e). Piece 4 is exported, tested, checked and reviewed, and **not committed**: 8 result files, 2 edited tests and the new `data/tests/runner_up_seats.py`.

## The pending decision (exact)
Phil does piece 4's manual review and approves the diff, or asks for changes.

## What the next session does
On Phil's approval quoted by the planner chat: commit piece 4 (stage the untracked test module by name), push, tick checkpoint 4, run the changed-lines coverage against origin/master, set state `review`, report.

## Don't
- Commit before that approval.
- Run the export again, or write to the database.
- Touch issue 0011 or issue 0013.
