# Plan: rethink-seat-projection-and-poll-error-models

**Build model:** claude-opus-5-6 (statistical code with several copies of one rule and bit-for-bit parity tests; mistakes are quiet)

Paths are relative to the repo root. `RUN` = `data/models/westminster/run_uns_model.py`, `MC` = `data/models/support/monte_carlo.py`, `UNC` = `data/models/support/uncertainty.py`, `WU` = `data/models/westminster/westminster_uncertainty.py`, `EL` = `electionmapslogic`. Line numbers are from `master` at `63489017`.

## Context

### The problem

The Westminster model adds each region's poll swing flat to every seat (`project_seat_votes`, `RUN:1227`). Given the actual votes, that misallocates 110 seats for 2024 and 40 for 1997, against 4 to 22 in eight other elections. Falling parties lose more where they were strong: across 11 falls the change was 0.58 proportional on average (SD 0.46); across 9 rises, 0.08 (SD 0.28). The simulation uses one swing-type draw for all parties, centred on flat (`MC:960`). The evidence is in this folder's `direction.md`; the scripts are in `analysis/`.

### Settled decisions (from `decisions.md`)

- Westminster only. Holyrood and the US have their own model code and are later issues. Do not touch them.
- New branch from `master`. Issues 0003 and 0004 are not resumed or edited.
- Keep regional swing from poll crossbreaks; correct their flattening. The build tests three versions for the English regions: as now, stretched, part-way to the England figure. Scotland and Wales stay separate.
- A falling party loses partly in proportion to its strength, more so the bigger its fall. A rising party gains flat. A fixed blend of about 0.6 is the fallback.
- Swing-type uncertainty is drawn per party: falling parties around the rule's centre with a wide spread, rising parties around zero. The other error terms and their scales stay.
- Repair the poll average: the two importer faults, a limit on one pollster's share, a faster average as an election approaches.
- It stays a nowcast: "if an election were held today".
- The page leads with the map count, with each party's range always shown beside it. The "Show with modelled uncertainty" tickbox goes.
- Shading the map by how sure each seat is: a last, optional piece. Phil decides at the end.
- **Pass mark 1:** over ten past elections given the actual votes, the new rule misallocates fewer seats than today's, and is no worse on the eight ordinary ones (all but 1997 and 2024).
- **Pass mark 2:** on the real 2017, 2019 and 2024 campaign polls, the 90% ranges hold at least as often as today's (12 of 15).
- Central accuracy on those polls is reported, not gated.
- Every finding is reported with and without 2024.
- Every stored prediction is regenerated with the new model, overwriting the existing ones: a live step needing Phil's go-ahead and a backup at the time.
- No live step is implied by anything else: database writes, imports, model reruns, exports into the repo, publication.
- Planning and implementation decisions overnight on 2026-12-27 are delegated to the planner chat, which logs each in `overnight-briefing.md`. Anything really breaking pauses, including a failed pass mark.

### How the code fits together

- **Poll average:** `collect_poll_shares` (`RUN:884`, weights applied at `RUN:936-940`) then `compute_region_diffs` (`RUN:1102`). Window 60 days (`RUN:330`, `RUN:349`), half-life 15 (`RUN:306`); console defaults repeat them (`data/console/westminster/model.py:181-190`). A region and party with no crossbreak falls back to national swing (`RUN:1206-1209`).
- **Central projection:** `project_seat_votes` (`RUN:1227`): clamp `RUN:1288`, renormalise `RUN:1300`.
- **Simulation:** a separate copy, `project_seats_vectorised` (`MC:1021`), pinned bit for bit to the central one by `test_zero_error_projection_matches_project_seat_votes` (`data/tests/test_monte_carlo.py:168`).
- **The same rule is written five times:** `RUN:1227`; `MC:467` and `MC:1021`; calibration's `_seat_swing` (`:740`) and `predicted_shares` (`:550`); `_conditional_draws` (`westminster_validation.py:144`); `seat_decomposition` (`explorer_data.py:279`).
- **Config:** `UncertaintyConfig` (`UNC:60`), `data/models/westminster/uncertainty_config.json`, hashed by `config_hash` (`MC:1559`). A new field needs a `PARAMETER_NOTES` entry (calibration.py:96), changes the hash and makes the saved `.npz` replay file unreadable until `REPLAY_VERSION` is bumped.
- **Stored runs:** 901 daily runs, 2024-07-05 to 2026-12-22, all simulated under one config hash. The tracker line breaks where the hash changes, so all must be regenerated together.
- **Page:** the Seats cell is `renderVoteTotals` (`EL/dom.js:716`, mean substituted at `:775`). Per-seat and national simulation data load whether or not the tickbox is ticked.

### Constraints

- Never write to the live database. Read it only through SQLite `mode=ro`. `DATABASE_PATH` in the shell does not redirect scripts.
- `data/tests/data_guard.py` fails a run that changes anything under `electionmaps/data` or `uselectionmaps/data`.
- Every pipeline stage shows its intermediate numbers in the data console, so pieces 3 to 6 each add theirs.
- Code comments never point to planning documents. State the fact instead.

## Approach

Measure first, then change. Piece 1 builds a backtest that scores the real engine and freezes today's scores. Piece 2 puts the swing rule in one place with no change in results. Pieces 3 to 6 change the model one step at a time, each scored by the backtest. Piece 7 fixes the importers, piece 8 the page. Piece 9 is the live regeneration. Piece 10 is optional.

Alternatives rejected:

- **Transfer rule** (freed votes go to gainers seat by seat): best in the two landslides, worst in ordinary years (112 against 105).
- **Fixed 0.6 blend as the centre:** 226 seats out over ten pairs against 214 for the size-of-fall rule, and it jumps when a party's swing crosses zero. Kept as the fallback.
- **National or England-only swing:** level in ordinary elections, worse in collapses.
- **Seat-level regression model (MRP):** needs respondent-level data the site does not have.
- **Refitting every error scale:** outside what was agreed. The backtest reports what a refit would suggest.

## Pieces

1. Backtest harness and frozen baseline
   - Files: new `data/models/westminster/backtest.py`, new `data/models/westminster/run_backtest.py`, new fixtures under `data/tests/fixtures/westminster_backtest/`, new `data/tests/test_westminster_backtest.py`, `data/docs/models.md`
   - What: A harness that scores the production projection and simulation functions on past elections. It has two tests. (a) Given the actual votes: feed each election's true regional swings, count net seats misallocated (half the sum of absolute seat errors by party, Great Britain only), and report all ten, the two landslides (1992n→1997, 2019n→2024) and the other eight. (b) End to end: build regional swings from the 2017, 2019 and 2024 campaign polls through the production averaging code as far as its inputs allow, project, simulate, and report central seats, 90% ranges for the top five parties and how many of 15 hold. Output as text and JSON.
     Data: six pairs are committed (1997→2001 and 2005n→2010 from the official-source fixture at `git show 44dd8336:data/models/westminster/historical-transitions-v1.json`; 2010→2015, 2015→2017, 2017→2019 and 2019n→2024 extracted read-only from the database). The other four (1983→1987, 1987r→1992, 1992n→1997, 2001n→2005) come from Electoral Calculus, which publishes no reuse terms, so they are **never committed**: the harness reads them from an optional path (`--extra-pairs`, default `~/dbs/westminster-backtest/historical-pairs.json`) and says so when absent. Seat totals by party (scores) may be committed; seat-by-seat data from that file may not.
     Campaign polls come from this repo's own history; `analysis/fetch_oldsite.sh` lists every commit and path. `analysis/e2e.py` shows how to read them (2024 is tab-separated).
     Commit `baseline.json` with today's model's scores on both tests.
   - Functions: `load_pairs`, `score_given_votes`, `load_campaign_polls`, `score_end_to_end`, `main`
   - Depends on: none
   - Acceptance: today's rule on the ten pairs reproduces 256 / 150 / 106 (all, landslides, other eight) within 3 seats, with any difference explained in Notes. End to end is close to 52 / 12 / 58 central and 12 of 15 ranges; the engine's own figures are what `baseline.json` freezes.
   - Tests: net misallocation on a hand-made example; the six committed pairs reproduce the baseline exactly; the four local pairs skip with a clear reason when the file is missing; the poll loader reads all three years and rejects a malformed row; a fixed seed gives identical ranges.

