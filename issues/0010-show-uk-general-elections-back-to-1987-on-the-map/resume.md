# Resume point: read this first

## Where we are
Pieces 1 to 6 of 7 committed and pushed (e06a0636, 42f2a4ef, 17bdc977, c4b72f99, 49deec6f,
082cf173). The live database holds maps 26 and 27 and the 1997, 2001 and 2005 elections, so
until the PR merges, don't run a full export, a Westminster results export or a by-election
save from a checkout without this branch.

## The pending decision (exact)
Piece 7's code, docs and credits page are built, checked and reviewed, uncommitted. Waiting for
Phil's go-ahead for the live steps in `live-steps-piece-7.md`, relayed by the planner.

## Next step
Run the approved live steps and the export, then add the tests that need the exported files (1992
seats and page, 1997 against 1992, credit lines in the committed manifest), review those, and send
the review request with the manual test steps.

## Before the merge
Phil reads the Open Parliament Licence and the Open Government Licence (both pages refuse
scripts), and settles the seven "To check:" notes on `electionmaps/credits.html`.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
