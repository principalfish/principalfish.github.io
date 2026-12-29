# Resume point — read this first

## Where we are
Piece 2 of 7 in progress (Phil: "Start piece 2", 2026-12-29). Piece 1 is committed and
pushed (e06a0636). The fetcher is written; the full fetch into /home/philiph/election-pages
is running in the builder's session; the converter is being written. Nothing of piece 2 is
committed.

## The pending decision (exact)
1. Also name UKIP, Green and Alliance in the 1992 to 2005 files (recommended), although
   none won a seat? Without it, 2010's party-total changes against 2005 are wrong.

## Next step
Piece 2 (first unticked checkpoint). The fetch resumes where it stopped if rerun:
`cd data && ./election_data/bin/python importers/results/westminster/fetch_historic_results.py`.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Run two fetches at once, or work around the site refusing or slowing.
