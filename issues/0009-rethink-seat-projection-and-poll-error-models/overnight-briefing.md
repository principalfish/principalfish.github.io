# Overnight briefing, 2026-12-27

What was done and decided while Phil was away. Everything here was delegated on 2026-12-26 ("Make your own planning decisions and brief me ... Make your own implemtnation decisions and brief me of them").

## Where it stands

The plan is written, GitHub issue 92 is filed, and the builder is running pieces 1 to 8 (started by Phil on 2026-12-27 at 06:48; the app had refused to start it overnight from the scheduled message).

## Needs Phil

1. **Piece 9, the live step:** repair stored polls and regenerate all 901 predictions. Not run.
2. **Piece 10, map shading:** wanted or not?
3. **Electoral Calculus data:** may the four older election pairs go in the public repo? Kept out for now (decision P1).
4. **Unpushed commit on local `master`:** `63489017` (remove TODO.txt) is not on GitHub, so the build branch and its PR carry it too until `master` is pushed.

## Facts found that correct what I told Phil

- **YouGov:** it is not that 49 of 50 polls lost their national row. The importer has never built one: 99 of 99 stored YouGov polls lack it.
- **BMG:** "sums to 85" was an average. Older polls sum to 79 to 86, and the three since September 2026 to 94 to 96.
- **Regional rows are wrong too, and that does move seats (found 2026-12-27).** All 42 Opinium polls store the SNP and Plaid Cymru as 0, because the importer does not know those labels. Leaving those zeros out moves the 2026-12-22 central count from Labour 335, SNP 24 to Labour 331, SNP 28; on other dates the SNP is up to 20 seats too low. Five Ipsos polls (224 to 227 and 1074) hold the wrong regional columns; leaving out their regions and the Opinium zeros together moves 2026-08-15 from Labour 275, SNP 12 to Labour 239, SNP 34. No Ipsos poll with this fault is in today's window. Script: `analysis/poll_faults.py`.
- **The YouGov and BMG faults do not move the central seats today.** Seats come from the regional rows, and no region currently falls back on the national figure. The faults affect the national averages shown, and the size of the national error.

## Planning decisions

| # | Decision | Why | Alternative |
|-|-|-|-|
| P1 | The four Electoral Calculus pairs (1987, 1992, 1997, 2005) stay in a local file, `~/dbs/westminster-backtest/historical-pairs.json`. Only the scores are committed. | Its site states no reuse terms and this repo is public. Publishing can't be undone. This changes what the ledger assumed. | Commit them, or ask Electoral Calculus first |
| P2 | Measure first: piece 1 freezes today's scores before anything changes | Pass marks need a baseline from the real engine, not my scratch copy | Trust the scratch figures |
| P3 | Put the swing rule in one shared function before changing it | It is written out in five places today | Change all five by hand |
| P4 | The rule's centre is the size of the fall: flat up to a 10% fall, fully proportional from 40% | 214 seats out over ten pairs against 226 for a fixed 0.6, and it does not jump when a swing crosses zero | Fixed 0.6 (the fallback) |
| P5 | Thresholds are not tuned to pass a pass mark. Alternatives are only reported | Tuning on ten elections would make the test meaningless | Search for the best thresholds |
| P6 | Only the swing-type spread is fitted. Seat and regional error scales stay | That is what was agreed. A suggested refit is reported | Refit everything |
| P7 | Flattening: stretch English regions by 1/0.82. The rule for choosing between the three versions is fixed in advance, and stretched wins near-ties | Stops the choice being made by looking at results | Pick the best scorer |
| P8 | One pollster is capped at 25% of the weight | Four pollsters carry about 22% each regionally today, so this is a guard and changes little now | 20%, which would bite today |
| P9 | The average speeds up only from 42 days before a known polling day, which is a setting left empty for now | No election date is stored and the page is a nowcast | Always use the faster average |
| P10 | Pass mark 2 needs at least 12 of 15 and at least whatever today's engine scores in the new harness | "Today's" was measured on an approximation; this takes the stricter of the two | Use 12 only |
| P11 | Ranges get their own "90% range" column. The vote-share range leaves the table and stays in the poll tracker | Matches the layout Phil sketched and fits a narrow panel | Range in brackets in the same cell |
| P12 | The subtitle leads with the map result, with a second line for the chances and no simulated seat number | It would otherwise say "hung parliament likely" and "Labour 310" beside a table saying 335 | Drop the chances altogether |
| P13 | The poll tracker's line is the map count too, inside the band | Otherwise the tracker shows 310 where the page shows 335 | Leave the tracker alone |
| P14 | The importer repair script is written and tested but only ever run as a dry run | Applying it writes to the live database | Leave repairs to re-imports, which can create duplicates |
| P15 | The model fix comes before the live regeneration, in one go | Changing settings changes the run fingerprint, which breaks the tracker line unless every run is redone together | Regenerate in stages |
| P16 | Piece 7 also fixes the Opinium, Ipsos and More in Common importers | Their faults are in the regional rows, so they move seats, and piece 9 regenerates everything anyway | Leave them for a separate issue |
| P17 | Piece 7 also repairs five Survation polls with missing regions | Same kind of fault, same script, and only a dry run | Leave them unrepaired |
| P18 | The console rerun page (piece 12) is built after piece 8, and starts with a quick preview | A dry run over a range computes every date, so it takes as long as the real run | Run the script's own dry run first |
| P19 | Piece 13: repair two Find Out Now polls, and make importers refuse a poll summing below 90 | Same fault as More in Common's, and it stops non-voting-intention files being stored again | Leave both |
| P20 | With no majority, the first line keeps the largest party's seats, without "on map" | Other elections' lines do, and there is no majority figure to give instead | Drop the count there too |

