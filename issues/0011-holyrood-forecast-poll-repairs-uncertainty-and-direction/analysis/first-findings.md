# First findings, 2026-12-28

Evidence to discuss; not agreed by Phil. The database was opened read-only. Polls were
re-read from saved copies of the Wikipedia polling pages for 2016, 2021, 2026 and the
next election. The scripts beside this file are scratch: their page copies were in a
session folder (`S` in `e2e.py`) and must be downloaded again to rerun them. `e2e.py`
prints wrong SNP/Green labels; `e2e2.py` is the one to read.

## The poll fault: cause traced

Two separate faults in `data/importers/polls/holyrood/holyrood_wikipedia_import.py`,
both in `parse_polls`:

1. **Merged cells are ignored.** The Alba column is one "N/A" cell spanning 15 polls
   (Alba stood down in March 2026). `parse_polls` reads each row's cells by position, so
   those rows are one cell short: Reform's figure is read as Alba, Others as Reform, and
   the lead as Others.
2. **A footnote hides the Greens.** The constituency header became "Greens[a]", which is
   not in `PARTY_COLUMN_MAP`, so the column is skipped. Headers are not stripped of
   footnotes; data cells are.

`data/importers/polls/us/us_polls_common.py` already has a
bounded grid reader that resolves merged cells, written for the same trap on US pages.

## What needs repairing

Every stored poll was compared with the page read correctly.

- **29 polls are wrong**, not 26: 26 shifted (13 constituency, 13 list) and 3 more
  constituency polls missing only the Greens (ids 928, 935, 993).
- **2 are duplicates** (669 and 798): the same Find Out Now poll is stored again as 941
  and 948 with an end date one day later.
- The other 259 polls from the 2026 page match.
- **Next cycle:** 12 polls are not imported (6 surveys, two ballots, September to
  November 2026). Both ballots of the August Survation poll were corrected on Wikipedia
  since import; the importer skips polls it already has, so corrections never arrive.
- **A sum check alone is not enough.** Two shifted polls add up to 101 and 103. Real polls
  run from 91 to 105. The page's own Lead column is a second check, but is itself wrong in
  7 of 304 rows, so it can only warn.

## The forecast gives "Others" seats too

HR1 is not only a prediction page fault. `dhondt_allocate_ordered` in
`run_holyrood_uns_model.py` also treats Others as one party. Replaying the actual 2026
votes gives Others 2 seats and misses two regions; leaving Others out matches all eight.
The stored forecast of 2026-08-24 has Others on 1 seat.

## Start to finish, with polls read correctly

Forecast made the day before each election, flat swing, 28-day half-life. Seats wrong is
half the sum of the differences in party totals, out of 129.

| Election | Others as a party | Others left out |
|-|-|-|
| 2016 | 13 | 12 |
| 2021 | 8 | 4 |
| 2026 | 3 | 3 |

In 2026 this gives Reform 18 seats (won 17). The same calculation on the stored polls
gives Reform 8 and Others 7, with 10 seats wrong.

## Seat rule, Others left out

**Superseded by `trial-of-issue-92.md`:** "Westminster's" here applied the rule across
Scotland, not inside regions as the merged code does.

| Rule | Actual votes: 2016, 2021, 2026 (total) | Polls, 28-day (total) |
|-|-|-|
| Flat (today) | 4, 2, 2 (8) | 12, 4, 3 (19) |
| Westminster's | 6, 2, 6 (14) | 12, 4, 7 (23) |
| Fully proportional falls | 6, 2, 7 (15) | 11, 5, 8 (24) |

Same direction as the earlier test (13 against 16 or 17), which counted differently.
The whole gap comes from 2026 and, given the actual votes, 2016.

## Poll average, flat, Others left out

| Half-life | 2016 | 2021 | 2026 | Total |
|-|-|-|-|-|
| 28 days | 12 | 4 | 3 | 19 |
| 7 days | 10 | 4 | 3 | 17 |
| 4 days | 10 | 4 | 4 | 18 |

Seats barely move. Mean constituency vote error does: 3.24 to 2.50 points in 2016, 0.75
to 0.60 in 2021 and 1.50 to 0.87 in 2026 (28 against 7 days). List error falls in 2016 and
2026 and rises from 1.21 to 1.41 in 2021. The code's half-life is 30 days
(`_DEFAULT_HALF_LIFE_DAYS`); its docstring and the notes say 28.

## Error sizes, for ranges

Given the actual Scotland votes, flat swing, in points:

| | 2016 | 2021 | 2026 |
|-|-|-|-|
| Seat error inside a region | 4.0 | 3.2 | 4.5 |
| Region error, constituency | 2.9 | 1.6 | 2.3 |
| Region error, list | 2.6 | 1.1 | 2.5 |
| Correlation of the two region errors | 0.83 | 0.73 | 0.84 |

- The two ballots miss together, so a simulation must draw them together.
- Westminster's settings are 1.5 (region) and 4.9 (seat).
- `run_simulations` in `models/support/monte_carlo.py` handles one ballot, first past the
  post. The error drawing and settings may be reusable; the list allocation is new.
- Separate small gap: the `--poll-shares` option has no short name for Reform.

## On the site

The Holyrood forecast is hidden (`hiddenElectionIds` in `map-modes-shell.json`), its
prediction page is off, and the only stored forecast is dated 2026-08-24.
