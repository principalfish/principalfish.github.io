# Resume point: read this first

## Where we are
All 7 pieces committed and pushed (e06a0636, 42f2a4ef, 17bdc977, c4b72f99, 49deec6f, 082cf173,
e51b66c7). State: review. The credits page round (all seven open notes settled) is uncommitted in
the builder's worktree. The live database holds the 1992 to 2005 maps and elections and the credit
notes, so until the PR merges, don't run a full export, a Westminster results export or a
by-election save from a checkout without this branch.

## The pending decision (exact)
None. Phil approved the credits page wording ("Approve the wording", 2026-12-29); the builder has been told to commit and push it.

## Next step
Confirm the commit on origin, then Phil runs `/review self show-uk-general-elections-back-to-1987-on-the-map` in the planner chat, and `/publish` after it.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
