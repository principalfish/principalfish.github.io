# Resume point: read this first

## Where we are
All 7 pieces, the credits page round and the review 01 round committed and pushed (e06a0636,
42f2a4ef, 17bdc977, c4b72f99, 49deec6f, 082cf173, e51b66c7, f1eaa82e, 7569385c). State: review.
Nothing left to build. The live database holds the 1992 to 2005 maps and elections and the credit
notes, so until the PR merges, don't run a full export, a Westminster results export or a
by-election save from a checkout without this branch.

## The pending decision (exact)
Phil approves the final description of PR 99 (`pr.md`), and says whether to mark it ready or keep it a draft.

## Next step
On approval: `gh pr edit 99` with `pr.md`, `gh pr ready 99` only if Phil says so, state `ready`, status line of issue 95. Phil merges.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
