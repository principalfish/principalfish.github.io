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

## piece 3 · 2026-12-27 · Falling parties lose in proportion to the size of their fall

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/models/support/monte_carlo.py:1084` | Nothing pinned that the lambda threshold leaves the fall rule on |
| round | correctness | medium | defect | verified | accepted | `data/models/support/swing.py:88` | A bigger fall can raise a weak seat's share: a property of the planned rule, documented |
| round | docs | low | docs | verified | fixed | `data/console/templates/uncertainty_simulation.html:46` | Named only lambda as changing the seat blend |
| round | docs | low | docs | verified | fixed | `data/console/templates/uncertainty_validation.html:113` | Column headed "Uniform swing" now includes the fall rule |
| round | correctness | low | docs | verified | fixed | `data/models/support/swing.py:14` | Docstring said all callers share the rule |
| round | docs | low | docs | verified | fixed | `data/models/support/calibration.py:16` | p-hat described as the engine's projection |
| round | docs | low | docs | verified | fixed | `data/models/support/swing.py:47` | Small-party mask description applied to lambda only |
| round | coverage | low | test | verified | fixed | `data/models/support/monte_carlo.py:275` | Overflow in a fall-rule-only cell untested |
| round | correctness | low | cleanup | verified | fixed | `data/models/westminster/westminster_validation_inputs.py:199` | Loaded mask left writable |
| round | correctness | low | cleanup | verified | fixed | `data/models/westminster/westminster_uncertainty.py:208` | Overlong lines |
| round | docs | medium | docs | dropped | - | `data/models/westminster/uncertainty_validation_report.json` | Stale config hash — dropped: the page already warns, later pieces change the config, and regenerating reads the live database |
| round | docs | low | docs | dropped | - | `data/models/support/monte_carlo.py:3` | Module summary omits the rule — dropped: still true, full rule given below |
| round | docs | low | docs | dropped | - | `data/models/westminster/run_uns_model.py:159` | "Legacy deterministic" wording — dropped: not wrong |
| round | docs | low | docs | dropped | - | `electionmaps/data/map-modes.md:177` | "Uniform-swing projection" — dropped: outside this piece, piece 8 rewrites it |
| round | docs | low | docs | noticed | open | `plan.md` piece 9 | No piece regenerates the validation report |
| re-check | correctness | low | docs | - | fixed | `data/docs/models.md:220` | Rounding slip, 1.87 for 1.875 (fixed inline) |

## piece 4 · 2026-12-27 · A swing-type draw for each party

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/models/westminster/westminster_validation.py:177` | Large-fall rule untested in historical validation |
| round | correctness | low | defect | verified | fixed | `data/models/westminster/validate_westminster_uncertainty.py:112` | Report identity did not hash the swing-type cases it reads |
| round | correctness | low | docs | verified | fixed | `data/docs/westminster-uncertainty.md:88` | "Centred on the rule" untrue after the clamp |
| round | docs | low | docs | verified | fixed | `data/console/templates/uncertainty_simulation.html` | Page showed a lambda for parties that get none |
| round | correctness | low | docs | verified | fixed | `data/docs/westminster-uncertainty.md` | Two case values rounded twice |
| round | correctness | low | defect | verified | fixed | `data/models/westminster/fit_swing_types.py` | Refit suggestion did not apply the engine's clamp |
| round | coverage | low | test | verified | fixed | `data/models/westminster/fit_swing_types.py:211` | National-miss removal untested |
| round | coverage | low | test | verified | fixed | `data/tests/test_calibrate_uncertainty.py` | Committed cases never checked without the local file |
| round | coverage | low | test | verified | fixed | `data/console/westminster/uncertainty/explorer_data.py:242` | Per-party swing-type means unasserted |
| round | coverage | low | test | verified | fixed | `data/console/templates/uncertainty_simulation.html:39` | Draw and lambda cells unasserted |
| round | coverage | low | test | verified | fixed | `data/console/templates/uncertainty_validation.html:29` | Spread sentences unasserted |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:304` | Present tense for ranges that can no longer be run |
| re-check | correctness | low | test | - | fixed | `data/tests/test_westminster_validation.py` | Overwrite refusal for the calibration report untested (optional; added inline) |

## piece 5 · 2026-12-27 · Undo the flattening of regional crossbreaks

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/models/westminster/backtest.py:806` | Copied-areas variant never run through scoring |
| round | coverage | low | test | verified | fixed | `data/tests/test_westminster_uncertainty_integration.py:636` | A hard-coded 0.82 would have passed |
| round | correctness | low | defect | verified | fixed | `data/models/support/monte_carlo.py:461` | A party could be stretched below the polled threshold and lose its polling error |
| round | docs | low | docs | verified | fixed | `data/models/support/monte_carlo.py:180` | Corrected average still called the crossbreak average |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:355` | "The live importers" read as all of them |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:270` | Did not say --no-uncertainty runs are corrected |
| round | correctness | low | cleanup | dropped | - | `data/models/westminster/run_uns_model.py:1737` | Unstretched parties passed twice — dropped: existing idiom with one source |
| re-check | docs | low | docs | - | fixed | `data/models/support/uncertainty.py:102` | `min_polled_share` did not say the as-polled share decides (fixed inline) |
| re-check | correctness | low | cleanup | - | fixed | `data/models/support/monte_carlo.py:343` | Overlong docstring lines (fixed inline) |
| re-check | correctness | low | test | - | fixed | `data/tests/test_westminster_uncertainty_integration.py` | Only one direction of the threshold tested (added inline) |

