# Plan: holyrood-forecast-poll-repairs-uncertainty-and-direction

**Build model:** claude-opus-5-6 (statistical code shared with the live Westminster forecast; mistakes are quiet)

Paths are relative to the repo root. `HR` = `data/models/holyrood/run_holyrood_uns_model.py`, `MC` = `data/models/support/monte_carlo.py`, `UNC` = `data/models/support/uncertainty.py`, `PA` = `data/models/westminster/poll_average.py`, `WIKI` = `data/importers/polls/holyrood/holyrood_wikipedia_import.py`, `EL` = `electionmapslogic`. Line numbers are from `master` at `8a68ea3a`.

## Context

### Settled decisions (from `decisions.md`)

- The site shows the Holyrood forecast with ranges, map shading and a poll tracker, and a Predict 2031 page. (The page was to stay off until Phil asked for it on 2026-12-29.)
- Match Westminster wherever possible; a difference needs a reason.
- Same seat rule as Westminster, inside each region, with the same settings to start with. Its results are checked and reported, not gated.
- Others is left out when list seats are shared out.
- Polls from before the last election never count: nothing before 7 May 2026 counts for 2031.
- The poll window is longer than Westminster's 60 days and is a setting in a config file. Half-life 30 days, also a setting. For now every poll since the election counts, up to a year.
- The importer is fixed; the stored 2021 to 2026 polls are repaired, to test the model on 2026; this cycle's polls are imported.
- Map shading is for the 73 constituencies. A list seat is a place in a region's order, not a contest.
- GitHub issue 97. One PR.
- No live step is implied: poll repair, imports, model reruns and exports into the repo each need Phil's go-ahead at the time.

### Assumed

- 2026 is the baseline and 2031 the next election.
- The tracker starts at this cycle's first poll, 26 June 2026. The one stored forecast (2026-08-24) is replaced by daily ones.
- Westminster's error sizes are borrowed; three Holyrood elections are too few to fit new ones.

### Evidence

`analysis/first-findings.md` and `analysis/trial-of-issue-92.md`. From polls to the day before, the merged average and rule put 9, 4 and 5 seats wrong in 2016, 2021 and 2026 (18 of 387), against 19 for today's method with Others left out. The 90% ranges held 14 of 16.

### How the code fits together

- **Importer:** `parse_polls` in `WIKI` reads cells by position. A bounded grid reader that resolves merged cells exists in `data/importers/polls/us/us_polls_common.py` (`expand_table`, `Cell`). Stored polls are skipped (`WIKI:415`), and `--dry-run` skips that check, so it reports every poll as new.
- **Stored polls, 2026 page:** 290, of which 26 are shifted, 3 lack the Greens, 2 are duplicates (ids 669, 798), and none has a sample size. Two shifted polls add up to 101 and 103, so a check on totals does not find them all. Real polls add up to 91 to 105. The page's Lead column is itself wrong in 7 of 304 rows.
- **Model:** `HR` swings both ballots flat from one Scotland-wide poll average, then `dhondt_allocate_ordered` shares out list seats with Others as one party. The average looks back 365 days with no stop at the last election.
- **Shared code:** the rule is in `data/models/support/swing.py`; averages and settings in `PA` and `UNC`; the simulation in `MC`, which handles one ballot, first past the post. `UncertaintyConfig.majority_threshold` defaults to 326 and a too-high value passes silently: Holyrood needs 65.
- **Storing and publishing:** `replace_output(uncertainty=)` in `data/models/support/persistence.py` is generic, but `persist_projection` (`HR:1329`) does not pass ranges. `data/export/uncertainty.py` fixes the file name (`:36`) and election type (`:139`). `data/models/support/trends.py:340,363` keep the latest run and break the line only for `model_uns`. `public_document` needs regional seat totals to add up to the national ones, so both must include list seats.
- **Site:** most of `EL` is generic. `certaintyAvailable` (`EL/uncertainty.js:126`) needs a chance for every called seat, so 56 list seats would hide the tickbox; the legend ranks parties over all visible seats (`EL/dom.js:2586`). The tracker takes one vote share per party, which is the constituency share for Holyrood.

### Constraints

- Never write to the live database; read it only with SQLite `mode=ro`. `DATABASE_PATH` in the shell does not redirect a script.
- `data/tests/data_guard.py` fails a run that changes published data files; tests redirect every new default output path.
- **Westminster's results must not change.** `test_westminster_backtest.py` pins its scores.
- Every pipeline stage shows its intermediate numbers in the data console.
- Another issue (0010, UK elections back to 1987) is being planned at the same time and may touch the manifest shell and the importers' results side.
- Code comments never point to planning documents.

## Approach

Fix the polls first, then the central forecast, then the simulation, then test on past elections before storing or showing anything. The console, site and live run follow.

Rejected:

- **Keeping flat swing:** level with the merged rule on three elections; Phil chose to match Westminster.
- **Applying the rule across Scotland instead of inside regions:** 20 seats wrong against 18.
- **Westminster's 60-day window:** one poll on 2026-12-28 and none from 2027-01-18.
- **A separate repair script:** Holyrood's polls all come from one page, so a refresh in the importer repairs them and handles later corrections too.
- **Win chances for list seats:** a slot number is not a contest. Regional seat ranges carry that information.

## Pieces

1. Read the Wikipedia tables properly
   - Files: `WIKI`; a shared table module under `data/importers/polls/`; `data/importers/polls/us/us_polls_common.py`; `data/tests/test_holyrood_import.py`
   - What: move the grid reader to a module both importers use; read Holyrood rows through it; strip footnotes from headings. Warn when a poll adds up to less than 90 or more than 106, when the Lead column disagrees by more than 1 point, and when a heading is not recognised.
   - Functions: `parse_polls`, `identify_party_columns`, `expand_table`
   - Depends on: none
   - Acceptance: a saved copy of the 2026 page gives 144 polls a ballot, with Reform and the Greens right.
   - Tests: a merged N/A cell over several rows leaves Reform under Reform (the regression test); "Greens[a]" is read as the Greens; event rows and the last-election row are skipped; an odd total, a lead mismatch and an unknown heading each warn; US imports are unchanged.

