# feat: Holyrood forecast: poll repairs, ranges and a poll tracker

The site's Holyrood forecast was hidden, had no ranges, and was built on polls that had been stored wrongly. This brings it up to the standard of the Westminster forecast and publishes it for the election due in 2031, with a poll tracker and a Predict 2031 page.

**Merging publishes it.** The exported data is on this branch, and the database has already been updated, so no step is left to run afterwards.

## Polls

Wikipedia merges table cells and adds footnotes to headings, and the importer handled neither. In 26 polls from spring 2026, Reform's figure was stored under Alba; three more had lost the Greens, and two polls were stored twice. The importer now reads the tables properly and warns when a poll looks wrong.

It can also refresh stored polls from the page, with a preview first, so corrections made on Wikipedia are picked up. The stored 2021 to 2026 polls have been repaired that way, and the polls since the 2026 election imported.

## Forecast

- **Seats:** Holyrood uses Westminster's seat rule on the constituency vote, where a party that falls a long way loses more where it was strong. List votes keep an even swing. "Others" no longer wins list seats as if it were one party.
- **Polls counted:** averaging works as it does for Westminster, with Holyrood's own settings. Only polls begun since the last election count, for up to a year.
- **Ranges:** both ballots are simulated together, giving 90% ranges for seats and votes and each party's chance in each constituency.

Westminster shares much of this code. Its forecasts don't change; its validation report is regenerated only to record the new code fingerprints and numpy version.

## How it does on past elections

The model was run on 2016, 2021 and 2026, using only the polls published before each. It put 17 of 387 seats in the wrong party's column, and 15 of its 16 ranges held. An even swing got 16 wrong, so the seat rule is there to match Westminster, not because it did better here. Three elections are too few to prove the ranges are the right width. The full report is in `data/docs/holyrood-backtest.md`.

## Results data

- Five constituencies were in the wrong region, in the data and on the map.
- The 2021 result on the 2026 boundaries now uses Chris Hanretty's published estimate.
- Ten figures in the 2026 result are corrected from official sources, each recorded beside the data. No winner changes.

## On the site

- Seat ranges for constituencies and list seats, in the tables and in a region's popup.
- A map shaded by how sure each constituency is, and a poll tracker with a constituency / list switch.
- Predict 2031, where people can try their own shares or start from the current forecast.
- A source line under every Holyrood map, linking to a new section of the credits page.

The data console shows each step behind a forecast: the results, where the uncertainty comes from, the history and single simulations.

## Review

Each of the 16 pieces had its own checks, followed by one review of the whole branch. That found eight small problems, all fixed, including an internal label showing in the "Latest poll used" note. Tests cover 98% of the changed lines. The diff is very large, so the final review sampled parts of it.

Worth a look by hand before merging: the forecast, the tracker, Predict 2031 and the credits page.

## Known faults, left for later

- On **past** results, the gains filter also marks list seats where only the order changed. The forecast and Predict 2031 are right.
- The Wikipedia poll importer misreads fieldwork dates that run across New Year. No stored Holyrood poll is affected.
- A few figures in the 2011, 2016 and 2021 results differ from the Scottish Parliament's, mostly in "Others". No winner is affected.

Closes #97
