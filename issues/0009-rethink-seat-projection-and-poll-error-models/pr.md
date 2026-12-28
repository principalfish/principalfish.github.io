# feat: rethink how the Westminster forecast projects seats and models polling error

The Westminster forecast added each region's poll swing flat to every seat. That works in ordinary elections and fails in collapses, because a party that falls a long way loses more where it was strong. This changes the seat rule, the ranges, the poll average and the pages that show them, repairs the stored polls, and redoes every stored forecast.

## The model

- **Seats:** a falling party loses partly in proportion to its strength in each seat. The rule starts at a 10% fall and applies in full from 40%. A rising party still gains flat.
- **Uncertainty:** each party gets its own draw for how its swing spreads across seats, in place of one shared draw.
- **Regions:** swings correct for poll breakdowns understating how much the English regions differ. Where a pollster reports only a wide area such as the North, each region takes that area's swing from its own starting point.
- **Poll average:** no single pollster can dominate it, and it moves faster close to an election.

Both pass marks, set before the results were known, are met:

| Test | Before | After |
|-|-|-|
| Seats wrong given the actual votes, ten past elections | 256 | 213 |
| The same, leaving out 1997 and 2024 | 106 | 104 |
| 90% ranges that held, on the 2017, 2019 and 2024 campaign polls | 11 of 15 | 15 of 15 |

**One result is worse.** From the 2024 campaign polls, the central forecast puts 72 seats wrong, up from 58. Those polls overstated the Conservative fall and Labour's share, and the new rule magnifies that. Over all three campaigns it is 133 against 124; without 2024 it is 61 against 66.

## The data

- Importer faults are fixed for YouGov, BMG, Opinium, Ipsos, More in Common, Survation and Find Out Now. 198 stored polls were repaired, and four that did not ask a standard voting-intention question were removed.
- All 901 daily forecasts since July 2024 were redone with 10,000 simulations each. For 22 December 2026, Labour goes from 335 seats to 306, Reform from 41 to 51 and the SNP from 24 to 42, and the chance of a hung parliament from 62% to 73%.
- The live database already holds the repaired polls and new forecasts; this puts them on the site.
- The console can now rerun the model over a range of dates.

## The pages

- **Forecast:** the seat totals lead with the seats each party leads on the map, always with its 90% range. A new tickbox shades each seat by how sure its winner is.
- **Poll tracker:** one chart at a time, chosen from Seats, Votes, Chances and Majority. The uncertainty bands are a tickbox on the first two, off to start with.
- **Make your own prediction:** Westminster now follows the forecast's seat rule. Five faults are also fixed, on the UK and US pages alike:
  - "Use current forecast" keeps the exact shares behind the whole numbers shown.
  - The England row shows its regions' average.
  - Hiding the regions no longer changes the prediction.
  - Showing them no longer blocks a valid one.
  - A row over 100% shows its true total and cannot be submitted or shared.

The forecast is still a nowcast: the result if an election were held today.

## Review

Every piece was reviewed as it was built. A review of the whole branch, before the forecasts were redone and the later page changes were added, found six small points, all fixed.

**Check by hand,** as the pages were tested without a real browser: the map shading, the tracker's four charts, and the prediction page with its regions shown and hidden.

**Known and left alone:**

- On the prediction page, a cut to England larger than some region's share stops at 0 there, so showing the regions can move a few seats.
- "Use current forecast" does not match the forecast exactly: 10 Westminster seats differ (24 before), and Nevada on the President page.
- Faults found in the US forecasts and the Senate prediction page are listed in #96.

**After merging:** Westminster polls can be imported from the main copy again. Until then its old importers would bring the repaired faults back.

Closes #92
