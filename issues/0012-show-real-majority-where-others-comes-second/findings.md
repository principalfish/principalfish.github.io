# Findings: show-real-majority-where-others-comes-second

## piece 1 · 2027-01-01 · Export the real majority and runner-up

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/export/runner_up.py:88` | The "winner is the first row" condition was untested; deleting it left every test green |
| round | coverage | medium | test | verified | fixed | `data/export/export_elections.py:1641` | Nothing tested that other election types never get `m` and `ru` |
| round | correctness | low | defect | verified | fixed | `data/export/export_elections.py:1645` | `--dry-run --output-file` did not report a missing source file |
| round | docs | low | docs | verified | fixed | `data/docs/export.md:185` | Docs and the `runner_up_fields` docstring implied a warning when Others is a single candidate |
| round | docs | low | docs | verified | fixed | `data/export/runner_up.py:7` | Module docstring said every seat without the keys already has right party rows |
| re-check | correctness | - | cleanup | verified | fixed | `data/docs/export.md:189` | The reworded paragraph's last line is 124 characters, not wrapped like the rest |
| manual | user | - | cleanup | - | fixed | `data/docs/export.md:189` | Rewrap asked for with the approval |

## piece 2 · 2027-01-01 · Use them on the page

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `electionmapslogic/dom.js:1645` | The runner-up note in the Senate special block had no test |
| round | correctness | low | defect | dropped | - | `electionmapslogic/state.js:757` | The note's vote count would be too high where the winner's total is merged — dropped: only the US could produce it, which is a separate issue, and no file has `ru` there |
| re-check | coverage | low | test | verified | fixed | `electionmapslogic/tests/dom-uncalled.test.js:292` | Nit: the new fixture's `m: 320` is a majority the export rule could never produce |
| manual | user | - | test | - | fixed | `electionmapslogic/tests/dom-uncalled.test.js:292` | Test fixture fix asked for with the approval |

## piece 3 · 2027-01-01 · Show losses of parties that did not stand again

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/dom-historic-westminster.test.js:284` | The committed-page test only looked at the expected parties, so a stray loss row would pass and the 2005 case asserted nothing |
| round | coverage | low | test | dropped | - | `electionmapslogic/tests/vote-totals-view.test.js:543` | Only the region filter is tested — dropped: it takes the same path as the other filters, and the plan asks for a region filter |

## piece 4 · 2027-01-01 · Re-export the Westminster results

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|

## review 01 · 2027-01-02

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | common-mistakes | low | test | verified | fixed | `data/tests/test_runner_up.py:213` | Parametrized over the importer's `ELECTION_SPECS`, so a removed spec silently drops that year |
| round | coverage | low | test | verified | fixed | `data/export/export_elections.py:1648` | A general election the importer does not know is untested |
| round | docs | low | docs | verified | fixed | `data/README.md:24` | `inputs/` is said to be read only by the importers; the export reads it too |
| round | common-mistakes | low | cleanup | verified | fixed | `data/tests/runner_up_seats.py:9` | A mutable table shared by two test modules |
| round | coverage | low | cleanup | verified | fixed | `data/tests/test_runner_up.py:93` | Ten redundant tests in three files, about 81 lines |
| round | coverage | low | cleanup | dropped | - | `data/tests/test_export_manifest.py:1199` | Missing-source test called redundant — dropped: the only test of the check in single-election mode |
| round | coverage | low | cleanup | dropped | - | `electionmapslogic/tests/vote-totals-view.test.js:553` | Own-region test called redundant — dropped: the only table-level region check on a same-map comparison |
| round | coverage | low | cleanup | dropped | - | `electionmapslogic/tests/vote-totals-view.test.js:578` | Still-to-be-called test called redundant — dropped: the only test that an uncalled comparison seat is not kept |
| re-check | docs | low | docs | verified | fixed | `data/docs/export.md:183` | Only by-elections are said to use the candidates' own rows; a general election the importer does not know does too |
| re-check | coverage | low | test | verified | fixed | `data/tests/test_runner_up.py:170` | Nothing ties the literal years to `ELECTION_SPECS`, so a spec added later is not run |
| re-check | common-mistakes | low | test | verified | accepted | `data/export/runner_up.py` | No test pins the `next_id is not None` guard (from piece 1, not these fixes) |
