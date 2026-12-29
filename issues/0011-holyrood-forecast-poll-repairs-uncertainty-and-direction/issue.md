# Holyrood forecast: poll repairs, ranges and a poll tracker

The site's Holyrood forecast is hidden, has no ranges, and is built on polls that were stored wrongly. This brings it up to the Westminster forecast and publishes it, with a poll tracker, for the election due in 2031.

**Polls.** Wikipedia merges table cells and adds footnotes to headings, and the importer handles neither. In 26 polls from spring 2026 Reform's figure was stored under Alba; three more lost the Greens, and two polls were stored twice. The importer will read the tables properly, the stored 2021 to 2026 polls will be corrected, and this cycle's polls imported. Importing again will also pick up corrections made on Wikipedia.

**Forecast.** Holyrood will use Westminster's seat rule: a party that falls a long way loses more where it was strong. It will also use Westminster's way of averaging polls and simulating polling error, adapted to two ballots. "Others" will no longer win list seats as if it were one party. Polls from before the last election will not count towards the next one. Scottish polls are rarer, so they count for longer, through a setting.

**Testing.** The model is run on past Holyrood elections, 2026 above all, and the results are recorded. In a trial it put 18 of 387 seats wrong over three elections, and its 90% ranges held 14 times out of 16.

**On the site.** The forecast shows each party's seat range, the map can be shaded by how sure each constituency is, and there is a poll tracker. The Holyrood prediction page stays off.

## Plan

_2026-12-29 · 8 of 11 pieces done, stored polls repaired · regions corrected in the database · now: piece 9 waiting for Phil to look at the console pages_

- [x] **1/11 Read the Wikipedia tables properly** · 5c4de288
  Read merged cells and footnoted headings correctly, and warn when a poll looks wrong.
- [x] **2/11 Refresh stored polls from the page** · fe953def
  Update stored polls from the page with a preview. The 2021 to 2026 polls were repaired on 29 December 2026.
- [x] **3/11 Westminster's seat rule, and no list seats for Others** · 2350a451
  Use Westminster's seat rule, and leave Others out of the list seats.
- [x] **4/11 Shared poll average with Holyrood's settings** · f8868766
  Use Westminster's averaging with Holyrood's own settings; only polls since the last election count.
- [x] **5/11 Two-ballot simulation** · 2f4e01c1
  Simulate both votes together, for ranges and chances.
- [x] **6/11 Test on past elections** · cf647af8
  Run the model on 2016, 2021 and 2026 and report how it did.
- [x] **7/11 Put constituencies in their right regions** · a98e7cf2
  Correct five constituencies stored in the wrong region, in the data and on the map, and use published figures for the 2021 result on the 2026 boundaries. The database was corrected on 29 December 2026.
- [x] **8/11 Store and export the ranges** · 58ae43c0
  Save the ranges with each run and write the files the site needs.
- [ ] **9/11 Console: results, error budget, history and simulations** · waiting on you
  Show every step of the forecast in the data console.
- [ ] **10/11 The site: ranges, shading and tracker** · not started
  Seat ranges, map shading and the poll tracker for Holyrood.
- [ ] **11/11 Go live** · not started
  Import this cycle's polls, build the daily forecasts since 26 June 2026 and publish.
