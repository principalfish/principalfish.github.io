# Findings: rethink-seat-projection-and-poll-error-models

## piece 1 · 2026-12-27 · Backtest harness and frozen baseline

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | high | defect | verified | fixed | `data/models/westminster/backtest.py` | 2019 Ipsos polls read with the 2017 London layout, giving a nonsense Wales |
| round | correctness | medium | defect | verified | fixed | `data/models/westminster/backtest.py` | A clamp at zero hid a derived area going negative |
| round | correctness | low | defect | verified | fixed | `data/tests/fixtures/westminster_backtest/polls_2017.csv` | Poll 221's area rows are shifted |
| round | correctness | low | defect | verified | fixed | `data/models/westminster/backtest.py` | Missing settings defaulted silently despite the docstring |
| round | coverage | medium | test | verified | fixed | `data/tests/test_westminster_backtest.py` | ICM and Ipsos derivations pinned only by snapshots |
| round | coverage | medium | test | verified | fixed | `data/tests/test_westminster_backtest.py` | Area swing and Great Britain row never asserted |
| round | coverage | medium | test | verified | fixed | `data/tests/test_westminster_backtest.py` | Ten-pair totals never computed in a test |
| round | coverage | low | test | verified | fixed | `data/tests/test_westminster_backtest.py` | Default (current settings) run untested |
| round | coverage | low | test | verified | fixed | `data/tests/test_westminster_backtest.py` | All-zero area and uncovered region untested |
| round | coverage | low | test | verified | fixed | `data/tests/test_westminster_backtest.py` | Seat changing region untested |
| round | coverage | low | test | verified | fixed | `data/tests/test_westminster_backtest.py` | 1,000-person assumption untested |
| round | docs | low | docs | verified | fixed | `data/docs/models.md` | Wrong seed range for the 2017 Conservative range |
| round | docs | low | docs | verified | fixed | `data/docs/models.md` | Figures that would go stale not tied to the frozen model |
| round | docs | low | docs | verified | fixed | `data/README.md` | Index line omitted the backtest |
| re-check | coverage | low | test | - | fixed | `data/tests/test_westminster_backtest.py` | Clamp of a swung region at zero not asserted (added inline, not re-verified) |
| re-check | coverage | low | test | - | fixed | `data/tests/test_westminster_backtest.py` | Column order of the report not asserted (added inline, not re-verified) |

## piece 2 · 2026-12-27 · One swing rule in one place

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/models/westminster/westminster_validation.py:299` | `residual_coverage` asserted by no test, so a dropped lambda term would pass |

