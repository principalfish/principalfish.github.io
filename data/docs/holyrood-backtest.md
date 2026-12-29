# Holyrood backtest

Written by `models/holyrood/run_backtest.py`; don't edit it by hand. [Models](models.md#backtest-the-holyrood-model) says how to rerun it.

The Holyrood model, with today's settings, forecasts three elections that have already happened: 2016 from the 2011 result, 2021 from 2016, and 2026 from the 2021 result moved to the 2026 boundaries. Each is forecast twice: from the campaign polls as they stood the day before, and from the actual votes.

## Scores

| Forecast | 2016: seats wrong | 2021: seats wrong | 2026: seats wrong | Seats wrong, of 387 | Constituencies wrong, of 219 | 90% ranges that held |
|-|-|-|-|-|-|-|
| From polls: The model | 9 | 4 | 5 | 18 | 17 | 15 of 16 |
| From polls: Flat swing | 9 | 4 | 4 | 17 | 18 |  |
| From polls: Old poll average | 12 | 4 | 4 | 20 | 18 |  |
| From polls: Old poll average, flat swing | 12 | 4 | 3 | 19 | 19 |  |
| From the votes: The model | 5 | 2 | 3 | 10 | 21 | 16 of 16 |
| From the votes: Flat swing | 4 | 2 | 2 | 8 | 23 |  |

