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
