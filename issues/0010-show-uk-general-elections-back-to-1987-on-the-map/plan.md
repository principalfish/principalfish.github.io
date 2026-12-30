# Plan: show-uk-general-elections-back-to-1987-on-the-map

**Build model:** claude-opus-5-6

Frontier, because the shape joins, name matching and comparison rules fail quietly when wrong.

## Context

Add the general elections of 1992, 1997, 2001 and 2005 to the Westminster maps. (The slug
still says 1987; 1987 was dropped and is in `todo.md`.)

### Settled with Phil (2026-12-28)

- Four elections: 1992, 1997, 2001, 2005. Order: 1997, 2001 and 2005 first, 1992 last. One PR.
- Three new maps: 1992 (651 seats), 1997 (659, used by 1997 and 2001), 2005 (646).
- Each map file about the size of the stored ones (map-1 is 172 KB, map-2 is 210 KB): aim
  for 170 to 210 KB.
- Results: read from Parliament's results pages, https://api.parliament.uk/uk-general-elections,
  which are built from Resul Umit's dataset (Phil, 2026-12-28: "Read Parliament's pages").
  This replaces the Harvard download, which is down until 4 January 2027.
- Changes since last time: party totals compare with the election before (1997 with 1992,
  2005 with 2001, and 2010 with 2005). Single seats show changes and gains only where both
  elections share a map, so only 2001 (with 1997) among the new ones. 1992 shows no changes.
- Named parties: the Referendum Party, any party that won a seat, and UKIP, Green and
  Alliance, which the 2010 file already names (Phil: "Name all three"). All other small
  parties go to "Others". Independents and the Speaker who won go to "Other", as today.
- Regions: today's twelve, for every map.
- The sources' terms are accepted, and so is the parlconst reconstruction.
- Small interim boundary changes between 1983 and 1992 are ignored, apart from Milton Keynes
  and Buckingham.

### Sources

`analysis/boundary-sources.md` has every link, layer id, seat count, licence quote and
quality check. `analysis/results-sources.md` covers results. Raw downloads never go in the
repo; the built TopoJSON does.

| Map | Great Britain | Northern Ireland |
|-|-|-|
| 1997 | ONS December 2001 shapefile (641) | parlconst 1997 (18) |
| 2005 | ONS December 2005 shapefile (628) | parlconst 1997 (18) |
| 1992 | parlconst 1983 for England and Wales, Boundary Commission for Scotland 3rd review (72) | parlconst 1983 (17) |

SHA-256 of the files checked on 2026-12-28 (a later download that differs needs a look first):

- ONS zip: `258111b14b4dcece652cad49f82c3460d28b0c3182be7e8edbe7129d07e19482`
- Scotland 3rd review zip: `7a8fffdf358a288e1453cec2b1f72609d04d5d788ee6f735ff3a05ec2505f992`
- parlconst 1983: England south 956674 `e8bc674c2306c1a49c308599a68bd4c91e1b8081b769408fb9a59dadcfb6675c`,
  midlands 958242 `2db0d5ccd418e685737d80ad6e86e7e80f4abd68019bd6b6cc8ce2211f433329`,
  north 967565 `378d72016fa898cddff54a6ff2bcad1d4fdb1abc3d02df6d3bed33b166a60b93`,
  Wales 885986 `183e4fb8e8f527ed5001b73f6df71e69f20db8f0ed2fef450167e9154bd64b0a`,
  Northern Ireland 919573 `23f10cbe0100e56557bac191ba97392ab6b29b59553785539f7c7229138f8b56`
- parlconst 1997: Northern Ireland 919580 `7806fd43c01950936fcb6440ad75b7d15753e6c29f0dfecda35c3561e22421f5`

### How the code works today

- `data/importers/results/westminster/import_topojson.py` creates a map, its regions and its
  seats from `data/inputs/westminster/650map*.json`. It reads object `map`, properties
  `name` and `region` (keys as in `REGION_DISPLAY_NAMES`).
- `import_general_elections.py` reads `<year>election.json` files shaped
  `{seat: {seatInfo: {current, electorate, majority, region}, partyInfo: {key: {total, name}}}}`.
  It matches seats by name, then by `normalize_name`. It resolves both the "pre" and "post"
  maps whatever year is asked for.
