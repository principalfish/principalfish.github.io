# Decisions: Show UK general elections back to 1987 on the map

## Settled
- Elections covered: 1987, 1992, 1997, 2001 and 2005; from GitHub issue 95 (2026-12-28)
- Find the boundary shape files first; Phil decides whether to go on before any design or detailed plan (2026-12-28)
- Go on and plan all five elections, with the sources found (Phil: "Plan all five", after the verdict table with its terms and quality caveats) (2026-12-28)
- Map files about the size of the stored ones: 172 KB and 210 KB today, so aim for 170 to 210 KB each (Phil: "we want to be in the same ballpark in terms of file sizes for each") (2026-12-28)

## Found
- Shapes exist and can be downloaded for all five elections; seat counts match 650, 651 (after a small build step), 659 and 646. Detail: `analysis/boundary-sources.md` (2026-12-28)
- Trial 1983 and 1997 maps fit that size with every seat kept (2026-12-28)
- Crawley and Horsham changed on 1 April 1987, so the 1983 shapes are right for the June 1987 election (2026-12-28)
- The results repository named in issue 95 no longer exists. Detail: `analysis/results-sources.md` (2026-12-28)

## Open
- Where the results come from: Phil downloads the Harvard file, or a script reads Parliament's pages.
- "Change since last time" when the boundaries changed (1992, 1997, 2005), given the site compares only on the same boundaries today.
- The SDP-Liberal Alliance in 1987: its own party, or shown as Liberal Democrats. The key `alliance` is already the Northern Ireland party.
- Which small parties get their own name and colour; today most are "Others".

## Assumed
- The five elections ship together in one PR.
- Today's twelve regions are used for all five elections.
- The sources' terms and the 1983 reconstruction are accepted: Phil chose to go on after seeing both.
- Other interim changes between 1983 and 1992 are too small to show.
