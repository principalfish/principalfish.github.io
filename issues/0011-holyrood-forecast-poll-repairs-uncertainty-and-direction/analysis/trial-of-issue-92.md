# Issue 92's merged code tried on Holyrood, 2026-12-28

Phil: "can you look at what we just merged via issue 92 and try that out". Scripts:
`trial92.py` and `now.py` (they need `e2e.py`, `e2e2.py`, `hdr.py`, `compare.py`).
Read-only; polls re-read from saved Wikipedia pages. It runs the real seat rule, poll
average settings and simulation from `data/models`; the list allocation is a prototype
with Others left out. Scratch approximations: every poll counted as 1,000 people, both
ballots given the same national and regional error draws, 4,000 simulations.

**Correction to `first-findings.md`:** its "Westminster's" seat rule compared each seat
with the party's share across Scotland. The merged code compares it with the seat's own
region. Done that way, the rule is level with flat swing, not worse.

## Three past elections, polls to the day before

| Version | 2016 | 2021 | 2026 | Seats wrong of 387 | Constituencies wrong of 219 |
|-|-|-|-|-|-|
| Today's average, flat | 12 | 4 | 3 | 19 | 19 |
| 92's average, flat | 9 | 4 | 4 | 17 | 18 |
| 92's average and rule, as merged | 9 | 4 | 5 | 18 | 17 |
| 92's average, rule across Scotland | 9 | 4 | 7 | 20 | 20 |

Given the actual votes: flat 8 seats and 23 constituencies wrong, as merged 10 and 21.
These differences are too small to rank flat and the merged rule on three elections.

**Ranges**, 92's settings unchanged: the 90% ranges held 14 of 16 times for the named
parties. Both misses are 2016 (Conservatives 31 against 17 to 28; Greens 6 against 8 to
10). Doubling the regional error to 3 points changed nothing. 2016 is the poll miss.

## The poll window does not carry over

Westminster counts polls for 60 days. Scottish polls are rarer: gaps of over 60 days
happened 7 times before 2021 and twice before 2026.

- On 2026-12-28 the merged settings use one poll (Ipsos, 18 November).
- From 2027-01-18 they would find none.

## Polls from before the last election still count

The Holyrood model looks back a year with no stop at the last election. On 2026-08-24,
49% of the weight was on polls taken before the May election, faulty ones included. They
are excluded for good only once the average starts at the election.

## What the forecast would say on 2026-12-28

| Party | 2026 result | Today's method, stored polls | This cycle's 8 surveys, 30-day average, merged rule |
|-|-|-|-|
| SNP | 58 | 59 | 54 (46 to 61) |
| Labour | 17 | 18 | 20 (14 to 25) |
| Greens | 15 | 14 | 16 (12 to 21) |
| Reform | 17 | 14 | 16 (11 to 21) |
| Conservative | 12 | 13 | 13 (9 to 19) |
| Lib Dem | 10 | 11 | 10 (6 to 15) |

## On the site

Holyrood needs `pollTracker`, `polltrackerDataPath`, `uncertaintyDataPath` and
`polltrackerDefaultParties` in the manifest, and `hiddenElectionIds` cleared. `predict`
stays out.

## Where the rule helps and hurts (`shares.py`, `example.py`)

Average miss in a party's constituency share, in points, given the actual Scotland vote.

| Fall | Seats | Flat | Rule as merged |
|-|-|-|-|
| Conservatives 2026, 21.9 to 11.8 | 18 where they had 30% or more | 3.8 | 5.8 |
| | 55 others | 2.9 | 2.3 |
| Labour 2016, 31.5 to 22.6 | 46 where they had 30% or more | 4.3 | 4.5 |
| | 27 others | 5.2 | 4.3 |
| SNP 2026, 47.8 to 38.2 | all 73 | 3.2 | 3.2 |

It stops a party being wiped out where it was weak, and takes too much off Conservative
strongholds. Holyrood has no regional polls, so every region gets the same swing.