## Implementation decisions

**Piece 1 (50528748), backtest and baseline**

- Frozen scores for today's model: given the actual votes 256 / 150 / 106, exactly as planned. From campaign polls, 54 / 12 / 58 for 2017 / 2019 / 2024, against 52 / 12 / 58 in the plan. Ranges held: 11 of 15, against 12.
- The 2019 Ipsos polls were read with the 2017 layout; fixed, and 2019 stayed at 12.
- Ipsos poll 221 (2017) has shifted rows and is dropped, which moves 2017 from 52 to 54.
- Pass mark 2 keeps its floor of 12 although today's model scores 11, so it is slightly stricter than the "at least as often as today's" Phil agreed. If a later piece reaches 11 only, stop and ask Phil.
- Noticed, not changed: where a pollster reports a wide area (the North, say), the live importers copy its figure into every region, which is itself a flattening. Relevant to piece 5.

**Piece 2 (8efd0a6f), one swing rule**

- Refactor only: the backtest reproduces the frozen baseline exactly.
- Noticed, not changed: the page's own-prediction tool (`predict.js`) has its own flat swing, so after piece 3 it will differ from the forecast's rule. Phil's call later.

**Piece 3 (17105af6), the new rule: pass mark 1 met**

- Given the actual votes: 213 seats out against 256; the eight ordinary elections 104 against 106; 1997 27 against 40; 2024 82 against 110. Two elections get slightly worse (1992 24 against 22, 2017 7 against 4). The 10% and 40% thresholds were not tuned.
- From the real campaign polls: 2017 55 (was 54), 2019 13 (12), 2024 114 (58). The 2024 polls overstated the Conservative fall and Labour's share, and flat swing's own error happened to cancel that. `direction.md` section 2 had 117 for a fully proportional rule on those polls, so this is in line. Reported, not a pass mark.
- Ranges held: 10 of 15, against 11. The 2024 Conservative range is 16 to 133 (they won 121, so it holds); the Labour range is 412 to 542 (they won 411), a miss by one seat. Pass mark 2 needs 12 after piece 6, so it is at risk.
- Where a party is well below its regional share in a seat, a bigger regional fall can slightly raise it there. Small; no winner changed; documented.
- Piece 9 must also regenerate `uncertainty_validation_report.json`, which reads the live database.