----
## piece 11 · 2026-12-27 · Give each region its area's swing

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `data/models/westminster/poll_areas.py:37` | Partly published areas are not recognised (limit now stated) |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:295` | "As polled" was ambiguous after area swings |
| round | docs | low | docs | verified | fixed | `data/console/templates/uncertainty_budget.html:49` | Two averages read as conflicting figures |
| round | coverage | low | test | verified | fixed | `data/models/westminster/run_uns_model.py:1054` | `area_share` not asserted None outside an area |
| round | coverage | low | test | verified | fixed | `data/models/westminster/westminster_uncertainty.py:118` | Published-average weighting tested with one poll only |
| round | correctness | low | - | dropped | - | `data/models/westminster/poll_areas.py:140` | Positive share above the area's start — dropped: the plan's formula |
| round | correctness | low | - | dropped | - | `data/models/westminster/run_uns_model.py:845` | `aggregate_poll_shares` differs — dropped: test-only before this change |
| round | coverage | low | test | dropped | - | `data/tests/test_regional_correction.py:104` | `distances_in` untested — dropped: backtest seat counts pin it |
| re-check | correctness | low | docs | - | fixed | `data/docs/models.md` | "South" plus "East of England" case missing (fixed inline) |
| re-check | docs | low | docs | - | fixed | `data/models/westminster/regional_correction.py` | "Left as polled" after area swings (fixed inline) |
| re-check | docs | low | docs | - | fixed | `data/tests/test_westminster_uncertainty_integration.py:796` | Docstring said "as polled" (fixed inline) |

----
## piece 6 · 2026-12-27 · A steadier, faster poll average

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/tests/test_westminster_model.py:3038` | Automatic window never tested with a past as-of date |
| round | correctness | low | defect | verified | fixed | `data/models/westminster/poll_average.py:238` | Explicit half-life broke the tracker line falsely |
| round | correctness | low | defect | verified | fixed | `data/models/support/cli.py:67` | Huge half-life raised a raw OverflowError |
| round | correctness | low | defect | verified | fixed | `data/console/forms.py:28` | Omitted form fields were rejected |
| round | coverage | low | test | verified | fixed | `data/tests/test_westminster_backtest.py:345` | Totals not tied to the campaigns |
| round | coverage | low | test | verified | fixed | `data/models/westminster/run_uns_model.py:1163` | Relative weights under the cap untested |
| round | correctness | low | docs | verified | fixed | `data/console/westminster/model.py:123` | Help said the automatic window was 60 days |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:56` | Candidate window wrong for automatic runs |
| round | docs | low | docs | verified | fixed | `data/models/westminster/run_uns_model.py:2109` | "Preserved window" stale |
| round | docs | low | docs | verified | fixed | `data/models/support/trends.py:21` | Identity omitted poll averaging |
| round | docs | low | docs | verified | fixed | `electionmapslogic/features/polltracker.js:178` | Same stale comment |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:231` | Runs without uncertainty store no settings |
| round | docs | low | docs | verified | fixed | `data/docs/models.md:227` | 21-day minimum omitted |
| round | coverage | low | test | dropped | - | `data/models/support/cli.py:70` | Uncovered raise — dropped: unreachable |
| round | coverage | low | test | dropped | - | `data/models/westminster/run_uns_model.py:2289` | Error wrapper untested — dropped: thin wrapper |
| re-check | coverage | medium | test | - | fixed | `data/models/westminster/run_uns_model.py` | Nothing tested that the command line marks values automatic |
| re-check | coverage | low | test | - | fixed | `data/console/templates/uncertainty_budget.html` | New unshortened half-life texts not asserted |
| re-check | docs | low | docs | - | fixed | `data/models/westminster/run_uns_model.py:181` | `is_half_life_explicit` docstring incomplete (fixed inline) |

