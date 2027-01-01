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