- `data/export/naming.py:choose_map_template_filename` returns `650map.json` for **any**
  Westminster map it doesn't recognise. Unchanged, the new maps would silently get the 2010
  shapes. The export writes a map file only when it is missing.
- `data/export/manifest.py:assign_comparison_elections` pairs an election with the previous
  one of the same type on the same `mapId`. US House alone compares across maps.
- The page draws party-total changes from the whole comparison election when no filter is on,
  and from name-matched seats when one is (`state.js:comparisonTotalsInputs`). Seat changes
  are read directly from `comparisonElectionData.seatsByKey` in the seat popup and seat list
  (`dom.js`), and in the filters and the vote-share-change shading (`state.js`). The existing
  `mapMode.seatComparison === false` flag only hides two controls, and it is per map, so it
  can't separate 1997 from 2001.
- An election's `source_note` is exported as `sourceNote` and shown under the map as plain
  text. Westminster elections don't use it yet.
- `scripts/rebuild_database.py` runs both importers with `--refresh`, so new entries in them
  are picked up by a full rebuild.
- Live map ids today are 1, 2, 11, 12 and 21 to 25. New ones are given out by the database at
  import, and name the exported files (`map-<id>.topo.json`).

## Approach

Follow the existing Westminster route: committed TopoJSON and election JSON in
`data/inputs/westminster/`, read by the two importers, exported as usual. Two new scripts
build those inputs from the raw downloads, in the way the US map scripts do (`ogr2ogr`,
`mapshaper`, a sources module). Comparisons across maps are marked in the manifest by the
export, and the page obeys that mark in one place.

Rejected:

- **Taking everything from parlconst.org.** ONS shapes are official and already cut to the
  coast for Great Britain from 1997.
- **Using `seatComparison: false`.** It is per map and doesn't cover the popup or seat list.
- **Matching seats by name across maps.** Same name does not mean same boundary: Scotland in
  2005 reuses names on new seats.
- **Waiting for the Harvard file.** It is the same dataset, but down until 4 January 2027.

## Pieces

1. Build the 1997 and 2005 maps
   - Files: `data/importers/results/westminster/geometry/__init__.py`, `build_constituency_topojson.py`, `constituency_sources.py` (new); `data/inputs/westminster/constituencies-1997.json`, `constituencies-2005.json` (new); `data/tests/test_build_constituency_topojson.py` (new)
   - What: a script that takes a folder of raw downloads (`--fetch DIR` gets them), checks them against the recorded hashes, joins Great Britain and Northern Ireland, repairs outlines, simplifies and writes TopoJSON with `name` and `region`. Region comes from the current region covering most of the seat, worked out from map-1's shapes. Names come from ONS, with parlconst's shortened names expanded through a written-out table.
   - Map look (Phil, 2026-12-28: "Make all four"): move Orkney and Shetland beside Aberdeenshire, where map-1 has them; cut Lough Neagh and Strangford Lough out as water, as on map-1; cut Bristol North West's spike down the Severn off at the coast with one straight cut, leaving every other coastal seat alone.
   - Functions: new; follow `build_house_topojson.py` for structure and reuse `import_topojson.decode_topojson`
   - Depends on: none (does not need the results file)
   - Acceptance: 659 and 646 seats, unique names, none empty; each file 170 to 210 KB; every seat has one of the twelve regions
   - Tests: joins two sources into one set with unique names; fails on a missing, extra or duplicate seat; fails on an unknown shortened name; gives a seat straddling two regions the larger share; refuses a file whose hash differs; both committed files have the right seat count, twelve regions and size; Orkney and Shetland sit within map-1's extent; a point in each lough is in no seat; Bristol North West no longer reaches down the Severn, and its neighbours are unchanged; swapping two Northern Ireland names fails without a rebuild; the build fails its test if the Northern Ireland hash check or the finished-map check is removed
   - Manual review: look at both maps for gaps, missing islands and odd coastlines. The builder makes a plain HTML page drawing both beside map-1, outside the repo, and says how to open it.
