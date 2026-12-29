# Resume point: read this first

## Where we are
Pieces 1 to 6 of 7 committed and pushed (e06a0636, 42f2a4ef, 17bdc977, c4b72f99, 49deec6f,
082cf173). The live database holds maps 26 and 27 and the 1997, 2001 and 2005 elections, so
until the PR merges, don't run a full export, a Westminster results export or a by-election
save from a checkout without this branch.

## The pending decision (exact)
Phil opens the Open Government Licence link and says whether it is the right page. The other six "To check" notes are settled (`decisions.md`), and the builder has the answers.

## Next step
Confirm piece 7's commit on origin, tick issue 95, save the cost. Then the credits round: check, brief Phil, relay the approval. Then the recap, and suggest `/review self`.

## Before the merge
Phil reads the Open Parliament Licence and the Open Government Licence (both pages refuse
scripts), and settles the seven "To check:" notes on `electionmaps/credits.html`.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
