# Where the Holyrood data came from (checked 2027-01-01)

"Confirmed" means a public source matched. A matching figure shows consistency, not where the file was taken from.

## Wrong 2026 constituency figures (on master too; no winner changes)

| Seat, party | Stored | Official | Source |
|-|-|-|-|
| Moray, SNP | 12,646 | 12,636 | http://moray.gov.uk/moray_standard/page_166364.html |
| Moray, Reform UK | 5,540 | 5,440 | same |
| Moray, Labour | 2,340 | 2,395 | same |
| Uddingston and Bellshill, Labour | 8,832 | 8,382 | https://www.northlanarkshire.gov.uk/your-council/elections-and-voting/scottish-parliament-election-thursday-7-may-2026 |
| Glasgow Anniesland, SNP | 13,281 | 13,821 | https://www.parliament.scot/msps/elections/2026-election-results |

The Parliament's page also gives the Moray figures. The errors match Wikipedia's 2026 results list, which `data/archive/scrape_holyrood_2026.py` reads, so a rescrape would bring them back. The forecast's baseline uses them.

Checked again by the planner (2027-01-01) from the same pages: all five are right. In Moray and Uddingston the candidates plus rejected papers add up to the council's total votes cast, and all three majorities agree.

### "Others" in 2026 (planner's check, against parliament.scot)

The 366-of-371 comparison leaves Others out. 70 of 73 constituencies agree; these do not:

| Seat | Stored Others | parliament.scot | Why |
|-|-|-|-|
| Moray | 210 | 316 | Les Durance (Advance UK, 106) is missing; the council lists him too |
| Renfrewshire North and Cardonald | none | 610 | Jim Halfpenny (TUSC) is missing |
| Na h-Eileanan an Iar | 298 | 159 | One candidate, two figures; not settled, needs the council's declaration |

parliament.scot also calls East Kilbride's Tim Kelly (5,683) an Independent; stored as Reform UK. Not settled, needs the council's declaration.

