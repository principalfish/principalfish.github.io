# Predict page audit, 2026-12-28 (code at bb192df2)

Rerun the same day on the uncommitted branch with the forecast's seat rule: H1 (President 286 against 302; Westminster 24 seats differ), H2, H3, M1, M2, M3 and M6 are unchanged. M4 was not rerun. M5 is smaller: England typed 20/18/13/14/30 gives 20.75/17.94/12.76/14.39/30.46, Reform 60 gives 59.00, Reform 0 gives 1.57 and no seat. L1 is fixed.

Method: the real page entries, bundled with esbuild and run under jsdom against the exported data. The harness is `h.cjs` (page driver) in this folder. `verify.cjs` and `v2.cjs` reproduce most findings, and each finding names its script. The shipped `.min.js` bundles were rebuilt and match the source byte for byte. Nothing was changed in `site/`, and no fix below has been applied; the only one tried in the harness is H3.

Everything marked **confirmed** was reproduced by running. Paths are relative to `electionmapslogic/`.

**Holyrood has no Predict page today.** `parliamentFeatures.holyrood.features` is `["postcode"]`, so `?view=predict&parliament=holyrood` opens the 2026 result. I tested the Holyrood engine by adding `predict` to the manifest in memory. Its findings are listed separately because no reader can reach them now.

## High: wrong numbers on the page

### H1. "Use current forecast" rounds the forecast to whole points, which changes seats. Confirmed (`t8.cjs`, `u4.cjs`, `verify.cjs pres`)
- Where: `features/predict.js:90` (rounds baseline and forecast shares), `:727-731` (swing = rounded minus rounded), `:966-975`, `:638`.
- Steps: US President > Predict 2028 > Use current forecast.
- President: the page gives Democratic 286, Republican 252. The forecast page says 302 to 236. North Carolina goes to the wrong party (page 48.65 / 48.86, forecast 49.37 / 49.00).
  - South Atlantic moves 47.74 to 49.47 Dem and 50.79 to 48.92 Rep, but the page applies +1 / -2 instead of +1.73 / -1.87.
  - Unrounded swings through the same engine put North Carolina right. They leave one other miss (Nevada, 6 EV: 308 to 230).
- Westminster: 9 seats change from rounding alone.

| Westminster | Lab | Con | Ref | SNP |
|-|-|-|-|-|
| page (rounded swings) | 321 | 137 | 53 | 24 |
| same engine, exact swings | 324 | 136 | 50 | 26 |
| forecast | 306 | 140 | 51 | 42 |

  - 36 seats differ from the forecast in all; 29 still differ with exact swings, which is the known uniform-swing gap.
  - Largest swing errors: East of England Labour 0.87 points, East of England Reform 0.83, Scotland Labour 0.76. The mean is 0.25.
- **Not fixed by the planned model change:** the swings fed to any new method are still rounded twice.
- Typed values have the same bias, up to 0.5 points. England Labour is really 34.48 but shows 34, so typing 20 means a swing of -14, not -14.48.
- Fix: keep exact shares beside the displayed integers. Swing = typed value minus exact baseline for a typed cell, exact minus exact for a forecast-loaded cell, and zero for an untouched cell. Links need the forecast values to one or two decimals.

### H2. The England (or National) row shows the last election's shares while the regions below hold the prediction. Confirmed (`t4.cjs`, `t11.cjs`, `verify.cjs`)
- Where: `features/predict.js:931` (clears the aggregate input on expand), `:971` (skips it on forecast load), `:655-659` (falls back to baseline); drawn at `features/predict-view.js:281-283`.
- Steps: Westminster Predict > Use current forecast.
- England row reads Lab 34, Con 26, LD 13, Green 7, Ref 15: the 2024 result. The projection on the map is 28.7 / 23.5 / 10.6 / 9.7 / 22.1.
- It also happens by hand: type England 20/18/13/14/30, Submit, Show regions. The typed numbers vanish and the row reads 34/26/13/7/15. The President National row stays at 48/50 after loading a forecast of about 50/48.
- Fix: when expanded, show the turnout-weighted average of the region rows, or a dash.

### H3. US Senate: Ohio and Florida are compared with the wrong election, and left out of the totals' ± column. Confirmed (`u2.cjs`, `verify.cjs senate`, `v2.cjs`)
- Where: `features/predict.js:133-141` (the copy keeps `previous`), read at `dom.js:1579` and `state.js:1920`.
- Cause: both seats swing from their 2026 specials, and those rows carry a `previous` result (2022). The popup and the ± column use `previous` in place of the Predict baseline.
- Steps, no edits: open Senate Predict > Ohio. The popup says "FROM Republican", Dem +3.22, Rep -8.06. It should show no change. Florida shows Rep -6.83, Dem +6.73.
- Steps, with a swing: National Dem 44, Rep 54, Submit. Six seats flip, including Ohio (18-16 becomes 24-10). The table says +5 / -5, while the Full Senate tab says +6 / -6. The seat list marks Ohio as a gain but its popup does not.
- Fix: set `previous: null` in `cloneBaselineSeat`. Clearing it in the harness gave +6 / -6 and a correct Ohio popup.