**Piece 4 (a5b434d2), a swing-type draw per party**

- Central scores unchanged from piece 3 (213; campaign polls 55 / 13 / 114). Ranges held from campaign polls: 11 of 15 (10 after piece 3, target 12). Given the actual votes, six committed pairs: 22 of 30 (18 before this work).
- Fitted spreads: 0.59 for a falling party (11 cases), 0.28 for a rising one (9). Labour's 2.4-point fall in 2001 supplies 57% of the falling spread; without it, about 0.41. Kept, because dropping a case after seeing its effect is tuning.
- The agreed limits on a draw (-0.25 to 1.5) shift its average slightly: +0.13 for a party the rule treats as flat. Kept and documented.
- Refitting the other error sizes would suggest seat 4.05 to 4.44 (in use 4.9) and regional 2.52 (1.5). Reported, not applied, as agreed.
- Calibration now needs the local pairs file and fails without it.
- The console's Explore simulations cannot open the saved simulation file until the next model run.
- Labour 2024 now holds (range from 409, won 411). The nearest miss is the Conservatives in 2017, by two seats (range from 319, won 317).

**Piece 5 (b7232380), undoing the regional flattening: stretched version won**

- Campaign polls, seats out: stretched 49 / 19 / 102 (170); as polled 55 / 13 / 114 (182); half-way to England 65 / 14 / 131 (210). Ranges held: 12, 11 and 10 of 15. Today's model: 54 / 12 / 58 and 11 of 15.
- No gain without 2024 (68 either way), and the 0.82 was measured on the same three campaigns, so this is not an independent test.
- Sampling error is not stretched with the shares. Stretching it is arguably right, since multiplying a figure multiplies its error, and gives 13 of 15. Left out for now so that pass mark 2 is judged on the stricter version; Phil can decide after piece 6.
- Which parties count as polled still comes from the share as polled, so the stretch cannot drop a party.

**Piece 11 (14b773a8), each region gets its area's swing**

- Backtest scores identical to piece 5, because the harness already worked this way. Stretched still wins (170 seats out, 12 of 15); stretching between areas only scores 179 and 12.
- **What the new model says for 2026-12-22, before any poll repairs:** Lab 315, Con 142, LD 68, Ref 46, SNP 39, Green 5, Plaid 7, against the published 335, 140, 69, 41, 24, 5, 7. Labour loses the map majority (326 needed), so the map would say hung parliament.
- Most of the change comes from pieces 3 to 5; this piece alone moves Labour 319 to 315.
- Five Survation polls (214, 215, 1080, 1088, 1096) have zero shares for grouped regions. Added to piece 7's repairs (P17).
- Partly overlapping areas (Survation "South" beside "East of England") are not recognised as an area. Documented, not fixed.

**Piece 6 (34dde4dd), the poll average: pass mark 2 met, 15 of 15**

- Campaign polls, seats out: 40 / 21 / 72 (133). Today's model 54 / 12 / 58 (124); after pieces 5 and 11, 49 / 19 / 102 (170). Without 2024: 61 against 66. Ranges held 15 of 15 at each of seeds 1 to 10. The ranges did not get wider overall; the centres moved closer.
- The gain is the faster half-life (alone: 139 and 15 of 15; the cap alone: 157 and 12). It only applies in the six weeks before a polling day that has been set, and none is set, so the live forecast keeps the slower average for now.
- It is the same three campaigns as every other test, so not independent evidence.
- The stretch still wins its rule (133 against 140 as polled), but without 2024 it is now 3 seats worse. The new weights would measure it at 0.84, not 0.82; left at 0.82.
- Setting a polling day breaks the tracker line once, 42 days out. If it is set later than that, the runs already made inside the 42 days need regenerating.
- Automatic settings are now the default in the console, the command line and the backfill.
- 2026-12-22 forecast: Lab 316, Con 142, LD 68, Ref 45, SNP 39, Green 5, Plaid 7.

