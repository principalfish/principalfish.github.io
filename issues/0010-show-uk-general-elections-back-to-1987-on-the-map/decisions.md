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
- Start piece 3 (Phil: "Start piece 3"), with the choices put to Phil beside it (2026-12-29):
  - Party colours: Referendum Party #E5007D, Respect #8B1E3F, Health Concern #00A3A3, UK Unionists #1F3A93, Ulster Popular Unionists #B565A7, UKIP #70147A (its stored colour). Suggestions, to be judged on screen in piece 5.
  - Credit line, cut down because Phil asked for "one line max": "Sources: UK Parliament, ONS, parlconst.org (edited). Full credits", where "Full credits" links to a small credits page with every source, licence and change. Piece 3 stores the text, piece 4 adds the link, piece 5 writes the page.
  - CC BY 4.0 section 3(a)(2) allows credit through a link where reasonable. The Open Government Licence page refused the script (403), so Phil should read it and the Open Parliament Licence before piece 5 publishes.
- Piece 3 approved (Phil: "Approve it"), with the three recommendations put beside it (2026-12-29): polling dates stay in the database and off the site; piece 5 moves the EU referendum in the election list (its place is changed by the next line); piece 5 starts by fixing the election importer's `--dry-run`, which can still create missing parties.
- The EU referendum goes in date order, between 2015 and 2017 (Phil: "actually i think EU referendum should appear chronologically - between 2015 and 2017 elections"). Replaces putting it last (2026-12-29)
- Start piece 4 (Phil: "Start piece 4"), with the "Full credits" address kept as one setting for the Westminster pages, `parliamentFeatures.westminster.creditsUrl`, as recommended beside it (2026-12-29)
- Piece 4 approved, with two small fixes first (Phil: "Approve, fix both"): the party menus of a totals-only election leave out parties only the other election has, and the wrong comment at `data/tests/test_export_elections.py:443` is corrected (2026-12-29)
- Start piece 5 (Phil: "Start piece 5"), asked for the code and credits page only; the live steps and the export each still need a go-ahead. Settled with the three recommendations beside it (2026-12-29):
  - Export only past Westminster results and metadata, not a full export.
  - The credits page is a plain page with a short summary of the vote corrections by year and a link to the full table in the repo.
  - One PR stays, with 1992 in it. Between the live import and the merge, no full export, Westminster-results export or console by-election save from a checkout without this branch.
- Piece 5's live steps approved (Phil: "Yes, run all five", to "Fix the three small points, then run all five live steps?"): fix the points and check them first, then the backup, parties, maps, results and the export in `live-steps-piece-5.md`, once, stopping at the first surprise (2026-12-29)
- Piece 5 approved after Phil's manual review (Phil: "Looked, approve it"): commit as is, with the two older display faults fixed separately after the merge, as recommended beside it (2026-12-29)
- Credit the 2010, 2015, 2017, 2019 and 2024 elections too, in piece 7 (Phil: "can we also make the pre-existing maps have this crediting - 2010 through 2024 were done through os boundary map and wikipedia") (2026-12-29)
- Start piece 6 (Phil: "Start piece 6"), with the choices listed beside it (2026-12-29):
  - Six downloads to a folder outside the repo: five parlconst 1983 layers and the Scottish commission's shapefile.
  - England and Wales are trimmed to the ONS 2001 outline used for 1997, with the same Severn cut. Northern Ireland is trimmed to the 1997 outline if it carries sea.
  - The builder sets the gap tolerance from what the build gives and states it at review.
  - Go ahead under the Scottish commission's terms, with their exact credit on the credits page in piece 7.