## Medium: wrong in some states

### M1. "Hide regions" silently discards the prediction, and the map no longer matches the grid. Confirmed (`t4.cjs`, `t11.cjs`)
- Where: `features/predict.js:933-942`, `features/predict-view.js:249-255`.
- Steps: type an England prediction (Reform 289 seats), Submit, Show regions, Hide regions.
- The England row returns to 34/26/13/7/15 while the map and header still say Reform 289. Share now produces a link with no prediction in it. Submit then returns the map to Labour's 172 majority.
- After "Use current forecast" it is worse: England goes back to 2024 while Scotland and Wales stay on the forecast. Submit gives Labour a 120 majority, against a hung parliament a moment before.
- The code comment says this is deliberate, but the button only promises to hide rows.
- Fix: treat it as display only and keep the region inputs, or fold them into a weighted England figure. At the least, confirm first and re-project.

### M2. "Show regions" can make a valid England prediction impossible to submit. Confirmed (`t3.cjs`, `t5.cjs`, `u3.cjs`)
- Where: `features/predict.js:920-929` with `validate()` at `:694-712`.
- Steps: England Labour 34 to 36, Submit (works, majority 200), Show regions, Submit.
- It is refused: "Entered percentages exceed 100% for: South East England". The reader never typed that row. Raising any one of the five parties by 2 without lowering another does it.
- It also happens whenever England is typed to total 100. In the US House, National 45/55 submits, then fails once expanded.
- Cause: a region's "other" share is smaller than England's, so the same swing takes it over 100.
- Fix: when seeding a region over 100, scale it back to 100, or only validate rows the reader edited.

### M3. The over-100 warnings do not work. Confirmed (`t2.cjs`, `verify.cjs`)
- Where: `features/predict.js:680` and `:708`, both through `roundShare`, which clamps to 0-100. The red style that never fires is at `features/predict-view.js:188`.
- Steps: set England Reform to 60 (true total 140). The Other cell shows 0 and never turns red. The alert reads "exceed 100% for: England (100%)".
- Fix: use `Math.round` in both places, not `roundShare`.

### M4. Predictions over 100 get through by link and by the Senate tabs. Confirmed (`t5.cjs`, `u2.cjs`)
- Where: `features/predict-controller.js:132` (`tabChange` goes straight to projection), `:149-157` (a link is loaded without a check), `:437-443` (Share does not check either).
- Steps: England Reform 60, Share. The page itself refuses to project it, but the link opens as "Reform UK majority: 332" with England at Reform 42.8, Labour 24.5. In the Senate, National Dem 70 is refused by Submit, then projected by clicking Full Senate.
- The tab click also applies edits that were never submitted (18-16 became 24-10).
- Fix: validate in Share, on load and on tab change. On a tab change, redraw the last submitted projection.

### M5. The share you type is not the share the region gets. Confirmed (`t2.cjs`, `t12.cjs`)
- Where: `features/predict.js:206-243`.

| England typed | Regional share in the projection |
|-|-|
| Lab 20, Con 18, LD 13, Green 14, Ref 30 | 21.21, 17.88, 12.93, 14.26, 30.20 |
| Lab 10, Con 10, LD 10, Green 10, Ref 60 | 12.46, 10.34, 9.10, 9.77, 57.10 |
| Ref 0, others unchanged | Ref 2.85, and still 1 seat |

- For Labour at 20 the miss is +1.21: about 0.42 from rounding (H1) and 0.79 from seats where Labour would fall below 0 and is held there.
- With Reform at 60, 434 of 543 seats exceed 100 before scaling and are shrunk, so Reform falls short.
- Ordinary inputs miss by up to about 1 point; extreme ones by about 3.
- **Can survive the planned change:** a method that shares losses better removes the below-zero part, but nothing checks the regional total afterwards.
- Fix: after projecting, adjust each region's swings and repeat until the weighted share matches what was typed (a few passes).

### M6. A shared link to the "Full Senate" view opens on "Seats up". Confirmed (`u2.cjs`, `verify.cjs senate`)
- Where: `features/predict.js:797-802`, `:817-844`; `activeTab` is never saved.
- The seats themselves are the same. Fix: add the tab to the payload when it is not the default.

## Low: cosmetic or rare

