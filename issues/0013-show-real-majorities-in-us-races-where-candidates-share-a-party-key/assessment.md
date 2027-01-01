# Assessment: Show real majorities in US races where candidates share a party key

## Summary
Recipe: US Senate 2026, Idaho. Shown 113,427; real 163,561 (Risch 402,983, Achilles 239,422).
US Senate 2018, California: shown 0; real 925,480.

73 House and Senate races from 2018 to 2026 are affected: 36 show a wrong majority and 37,
between two candidates of one party, show 0.

## Verdict
**Present.** `_seat()` in `data/importers/results/us/nyt/convert.py:482-493` adds candidates of one
party key together. The committed inputs, the database and the results files then hold one row
per party, so the page takes the gap between party totals (`majorityStats()`,
`electionmapslogic/state.js:658`) and the second-place filter uses the same rows.

| Year | House wrong | Senate wrong | House shown as 0 | Senate shown as 0 |
|-|-|-|-|-|
| 2018 | 7 | 1 | 5 | 1 |
| 2020 | 5 | 1 | 8 | 0 |
| 2022 | 5 | 1 | 6 | 1 |
| 2024 | 5 | 2 | 7 | 0 |
| 2026 | 5 | 4 | 9 | 0 |
| Total | 27 | 9 | 35 | 2 |

- **2018 wrong:** LA-01, LA-02, LA-03, LA-06, NY-07, NY-08, TX-09; Vermont. **0:** CA-06, CA-08, CA-27, CA-44, WA-09; California.
- **2020 wrong:** LA-02, LA-03, LA-04, RI-01, WA-10; Louisiana. **0:** CA-12, CA-18, CA-29, CA-34, CA-38, CA-44, CA-53, LA-05 (runoff).
- **2022 wrong:** AZ-08, AZ-09, LA-03, LA-05, LA-06; Louisiana. **0:** CA-15, CA-16, CA-29, CA-30, CA-34, CA-37; Alaska (ranked-choice final).
- **2024 wrong:** LA-01, LA-02, LA-03, LA-05, LA-06; Maine, Vermont. **0:** CA-12, CA-16, CA-20, CA-34, LA-04, WA-04, WA-09.
- **2026 wrong:** LA-01, LA-03, LA-04, NJ-08, NY-15; Alaska, Idaho, Maine, Nebraska. **0:** CA-04, CA-07, CA-11, CA-12, CA-14, CA-29, CA-34, CA-37, CA-40.

WA-10 2020 and LA-03 2022 are same-party contests that show a wrong figure, not 0, because
another line comes second. Largest error: WA-10 2020, shown 237,547, real 46,897.

No winner is wrong, and no Senate special file is affected. Every published House and Senate file
matches its input.

## How it was checked
- **2018 and 2026:** parsed from the NYT files. 2018 was downloaded again on 2027-01-01 to a scratch
  folder; 2026 came from the cache. Converting both gives exactly the committed files.
- **2020, 2022, 2024:** NYT refused these files (403) and they were not asked for again. Compared
  instead with FiveThirtyEight's per-candidate results (`election_results_house.csv` and
  `election_results_senate.csv` in its `election-results` GitHub repository), the source of this
  site's earlier files. The same method finds all 14 of the 2018 races.
- **Against the Clerk of the House's official statistics** (`statistics2020.pdf`, `2022`, `2024`):
  the candidate figures appear in it for 40 of the 41 races. This looked for the numbers in the
  year's text, not beside each name. The exception is Alaska 2022, where the Clerk prints first-round
  votes and the site uses the final round. Wikipedia gives the same final round as FiveThirtyEight
  (136,330 and 117,534), citing the state's report,
  `https://www.elections.alaska.gov/results/22GENR/US%20SEN.pdf`. That site refused a scripted
  download (405), so a person has to open it.

## Source differences to handle
- Candidate votes add up to our party totals except in three races: LA-05 2020 (1 vote), Alaska
  2022 (10) and Maine 2024 (210 for independents, 96 Republican, 16 Democrat).
- FiveThirtyEight lists Melissa Chaudhry (WA-09 2024) as a Republican; the Clerk and NYT say Democrat.
- It files a few minor Louisiana Senate candidates (2020, 2022) under a different party key from NYT.
- Its repository states no licence that I could find. The Clerk's figures are an official record.
- Its NY-07 and NY-20 2024 totals are incomplete. Neither race is affected.

## Relevant code
- `data/importers/results/us/us_import.py` `_plan_seat()`: one vote row per party.
- `votes` table: one row per candidate is already allowed, and by-elections use it. No schema change.
- `data/export/payload.py` `build_result_payload()`: merges rows of one party again.
- `electionmapslogic/state.js:645` `#rankedRows()`: when a party is repeated in a seat's `p` rows, the
  majority, the filters and the popup already use the individual candidates. Built for seat
  overrides (`data/export/seat_overrides.py`), tested in `uncalled-results.test.js`. Such a popup
  shows no change since last time.
- Readers that add up rows per party, so are safe with several: `models/us/_common.py:588`, `snapshot_election()` in `nyt/cli.py`.
- `console/shared/model_outputs.py` takes the largest single row as the winner; still right for all 73.
