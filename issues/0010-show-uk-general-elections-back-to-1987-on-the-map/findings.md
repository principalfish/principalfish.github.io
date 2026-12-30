# Findings: show-uk-general-elections-back-to-1987-on-the-map

## piece 1 · 2026-12-28 · Build the 1997 and 2005 maps

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/tests/test_build_constituency_topojson.py:77` | NI seat names compared only as sets, so swapped names passed |
| round | correctness | low | defect | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:149` | "South Holland and The Deepings" spelled differently on the 2005 map |
| round | correctness | low | docs | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:56` | Comments said islands over a minimum size are always drawn; a 2.1 km² one is not |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:321` | No test ran `build_map` past the hash refusal |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:101` | Reuse of an already-downloaded file untested |
| round | coverage | - | test | dropped | - | `data/importers/results/westminster/geometry/build_constituency_topojson.py:345` | `main` untested — dropped: thin argument handling around tested functions |
| round | coverage | - | test | dropped | - | `data/tests/test_build_constituency_topojson.py:264` | Islands test skips in CI — dropped: follows the existing US House test pattern |
| round | security | - | defect | dropped | - | `data/importers/results/westminster/geometry/build_constituency_topojson.py:108` | No size cap, and only the final redirect checked — dropped: not raised as a finding; fixed https URLs and hash check |
| round | other | low | test | noticed | open | `.github/workflows/ci.yml` | The Python CI job installs neither mapshaper nor GDAL, so tests needing them skip |
| re-check | coverage | low | test | verified | fixed | `data/tests/test_build_constituency_topojson.py:430` | Swapping two entries of `NI_SEAT_NAMES` passes every test until the maps are rebuilt |
| re-check | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:335` | Removing the NI file's hash check from `build_map` fails no test |
| re-check | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:346` | Removing the `check_built_map` call from `build_map` fails no test |
| re-check | coverage | - | test | dropped | - | `.github/workflows/ci.yml:38` | End-to-end test skips in CI — dropped: outside this change, skip is deliberate |
| manual | user | - | - | - | fixed | the maps | Move Orkney and Shetland beside Aberdeenshire, as on map-1 |
| manual | user | - | - | - | fixed | the maps | Cut Lough Neagh and Strangford Lough out as water |
| manual | user | - | - | - | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py` | Cut Bristol North West's Severn spike off at the coast |
| manual | user | - | test | - | fixed | `data/tests/test_build_constituency_topojson.py` | Add the three missing tests from the re-check |
| round | coverage | medium | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:320` | Nothing checked that `match_2010_look` cuts the water or the Severn spike |
| round | correctness | low | defect | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:291` | A missing seat in `STRAIGHT_CUTS` was skipped silently |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:286` | Dropping small islands clear of the water went unnoticed |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:426` | Removing the zero-area filter went unnoticed |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:139` | A seat emptied by the water cut was untested |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:108` | Removing the host check before a download went unnoticed |

## piece 2 · 2026-12-29 · Read Parliament's results into election inputs

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:561` | No test runs the 1992 branches |
| round | coverage | medium | test | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:634` | All-or-none writing untested |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:584` | Two results for one seat untested |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/fetch_historic_results.py:161` | Pages missing the constituency row or election link untested |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:72` | No test fails if the "Plaid Cymru-Greens Alliance" label is dropped |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/fetch_historic_results.py:256` | A run over a bad list page is untested |
| round | correctness | low | cleanup | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:587` | A bad seat page is reported without naming the file |
| round | correctness | - | defect | dropped | - | `data/importers/results/westminster/convert_historic_results.py:82` | Croydon South 1997 "UK Independent" kept in others — dropped: Wikipedia lists the candidate as Independent |
| manual | user | - | defect | - | fixed | `data/importers/results/westminster/convert_historic_results.py` | Name UKIP, Green and Alliance |
| manual | user | - | defect | - | fixed | `data/importers/results/westminster/convert_historic_results.py` | Correct Parliament's vote figures |
| manual | user | - | defect | - | fixed | `data/importers/results/westminster/convert_historic_results.py` | Correct the five 1997 Referendum and UKIP figures |
| manual | user | - | defect | - | fixed | `data/importers/results/westminster/convert_historic_results.py` | Add the 52 settled vote corrections |
| round | correctness | low | docs | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:20` | Docstring understated how far the seats in doubt only in `others` are out |
| round | coverage | medium | test | verified | fixed | `data/tests/test_convert_historic_results.py:39` | 30 of the 94 correction entries were not pinned by any committed-file test |
| re-check | coverage | low | test | verified | fixed | `data/tests/test_convert_historic_results.py:552` | Four of the five added candidates' names are not pinned by a test |

