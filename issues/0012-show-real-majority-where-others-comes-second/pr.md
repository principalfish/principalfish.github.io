# fix: show the real majority where Others comes second

34 Westminster seats showed too small a majority. Small parties and independents are added together into one "Others" row, and the site treated that row as a single candidate. Where it came second, the majority was measured against the combined total instead of the real runner-up. Slough in 2024 showed 1,198 and now shows 3,647.

## Real majorities

- **Export:** it reads each seat's published majority from `data/inputs/westminster/` and, where "Others" is second but is several candidates, adds the real majority (`m`) and the runner-up's party (`ru`). A figure that doesn't fit the votes is left out with a warning; all 34 fit. A missing source file now stops the export before it writes anything.
- **Page:** the seat popup, the majority filter and the second-place filter use the real figures. The popup also says that "Others" is several candidates, and names the runner-up's party or gives their votes. In 14 of the 34 seats the runner-up is from a named party, not one of the Others.
- **By-elections:** a by-election result replaces the old majority along with the votes.
- **Data:** eight Westminster results files were exported again. They gain the two keys on 50 seats (the 34, and 16 of them again in Current Parliament) and change in no other way. The database was not changed.

## Parties that won seats last time and have none now

They had no row in the vote totals table, so their losses were missing. They now get one: Respect and Health Concern in 2010, the Ulster Popular Unionists in 1997, and the independent in the 1972 US presidential election. When a filter is on, the same rule applies to the seats in view.

## Worth knowing

- **To check by hand:** run `./server.sh` and open the 2024 map. Slough's majority is 3,647, and Luton North has the Conservatives second. In 2010, the two lost parties are in the vote totals under "Show all".
- **After a by-election:** one in any of the 16 Current Parliament seats fails `data/tests/test_exported_westminster_seats.py` until its expected list is updated.
- **Left as they are:** 2019 on changed boundaries and the current prediction, which have no data for a real runner-up. The US maps have a similar fault with a different cause, which is #101.
- **Review:** it found no faults in the fix. It led to two new tests, two documentation corrections, and ten redundant tests being removed. One condition in `runner_up.py` is left without a test: it only matters if a published figure is wrong in a seat with just a winner and "Others".

The full list of seats is in #100.

Closes #100
