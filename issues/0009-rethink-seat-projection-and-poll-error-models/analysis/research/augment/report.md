# Augmenting the Westminster seat forecast: what would have helped

Written 2026-12-28. Read-only research. All scripts are in this folder and run standalone; the database was opened read-only, nothing in the repo was changed.

"Seats misallocated" is half the sum of absolute seat errors by party, Great Britain. "Given the actual votes" means the rule was fed the true regional vote shares. My own re-implementation of the rule (`lib.py`) reproduces the repo's figures exactly: 213 for today's rule, 256 for flat swing, and 36 of 50 ranges holding, with the same per-election pattern (`t0_baseline.py`, `t5_ranges.py`).

## Answer

Three additions are worth building; the rest either tested badly or cannot be tested here.

1. **Make the ranges honest with one extra shared error** (a shock per type of contest). Tested on ten elections, leave-one-out: ranges hold 42 to 45 of 50 against 36. It does not move the centre.
2. **Remove standing pollster differences from the poll average** (house effects). Pollsters differ from each other by 1.2 to 1.6 points on Labour, Conservative, Reform and Green, as much as one poll's own noise. Adjusting cuts the day-to-day wobble of the average by a quarter to a half for three of five parties. It makes no claim about accuracy.
3. **Borrow the seat pattern from published MRPs**, keeping the site's own poll level. This is the only thing found that improves the centre given the actual votes: 2024 goes from 81 seats misallocated to 24; 2019 stays level (10 against 10) but individual wrong seats fall from 39 to 28. Two elections only, and it has real risks (below).

Not worth building on the evidence: a fixed correction for polling bias in the centre, a tactical-voting term, voter-flow tables, an incumbency bonus, dedicated Scottish and Welsh polls.

## What I tested

### 1. Ranges given the actual votes (`t5_ranges.py`)

The engine's ranges are narrow because its seat error is independent seat by seat, so it averages away over 600 seats; only the swing-type draw is shared. What past elections show instead is errors shared by a whole class of contest: Conservative-held seats with Labour second all moving together (2024: holder 3.1 points worse on the half-lead than the rule said), Lib Dem defences (2015: 4.2 worse), Lib Dem challenges (1997, 2024: 1.5 to 3.2 better).

Test: one random shock per ordered pair (leader, runner-up) per simulation, added to the leader and taken from the runner-up in every seat of that type. Its size was measured on the other nine elections each time (leave-one-out), 400 simulations per election.

| Version | Ranges holding (of 50) | Mean 90% width, two largest parties |
|-|-|-|
| Engine as it is | 36 | 23 seats |
| Shock SD 1.1 points (seat-weighted estimate) | 42 | 38 seats |
| Shock SD 1.9 points (each contest type counted equally) | 45 | 56 seats |
| Same, heavy-tailed | 45 | 53 seats |

45 of 50 is what a 90% range should score. 2024 still holds only 1 of 5 in every version: no sensible width covers a centre that is 50 to 70 seats out. End to end the published ranges are dominated by national polling error (roughly 80 to 140 seats wide for a large party), so this widens them by something like 5 to 15%, not by half.

What it cannot show: ten elections give about 60 contest-type observations, mostly Con/Lab/LD. There is no history for Reform-against-Labour or Reform-against-Conservative contests, which is where it matters now; the same SD is assumed for them.

### 2. Would correcting polls for their usual miss have helped? (`t3_pollbias.py`)

