# Resume point: read this first

## Where we are
Pieces 1 to 5 of 7 committed and pushed (e06a0636, 42f2a4ef, 17bdc977, c4b72f99, 49deec6f).
Piece 6 (the 1992 map) is built, checked and reviewed, uncommitted. The live database holds
maps 26 and 27 and the 1997, 2001 and 2005 elections, so until the PR merges, don't run a full
export, a Westminster results export or a by-election save from a checkout without this branch.

## The pending decision (exact)
Phil looks at the 1992 map page and approves piece 6, or asks for changes. Waiting for that,
relayed by the planner.

## Next step
On approval: commit piece 6 and push. Then the piece 7 look-ahead; don't start it unasked.

## Before the merge
Phil reads the Open Parliament Licence and the Open Government Licence (both pages refuse
scripts), and settles the four "To check:" notes on `electionmaps/credits.html`.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