**Piece 7 (eaf5392a), importer fixes and the repair dry run**

- Dry run on a scratch copy: 197 polls listed, 196 repairable. YouGov 99, Opinium 42, BMG 16, More in Common 16, Survation 16, Ipsos 7. Output: `analysis/piece7-dry-run.txt`. `--apply` was never run outside tests.
- **Ipsos national figures switch from the all-adults table to likely-to-vote** (e.g. poll 227: Reform 30 to 34, Labour 27 to 25). It matches Ipsos's published headline in all seven polls, and the regions already used that table. The headlines were read from search results, not each release. Phil confirmed it on 2026-12-27 ("Keep it").
- Survation is 16 polls, not five: the importer missed two region header spellings and dropped Restore Britain.
- BMG's low totals came from reading a table that includes undecided voters, not from dropped labels as the plan said.
- The five Ipsos polls' "regions" were tenure, sector and satisfaction columns.
- Poll 252 (More in Common, 16 and 17-year-olds, sums to 79) cannot be repaired: its file is gone. 58 older More in Common files no longer download; only 252 has a fault.
- Left alone: low national sums at Find Out Now (four special-question polls), Focaldata (two) and Lord Ashcroft (by design, rescaled in the model). The new sum warnings go to the log, not the console's import preview.
- For piece 9: `--apply` downloads the files again, so its output must be compared with a fresh dry run Phil has seen.

**Piece 8 (8832609c), the page**

- On the published forecast: "Current prediction · Labour majority: 20 · 335 seats on map", then "In 10,000 simulations: hung parliament 63% · Labour largest party 99%". Table: Labour 335, 233–382.
- Not checked in a real browser. For Phil with `./server.sh`: the totals table at desktop and phone width, the two subtitle lines wrapping, the right-hand panel lining up with the map, the tracker with Uncertainty ticked.
- Under a region filter the subtitle stays national ("335 seats on map") while the table shows the region (London: 50). Phil confirmed: "Keep it national".
- The tracker line is the unsmoothed map count and its band a five-update average, so the line leaves the band at about 7 of 5,421 points, by up to 16 seats. Left; the note under the chart already says the band is smoothed.
- A tie reads "Labour and Conservative level as largest party: 325 seats each on map". A party with no stored range shows a dash. Old links with `&uncertainty=1` still load.
- The page no longer reads the simulated mean; the export still publishes it.

**Piece 12 (dac1ddd6), the console's Run date range page**

- Westminster > Run date range: a form, a preview that runs no model, then "Run and overwrite" (needs a tick; the export is a separate unticked box) or a full dry run. Tested on temporary databases only; no real range has been run.
- Not checked in a browser. For Phil: the form and preview at desktop and phone width.
- **Piece 9 will take 6 to 8 hours, not 1.6 to 3.5**: 901 dates at 24 to 33 seconds each. The page's time limit is 30 minutes plus 2 minutes a date.
- All 901 stored predictions carry the old settings, so rerunning only part of the range breaks the tracker line. The preview says so.
- A range is not capped at the newest poll, so a date after it can become the site's current prediction at the next export. The preview warns of it.
- A real run rebuilds the preview and asks again if it changed. The first allowed date is 2024-07-05.
- If the time limit ends a run, the saved dates stay but the trends file is not rewritten until the next model run.

**Correction (2026-12-27): the three Find Out Now polls on the removal list do ask a voting question**

- I told Phil the February file "isn't a voting-intention poll". Wrong: I read only its first question. Its second asks how people would vote, naming Rupert Lowe's party (checked in all three files). The builder found this in piece 13.
- 246 (2025-11-28) and 259 (2026-01-15) ask it hypothetically: "if there was a party led by Rupert Lowe MP". 248 (2026-02-14) asks it the day after Restore Britain launched, with the launch in the question.
- The stored figures come from the table that includes don't-knows and non-voters (44% to 52%), with the Lowe party skipped, hence sums of 44 to 49. The adjusted tables sum to 100, with the Lowe party on 9 to 10.
- Phil's "Remove them" was given on my wrong description, so I asked again. Phil confirmed on 2026-12-27: "Still remove them". All four stay on the removal list.