2. One swing rule in one place, no change in results
   - Files: new `data/models/support/swing.py`, `RUN`, `MC`, `data/models/support/calibration.py`, `data/models/westminster/westminster_validation.py`, `data/console/westminster/uncertainty/explorer_data.py` (confirm exact paths), their tests
   - What: One function takes seat baseline shares, regional baseline shares, regional swing and the proportional fraction, and returns the seat's swing. All five copies call it.
   - Functions: `seat_swing(...)` and a scalar or small-array form if the central projection needs one
   - Depends on: 1
   - Acceptance: every existing test passes unchanged and `baseline.json` is reproduced exactly.
   - Tests: fraction 0 is flat and 1 is fully proportional; the existing bit-for-bit parity tests; each caller gives the same answer as the shared function.

3. Falling parties lose in proportion to the size of their fall
   - Files: `data/models/support/swing.py`, `RUN`, `MC`, `UNC`, `data/models/westminster/uncertainty_config.json`, `calibration.py`, `simulation_replay.py`, explorer and budget console views, tests, `data/docs/models.md`, `data/docs/westminster-uncertainty.md`
   - What: For each region and party, fall fraction = regional fall ÷ regional baseline share. The proportional fraction is 0 at a fall of 10% or less, 1 at 40% or more, linear between, and 0 for a rise. It applies to the central projection and, on each simulated swing, to the simulation. Two config fields hold the 10% and 40%. "Others", Northern Ireland and parties with no regional baseline stay flat. The shared draw stays until piece 4, added to this centre. The existing `lambda_min_share` gate keeps its current role for the random part only; it must not switch off the central rule. Bump `KERNEL_VERSION` and `REPLAY_VERSION`.
     Console: show the fall fraction and proportional fraction per region and party in the uncertainty budget and the seat breakdown.
   - Functions: `proportional_fraction(...)`
   - Depends on: 2
   - Acceptance: **pass mark 1.** If it fails, stop and report; do not tune the thresholds to pass. Also report 15%→45%, 20%→50% and the fixed 0.6 blend, and the score with each election held out.
   - Tests: pass mark 1 on the six committed pairs in the suite, and on all ten when the local file is present; the fraction at 0, 10, 25, 40 and 60% falls; a rise is flat; continuity at zero swing; the zero-error simulation still equals the central projection.

4. A swing-type draw for each party
   - Files: `MC`, `UNC`, `uncertainty_config.json`, `calibration.py`, `westminster_validation.py`, explorer console views, tests, `data/docs/westminster-uncertainty.md`
   - What: Replace the single N(0, 0.38) draw with one independent draw per party per simulated election, added to piece 3's fraction. The spread is `sigma_lambda_fall` when that party's simulated regional swing is negative and `sigma_lambda_rise` when positive. Fit both from the measured swing types (11 falls, 9 rises) as the spread around the rule's own prediction for each case, on the committed and local pairs. Clamp the total to [-0.25, 1.5]. Keep the other error scales as they are, and report what a refit of the seat and regional scales would give.
   - Functions: `draw_errors` (`MC:921`), `project_seats_vectorised` (`MC:1021`), the calibration fit
   - Depends on: 3
   - Acceptance: the fitted values and their inputs are in the docs and console; coverage given the actual votes on the six committed pairs is no lower than the piece 1 baseline; end-to-end coverage is reported.
   - Tests: draws for two parties are uncorrelated; a rising party uses the rise spread; a fixed seed is reproducible; removed config fields are rejected by the loader; the zero-error parity test.

5. Undo the flattening of regional crossbreaks
   - Files: new `data/models/westminster/regional_correction.py`, `RUN`, `UNC` or a new poll-average config, budget console view, tests, `data/docs/models.md`
   - What: For the nine English regions, stretch each party's averaged poll share away from the England figure (the turnout-weighted mean of the regions) by 1/0.82, clamp at zero, renormalise within the region, before swings are taken. Scotland and Wales are untouched, and "Others" and parties standing only outside England are skipped. The harness scores three versions end to end: as now, stretched, and half-way to the England figure. **Selection rule, fixed in advance:** the lowest total misallocation over 2017, 2019 and 2024 wins, and any version within five seats of the lowest loses to stretched. If the winner is not stretched, stop and report, because that departs from the agreed direction.
     Console: show each region's share before and after.
   - Functions: `restore_regional_spread(...)`
   - Depends on: 4
   - Acceptance: the three-version table is in the docs, with and without 2024; given-the-votes scores do not change (the correction applies to polls only).
   - Tests: the England figure is unchanged by the stretch, before any clamp; factor 1 is a no-op; Scotland and Wales are untouched; a share cannot go negative; regions sum to what they did before.

11. Give each region its area's swing, not a copy of its figure (added 2026-12-27; runs straight after piece 5, before piece 6)
   - Files: `RUN` (`collect_poll_shares`) or a helper beside it, `data/models/westminster/backtest.py`, budget console view, tests, `data/docs/models.md`
   - What: Some pollsters publish wide areas only (North, Midlands, South), and their importers store the area's figure in every region of it. All 97 YouGov polls with regional rows, all 42 Opinium, all 7 Ipsos, 7 of 9 Deltapoll, 3 of 19 Survation and 1 of 8 Focaldata polls are stored that way, about a third of today's weight. The model then reads one area swing as three different regional swings. Instead, before a poll enters the average, each region in the area gets its own baseline share plus the area's swing (the area's figure less the area's own baseline share, turnout-weighted), clamped at zero.
     Do it in the averaging step, not the importers, so stored polls need no change. Find the areas by identical non-zero rows across the known groupings: `poll_bases.split_from_macro` is not enough, because it misses all Deltapoll polls, 6 of 7 Ipsos and 2 each of YouGov and Opinium. Five Survation polls carry the flag without identical rows: find out why and say so in Notes.
     The backtest harness already treats areas this way, so pieces 3 to 5 were scored on the behaviour this piece brings to the live model. Make the harness enter the area's own figure and use the production code instead of its own copy.
     Report, do not tune: after this, differences inside an area come from the last election, which polls did not flatten, so piece 5's stretch may overdo them. Score the stretch applied between areas only, for those polls, beside the version piece 5 chose. If it changes which version wins piece 5's selection rule, stop and report.
   - Depends on: 5
   - Acceptance: the harness, now using the production code, gives the same scores as after piece 5; a region published on its own is untouched; a before-and-after of the 2026-12-22 forecast, computed read-only, is in Notes (the planner's estimate with today's model: Con 140 to 133, Ref 41 to 44, LD 69 to 71, Lab 335 to 336).
   - Tests: a three-region area gives each region the same swing; the area's turnout-weighted figure is preserved before any clamp; a poll publishing nine regions is unchanged; two regions that match by chance outside a known grouping are unchanged; an all-zero area is still treated as missing; the Ipsos grouping (East of England with the Midlands) as well as the common one.

