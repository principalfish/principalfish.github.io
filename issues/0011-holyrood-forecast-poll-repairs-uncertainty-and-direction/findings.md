# Findings: holyrood-forecast-poll-repairs-uncertainty-and-direction

## piece 1 · 2026-12-28 · Read the Wikipedia tables properly

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | security | medium | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:202` | A share of inf or 150 was read and would be stored |
| round | security | low | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:223` | A superscript digit in the sample size crashed the import |
| round | security | low | defect | dropped | - | `data/importers/polls/wikitable.py:32` | Footnote pattern is slow on runs of unclosed brackets — dropped: unchanged moved code, needs hostile markup, and changing it would alter US imports |
| round | coverage | medium | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py` | No test with the party header below the first row |
| round | coverage | medium | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py` | Footnote stripping on the pollster name untested |
| round | coverage | low | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py` | Padding-cell skip in the heading warning untested |
| round | coverage | low | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:277` | A total of exactly 106 could warn through float error |
| round | correctness | low | cleanup | verified | fixed | `data/importers/polls/us/us_polls_common.py:12` | Docstring line not re-wrapped |
| re-check | security | low | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:223` | A sample size of thousands of digits still aborts the import |
| re-check | coverage | low | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:202` | No test that a 0% share is kept |
| manual | user | low | defect | - | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:223` | Phil asked for the over-long sample size to be fixed before the commit |
| manual | user | low | test | - | fixed | `data/tests/test_holyrood_import.py:597` | Phil asked for a test that a 0% share is kept |

## piece 2 · 2026-12-28 · Refresh stored polls from the page

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | medium | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:930` | Removal is refused only when the page gives no polls, so a page with one readable row lets every other poll from that address be deleted |
| round | security | low | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:930` | The same removal gap, raised for a half-edited or vandalised page (merged with the row above) |
| round | correctness | low | docs | verified | fixed | `data/docs/console.md:97` | No warning that the next-election page changes subject after an election |
| round | coverage | medium | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:642` | Neither preference between duplicate stored polls was tested |
| round | coverage | medium | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:700` | Repeated page rows of a poll held from another page untested |
| round | coverage | medium | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:684` | Usable rows taking priority was untested |
| round | coverage | low | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:780` | Warning on a new poll not asserted in the preview |
| round | coverage | low | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:819` | Other-page preview line only partly asserted |
| round | coverage | low | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:828` | Unusable-poll section and sample-only suffix unasserted |
| re-check | coverage | low | test | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:820` | No test of an other-page preview line with no changes to show |
| manual | user | medium | defect | - | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:849` | Phil asked for the stricter removal rule before the commit |
| manual | user | low | test | - | fixed | `data/tests/test_holyrood_import.py:1417` | Phil asked for the missing preview-line test |
| round | correctness | low | defect | verified | fixed | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:1026` | A page with no polls failed even a dry run, unlike other refusals (also raised by docs and coverage) |
| round | docs | low | docs | verified | fixed | `data/docs/console.md:100` | Did not say what a refusal does to the other table |
| round | correctness | low | test | verified | fixed | `data/tests/test_holyrood_import.py:1366` | Comment claimed polls on another map that the test did not store |
| round | docs | low | docs | dropped | - | `data/docs/console.md:106` | Earlier-election example omits the exact-address match — dropped: the paragraph already says it |
| round | correctness | low | defect | dropped | - | `data/importers/polls/holyrood/holyrood_wikipedia_import.py:977` | A page with no polls is refused even with nothing stored — dropped: that is the approved rule |