----
## piece 7 · 2026-12-27 · Fix the Westminster poll importers, with a repair script

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | medium | defect | verified | fixed | `data/scripts/repair_westminster_polls.py:384` | Eight Survation polls with the same fault not listed |
| round | correctness | medium | defect | verified | fixed | `data/importers/polls/westminster/ipsos_import.py:722` | Ipsos national figures not the published headline |
| round | coverage | medium | test | verified | fixed | `data/scripts/repair_westminster_polls.py:210` | Ipsos reader never run |
| round | coverage | medium | test | verified | fixed | `data/scripts/repair_westminster_polls.py:246` | BMG and More in Common readers never run |
| round | coverage | medium | test | verified | fixed | `data/tests/test_bmg_research_import.py` | Regional summing unasserted |
| round | correctness | low | defect | verified | fixed | `data/importers/polls/westminster/bmg_research_import.py:910` | A repeated label doubled (four importers) |
| round | correctness | low | docs | verified | fixed | `data/docs/database.md` | `--apply` downloads again, not stated |
| round | correctness | low | cleanup | verified | fixed | `data/scripts/repair_westminster_polls.py:624` | "Opened read-only" printed under `--apply` |
| round | docs | low | docs | verified | fixed | `data/importers/polls/sanity.py:1` | Header said regional only |
| round | coverage | low | test | verified | fixed | `yougov_import.py:319`, `ipsos_import.py:643` | Two raises untested |
| round | coverage | low | test | verified | fixed | `data/scripts/repair_westminster_polls.py:509` | Unchanged outcomes untested |
| round | correctness | low | defect | dropped | - | `data/scripts/repair_westminster_polls.py:669` | Exit code with unrepaired polls — dropped: 252 would always fail it; failures are printed |
| round | verifier | low | defect | verified | fixed | `data/scripts/repair_westminster_polls.py:384` | Repaired 175 read as NOT REPAIRED on a rerun |
| round | verifier | low | defect | verified | fixed | `data/importers/polls/westminster/survation_import.py:38` | Yorkshire zeros in five polls: a missed header spelling |
| re-check | docs | low | docs | - | fixed | `data/docs/database.md:85` | Known-faulty polls and `--poll` not described (fixed inline) |
| re-check | coverage | low | test | - | fixed | `data/importers/polls/westminster/ipsos_import.py:734` | Regional table without counts untested (added inline) |

----
## piece 8 · 2026-12-27 · The page: map count with ranges always shown

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | - | fixed | `electionmapslogic/uncertainty.js:68` | A file with no usable ranges was no longer tested |
| round | coverage | low | test | - | fixed | `electionmapslogic/tests/polltracker-view.test.js` | Seat lines compared as sets, so order was unchecked |
| round | correctness | low | cleanup | - | fixed | `electionmapslogic/dom.js` | Comment left badly wrapped |
| round | correctness | low | defect | - | accepted | `electionmapslogic/features/polltracker-view.js:295` | Unsmoothed line can leave the smoothed band — smoothing is older and disclosed; put to Phil |
| manual | - | - | change | - | fixed | `electionmapslogic/state.js` | Drop the seat total from the first line |