How it happened (planner's check, 2027-01-01): the scraper read Wikipedia's results list, which printed the same wrong figures that day. Two are swapped digits (13,821 as 13,281; 8,382 as 8,832), and Wikipedia's own pages for those two seats are right. It leaves Les Durance out, names Jim Halfpenny without a figure, and lists a second Na h-Eileanan an Iar candidate, Duncan MacPherson (139), whom parliament.scot leaves out: 159 + 139 = the 298 stored.

## Results

| Election | Recorded | Confirmed | Not recorded |
|-|-|-|-|
| 2026 | Wikipedia results list (the scraper) | 366 of 371 constituency figures match parliament.scot (the five above) | official check of list totals |
| 2021 | nothing | 304 of 304 match parliament.scot; all on Wikipedia's constituency pages | source of the input files (added in `c048e309`) |
| 2016 | nothing | 295 of 295 match parliament.scot; all on Wikipedia | source |
| 2011 | nothing | 287 of 291 match parliament.scot (Stirling SNP, Eastwood Lib Dem, Cunninghame North Con, Renfrewshire South Lab differ, unresolved); all on Wikipedia | source |

Files carry Wikipedia footnote markers, which points to Wikipedia but is an inference. Regional list totals for 2011 to 2021 appear on Wikipedia and were not checked officially. Licences: Wikipedia CC BY-SA 4.0; parliament.scot asks "Contains information licensed under the Scottish Parliament Copyright Licence" (https://www.parliament.scot/about/copyright).

## Boundaries

- **map-11 (to 2021).** Recorded: a deleted script (`c048e309:data/old_data/scripts/holyrood/import_holyrood_boundaries.py`) downloads ONS item `cac6a1b4229747c9ba0ec56070b53b88` (May 2021). Confirmed: mainland vertices within 80 m of that release. Attribution: "Source: Office for National Statistics licensed under the Open Government Licence v.3.0" and "Contains OS data © Crown copyright and database right [year]". Not recorded: later processing (Orkney and Shetland are moved).
- **map-12 (2026).** Recorded: `data/inputs/holyrood/scottish_parliament_new.json` names "Boundaries Scotland - Second Review of Scottish Parliament Boundaries". Confirmed: that file is a simplification of the Commission's final recommendations shapefile (https://www.boundaries.scot/wp-content/uploads/2025/11/sp_2nd_review_constituencies_final_recommendations_13112025.zip); the map follows its internal borders, but much of its coastline does not. Terms (https://www.boundaries.scot/foi-and-copyright/): Crown Copyright, reproduction for personal use or use within an organisation, contact them for other purposes. No Open Government Licence found. Not recorded: where the coastline came from, any permission.

## Polls

Recorded: every stored Holyrood poll has a `source_url`, on Wikipedia's polling pages for the 2026 election (288) and the next (16). CC BY-SA 4.0. Poll figures not re-checked.

## 2021 votes on the 2026 boundaries

Recorded: `data/docs/database.md` (repo github.com/chrishanretty/sp2026_notionals, commit `0ff3f940`, both CSVs, no licence stated). Confirmed: the stored figures match the CSVs; neither the repository nor https://chrishanretty.co.uk/posts/sp2026_notionals/ ("Notional results for the 2021 Scottish Parliament Election") states a licence, so default copyright applies. Credit: name, title, both links, commit, and what was changed; claim no licence. A credit is not permission. Not recorded: any permission.

## The credits page

`electionmaps/credits.html` has a `ul#sources` list and a `ul#licences` list, Westminster only. `data/tests/test_credits_page.py` fixes exactly four source entries and their text. The line under the map needs a stored note; its "Full credits" link needs `creditsUrl`, which only Westminster has. Changing a stored election's note is a live database write, and the Holyrood importer has no notes-only mode.

## Settled by piece 15 (2027-01-01)

2026. Na h-Eileanan an Iar's Others is 159: the council's declaration has six candidates and no Duncan MacPherson, whose 139 are regional list votes. East Kilbride's Tim Kelly is Reform UK on the declaration (the Parliament page says Independent). Two regional list figures were also wrong: North East Liberal Democrats 25,980 for 25,380, South Scotland others 12,561 for 12,544. The official spreadsheet (SPICe, `Election-2026-tools-data-2.xlsx`) has errors of its own in four regions; returning officers' figures override it. No official source was found for Mid Scotland and Fife's total (286,018) or Advance UK's 467 (spreadsheet: 457).

2011 to 2021, reported only; no winner or seat total changes. Official sources: parliament.scot constituency pages; Electoral Management Board spreadsheets for 2016 and 2021 lists (https://www.emb.scot/downloads/file/370/final-results-data, https://www.emb.scot/downloads/file/815/spe21-full-votes-and-seats-by-party-candidate); the Parliament's education slides for 2011 lists (https://www.parliament.scot/-/media/files/education/regional_results.pptx).

| Year | Constituency, named parties | Seats whose Others differs | List totals |
|-|-|-|-|
| 2011 | 4 differ | 48 of 73 | SNP in Highlands and Islands 85,028 for 85,082; Others short in 7 of 8 regions |
| 2016 | all match | 30 of 73 | all match |
| 2021 | all match | 62 of 73 | Lothian Others 12,196 for 12,246 |

2011's four: Cunninghame North Conservative, ours (4,032) is right by the declaration; Eastwood Liberal Democrat, ours (835) and Stirling SNP, ours (14,858) look right; Renfrewshire South Labour, the Parliament's 12,933 looks right against our 12,943. Others is unreliable for these years: we store figures where the Parliament lists no minor candidate, and one candidate's votes where there were several.

Also seen, unused by the importer: the 2011 to 2021 list files' `constituencySeatsWon` put one West Scotland constituency under South Scotland.
