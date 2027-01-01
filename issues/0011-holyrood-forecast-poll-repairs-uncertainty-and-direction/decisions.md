# Decisions: Holyrood forecast: poll repairs, uncertainty and direction

Evidence: `analysis/first-findings.md`, `analysis/trial-of-issue-92.md`.

## Settled
- Use GitHub issue 97; no second one (2026-12-28, brief)
- Reruns, imports and exports each need Phil's go-ahead at the time (2026-12-28, brief)
- **The site shows the Holyrood forecast with ranges, and a poll tracker.** The prediction page stays off (changed on 2026-12-29: see the end of this list). (Phil, 2026-12-28: "Forecast with ranges"; "just make a visible prediction / polltracker on the page")
- **The importer is fixed so polls are stored properly from now on.** (Phil, 2026-12-28: "lets make the logic work properly for storing polls")
- **The stored 2021 to 2026 polls are repaired in this issue,** so the model can be tested on the 2026 election. This replaces the same day's decision to leave them. (Phil, 2026-12-28: "2021-2026 polls for 2026 should be referenced so maybe fixing saved polls should be part of this". Planner's reading: used to test the model on 2026, never counted for 2031.)
- **This cycle's polls are imported as part of this issue.** (Phil, 2026-12-28: "lets import the polls from this cycle as part of this issue")
- **Others is left out when list seats are shared out.** (Phil, 2026-12-28: "Yes, leave Others out")
- **Polls from before the last election never count** towards the forecast for the next one: nothing before May 2026 counts for 2031. (Phil, 2026-12-28: "should absoluitely not count polls from before the 2026 election for the 2031 forecast")
- **The poll window is longer than Westminster's 60 days, and is a setting in a config file.** (Phil, 2026-12-28: "i am happy to extend the 60 day period for holyrood for now - it should just be a setting in the config file")
- **Holyrood gets the map shading tickbox,** for constituencies; a list seat is not a contest. (Phil, 2026-12-28: "map shading abolutely yes", to the recommendation of constituencies only)
- **Match Westminster wherever possible.** (Phil, 2026-12-28: "do everything the same as westminster as much as we can"). Planner's reading: Westminster's error sizes, poll weighting, tracker charts and layout are the default, and any difference needs a reason.
- **Holyrood uses the same seat rule as Westminster,** inside each region, with the same settings to start with, and its results are checked. (Phil, 2026-12-28: "ok just use the same rule as westminster and see how it does")
- **Half-life of 30 days** for Holyrood, a setting. (Put to Phil on 2026-12-28 as going ahead unless he objects; no objection)
- **The issue and the ten-piece plan are approved.** (Phil, 2026-12-28: "Approve both") Approved as drafted, so with its two recommendations: a Constituency / List switch on the tracker's Votes chart, and pauses for Phil at pieces 6, 8, 9 and 10. He did not comment on either separately.
- **Piece 2, the poll refresh.** (Phil, 2026-12-28: "Start piece 2", given as accepting the four recommendations) Match a stored poll to the page by pollster, dates and ballot. Keep a stored sample size the page does not show. Update a poll that trips a warning, and show the warning. Remove unlisted polls only on a separate option, listed first, and refuse if the page gives no polls.
- **Removing unlisted polls has a stricter guard.** (Phil, 2026-12-28: "Fix both, then commit") It also refuses if the page matches none of the polls stored from it, or would delete more than 3 and more than a tenth of them. This replaces the first rule, which refused only when the page gave no polls.
- **Live step L1, the repair of the stored 2021 to 2026 polls, was approved and run.** (Phil, 2026-12-29: "Run the repair")
- **Piece 3 started as planned.** (Phil, 2026-12-29: "Start piece 3") Holyrood's settings file is required, so a missing one is an error; Phil was told and did not object.
- **A party with no constituency votes in a region takes the full Scotland-wide swing there,** unlike Westminster, which gives it none: Holyrood polls are Scotland-wide and count its support everywhere. (Phil, 2026-12-29: "Commit as recommended")
- **Westminster's validation report is regenerated once, at the end of the branch,** because its fingerprints of `swing.py` and `uncertainty.py` are out of date. It needs its own go-ahead then. (Phil, 2026-12-29: "Commit as recommended")
- **Piece 4, the poll average.** (Phil, 2026-12-29: "Start as recommended") Holyrood's polling day is set to 1 May 2031, so polls count for less time in the last six weeks. The last election's date is the baseline election's date in the database. Single-date and date-range runs both use the file's one-year window. Holyrood's averaging settings file is required.
- **A date the model fills in by itself is skipped if no constituency poll since the election covers it,** and the run says so. A requested date with none is an error. (Phil, 2026-12-29: "Commit as recommended")
- **With constituency polls but no list polls, the list uses the constituency swing,** as before, and the run says so. (Phil, 2026-12-29: "Commit as recommended")
- **Piece 5, the simulation.** (Phil, 2026-12-29: "Start as recommended") A poll with no sample size counts as 1,000 people, a setting, and the run says so. Constituencies get Westminster's local error; the list ballot gets none. Westminster's error sizes and 10,000 simulations to start with; piece 6 tests them.
- **Piece 5's diff is approved, with its four small findings fixed first.** (Phil, 2026-12-29: "Fix all, then commit") The two ballots' sampling errors are linked at 0.8, a setting; Phil was told, and the 90% seat ranges are the same from 0 to 1.
- **Piece 5's two further test gaps are fixed before the commit.** (Phil, 2026-12-29: "Fix both, then commit") For this piece, any more minor findings only about tests are recorded, not brought back.
- **Piece 6, the test on past elections.** (Phil, 2026-12-29: "Start as recommended") Each past forecast uses the model's own poll rule as of the day before polling. The 2016 and 2021 campaign polls are read once from Wikipedia into committed files, not the database. The report only scores today's settings; any change to them is Phil's decision after reading it.
- **Piece 6 is approved, report read, with its three small findings fixed first.** (Phil, 2026-12-29: "I've read it, commit") No change to the settings was asked for.
- **The wrong regions are corrected in this issue, as a new piece 7.** (Phil, 2026-12-29: "Add the piece") The old pieces 7 to 10 become 8 to 11. Correcting the database is its own live step, L1b, with its own go-ahead.
- **Piece 7 is started, for the regions.** (Phil, 2026-12-29: "Published figures", given as the answer that also starts it.)
- **The 2021 result on the 2026 boundaries stays on the site, corrected with Chris Hanretty's published figures and a credit.** (Phil, 2026-12-29: "Published figures"; then, after considering removing it, "ok never mind ignore me!! fix it and keep it") The 2026 result takes its gains, losses and swing from it. Phil was told that his repository states no licence and that the 2026 test is scored again.
- **Piece 7 is approved, with Hanretty's credit also shown under the map.** (Phil, 2026-12-29: "Commit, add credit") The incomplete sentence in `database.md` is fixed first. The database correction, L1b, still needs its own go-ahead.
- **Live step L1b, the region and 2021 result correction in the database, may be run.** (Phil, 2026-12-29: "Run the fix") This step only.
- **Piece 8 is started with the planner's recommendations.** (Phil, 2026-12-29: "Start as recommended") Every real run simulates, with `--no-uncertainty` to skip. Holyrood's settings fingerprint also covers the two sampling settings; Westminster's fingerprint does not change. With no list polls the list ranges are still published, and the docs say they are too narrow. Piece 7's two open minor points are included.
- **Piece 8 is approved, with its three small findings fixed first.** (Phil, 2026-12-29: "Fix all, then commit") A stored run with a far-future date is handled in the docs, not by rejecting future dates. Runs with hand-entered shares still become the current forecast.
- **Piece 9 is started as one piece, not split.** (Phil, 2026-12-29: "Keep as one piece") The full error budget, by party and region, is saved with each run; Phil was told that this choice includes it. The numbering stays at eleven pieces.
- **Piece 9 is approved after the manual review of the console pages, with its three small findings fixed first.** (Phil, 2026-12-29: "Pages fine, commit")
- **Piece 10 is started.** (Phil, 2026-12-29: "continue with piece 10", then three choices, each the recommended one) The poll tracker opens with SNP, Labour, Conservative, Green, Reform and Lib Dem ticked and Others unticked. Its Votes chart opens on Constituency.
- **The 1987 maps branch (PR 99) merges first.** (Phil, 2026-12-29: "Start now, 1987 first") Piece 10 doesn't wait for it, but this branch takes master in once PR 99 is merged and before piece 11 goes live. Phil merges.
- **Phil tried the site copy and asked for four things.** (Phil, 2026-12-29: "key over credit bottom right"; "are we planning to display ranges for lists and seats separaltely in their tables?"; "we want a predict 2031 page"; "we want credit like the 1987 has added for each  - however make this the final piece after that has merged and we have updated as we need its new credit page"; then "can the vote totals table show ranges that is" and "and maybe the seat popup for a list seat can show ranges? may not be easy") So: the region key is moved in piece 10; seat ranges by ballot in the table and ranges in the region's list popup; a Predict 2031 page; credits for each Holyrood election last.
- **The plan is now 14 pieces:** 10 finishes the page, 11 ranges by ballot, 12 Predict 2031, 13 go live, 14 credits. (Phil, 2026-12-29: "Yes, use that plan")
- **Piece 10 is approved once the region key and the tracker's note are fixed.** (Phil, 2026-12-29: "Fix both, then commit")
- **On Predict 2031, changing the constituency shares leaves the list votes alone.** (Phil, 2026-12-29: "Leave them as they are")
- 2026-12-30, Phil: PR 99 is merged, so master is merged into this branch now, before piece 12, not just before piece 13 ("elections are now merged, so merge in master next").
- **Predict 2031's heading is "User Input (forecast swing rule)", as on Westminster's.** (Offered as the default with piece 12's briefing; Phil, 2026-12-30: "loks good approve continue")
- **Piece 12 is approved as it is.** (Phil, 2026-12-31, after trying the page: "looks good")
- **"Use current forecast" uses the forecast's own swings, as a new piece before go-live.** (Phil, 2026-12-31: "cant we use the same process", then "Yes, do both") The run saves the swings it used and the button loads them. Shared code: Westminster follows when its prediction file carries swings. The same piece orders the forecast's list winners so only real gains are marked. The plan is now 15 pieces: 13 this one, 14 go live, 15 credits.
- **Piece 13 is approved once its two wording points are fixed.** (Phil, 2027-01-01: "Fix both, then commit")
- **L2, the import of this cycle's polls, may run.** (Phil, 2027-01-01: "Run the import") The importer's date gap (a range with both years is read as its first day; a date with no year is skipped silently) is fixed later, apart from this branch. L3 and L4 still need their own go-ahead.
- **The five US Senate tests that broke at New Year are fixed elsewhere, and ignored here for now.** (Phil, 2027-01-01: "tell the orchestrator to do it and ignore these tests for now") They are `TestSenateSpecialsEndToEnd` in `data/tests/test_us_model.py`. Any other failing test still counts.
- **L3, the daily forecasts from 26 June 2026 to 1 January 2027, may run.** (Phil, 2027-01-01: "Run the forecasts") L4 still needs its own go-ahead.
- **L4, turning the forecast on and exporting Holyrood into the worktree, may run.** (Phil, 2027-01-01: "Run the export") Nothing is committed until Phil has reviewed the pages.
- **Piece 14 is approved after the manual review, and master is merged in after it.** (Phil, 2027-01-01: "Pages fine, do both") The Gains filter's fault on past Holyrood results is fixed later, apart from this branch; it is in `todo.md`. The five US Senate tests are no longer ignored once master is in.
- **The wrong 2026 figures are corrected before the credits, as their own piece.** (Phil, 2027-01-01: "A - but curious how this happened. are we not importing these direct?") The plan is now 16 pieces: 15 this one, 16 credits. Each live step needs its own go-ahead.
- **The 2011, 2016 and 2021 Holyrood results came from Wikipedia.** (Phil, 2027-01-01, asked where they came from: "Wikipedia")
- **The 2026 map: credit Boundaries Scotland and do nothing more.** (Phil, 2027-01-01: "Just credit it") Phil was told its terms allow free use only for personal use or within an organisation.
- **Chris Hanretty's estimates: credit, without asking for permission.** (Phil, 2027-01-01: "Just credit him") Phil was told no licence is stated.
- **L5, importing the corrected 2026 results, may run.** (Phil, 2027-01-01: "Run the import") With it, as Phil was told: the four wording points are fixed, and Mid Scotland and Fife's list Others stays at 10,508, recorded as unofficial. L6 and L7 still need their own go-ahead.
- **L6, rerunning the daily forecasts on the corrected 2026 result, may run.** (Phil, 2027-01-01: "Rerun the forecasts") L7 still needs its own go-ahead.
- **L7, exporting Holyrood with the corrected 2026 result, may run.** (Phil, 2027-01-01: "Run the export") Writes only the branch's site files. Committing piece 15 is a separate approval.
- **Piece 15 approved to commit and push.** (Phil, 2027-01-01: "Commit and push")
- **Piece 16 (credits) may start with the recommended wording.** (Phil, 2027-01-01: "Start as recommended") The four lines under the maps, the Holyrood section on the existing credits page and the attribution years are in the plan's piece 16.
- **The credits are approved after Phil's manual review, and L8 (saving the five source lines) may run.** (Phil, 2027-01-01: "looks good, approve") L9 and the commit still need their own go-ahead.
- **`/review self` runs once piece 16 is finished.** (Phil, 2027-01-01: "then run the full review") Not taken as a go-ahead for L9 or the commit.
- **L9 (the last export) may run, and piece 16 may be committed and pushed if the export changes only `map-modes.json` and the full checks pass.** (Phil, 2027-01-01: "Yes, if checks pass")
- **`/review self` starts as soon as piece 16 is committed, without asking again.** (Phil, 2027-01-01: "once that is done, start the full review") Westminster's validation report therefore moves to after the review's fixes, since a fix to the shared forecast code would make it out of date again. It still needs its own go-ahead.
- **Review 01: fix all five findings raised so far, once the review is done.** (Phil, 2027-01-01: "fix all five once the review is done") They are: (1) `run_holyrood_uns_model.py` header says the poll import route runs the model; (2) its usage comment leaves out the ranges and trends files and the stored run; (3) the list-seat pattern is written twice (`trends.py`, `run_holyrood_uns_model.py`); (4) the latest-poll note shows the internal label "Ipsos (Holyrood list)"; (5) the single-simulation console page can't say "Not standing" for a party left out of the polls. Coverage findings, if any, go to Phil separately. Committing the fixes needs Phil's approval.
- **The review fixes also include the three missing tests, the comment about exporting after a run, and the corrected label in the committed `holyrood-prediction-meta.json`** (one string, no model run or database write). (Phil, 2027-01-01: "Yes, include them")

## Open
None.

## Assumed
- The tracker starts at the first poll of this cycle, 26 June 2026.
- Stored forecasts from before the change are replaced by daily ones from that date.
- 2026 result is the baseline, next election 2031.
- Window for now: every poll since the election, up to a year.
- One PR for everything.
- Importing again updates a stored poll that Wikipedia has since corrected; both ballots of the August Survation poll need it.
- The prediction code also leaves Others out (HR1), to match the forecast. HR2 and HR3 wait in `todo.md`, as the page stays off.