----
## piece 12 · 2026-12-27 · Rerun the model over a date range from the console

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `data/console/westminster/range_run.py:350` | A run could be confirmed from an out-of-date preview |
| round | correctness | low | defect | verified | fixed | `data/console/westminster/range_run.py:269` | A failed date may have been saved |
| round | correctness | low | defect | verified | fixed | `data/console/westminster/range_run.py:269` | Stale trends file missing from the summary |
| round | security | low | defect | verified | fixed | `data/console/forms.py` | No earliest start date |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_range_run.py` | A run with no identity untested |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_range_run.py` | Unreadable stored summary untested |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_range_run.py` | Overwrite warning unasserted |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_range_run.py` | Unbroken range tested only with breaks on both sides |
| round | coverage | low | test | verified | fixed | `data/tests/test_console_range_run.py` | Infinite half-life untested |
| round | correctness | low | docs | verified | fixed | `data/console/templates/range_run_preview.html` | Stopping the console described too strongly |
| round | docs | low | docs | verified | fixed | `data/console/shared/model_job.py:1` | Docstring omitted the new page |
| round | correctness | low | cleanup | verified | fixed | `data/models/westminster/poll_average.py:237` | Window logic repeated |
| re-check | correctness | low | test | - | fixed | `data/console/forms.py:28` | First date and baseline election not tied (test added inline) |
| re-check | correctness | low | docs | - | fixed | `data/docs/console.md` | Unwrapped line (fixed inline) |
| re-check | coverage | low | test | - | accepted | `data/console/westminster/range_run.py:400` | Nothing pins that a dry run skips the re-check — harmless either way |

----
## piece 13 · 2026-12-27 · Repair two Find Out Now polls and list four to remove

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | docs | medium | docs | verified | fixed | `data/scripts/repair_westminster_polls.py:4`, `data/docs/database.md:89` | "Aren't voting-intention polls" was false for three |
| round | docs | medium | docs | verified | fixed | `data/scripts/repair_westminster_polls.py:75` | Printed removal reasons omitted what is wrong |
| round | correctness | low | test | verified | fixed | `data/tests/test_lord_ashcroft_import.py:2037` | New test took another test's asserts |
| round | correctness | low | docs | verified | fixed | `data/importers/polls/sanity.py:131` | Comment on the floor overclaimed |
| round | correctness | low | cleanup | verified | fixed | `data/scripts/repair_westminster_polls.py:787` | A mismatch stopped `--apply` only after every download |
| round | correctness | low | docs | verified | fixed | `bmg_research_import.py:848`, `survation_import.py:667` | `Raises:` omitted the refusal |
| round | coverage | low | test | verified | fixed | `data/scripts/repair_westminster_polls.py:701` | Changed-URL safeguard untested |
| re-check | correctness | low | docs | - | fixed | `more_in_common_import.py`, `opinium_import.py` | Same `Raises:` gap (fixed inline) |

## review 01 · 2026-12-28 · Whole branch

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `data/models/westminster/run_uns_model.py:602` | A date-range run never writes the latest-poll metadata, so the footer note can be stale |
| round | docs | low | docs | verified | fixed | `data/models/westminster/calibrate_uncertainty.py:720` | "As the engine projects" is no longer true |
| round | common-mistakes | low | test | verified | fixed | `data/console/westminster/range_run.py:247`, `model.py:288` | No test submits a window of 0 |
| round | common-mistakes | low | test | verified | fixed | `data/tests/test_repair_westminster_polls_script.py:634` | An AssertionError would be swallowed by a broad except |
| round | common-mistakes | low | cleanup | verified | fixed | `data/models/westminster/run_backtest.py:60` | `--regional-spread` returns before the `try` |
| round | other | low | docs | noticed | fixed | `data/scripts/repair_westminster_polls.py:7` | Pollsters without a reader are skipped silently |
| round | correctness | low | defect | dropped | - | `data/scripts/repair_westminster_polls.py:326` | Focaldata 219 and 220 never listed — dropped: known and outside the piece |
| round | coverage | low | test | dropped | - | `electionmapslogic/state.js:1171` | Singular "seat" untested — dropped: cannot happen in Westminster |
| round | coverage | low | test | dropped | - | `electionmapslogic/tests/vote-totals-view.test.js:322` | No Holyrood table fixture — dropped: path already tested |
| round | common-mistakes | low | cleanup | dropped | - | `data/models/support/public_uncertainty.py:259` | Unread values still published — dropped: deliberate and documented |
| re-check | docs | medium | docs | verified | fixed | `data/docs/models.md:138` | Says UK range runs never publish the snapshot files |
| re-check | coverage | low | test | verified | fixed | `data/models/westminster/run_uns_model.py:562` | Up-front metadata path check untested |
| re-check | docs | low | docs | verified | fixed | `data/models/westminster/run_uns_model.py:541` | Docstring omits two cases where nothing is written |
| re-check | coverage | low | test | verified | fixed | `data/models/westminster/run_uns_model.py:627` | No test that a stopped run leaves the metadata alone |
| re-check | docs | low | docs | verified | fixed | `data/console/templates/range_run_preview.html:30` | Overwrite warning names only the trends file |
| round | docs | low | docs | verified | fixed | `electionmapslogic/maps.css:1241` | Follow-ups: the footer comment left out the new Seats note |
| manual | user | - | - | - | fixed | `electionmapslogic/uncertainty-view.js` | Phil: a short line at the bottom explaining lopsided seat ranges |

