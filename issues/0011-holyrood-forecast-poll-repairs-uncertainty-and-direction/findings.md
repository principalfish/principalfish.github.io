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