## piece 3 · 2026-12-29 · Westminster's seat rule, and no list seats for Others

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1013` | Nothing checked that a run keeps Others flat in the constituencies |
| round | docs | medium | docs | verified | fixed | `data/docs/models.md:69` | Still said Holyrood skips an all-zero allocation; it now keeps the baseline shares |
| round | correctness | low | docs | verified | accepted | `data/models/westminster/uncertainty_validation_report.json:1198` | The report's source hash for `uncertainty.py` is out of date |
| round | correctness | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:54` | Docstrings named 2021 as the baseline (also raised by docs) |
| round | docs | low | docs | verified | fixed | `data/models/support/swing.py:1` | Header named Westminster only |
| round | coverage | low | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:701` | No test of a constituency seat with no region |
| round | docs | low | docs | dropped | - | `data/models/holyrood/run_holyrood_uns_model.py:139` | Command example names 2021 — dropped: it is headed "use a different baseline election" |
| re-check | correctness | low | docs | noticed | - | `data/models/holyrood/run_holyrood_uns_model.py:73` | Docstring says half-life 28 days and window 365, predating this piece; piece 4 corrects it |

## piece 4 · 2026-12-29 · Shared poll average with Holyrood's settings

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1556` | Nothing checked that each date of a range, gap-fill or capped run gets its own half-life |
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:615` | The pollster limit applying to each party was untested |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:232` | A sentence about Holyrood made Westminster-only features read as Holyrood's |
| round | correctness | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:337` | Docstring did not say the two explicit-value flags leave the projection unchanged |

## piece 5 · 2026-12-29 · Two-ballot simulation

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/holyrood_uncertainty.py:229` | Nothing checked the value of the sampling correlation between ballots |
| round | coverage | medium | test | verified | fixed | `data/models/support/two_ballot.py:420` | "No local error on the list" was untested |
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1337` | No simulation with a polled but excluded party |
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/holyrood_uncertainty.py:343` | The printed report's numbers were barely asserted |
| round | correctness | low | defect | verified | fixed | `data/models/holyrood/holyrood_uncertainty.py:205` | Two polls with one pollster and dates overwrote each other (also raised by coverage) |
| round | correctness | low | defect | noticed | fixed | `data/models/holyrood/holyrood_uncertainty.py:354` | The report printed such polls as one line |
| round | correctness | low | defect | verified | fixed | `data/models/support/two_ballot.py:279` | A negative seed raised the wrong error type |
| round | coverage | low | test | verified | fixed | `data/models/support/two_ballot.py:185` | Missing-variance error and the polled-share cut-off untested |
| round | docs | low | docs | verified | fixed | `data/models/support/two_ballot.py:10` | Equal shares give equal errors only before centring |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:352` | Comment did not say what else the settings drive |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1434` | Docstring omitted the ranges |
| round | docs | low | docs | verified | fixed | `data/models/support/swing.py:11` | Named only Westminster's simulation |
| round | correctness | low | cleanup | verified | fixed | `data/models/support/two_ballot.py:446` | Repeated the interval-quantile helper |
| round | correctness | low | cleanup | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1387` | Baseline loaded twice |
| re-check | coverage | medium | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1378` | With list polls, the correlation passed to the simulation is never asserted |
| re-check | coverage | medium | test | verified | fixed | `data/models/holyrood/holyrood_uncertainty.py` | The report's per-party error table and poll weights are unasserted |
| re-check | docs | low | docs | verified | fixed | `data/models/holyrood/holyrood_uncertainty.py:296` | The report says national and regional errors are the same on both ballots; only the draws are |
| re-check | coverage | low | test | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1566` | Nothing checks that excluded parties are passed to the simulation |
| re-check | coverage | low | test | verified | fixed | `data/tests/test_holyrood_uncertainty.py:417` | Nothing checks that the simulation's correlation is scaled by survey overlap |
| re-check | coverage | low | test | verified | fixed | `data/tests/test_holyrood_uncertainty.py:509` | Only the first party's row of the error table is checked |

## piece 6 · 2026-12-29 · Test on past elections

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | medium | defect | verified | fixed | `data/models/holyrood/run_backtest.py:186` | Report conclusions were fixed text around live numbers (also raised by coverage) |
| round | docs | medium | docs | verified | fixed | `data/models/holyrood/run_backtest.py:439` | A false reason for leaving the input faults in |
| round | correctness | medium | docs | verified | fixed | `data/models/holyrood/run_backtest.py:436` | Identical rows in the faults table went unexplained |
| round | docs | medium | docs | verified | fixed | `data/models/holyrood/run_backtest.py:221` | The chance of the score arising by luck was overstated |
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/backtest.py:426` | Nothing checked that the flat-swing settings give flat swing |
| round | coverage | medium | test | verified | fixed | `data/models/holyrood/backtest.py:549` | The old poll average's settings were unasserted |
| round | correctness | low | docs | verified | fixed | `data/models/holyrood/run_backtest.py:203` | Hid that the newer average did worse in 2026 |
| round | correctness | low | defect | verified | fixed | `data/models/holyrood/run_backtest.py:371` | Two or more unsized polls printed as none (also raised by docs and coverage) |
| round | coverage | low | test | verified | fixed | `data/models/holyrood/backtest.py:413` | UKIP, RISE and SSP joining Others untested |
| round | coverage | low | test | verified | fixed | `data/models/holyrood/backtest.py:459` | List averages from actual votes unasserted |
| round | coverage | low | test | verified | fixed | `data/models/holyrood/backtest.py:306` | Seat and region mismatch error uncovered |
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_backtest.py:338` | An unwritable output path was untested |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1438` | Docstring omitted the poll averages input |
| round | correctness | low | docs | dropped | - | `data/inputs/holyrood/holyrood-2026-polls.json` | No page revision - dropped: taken from stored polls, address and date are recorded |
| re-check | docs | low | docs | verified | fixed | `data/docs/models.md:564` | "Nothing is fitted to it" reads as if the score were out of sample |
| re-check | coverage | low | test | verified | fixed | `data/models/holyrood/run_backtest.py:226` | The actual-votes side of the flat-swing gap is untested |
| re-check | coverage | low | test | verified | fixed | `data/models/holyrood/run_backtest.py:217` | "None was missed." is unasserted |
| re-check | coverage | low | docs | dropped | - | `data/models/holyrood/run_backtest.py:595` | Fixed text "45% above" - dropped: correct, and the region test would prompt a look |