- **L1. "Latest poll used: Survation (2026-12-18 to 2026-12-22)" under a map no poll has touched.** Confirmed. It shows on Westminster and President Predict from the moment they open on the last result, and stays for hand-typed numbers. `dom.js:171`. Fix: do not show it when `state.view === "predict"`.
- **L2. Projected US seats keep notes about the last count.** Confirmed. AK-01 and ME-02 say "Decided by ranked-choice final round", LA-05 and LA-06 "Decided in a runoff", and nine California House seats "Same-party contest: votes combined"; Alaska and Georgia do the same in the Senate. `features/predict.js:133-141`. Fix: clear `round` and `sameParty` on the copy, once there is a swing.
- **L3. Damaged links.** Confirmed. A null or non-list entry in `r` puts "Failed to load election data" over a working 2024 map; a missing, null or text value becomes 0% for that party. `features/predict.js:827-842`. Only hand-edited links do this: cut-short or garbage links open cleanly on the baseline. Fix: skip an entry that is not an array or has a non-numeric value.
- **L4. Old links silently mean something else.** Confirmed. The payload names no baseline. House links from before November 2026 were "Predict 2026" on a 2024 baseline; they now open as "Predict 2028" on the 2026 one (a "Dem 51" link opens as Dem 51, Rep 42, Other 7). March 2026 Westminster links (an older format) open on the 2024 result with no message. Changing the projection method will likewise change the seats behind existing links. Fix: store a version and baseline id, and say so when they do not match.
- **L5. Clicks made while the forecast loads are lost.** Confirmed. Click Use current forecast before the file arrives, then Reset: the forecast is applied anyway. `features/predict-controller.js:300-320`. Fix: ignore the load if the model changed meanwhile.
- **L6. Popups list "Other" and "Others" as two parties** (Islington North: Other 49.22, Others 0.07), because Predict drops candidate names. Confirmed. `features/predict.js:138`, `dom.js:1761`. Fix: merge or relabel the two.

Not reachable today: `resolveSwing` treating a zero swing as unset (`features/predict.js:197-204`). The page always clears the England input when it expands, so the fallback never fires. A region set back to its own baseline is honoured (London: typed 43 / 9, got 43.08 / 8.71). Only a hand-made link with both rows triggers it (London typed 9, got 17.65). It is still worth removing in the rewrite.

## Holyrood engine (Predict switched off, so nothing is visible)

- **HR1. "Others" wins list seats as if it were one party. High if Predict is switched on.** Confirmed (`t9.cjs`, `t10.cjs`). `features/predict.js:1218-1225`. The data lumps small parties and independents into `others`, and D'Hondt treats the lump as a party. Any edit that makes the list seats recalculate can give Others 2 seats nobody won: constituency Reform 16 to 17 gives Highlands & Islands List 4 and Edinburgh & Lothians East List 7. Running D'Hondt on the untouched 2026 votes misses the published result in those same two regions and matches the other six. Fix: leave `others` out of the allocation.
- **HR2. The Constituency / List tab is not kept in a link.** Confirmed. Same cause as M6.
- **HR3. List seats can look like changes when only their order differs.** The published order and the D'Hondt order do not match, so "List 1" can go from Labour to Reform with the region's totals unchanged. The differing winners are confirmed; the effect on the Gains filter is only read (`state.js:800` and `:2048`).

## Design choices to reconsider (not bugs)

- Uniform swing gives votes to parties that did not stand. After loading the forecast, Reform gets votes in 23 seats it did not contest in 2024 and Greens in 14; the forecast itself does the same. US seats with one major party get the other's swing too (CA-04, no Republican, shows Rep 7%).
- Share uses what is typed, not what was last submitted, so a link can differ from the map in front of the reader.
- Submit replaces the page address instead of adding to history, so Back leaves Predict rather than undoing. The sidebar "Predict" link starts afresh.
- With `showCounts` on, House and Senate popups show "Turnout: 4,654,182" and majorities in votes for a 2028 projection. These are last-election turnouts, while the table hides its votes column.
- Presidential regional baselines count Maine and Nebraska votes twice, statewide and again by district (New England Dem 56.90 against 57.38). No grid number changes at present.

## Checked and correct

- **Baselines.** Turnout-weighted, from the 2024 result on 2024 boundaries. No edits reproduces the published result exactly: 0 seats and 0 votes different in Westminster; 0 seats different in the House, the President and Holyrood. The Senate chamber matches all 100 current members.
- **Rounding overshoot trim.** Never triggers on current Westminster or US baselines, or on the Westminster and President forecasts.
- **Turnout.** Preserved in every seat for every Westminster input tried, including 0, 100 and all zeros.
- **Collapsed against expanded.** Six England scenarios gave the same 650 winners once expanded, whenever Submit was allowed (see M2). The House matched too.
- **Editing.** One-region edits change only that region. Blank returns to baseline, negatives become 0. A region back at baseline, or at 0, is honoured.
- **Links.** Round trips gave the same seats and grid for forecast-loaded, collapsed, expanded, expanded without edits, zero values and values equal to baseline.
- **Use current forecast.** The grid shows the forecast's regional shares correctly rounded. It works from collapsed, expanded or edited, waits for a slow file, and shows a clear alert if the file fails.
- **Page.** Map colours match the winners. The open popup refreshes on Submit. The Gains filter count matches the seats that changed (107). Party filter and choropleth choices survive Submit, and share-change shading reads against the baseline. Westminster ± columns are right. Reset clears the grid, map and address.
- **Holyrood engine.** The two ballots stay separate and list votes are counted once per region. A party with no baseline share gets what is typed (7 typed, 7.47).
- **Senate.** Florida and Ohio swing from 2026 and the rest from 2022, apart from the comparison fault in H3.

Not tested: real browser layout, mobile, the native share sheet and clipboard, and exact ties (by reading, a tie goes to the party listed first in the manifest).