## piece 14 · 2026-12-28 · The poll tracker shows Seats, Votes or Chances, one at a time

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `electionmapslogic/features/polltracker-view.js:733` | A view chosen while the data loads was lost |
| round | coverage | low | test | verified | fixed | `electionmapslogic/features/polltracker-view.js:495` | No test covered the % on the axis labels |
| round | coverage | medium | test | dropped | - | `electionmapslogic/features/polltracker-view.js:171` | Chances' line breaks untested — dropped: an existing test fails without that code |

## piece 10 · 2026-12-28 · Shade the map by how sure each seat is

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | correctness | low | defect | verified | fixed | `electionmapslogic/dom.js:2587` | The legend's party colours ignored the filter |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/dom-certainty.test.js` | No test of which parties the legend shows, or in what order |
| round | correctness | low | docs | verified | fixed | `electionmapslogic/uncertainty.js:93` | Comment wrong for Others, whose palest step is close to the filter grey |
| re-check | correctness | low | defect | noted | open | `electionmapslogic/dom.js:2589` | The legend would count uncalled seats; none exist in a saved prediction (all 650 seats have a winner), so it cannot show today |

## piece 15 and page tweaks · 2026-12-28 · The own-prediction page follows the forecast's rule; tracker radios, latest poll line, Beta line, numpy types

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | low | test | verified | fixed | `data/tests/test_swing.py:262` | Thresholds were checked in the shell manifest only, not the generated one |
| round | coverage | low | test | verified | fixed | `data/tests/test_swing.py:262` | Nothing asserted that only Westminster has the rule |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict.test.js` | Expanding England was untested with the rule on |
| round | correctness | nit | docs | verified | fixed | `electionmapslogic/features/polltracker-view.js:49` | Comment line not re-wrapped |
| round | security | low | defect | dropped | - | `electionmapslogic/features/predict.js:914` | A hand-made link with a null entry throws — dropped: older code, now L3 in `analysis/predict-page-audit.md` |

## piece 16 · 2026-12-28 · Five faults on the prediction page

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `electionmapslogic/features/predict.js` | No test that an England row over 100 only through rounding is accepted |
| round | security | low | defect | verified | fixed | `electionmapslogic/features/predict.js` | A hand-made link with a malformed entry stopped the page loading (audit L3) |
| round | correctness | low | defect | verified | open | `electionmapslogic/features/predict.js` | Show regions can move the map when a cut to England is larger than a region's share; older behaviour, Phil's choice |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict-grid.test.js` | Scaling a region into 100 was untested through the grid |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict.test.js` | Re-entering the shown England figure over an over-100 region was untested |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict.test.js` | Emptying an England cell while the row stays over 100 was untested |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict.test.js` | Out-of-range exact shares in a link were untested |
| round | coverage | low | test | verified | fixed | `electionmapslogic/tests/predict.test.js` | Exact baseline not asserted when Senate specials or overrides load |
| round | correctness | low | docs | verified | fixed | `electionmapslogic/features/predict.js` | `setShare` comment missed the rounding exception |
| round | correctness | low | cleanup | verified | fixed | `electionmapslogic/features/predict.js` | Overlong comment line |
| round | security | low | defect | dropped | - | `electionmapslogic/features/predict-controller.js:134` | Senate tab change doesn't validate — dropped: Senate only, part of M4, GitHub issue 96 |