## piece 7 · 2026-12-29 · Put constituencies in their right regions

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_inputs.py:43` | Stored winners were never checked against the votes |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:180` | "List votes" read as summed from constituency-ballot votes |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:185` | Unclear what to redo after a region change |
| round | coverage | low | test | dropped | - | `data/importers/results/holyrood/import_holyrood_elections.py:342` | No test of a no-difference preview - dropped: exact difference counts already cover it |
| round | correctness | low | docs | dropped | - | `data/inputs/holyrood/holyrood-2021-list.json` | 2011, 2016 and 2021 winners by region use the old regions - dropped: outside this piece and never read |
| re-check | docs | low | docs | verified | fixed | `data/docs/database.md:185` | The redo sentence leaves out `seats` in the 2026 list file |
| manual | user | - | change | verified | fixed | `data/importers/results/holyrood/import_holyrood_elections.py` | Show Chris Hanretty's credit under the map for the recast 2021 result |
| re-check | coverage | low | test | verified | open | `data/importers/results/holyrood/import_holyrood_elections.py:374` | No test of the note for a recast stored with no votes |
| re-check | docs | low | docs | verified | open | `data/docs/database.md:185` | No command shown to re-import 2026 after a region change |

## piece 8 · 2026-12-29 · Store and export the ranges

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | medium | defect | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:2158` | A manual-shares run or a range past the last poll blocks later ordinary runs from refreshing the files, and nothing says how to recover |
| round | correctness | low | defect | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:2158` | The older-date rule only looks at the run's own map |
| round | correctness | low | defect | dropped | - | `data/models/holyrood/run_holyrood_uns_model.py:1875` | A stopped range does not write the files - dropped: intended, and the run fails visibly |
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_uncertainty.py` | Chances on the wrong constituency would pass |
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_uncertainty.py:1156` | Stored list-vote ranges checked for keys only |
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_uncertainty.py` | No test that a range prints its ranges for the last date |
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_uncertainty.py` | No test that a stopped range leaves the files alone |
| round | docs | medium | docs | verified | fixed | `data/docs/database.md:195` | "This result" now reads as 2026, and the 2021 import is missing after a region change |
| round | docs | low | docs | verified | fixed | `electionmaps/data/map-modes.md:174` | Ranges seat total given as 650 only |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:388` | "Every stored run" is in the trends file, though unchanged runs are collapsed |
| round | docs | low | docs | verified | fixed | `data/docs/export.md:111` | Older-date exception missing from two descriptions |
| re-check | correctness | low | defect | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:2169` | The refresh advice cannot be combined with `--poll-shares` |
| re-check | correctness | low | defect | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:2169` | A far-future manual run blocks the files and the advised run fails |
| re-check | docs | low | docs | verified | fixed | `data/docs/database.md:186` | Region-change steps leave out moving the stored seats |
| re-check | docs | low | docs | verified | open | `data/docs/models.md:419` | The console list shows 30 runs, so an older mistaken run needs Show All |