2. Refresh stored polls from the page
   - Files: `WIKI`; `data/console/holyrood/model.py` and its import form; tests
   - What: a refresh option that updates a stored poll whose figures or sample size differ from the page, keeping its id, in one transaction. It lists stored polls from the same page that the page no longer has, and removes them only with a separate option. A dry run shows new, changed, unchanged and unlisted polls with old and new figures. The console import shows the same preview.
   - Functions: `commit_polls`, a new comparison step
   - Depends on: 1
   - Acceptance: against a read-only copy of the stored polls, the dry run lists the 29 wrong polls, the missing sample sizes and the 2 duplicates, and no other changed figures.
   - Tests: changed figures replace all of a poll's rows and keep its id; a missing sample size is filled; an unlisted poll is only listed by default; polls from another page are never touched; a failure part-way changes nothing; a dry run writes nothing.
   - **Live step L1** (after this piece, with a backup): refresh both ballots from the 2026 page and remove the two duplicates.

3. Westminster's seat rule, and no list seats for Others
   - Files: `HR`; `data/models/holyrood/uncertainty_config.json` (new); `UNC`; tests; `data/docs/models.md`
   - What: swing constituencies by the shared rule inside each region. A region's list share moves by the Scotland-wide swing, since the region is the whole unit there. Leave Others out of the list allocation. Holyrood gets its own settings file, starting with Westminster's values and a majority of 65.
   - Functions: `project_constituency_seats`, `project_list_seats`, `dhondt_allocate_ordered`, `load_uncertainty_config`
   - Depends on: none
   - Acceptance: with no swing, the 2026 votes give the 2026 result in all eight regions; turning the rule off gives flat swing.
   - Tests: small, middling and large falls match `swing.py`; a rise is flat; a new party still gains; Others gets no list seat but keeps its votes; the 2026 result reproduces.

4. Shared poll average with Holyrood's settings
   - Files: `PA` moved to `data/models/support/`; `data/models/holyrood/poll_average_config.json` (new); `HR`; `data/console/holyrood/model.py`; tests; docs
   - What: use the shared average: half-life, window, the limit on one pollster, the speed-up near polling day. Settings: half-life 30 days, window at least 365. A poll counts only if its fieldwork began after the last election. Remove the repeated defaults in the model and console, and correct the docstring that says 28 days.
   - Functions: `collect_holyrood_poll_shares`, `PollAveraging.for_run`, `load_poll_average_config`
   - Depends on: none
   - Acceptance: a 2026-12-28 run uses only this cycle's polls; changing the file changes the window; Westminster's averages are identical.
   - Tests: a poll before the last election never counts, whatever the window; settings come from each parliament's own file; no pollster passes the limit; no polls since the election is a clear error, not a zero swing.

5. Two-ballot simulation
   - Files: a new module in `data/models/support/`; `MC` only where a step must be shared; `HR`; tests
   - What: simulate both ballots with the same national and regional errors, since past misses moved together (correlation 0.73 to 0.84). Count constituency winners, then share out list seats in every simulation. Report each party's total seats, vote range, chance of a majority and of being largest; seats by region, list seats included; and each constituency's win chances. Sampling error comes from the polls' sample sizes; a poll without one uses a stated default and is flagged.
   - Functions: a two-ballot runner over `draw_errors`, `project_seats_vectorised` and `summarise`
   - Depends on: 3, 4
   - Acceptance: with no error, every simulation equals the central forecast; seats always total 129; 10,000 simulations take seconds.
   - Tests: the no-error match on both ballots; regional totals add up to the national; the vectorised list allocation matches `dhondt_allocate_ordered` on random votes; the majority line is 65; the same date gives the same result; Westminster's pinned scores do not move.

6. Test on past elections
   - Files: new Holyrood backtest and its runner in `data/models/holyrood/`; campaign polls for 2016, 2021 and 2026 in `data/inputs/holyrood/`; a committed report; tests; docs
   - What: run the real model for 2011 to 2016, 2016 to 2021 and 2021 to 2026, given the actual votes and from the campaign polls. Score seats and constituencies wrong and how often the ranges held, against flat swing and today's average. The 2026 polls come from the repaired stored polls; 2016 and 2021 from Wikipedia.
   - Depends on: 5, and L1 for the 2026 polls
   - Acceptance: a report of the three elections. If it is clearly worse than the trial (18 of 387 seats wrong, ranges held 14 of 16), stop and take it to Phil.
   - Tests: the committed scores reproduce; the scoring functions on hand-worked cases.
   - Manual review: read the report before the forecast is stored or shown.