- **Seats wrong** is half the sum of the differences between the parties' forecast and actual totals, constituency and list seats together. Each election has 129.
- **Constituencies wrong** counts those of the 73 given to the wrong party.
- **Ranges** are scored for the parties that won a seat, leaving out "Others", which is several parties. Only the model's own were simulated.
- **Flat swing** is the model without its [seat rule](models.md#how-a-holyrood-swing-reaches-the-seats): every seat moves by the same points.
- **The old poll average** is the model's before it had [its own poll rule](models.md#which-polls-count-for-holyrood): polls of the last year, a 30-day half-life up to polling day and no limit on one pollster.

## What it shows

- **From the polls the model gets 18 seats wrong,** against 17 for flat swing. From the actual votes it is 10 against 8. They are never more than 1 seat apart in one election, too little to tell the seat rule from flat swing.
- **15 of 16 ranges held** from the polls. Missed: Conservative in 2016 (31 seats, range 18 to 29).
- **Most seats wrong both ways: 2016,** with 9 from the polls and 5 from the actual votes. Furthest out from the polls: Conservative in 2016 (7 too few), Scottish National Party in 2016 (7 too many).
- **The newer poll average gets 18 seats wrong against 20 for the old one:** better in 2016 (9 against 12); worse in 2026 (5 against 4); the same in 2021 (4 each).

## How little three elections can show

Three elections are three chances to be wrong, not 387: a polling miss moves every party's seats at once. The ranges are not separate tests either, since one party's gain is another's loss.

Even if they were separate, ranges that are really too narrow, holding only 80% of the time, would still hold at least 15 times in 16 with a chance of about 14%. So this score does not prove that the ranges are the right width, and a difference of a few seats does not rank one method over another.

The model was also not chosen blind: see [what a forecast could not have known](#what-a-forecast-could-not-have-known).

## 2016

| Party | Seats won | From polls | 90% range | Held | From votes | 90% range | Held |
|-|-|-|-|-|-|-|-|
| Scottish National Party | 63 | 70 | 63 to 74 | yes | 68 | 63 to 69 | yes |
| Conservative | 31 | 24 | 18 to 29 | **no** | 30 | 28 to 32 | yes |
| Labour | 24 | 22 | 18 to 30 | yes | 24 | 22 to 26 | yes |
| Scottish Greens | 6 | 8 | 2 to 11 | yes | 3 | 3 to 7 | yes |
| Liberal Democrats | 5 | 5 | 2 to 8 | yes | 4 | 3 to 6 | yes |
| Others | 0 | 0 | 0 to 1 | not scored | 0 | 0 to 0 | not scored |

From the polls: 9 seats and 7 constituencies wrong. From the votes: 5 and 9.

### Polls against votes

Percent of the vote, on the constituency ballot (C) and the list (L):

| Party | C before | C polls | C votes | C miss | L before | L polls | L votes | L miss |
|-|-|-|-|-|-|-|-|-|
| Scottish National Party | 45.1 | 49.7 | 46.6 | +3.1 | 45.2 | 43.6 | 41.7 | +1.9 |
| Labour | 31.5 | 21.3 | 22.6 | -1.3 | 27.0 | 19.6 | 19.1 | +0.5 |
| Conservative | 13.8 | 18.0 | 22.0 | -4.0 | 12.7 | 19.2 | 22.9 | -3.7 |
| Liberal Democrats | 7.9 | 6.6 | 7.8 | -1.3 | 5.3 | 5.6 | 5.2 | +0.4 |
| Scottish Greens | 0.0 | none | 0.6 |  | 1.8 | 8.0 | 6.6 | +1.4 |
| Others | 1.8 | 4.5 | 0.4 | +4.1 | 7.9 | 4.0 | 4.5 | -0.4 |

### Polls used

34 surveys, each asking both ballots, from [Wikipedia](https://en.wikipedia.org/wiki/Opinion_polling_for_the_2016_Scottish_Parliament_election) as read on 2026-12-29 (`inputs/holyrood/holyrood-2016-polls.json`). All gave a sample size.

| Pollster | Fieldwork | People | Weight |
|-|-|-|-|
| YouGov | 2016-05-02 to 2016-05-04 | 1,445 | 24.2% |
| Survation | 2016-05-01 to 2016-05-02 | 1,024 | 21.2% |
| Panelbase | 2016-04-23 to 2016-04-28 | 1,074 | 20.2% |
| Ipsos MORI | 2016-04-18 to 2016-04-25 | 1,015 | 12.9% |
| TNS | 2016-04-01 to 2016-04-24 | 1,035 | 11.1% |
| Survation | 2016-04-15 to 2016-04-20 | 1,005 | 3.5% |
| BMG Research | 2016-04-11 to 2016-04-15 | 1,012 | 2.9% |
| Panelbase | 2016-04-06 to 2016-04-15 | 1,021 | 2.9% |

The other 26, back to 2015-05-30, have 1.1% between them. Weights are for the SNP's constituency average; a party that some polls leave out has its own.

## 2021

| Party | Seats won | From polls | 90% range | Held | From votes | 90% range | Held |
|-|-|-|-|-|-|-|-|
| Scottish National Party | 64 | 64 | 58 to 69 | yes | 63 | 62 to 67 | yes |
| Conservative | 31 | 28 | 22 to 34 | yes | 30 | 28 to 32 | yes |
| Labour | 22 | 21 | 16 to 27 | yes | 22 | 20 to 24 | yes |
| Scottish Greens | 8 | 11 | 6 to 15 | yes | 9 | 7 to 10 | yes |
| Liberal Democrats | 4 | 5 | 2 to 9 | yes | 5 | 3 to 5 | yes |
| Alba Party | 0 | 0 | 0 to 1 | not scored | 0 | 0 to 0 | not scored |

From the polls: 4 seats and 2 constituencies wrong. From the votes: 2 and 4.

### Polls against votes

Percent of the vote, on the constituency ballot (C) and the list (L):

| Party | C before | C polls | C votes | C miss | L before | L polls | L votes | L miss |
|-|-|-|-|-|-|-|-|-|
| Scottish National Party | 46.6 | 48.3 | 47.8 | +0.5 | 41.7 | 37.5 | 40.3 | -2.9 |
| Conservative | 22.0 | 21.5 | 21.9 | -0.4 | 22.9 | 22.2 | 23.5 | -1.3 |
| Labour | 22.6 | 20.7 | 21.6 | -1.0 | 19.1 | 17.7 | 17.9 | -0.2 |
| Liberal Democrats | 7.8 | 7.2 | 7.0 | +0.3 | 5.2 | 6.0 | 5.1 | +0.9 |
| Scottish Greens | 0.6 | 2.1 | 1.3 | +0.8 | 6.6 | 10.0 | 8.1 | +1.8 |
| Alba Party | 0.0 | none | 0.0 |  | 0.0 | 2.9 | 1.7 | +1.2 |
| Reform UK | 0.0 | 1.0 | 0.0 | +1.0 | 0.0 | 0.8 | 0.2 | +0.6 |
| Others | 0.4 | 1.5 | 0.4 | +1.1 | 4.5 | 3.4 | 3.2 | +0.2 |

### Polls used

50 surveys, each asking both ballots, from [Wikipedia](https://en.wikipedia.org/wiki/Opinion_polling_for_the_2021_Scottish_Parliament_election) as read on 2026-12-29 (`inputs/holyrood/holyrood-2021-polls.json`). 1 gave no sample size and counts as 1,000 people.

| Pollster | Fieldwork | People | Weight |
|-|-|-|-|
| Savanta ComRes | 2021-04-30 to 2021-05-04 | 1,001 | 13.5% |
| Survation | 2021-04-30 to 2021-05-04 | 1,008 | 13.5% |
| YouGov | 2021-05-02 to 2021-05-04 | 1,144 | 13.5% |
| Ipsos MORI | 2021-04-30 to 2021-05-03 | 1,502 | 11.7% |
| Opinium | 2021-04-28 to 2021-05-03 | 1,015 | 11.7% |
| BMG | 2021-04-27 to 2021-04-30 | 1,023 | 7.4% |
| Panelbase | 2021-04-28 to 2021-04-30 | 1,096 | 7.4% |
| Savanta ComRes | 2021-04-23 to 2021-04-27 | 1,001 | 4.7% |
| Panelbase | 2021-04-21 to 2021-04-26 | 1,075 | 4.1% |
| Survation | 2021-04-23 to 2021-04-26 | 1,008 | 4.1% |
| Survation | 2021-04-20 to 2021-04-22 | 1,037 | 2.2% |
| Savanta ComRes | 2021-04-16 to 2021-04-20 | 1,001 | 1.7% |
| YouGov | 2021-04-16 to 2021-04-20 | 1,204 | 1.7% |
| Lord Ashcroft | 2021-04-07 to 2021-04-19 | 2,017 | 1.4% |

The other 36, back to 2020-05-05, have 1.4% between them. Weights are for the SNP's constituency average; a party that some polls leave out has its own.

## 2026

| Party | Seats won | From polls | 90% range | Held | From votes | 90% range | Held |
|-|-|-|-|-|-|-|-|
| Scottish National Party | 58 | 61 | 49 to 65 | yes | 61 | 56 to 63 | yes |
| Labour | 17 | 15 | 10 to 21 | yes | 17 | 15 to 18 | yes |
| Reform UK | 17 | 18 | 15 to 25 | yes | 16 | 16 to 19 | yes |
| Scottish Greens | 15 | 16 | 10 to 18 | yes | 14 | 12 to 16 | yes |
| Conservative | 12 | 10 | 7 to 16 | yes | 12 | 10 to 14 | yes |
| Liberal Democrats | 10 | 9 | 6 to 14 | yes | 9 | 8 to 11 | yes |

From the polls: 5 seats and 8 constituencies wrong. From the votes: 3 and 8.

### Polls against votes

Percent of the vote, on the constituency ballot (C) and the list (L):

| Party | C before | C polls | C votes | C miss | L before | L polls | L votes | L miss |
|-|-|-|-|-|-|-|-|-|
| Scottish National Party | 47.8 | 37.2 | 38.2 | -1.0 | 40.3 | 26.9 | 27.2 | -0.3 |
| Labour | 21.6 | 18.2 | 19.2 | -1.0 | 17.9 | 15.6 | 16.0 | -0.4 |
| Reform UK | 0.0 | 17.6 | 15.8 | +1.8 | 0.2 | 18.7 | 16.6 | +2.1 |
| Conservative | 21.9 | 11.4 | 11.8 | -0.4 | 23.5 | 11.3 | 11.8 | -0.5 |
| Liberal Democrats | 7.0 | 11.2 | 11.4 | -0.1 | 5.1 | 10.1 | 9.4 | +0.7 |
| Scottish Greens | 1.3 | 2.1 | 2.3 | -0.2 | 8.1 | 14.4 | 14.0 | +0.4 |
| Alba Party | 0.0 | 0.7 (ignored) | 0.0 |  | 1.7 | 1.2 (ignored) | 0.0 |  |
| Others | 0.4 | 2.4 | 1.4 | +1.1 | 3.2 | 3.4 | 5.0 | -1.6 |

### Polls used

41 surveys, each asking both ballots, from [Wikipedia](https://en.wikipedia.org/wiki/Opinion_polling_for_the_2026_Scottish_Parliament_election) as read on 2026-12-29 (`inputs/holyrood/holyrood-2026-polls.json`). 1 gave no sample size and counts as 1,000 people.

| Pollster | Fieldwork | People | Weight |
|-|-|-|-|
| Find Out Now | 2026-05-01 to 2026-05-06 | 2,001 | 18.6% |
| Survation | 2026-04-20 to 2026-05-05 | 5,025 | 16.0% |
| YouGov | 2026-04-25 to 2026-05-05 | 6,453 | 16.0% |
| Ipsos | 2026-05-01 to 2026-05-04 | 1,225 | 13.8% |
| More in Common | 2026-04-30 to 2026-05-04 | not given | 13.8% |
| Norstat | 2026-04-27 to 2026-04-30 | 1,002 | 7.5% |
| More in Common | 2026-03-03 to 2026-04-26 | 4,124 | 4.1% |
| Survation | 2026-04-17 to 2026-04-23 | 1,012 | 2.6% |
| Stonehaven | 2026-02-01 to 2026-04-21 | 3,379 | 2.0% |
| Survation | 2026-04-14 to 2026-04-21 | 1,008 | 2.0% |
| Find Out Now | 2026-04-15 to 2026-04-20 | 1,002 | 1.7% |

The other 30, back to 2025-05-30, have 2.0% between them. Weights are for the SNP's constituency average; a party that some polls leave out has its own.

## Faults in the inputs

Three things in the inputs are known to be wrong or missing. The scores above leave them as they are, for the reasons given with each below. This is what putting each right does:

| From polls | 2016: seats wrong | 2021: seats wrong | 2026: seats wrong | Seats wrong | Constituencies wrong | 90% ranges that held |
|-|-|-|-|-|-|-|
| As scored above | 9 | 4 | 5 | 18 | 17 | 15 of 16 |
| 2016: constituency polls' Others ignored | 9 | 4 | 5 | 18 | 17 | 15 of 16 |
| 2016: constituency polls' Others all Green | 9 | 4 | 5 | 18 | 17 | 15 of 16 |
| 2016: 2011 Green list votes filled in | 9 | 4 | 5 | 18 | 17 | 15 of 16 |
| All: constituencies in their right regions | 9 | 4 | 5 | 18 | 17 | 15 of 16 |

The rows count only totals, so a change can move seats and leave its row as it was. What each one moves in the forecast from the polls:

- **2016: constituency polls' Others ignored.** No forecast seat and no national range moves.
- **2016: constituency polls' Others all Green.** No forecast seat and no national range moves.
- **2016: 2011 Green list votes filled in.** Seats: Lothian list seats, Labour +1, Scottish Greens -1; Mid Scotland and Fife list seats, Labour -1, Scottish Greens +1. National totals stay the same. No national range moves.
- **All: constituencies in their right regions.** 2016: No forecast seat moves. Ranges: Scottish National Party 63 to 74 becomes 62 to 74; Labour 18 to 30 becomes 18 to 31. 2021: No forecast seat and no national range moves. 2026: No forecast seat moves. Ranges: Labour 10 to 21 becomes 10 to 22.

The faults, and why each is left:

- **The 2016 constituency polls have no figure for the Greens,** who are inside "Others" on the source page. The model counts "Others" as published and gives the Greens no constituency swing. They had no constituency votes in 2011, so they stay on none, and their forecast seats all come from the list, where the polls do name them. The first change ignores the polls' "Others"; the second counts all of it as Greens, the most it could be. The fault is left because the page gives no Green figure for them. Live forecasts don't have it: they count only polls begun after the 2026 election.
- **The 2011 list results name the Greens only in Glasgow and Lothian.** Their votes in the other six regions are inside "Others", so the Greens start the 2016 forecast too low there and too high a swing is added everywhere. The third change gives them one share in all six, to reach the 4.4% they had across Scotland. The fault is left because that is only an estimate. The database that live runs read has the same gap, but live forecasts start from the 2026 result, not 2011's.
- **`constituency_regions.json` puts some constituencies in the wrong region:** two on the boundaries used to 2021 and four on the 2026 ones (`REGION_CORRECTIONS` in `models/holyrood/backtest.py` lists them). As it stands, constituency votes in Central Scotland and Lothians West are 45% above list votes; with the four moved, they match. A constituency win in the wrong region costs the winner list seats in the wrong place. The last change moves all six. The fault is left because the live forecast has it too, on the 2026 boundaries, and the scores are for the model as it runs.

## How the forecasts are made

Every forecast goes through the function a live run uses, on a temporary database built from the files in `inputs/holyrood/`.

### From the polls

The forecast is dated the day before polling and counts polls whose fieldwork began after the previous election and ended in the last year, up to that day. Each election is its own polling day, which is the only setting changed. The half-life has by then fallen to 4.6 days, so the last fortnight's polls carry most of the weight. No pollster has a weight of its own based on its record: all start equal, whatever they did later.

The ranges come from 10,000 simulations with every error: national, regional, sampling and local, and each party's swing type.

### From the actual votes

Scotland's true shares on each ballot replace the poll averages. This tests only the step from a Scotland-wide swing to seats. The simulation drops two errors, because nothing is left for them to describe:

- the **national** error, since the national shares are known;
- the **sampling** error, since nobody was sampled.

It keeps the **regional** error, since regions still depart from the Scotland-wide swing, and the **local** error and swing types within them. So these ranges are narrower, and test whether those errors are large enough.

### What a forecast could not have known

No poll finished after the day before polling is used. The settings and the data are not so clean:

- **The error sizes are Westminster's,** worked out from elections up to 2024, so later than 2016 and 2021.
- **The seat rule, the half-life and leaving Others out of the list seats** were chosen after all three results were known, and after trying them on these elections.
- **Polls are chosen by when fieldwork ended.** The pages do not say when each was published, so one that ended the day before may have come out later.
- **The pages were read long after the elections,** and may have been corrected since.
- **Parties not standing are ignored:** Alba Party in 2026, known before polling day. Alba stood in 2021 and is counted then.