6. A steadier, faster poll average
   - Files: new `data/models/westminster/poll_average_config.json` with its loader, `RUN`, `data/console/westminster/model.py`, budget console view, tests, `data/docs/models.md`
   - What: (a) Cap any one pollster at 25% of the total weight in each average, national and per region, redistributing the excess in proportion; with fewer than five pollsters the cap is 1.25 ÷ the number of pollsters. (b) The half-life is 15 days, falling in a straight line from 42 days before a known polling day to 4 days on it; the window is four half-lives, never under 21 days. The polling day is a config value, null today, so nothing speeds up until one is set. The harness sets it for past elections. A run dated after the configured day ignores it. (c) The window, half-life and cap live in the config file; explicit command-line values still win.
     Console: show each pollster's share before and after the cap, and the half-life used.
   - Functions: `cap_pollster_weights(...)`, `half_life_for(...)`, `collect_poll_shares` (`RUN:884`)
   - Depends on: 5
   - Acceptance: **pass mark 2** for the full model: ranges hold at least as often as `baseline.json` and at least 12 of 15. If it fails, stop and report. Central accuracy is reported beside the baseline.
   - Tests: pass mark 2 in the suite; no pollster exceeds the cap; one to four pollsters do not fail; weights still sum to the same total; half-life at 60, 42, 21 and 0 days out; a null polling day gives today's 15 and 60.

7. Fix the Westminster poll importers, with a repair script (written, not run)
   - Files: `data/importers/polls/westminster/yougov_import.py`, `data/importers/polls/westminster/bmg_research_import.py`, `data/importers/polls/westminster/opinium_import.py`, `data/importers/polls/westminster/more_in_common_import.py`, `data/importers/polls/westminster/ipsos_import.py`, new `data/scripts/repair_westminster_polls.py`, their tests and fixtures, `data/docs/`
   - What: YouGov: the importer has never built a national row (99 of 99 stored polls lack one). Build it from the page-1 total: the "current" column, chosen by row width because rows with no previous figure have one column fewer. BMG: national rows summed to 79 to 86 before the final-table rule of 2026-10-07 and 94 to 96 since, because labels outside `PARTY_NAME_MAP` are dropped silently (`:853-855`). Map known small parties to Others in both importers, and warn, naming the labels, when a national row sums outside 97 to 103.
     Added 2026-12-27, faults in the regional rows, which do move seats:
     - **Opinium:** `PARTY_NAME_MAP` (`opinium_import.py:50`) has no "SNP" or "Plaid Cymru", so both are stored as 0 in every row of all 42 polls. The published HeadlineVI sheet has them (checked on the poll of 2026-11-06). Add the labels, and stop filling a party with 0 when its row was not found: fail or warn instead (`:552-556`).
     - **Ipsos:** polls 224 to 227 and 1074 (2025-06-04 to 2026-08-04) hold the wrong columns in their regional rows: SNP 1 to 5% in Scotland in all five, and Labour 69 to 74% with Reform 1% across the north in 224 and 1074. Find out which columns were read and fix it; polls 271 and 1791 have a believable SNP figure in Scotland, but 271 has Plaid on 10% in Scotland and 0% in Wales, so check it too.
     - **More in Common:** the published table has a "Restore Britain" row (5% in the poll of 2026-12-15) that the importer skips, so 16 polls since 2026-08-23 sum to 93 to 96. Add it to Others. The parser overwrites when two labels share a party (`:651`), so the values must be summed. Check whether BMG's recent shortfall has the same cause.
     - **Survation:** polls 214, 215, 1080, 1088 and 1096 have respondent counts for grouped English regions but only zero shares, so those regions count as unpublished. Re-parse them; the importer already reads grouped columns, so change it only if the re-parse shows a fault.
     The repair script covers these too, not only national rows.
     The repair script lists stored polls whose national row is missing or short, or whose regional rows have one of the faults above, re-parses the pollster's file and prints the proposed rows by poll id. It is a dry run unless `--apply` is given, opens the database read-only in a dry run, updates rows under the existing poll id and never adds a poll. **Do not run it with `--apply`.** A dry run is allowed.
   - Depends on: none
   - Acceptance: the four YouGov fixtures each give one national row that sums to 97 to 103; the dry run's list and any files that no longer download are in Notes.
   - Tests: national row from each YouGov fixture, including a row with no previous figure; the pinned 88-row test updated for the national rows; a BMG workbook with an unmapped party goes to Others; a short row warns with the label; an Opinium workbook gives SNP and Plaid figures in Scotland and Wales, and a missing party row is never stored as 0; an Ipsos table of the 2026-08 layout gives the right regional columns; two More in Common labels mapped to Others are added together; the script's dry run writes nothing and `--apply` on a temporary database is idempotent.

8. The page: map count with ranges always shown
   - Files: `EL/dom.js`, `EL/uncertainty.js`, `EL/uncertainty-view.js`, `EL/uncertainty-controller.js`, `EL/state.js`, `EL/shell.html`, `EL/maps.css`, `EL/features/polltracker-view.js`, `electionmaps/index.html`, `EL/tests/*`, `electionmaps/data/map-modes.md`, both page bundles
   - What:
     - Vote Totals: Seats is always the map count. A new "90% range" column beside it shows each party's seat range, for example "Labour | 335 | 233–382". The column is hidden where no ranges are stored (party, majority and gains filters, past elections). The change column and sorting use the map count. The vote-share range leaves the table; the poll tracker still shows it.
     - Subtitle: leads with the map count's result: "Labour majority: 20"; with no majority, "Hung parliament · Labour largest party: 310 seats"; level parties, "Labour and Conservative level as largest party: 325 seats each". (Changed 2026-12-27 after Phil saw the page: the majority line first ended "· 335 seats on map".) The second line gives chances only, with no simulated seat number: "In 10,000 simulations: hung parliament 63% · Labour largest party 99%".
     - Tickbox, its state field and handlers, its CSS and the now redundant "Map colours show each seat's uniform-swing winner" note are removed. Seat popups always show the range and win chance.
     - The poll tracker's own "Uncertainty" box stays, but its line is the map count with the band around it, so it matches the page.
     - Call `syncRightPanelHeight` after the ranges arrive.
     - Rebuild with `npm run minify:electionmaps`.
   - Depends on: none (works with the data already published)
   - Acceptance: no simulated mean seat number appears on the page; table, map and subtitle agree; Holyrood and the US page look the same as before.
   - Tests: Seats equals the map count with and without ranges; the range column appears and hides; subtitle and second line; region filter; popup; tracker line uses the map count; the range header has an accessible name; US and Holyrood fixtures unchanged.
   - Manual review: open the Westminster page with `./server.sh` and look at the totals table at desktop and phone width.