## piece 3 · 2026-12-29 · Import and export the new maps and elections

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/importers/results/westminster/import_general_elections.py:413` | No test passes --map-name, --map-name-pre or --map-name-post |
| round | coverage | low | test | verified | fixed | `data/tests/test_historic_westminster_elections.py` | Existing-output test never compares the manifest's files block |
| round | docs | low | docs | verified | fixed | `data/export/export_elections.py:824` | parse_args docstring behind the --legacy-files-dir help text |
| round | correctness | low | cleanup | verified | fixed | `data/importers/results/westminster/import_general_elections.py:374` | --only-year choices repeat the years in ELECTION_SPECS |

## piece 4 · 2026-12-29 · Compare party totals across a boundary change

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/export/ordering.py:173` | No test stops a totals-only comparison deciding where a new entry goes |
| round | docs | low | docs | verified | fixed | `data/export/export_elections.py:2097` | Comment said compared entries are skipped; totals-only ones are recomputed |
| round | docs | low | docs | verified | fixed | `data/export/manifest.py:412` | Docstring said a second pass only fills unresolved entries |
| round | docs | low | docs | verified | fixed | `electionmapslogic/state.js:58` | Doc missed that totals-only elections drop the delta columns under non-region filters |
| round | docs | low | docs | verified | fixed | `data/export/manifest.py:401` | "Only the oldest has none" missed the re-cast entry |
| round | docs | low | docs | verified | fixed | `data/export/manifest.py:23` | Cross-map type set read as the whole list |
| round | docs | low | docs | verified | fixed | `data/tests/test_export_elections.py:442` | Comment counted three kept entries, wrong on the US page |
| re-check | docs | low | docs | verified | fixed | `data/tests/test_export_elections.py:443` | Reworded comment still says the export sets or restores entries it does not |
| manual | planner | low | defect | - | fixed | `electionmapslogic/state.js` | Party menus of a totals-only election list parties that only the compared election has |

## piece 5 (code and credits page) · 2026-12-29 · Put 1997, 2001 and 2005 on the site

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `data/importers/results/westminster/import_general_elections.py:470` | A dry run over an election with votes looked clean |
| round | correctness | low | docs | verified | fixed | `electionmaps/credits.html:230` | The page did not say other candidates are added together as Others |
| round | coverage | low | test | verified | fixed | `data/export/ordering.py:292` | The forecast skip in the year sort was untested |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:185` | "--refresh" overpromised for maps |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:172` | The steps did not say an export is needed |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:198` | Changed pages folder needs --pages on the converter |
| re-check | correctness | low | defect | verified | fixed | `data/importers/results/westminster/import_general_elections.py:473` | After "would skip", the dry run still counts that election in its totals |
| re-check | docs | low | docs | verified | fixed | `data/importers/results/westminster/import_general_elections.py:372` | main() docstring omits the report of elections that already have votes |
| re-check | docs | low | docs | noticed | fixed | `data/importers/results/westminster/import_topojson.py:185` | --refresh help says it updates seats and geometry; it only adds missing rows |

## piece 5 (export and page tests) · 2026-12-29

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | accepted | `electionmapslogic/state.js:658` | Nine 1997-2005 seats show a wrong majority: the lumped Others row counts as runner-up |
| round | correctness | low | defect | verified | accepted | `electionmapslogic/dom.js:767` | 2010 v 2005 has no row for Health Concern or Respect, so seat changes sum to +6, not +4 |
| round | coverage | low | test | verified | fixed | `data/tests/test_exported_westminster_seats.py:25` | Seat region ids were not compared with the map |
| round | correctness | low | test | verified | fixed | `electionmapslogic/tests/dom-historic-westminster.test.js` | The change test built expectations from the rows shown |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/dom-historic-westminster.test.js` | List order and 2017 v 2015 were not asserted on the committed manifest |
| round | verify | low | docs | noticed | accepted | `electionmapslogic/README.md:33` | Lists seat keys e, m and t that these files don't hold (predates the branch) |

## piece 6 · 2026-12-29 · Build the 1992 map

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | docs | medium | docs | verified | fixed | `data/docs/database.md:196` | The download size still said about 105 MB |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py` | Nothing checked that the 1992 build rounds its corners |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py` | Nothing checked that the 1992 build cuts the Northern Ireland loughs |
| round | docs | low | docs | verified | fixed | `data/importers/results/westminster/geometry/constituency_sources.py:558` | 1992 constants sat under a comment about the 2010 look |
| round | coverage | low | test | dropped | dropped | `data/importers/results/westminster/geometry/build_constituency_topojson.py` | `main()` has no test (reason accepted in piece 1) |

