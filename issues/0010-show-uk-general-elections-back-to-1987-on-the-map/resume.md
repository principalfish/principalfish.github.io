# Resume point: read this first

PR #99 is open and marked ready, but not to be merged yet: the shorter credits page is made and uncommitted in the builder's worktree, on top of 7569385c. Re-checked, full checks pass.

## The pending decision (exact)
Phil approves the credits page (sources by map, plus licence lines), and says whether "(Great Britain)" goes after "Ordnance Survey Boundary-Line" for 2010 to today and the referendum (recommended). The approval also covers three changed lines in `pr.md`, not on GitHub yet.

## Next step
Relay the approval, quoted, to the builder (add "(Great Britain)" if chosen; commit and push). Then put `pr.md` on PR 99, set the state back to `ready`, and add the round to issue 95's plan. Merging is Phil's.

Until it merges: no full export, Westminster results export or console by-election save from a checkout without this branch. PR 98 also changes `map-modes.json`; whichever merges second merges `master` first and exports again.

After the merge: offer the fix for the two older display faults (Open in `decisions.md`) as separate work, and `planner.py cleanup` for this issue.