**Piece 13 (fb72d41e), two more repairs and the removal list**

- Dry run on a scratch copy: 198 to repair, 4 to remove, none unrepairable. Output: `analysis/piece13-dry-run.txt` (replaces piece 7's). `--apply` has not been run.
- Find Out Now 289 and 951: Others 2 to 11 and 3 to 12, sums 92 to 101.
- The removal list still holds all four (246, 248, 252, 259) until Phil answers on the three Find Out Now ones. 246 and 259 carry the pollster's own warning against comparing them with its tracker; 248 does not, and could be repaired from its adjusted sheet.
- An id whose source address does not match stops the whole `--apply` before any download.
- Importers refuse a national sum below 90, Lord Ashcroft excepted. The refusal goes by the sum only, so a complete 16 and 17-year-old poll would still import.
- 200 of the 901 stored model runs used one of the four polls; they keep it until piece 9 regenerates them.
- Find Out Now's small parties are added before rounding (951: 12.3 to 12), unlike the other importers.
- Whole branch: 99% of changed lines are run by a test (6 of 2,003 missed, all unreachable lines or command-line wrappers).
- The builder has stopped before piece 9 and set the issue to review.

## Log

- 01:02 resumed; code mapped by two read-only subagents.
- Plan written.
- GitHub issue 92 filed with the plan checklist.
- 01:10 builder start refused by the app on a scheduled turn; proposal card left (task_83295f08, expires after 7 days). Stopped there.
- 06:48 Phil started the builder from its card (session local_e307292a-bbd5-41ad-a9c1-a17c7436eba1); piece 1 in progress.
- Phil asked which polls are wrong; the check found three more importer faults, and piece 7 was widened (P16).
- Piece 1 review: the harness read the 2019 Ipsos polls with the 2017 area layout. `analysis/e2e.py` has the same fault, so its 2019 result, the 122 total and the 12 of 15 ranges need restating from the corrected baseline.
- Phil: run pieces 1 to 8 without stopping, brief on request, stop at a manual check or action.
- Piece 1 committed and pushed; draft PR opened; piece 2 started.
- Piece 2 committed and pushed; piece 3 started.
- Piece 3 committed and pushed, pass mark 1 met; piece 4 started.
- Piece 4 committed and pushed; piece 5 started. Open with Phil: an extra piece to stop copying wide-area poll figures into every region, and the page subtitle wording.
- Phil: do the wide-area fix (piece 11, straight after piece 5; script `analysis/copied_areas.py`), and put the seat total in the first line of the subtitle.
- Piece 5 committed and pushed; piece 11 started.
- Piece 11 committed and pushed; piece 6 started (pass mark 2).
- Piece 6 committed and pushed, pass mark 2 met; piece 7 started.
- Phil, through the Orchestrator: add a console page to rerun the model over a date range (piece 12, after piece 8).
- Piece 7 committed and pushed; piece 8 started.
- Phil: remove the four non-voting-intention polls. Piece 13 added, after piece 12.
- Piece 8 committed and pushed; piece 12 started.
- Piece 12 committed and pushed; piece 13 started.
- Removal of Find Out Now 246, 259, 248 reopened with Phil after the builder's finding.
- Piece 13 committed and pushed; builder stopped before piece 9.
- Phil checked the page: remove "335 seats on map" from the first line. Sent to the builder.
- Phil: page "otherwise looks good". Paused; the review waits for Phil, over Remote Control.
- Phil: "looks good" covers the console's Run date range page too. Manual checks for pieces 8 and 12 are done.
- Phil pushed local `master` (up to `0e309e6b`), so `63489017` no longer rides in PR 93 as an unpushed commit. Phil has paused.
- First-line fix committed and pushed (52eb9dee): "Labour majority: 20". Nothing is in progress; the review is next, on Phil's word.
