# feat: Holyrood forecast: poll repairs, ranges and a poll tracker

The site's Holyrood forecast is hidden, has no ranges, and is built on polls that were stored wrongly. This brings it up to the Westminster forecast and publishes it, with a poll tracker, for the election due in 2031.

**Polls.** Wikipedia merges table cells and adds footnotes to headings, and the importer handles neither. In 26 polls from spring 2026 Reform's figure was stored under Alba; three more lost the Greens, and two polls were stored twice. The importer will read the tables properly, the stored 2021 to 2026 polls will be corrected, and this cycle's polls imported. Importing again will also pick up corrections made on Wikipedia.

**Forecast.** Holyrood will use Westminster's seat rule: a party that falls a long way loses more where it was strong. It will also use Westminster's way of averaging polls and simulating polling error, adapted to two ballots. "Others" will no longer win list seats as if it were one party. Polls from before the last election will not count towards the next one. Scottish polls are rarer, so they count for longer, through a setting.

**Testing.** The model is run on past Holyrood elections, 2026 above all, and the results are recorded. In a trial it put 18 of 387 seats wrong over three elections, and its 90% ranges held 14 times out of 16.

**On the site.** The forecast shows each party's seat range, the map can be shaded by how sure each constituency is, and there is a poll tracker. The Holyrood prediction page stays off.

Closes #97

Progress: the plan checklist on #97
