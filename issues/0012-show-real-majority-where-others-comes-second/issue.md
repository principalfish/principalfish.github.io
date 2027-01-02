# Westminster seats: wrong majority when Others comes second

_Found while working on #95 and left out of it._

## The problem

34 Westminster seats show the wrong majority. Small parties and independents are added together into one "Others" row, and the site counts that row as a single candidate. Where the row comes second, the majority is measured against the combined total, not the real runner-up, so it comes out too small.

For example, Slough in 2024 shows a majority of 1,198. It should be 3,647.

22 of the seats were already on the site: 2 in 2010, 3 in 2019 and 17 in 2024. The other 12 came with the 1992 to 2005 elections.

It affects:
- the majority in the seat's popup
- the majority filter
- the second-place filter, which counts 14 of these seats as "Others" second when a named party was

The current parliament map repeats the 2024 results, so it shows the same wrong figures, except in Holborn and St Pancras, which has had a by-election.

## Cause

`majorityStats()` in `electionmapslogic/state.js` subtracts the second-largest row from the largest. The exported files don't hold the real majority, so the page can't tell that "Others" is several people. `electionmapslogic/README.md` lists the majority as seat key `m` (with `e` and `t`), but the Westminster results files don't contain those keys.

The source files in `data/inputs/westminster/` do have a majority for each seat.

## The fix

The export will add the real majority and the runner-up's party, only for seats where "Others" comes second and is more than one candidate. The page uses them when they are there. The popup of these seats also says that "Others" is several candidates and who came second, because the "Others" bar won't match the corrected majority.

The source majority is checked before it is used: the winner's votes less the majority must be the votes of a possible runner-up. All 34 seats pass.

When a by-election replaces a seat's result, the old majority goes with it.

**Don't copy the source majority for every seat.** In five seats it disagrees with the candidates' votes, and there the site's figure matches the votes:

| Election | Seat | Site, from the votes | Source file |
|-|-|-|-|
| 2010 | Manchester Central | 10,439 | 10,430 |
| 2010 | Middlesbrough | 8,869 | 8,689 |
| 2015 | Bradford West | 11,420 | 2,621 |
| 2019 | East Worthing and Shoreham | 7,474 | 7,441 |
| 2019 | St. Ives | 4,280 | 4,284 |

In Bradford West the second row is one candidate, George Galloway, so the site's figure is right. A test should cover both kinds of seat.

## The 34 seats

"Should be" is the majority in the source file.

| Election | Seat | Shown | Should be | Real runner-up |
|-|-|-|-|-|
| 1992 | Coventry South East | 1,178 | 1,311 | Conservative |
| 1992 | Greenwich | 1,037 | 1,357 | someone in "Others" |
| 1992 | Woolwich | 2,005 | 2,225 | someone in "Others" |
| 1997 | West Bromwich West | 11,242 | 15,423 | someone in "Others" |
| 2001 | Birmingham, Sparkbrook and Small Heath | 14,950 | 16,246 | Liberal Democrats |
| 2001 | Brentwood and Ongar | 2,462 | 2,821 | someone in "Others" |
| 2001 | Ealing, Southall | 12,505 | 13,683 | Conservative |
| 2005 | Barking | 8,321 | 8,883 | Conservative |
| 2005 | Burnley | 4,818 | 5,778 | Liberal Democrats |
| 2005 | Glasgow North East | 6,907 | 10,134 | Scottish National Party |
| 2005 | Liverpool, West Derby | 14,836 | 15,225 | Liberal Democrats |
| 2005 | Mansfield | 10,875 | 11,365 | Conservative |
| 2010 | Buckingham | 5,786 | 12,529 | someone in "Others" |
| 2010 | Mid Ulster | 13,735 | 15,363 | Democratic Unionist Party |
| 2019 | Beaconsfield | 14,875 | 15,712 | someone in "Others" |
| 2019 | Belfast West | 13,037 | 14,672 | someone in "Others" |
| 2019 | East Devon | 6,433 | 6,708 | someone in "Others" |
| 2024 | Belfast West | 12,886 | 15,961 | someone in "Others" |
| 2024 | Bethnal Green and Stepney | 837 | 1,689 | someone in "Others" |
| 2024 | Birmingham Hall Green and Moseley | 4,923 | 5,656 | someone in "Others" |
| 2024 | Bradford East | 4,680 | 6,189 | someone in "Others" |
| 2024 | Bradford West | 373 | 707 | someone in "Others" |
| 2024 | East Ham | 12,478 | 12,863 | someone in "Others" |
| 2024 | Holborn and St Pancras | 11,255 | 11,572 | someone in "Others" |
| 2024 | Ilford South | 5,152 | 6,894 | someone in "Others" |
| 2024 | Luton North | 6,272 | 7,510 | Conservative |
| 2024 | Luton South and South Bedfordshire | 5,099 | 6,858 | Conservative |
| 2024 | Oldham West, Chadderton and Royton | 4,403 | 4,976 | someone in "Others" |
| 2024 | Oxford East | 12,993 | 14,465 | Green |
| 2024 | Poplar and Limehouse | 12,324 | 12,560 | Green |
| 2024 | Preston | 3,915 | 5,291 | someone in "Others" |
| 2024 | Sheffield Brightside and Hillsborough | 11,454 | 11,600 | Green |
| 2024 | Slough | 1,198 | 3,647 | someone in "Others" |
| 2024 | West Ham and Beckton | 8,604 | 9,254 | someone in "Others" |

## Left as they are

- **Holyrood** is not affected.
- **The US** has a similar fault with a different cause: candidates of the same party are added together before they reach the database. It needs its own issue.
- **2019 (changed boundaries):** two seats are probably slightly too low, but there is no data to correct them.
- **The current prediction** moves "Others" as one block, so it has no real runner-up to show.

## A smaller fault to fix with it

A party that won seats last time but didn't stand this time has no row in the vote totals table, so its losses are missing from the seat changes:
- **2010:** Health Concern (1 seat) and Respect (1 seat)
- **1997:** Ulster Popular Unionist Party (1 seat)
- **1972 US President:** George Wallace (5 states won in 1968)

The table is built only from parties with a row in the election shown (`summary.parties` in `electionmapslogic/dom.js`). It will add a row for any party that won seats last time and has none now. The current prediction does not have this gap.

## Plan

_2027-01-02 · 4 of 4 pieces done · now: reviewed, ready to publish_

- [x] **1/4 Export the real majority and runner-up** · 0bca2c0b
  The export works out the real runner-up where "Others" is second, and drops it when a by-election replaces the result.
- [x] **2/4 Use them on the page** · 49699ab0
  The popup, majority filter and second-place filter use the real figures, and the popup gets its note.
- [x] **3/4 Show losses of parties that did not stand again** · 54547a8e
  The vote totals table gets a row for each party that won seats last time and has none now.
- [x] **4/4 Re-export the Westminster results** · 7261adab
  The corrected figures reach the site's files, with a test that checks all 34 seats.
- [x] **Review fixes (round 1)** · 5859e31f