Final-poll averages against results, 1992 to 2024 (PollBase, as in the repo's `uk_final_poll_errors.json`): the Conservatives were understated in 9 of 9 elections (mean 1.9 points), Labour overstated in 7 of 9 (mean 1.3). The Con-Lab lead error averages 3.2 points with an SD of 4.0.

Test: true regional votes, plus each election's actual final-poll error added to every region, through today's seat rule. Then the same with the average past miss subtracted.

| Input | Seats misallocated, nine elections | 2001 onward |
|-|-|-|
| True votes | 206 | 155 |
| Polls as they were | 275 | 210 |
| Minus the mean miss of earlier elections only | 294 | 229 |
| Minus half of it | 249 | 184 |
| Minus the mean of the other eight (leave-one-out) | 275 | 206 |
| Minus half of that | 247 | 183 |

A full correction would not have helped. A half correction gains about 10% in total, by helping in 2005, 2015 and 2019 and hurting in 2010 and 2017 (38 against 33, 40 against 27). The pattern is real in sign but its size swings as pollsters change methods after each miss; 2017 was an over-correction of 2015. For the insurgent right (UKIP, Brexit Party, Reform) the final polls were too high in 3 of 4 elections (mean +1.2), which is too few to act on.

Conclusion: do not shift the centre. If anything is built, put it in the simulation as a lean (the polling error centred slightly off zero), or show a second line, "if the polls miss as they have on average".

### 3. Published MRP seat tables as an input (`t4_mrp.py`, `t4b_mrp2019.py`, `t8_mrp_now.py`)

Method: take an MRP's seat shares and shift them flat inside each region until the region's vote shares equal a target. That strips out the MRP's own polling level and keeps its seat pattern.

2024, target = the true regional votes (Apogee's tables of every forecaster's final seat shares):

| Seat pattern from | Misallocated | Wrong seats | Seat share error (RMSE) |
|-|-|-|-|
| Today's rule | 81 | 112 | 5.0 |
| YouGov | 13 | 51 | 2.9 |
| Electoral Calculus MRP / Survation | 13 / 15 | 90 / 87 | 4.4 / 3.9 |
| Other six MRPs | 30 to 48 | 69 to 98 | 3.8 to 4.4 |
| Mean of nine MRPs | 24 | 54 | 3.1 |
| Half MRP mean, half rule | 53 | 78 | 3.9 |

Every one of the fourteen forecasters' patterns beat the rule. The MRP mean's departures from the rule correlate 0.65 to 0.91 with the true departures, party by party. It captures what the rule cannot: Labour up 2.2 and Reform up 2.4 in Conservative seats with Labour second; Lib Dems up 2.7 where they were second; Labour down and Greens up in Labour seats.

2019, YouGov's final MRP, target = the true regional votes: 10 misallocated against the rule's 10, wrong seats 28 against 39, share error 1.8 against 3.4. Part of that is the MRP knowing where the Brexit Party stood down.

Two warnings from the same tests:

- **With 2024's real polling error added, the rule scores 32 and the MRP pattern 60.** The better pattern loses the lucky cancellation described in the issue's direction note. The owner's stated test is the result given the actual votes, on which the MRP pattern wins clearly; but the published number in 2024 would have been worse.
- **Mid-parliament MRPs agree with each other only moderately.** Today, YouGov (Sept 2026) and More in Common (July 2026) each differ from the rule in about 95 seats' winners and 24 to 34 net seats, but their departures from the rule correlate only 0.3 to 0.6 with each other. So one MRP is a noisy pattern; an average of several is needed, and it will be months old.

Also noted: at each MRP's own regional shares, today's rule already gives totals close to the MRP (Reform 102 against YouGov's 117; 278 against More in Common's 293). The new rule has closed most of the gap the direction note found.

Data: YouGov publishes a CSV of seat shares with ranges under CC BY-NC 4.0, attribution required, automated scraping prohibited, so each release would be a manual download. More in Common publishes an Excel file; its page states no licence beyond "all rights reserved". Electoral Calculus shows seats on pages with no data file or terms found. Releases are roughly yearly (YouGov) to quarterly (More in Common).

### 4. Tactical voting (`t1_tactical.py`)

Third-placed left-of-Conservative parties lose a fraction of their vote to the Labour or Lib Dem challenger in Conservative contests. The fraction measured per election is 0.02 to 0.06 in nine elections and 0.18 in 2024. Applying the average of the other elections: 210 against 213. Applying each election's own true value (which no one could know in advance): 176. A Scottish unionist version adds nothing. This agrees with the earlier rejection. Its variation is real, and item 1's shock covers it.

### 5. Voter flows (`t2_flows.py`)

Seat shares pushed through YouGov's post-election flow tables (who each party's previous voters went to), then shifted to the true regional votes. These tables were measured after the vote, so this is better than any poll crossbreak could do. 2019: 16 against the rule's 10. 2024: 93 against 82. A national flow table makes every party lose in strict proportion, which wipes out the Lib Dems in their own seats (13 seats in 2024 against 72). Not worth building.

### 6. House effects (`t6_house.py`)

293 stored polls since July 2024 with a national row, nine pollsters. Each pollster's average gap from the all-pollster average (leaving its own poll out): Find Out Now Labour −2.3, Green +2.7; More in Common Conservative +1.9, Green −2.1; Opinium Labour +2.0; Focaldata Reform −3.1. SD across pollsters 1.2 to 1.6 points for four parties, against 1.3 to 1.8 for one poll around its own pollster's level. Removing them cut the average's typical one-day move from 0.15 to 0.08 (Conservative), 0.23 to 0.11 (Green), 0.20 to 0.15 (Labour); Reform and Lib Dem unchanged. The level moves by under 0.2 points. This is a simple average, not the site's; YouGov is absent because its national rows are missing from the store.

It does not say which pollster is right. It stops the average moving because of who published this week. With Reform's seats moving about 38 per point of share, that is worth having.

### 7. Scotland and Wales (`t7_where.py`)

Given the actual votes the rule is no worse there than in England: wrong seats per 100 are 8.8 (Scotland), 8.0 (Wales), 7.6 (England). The store has no dedicated Scottish or Welsh Westminster polls, only crossbreaks. Published evidence (Centre on Constitutional Change, 2024) is that pooled Scottish crossbreaks matched full Scottish polls to within 1.9 points. The SNP misses end to end (48 against 35 in 2017, 24 against 9 in 2024) were a shared polling error in 2017 and the rule in 2024, not the crossbreaks. Low value.

