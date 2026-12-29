# Resume point: read this first

## Where we are
All 7 pieces and the credits page round committed and pushed (e06a0636, 42f2a4ef, 17bdc977,
c4b72f99, 49deec6f, 082cf173, e51b66c7, f1eaa82e). State: review. The builder's tree is clean. The
live database holds the 1992 to 2005 maps and elections and the credit notes, so until the PR
merges, don't run a full export, a Westminster results export or a by-election save from a checkout
without this branch.

## The pending decision (exact)
Phil approves the review round as one commit: findings 1 to 6 (7 skipped), the legend moved inside the map, and the referendum's ⓘ button removed. Uncommitted in the builder's worktree, 25 files, re-checked clean, full checks pass. No browser has shown the legend since the fix, so Phil was asked to look.

## Next step
Relay the approval, quoted, to the builder ("commit and push"). Then update the review file, its index line, the cost and issue 95, and suggest `/publish`.

## Before the merge
Phil reads the licence pages a script can't open, if still wanted.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