12. Rerun the model over a date range from the console (added 2026-12-27 at Phil's request; runs after piece 8, before the stop at piece 9)
   - Files: `data/console/westminster/model.py`, `data/console/forms.py`, `data/console/shared/model_job.py`, a new template or `data/console/templates/model_run.html`, the console section links, tests, `data/docs/`
   - What: A page in the Westminster section with a start and an end date that runs `run_uns_model.py --start-date ... --end-date ... --continue-on-error` as a console job.
     - **Preview first:** the script's `--dry-run` works with a range, but it computes every date in full, so it takes as long as the real run (24 to 33 seconds a date). The page's first step is therefore a preview that runs no model: the number of dates, how many already have a stored prediction that would be overwritten, how many are new, and a rough duration. The full dry run stays available as a choice.
     - **Warning:** before the real run, say plainly that it overwrites the stored predictions for those dates and rewrites the tracked trends file, and ask for a tick to confirm. Suggest a backup first (`scripts/backup_db.py`). If the range does not cover every stored prediction made with other settings, say that the tracker line will break where the settings change.
     - **Time limit:** not the 30-minute `MODEL_TIMEOUT_SECONDS`. Scale it with the number of dates, generously, and leave the ordinary run's limit alone.
     - **Progress:** pass a small `--progress-every` so the job page shows movement (the default is every 25 dates). Say that the run holds the console's single run slot until it ends, and that stopping or reloading the console stops it, leaving the dates already done.
     - Window and half-life are left to the model's settings unless given. The export stays a separate, unticked choice.
     - The poll repair script stays out of the console.
   - Depends on: 6
   - Acceptance: the preview's counts match a temporary database; a refused or unticked confirmation starts nothing; the command line is exactly the documented one. **Do not run it against the live database.** It does not hold up piece 9, which can run from the terminal.
   - Tests: end before start, future and malformed dates are rejected; preview counts with some dates stored and some not; no run without the confirmation; the time limit grows with the range and the ordinary run keeps 30 minutes; a busy run slot is reported; a run with some failed dates shows them and is not marked as a success.
   - Manual review: open the page in the console and look at the preview and the warning.

13. Repair two Find Out Now polls and remove four that are not voting-intention polls (added 2026-12-27; runs after piece 12, before the stop at piece 9)
   - Files: `data/importers/polls/westminster/find_out_now_import.py`, `data/scripts/repair_westminster_polls.py`, the importers' shared sum check from piece 7, tests, `data/docs/`
   - What:
     - **Find Out Now:** polls 289 and 951 (2026-03-25 and 2026-04-16) sum to 92 because the importer skips "Restore Britain" and "Your Party" (9.1% and 0.5% in the April file's Headline VI sheet, checked). Add both to Others, summed, and add the two polls to the repair list. They have regional rows.
     - **Removal:** four stored polls are not standard voting-intention polls. Find Out Now 246, 259 and 248 (2025-11-28 to 2026-02-14, sums 44 to 49): client polls asking how people would vote with Rupert Lowe's party standing; the stored figures include don't-knows and leave that party out. (Corrected 2026-12-27: this first said the February file had no voting-intention table. It has one. Phil was asked again with the right description and confirmed: "Still remove them".) More in Common 252 (2025-08-28, sums to 79): 16 and 17-year-olds only. Phil: "Remove them". The repair script gains a fixed removal list, matched on poll id and source URL together so a wrong id cannot remove another poll. The dry run lists each with its rows; `--apply` deletes the poll with its rows and bases in the same transaction as the repairs. **Do not run `--apply`.**
     - **Refuse next time:** an importer must not store a poll whose national shares sum below 90: raise, naming the sum and the labels read. Lord Ashcroft is excepted, since its tables include don't-knows by design and the model rescales them. Say in Notes whether the catch-up import would otherwise queue the four again.
   - Depends on: 7
   - Acceptance: a dry run on a scratch copy lists the two extra repairs and the four removals, and writes nothing; its output replaces `analysis/piece7-dry-run.txt` or sits beside it.
   - Tests: a Find Out Now workbook with both labels gives one summed Others figure; the removal dry run writes nothing; `--apply` on a temporary database removes the four with their rows and bases, and a second run does nothing; an id whose URL does not match is refused; a national sum under 90 is refused and a Lord Ashcroft poll still imports.

14. The poll tracker shows one thing at a time: Seats, Votes or Chances (added 2026-12-28; Phil: "Radio group - Seats, Votes, Chances / First 2 have uncertainty toggle (Defaulting to off) / we dont have seats + votes on the same graph any more")
   - Files: `electionmapslogic/fragments/polltracker.html`, `electionmapslogic/features/polltracker-view.js`, `electionmapslogic/features/polltracker-uncertainty.js`, the tracker's rules in the maps CSS, their tests, both bundles
   - What:
     - One radio group: Seats (selected on first open), Votes, Chances. The Seats and Vote % tick boxes and the old view switch go.
     - Seats and Votes have one shared Uncertainty tick box, unticked by default, whose state carries over between them. Ticked, it adds the 90% bands, tooltip ranges and note for the selected metric. Chances hides it and shows Majority / Largest party.
     - One y axis per view, on the left. Seat and vote lines are both solid; the tooltip lists only the selected metric.
     - Chances is offered whenever the data has chances, the Uncertainty box whenever it has bands. Opening another tracker resets to Seats, unticked, Majority.
   - The engine is shared, so the US trackers change the same way.
   - Acceptance and tests: the default view; each radio draws only its own metric; Uncertainty survives switching; the hidden cases for missing data; the reset on reopening.

15. The Westminster "make your own prediction" page follows the forecast's seat rule (added 2026-12-28; Phil: "Yes, do it now")
   - Files: `electionmapslogic/features/predict.js`, `electionmapslogic/tests/predict.test.js`, `electionmaps/data/map-modes-shell.json` and the same lines in the generated `map-modes.json`, a shared fixture and its Python test, `map-modes.md`, bundles
   - What:
     - The rule of `data/models/support/swing.py`, as `project_seat_votes` applies it: for a party with regional baseline P0 and swing D, fall = min(1, -D/P0) when it falls; f = clip((fall - start) / (full - start), 0, 1); seat share = max(0, p0 + D + f * (D * p0/P0 - D)). A rise, a small fall, and a party with no regional baseline move flat, as now.
     - Votes outside the modelled parties move flat too: the seat's other share plus the region's leftover swing (minus the sum of the modelled swings), not below 0, split between those parties as now. Then every seat is scaled to 100%. The leftover must not be worked out as 100 minus the modelled shares, or a strong party's extra loss would all go to Others.
     - P0 is the seat's own region's baseline share, also when the swing comes from the collapsed England row, because the forecast gives each region its area's swing in the same way.
     - Turned on by the manifest (`swingRule` with the two thresholds) for Westminster only. Without it, Holyrood and the US pages project exactly as now.
     - The title "User Input (uniform swing)" and any wording that says uniform swing for Westminster change to match.
   - Acceptance: no edits still reproduces the baseline result; the fixture's seats give the same shares in Python and JavaScript; Holyrood and US projections are unchanged; the manifest's thresholds equal `uncertainty_config.json`.
   - Tests: the thresholds at and either side of 10% and 40%; a strong and a weak seat under a large fall; the extra loss is shared by all parties, not handed to Others; a rise stays flat; a party at 0 in the baseline; the England fallback; the shared fixture on both sides; the threshold match.

16. Fix five faults on the "make your own prediction" page (added 2026-12-28; `analysis/predict-page-audit.md` H1, H2, M1, M2, M3 and M4)
   - Files: `electionmapslogic/features/predict.js`, `predict-view.js`, `predict-controller.js`, their tests, `map-modes.md` if it describes them, bundles
   - What:
     1. "Use current forecast" keeps the forecast's exact share in each cell and shows it as a whole number: 45.4 shows 45 and projects as 45.4. Its swing is exact share minus exact baseline. The grid stays whole numbers only: an arrow or a typed value replaces the exact share with that whole number (45.4 shown as 45, down arrow gives 44), whose swing is measured from the rounded baseline as now. A shared link keeps exact shares (two decimals), so it reopens with the same seats; old links still open.
     2. With the regions shown, the England row (any aggregate row) shows what its regions add up to, weighted by turnout, and follows edits to them. It stays read-only then.
     3. "Hide regions" only hides them. The regions' shares stay in force, the England row shows their average, and the map, Submit and Share are unchanged. Editing England while hidden moves every region by the same change. Reset still clears everything. A link keeps the hidden regions.
     4. "Show regions" never makes an accepted prediction invalid. A region whose seeded shares pass 100 holds exact shares scaled to 100, using the same store as 1.
     5. The Other cell goes negative and red over 100, and the alert gives the true total. Share refuses a prediction over 100 with the same alert. A link over 100 opens with its shares in the grid, the alert, and the starting result on the map.
   - Built once in the shared model for every parliament, with no Westminster-only branches; anything specific to one parliament is a manifest setting. The Senate-only faults (H3, M6 and the tab part of M4) wait for the US issue.
   - Acceptance: with the forecast loaded, the page's Westminster seats equal the unrounded projection; no edits gives the baseline exactly; typed whole numbers project as before; Show then Hide then Submit changes nothing.
   - Tests: each numbered point, in the model and through the grid; link round trips, with old links; Holyrood's two ballots.

9. LIVE: repair the stored polls and regenerate every prediction
   - Files: the live database; `electionmaps/data/results/*`, `electionmaps/data/map-modes.json` if the export changes it
   - What: **Nothing here runs without Phil's go-ahead for each step at the time.** (1) Back up: `cd data && ./election_data/bin/python scripts/backup_db.py`, then copy that archive to its own folder outside `~/dbs/elections`. The restore command takes the newest archive, and an hourly job archives a changed database, so within an hour the newest would be a half-finished run. The way back is `backup.restore_latest(archive_dir=<that folder>)` with the console stopped; try it once on a scratch database path first. (2) Repair the stored polls, national and regional rows, and remove the four polls of piece 13: the repair script with `--apply`, after Phil has seen a fresh dry run. (3) Regenerate all runs, overwriting: `run_uns_model.py --start-date 2024-07-05 --end-date <latest> --continue-on-error`, then one ordinary current-date run. Expect 6 to 8 hours for the 901 dates (24 to 33 seconds each, measured in pieces 3 and 12). It can run from the terminal or from the console's Run date range page. (4) Regenerate `uncertainty_validation_report.json`, which reads the live database (its own go-ahead). (5) Export, check, commit the changed data files by name.
     The model code must be the branch's, and no other import or model run may happen meanwhile; keep the console idle. Stop on any `ERROR as_of=` or "database is locked". If the run is killed, rerun from the first date with the old hash.
   - Depends on: 3, 4, 5, 11, 6, 7, 8, 13
   - Acceptance: every run from 2024-07-05 carries one new config hash and kernel version; the run count is unchanged or higher; the tracker line is unbroken; `integrity_check` passes; election and poll counts outside Westminster are unchanged; no orphan `votes` or `model_uncertainty` rows; a before-and-after table for 2025-09-01, 2026-03-26 and the latest date goes to Phil before anything is exported or committed.
   - Tests: none new; it runs tested code. The checks are the acceptance queries.
   - Manual review: the before-and-after table, and the page with the new data.

10. Shade the map by how sure each seat is
    - Files: `EL/dom.js` (fill at `:2456-2482`), `EL/state.js`, `electionmaps/index.html`, `EL/maps.css`, tests, bundles, `electionmaps/data/map-modes.md`
    - What: A tickbox, "Shade by certainty", off by default. Each seat keeps its winner's colour in four steps by win chance: 90% or more solid, then 75, 60, and under 60% palest, with a legend. The chance used is that of the party whose colour the seat has, even in the few seats where another party is slightly likelier. On the 2026-12-22 forecast the steps hold 225, 153, 122 and 150 seats. Mix the colour with white instead of making it see-through, so the lines between seats and the page behind don't show through. Seats greyed out by a filter, and the vote-share and change maps, are left as they are; hide or disable the box where shading can't apply. (Phil, 2026-12-28: "we'll do shading".)
    - Depends on: 8, 14 (same files)
    - Acceptance: off leaves the map exactly as it is.
    - Tests: the four steps at their boundaries; off by default; no effect on the US page, Holyrood or past elections.
    - Manual review: whether the palest step is still readable as the party's colour.

## Checkpoints

- [x] 1. Backtest harness and frozen baseline
- [x] 2. One swing rule in one place, no change in results
- [x] 3. Falling parties lose in proportion to the size of their fall (pass mark 1)
- [x] 4. A swing-type draw for each party
- [x] 5. Undo the flattening of regional crossbreaks
- [x] 11. Give each region its area's swing, not a copy of its figure (runs after 5)
- [x] 6. A steadier, faster poll average (pass mark 2)
- [x] 7. Fix the Westminster poll importers, with a repair script
- [x] 8. The page: map count with ranges always shown
- [x] 12. Rerun the model over a date range from the console (runs after 8)
- [x] 13. Repair two Find Out Now polls and remove four that are not voting-intention polls (runs after 12)
- [x] 9. LIVE: repair the stored polls and regenerate every prediction
- [x] 14. The poll tracker shows one thing at a time: Seats, Votes or Chances (runs after 9)
- [x] 10. Shade the map by how sure each seat is
- [x] 15. The Westminster "make your own prediction" page follows the forecast's seat rule
- [x] 16. Fix five faults on the prediction page (966f4dd6)

## Verification

After each piece, from the repo root: `./check.sh` and `git diff --check`. After front-end changes, `npm run minify:electionmaps` first. After pieces 2 to 6, `run_backtest.py` against `baseline.json`, with the table copied into Notes. Changed-lines coverage once, after the last piece of a run: `"$(python3 ~/.claude/lib/planner.py tools)/coverage-changed.sh"`.

A run of the builder covers pieces 1 to 8 and **stops before piece 9**.

## Notes

- 2026-12-27, planner: the four Electoral Calculus pairs are kept out of the repo because its site states no reuse terms and the repo is public.
- 2026-12-27, planner: the national baseline includes Northern Ireland while polls cover Great Britain only (`RUN:791`), so displayed national swings are slightly off. Not in this plan; do not fix it here.

### Piece 1 (builder, 2026-12-27)

Frozen baseline (2,000 simulations, seed 1, 60-day window, 15-day half-life):

| Test | Engine | Plan's figure |
|-|-|-|
| Given the votes: all ten / landslides / other eight | 256 / 150 / 106 | 256 / 150 / 106 |
| End to end central, 2017 / 2019 / 2024 | 54 / 12 / 58 | 52 / 12 / 58 |
| End to end ranges held | 11 of 15 | 12 of 15 |
| Given-votes ranges held, six committed pairs (floor for piece 4) | 18 of 30 | - |

- 2017 is 54, not 52, because poll 221 (Ipsos, 1 June 2017) is dropped: its area rows are shifted and no version in the repo's history corrects them. Alternative: guess the shift.
- Ranges hold 11, not 12: the Conservatives' 317 in 2017 sits just under a range starting about 319. Over seeds 1 to 20, 16 give 11 and 4 give 12. Seed 1 was fixed before any result. **Pass mark 2 keeps its floor of 12**, so it asks for one more than today's model usually gets.
- `run_uns_model.py` (not in the piece's file list): the block of `run_simulation` that builds the simulation inputs is now `build_poll_simulation_inputs`, unchanged, so the harness scores production code. Alternative: copy it.
- A poll area covering several regions (e.g. "England") moves each region's own baseline by the area's swing. The live importers instead copy the area's percentage into every region; scored that way the frozen model gives 69 / 12 / 61. **Follow-up worth raising with Phil:** the importers' copy is itself a flattening of the regions.
- The files have no Great Britain figure, so it is the areas weighted by their last-election votes; a percentage-only poll counts as 1,000 people; poll fixtures are trimmed to 90 days of GB-wide polls; Northern Ireland is left out of the fixtures.
- Given-votes ranges are the real simulation with national and regional error and sampling variance at zero.
- `BacktestSettings.from_json` requires every `UncertaintyConfig` field, so a later piece that adds one must add its "off" value to `baseline.json`.

### Piece 2 (builder, 2026-12-27)

- Backtest with the frozen settings reproduces `baseline.json` exactly, all ten pairs and three campaigns (256 / 150 / 106; 54 / 12 / 58; 11 of 15). Simulation speed unchanged.
- Four small functions in `models/support/swing.py` instead of one `seat_swing(...)`: returning only the swing and adding it afterwards changes the last bit, and calibration and the console need the parts separately. Alternative: one function, accepting last-bit changes.
- The central projection passes a fraction of 0; it has no regional baseline shares yet, so piece 3 adds them.
- The `lambda_min_share` gate stays separate from the fraction (an `applies` mask), so piece 3 can gate only the random part.
- Four copies beyond the plan's list were also switched over (`SwingCell.proportional`, `lambda_sums`, `seat_residuals`, `historical_validation`).
- **For Phil, not in this plan:** the page's "make your own prediction" tool (`electionmapslogic/features/predict.js`, `projectSeatUniformSwing`) has its own flat swing and stays flat after piece 3.

### Piece 3 (builder, 2026-12-27)

**Pass mark 1 passed** (real engine, thresholds 10% and 40% as specified, nothing tuned). Net seats misallocated given the actual votes:

| Rule | All ten | 1997 and 2024 | Other eight | Without 2024 | Six committed |
|-|-|-|-|-|-|
| Today's | 256 | 150 | 106 | 146 | 171 |
| Size of fall, 10% to 40% (built) | 213 | 109 | 104 | 131 | 141 |
| 15% to 45% | 219 | 114 | 105 | 136 | 141 |
| 20% to 50% | 224 | 121 | 103 | 139 | 143 |
| Fixed 0.6 blend | 226 | 121 | 105 | 134 | 150 |

With each election held out, the new rule beats today's in all ten. Given-votes ranges held, six committed pairs: 21 of 30 (was 18).

**End to end the new rule is much worse on 2024 (tell Phil):**

| | 2017 | 2019 | 2024 | Ranges held |
|-|-|-|-|-|
| Today's | 54 | 12 | 58 | 11 of 15 |
| New | 55 | 13 | 114 | 10 of 15 |

2024's polls overstated the Conservative fall and Labour's share, and the rule magnifies it: Con 33 [16-133] (121 won), Lab 514 [412-542] (411 won). `direction.md` expected a worse 2024, but by less: the scratch figure for a fixed 0.6 blend was 91. **Pass mark 2 (piece 6) needs 12 of 15, two more than this.**

**A property of the agreed rule (tell Phil):** where a party's seat share is under 4/7 of its regional share, a bigger regional fall can raise its projected share there. It is common but small (106 of 5,071 such cells on the committed pairs, 14 by a point or more, largest 2.6) and changed no seat winner. Documented in `data/docs/models.md`; thresholds unchanged.

Implementation decisions:
- In the simulation the rule acts on the whole simulated regional swing; the shared swing-type draw still acts on the central swing only (so the baseline reproduces). Piece 4 can merge them.
- Config fields `proportional_fall_start` and `proportional_fall_full`; "off" in `baseline.json` is 1.0 and 2.0.
- A separate `region_fall_rule` mask, so `lambda_min_share` gates only the random part.
- `--no-uncertainty` runs now read the settings file, because the central projection needs the thresholds. This replaces a test that said such runs never load it. Alternative: hard-coded defaults.
- Calibration of the error scales and the historical validation still start from the flat swing.
- New model scores are pinned in `current.json` (party totals only); later pieces rewrite it.
- The committed calibration report had only its parameter entries updated. It was produced by running the calibration script to a scratch folder, which reads the live database read-only (file unchanged). A real recalibration would now move `decided_fraction` 0.80 to 0.79 from newer polls; not adopted.
- `uncertainty_validation_report.json` is **not** regenerated, so the console's Validation page flags it as stale. Regenerating reads the live database and no piece does it: add to piece 9, with Phil's go-ahead.
- Cost: a 10,000-simulation run takes 24 to 33 s against about 18 s, and 670 MB against 440 MB. Piece 9's estimate grows with it.

### Piece 4 (builder, 2026-12-27)

Acceptance met. Fitted spreads (RMS of measured swing type less the rule, untuned): **fall 0.59** (11 cases), **rise 0.28** (9 cases). Per-case values are in `data/docs/westminster-uncertainty.md` and the console.

| 90% ranges held | Frozen baseline | Piece 3 | Piece 4 |
|-|-|-|-|
| Given the votes, six committed (floor 18) | 18 of 30 | 21 | 22 |
| Given the votes, all ten | 32 of 50 | 35 | 36 |
| Campaign polls | 11 of 15 | 10 | 11 |

Campaign polls, seats out and ranges held: 2017 55, 2 of 5; 2019 13, 5 of 5; 2024 114, 4 of 5. Central scores unchanged from piece 3.

- **Tell Phil:** Labour's 2.4-point fall in 2001 supplies 57% of the fall spread's sum of squares; without it the spread would be about 0.41.
- **Tell Phil:** the agreed clamp of [-0.25, 1.5] changes what a draw does: with spread 0.59, a party on a rule of 0 gets a mean of +0.13 and RMS 0.44; on a rule of 1, -0.06 and 0.49. Documented; clamp kept.
- Refit of the other scales, reported and not applied: `sigma_seat` 4.05 on ten pairs, 4.44 on the committed six (in use 4.9); `sigma_reg` 2.52 (in use 1.5), partly from the old polls' coarse areas.
- Falling or rising is decided region by region, from the simulated swing; one draw per party per simulation. Alternative: decide on the central swing.
- The spread is the RMS about the rule, because the engine centres there. Alternative: SD about the cases' own mean (0.62 / 0.28).
- `calibrate_uncertainty.py` now needs the local pairs file and fails without it. Alternative: fit on the six, which silently changes the values.
- The calibration report's swing-type parts were rebuilt from repo functions without reading the database.
- The clamp limits are code constants, not settings. `--baseline-settings` is gone: with the shared draw removed, the baseline's ranges cannot be re-run, so `baseline.json` is now a frozen record (its central scores are still reproduced with the rule off).
- The raw simulation file format is v2: the console's Explore simulations cannot open the saved file until the next model run.

### Piece 5 (builder, 2026-12-27)

**The fixed selection rule picks stretched; adopted.** Net seats misallocated from campaign polls:

| Version | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| As polled | 55 | 13 | 114 | 182 | 68 | 11 of 15 |
| Stretched (built) | 49 | 19 | 102 | 170 | 68 | 12 of 15 |
| Half-way to England | 65 | 14 | 131 | 210 | 79 | 10 of 15 |

Sensitivity, area percentages copied into every region (not used to choose): as polled 70 / 12 / 120 (202, 10 of 15), stretched 64 / 17 / 111 (192, 12), half-way 67 / 21 / 130 (218, 10). Given-the-votes scores unchanged.

- **Tell Phil:** there is no gain without 2024 (2017 six seats better, 2019 six worse), and the 0.82 was measured on these same campaigns, so this is not an independent test.
- **Tell Phil:** sampling error is not stretched with the shares (the other error terms stay). Stretching it too gave 13 of 15 instead of 12 at seed 1, one 2017 Conservative range ending on the boundary. His call.
- Stretching the harness rows overshot the true spread inside an area in 6 of the 8 party-year cases read (piece 11 examines this).
- The factor is an `UncertaintyConfig` field, `regional_spread_kept` = 0.82 (1 off, 2 half-way), so it changes the config hash. Alternative: a separate poll-average config.
- Which parties count as polled, and each cell's sampling variance, come from the share as polled, so the correction cannot stretch a party out of its error (found in review).
- Renormalising rescales only the stretched parties, so Others stays as polled. A region with no crossbreak for a party keeps national swing and is left out of that party's England figure. A party new since the baseline is stretched; one with no baseline share in a region is not.

### Piece 11 (builder, 2026-12-27)

**The stop condition is not triggered: stretched still wins.** Net seats misallocated from campaign polls:

| Version | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| As polled | 55 | 13 | 114 | 182 | 68 | 11 of 15 |
| Stretched (in use) | 49 | 19 | 102 | 170 | 68 | 12 of 15 |
| Stretched between areas only | 55 | 20 | 104 | 179 | 75 | 12 of 15 |
| Half-way to England | 65 | 14 | 131 | 210 | 79 | 10 of 15 |

Stretching between areas only, in place of stretched, would still beat as polled, by 3 seats.

- Harness scores are identical to piece 5 (`run_backtest.py --json` byte-identical to `current.json`), now on the production code.
- **2026-12-22 forecast**, central seats, 60-day window, 15-day half-life, computed on a read-only scratch copy (since deleted), before → after this piece:

  | Rules | Lab | Con | LD | Ref | SNP | Green | Others |
  |-|-|-|-|-|-|-|-|
  | Before the branch | 335 → 336 | 140 → 133 | 69 → 71 | 41 → 44 | 24 → 24 | 5 → 5 | 13 → 14 |
  | Branch without the stretch | 321 → 318 | 146 → 141 | 62 → 63 | 42 → 47 | 39 → 39 | 4 → 5 | 13 → 14 |
  | Branch (pieces 3 to 5) | 319 → 315 | 140 → 142 | 64 → 68 | 49 → 46 | 39 → 39 | 4 → 5 | 12 → 12 |

  Plaid 7 throughout, Northern Ireland unchanged. The "before the branch" row matches the planner's estimate exactly.
- **Tell Phil:** on the branch the Conservative and Reform changes reverse (up 2 and down 3, against down 7 and up 3 under the old rules). This comes from combining with piece 5's stretch; it was not traced seat by seat.
- **Five Survation polls** (214, 215, 1080, 1088, 1096) carry `split_from_macro` without identical rows: their grouped English regions have respondent counts but only zero shares, so they count as unpublished. Likely cause, from git dates rather than logs: imported before grouped-column support (2026-10-07), with counts added from 2026-10-12. Re-parsing could recover the area figures. **Not in piece 7's repair list.**
- One `KNOWN_AREAS` list holds every grouping, including the 2017 to 2024 campaign ones. A new pollster's grouping must be added there.
- Partly published areas are not recognised (Survation "North" plus "Yorkshire"; "South" plus "East of England"); stated in `data/docs/models.md`. No stored poll has the first. Not fixed by adding the pair, since the copied figure covers the whole area.
- `collect_poll_shares` now requires `baseline` (None averages the stored copies). Clamped shares are not rescaled.
- The between-areas variant stays in the harness through an optional `distances_in` argument.
- The console shows the published, area-swung and corrected averages; older runs show "-" or the previous sentence. This piece does not change the config hash.
- One Vitest load test timed out once in `./check.sh` with the machine at load about 30; the rerun passed all 1,667.

### Piece 6 (builder, 2026-12-27)

**Pass mark 2 is met: the 90% ranges hold 15 of 15** (baseline 11, floor 12), at each of seeds 1 to 10. Nothing was tuned; every value is the plan's. Net seats misallocated from campaign polls:

| | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| Frozen baseline | 54 | 12 | 58 | 124 | 66 | 11 of 15 |
| Pieces 5 and 11 | 49 | 19 | 102 | 170 | 68 | 12 of 15 |
| Piece 6 | 40 | 21 | 72 | 133 | 61 | 15 of 15 |

- **Tell Phil:** central accuracy is still worse than the baseline in total (133 against 124), better without 2024 (61 against 66).
- Given-the-votes scores unchanged.
- Cap only: 157, 12 of 15. Faster half-life only: 139, 15 of 15. The gain in ranges is the faster half-life.

**Spread versions (piece 5's rule) still pick stretched, by less:**

| Version | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| As polled | 43 | 15 | 82 | 140 | 58 | 15 |
| Stretched (in use) | 40 | 21 | 72 | 133 | 61 | 15 |
| Stretched between areas only | 42 | 20 | 74 | 136 | 62 | 15 |
| Half-way to England | 53 | 7 | 114 | 174 | 60 | 14 |

- **Tell Phil:** without 2024, stretching is now 3 seats worse than as polled (level before).
- **Tell Phil:** the 0.82 was measured with the old weights; the new polling-day weights give 0.84. Left at 0.82 and noted in the docs.
- **Tell Phil:** 15 of 15 is tested on the same three campaigns as everything else, so it is not independent evidence.
- **2026-12-22 forecast** (read-only scratch copy, since deleted), before → after: Lab 315 → 316, Con 142, LD 68, Ref 46 → 45, SNP 39, Green 5, Plaid 7, Others 12; ranges unchanged. The cap bites nationally (three pollsters at 27 to 28%) and in Yorkshire and The Humber.

Decisions:
- The cap applies per region and party, since polls do not all cover the same parties. Alternative: one cap per region, which could leave an average over the limit.
- Capped weights replace the poll weights everywhere (averages, sampling variance, Kish counts); each stored poll keeps `uncapped_weight`.
- Runs are told apart by a separate averaging identity added to the tracker's segment id; `config_hash`, kernel and replay versions unchanged. Alternative: settings in `UncertaintyConfig`, but the plan asked for a separate file.
- **Tell Phil:** setting a polling day breaks the tracker line once, 42 days out; if it is set later than that, runs already made inside the 42 days need regenerating. An explicit half-life avoids the break.
- An explicit half-life with no window still gets four half-lives (so 30 gives 120 days). Alternative: keep 60.
- Fractional windows round up. The config file must hold every setting (no code fallbacks). The 1.25 is a setting too.
- The backtest ignores a live polling day. `--no-uncertainty` runs are capped too.
- Automatic values are now the default in the console form, command line and date-range backfill, which all passed 60 and 15 before.
- A huge explicit `--since-days-back` still raises a raw error, as before (code shared with Holyrood and the US).

### Piece 7 (builder, 2026-12-27)

**Dry run: 197 polls listed, 196 repairable.** Run on a scratch copy (since deleted); `--apply` was never run outside pytest. Full output: `analysis/piece7-dry-run.txt`. For piece 9, run a fresh dry run and show Phil that one.

| Pollster | Polls | Change |
|-|-|-|
| YouGov | 99 (all) | National row none → complete, sums 98 to 102; regional Others rise where small parties are printed. 56 and 241 are MRP releases, national only |
| Opinium | 42 (all) | SNP Scotland 0 → 25 to 38, Plaid Wales 0 → 12 to 30, in 40 polls. 175 and 264 print neither party, so only the false zeros go |
| BMG | 16 (all) | National sums 79 to 96 → 99 to 101; 199 regions too |
| More in Common | 16 | Restore Britain added to Others (national 1 to 2 → 5 to 8) |
| Survation | 16: 214 to 216, 221, 223, 1080, 1088, 1096, 1797, 1798, 1800, 2263, 2267, 2273, 2278, 2284 | Empty regions filled; Restore Britain added to Others |
| Ipsos | 224 to 227, 271, 1074, 1791 | Regions replaced in 224 to 227 and 1074; 271's Plaid 10 moves from Scotland to Wales; national rows from the likely-to-vote table |

- **Not repairable:** 252 (More in Common, 16 and 17-year-olds, sums to 79): its file is a 404.
- **Files that no longer download:** 58 More in Common files, all its polls before 977 (56 are 404s; 152 and 290 return a web page). Only 252 shows a fault.
- After a repair, 175 stays listed (sums to 96) as "nothing left to do".

Where the plan was wrong:
- BMG's old 79 to 86 sums came from reading the first table, which includes undecided voters, not from dropped labels; today's code already read the final table. Dropped Restore Britain rows explain only 1794, 2155 and 2271. Poll 199's workbook asks the question twice, once hypothetically; the importer mixed them.
- The five Ipsos polls' "regions" were really tenure, sector and satisfaction columns.
- Survation is 16 polls, not five. The importer missed the headers "Yorkshire and the Humber" and "East England", so those regions were stored as zeros in 216, 221, 223, 2263, 2267, 2273, 2278 and 2284. The importer was changed.

Decisions:
- **Tell Phil: Ipsos national figures switch from the ALL table to likely-to-vote**, for the importer and all seven stored polls (e.g. 227 Reform 30 → 34, Labour 27 → 25). All seven match Ipsos's published headline, and the regions already came from that table. The published figures were read from search results for Ipsos's site, not by opening each release; August is inferred from September's changes. Alternative: keep ALL.
- `--database` is required, with no fallback to `.env`, so the live file cannot be opened by accident.
- `--apply` is one transaction and rolls back if a planned poll changed. It downloads again, so its output must be compared with the reviewed dry run.
- A file is trusted only if its dates, sample and totals match and its columns look aligned. More in Common skips the column check: its columns are found by name and its sheets do print stray shares.
- Stored respondent counts are replaced along with shares.
- A repeated label now raises; two labels mapped to Others are added.

Left alone:
- Ipsos 271 has no national base, so the model uses its full sample of 1,062, though only 750 were likely voters.
- The new sum warnings go to the log, not the console's import preview.
- Find Out Now (44, 45, 49, 92), Focaldata (94, 95) and Lord Ashcroft (61 to 73) also have low national sums; outside this piece.

### Piece 8 (builder, 2026-12-27)

On the published 2026-12-22 forecast, driven under jsdom:

> Current prediction · Labour majority: 20 · 335 seats on map
> In 10,000 simulations: hung parliament 63% · Labour largest party 99%

Labour 335, 233–382; Conservative 140, 80–201; Liberal Democrats 69, 50–75; Reform UK 41, 26–146.

- All 418 published tracker points already hold the map count, so no data changed.
- Holyrood, the US and past elections: full page markup compared before and after on 13 views; only the removed tickbox and note, a hidden header cell, a comment and the countdown clock differ.
- **Not checked: real browser layout.** For Phil, with `./server.sh`: the totals table at desktop and at 360 to 390px (estimated 295px of table in about 312px); the two subtitle lines wrapping on a phone; the right-hand panel lining up with the map once ranges load; the tracker with Uncertainty ticked.

Decisions:
- **Ask Phil:** the subtitle stays national under a region filter, as before, so with London selected it says "335 seats on map" while the table says 50. Alternative: filter-aware wording.
- **Tell Phil:** the tracker line is unsmoothed but its band is a trailing average over five updates, so the line leaves the band at about 7 of 5,421 published party-dates, by up to 16 seats. The smoothing is older and the note under the chart says so. Alternative: draw the unsmoothed band.
- "Current prediction · " stays in front, as every subtitle starts with its election's name.
- The first line uses the new wording before the ranges load, or if they fail, so it does not change under the reader.
- A tie reads "Labour and Conservative level as largest party: 325 seats each on map".
- When a majority is likelier than a hung parliament, the second line gives it first and keeps the hung chance.
- The page no longer reads the simulated mean, though the export still publishes it.
- A party with no stored range shows a dash. Equal seat counts sort by vote share. Old links with `&uncertainty=1` still load.
- The verifier was skipped: the round's only findings were two test gaps and a comment, all fixed.

### Piece 12 (builder, 2026-12-27)

Westminster > **Run date range** (`/westminster/model/range`): form, then a preview that runs no model, then **Run and overwrite** (needs a tick, separate unticked export box) or **Start the dry run**. Command: `run_uns_model.py --start-date S --end-date E --continue-on-error --progress-every 1`, plus `--lookback-days`, `--half-life-days` or `--dry-run` only if chosen.

- **Not checked:** the page in a real browser, and no real range run was made. For Phil: open the form and preview at desktop and phone width.
- Range mode computes every calendar date. Unlike the ordinary run it does not stop at the newest poll, so a date after it can become the site's current prediction at the next export. The preview warns of this.
- The live database holds 901 predictions (2024-07-05 to 2026-12-22), all with the old settings, so any partial range breaks the tracker line. The preview says so and names the range that would keep it whole.
- If the time limit ends a run, saved dates stay but the trends file is not rewritten until the next model run.

Decisions:
- Time limit 30 minutes plus 2 minutes a date; the ordinary run keeps 30 minutes.
- A real run rebuilds the preview first and asks again if it changed. A run finishing in the second or two before the slot is taken could still slip through.
- The first allowed date is 2024-07-05, the day after the election the model swings from. A test ties it to the model's baseline election.
- The runner now flushes its progress lines, so the job page moves and a run whose console has gone stops after the date in hand. Alternative: `python -u`, which changes the documented command.
- A stored prediction without uncertainty ranges counts as breaking the line; one with no polls behind it does not, as in the tracker.
- The page is its own module and blueprint. The preview is a GET, so it can be reloaded.

### Piece 13 (builder, 2026-12-27)

**Ask Phil again before any removal: the plan's description of 246, 248 and 259 was wrong.** It says the February file (248) has no voting-intention table. All three have one (checked in the files). All are client polls for Restore Britain:

| Poll | Question | Pollster's warning against comparing it with its tracker | Adjusted sheet |
|-|-|-|-|
| 246, 259 | "In a General Election, if there was a party led by Rupert Lowe MP, how would you vote" | Yes | Yes |
| 248 | How people would vote "tomorrow", asked the day after the party's launch | No | Yes, usable |

Our stored figures are wrong for all three: they include don't-knows and leave out that party's share, so they sum to 44 to 49. 248 could be repaired from its adjusted sheet (Con 12.6, Lab 15.1, LD 9.7, Reform 25.4, Green 20.1, Lowe's party 9.9, SNP 3.6, Plaid 2.0, Others 1.6) instead of removed. 252 is 16 and 17-year-olds only; its file is a 404. The list still holds all four.

**Dry run: 198 to repair, 4 to remove, 0 not repairable**, on a scratch copy (since deleted). Full output: `analysis/piece13-dry-run.txt`; it replaces piece 7's. Per pollster as piece 7, plus Find Out Now 289 (Others 2 → 11, sum 92 → 101) and 951 (3 → 12, 92 → 101), regions too.

- **Catch-up import:** it matches stored polls on pollster and fieldwork dates. None of the four is on the Wikipedia page today, so it would not queue them. If listed again, the three Find Out Now files would be refused (44, 45, 49) and 252 would fail to download.
- **Gap:** the refusal goes by the sum only, and the More in Common importer accepts 16 and 17-year-old polls, so a complete one would still import.
- **Stored model runs:** 200 of 901 used one of the four, and keep its id and weight until piece 9 regenerates them.
- **No sound stored poll is under 90.** The only others are 13 old BMG misreads (79 to 86, repaired to 99 to 101) and Lord Ashcroft's ten. No Restore Britain row is being dropped in the newest stored Techne, Deltapoll and Focaldata files.

Decisions:
- An id whose URL does not match stops the whole `--apply`, repairs included, before any download. Alternative: skip that poll.
- Find Out Now's small parties are added before rounding (951: 12.3 → 12). Alternative: add rounded shares, as the other importers do, giving 13.
- Stray SNP or Plaid shares in Find Out Now's English regions are not treated as faults: the files print them (82, 243, 986, 1075).
- Importers that do not collect unknown labels (Techne, Deltapoll, older Ipsos) say so in the refusal message.

Left alone: Find Out Now 2026 and 2156 have no stored respondent counts, though their files do; `--poll 2026 --poll 2156` would add them.

**Whole branch:** changed-lines coverage 99% (2,003 lines, 6 missed): `range_run.py:131` (unreachable return), `cli.py:74` (unreachable raise), `run_uns_model.py:2319` (error wrapper), and the `main()` lines of `fit_swing_types.py`, `run_backtest.py` and `repair_westminster_polls.py`.

### Piece 8 fix (builder, 2026-12-27, `52eb9dee`)

From Phil's manual check: with a majority the first line no longer carries a seat total ("Current prediction · Labour majority: 20"). Without one it keeps the largest party's seats and drops "on map". Changed inline, with tests; no separate review checks for this wording change.