## piece 9 · 2026-12-29 · Console: results, error budget, history and simulations

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:1804` | A failed raw-file write also holds back the prediction files, and the error did not say so |
| round | correctness | low | defect | verified | fixed | `data/console/shared/model_outputs.py:236` | With no trends file, the outputs chart mixed the ballots and counted list votes once per list seat |
| round | correctness | low | defect | verified | fixed | `data/console/shared/range_run.py:381` | When every date of a range failed, the note still named a last date that worked |
| round | correctness | low | defect | verified | fixed | `data/console/templates/uncertainty_results.html:112` | A run with regional detail but no stored list count said nothing |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_holyrood_uncertainty.py` | One simulation's national table not asserted |
| round | coverage | low | test | verified | fixed | `data/tests/test_two_ballot_replay.py` | A tampered list vote not tested |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_holyrood_uncertainty.py` | A wrong stored list count not tested through the page |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_uncertainty_runs.py` | No test that Westminster omits runs without ranges and list columns |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_holyrood_uncertainty.py` | Changed and unchanged constituencies not asserted |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:391` | A range was said to write the raw file under the same rule as the prediction files |
| round | docs | low | docs | verified | fixed | `data/console/shared/outputs_routes.py:5` | Docstring left out what now differs by section |
| re-check | coverage | low | test | verified | fixed | `data/console/templates/uncertainty_results.html:112` | No test that the "not stored" note is absent on a normal run |
| re-check | coverage | low | cleanup | verified | fixed | `data/console/shared/range_run.py:378` | When every date fails the page reads "0 worked and were saved" |
| re-check | verify | low | test | noticed | fixed | `data/tests/test_console_holyrood_uncertainty.py:596` | The list-count assertion is also a substring of the "not stored" note |
| manual | user | low | cleanup | verified | fixed | `data/console/shared/range_run.py:374` | Phil approved the commit with the three open findings fixed first ("Pages fine, commit") |
| re-check | coverage | low | cleanup | noticed | accepted | `data/console/shared/range_run.py:375` | A single success reads "1 worked and were saved", as it already did before this piece |

## piece 10 · 2026-12-29 · The site: ranges, shading and tracker

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/models/support/trends.py:344` | No test that a party standing only in constituencies has a list share of 0 |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:89` | The list of what keeps a trend point did not name the list share |
| round | coverage | medium | cleanup | dropped | - | `electionmaps/data/map-modes.json:258` | Manifest not re-exported: deliberate, as the export into the repo is step L4 |
| manual | user | medium | defect | verified | fixed | `electionmapslogic/maps.css:804` | The region key covered the notes under the map ("key over credit bottom right") |
| manual | user | low | cleanup | verified | fixed | `electionmapslogic/features/polltracker-uncertainty.js:64` | The Seats note said Holyrood's seats were all "on the map" ("Fix both, then commit") |
| re-check | correctness | low | defect | verified | fixed | `electionmapslogic/maps.css:813` | The moved key could be cut off on the right at window widths of about 981 to 1175px |
| re-check | correctness | low | docs | verified | fixed | `electionmapslogic/features/polltracker-view.js:41` | Two comments still called the seat lines the map count |

## piece 11 · 2026-12-30 · Seat ranges for each ballot

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness, docs | low | defect | verified | fixed | `electionmapslogic/dom.js:188` | The note on close constituency contests also showed on the List tab |
| round | coverage | medium | test | verified | fixed | `data/console/shared/uncertainty/routes.py:150` | No test added a console row for a party with only a range by ballot |
| round | coverage | low | test | verified | fixed | `electionmapslogic/dom.js:1695` | No test that a seat popup replaces the region popup for later refreshes |
| round | coverage | low | test | verified | fixed | `data/tests/test_two_ballot.py:302` | The national list vote range was not compared with the simulations |
| round | docs | low | docs | verified | fixed | `electionmapslogic/features/predict-controller.js:235` | Comment named only the seat popup as re-rendered |
| re-check | correctness | low | cleanup | noticed | fixed | `electionmapslogic/uncertainty-view.js:29` | A comment line runs to about 130 characters |

