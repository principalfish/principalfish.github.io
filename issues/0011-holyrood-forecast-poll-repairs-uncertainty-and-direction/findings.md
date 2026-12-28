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