- Piece 6 approved after Phil looked at pictures of the 1992 map (Phil: "Looked, approve it"): commit as is, with the Milford Haven inlet closed on the 1992 map, as recommended beside it (2026-12-29)
- Credits for the existing Westminster entries, in piece 7 (Phil's answers, 2026-12-29):
  - The line is "Sources: Wikipedia, Ordnance Survey (edited)." plus the "Full credits" link ("Yes, use that").
  - The 2019 election on changed boundaries, the current parliament and the EU referendum get it too ("Yes, all three"), with their figures credited to Wikipedia ("Wikipedia for both").
  - Northern Ireland shapes on the 2010 and 2024 maps: "cant remember tbh - i think i may have drawn them manually. no need to mention i think". So the credits page credits Ordnance Survey for England, Scotland and Wales, and leaves Northern Ireland's source out.
- Start piece 7 (Phil: "Start piece 7"): the code, tests and credits page only; each live step still needs its own go-ahead. Settled with it: 1992's credit line is "Sources: UK Parliament, ONS, parlconst.org, Scottish Boundary Commission (edited).", with the commission's exact credit on the credits page (2026-12-29)
- The EU referendum's figures are credited to Chris Hanretty, not Wikipedia (Phil: "Credit Hanretty"), because the site's own referendum box already thanks him for the data. Its line is "Sources: Chris Hanretty, Ordnance Survey (edited).", and the credits page names him and links to his paper (2026-12-29)
- Piece 7's live steps approved (Phil: "Yes, run all five"): backup, 1992 map, 1992 results, credit lines and export, in the order in `live-steps-piece-7.md`, once, stopping at the first surprise (2026-12-29)
- Piece 7 approved after Phil's manual review (Phil: "Looked, approve it"): commit as is. The seven "To check" notes stay on the credits page for now and are settled as their own round before PR 99 is ready (2026-12-29)
- Credits page notes settled (Phil's answers, 2026-12-29), put in as a round of their own after piece 7's commit:
  - The 2010 and 2024 maps' Ordnance Survey data is "Boundary-Line": Open Government Licence, "Contains OS data © Crown copyright and database right 2026".
  - What was edited: "Leave out the detail", so the page just says the figures and shapes are edited.
  - By-election results: "Yes, Wikipedia".
  - "Yes, use all four": 2026 as the year in the ONS maps' OS credit; parlconst.org's own credit as it stands; "Contains Parliamentary information licensed under the Open Parliament Licence v3.0."; a link to Wikipedia's article on each general election from 2010 to 2024.
  - The Open Government Licence link opens the right page (Phil: "Yes, right page"), so all seven notes are settled.
- The credits page's new wording approved (Phil: "Approve the wording"): commit and push it as its own commit (2026-12-29)
- Fix the vote share legend covering the credit line (Phil, with a screenshot: "vote share appears over credit on EU ref"), with the review 01 fixes. The legend sits at the bottom of the whole map panel, credit line included; moving it into the map area, as the "Shade by certainty" box already is, fixes it on both map pages (2026-12-29)
- Remove the ⓘ button on the EU referendum, its box and its code (Phil: "get rid of this i and any associated code - as we now have credits"), with the review 01 fixes. The credits page already carries both of the box's links and Hanretty's credit (2026-12-29)
- Review round approved (Phil: "Looked, approve it"): findings 1 to 6, the legend and the ⓘ button go in as one commit (2026-12-30)
- Final PR description approved, and PR 99 marked ready (Phil: "Yes, and mark ready") (2026-12-30)
- Cut the credits page down to the credits (Phil: "the credits page has way too much information. lets just credit who needs crediting"). Replaces the seat counts, shape changes, corrections table and doubtful figures agreed for pieces 5 and 7; the corrections and doubts stay in `convert_historic_results.py` (2026-12-30)
- The credits page is set out by map, sources with links only (Phil: "just sources for each map with links is enough. we dont need metholody on there"), plus the short wordings the licences require (2026-12-30)
- Shorter credits page approved, with "(Great Britain)" after Boundary-Line in both places (Phil: "Yes, add it"), and the matching PR description lines (2026-12-30)

## Found
- Shapes exist and can be downloaded for all five elections; seat counts match 650, 651 (after a small build step), 659 and 646. Detail: `analysis/boundary-sources.md` (2026-12-28)
- Trial 1983 and 1997 maps fit that size with every seat kept (2026-12-28)
- Crawley and Horsham changed on 1 April 1987, so the 1983 shapes are right for the June 1987 election (2026-12-28)
- The results repository named in issue 95 no longer exists. Detail: `analysis/results-sources.md` (2026-12-28)
- Piece 7's live steps ran once, about 19:56 on 2026-12-29, and the planner checked them read-only: map 28 (12 regions, 651 seats), election 107288 (2,749 votes) and six credit lines added, everything else identical to the backup. The backup is the 18:06 archive, which matches the database from just before the import. Exported 1992 votes and winners match the inputs: Con 336, Lab 271, LD 20.

## Open
- After the merge, as separate work (recommended to Phil beside the piece 5 approval):
  - The page works out a seat's majority from its rows, so a combined "Others" row can count as the runner-up. Counted by the planner: wrong in 12 new seats (3 in 1992, 1 in 1997, 3 in 2001, 5 in 2005) and in 22 already on the site (17 in 2024, 3 in 2019, 2 in 2010). The true majority is in the inputs but not in the exported files.
  - A party with no votes in the shown election gets no row in the changes, so 2010 leaves out Health Concern -1 and Respect -1.

## Assumed
- The four elections ship together in one PR.
- Today's twelve regions are used for all four elections.
- The sources' terms and the 1983 reconstruction are accepted: Phil chose to go on after seeing both.
- Other interim changes between 1983 and 1992 are too small to show.
- Independents and the Speaker stay "Other", as on today's maps. So the newly named parties are the Referendum Party, Respect, Kidderminster Health Concern, the UK Unionists and the Ulster Popular Unionists; to be confirmed from the results file.
- 1992 itself shows no changes, as nothing earlier will be on the site.