## Not tested, from reading

- **Incumbency.** The earlier work found a first-term bonus of one point takes three elections from 35 to 33 and two points to 41. I did not repeat it. MRPs carry it implicitly.
- **Demographics (census, Brexit vote).** Commons Library publishes 2021 census tables on 2024 boundaries as spreadsheets. A swing regression needs coefficients from somewhere, which means respondent data or an MRP's output; item 3 gets the same information ready-made. Electoral Calculus's own 2017 Brexit adjustment made its forecast worse (18 seats of error).
- **Local elections and by-elections.** No public ward-level results database exists; one hobbyist model works at council level and reports no validation. Local votes differ from general election votes (Lib Dems and Greens do better). Large job, value unproven.
- **Candidates standing.** Only matters after nominations close. Then: zero a party where it has no candidate. Small. The 2019 Brexit Party stand-down is part of why YouGov's seat shares beat the rule's.
- **Senedd 2026 as a guide.** Each Senedd seat is two Westminster seats, so real 2026 votes exist for pairs of Welsh seats. Senedd and Westminster votes differ too much (Plaid) to use as a level; possibly a pattern. Untested.

## Options ranked

| # | Option | Improves | Evidence | Data | Size | Main risk |
|-|-|-|-|-|-|-|
| 1 | Shared shock per contest type in the simulation | Ranges: 36 to 42-45 of 50 given the votes | Ten elections, leave-one-out | None new | Small to medium | No history for Reform contests; ranges 5 to 15% wider |
| 2 | House-effect adjustment in the poll average | Steadier average; less dependence on who polled | 293 current polls | None new | Small to medium | Cannot say which pollster is right; needs 8+ polls per pollster |
| 3 | MRP seat pattern, averaged, blended in part | Centre given the votes: 81 to 24 (2024), level in 2019 | Two elections | Free downloads, manual; YouGov CC BY-NC, More in Common unstated | Medium | Two elections; MRPs disagree mid-term; would have scored worse on 2024's actual polls; an input the site does not control |
| 4 | Polling-bias lean in the simulation, or a second line | Honest about a one-sided record | Nine elections; half-correction 10% better, worse in 2010 and 2017 | None new | Small | The bias flips when pollsters over-correct |
| 5 | Candidate stand-downs | A few seats, last month only | 2019 | Nominations list | Small | None much |
| - | Tactical term, flows, incumbency, dedicated Scottish and Welsh polls | Nothing measurable | Tested here or earlier | | | |

## What I could not verify

- Anything about staleness: how fast an MRP's seat pattern goes out of date. The two tests used MRPs from the final week.
- MRP seat tables for 2017 (not found as a download), so the MRP test is two elections.
- More in Common's and Electoral Calculus's terms for reuse. YouGov's licence was read through a page summariser, not word for word.
- Whether polls over- or understated Reform at the May 2026 elections across pollsters; only YouGov's own account was found.
- The house-effect test used a simple average, not the site's capped one, and no YouGov polls.
- My simulation copies the engine's error scales but is not the engine. It matched 36 of 50 exactly at 400 simulations.

## Sources

- Apogee 2024 forecast tables: https://github.com/inglesp/apogee and https://inglesp.github.io/apogee/leaderboard
- YouGov 2019 MRP data: https://yougov.com/en-gb/articles/26533-how-yougovs-2019-general-election-model-works
- YouGov Sept 2026 MRP: https://yougov.com/en-gb/articles/55618-yougov-mrp-shows-labour-would-be-the-largest-party-in-a-hung-parliament-were-an-election-held-tomorrow
- YouGov public data licence: https://yougov.com/en-gb/about/terms/public-data-license
- More in Common July 2026 MRP: https://www.moreincommon.org.uk/?p=6378
- YouGov How Britain Voted 2024: https://yougov.com/en-gb/articles/49978-how-britain-voted-in-the-2024-general-election and 2019: https://yougov.com/en-gb/articles/26925-how-britain-voted-2019-general-election
- Electoral Calculus prediction and tactical voting: https://www.electoralcalculus.co.uk/prediction_main.html , https://www.electoralcalculus.co.uk/blogs/pseph_tactical_2026.html , 2017 error breakdown https://www.electoralcalculus.co.uk/trackrecord_17errors.html
- Mark Pack, PollBase: https://www.markpack.org.uk/opinion-polls/
- Scottish crossbreaks: https://centreonconstitutionalchange.ac.uk/node/1908
- Local-election equivalents: https://andelections.substack.com/p/and-elections-legeee-model
- Commons Library constituency data: https://commonslibrary.parliament.uk/data/local-data/
- Polling error history: https://www.amsr.org.uk/wp-content/uploads/2026/08/AMSR-Polling-in-UK-Elections-since-1945-v2.pdf
