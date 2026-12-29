# Resume point: read this first

## Where we are
Pieces 1 to 6 of 7 committed and pushed (e06a0636, 42f2a4ef, 17bdc977, c4b72f99, 49deec6f,
082cf173). The live database holds maps 26 and 27 and the 1997, 2001 and 2005 elections, so
until the PR merges, don't run a full export, a Westminster results export or a by-election
save from a checkout without this branch.

## The pending decision (exact)
Phil's answers to the seven "To check" notes on the credits page (suggested answers under Open in `decisions.md`). Piece 7 itself is approved ("Looked, approve it", 2026-12-29); the builder has been told to commit and push it.

## Next step
When the builder reports the commit: ingest, confirm on origin, tick issue 95, save the cost, give the recap. Relay the answers on the notes as their own round, then suggest `/review self`.

## Before the merge
Phil reads the Open Parliament Licence and the Open Government Licence (both pages refuse
scripts), and settles the seven "To check:" notes on `electionmaps/credits.html`.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
