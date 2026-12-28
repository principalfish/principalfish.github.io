# Decisions: Show UK general elections back to 1987 on the map

## Settled
- Elections covered: 1992, 1997, 2001 and 2005. 1987 is left out for now (Phil: "ok lets leave out 1987 for now to save adding a new major party"); this replaces issue 95's five (2026-12-28)
- Find the boundary shape files first; Phil decides whether to go on before any design or detailed plan (2026-12-28)
- Go on and plan all five elections, with the sources found (Phil: "Plan all five", after the verdict table with its terms and quality caveats) (2026-12-28)
- Map files about the size of the stored ones: 172 KB and 210 KB today, so aim for 170 to 210 KB each (Phil: "we want to be in the same ballpark in terms of file sizes for each") (2026-12-28)
- Results: Phil downloads the Harvard dataset file; it is spot-checked against Parliament's pages (2026-12-28)
- Changes since last time: party totals compare with the election before; no seat shows a change or gain unless the whole map is the same, so only 2001 against 1997 (Phil chose "Party totals only") (2026-12-28)
- Small parties: any party that won a seat gets its own name and colour, plus the Referendum Party; the rest stay "Others" (2026-12-28)

## Found
- Shapes exist and can be downloaded for all five elections; seat counts match 650, 651 (after a small build step), 659 and 646. Detail: `analysis/boundary-sources.md` (2026-12-28)
- Trial 1983 and 1997 maps fit that size with every seat kept (2026-12-28)
- Crawley and Horsham changed on 1 April 1987, so the 1983 shapes are right for the June 1987 election (2026-12-28)
- The results repository named in issue 95 no longer exists. Detail: `analysis/results-sources.md` (2026-12-28)

## Open
- Is 1992 still wanted now it is the only election on the 1983 shapes? It is the costliest map: unofficial shapes for England and Wales, sea to trim, three seats to rebuild.
- Should 2010 gain party-total changes against 2005, now that 2005 will be there? Today it shows none.
- Waiting on the results file from Phil.

## Assumed
- The four elections ship together in one PR.
- Today's twelve regions are used for all four elections.
- The sources' terms and the 1983 reconstruction are accepted: Phil chose to go on after seeing both.
- Other interim changes between 1983 and 1992 are too small to show.