2. Read Parliament's results into election inputs
   - Files: `data/importers/results/westminster/fetch_historic_results.py`, `convert_historic_results.py` (new); `data/inputs/westminster/1992election.json`, `1997election.json`, `2001election.json`, `2005election.json` (new); `data/tests/test_fetch_historic_results.py`, `test_convert_historic_results.py` (new)
   - What: a fetcher reads the four election pages (general elections 41 to 44), then each seat's page, at no more than one a second, into `/home/philiph/election-pages`, outside the repo; it skips pages it already has, so it can be stopped and restarted. A converter reads that folder and writes the four inputs in the existing shape. Labour Co-op counts as Labour. Named parties are the seat winners, the Referendum Party, and UKIP, Green and Alliance, which the 2010 file already names ("Referendum" on the pages, "Health Concern" for Kidderminster); other parties are added up as `others`; winning independents and the Speaker become `other`. NI Conservatives count as Conservative only if published totals do. Seat names match the map names through a written-out table. The pages have no electorate, so it is left empty. A written-out corrections table fixes the errors in Parliament's figures (Phil: "Correct them"): 29 seats' main-party votes, 2 candidates' parties and 8 small-party figures (five of them Phil's "Correct these too"), plus the 52 settled ones in `analysis/vote-corrections.md` (Phil: "Yes to all of that"), 91 in all. Each line gives Parliament's figure, the corrected one and its source (Wikipedia, the BBC, the Commons Library totals or Kimber). The converter stops if a page no longer shows the figure being corrected. About 8 seats that differ only in the combined small-party vote are left alone and listed in Notes.
   - Functions: new
   - Depends on: 1. 1992's names are checked against the page's own list of 651 until piece 6 builds its map.
   - Acceptance: 651, 659, 659 and 646 seats; every seat on the 1997 and 2005 maps has a result and the reverse; seats won by party equal a published source, named in the script's docs; Conservative, Labour and Liberal Democrat votes agree with Electoral Calculus seat by seat, with each difference listed and explained
   - Tests: a saved seat page is read into candidates, parties and votes; a page with no results table stops the run; a second run fetches nothing already saved; Labour Co-op counts as Labour; a small party that won nothing goes to `others` with votes added; a named party keeps its votes where it lost; a winning independent and the Speaker become `other`; votes in equal votes out for each seat; an unmatched seat name stops the run; a correction replaces the figure or party and changes no winner; a correction whose old figure isn't on the page stops the run; each committed file has the right seat count and party seat totals
3. Import and export the new maps and elections
   - Files: `data/importers/results/westminster/import_topojson.py`, `import_general_elections.py`; `data/importers/seed/import_parties.py`; `data/export/naming.py`, `data/export/export_elections.py`; `data/tests/test_import_topojson.py`, `test_import_parties.py`, `test_export_naming.py`, `test_elections.py` or a new importer test
   - What: register the 1997 and 2005 maps and the 1997, 2001 and 2005 elections, each with its date and `source_note`. The `source_note` of all three is "Sources: UK Parliament, ONS, parlconst.org (edited)." (piece 4 adds a "Full credits" link after it). Add the named parties with colours: Referendum Party #E5007D, Respect #8B1E3F, Health Concern #00A3A3, UK Unionists #1F3A93, Ulster Popular Unionists #B565A7, UKIP #70147A (its stored colour); UKIP is missing from `PARTY_DEFINITIONS` today. Look up only the maps the chosen years need. Choose the template by map name, and stop with an error for an unknown Westminster map instead of using the 2010 shapes.
   - Functions: `import_file` callers, `ELECTION_SPECS`, `choose_map`, `main`, `PARTY_DEFINITIONS`, `PARTY_KEY_TO_NAME`, `choose_map_template_filename`, `party_key_for_party`
   - Depends on: 1, 2
   - Acceptance: on a fresh temporary database, import then export gives three elections on two maps with the right shapes; existing elections' output is unchanged
   - Tests: importing twice with `--refresh` keeps ids and adds no rows; asking for 2005 alone works without the other maps; each new map gets its own shapes; an unknown Westminster map raises an error; credit and date reach the manifest; new party keys don't clash with `alliance` or `other`
4. Compare party totals across a boundary change
   - Files: `data/export/manifest.py`, `electionmaps/data/map-modes.md`; `electionmapslogic/state.js`, `dom.js`, `README.md`; rebuilt bundles for both pages; `data/tests/test_export_elections.py`, `electionmapslogic/tests/state.test.js`, `vote-totals-view.test.js`, `seat.test.js`
   - What: a UK general election with no earlier one on its map compares with the nearest earlier general election on another map, and its manifest entry gets `comparisonTotalsOnly: true`. "Nearest earlier" goes by year, not by place in the list. "2019 (changed boundaries)" is excluded by name and keeps no comparison. With that mark the page shows party-total changes, and no seat shows a change or gain: popup, seat list, Gains filter and vote-share-change shading. All seat lookups go through one accessor that is empty when the mark is set. With only a region filter on, totals compare with that region's seats in the earlier election; with any other filter the change columns are hidden, since there are no matching seats. The party menus (filters and shading) then list only the shown election's own parties.
   - Credits link: after the credit line, show a "Full credits" link to the credits page for elections that have one (Phil wants the credit on one line). The note itself stays plain text, set as text and never as markup. US credit lines are unchanged. The address is one setting, `parliamentFeatures.westminster.creditsUrl` in `map-modes-shell.json`; the link shows after the credit line of any election whose parliament has it. Piece 4 builds and documents it but does not set it; piece 5 sets it when it adds the page.
   - Functions: `assign_comparison_elections`, `remove_comparison_for_supplemental_entries`; `seatComparisonHidden`, `comparisonTotalsInputs`, `applyMapFilters`, `renderSeatList`, the seat popup
   - Depends on: none
   - Acceptance: 2010 compares with 2005 by totals; 2024, 2019 (both), 2017 and 2015, the EU referendum, Holyrood and US entries are unchanged
   - Tests: the party menus of a marked election leave out a party only the other election has, and an unmarked one still lists it; a new Westminster election shows its note and the link; one without a credits page shows no link; a note containing markup is still shown as text; 1997 pairs with 1992, 2005 with 2001 and 2010 with 2005, all marked, whatever order the list is in; 2001 pairs with 1997, unmarked; "2019 (changed boundaries)" still has no comparison; the oldest election has none; Holyrood's oldest on a map still has none; a marked election shows total changes but no gain in popup, list, filter or shading, even where seat names match; a region filter compares that region; a party filter hides the change columns; an unmarked election behaves as before
5. Put 1997, 2001 and 2005 on the site
   - Files: `data/importers/results/westminster/import_general_elections.py` and `data/tests/test_westminster_import.py` (dry-run fix); `electionmaps/data/map-modes-shell.json`, `electionmaps/data/map-modes.json` (generated), `electionmaps/data/maps/map-<id>.topo.json` (two), `electionmaps/data/results/uk-general-1997.json`, `-2001.json`, `-2005.json`; `electionmaps/credits.html` (new); `data/docs/database.md`, `electionmaps/README.md`
   - What: set `creditsUrl` with the credits page. First fix the election importer's `--dry-run`, which creates missing parties, so a dry run writes nothing. Put the 2016 EU referendum in date order in the election list, between 2017 and 2015 (the list runs newest first). Then back up the live database, import parties, maps and elections, add shell entries for the new map ids, export with `--sections westminster --content results,metadata`. Write the credits page the "Full credits" link opens: each source with its required wording and licence link, a short summary by year of the corrected vote figures and where the corrections came from, with a link to the full table in the repo, and the changes to the shapes (simplified, Orkney and Shetland moved, loughs and the Severn spike cut). Document the new inputs and how to rebuild them.
   - Functions: none
   - Depends on: 3, 4
   - Acceptance: three elections open from the list; the export changes only the new files, the manifest and 2010's comparison; every seat drawn has a result
   - Tests: a dry run with a missing party adds no party, election or vote; the Westminster list runs 2017, EU referendum 2016, 2015, 2010, 2005, 2001, 1997, and 2017 still compares with 2015; the credits link points at a file that exists; a check over the committed files that each Westminster election's seats equal its map's seats; the three pages load under jsdom and give the published seat totals
   - Manual review: run `./server.sh` in the builder's worktree. Open 1997, 2001, 2005 and 2010 on desktop and mobile; check colours, a few seats, changes, the credit line and the length of the list.
   - Live steps, each needing Phil's own go-ahead: the backup, the imports into the live database, and the export into the worktree. Commands and undo are in `live-steps-piece-5.md`. The dry-run fix is written, tested and reviewed before any of them
6. Build the 1992 map
   - Files: the piece 1 scripts and tests; `data/inputs/westminster/constituencies-1992.json` (new)
   - What: join parlconst 1983 England and Wales, the Scottish commission's 3rd review and parlconst 1983 Northern Ireland. Trim England and Wales to the ONS 2001 outline used for 1997, with the same Severn cut, and Northern Ireland to the 1997 outline if it carries sea. Replace Milton Keynes and Buckingham with three seats: North East Milton Keynes and Milton Keynes South West from the ONS 2001 shapes, and Buckingham as its 1983 shape less Milton Keynes South West. Tidy the slivers (about 2 km²). Expand all shortened names. Same map look as piece 1: Orkney and Shetland moved, both loughs cut out, no Severn spike.
   - Functions: as piece 1
   - Depends on: 1, 2
   - Acceptance: 651 seats, unique names, matching the 1992 results one to one; 170 to 210 KB; no overlaps, and no gaps beyond the tolerance written in the test
   - Tests: a coastal seat loses its sea and keeps its islands; the three rebuilt seats cover the two old ones without overlap; every 1992 result has a seat and the reverse; the committed file has the right count, regions and size
   - Manual review: look at the map for sea, slivers and gaps, above all around Milton Keynes, the Scottish border and the coast. Same kind of page as piece 1.
7. Put 1992 on the site
   - Files: the piece 3 importer and naming files; the piece 5 shell, manifest, map, results and docs files, for 1992
   - What: register the 1992 map and election, import, export. 1997 gains its party-total changes. 1992's `source_note` is "Sources: UK Parliament, ONS, parlconst.org, Scottish Boundary Commission (edited)."; the credits page gains the 1992 sources, with the commission's exact credit, and Wikipedia's CC BY-SA 4.0 licence.
   - Credits for 2010 to 2024 (Phil: "can we also make the pre-existing maps have this crediting - 2010 through 2024 were done through os boundary map and wikipedia"): the 2010, 2015, 2017, 2019 and 2024 elections get a one-line `source_note` naming Wikipedia and Ordnance Survey, which also brings the "Full credits" link, and `electionmaps/credits.html` gains their boundaries and results. Their specs in `import_general_elections.py` have no note today. Write only the note to the live rows, without importing their votes again. The line is "Sources: Wikipedia, Ordnance Survey (edited).". The 2019 election on changed boundaries, the current parliament and the 2016 EU referendum get a line too: the first two the same one, and the referendum "Sources: Chris Hanretty, Ordnance Survey (edited).", since its figures are his (`electionmapslogic/fragments/referendum-info.html`); the current parliament has no database row, so the export copies 2024's note, and the referendum's note is typed once in its hand-kept manifest entry. The credits page credits Ordnance Survey for the boundaries of England, Scotland and Wales and says nothing about where the Northern Ireland shapes came from (Phil: "no need to mention i think"); it must not credit them to Ordnance Survey. The note writer covers the 2019 changed-boundaries row (id 2522) as well as the five.
   - Functions: as piece 3
   - Depends on: 4, 5, 6
   - Acceptance: 1992 opens from the list with 651 seats and the published totals; 1997 shows party-total changes against it; every past Westminster entry shows its credit line and the link, and the exported results of the existing ones are unchanged
   - Tests: every past Westminster entry in the manifest has a credit line, and setting it changes no votes; the piece 5 file check covers 1992; the 1992 page loads under jsdom with the published seat totals; 1997's entry is marked totals-only against 1992
   - Manual review: as piece 5, for 1992 and 1997. Also the credits page: Phil settles its seven "To check" notes (which Wikipedia pages; the Ordnance Survey product, licence and credit for 2010 and 2024; what was changed in those; the year in the OS credit, the Open Government Licence link, the wording for Ordnance Survey and OS Northern Ireland, and the credit the Open Parliament Licence asks for), the builder puts the answers in, and no "To check" note is left on the page. PR 99 isn't ready until this is done.
   - Live steps, each needing Phil's own go-ahead: the backup, the 1992 import into the live database, the credit lines for 2010, 2015, 2017, 2019, 2019 (changed boundaries) and 2024 in the live database, and the export into the worktree
   - Holyrood fix (issue 0011): finished on 2026-12-29, so live writes can go ahead with Phil's approval. Take a fresh backup for this piece: restoring one from before the fix would undo it. Until PR 98 and its export are merged, export the Westminster section only

## Checkpoints

- [x] 1. 1997 and 2005 map files built, right counts and size, seen by Phil
- [x] 2. Four election inputs written; seat totals match a published source
- [x] 3. Import and export work on a temporary database
- [x] 4. Party totals compare across maps with no false seat gains
- [x] 5. 1997, 2001 and 2005 on the site, seen by Phil
- [x] 6. 1992 map built, seen by Phil
- [x] 7. 1992 on the site, seen by Phil

## Verification

After each piece: `./check.sh`, then `git diff --check`. After piece 4, also
`npm run minify:electionmaps`. After pieces 5 and 7, a scratch export
(`export_elections.py --output-base /tmp/x`) compared with the committed files.

Seat totals to confirm against a published source before relying on them (written from
memory while planning; each adds up to the right number of seats):

| | 1992 | 1997 | 2001 | 2005 |
|-|-|-|-|-|
| Conservative | 336 | 165 | 166 | 198 |
| Labour | 271 | 418 | 412 | 355 |
| Liberal Democrats | 20 | 46 | 52 | 62 |
| SNP | 3 | 6 | 5 | 6 |
| Plaid Cymru | 4 | 4 | 4 | 3 |
| Ulster Unionist | 9 | 10 | 6 | 1 |
| DUP | 3 | 2 | 5 | 9 |
| SDLP | 4 | 3 | 3 | 3 |
| Sinn Féin | 0 | 2 | 4 | 5 |
| Small parties | 1 | 1 | 1 | 2 |
| Independent and Speaker | 0 | 2 | 1 | 2 |

Small parties: Ulster Popular Unionists (1992), UK Unionists (1997), Kidderminster Health
Concern (2001, 2005), Respect (2005).

## Notes

- The region-filter rule in piece 4 was put to Phil on 2026-12-28 with "I'll go with them
  unless you object", and no objection was raised.
- The fetch is about 2,615 pages, so about 45 minutes. Run it in the background. The site's
  `robots.txt` allows all.
- The Open Parliament Licence is named on every page, but its own text couldn't be read by a
  script. Phil should read it once before piece 5 publishes anything:
  https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/
- Electoral Calculus files are for checking only: no reuse terms were found, so nothing from
  them goes in the repo.
- Raw downloads: https links are in `analysis/boundary-sources.md`. The parlconst layers come
  from uMap one file at a time; don't fetch them in a tight loop.
- `ogr2ogr -simplify` works in the units of the source file, so simplifying longitude and
  latitude data by "25" destroys it. Reproject first, or simplify in mapshaper.
- parlconst outlines include invalid shapes (14 in 1983, 39 in 1997), misspelt names, and in
  1997 one seat with no name (not one used here).
- South Staffordshire voted late in 2005, after a candidate died. Check that the file has it.
- Seat fields are on the seat, not the election: 1997 and 2001 share a map, so the electorate
  imported last wins. The existing 2010 to 2019 elections already behave this way.
- The issue 97 chat may also be writing to the live database. Check with Phil before any live
  step that nothing else is running.
- The credit line is one short line (Phil: "one line max"). The credits page, not the line, names
  each source and licence with the exact wording ONS and the Scottish commission ask for.
- Piece 1: simplification scales with seat size instead of one percentage. At a similar file
  size one percentage left Hackney North with 4 corners.
- Piece 1: six small islands on each map (0.6 to 2.6 km²) are merged into the coast beside
  them. On the 2005 map Carna (2.1 km²) is then drawn as Ross, Skye and Lochaber; the ONS
  2005 file gives it to Inverness.
- Piece 1: ONS spells "South Holland and the Deepings" in 2005; corrected to "The".
- Piece 1: the ONS outlines run to low water, so they are not fully cut to the coast (the
  Severn spike off Bristol North West is in the source). Phil chose to cut that spike off; the
  smaller extras (Morecambe, Barrow, Boston and others) stay.
- The 30 probable 1992 errors in `analysis/vote-corrections.md` are left as Parliament has them.
  1992's Labour total stays about 600 short of the published one.
- The credits page should also say that Orkney and Shetland are moved, and that some vote
  figures from Parliament are corrected.
- Piece 1: `main` in the build script has no test; it is argument handling around tested
  functions (accepted in review).
- Piece 1: matching map-1, the island moves are Orkney 3.10 degrees east and 1.825 south,
  Shetland 1.955 east and 2.205 south. Fair Isle and North Rona are left off: Fair Isle
  would land on Orkney, and North Rona alone would make the map about 5% taller.
- Piece 1: the loughs are the gaps map-1's own seats leave. The Severn cut runs from
  -2.7208, 51.5021 to -2.7018, 51.5232.
- Piece 1 committed e06a0636 (2026-12-29) after Phil looked at the maps ("Looked, approve
  it"). The converter in piece 2 must match Parliament's seat names to the map names: the
  maps use ONS spellings, with "and" for "&" and "Belfast East" style for Northern Ireland.
- Piece 2: the corrections table has 94 lines in 87 seat-years, not 91 (the first batch was
  42 lines, not 39). The full list is `analysis/vote-corrections-applied.md`.
- Piece 2: 23 seats are in doubt only in `others` and are left as Parliament has them, by up
  to 500 votes and by 1,996 in Mid Ulster (listed in the converter's docstring). Linlithgow
  1997 is no longer one of the doubts: its Liberal Democrat figure is corrected.
- Piece 2: also left, in named parties: Walthamstow 1992 lacks a Green (594) and Natural Law
  (94) according to Kimber; South Antrim 1992 Alliance is 5,244 against Kimber's 5,224.
- Piece 2: Exeter 1997's UKIP candidate keeps Parliament's name, John Stuart; the BBC and
  Wikipedia have Haynes.
- Piece 2: 2001's Conservative total is 28 under the published one, which is exactly what the
  two doubtful corrections (Portsmouth South, Stoke-on-Trent Central) would account for.
- Piece 2: "Plaid Cymru-Greens Alliance" (1992, six seats, 6,715 votes) counts as Plaid
  Cymru, whose published total is only reached with it. NI Conservatives count as
  Conservative.
- Piece 2 committed 42f2a4ef (Phil: "Approve, fix the gap"): the name test now covers all
  five added candidates; checks passed (8185 pytest, 1731 Vitest).
- Piece 3: the polling date is stored on the election row but not published. The manifest
  has no date for general elections, adding one changed existing entries, and nothing on the
  site reads it.
- Piece 3: the new maps are "UK Constituencies 1997" and "UK Constituencies 2005". The export
  now picks a Westminster template by exact name (`WESTMINSTER_MAP_TEMPLATES`) and stops on
  any other; the live database's two names are both listed (read read-only).
- Piece 3: new years are added to the manifest after the EU referendum, in the order 2005,
  2001, 1997. A year imported later goes to the end.
- Piece 3 for piece 5's live steps: run `import_parties.py --skip-existing` (without the flag
  it rewrites the live UKIP row's short name), `import_topojson.py --skip-existing`, then
  `import_general_elections.py --only-year 1997 --only-year 2001 --only-year 2005`.
- Piece 3 committed 17bdc977 (Phil: "Approve it"); checks passed (8243 pytest, 1731 Vitest).
- Piece 4: `data/export/ordering.py` changed too: a totals-only comparison no longer decides
  where an entry sits, or 2005 would be placed beside 2010.
- Piece 4: the page tests are in `election-load-view.test.js` and `dom-uncalled.test.js`,
  which have the page set up, not `vote-totals-view.test.js` or `seat.test.js`.
- Piece 4: if "2019 (changed boundaries)" were missing from the manifest, 2024 would compare
  with 2019 by totals. The predict view ignores the mark (its baseline is on its own map).
- Piece 4 for piece 5: the 1997 and 2005 maps need `mapModes` entries in
  `map-modes-shell.json`, or their regions are not exported and region totals do not work.
- Piece 4 committed c4b72f99 (Phil: "Approve, fix both"), with the menu fix and the comment;
  checks passed (8253 pytest, 1751 Vitest) and the light re-check was clean.
- Piece 5: every dated Westminster entry is now sorted by year in the export, not only the
  referendum; forecasts, Current Parliament and Holyrood keep their places.
- Piece 5: `electionmaps/credits.html` has four visible "To check:" notes (the year in the OS
  credit, the Open Government Licence address, the OS/OSNI wording, Parliament's attribution
  wording). Settle and remove them before the PR merges.
- Piece 5: live steps run once on 2026-12-29; new map ids 26 (1997) and 27 (2005). The
  pre-import database copy is in `~/dbs/elections-before-1997-2005-import/`.
- Piece 5: two limits of the existing engine show on the new pages: a majority is wrong where
  the lumped Others row is second, and a party that lost all its seats and did not stand has
  no row in the changes (Health Concern and Respect, 2010 v 2005).
- Piece 5 approved (Phil: "Looked, approve it"): those two display faults stay out of this
  piece and are fixed separately after the merge. The four "To check:" notes stay on the
  credits page until Phil settles them, before the merge. `electionmapslogic/README.md:33`
  (seat keys these files don't hold, older than the branch) is left too.
- Piece 5 committed 49deec6f and pushed; the full checks and a lint re-run had passed before it.
- Piece 6: Scotland is fitted to the ONS 2001 outline too, not only England and Wales; where
  parlconst stops short of that coast (about 250 km2, mostly tidal flats, and Loch Linnhe) the gap
  goes to the neighbouring seat, so 1992 and 1997 share a coast. Northern Ireland's 1983 and 1997
  outlines are the same, so nothing is trimmed there. The Severn cut is made on the outline first.
- Piece 6: a 1992 build takes about 5 minutes. `check_built_map` now rejects a seat drawn more
  than 25% off its area, on all three maps; 1997 and 2005 still rebuild byte-identical.
- Piece 6: the Commission's file link was read from its data files page (one request), and each of
  the six files was fetched once with User-Agent `election-maps-build`. None was refused.
- Piece 6 committed 082cf173 and pushed (Phil: "Looked, approve it", from pictures the planner drew
  from the built files). Milford Haven stays with the inlet closed.
- Piece 7: the export takes the "2019 (changed boundaries)" credit from its database row (its
  results come from a file, and the row was ignored). `--only-year` also takes several years at
  once. Every election spec now has a source note, so a `--refresh` of 2010 to 2024 overwrites a
  hand-edited one.
- Piece 7: the live steps were rehearsed on a scratch copy of the database, with the `.env` load
  switched off and any other database refused. The export added map 28, the 1992 results, its
  manifest entry, 1997's totals against 1992 and the seven notes, and changed no result file.
  Both database undo commands left the copy's maps, regions, seats and elections identical to
  live. Commands: `live-steps-piece-7.md`.
- Piece 7 committed e51b66c7 and pushed (Phil: "Looked, approve it"). The changed-lines coverage
  run waits until the credits page round is in.
- Changed-lines coverage over the branch, 2026-12-29: 96% (863 lines, 27 uncovered). Accepted:
  `geometry/build_constituency_topojson.py` 717-767 (25 lines) is `main`, argument handling around
  tested functions (accepted in piece 1's review); `convert_historic_results.py:932` and
  `fetch_historic_results.py:354` are the `sys.exit(main())` script guards.
- Credits page round committed f1eaa82e and pushed (Phil: "Approve the wording"). The planner
  checked the five Wikipedia links: each returns 200 with no redirect.
- Review 01 fixes (Phil: "Fix 1 to 6") and the legend fix are built and re-checked, uncommitted.
  The legend `#mapsChoroplethLegend` now sits inside `#mapsViewport`; its place on screen has not
  been seen in a browser by the builder. The three maps rebuild byte-identical with the temp-file
  change.
- The referendum's info button and box are removed (Phil: "get rid of this i and any associated
  code - as we now have credits"), uncommitted with the review fixes.
- Review round committed 7569385c and pushed (Phil: "Looked, approve it"). Nothing left to build.
- Credits page cut down to sources by map and licence wordings (Phil: "just sources for each map
  with links is enough. we dont need metholody on there"), uncommitted. Richard Kimber stays
  unlinked: their original site is only on web.archive.org, which could not be fetched, and the
  present politicsresources.net says it is not connected with them.
- Cut-down credits page committed bf231084 and pushed, with "(Great Britain)" after both Boundary-Line
  mentions (Phil: "Yes, add it").