7. Put constituencies in their right regions
   - Files: `data/inputs/holyrood/constituency_regions.json`, `holyrood-2026-list.json` (its unused winners by region are grouped the wrong way), `holyrood-2021-2026boundaries.json` and `holyrood-2021-2026boundaries-list.json`; `data/importers/results/holyrood/import_holyrood_seats.py`; `electionmaps/data/maps/map-11.topo.json`, `map-12.topo.json` (region labels only); `data/models/holyrood/backtest.py`, `data/docs/holyrood-backtest.md`; tests; `data/docs/database.md`, `data/docs/models.md`
   - What: correct six entries. 2026 boundaries (map 12): East Kilbride, Hamilton, Larkhall and Stonehouse, and Midlothian South, Tweeddale and Lauderdale to South Scotland; Midlothian North to Edinburgh and Lothians East. Boundaries to 2021 (map 11): Midlothian South, Tweeddale and Lauderdale to South Scotland; Paisley to West Scotland. The map files carry each constituency's region too, for the region borders: map 12 needs all four, map 11 only Midlothian South (its Paisley is right). Map 12 uses the shortened names set in `map-modes-shell.json` ("Edinburgh and Lothian E"). The seat importer only creates seats today, so its `--refresh` learns to move a stored seat to the region in the file, listing each move, with a `--dry-run` that creates nothing. `rebuild_database.py` already passes `--refresh`, so a rebuild corrects regions too. Remove the backtest's `REGION_CORRECTIONS` and its "right regions" comparison, and regenerate the report. `database.md` wrongly says this importer reads the map files: correct it.
   - What, the 2021 result on the 2026 boundaries: it stays on the site and in the menu. Replace its votes on both ballots with Chris Hanretty's published recast (github.com/chrishanretty/sp2026_notionals, commit `0ff3f940`, `outputs/consty_notionals.csv` and `list_notionals.csv`). Add his constituency list votes up by the corrected regions, and count each region's constituency winners from the constituency file. Record the source, commit and credit in the docs.
   - Functions: `import_map_seats`, `main`, `with_correct_regions` (removed)
   - Depends on: 6
   - Acceptance: constituencies a region are, on the 2026 boundaries, Central Scotland and Lothians West 9, Edinburgh and Lothians East 9, Glasgow 8, Highlands and Islands 8, Mid Scotland and Fife 9, North East Scotland 10, South Scotland 10, West Scotland 10; on the older ones, Central Scotland 9, Glasgow 9, Highlands and Islands 8, Lothian 9, Mid Scotland and Fife 9, North East Scotland 10, South Scotland 9, West Scotland 10. The recast 2021 result is SNP 64, Con 31, Lab 21, Green 9, LD 4, his published total. The backtest from polls keeps 2016 and 2021 as they are; 2026 goes to 4 seats and 9 constituencies wrong (planner's trial), so 17 of 387; anything else is explained to Phil. On a copy of the database the dry run lists exactly six moves (seat ids 1646, 1651, 1721, 1776, 1783, 1786).
   - Tests: the recast result's seats by party match the published total, and its winners by region match its constituency file; region sizes on both boundaries; in each committed result, a region's constituency votes are within 6% of its list votes; the map files' regions agree with the input file, after the shell's renames; `--refresh` moves a seat and keeps its id, a plain run moves nothing, a dry run writes nothing, a second refresh finds nothing to move; a failure part-way changes nothing.
   - **Live step L1b** (after this piece, with a backup): correct the six seats' regions in the database, then re-import the recast 2021 result (elections 100003 and 4517 only, keeping their ids). The published result files change at L4.

8. Store and export the ranges
   - Files: `HR`; `data/export/uncertainty.py`; `data/export/export_elections.py`; `data/models/support/trends.py`; tests; `data/docs/export.md`
   - What: save the ranges with each run; write `results/holyrood-prediction-uncertainty.json` with an id matching the prediction, and constituency chances in the prediction file. The trends file gains bands, chances and line breaks. Running an older date no longer overwrites the current prediction, and a run over a range of dates writes the prediction for its last date.
   - Decided at the start (Phil, 2026-12-29: "Start as recommended"): every real run simulates, single dates and date ranges alike, and `--no-uncertainty` skips it. The stored settings fingerprint covers `poll_sampling_config.json`'s two Holyrood settings as well, for Holyrood only: Westminster's `config_hash` must not change, because its saved draws and validation runs are checked against it. With no list polls the list ranges are still published; the docs state that they are too narrow. Also from piece 7: a test of the source note on a recast stored with no votes, and the command to re-import 2026 in `database.md`.
   - Functions: `persist_projection`, `build_result_payload`, `resolve_output_paths`, `sync_uncertainty_file`, `trend_batch`
   - Depends on: 5, 7
   - Acceptance: a run into a scratch folder writes files whose ids match; Westminster's export is byte-identical.
   - Tests: matching ids; list seats carry no chances; an older date leaves the current files alone; a run without ranges removes the ranges file; the trends file keeps the latest run.

9. Console: results, error budget, history and simulations
   - Files: `data/console/holyrood/`; shared parts of `data/console/westminster/uncertainty/`; templates; `data/console/sections.py`; tests; `data/docs/console.md`
   - What: the pages Westminster has, for Holyrood: how each average is made up, each error's size, seat results and ranges, the history, a run over dates, single simulations and how one constituency's result is reached, with the list allocation shown round by round. Holyrood keeps its own raw simulation file.
   - Decided at the start (Phil, 2026-12-29: "Keep as one piece"): not split. The per-party and regional error budgets are saved with each run, in the stored summary, with no change to the database's structure; the pages say so plainly when a stored run has none.
   - Depends on: 5, 8
   - Acceptance: every figure on the public page can be traced in the console.
   - Tests: each page loads with and without a stored run; list votes are not counted seven times; Westminster's pages are unchanged; navigation tests.
   - Manual review: open the Holyrood pages in the console.

10. The site: ranges, shading and tracker
   - Files: `EL/uncertainty.js`, `EL/dom.js`, `EL/features/polltracker*.js`, `EL/features/predict.js`; `electionmaps/data/map-modes-shell.json`, `map-modes.md`; both bundles; `data/models/support/trends.py`; Vitest and pytest
   - Decided at the start (Phil, 2026-12-29): the tracker opens with SNP, Labour, Conservative, Green, Reform and Lib Dem ticked, Others unticked; the Votes chart opens on Constituency; piece 10 does not wait for PR 99.
   - What: leave list seats out of the shading and its legend. The tracker's Votes chart gets a Constituency / List switch where the data has both, so the trends file carries list shares. Manifest settings for the tracker, its default parties and the ranges file. Leave Others out of the list allocation in the prediction code too, so it matches the forecast. The forecast stays hidden until piece 13. After Phil's browser check: the region key stays inside the map and never covers the notes under it, and the tracker's Seats note no longer says that Holyrood's seats are all "on the map".
   - Depends on: 8
   - Acceptance: driven headlessly with Holyrood data, the All tab shows ranges, the shading box appears and colours 73 constituencies, and all four tracker charts draw. Westminster and US pages are unchanged.
   - Tests: shading with list seats that have no chances; the legend's order; ranges on All only; the Votes switch, and no switch for Westminster; Others wins no list seat in the prediction code.
   - Manual review: with Holyrood test data, look at the shading, ranges and tracker in a browser.

11. Seat ranges for each ballot
   - Files: `data/models/support/two_ballot.py`, `data/models/holyrood/holyrood_uncertainty.py`, `data/models/support/public_uncertainty.py`; `EL/uncertainty.js`, `EL/dom.js`; `map-modes.md`; the Holyrood uncertainty pages in `data/console/`, `data/docs/console.md`; both bundles; Vitest and pytest
   - Asked for by Phil on 2026-12-29: ranges for list and constituency seats in their own tables, and in the popup for a region's list seats.
   - What: each simulation already counts constituency and list seats apart and works out every region's list shares, but a run saves neither. Save, nationally and for each region: 90% ranges of constituency seats, of list seats and, by region, of the list vote. In the vote totals table the Constituency and List tabs get their own seat range column, for Scotland and for one region. The region's list popup shows each party's vote range and list seat range. Overall is unchanged. The data console's Holyrood results page shows the new ranges too, as every published figure is meant to be there.
   - Notes: the public file gains keys and keeps its schema name only if older files still read correctly. A run without the new figures shows no range on those tabs. The two ballots' ranges do not add up to the overall range, so nothing on the page should suggest they do.
   - Depends on: 8, 10
   - Acceptance: the saved ranges equal ranges worked out directly from the run's own simulations; simulated results for a given seed are unchanged; all three tabs and all eight region popups show ranges with Holyrood data; Westminster and US pages are unchanged.
   - Tests: ranges by ballot against the raw simulations; list range of a party that wins no list seats; tabs with and without the new figures; the region popup; no change for Westminster.
   - Manual review: in a site copy, the three tabs, a region's list popup, and the moved region key at narrow and wide widths (981 to 1175px and 641px are the tightest).

12. The Predict 2031 page
   - Files: `EL/features/predict.js`, `EL/features/predict-controller.js`, `EL/features/predict-view.js`; `map-modes-shell.json`, `map-modes.md`; `electionmaps` bundle; Vitest and pytest
   - Asked for by Phil on 2026-12-29 ("we want a predict 2031 page").
   - What: turn on the page for Holyrood. It works like Westminster's: opens on the 2026 result, has "Use current forecast", and uses the forecast's seat rule with the same settings (the page now adds every swing as the same points). Editing one tab changes only that ballot's votes; list seats still follow the constituency winners. (Phil, 2026-12-29: "Leave them as they are") Fix the two known faults: a shared link remembers the open tab, and a list seat is not marked as changed when only the order of winners differs.
   - Depends on: 3, 10
   - Acceptance: with no edits, exactly the 2026 result; with "Use current forecast", the forecast's seats, any difference explained by rounding of the shares shown; the seat rule agrees with the forecast's Python code on shared cases, for both ballots.
   - Tests: the rule on both ballots against figures from the Python code; the forecast loads into both tabs; the shared link; list seats with a changed order; a region over 100%.
   - Manual review: in a site copy, enter shares on both tabs, use the current forecast, share a link and reopen it.

13. "Use current forecast" gives the forecast exactly
   - Files: `data/models/holyrood/run_holyrood_uns_model.py`, `data/export/` (Westminster's prediction file), the shared code that writes both; `EL/features/predict.js`, `EL/features/predict-controller.js`; `map-modes.md`, `data/docs/models.md`; both bundles; Vitest and pytest
   - Asked for by Phil on 2026-12-31: "cant we use the same process", then "Yes, do both" (commit piece 12, then this).
   - What, the button: the page and the forecast share a seat rule but not its input. The forecast takes its swings from the polls; the page works them back from the forecast's final regional shares, which clamping at zero and scaling each seat to 100% have moved. So a forecast's prediction file also carries the swings it used, per region, party and ballot, and the button loads those. The grid still shows the forecast's final shares. Editing a cell replaces that party's swing in that region only; the others keep the forecast's. A shared link reopens to the same seats.
   - What, list seats: when the run gives out a region's list seats, each party first keeps the numbered seats it held in 2026, as Predict 2031 does since piece 12, so the Current prediction page marks only real gains (38 marked today, 7 real). Seat totals by party and region do not change.
   - Notes: shared code that turns on with the data. A file without swings behaves as today. Westminster's stored error budget already holds each region's central swing, so its export may be able to publish them without a new model run: check this. Westminster's page changes when Phil next exports its prediction, not in this branch. Links already shared must still open with the seats they gave. Settle in the look-ahead: whether the seat order changes only in the published file or in the stored rows too, and that the console's list-seat rounds still show the order the seats were won in.
   - Depends on: 12
   - Acceptance: for made-up forecasts with large falls, clamped parties and polls that do not add up to 100, the page's seats equal the Python forecast's in every constituency and list seat, for Holyrood and Westminster; without swings in the file nothing changes; the forecast's seat totals are unchanged by the new list order.
   - Tests: shared cases written by the Python code and read by Vitest, including ones where working back from shares gives the wrong seat; editing one cell after loading; the shared link, new and old; a file without swings; list order with gains, losses and no change.
   - Manual review: none planned. The live check is piece 14's.

14. Go live
   - Files: `electionmaps/data/` (exported files), `map-modes-shell.json`; `data/docs/`
   - Before it starts: PR 99 (issue 0010, the 1987 maps) is merged by Phil, then master is merged into this branch, the clashes settled and both bundles rebuilt. (Phil, 2026-12-29: "Start now, 1987 first")
   - What: import this cycle's polls, build a forecast for each day from 26 June 2026, unhide the forecast and export. The Predict 2031 page and the poll tracker reach the exported page here too.
   - Depends on: 1 to 13
   - Acceptance: the exported forecast matches the stored one, and the tracker runs from 26 June to the latest run; "Use current forecast" gives exactly the new forecast's seats; only list seats a party really gained are marked as gains.
   - Tests: the manifest test that Holyrood's forecast, tracker and prediction page are all listed; the rest is the live run's own checks.
   - Manual review: open the Holyrood page before it is pushed. **Remind Phil to check the credit too:** Chris Hanretty's name shows under the map on the 2021 result on the 2026 boundaries, and on no other Holyrood result. (Phil, 2026-12-29: "remind me to check the credit too once i do a manual check")
   - **Live steps,** each with its own go-ahead: **L2** back up, then import this cycle's polls, with the corrected August poll; **L3** run the daily forecasts, replacing the stored one; **L4** export into the repo, including every past Holyrood result, whose regions change with piece 7.

15. Correct the 2026 results
   - Files: `data/inputs/holyrood/holyrood-2026.json` (and `holyrood-2026-list.json` if its totals are wrong), `data/importers/results/holyrood/`, `data/docs/`; pytest; exported files at the end
   - Asked for by Phil on 2027-01-01: "A - but curious how this happened. are we not importing these direct?" (A: fix before the credits). The 2026 file was scraped from Wikipedia's results list, whose editors mistyped five figures and left one candidate out and another without a figure. See `analysis/holyrood-sources.md`.
   - What: make the official results the source of the 2026 constituency figures. Correct the five wrong figures; add the two missing candidates to Others (Moray's Les Durance, 106; Renfrewshire North and Cardonald's Jim Halfpenny, 610). Settle from the councils' declarations: Na h-Eileanan an Iar's Others (298 stored, 159 on parliament.scot, which leaves out Duncan MacPherson, 139, whom Wikipedia lists) and whether East Kilbride's Tim Kelly stood for Reform UK (parliament.scot says Independent). Check the 2026 regional list totals against official figures too. Record each figure's source beside the data, so a rescrape can't bring the errors back unseen.
   - Notes: check, but don't change, the same things for 2011, 2016 and 2021: Others, list totals, and 2011's four unresolved differences. Report what is found; any change to those years is Phil's choice. A change to a winner or a seat total stops the piece and goes to Phil.
   - Depends on: 14
   - Acceptance: every 2026 constituency figure, Others included, matches an official source or has a recorded reason; winners and seat totals are unchanged; the forecast is rebuilt on the corrected result, and "Use current forecast" matches it seat for seat.
   - Tests: the file against the official figures or totals for every constituency; the corrected seats by name; the importer on the corrected file, in a temporary database.
   - Manual review: none planned. Phil sees the old and new figures, and how the forecast's seats move, before each live step.
   - **Live steps,** each with its own go-ahead: **L5** back up, then import 2026 again; **L6** back up, then run the daily forecasts again; **L7** export Holyrood again.

16. Credits for the Holyrood elections
   - Files: `electionmaps/credits.html`, `map-modes-shell.json` (`creditsUrl`), importer source notes, `data/tests/test_credits_page.py`, `data/docs/database.md`; exported files
   - Asked for by Phil on 2026-12-29: "we want credit like the 1987 has added for each", as the final piece, after PR 99 is merged and in this branch.
   - What: every Holyrood election shows a source line under the map with a "Full credits" link, and the credits page covers them: results, boundaries, the polls behind the forecast, and what was edited. Chris Hanretty's credit for the 2021 result on the 2026 boundaries stays, and joins the page.
   - Settle before it starts: whether Holyrood goes on the same credits page or its own (the builder recommends a Holyrood section on the same page, with its title and intro widened and `test_credits_page.py` updated); where the 2011, 2016, 2021 and 2026 results and the boundary shapes came from, as the input files record no source; how to credit Hanretty's repository, which states no licence.
   - Settled by Phil on 2027-01-01: the 2011, 2016 and 2021 results came from Wikipedia, and it is credited; the 2026 map credits Boundaries Scotland and nothing more is done ("Just credit it"); Chris Hanretty is credited and not asked for permission ("Just credit him"). The credit claims no licence or permission.
   - Agreed wording (Phil, 2027-01-01: "Start as recommended"). Lines under the map, each with the "Full credits" link:
     - 2011, 2016, 2021: "Sources: Wikipedia, ONS (edited)."
     - 2021 on the 2026 boundaries: "2021 votes on the 2026 boundaries: estimate by Chris Hanretty. Map: Boundaries Scotland (edited)."
     - 2026: "Sources: Scottish Parliament, returning officers, Boundaries Scotland (edited)."
     - Forecast: "Sources: polls listed on Wikipedia, Boundaries Scotland (edited)." (Westminster's forecast has none; a deliberate difference.)
   - Agreed credits page: a Holyrood section on the existing page, with its title and intro widened. It gives the full 2026 sources (candidate names and one list figure from Wikipedia), links Wikipedia's two polling pages and says the polls are the pollsters' own, and carries the Scottish Parliament's licence sentence. Attribution years: 2021 for the older map, 2025 for the 2026 map, whose credit covers only the boundaries.
   - Source notes are written by a notes-only mode of the importer, so L8 rewrites no votes.
   - Depends on: 15, and PR 99 merged
   - Acceptance: every Holyrood election in the menu has a source line that agrees with the credits page, and every source is checked, not guessed.
   - Tests: the credits page against the stored notes; the link for each Holyrood election; the forecast's line too; the notes-only mode changes no votes.
   - Manual review: Phil reads the credits page and the line under each map.
   - **Live steps,** each with its own go-ahead: **L8** back up, then write the source notes; **L9** export again.

## Checkpoints
- [x] 1. The 2026 page is read correctly
- [x] 2. The dry run lists exactly the known faults
- [x] L1. Stored 2021 to 2026 polls repaired
- [x] 3. The 2026 result reproduces, with the shared rule
- [x] 4. Only this cycle's polls count
- [x] 5. The no-error simulation equals the forecast
- [x] 6. Past-election report read by Phil
- [x] 7. Every constituency in its right region
- [x] L1b. Regions corrected in the database
- [x] 8. Prediction, ranges and trends files agree
- [x] 9. Console pages traced
- [x] 10. Page checked with Holyrood data
- [x] 11. Ranges by ballot equal the run's own simulations
- [x] 12. Predict 2031 matches the forecast's rule
- [x] 13. The forecast button gives the forecast's seats
- [x] 14. Forecast live on the branch (L2, L3, L4)
- [x] 15. The 2026 result matches the official figures (L5, L6, L7)
- [x] 16. Every Holyrood election credited (L8, L9)

## Verification

After each piece: `./check.sh` from the repo root, `git diff --check`, and `npm run minify:electionmaps` after any change in `electionmapslogic/`. The coverage tool in `project.md` lists changed lines no test runs. Pieces that touch shared model code also confirm Westminster's pinned scores.

## Notes

- The prediction page's other two faults (its tab is not kept in a link; list seats can look changed when only their order differs) were left out until 2026-12-29 and are now in piece 12.
- Both ballots get identical shared errors, though past misses were correlated at 0.73 to 0.84. Piece 6 shows whether the ranges suffer.
- Piece 1: the grid reader keeps its name, `expand_table_grid` (the plan said `expand_table`), now in `data/importers/polls/wikitable.py`. Its 64-row limit on a merged cell is unchanged (longest today: 15).
- Piece 1: the importer finds no table on the 2016 and 2021 pages (their headings differ), as before. Piece 6 takes their campaign polls from Wikipedia and will meet this.
- Piece 1: the coverage check accepted these as not worth a test: the short-table guard in `parse_polls`, the "tied" spelling in the Lead column, and lines in `wikitable.py` that moved unchanged.
- Piece 1 committed as `5c4de288` (Phil: "Fix both, then commit"). Sample sizes over 7 digits read as none. A sample size of "0" still reads as 0, as before; downstream code treats 0 as missing in the poll bases but the calibration code rejects it.
- For piece 2, read-only on 2026-12-28: the 290 stored 2021 to 2026 polls (145 a ballot, none with a sample size) all carry the 2026 page's address, and the 2 duplicates are ids 669 and 798. The 4 polls of this cycle carry the next-election page's address, so matching "same page" on the address keeps the two apart.
- For piece 2, the planner matched stored polls to saved copies of both pages by pollster, dates and ballot, read-only on 2026-12-28 (`analysis/match-stored-polls.py`). 2026 page: 29 changed (ids 928, 935 to 941, 943 to 948, 993 to 1000, 1003 to 1009), 286 sample sizes to fill, 2 unlisted (669, 798), none new. Only 3 stored polls lack the Greens alone, so the 114 the old code misses today were stored correctly at the time. Next-election page: 2 changed (1092, 1093), 12 new. These are the dry run's expected results.
- Piece 2, settled by Phil on 2026-12-28: match by pollster, dates and ballot; keep a stored sample size the page does not show; update polls that trip a warning and show the warning in the preview; removal is a separate option, lists the polls first, and refuses if the page gives no polls.
- Piece 2: the dry run on a copy gave the expected results. 2026 page: 29 polls with changed figures (16 constituency, 13 list), 286 sample sizes to fill (27 of them on polls whose figures also change), 669 and 798 unlisted, none new. Next-election page: 1092 and 1093 changed, 12 new. A real refresh with removal on a second copy left 144 polls a ballot unchanged and none unlisted.
- Piece 2: each ballot is its own transaction, as each is its own import run. A pollster is now created only with its first stored poll. The console's removal confirm box is untested (no browser), accepted by the coverage check.
- Piece 2: L1 runs from the builder's worktree, as the code is not merged. The backup is copied aside first, because the hourly restic job would otherwise make an archive of the repaired database the newest one.
- Piece 2, removal guard tightened by Phil on 2026-12-28 after review: also refuses if the page matches none of the polls stored from it, or would delete more than 3 and more than a tenth of them.
- Piece 2 committed as `fe953def` (Phil: "Fix both, then commit"). Removal is refused when the page gives no polls, matches none of those stored from that address, or would delete more than 3 and more than a tenth of them (per ballot). A dry run shows the refusal and succeeds. A refusal on the constituency table stops the console before the list table. After the guard, a fresh copy still gave updated 144 and removed 1 a ballot.
- L1 run 2026-12-29 07:52 to 07:53 (Phil: "Run the repair"): updated 144 and removed 1 a ballot (669, 798); a second preview shows 144 unchanged. Backup before it: `~/dbs/elections-before-l1/elections-2026-12-29-075212.db.gz`, written there directly with `ELECTIONS_ARCHIVE_DIR`, because the database was unchanged since the 20:53 archive on 28 December (byte-identical), so a plain backup writes none. Against that copy only `polls` and `poll_rows` differ, and every touched poll is from the 2026 page: 286 sample sizes filled, 2 polls removed, `poll_rows` 43,638 to 43,615.
- End of branch, after the fixes from `/review self` (moved 2027-01-01): regenerate Westminster's `uncertainty_validation_report.json` once, against a scratch copy of the database, as the shared files it fingerprints changed in piece 3. Needs Phil's go-ahead at the time.
- Piece 3, approved by Phil on 2026-12-29 ("Commit as recommended"): a party with no constituency votes in a region still takes the full Scotland-wide swing there, unlike Westminster, because Holyrood polls are Scotland-wide (seat totals are the same either way today). Finding accepted: `uncertainty_validation_report.json` keeps out-of-date source hashes until the end-of-branch run above. Also: a missing setting is an error, and a seat or region whose shares all clamp to zero keeps its baseline shares.
- Piece 3 committed as `2350a451` and pushed.
- Piece 4, approved by Phil on 2026-12-29 ("Commit as recommended"): a date the model fills in by itself with no constituency poll since the election is skipped with a SKIPPED line, while a requested date is an error; with constituency polls but no list polls, the list keeps using the constituency swing and the run says so.
- Piece 4 committed as `f8868766` and pushed.
- Piece 5, approved by Phil on 2026-12-29 ("Fix all, then commit"). The ballots' sampling errors are linked at 0.8, a setting. For piece 8: a simulation summary's config hash does not cover the two sampling settings in `poll_sampling_config.json`, so stored ranges need them recorded as well. Known limit: with no list polls the list takes the constituency ballot's errors, so its ranges are too narrow.
- Piece 5 committed as `2f4e01c1` and pushed, after Phil's "Fix both, then commit" on the last two test gaps. A new module outside the plan's file list, `models/holyrood/holyrood_uncertainty.py`, holds the evidence and report, and `poll_sampling_config.json` the two Holyrood-only settings. Only single-date dry runs simulate.
- Piece 7 (regions) added by Phil on 2026-12-29 ("Add the piece"); the old pieces 7 to 10 became 8 to 11. Commits 1 to 6 say "n/10".
- For piece 7: between L1b and L4, an export from another branch would publish the new regions in the tables with the old borders on the map. The 1987 maps branch (issue 0010) shares the database, so its planner chat needs telling before L1b.
- Piece 6 committed as `cf647af8` and pushed (Phil: "I've read it, commit"), with the three open low findings fixed first and the re-check clean. The report's region section and `REGION_CORRECTIONS` describe the database as it is until piece 7.
- For piece 7, a second fault: the 2021 result recast on the 2026 boundaries. `holyrood-2021-2026boundaries-list.json` gives constituency winners by region that disagree with its own constituency file (West Scotland 8 winners for 10 seats), and the importer shares out list seats from them. Stored and published: SNP 65, Con 30, Lab 21, Green 9, LD 4. Winners counted in the right regions: 64, 31, 22, 8, 4. The planner also compared it with Chris Hanretty's published recast (github.com/chrishanretty/sp2026_notionals, `outputs/`): the same winner in all 73 constituencies, but different votes in 38 of them and in five regions' list votes; our file's source is not recorded. Published totals: Hanretty 64, 31, 21, 9, 4; Ballot Box Scotland 63, 31, 21, 10, 4. With Hanretty's votes the 2026 backtest from polls has 4 seats and 9 constituencies wrong (now 5 and 8), and from actual votes 4 seats wrong (now 3). The 2031 forecast does not use this result. His repository states no licence.
- For piece 7, the recast 2021 result again (2026-12-29): Phil first chose "Published figures", then "lets not worry about this map actually" and "we can remove it now the 2026 election has passed". But the 2026 result compares itself with it (`comparisonElectionId` is `2021-holyrood-2026`), so removing it loses the 2026 page's gains, losses and swing. The 2021 result on the old boundaries cannot stand in: 52 of 73 constituency names and 42 of 56 list places match. The 2026 backtest also starts from its votes. Settled by Phil on 2026-12-29: "ok never mind ignore me!! fix it and keep it", so it stays, with the published figures.
- Piece 7 committed as `a98e7cf2` and pushed (Phil: "Commit, add credit"). Five constituencies (six seat rows) move. The exporter needed a change for the credit: it carries the recast result's entry over from the existing manifest, so it now takes that entry's `sourceNote` from the database, matched by result file. Two minor re-check points stand (`findings.md`): no test of the note on a recast stored with no votes, and `database.md` gives no command to re-import 2026 after a region change.
- For L4: a full export from this branch also writes the older UK general elections that issue 0010 has put in the live database (seen in a rehearsal on a copy). Export with `--sections holyrood`.
- L1b run on 2026-12-29 at 18:04 GMT (Phil: "Run the fix"): six seats moved; elections 100003 and 4517 re-imported with ids kept; 100003 has the source note. Archives in `~/dbs/elections/`: before `elections-2026-12-29-160308.db.gz`, after `elections-2026-12-29-180626.db.gz`. Nothing exported.
- Piece 8 committed as `58ae43c0` and pushed (Phil: "Fix all, then commit"). Westminster's exports were byte-identical on a database copy. `export_elections.py` needed no change. The older-date rule compares with the latest run on any map. One minor wording point stands (`findings.md`). Hand-entered-shares runs still publish; the shared trends file is on the to-do list.
- For piece 9: only the overall poll-average error budget is stored; per-party and regional budgets are printed, not saved. Only the latest-dated run keeps regional ranges and constituency chances, and raw draws are not saved.
- Piece 9, committed as `3be52399` and pushed (Phil: "Pages fine, commit"): no database schema change. New setting `HOLYROOD_SIMULATIONS_PATH` (default `/home/philiph/dbs/simulations/holyrood-latest.npz`); it must differ from `SIMULATIONS_PATH`. The raw file is written only by the latest-dated run on any map (Westminster checks its own map). The existing Holyrood output page and outputs chart counted list votes seven times; both fixed. The Holyrood hub has no published-export panel; regional list-vote ranges are not stored, as the site does not show them.
- For piece 10: once the trends file carries list shares, add them to the table in `data/docs/console.md` of where each public figure is shown, and to its test.
- Piece 10, paused for Phil's browser review: beyond the plan's file list it also changed `state.js` (`Seat.isListSeat`), `fragments/polltracker.html` and `data/models/support/public_uncertainty.py` (list ranges, only where a run stored them). Ranges on All only needed no engine change. The Holyrood trends file is written by the model runner (or `scripts/rebuild_model_trends.py --model holyrood --map-id 12`), not by the export, so L3 writes it and the prediction files into the worktree.
- Plan grown from 11 to 14 pieces by Phil on 2026-12-29 ("Yes, use that plan"), after trying the site copy: 11 (ranges by ballot) and 12 (Predict 2031) are new, go live moved from 11 to 13, and 14 (credits) is last. Commits 7 to 9 say "n/11".
- Piece 10 committed as `1abb3cd9` and pushed (Phil: "Fix both, then commit"). The region key moved into a `.maps-map-area` wrapper around the map (its only effect on Westminster and US pages is that wrapper); its width cap and the shading box's were worked out from font metrics, not seen in a browser, so piece 11's review should check the key at about 981 to 1175px and at 641px. The key now sits under the seat popup (it was above it).
- Piece 11 committed as `eb7c3965` and pushed (Phil: "Pages fine, commit"), with the long comment line re-wrapped. New optional keys `constituency_seats` and `list_seats` (national and per region) and `list_vote` (per region), for every simulated party, beside `parties`. Also changed, outside the file list: `run_holyrood_uns_model.py` (it builds the public file from the simulation, not the stored summary), `monte_carlo.py` (a function made public, no behaviour change) and the shared console uncertainty route and template. The note on close constituency contests is hidden on the List tab.
- Master merged in as `bfc3f360` (2026-12-30, Phil: "elections are now merged, so merge in master next"). Settled by hand: the region key's `.maps-map-area` wrapper kept, with master's move of the choropleth legend into the map; the legend is capped beside the region key like the shading box; master's legend test now looks for the notes in the map's section. Westminster and US pages matched master apart from the wrapper. For piece 14: `credits.html` covers Westminster and the EU referendum only, and `test_credits_page.py` fixes its four source entries, its intro wording and Westminster's `creditsUrl`.
- Piece 12, paused for Phil's review (2026-12-30). Outside the file list: `dom.js` (one comment), `data/tests/test_swing.py` and `test_export_manifest.py`, a new shared fixture `holyrood-swing-rule.json`, `data/docs/models.md`. Open point: "Use current forecast" gives the forecast's seats today, but not for every forecast, as the page works back from final regional shares (the acceptance line assumed only rounding could differ). Westminster's button is 10 constituencies out on the committed data.
- For piece 14 (go live), rehearsed on a scratch copy with the merged code: L2 adds 6 polls a ballot and corrects ids 1092 and 1093; L3 wrote 188 dates in 2.5 minutes; L4 changes `map-modes.json` and every past Holyrood result file. The forecast view marks list seats as gains where only their order differs from 2026 (38 marked, against 7 real on the same result in Predict).
- 2026-12-31: piece 12 approved by Phil ("looks good"; "Yes, do both"). Its open point became piece 13, so go live is 14 and credits 15; earlier notes use the old numbers.
- Piece 12 committed as `aa4a20e8` and pushed (2026-12-31, Phil: "looks good"; "Yes, do both" to committing it and making the forecast button exact next). Its button finding stays open in `findings.md`, for the new piece before go-live.
- Piece 13, paused for approval (2026-12-31). Prediction files gain `swings` (ballot, region, party); shared links carry them under `f`. Outside the file list: a new `data/export/forecast_swings.py`, the console's export preview, Holyrood output page and `console.md`, `public_uncertainty.py`, the engine README. Accepted without a test: the zero-turnout early return in `predict.js`. Rehearsed on a fresh scratch copy: L2 as before, L3 wrote 189 dates, L4 changed the manifest and the five past result files; the button then gave the forecast's 73 constituencies and list seats, and the Current prediction page marked 7 list gains (38 before). Two list shares differ by 0.01 points between the two views.
- Piece 13 committed as `09b54e25` and pushed (2027-01-01, Phil: "Fix both, then commit"). The two wording findings were fixed first; their tests, the lint and a docs re-check pass.
- Go-live check (2027-01-01): master unmoved; the poll page has no 2027 table or polls; L3 to 2027-01-01 (190 dates, about 2 minutes) and L4 pass on the scratch copy. Noticed in the shared date parser: a range written with both years ("28 Dec 2026 – 3 Jan 2027") is read as its first day only, and a date with no year is skipped silently. No row on the page is written either way.
- Live step L2 done 2027-01-01 (Phil: "Run the import"). 12 polls added (ids 2286 to 2291 constituency, 2292 to 2297 list); 1092 (Labour 17 to 19) and 1093 (Labour 17 to 18, Reform UK 18 to 17) corrected; only `polls` and `poll_rows` changed. Backup, read back before the write: `~/dbs/elections-before-l2/elections-2027-01-01-085936.db.gz`. L3 and L4 not run.
- Live step L3 done 2027-01-01 (Phil: "Run the forecasts"). 190 dates (26 June 2026 to 1 January 2027), none failed; election ids 107289 to 107478 with ranges replace the one 2026-08-24 run (101292). Only `elections`, `votes` and `model_uncertainty` changed. Latest: SNP 53, Labour 21, Reform 16, Greens 15, Conservatives 14, Lib Dems 10. Button and forecast page agree seat for seat; 7 list gains marked. Backup, read back before the run: `~/dbs/elections-before-l3/elections-2027-01-01-090422.db.gz`. Four result files are changed in the builder's worktree and not committed (`holyrood-prediction-uncertainty.json` is new). L4 not run.
- Live step L4 done 2027-01-01 (Phil: "Run the export"). Wrote `map-modes.json` and the five past Holyrood result files; the database was not written and no other page's data changed. The 2011, 2016, 2021 and 2026 files differ only in the moved regions; the 2021 recast on the 2026 boundaries also carries the figures re-imported at L1b (64, 31, 21, 9, 4). Piece 14 paused for Phil's manual review, nothing committed. The review copy matches the worktree.
- Piece 14 committed as `9090ca7b` and pushed, then master (`a87d51cf`, the US Senate year fix) merged as `5e3165c8` (2027-01-01, Phil: "Pages fine, do both"). The Gains over-marking on past results and the date parser's both-years gap are left for later.
- 2027-01-01: correcting the 2026 results became piece 15 and credits piece 16; the live steps of the credits are now L8 and L9. Earlier notes use the old numbers.
- Piece 15, paused before L5 (2027-01-01). Na h-Eileanan an Iar's Others is 159, not 298 (declaration); East Kilbride stays Reform UK. Two regional list totals were also wrong. Outside the file list: `data/docs/holyrood-backtest.md` regenerated (the 2026 result is one of its inputs), `data/archive/` notes, `holyrood-2026-sources.json` (new). Rehearsed: L5 keeps election ids; L6 leaves every winner and Scotland-wide party range as it was (some narrower ranges move slightly); L7 changes only `holyrood-general-2026.json`. For piece 16: 2026 figures are now official (the Parliament licence asks for its attribution line); candidate names are still Wikipedia's.
- Live step L5 done 2027-01-01 11:38 (Phil: "Run the import"). The ten changes and nothing else: only `votes` differs from the backup, for elections 100015 (415 rows to 416) and 101288 (392), ids and all 129 winners kept. Backup, read back before the write: `~/dbs/elections-before-l5/elections-2027-01-01-113657.db.gz`. Phil's yes also covered fixing the four wording findings and keeping Mid Scotland and Fife's list Others at 10,508, recorded as unofficial. L6 and L7 not run.
- Live step L6 done 2027-01-01 11:45 to 11:47 (Phil: "Rerun the forecasts"). 190 dates, none failed; only Holyrood forecast runs differ from the backup (190 replaced, ids 107479 to 107668). No seat, winner or Scotland-wide party range moved. Three narrower seat ranges moved by one at one end (Reform UK's Scotland-wide constituency seats 0 to 2, now 0 to 3; SNP in region 67, 7 to 9, now 8 to 9; Lib Dems in region 74, 0 to 1, now 0 to 2), and some regional vote-share range ends by 0.1 or 0.2. Backup, read back before the run: `~/dbs/elections-before-l6/elections-2027-01-01-114518.db.gz`. On a scratch copy with the corrected 2026 file exported, the button matched the forecast in all 73 constituencies and 8 list regions. L7 not run.
- Live step L7 done 2027-01-01 (Phil: "Run the export"). Only `holyrood-general-2026.json` changed, in the ten corrected figures; winners and seat totals the same; the database was not written. On the real files the button matches the forecast in all 73 constituencies and 8 list regions. `./check.sh` passes. Piece 15 paused for Phil's approval to commit.
- Piece 15 committed as `7375c8f1` and pushed (2027-01-01, Phil: "Commit and push").
- Piece 16, paused before L8 (2027-01-01). The 2026 map's coastline origin is unrecorded, so the page says "Constituency boundaries". ONS's licence page requires the OS line but does not define its year; 2021, the boundaries' year, is used. Ballot Box Scotland states no reuse terms on its about pages and is not credited. Two tests of the committed `map-modes.json` fail until L8 and L9. Rehearsed on copies: L8 changes `source_note` on five elections only; L9 changes `map-modes.json` only.
- Live step L8 done 2027-01-01 12:51 (Phil: "looks good, approve"). `source_note` set on the five Holyrood constituency elections (4503, 100001, 100002, 100003, 100015); against the backup nothing else differs in any table. Backup, read back before the write: `~/dbs/elections-before-l8/elections-2027-01-01-125034.db.gz`. L9 not run.
- Live step L9 done 2027-01-01 (Phil: "Yes, if checks pass"). Only `map-modes.json` changed: six Holyrood source notes and the two Holyrood settings, byte for byte the rehearsed file; the database was not written. `./check.sh` passes (pytest 8994, Vitest 1879). Piece 16 committed as `f80156b5` and pushed.
- All pieces done 2027-01-01. Changed-lines coverage against `origin/master`: 98% (33 of 3291 lines uncovered).
- Westminster validation report rehearsed to a scratch path (2027-01-01, 83 s): against the committed report only `numpy_version` (2.5.5 to 2.6.0), four source hashes and `report_hash` differ. It uses the committed frozen inputs, not `westminster-latest.npz`. Not written to the repo.
- Review 01 fixes (five findings) are made and checked, uncommitted: ./check.sh exit 0 (pytest 9000; Vitest 1879 passed, 3 skipped); six new tests fail without the fixes. New module data/models/support/seat_names.py. Held: the re-check and review request, three tests, the export docstring line, and the committed holyrood-prediction-meta.json. Runs stored before the fix have no region polling_exclusion, so their single-simulation page shows no "Not standing" note.
- Review 01 fixes committed `8d35ef3f` and pushed (2027-01-01, Phil: "Commit and push"), 14 files. Accepted and left: the ballot labels "Holyrood" / "Holyrood list" are written by the importer and matched by the model's pattern; it works today and the importer's tests pin both strings.
- Westminster's validation report regenerated from the scratch database copy, committed `330c5797` and pushed (2027-01-01, Phil: "Yes, do all three"): six lines changed (numpy version, four source hashes, report hash), no result changes; 97 validation tests pass.