## piece 12 · 2026-12-30 · The Predict 2031 page

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | medium | defect | verified | fixed | `electionmapslogic/features/predict.js:1178` | "Use current forecast" can show other seats than the forecast, and not through rounding: it works back from the forecast's final regional shares. Today's and the rehearsed forecast match exactly |
| round | coverage, correctness | medium | test | verified | fixed | `electionmapslogic/tests/predict.test.js:524` | The forecast's seats were not asserted after loading; a large-falls case waits on the decision above |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict.test.js:481` | Editing one ballot was tested for the constituency tab only |
| round | docs, correctness | low | docs | verified | fixed | `electionmapslogic/features/predict.js:1400` | A comment was left above unrelated code |
| round | docs | low | docs | verified | fixed | `electionmapslogic/dom.js:288` | A comment called the hidden forecast retired |
| round | coverage | low | docs | verified | fixed | `electionmapslogic/tests/predict.test.js:1481` | A comment quoted code that is gone |
| round | correctness | medium | defect | dropped | - | `electionmaps/data/results/holyrood-prediction.json` | The committed forecast is older than the seat rule: outside this change, replaced at L3 and L4 |
| round | coverage | low | defect | dropped | - | `electionmaps/data/results/holyrood-prediction.json` | Duplicate of the line above, with wrong figures |
| round | coverage | low | test | dropped | - | `data/tests/test_swing.py:416` | The loose check of `map-modes.json` is deliberate until the export |
| re-check | verify | low | test | noticed | fixed | plan, piece 13 | Go-live acceptance does not compare "Use current forecast" with the new forecast |

## piece 13 · 2026-12-31 · "Use current forecast" gives the forecast exactly

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | docs | medium | docs | verified | fixed | `data/console/templates/holyrood_output_detail.html:71` | The page said a list seat's number is only the order won |
| round | coverage | medium | test | verified | fixed | `data/export/export_elections.py:1119` | Swings on the current-simulation export were not asserted |
| round | coverage | medium | test | verified | fixed | `electionmapslogic/features/predict.js:967` | Emptying an aggregate-row cell under a loaded forecast was untested |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict-forecast.test.js:199` | The edited party's swing was not asserted after an aggregate edit |
| round | docs | low | docs | verified | fixed | `data/models/support/public_uncertainty.py:5` | The publish whitelist did not name the swings |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:121` | The module header left out `swings` |
| round | docs | low | docs | verified | fixed | `data/docs/console.md:194` | The table of Holyrood figures had no `swings` row |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/holyrood_uncertainty.py:411` | Stale list-seat sentence |
| round | docs | low | docs | verified | fixed | `electionmapslogic/features/predict.js:648` | `modelledPartyKeys` comment left out loaded forecasts |
| round | coverage | low | test | verified | fixed | `electionmapslogic/features/predict.js:673` | No case for every party at 0, or for the console preview's swings line and size |
| round | correctness | low | cleanup | verified | fixed | `electionmapslogic/features/predict.js:1138` | Edited comment lines ran past 100 columns |
| round | correctness | low | cleanup | dropped | - | `electionmaps/data/map-modes.json` | The manifest lacks Holyrood's seat rule: the export that turns the page on brings it |
| re-check | correctness | trivial | docs | verified | fixed | `data/tests/test_console_holyrood_uncertainty.py:475` | A test comment still calls a list seat's number only an order |
| re-check | correctness | trivial | cleanup | verified | fixed | `data/tests/test_forecast_swings.py:6` | A docstring line is 101 columns |
| manual | user | trivial | docs | verified | fixed | `data/tests/test_console_holyrood_uncertainty.py:475` | Phil asked for both wording findings fixed before the commit ("Fix both, then commit") |
| manual | user | trivial | cleanup | verified | fixed | `data/tests/test_forecast_swings.py:6` | The same, for the over-long docstring line |

## piece 14 · 2027-01-01 · Go live

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/tests/test_export_manifest.py:381` | Nothing compared the committed manifest with the shell, so a missed re-export could pass |
| round | correctness | low | defect | dropped | - | `electionmapslogic/dom.js:1906` | Past result pages mark list gains by slot name (outside this change; the forecast is right) |
| round | verify | low | defect | noticed | accepted | `electionmapslogic/state.js:807` | On past results the gains-only filter compares list seats by slot name: 2026 marks 41 against 24 real gains, 2021 7 against 5, 2016 40 against 18 |