## piece 7 (code, docs and credits page) · 2026-12-29 · Put 1992 on the site

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/tests/test_historic_westminster_elections.py:396` | No test checked the exported credit of 2010, 2015, 2017 or 2019 (raised as medium) |
| round | docs | low | docs | verified | fixed | `data/docs/export.md:66` | Said every entry's credit comes from the database, and repeated the manifest reference |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:225` | Said the importer holds the credit under every Westminster map |

## piece 7 (export and its tests) · 2026-12-29

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/tests/test_exported_westminster_seats.py` | Nothing tied the committed votes of 1992 to 2005 to their inputs |
| round | correctness | low | style | dropped | dropped | `electionmaps/data/map-modes-shell.json:277` | mapModes entry 28 sits before 27 (no effect) |
| round | coverage | low | test | dropped | dropped | `electionmapslogic/tests/dom-historic-westminster.test.js` | Vote-share changes not asserted exactly (another test does, on the same path) |

## piece 7 (credits page notes settled) · 2026-12-29

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | OS credit year under the ONS maps is 2026 |
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | Open Government Licence link confirmed; note removed |
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | parlconst.org credit stands; note removed |
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | Open Parliament Licence v3.0 credit added |
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | Wikipedia's five general election articles linked |
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | Boundary-Line named, with its licence and 2026 credit |
| manual | user | low | docs | verified | fixed | `electionmaps/credits.html` | Detail of what was edited left out |
| round | coverage | low | test | verified | fixed | `data/tests/test_credits_page.py` | The ONS section's licence link was not asserted |

## review 01 · 2026-12-29

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | docs | medium | docs | verified | fixed | `electionmaps/credits.html:112` | Says the 1983 seats were still in use in 1992 except around Milton Keynes; other small changes are left out (also `data/importers/results/westminster/geometry/constituency_sources.py:20`) |
| round | docs | low | docs | verified | fixed | `data/README.md:22` | The importers row omits Westminster's `geometry/` builder and fetch-and-convert scripts |
| round | common-mistakes | low | defect | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:633` | mapshaper writes over the committed map before `check_built_map` runs |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:745` | No test covers the choices in `main()`: fetch or raw, which build, output names |
| round | common-mistakes | low | defect | verified | fixed | `data/importers/results/westminster/fetch_historic_results.py:237` | A negative chunk size raises a ValueError that is not caught, so a traceback instead of "Stopped" |
| round | correctness | low | cleanup | verified | fixed | `data/importers/results/westminster/convert_historic_results.py:541` | `REGIONS_1992` looks left over now the 1992 map exists |
| round | correctness | low | cleanup | verified | skipped | `data/export/legacy.py:169` | The "2019 (changed boundaries)" credit comes from a row no importer creates |
| round | common-mistakes | - | cleanup | dropped | - | `data/importers/results/westminster/convert_historic_results.py:924` | Four inputs written in place one after another — dropped: all are checked before any write, and each file stands alone |
| round | common-mistakes | - | cleanup | dropped | - | `data/importers/results/westminster/geometry/build_constituency_topojson.py:136` | `.part` file left after a failed fetch — dropped: useful after a hash failure, and overwritten by the next fetch |
| manual | user | medium | defect | - | fixed | `electionmapslogic/shell.html:90` | The vote share legend covers the credit line, seen on the EU referendum |
| manual | user | low | cleanup | - | fixed | `electionmapslogic/fragments/referendum-info.html` | Remove the referendum map's info button and box, as the credits page now carries them |
| re-check | docs | low | docs | verified | fixed | `uselectionmaps/index.html:38` | A comment still listed the deleted referendum credits fragment |

Re-check of the first seven fixes (correctness, coverage, docs, common-mistakes): all clean.
Re-check of the info button removal (correctness, coverage, then docs on its fix): clean.

## credits page cut down · 2026-12-30

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| manual | user | medium | docs | - | fixed | `electionmaps/credits.html` | Too much on the page: cut to each map's sources with links, and the required licence wordings |
| round | docs | low | docs | verified | fixed | `electionmaps/credits.html:81` | The republisher of the Commons Library figures was no longer named |
| round | coverage | low | test | verified | fixed | `data/tests/test_credits_page.py` | Source link destinations of the 1992 and 1997 to 2005 entries were not asserted |
| round | docs | low | docs | verified | open | `electionmaps/credits.html:63` | Richard Kimber has no link (Boundary-Line, the finding's other part, is now linked) |

Re-check of the fixes (docs, coverage): clean.

