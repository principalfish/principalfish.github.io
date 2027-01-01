# Holyrood forecast: poll repairs, ranges and a poll tracker

The site's Holyrood forecast is hidden, has no ranges, and is built on polls that were stored wrongly. This brings it up to the Westminster forecast and publishes it, with a poll tracker, for the election due in 2031.

**Polls.** Wikipedia merges table cells and adds footnotes to headings, and the importer handles neither. In 26 polls from spring 2026 Reform's figure was stored under Alba; three more lost the Greens, and two polls were stored twice. The importer will read the tables properly, the stored 2021 to 2026 polls will be corrected, and this cycle's polls imported. Importing again will also pick up corrections made on Wikipedia.

**Forecast.** Holyrood will use Westminster's seat rule: a party that falls a long way loses more where it was strong. It will also use Westminster's way of averaging polls and simulating polling error, adapted to two ballots. "Others" will no longer win list seats as if it were one party. Polls from before the last election will not count towards the next one. Scottish polls are rarer, so they count for longer, through a setting.

**Testing.** The model is run on past Holyrood elections, 2026 above all, and the results are recorded. In a trial it put 18 of 387 seats wrong over three elections, and its 90% ranges held 14 times out of 16.

**On the site.** The forecast shows each party's seat range, the map can be shaded by how sure each constituency is, and there is a poll tracker. A Predict 2031 page lets people try their own shares, and each Holyrood election says where its figures come from.

## Plan

_2027-01-01 · 16 of 16 pieces done, stored polls repaired · regions corrected in the database · up to date with master · this cycle's polls imported · daily forecasts built · forecast on the branch · up to date with master · corrected 2026 results imported · forecasts rerun and exported · credits added · full review done and its fixes committed_

- [x] **1/16 Read the Wikipedia tables properly** · 5c4de288
  Read merged cells and footnoted headings correctly, and warn when a poll looks wrong.
- [x] **2/16 Refresh stored polls from the page** · fe953def
  Update stored polls from the page with a preview. The 2021 to 2026 polls were repaired on 29 December 2026.
- [x] **3/16 Westminster's seat rule, and no list seats for Others** · 2350a451
  Use Westminster's seat rule, and leave Others out of the list seats.
- [x] **4/16 Shared poll average with Holyrood's settings** · f8868766
  Use Westminster's averaging with Holyrood's own settings; only polls since the last election count.
- [x] **5/16 Two-ballot simulation** · 2f4e01c1
  Simulate both votes together, for ranges and chances.
- [x] **6/16 Test on past elections** · cf647af8
  Run the model on 2016, 2021 and 2026 and report how it did.
- [x] **7/16 Put constituencies in their right regions** · a98e7cf2
  Correct five constituencies stored in the wrong region, in the data and on the map, and use published figures for the 2021 result on the 2026 boundaries. The database was corrected on 29 December 2026.
- [x] **8/16 Store and export the ranges** · 58ae43c0
  Save the ranges with each run and write the files the site needs.
- [x] **9/16 Console: results, error budget, history and simulations** · 3be52399
  Show every step of the forecast in the data console.
- [x] **10/16 The site: ranges, shading and tracker** · 1abb3cd9
  Seat ranges, map shading and the poll tracker for Holyrood.
- [x] **11/16 Seat ranges for each ballot** · eb7c3965
  Ranges for constituency seats and list seats in their own tabs, and in the popup for a region's list seats.
- [x] **12/16 The Predict 2031 page** · aa4a20e8
  Try your own vote shares on both ballots, with the forecast's seat rule.
- [x] **13/16 The forecast button gives the forecast exactly** · 09b54e25
  Save the swings each forecast used so the Predict page can load them, and mark only list seats a party really gained.
- [x] **14/16 Go live** · 9090ca7b
  Import this cycle's polls, build the daily forecasts since 26 June 2026 and publish.
- [x] **15/16 Correct the 2026 results** · 7375c8f1
  Fix five constituency figures, two list totals and three minor-candidate entries from official sources, then rebuild the forecast on them.
- [x] **16/16 Credits for the Holyrood elections** · f80156b5
  Say where each election's results, map and polls come from, on the credits page that PR #99 adds.
- [x] **Review fixes (round 1)** · 8d35ef3f
  Clean up the latest-poll note, say when a party is not standing in the console, and add the missing tests.