## piece 15 · 2027-01-01 · The 2026 result matches the official figures

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | docs | medium | docs | verified | fixed | `data/inputs/holyrood/holyrood-2026-sources.json:2` | The file called every total official; none was found for Mid Scotland and Fife's |
| round | coverage | low | test | verified | fixed | `data/tests/test_holyrood_2026_official_figures.py:80` | Nothing pinned the West Scotland figures chosen over the official spreadsheet |
| round | docs | low | docs | verified | fixed | `data/docs/database.md:176` | The re-import steps did not say the site is unchanged until a rerun and an export |
| round | coverage | medium | test | dropped | - | `data/tests/test_holyrood_2026_official_figures.py:118` | Winners and seat totals unpinned (`test_holyrood_inputs.py` already pins them) |
| round | docs | low | docs | dropped | - | `data/inputs/holyrood/holyrood-2026-sources.json:10` | Jim Halfpenny's name not from Wikipedia (it was; only the figure was missing) |
| re-check | docs | low | docs | verified | fixed | `data/inputs/holyrood/holyrood-2026-sources.json` (`regions.source.method`) | The stated rule omits that Mid Scotland and Fife's Advance UK figure is from Wikipedia |
| re-check | docs | low | docs | verified | fixed | `data/docs/database.md:172` | "official figures" and "official sources disagree" overstate that one figure |
| re-check | docs | low | docs | verified | fixed | `data/tests/test_holyrood_2026_official_figures.py` | `..._where_official_sources_disagree` covers a choice that is not between official sources |
| re-check | verify | low | docs | noticed | fixed | `data/tests/test_holyrood_2026_official_figures.py` | `..._adds_up_to_its_official_total`: one region's total is not official |
| manual | user | low | docs | verified | fixed | `data/inputs/holyrood/holyrood-2026-sources.json` | Phil's yes to L5 also covered fixing the four wording findings: the list rule names its exception |
| manual | user | low | docs | verified | fixed | `data/docs/database.md` | The same: "official" no longer covers the one figure with no official source |
| manual | user | low | docs | verified | fixed | `data/tests/test_holyrood_2026_official_figures.py` | The same: two tests renamed (`..._where_sources_disagree`, `..._to_its_recorded_total`) |

## piece 16 · 2027-01-01 · Credits for the Holyrood elections

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/tests/test_export_manifest.py` | No test that every Holyrood entry of the committed menu has its line |
| round | docs | medium | docs | verified | fixed | `data/docs/export.md:126` | The export selections that refresh the forecast's line were misstated, there and in `map-modes.md` (correctness raised it too) |
| round | coverage | low | test | verified | fixed | `data/tests/test_export_sections.py` | No test ran `--content forecast`, which refreshes the line |
| round | docs | low | cleanup | verified | fixed | `data/tests/test_credits_page.py:132` | A test name said the page covers no other maps |
| round | correctness | low | test | dropped | - | `data/tests/test_credits_page.py` | The line-against-page check matches substrings (each entry's full text and links are pinned elsewhere) |

## review 01 · 2027-01-01

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:2455` | The latest-poll note on the page shows the internal label "Ipsos (Holyrood list)" |
| round | correctness | low | defect | verified | fixed | `data/console/shared/uncertainty/explorer.py:95` | The single-simulation page never says "Not standing": Holyrood sets `polling_exclusion` on national rows only |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:10` | The header says the poll import route runs the model |
| round | docs | low | docs | verified | fixed | `data/models/holyrood/run_holyrood_uns_model.py:155` | The usage comment leaves out the stored run, the ranges and the trends |
| round | common-mistakes | low | cleanup | verified | fixed | `data/models/support/trends.py:143` | The list-seat pattern is written twice |
| round | coverage | low | test | verified | fixed | `data/console/shared/uncertainty/routes.py:277` | Reversed or malformed history dates untested |
| round | coverage | low | test | verified | fixed | `data/models/support/two_ballot_replay.py:216` | A changed shared `REPLAY_VERSION` untested |
| round | coverage | low | test | verified | fixed | `data/models/support/two_ballot_replay.py:231` | The two-ballot fingerprint check never fires in a test |
| round | verify | low | docs | noticed | fixed | `data/models/holyrood/run_holyrood_uns_model.py:145` | The header says the console always exports after a run; only when "export when done" is ticked and it is not a dry run |
| manual | user | low | defect | noticed | fixed | `electionmaps/data/results/holyrood-prediction-meta.json:1` | The committed poll note still had the internal label; corrected to the text the next run would write |
| re-check | common-mistakes | low | cleanup | verified | accepted | `data/models/holyrood/run_holyrood_uns_model.py:360` | The ballot labels are written by the importer and matched again by the model's pattern, linked only by a comment (importer tests pin both strings) |
| re-check | common-mistakes | low | cleanup | dropped | - | `data/models/holyrood/run_holyrood_uns_model.py:356` | A second "List N" pattern extracts the seat number; not the duplicate reported, and unchanged |
