# Decisions: Show UK general elections back to 1987 on the map

## Settled
- Elections covered: 1992, 1997, 2001 and 2005. 1987 is left out for now (Phil: "ok lets leave out 1987 for now to save adding a new major party"); this replaces issue 95's five (2026-12-28)
- Find the boundary shape files first; Phil decides whether to go on before any design or detailed plan (2026-12-28)
- Go on and plan all five elections, with the sources found (Phil: "Plan all five", after the verdict table with its terms and quality caveats) (2026-12-28)
- Map files about the size of the stored ones: 172 KB and 210 KB today, so aim for 170 to 210 KB each (Phil: "we want to be in the same ballpark in terms of file sizes for each") (2026-12-28)
- Results: read from Parliament's results pages (Phil: "Read Parliament's pages"), checked against Electoral Calculus. Replaces the Harvard download, down until 4 January 2027 (2026-12-28)
- Changes since last time: party totals compare with the election before; no seat shows a change or gain unless the whole map is the same, so only 2001 against 1997 (Phil chose "Party totals only") (2026-12-28)
- Small parties: any party that won a seat gets its own name and colour, plus the Referendum Party; the rest stay "Others" (2026-12-28). Widened 2026-12-29: UKIP, Green and Alliance are named too, as the 2010 file names them and 2010 is compared with 2005 (Phil: "Name all three")
- Keep 1992 and build it last; 1997, 2001 and 2005 don't wait for it (2026-12-28)
- 2010 also shows party-total changes, against 2005; no single-seat changes (2026-12-28)
- Start the builder on piece 1 (Phil: "Start piece 1") (2026-12-28)
- Filters on a totals-only comparison: a region filter compares that region, any other filter hides the change columns. Put to Phil with "I'll go with them unless you object"; no objection was raised when starting piece 1 (2026-12-28)
- Phil reviews pieces 1, 5, 6 and 7 by hand; put to him on the same terms (2026-12-28)
- Piece 1 map look (Phil: "Make all four"): move Orkney and Shetland beside Aberdeenshire; cut out Lough Neagh and Strangford Lough; cut off Bristol North West's Severn spike; add the three missing tests. The 1992 map follows the same rules (2026-12-28)
- Piece 1 approved after a second look at the maps (Phil: "Looked, approve it"). Fair Isle and North Rona stay off the 1997 and 2005 maps, as recommended to Phil with the approval; the 1992 map does the same (2026-12-29)
- Start piece 2, reading about 2,615 of Parliament's pages at no more than one a second, kept in `/home/philiph/election-pages` (Phil: "Start piece 2") (2026-12-29)
- Correct the errors in Parliament's vote figures with a written-out table: 29 seats with a wrong main-party figure, 2 candidates under the wrong party, 3 small-party figures, using Wikipedia's figures. About 13 seats that differ only in the combined small-party vote stay as Parliament has them. No winner changes (Phil: "Correct them") (2026-12-29)
- Also correct five 1997 Referendum Party and UKIP figures: Birmingham Yardley, Keighley, Leeds West, Stockton South and St Ives. They were among the 13 or so to be left alone; about 8 now are (Phil: "Correct these too") (2026-12-29)
- Vote corrections, second round (Phil: "Yes to all of that"): add the 52 settled ones, many with the BBC's figures; leave the 30 probable 1992 ones as Parliament has them and list them in Notes; keep the two doubtful 2001 ones (Portsmouth South, Stoke-on-Trent Central). That makes 91 corrections. Full list in `analysis/vote-corrections.md` (2026-12-29)
- Piece 2 approved, with the missing test for four added candidates' names written first, then commit and push (Phil: "Approve, fix the gap") (2026-12-29)

## Found
- Shapes exist and can be downloaded for all five elections; seat counts match 650, 651 (after a small build step), 659 and 646. Detail: `analysis/boundary-sources.md` (2026-12-28)
- Trial 1983 and 1997 maps fit that size with every seat kept (2026-12-28)
- Crawley and Horsham changed on 1 April 1987, so the 1983 shapes are right for the June 1987 election (2026-12-28)
- The results repository named in issue 95 no longer exists. Detail: `analysis/results-sources.md` (2026-12-28)

## Open
- Piece 3, put to Phil 2026-12-29, colours: Referendum #E5007D, Respect #8B1E3F, Health Concern #00A3A3, UK Unionist #1F3A93, Ulster Popular Unionist #B565A7 (the first suggestion, #7A9CC6, is too close to the Ulster Unionist #48A5EE), UKIP #70147A as already stored.
- Credit line: Phil wants it shorter ("ideally one line max"). Put to Phil 2026-12-29: "Sources: UK Parliament, ONS, parlconst.org (edited). Full credits", where "Full credits" links to a small credits page holding every source, licence and change (vote corrections, simplified shapes, Orkney and Shetland moved). Piece 3 stores the text; piece 4 adds the link; piece 5 writes the page. CC BY 4.0 section 3(a)(2) allows credit through a link where reasonable; the Open Government Licence page refused the script (403), so that and the Open Parliament Licence are for Phil to read before piece 5. The Scottish commission's terms matter only for 1992.

## Assumed
- The four elections ship together in one PR.
- Today's twelve regions are used for all four elections.
- The sources' terms and the 1983 reconstruction are accepted: Phil chose to go on after seeing both.
- Other interim changes between 1983 and 1992 are too small to show.
- Independents and the Speaker stay "Other", as on today's maps. So the newly named parties are the Referendum Party, Respect, Kidderminster Health Concern, the UK Unionists and the Ulster Popular Unionists; to be confirmed from the results file.
- 1992 itself shows no changes, as nothing earlier will be on the site.
