# Resume point — read this first

## Where we are
The plan and GitHub issue 100's text are approved (Phil, 2027-01-01: "Approve both"). State `planned`. No branch, no builder.
State checks: `python3 ~/.claude/lib/planner.py meta 0012` shows `planned`; `git branch -a --list "*show-real-majority*"` prints nothing (the branch in the meta is only the default name).

## The pending decision (exact)
None. The build waits for PR 98 to merge: `gh pr view 98 --json state,mergedAt`.

## What the next session does
1. Once PR 98 is merged, make sure local `master` is up to date with `origin/master` (the builder branch is cut from it; it also needs PR 102, a87d51cf, which fixes five date-dependent US Senate tests). Then re-read the files named in `plan.md` Notes on `master` and correct the plan if anything moved.
2. Brief Phil on piece 1 and ask whether to start the builder.

## Don't
- Start the builder, or export into the repo (piece 4), without Phil's go-ahead at the time.
- Touch issue 0011 or the US majorities issue: other chats own them.
