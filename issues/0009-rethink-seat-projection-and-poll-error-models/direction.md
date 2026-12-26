# Stage 2: how to fix it

Draft for discussion, written 2026-12-26. Nothing here is decided until Phil agrees it. It follows [overview.md](overview.md), which describes what the models do today.

**How to read the numbers.** "Seats misallocated" is the number of seats given to the wrong party in the totals (half the sum of the absolute seat errors), Great Britain only. "Given the actual votes" means the rule was fed the true regional vote shares, so only the votes-to-seats step is tested. "End to end" means real campaign polls went in. All of it was run by me today against the live database opened read-only, the site's own git history and public data. My simulations copy the engine's error scales but are not the engine, so treat simulated ranges as close approximations.

## Short answers

1. **Is the region-based approach wrong? No, but most of its value is Scotland and Wales.** On ten election pairs from 1983 to 2024, regional swing beats one national swing (256 seats misallocated against 326). Fed the site's own campaign polls for 2017, 2019 and 2024 it still wins (122 against 140). The nine English regions add much less than treating Scotland and Wales separately, and poll breakdowns flatten them.
2. **The biggest error is the national poll level, not the seat rule.** With a typical polling miss the model is 23 to 37 seats out in an ordinary election. With the true votes it is 4 to 22 out.
3. **The seat rule fails in landslides.** In 1997 and 2024 flat swing gave the collapsing party about 40 and 100 seats too many. Letting a falling party lose in proportion to its strength cuts those two errors from 150 to about 110. It changes nothing in the other eight elections. On 2024's actual polls it would have scored worse, because that year the polls' error and the flat rule's error cancelled.
4. **The published ranges would have held.** Run end to end on 2017, 2019 and 2024, the 90% ranges contain 12 of 15 results, or 14 of 15 with a faster poll average. The old 17-of-20 gate tested something narrower and harsher.
5. **The US models did better in 2026 than the overview suggested.** The site's final House figure (245) was closer to the result (260) than every forecaster found (235 to 241). The structural gaps are real, but the next US elections are in November 2028.

## 1. Is the region-based approach wrong?

### Given the actual votes, ten election pairs

Each rule is given the true vote change for its areas and projects every seat from the previous result.

| Areas and rule | All ten | 1997 and 2024 | Other eight |
|-|-|-|-|
| One GB swing, flat | 326 | 187 | 139 |
| Three nations, flat | 278 | 168 | 110 |
| Eleven regions, flat (today's model) | 256 | 150 | 106 |

Regions win in total. Most of the gain over a single GB swing comes from treating Scotland and Wales separately (326 to 278). The English regions add less (278 to 256), and most of that is 2024: in five of the ten pairs the three-nation swing was level or ahead, and across the eight ordinary elections the two are level (106 against 110). The same holds under every rule in section 3: regions beat nations by 20 to 30 seats in total, nearly all of it in the two landslides.

The published evidence agrees. Electoral Calculus ran the same test on 2010 and found flat swing miscalled 76 seats with one GB swing and 57 with regional swings (https://www.electoralcalculus.co.uk/trackrecord_10models.html). I found no other published like-for-like test.

### End to end, with the site's own campaign polls

The repo's history holds the poll file the original model used, with every poll's regional breakdown, at the commit made on each polling day: `3ab0385f` (2017), `60745bfe` (2019) and `26c5975b` (2024), all at `electionmaps/houseofcommons/predictionModel/polls.csv`. I ran those polls through today's method: the last 60 days, weights halving every 15 days, crossbreak swing per region, flat swing inside the region.

| Input | 2017 | 2019 | 2024 | Total |
|-|-|-|-|-|
| Polls, regional swing (today's model) | 52 | 12 | 58 | 122 |
| Same polls, one GB swing | 47 | 22 | 71 | 140 |
| Same polls, England pooled, Scotland and Wales separate | 50 | 18 | 51 | 119 |
| True GB level, the polls' regional pattern | 11 | 8 | 99 | 118 |
| True regional votes | 4 | 11 | 110 | 125 |

- **The regional pattern in the polls is real.** Compared with the result, the polls' region-by-region differences correlate at 0.75 to 0.97 for Labour and the Conservatives in 2017 and 2024. In 2019 they did not (0.22 and 0.01), when the true differences were small.
- **The pattern is nearly as good as the truth.** Rows three and four differ by seven seats in total.
- **The level is what hurts.** In 2017 the polls had Labour 6.7 points too low and the model was 52 seats out. With the right level it would have been 11.
- **The English regions made no difference end to end.** Pooling England scores 119 against 122. Three elections cannot separate them, and the cross-check below goes the other way.

### Cross-check: 2024 with polls collected independently

A separate sweep collected 107 polls from the last five weeks of the 2024 campaign from the pollsters' own tables, 32 of them with regional breakdowns (More in Common, Deltapoll, BMG, Survation, YouGov, Opinium). The site's old file leaned on different pollsters (Redfield and Wilton, YouGov, Opinium).

| 2024, independently collected polls | Lab | Con | LD | Misallocated |
|-|-|-|-|-|
| Result | 411 | 121 | 72 | |
| Regions, flat (today's model) | 437 | 121 | 53 | 30 |
| Regions, falling parties 0.6 proportional | 466 | 90 | 54 | 60 |
| England pooled, flat | 380 | 193 | 39 | 76 |
| England pooled, falling parties 0.6 proportional | 402 | 168 | 40 | 52 |

- **The rule finding repeats.** On 2024's real polls the flat rule is ahead, for the reason section 2 gives.
- **The pooling finding reverses.** Here the regional breakdowns were worth 46 seats; with the old file they cost 7. So there is no case for pooling England.
- **The pollster mix alone moved the answer by 28 seats** (58 with the old file, 30 with this one), on the same election and the same method.

### Poll breakdowns flatten the regions

In every case I can check against a result (Conservative, Labour and Liberal Democrat in 2017, 2019 and 2024), the polls showed the English regions closer to each other than they turned out to be. The independently collected 2024 polls show it too (0.58, 0.78 and 0.79 of the true distance), which makes twelve cases of twelve. Pooled, a region's distance from the England figure was 0.82 of the true distance; for the Conservatives in 2024 it was 0.53. The likely cause is that polls are weighted to national targets, not regional ones.

Today's polls show the same thing more strongly. Against the 2024 result, the spread of the Conservative vote across English regions is 0.36 in More in Common's breakdowns, 0.48 in Find Out Now's and Opinium's, and 0.62 in YouGov's, while the party's national share has barely moved. Pollsters disagreeing this much about the same electorate means at least part of it is the polls, not the voters.

The model reads this flattening as a swing: a party looks as if it is falling in its strong regions and rising in its weak ones. Undoing it (stretching each region's distance from the England figure by 1/0.82) improves the three past elections slightly (122 to 117) and moves today's seats by under ten (Reform 41 to 45). It also means the stage 1 observation that today's crossbreaks "show proportional swing between regions" is partly this artefact.

Stage 1 measured the same thing on current polls: two independent groups of pollsters agree on the regional pattern (correlation 0.77), and adding realistic noise to regional swings costs two to six seats.

### The site's own record

The final published prediction before each election, from git history:

| Election | Prediction | Result | Misallocated |
|-|-|-|-|
| 2015 (`15d893d7`) | Con 273, Lab 275, SNP 53, LD 24 | 331, 232, 56, 8 | 61 |
| 2017 (`3ab0385f`) | Con 350, Lab 222, SNP 47, LD 8 | 318, 262, 35, 12 | 45 |
| 2019 (`60745bfe`) | Con 350, Lab 216, SNP 44, LD 17 | 365, 203, 48, 11 | 20 |
| 2024 (`26c5975b`) | Lab 435, Con 114, LD 55, SNP 21 | 412, 121, 72, 9 | 36 |

The 2024 prediction was as close as the average of the published MRPs (Labour 441, Conservative 101, Liberal Democrat 62). The three worst years are the three large polling misses.

The original model was the same idea as today's: a flat regional swing from crossbreaks, with a floor at a tenth of the previous share (`polling_essentials.py:77-126` at `60745bfe`). It differed in two ways worth keeping in mind. It weighted polls much faster near an election (weights fell 8%, 15% and 30% a day in 2017, 2019 and 2024). It also used dedicated Scottish, Welsh and London polls at three to six times the weight of a crossbreak.

## 2. Where the error comes from

### 2024 was two errors that cancelled

| 2024 | Polls as they were | True GB level |
|-|-|-|
| Flat swing | Lab 461, Con 92 (58 misallocated) | Lab 339, Con 210 (99) |
| Falling parties fully proportional | Lab 516, Con 35 (117) | Lab 379, Con 168 (57) |

Result: Labour 411, Conservative 121.

The polls overstated Labour's lead by about seven points, which inflates Labour. Flat swing understated the Conservative collapse, which deflates Labour. The two cancelled. A better seat rule fed the same polls would have done worse.

This is not a reason to keep the flat rule. The cancellation needed the polls to understate the collapsing party. Today the falling party is Labour, and the final polls have overstated Labour in seven of the last nine elections (https://www.electoralcalculus.co.uk/trackrecord.html). If that happens again the two errors add.

### Expected error once polling error is included

I took the true regional swings for all ten pairs and added a random national polling error of the size the engine assumes (SD 2.94 points for a party on 30%), 200 times each.

| Rule inside regions | All ten | 1997 and 2024 | Other eight |
|-|-|-|-|
| Flat (today) | 378 | 151 | 227 |
| Falling parties 0.6 proportional | 371 | 133 | 237 |
| Falling parties fully proportional | 370 | 124 | 246 |
| More proportional the bigger the fall | 363 | 127 | 236 |

Two things follow. With polling error included the model is 23 to 37 seats out in an ordinary election, against 4 to 22 with the true votes: the poll level is the larger error. And once it is included, the choice of rule moves the expected total by only 4%: a proportional rule gains in landslides and gives a little back elsewhere, because it turns a wrong poll level into more wrong seats.

### On the three elections with real polls, the new rule scores worse

| Rule, same polls | 2017 | 2019 | 2024 | Total |
|-|-|-|-|-|
| Regions, flat (today) | 52 | 12 | 58 | 122 |
| Regions, falling parties 0.6 proportional | 54 | 11 | 91 | 156 |
| England pooled, falling parties 0.6 proportional | 52 | 16 | 35 | 103 |

All of the difference is 2024, and it is the cancellation above. I am not treating the third row as a result: one election moves it by 56 seats, and the independently collected 2024 polls reverse it (section 1). It does show that a proportional rule and flattened regional breakdowns compound, since both push a falling party down hardest where it is strong.

## 3. Swing rules assessed

### Given the actual votes, ten pairs, regional swings

| Rule inside regions | All ten | 1997 and 2024 | Other eight |
|-|-|-|-|
| Flat (today) | 256 | 150 | 106 |
| Falling parties 0.3 proportional | 241 | 136 | 105 |
| Falling parties 0.6 proportional | 226 | 121 | 105 |
| Falling parties fully proportional | 212 | 107 | 105 |
| More proportional the bigger the fall | 214 | 109 | 105 |
| Transfer: freed votes go to the gainers seat by seat | 205 | 93 | 112 |
| Everyone fully proportional (six pairs only) | 209 against 171 flat | | |
| Strong transition, 25-point threshold (six pairs only) | 167 against 171 flat | | |

- **"Falling parties proportional"** means a party losing votes loses more where it was strong, and a party gaining votes gains the same everywhere. "0.6" is a blend: 60% proportional, 40% flat.
- **"The bigger the fall"** uses no proportionality when a party loses under a tenth of its regional vote, rising to full when it loses 40% or more. Fisher and Dibden reached the same rule of thumb from history: losses are proportional when the collapse is overwhelming and uniform when it is moderate (https://electionsetc.com/2024/06/26/breaking-the-swingometer-historical-precedents-for-proportional-change/).
- **Transfer** is best in both landslides (17 in 1997 against 40 flat) and worst in ordinary years.
- **Strong transition** is Electoral Calculus's old rule. In its plain form it barely beats flat here, because it protects a party's strongest seats, which is the opposite of 2024.

### What each party actually did

For every party whose GB share moved two points or more, I measured how proportional its change was inside regions (0 is flat, 1 is fully proportional).

| Direction | Cases | Mean | Spread (SD) |
|-|-|-|-|
| Falling | 11 | 0.58 | 0.46 |
| Rising | 9 | 0.08 | 0.28 |

The big falls: Conservatives 1997 0.50, Liberal Democrats 2015 0.43, UKIP 2017 0.83, Conservatives 2024 0.83. The engine today draws one value for every party at once, centred on zero with SD 0.38 (`data/models/support/monte_carlo.py:960`). The evidence says falling parties sit around 0.6 and rising parties around zero.

### Against published MRPs at the same vote shares

I shifted the site's regional swings so that its GB shares matched each MRP's headline, then counted seats.

| MRP | MRP seats (Lab / Con / Reform) | Flat | Half proportional | Fully proportional |
|-|-|-|-|-|
| YouGov, Sept 2025 | 144 / 45 / 311 | 169 / 61 / 259 | 144 / 38 / 294 | 116 / 22 / 329 |
| More in Common, July 2026 | 110 / 96 / 293 | 155 / 92 / 236 | 140 / 82 / 259 | 116 / 70 / 289 |
| YouGov, Sept 2026 | 241 / 130 / 123 | 241 / 131 / 110 | 231 / 119 / 124 | 222 / 104 / 145 |

The three MRPs match three different rules. A rule around the middle, with honest uncertainty either side, sits inside the range of what the MRP producers themselves publish. MRP headline shares are from the pollsters' pages cited in the research notes.

### Effect on what is published

| Date | Published (Lab / Con / Reform) | Falling parties half proportional | Fully proportional |
|-|-|-|-|
| 2025-11-15 | 120 / 39 / 361 | 98 / 35 / 384 | 73 / 29 / 405 |
| 2026-06-01 | 132 / 64 / 288 | 102 / 57 / 316 | 78 / 50 / 337 |
| 2026-12-22 | 335 / 140 / 41 | 329 / 143 / 44 | 321 / 145 / 47 |

The change is large when Labour is far below its 2024 share and small now.

## 4. Other models assessed (UK)

| Model | What it needs | Record | Verdict |
|-|-|-|-|
| Own MRP | Respondent-level data on 13,000 to 100,000 people | 2024 MRPs ranged from Labour 420 to 516; average misallocation about the same as this site's | Not possible without raw data |
| Blend in published MRPs | Constituency tables scraped from each release, in differing formats | The Economist and others did this in 2024; MRPs disagree by 50+ seats a party | Useful as a benchmark in the console; not as an input yet |
| Strong transition with per-seat thresholds (Britain Predicts) | Voter-switching rates per seat from survey data | Best seat totals of 2024 (https://inglesp.github.io/apogee/leaderboard) | The plain form does not help here; the tuned form needs data the site lacks |
| Demographic regression of swing | Census variables per seat, a fitted model per election | Electoral Calculus 2024: 65 seats wrong on true shares against 142 for plain flat swing | A larger project; revisit if the simple rule proves too weak |
| Tactical voting term | Polls of tactical intent, or a fitted pattern | Worth about 45 Conservative seats in 2024, and 43 in 1997 | No version I tested helps (below); a published estimate could be shown alongside |
| Incumbency bonus | Nothing new | First-term holders beat the projection by 2 to 5 points in 2015, 2017 and 2019 | A bonus improved individual seat calls slightly and made totals worse beyond one point; leave out |
| Forecast mode (drift back towards the last result) | A fitted reversion rate | Fisher: about half of mid-term poll movement unwinds by polling day | A different product from a nowcast; a decision for Phil, not a fix |

Tested and rejected:

- **Holder bonus in marginals.** Holders in seats with majorities under ten points beat the projection by 1.6 to 3.4 points in all six recent pairs, but adding it moves totals from 138 to between 139 and 178.
- **First-term bonus.** One point takes three chained pairs from 35 misallocated to 33; two points takes them to 41.
- **The old cluster terms** (issue 0003's attempts). All three widened the ranges and left the centre alone. Labour's simulated spread was 11 to 14 seats and reaching 411 needed about 44.

## 5. The polling-error model (UK)

### End to end, the ranges hold

I simulated 500 elections from each year's campaign polls, with the engine's national, regional and seat error scales, and compared the 90% range with the result for the five largest parties.

| Poll average | Today's swing-type treatment | Falling parties 0.5 ± 0.4 |
|-|-|-|
| Today's (60 days, 15-day half-life) | 12 of 15 | 12 of 15 |
| Faster (21 days, 4-day half-life) | 14 of 15 | 14 of 15 |

In 2024 Labour's 411 sits inside 376 to 504, and the Conservatives' 121 inside 54 to 163. The misses are Labour and the SNP in 2017 with the slow average, and the Liberal Democrats in 2024 (72 against 29 to 65).

### Why the old gate failed anyway

The 17-of-20 gate gave the model the actual votes and asked whether the ranges still covered the result. That removes the national polling error, which is most of the range. What is left has to cover 2024's seat-rule error on its own, and never could. The gate also counted four Northern Ireland cells that are always covered.

It tested a real weakness, but not the thing the page publishes. What the reader sees is the end-to-end range.

### What still needs fixing

- **Swing type.** One factor for all parties centred on zero does not match the evidence in section 3. Making it party-specific and centred on the evidence took coverage given the actual votes from 18 of 30 to 21 of 30 on six pairs.
- **The poll average is slow in a campaign.** In 2017 the 60-day average had Labour 6.7 points too low; a faster one (21 days, 4-day half-life) had it 5.1 too low and takes the model from 52 seats out to 42. Over the three elections the faster average scores 101 against 122.
- **Regional breakdowns are flattened** (section 1). Small in seats, but it is a bias, so it does not average away.
- **One pollster can dominate.** Three pollsters carry 83% of today's weight, with standing differences of three to four points between them. In 2024 a different mix of pollsters moved the model's answer by 28 seats (section 1).
- **Two importer faults.** 49 of 50 YouGov polls this year have no national row; BMG's national rows sum to 85.
- **The regional error scale (1.5) was never fitted.** The end-to-end runs give a way to fit it: the polls' regional pattern missed the true one by 2.0 to 3.5 points for the two main parties.
- **Seat-level probabilities.** The old record found them overconfident. Not re-tested here.

## 6. The US models

### How they did

| | Site's final run | Result | Other forecasters |
|-|-|-|-|
| House 2026, Democratic seats | 245 | 260 | 235 to 241 |
| Senate 2026, Democratic seats after the election | 54 (20 of the 35 up) | 56 (22 of 35) | 51 to 53 |

The site was closest on both totals. Part of that is luck: the polls understated Democrats by about five points, and the site ignored the Republican-drawn maps that the others priced in. On individual seats it was worse, with 29 House winners wrong against 13 to 17 for the best forecasters. Forecaster figures are from https://blog.fiftyplusone.news/p/fiftyplusone-first-among-forecasters and the roundup at https://newsweek.com/who-will-win-the-midterms-what-6-major-forecasters-predict-12651907.

### What the evidence says to change

| Area | Evidence | Change |
|-|-|-|
| Uncertainty | None is modelled. Real error is about twice sampling error and is shared across races. | One shared national error (SD about 4 points of margin for House and Senate, 2.5 to 3 for President, fat-tailed) plus a seat or state error of 5 to 6, widening with time to the election |
| Senate baseline | State error from the previous Senate race alone: 9.4 points (2024) and 7.0 (2026). Presidential lean alone: 6.4 and 6.6. Half of each: 6.0 and 5.9. | Blend the previous race with the state's presidential lean |
| Senate polls | 21 polled races in 2026: poll averages missed by 6.2 points (root mean square), the model by 9.4 | Give state polls more weight against the baseline; published models use about 60% polls close to the election |
| House baseline | Previous result plus swing: 5.35 points mean error. Presidential lean plus incumbency: 5.62. The average of the two: 4.49 (the research sweep's backtest, 2014 to 2024, unreviewed). | Average the two; use lean plus incumbency alone in redrawn or uncontested seats |
| Redrawn maps | 16 of the 29 wrong House calls were in the nine redrawn states | Presidential results on the current lines exist as public sheets (The Downballot) |
| Open seats | Seats where the member stood down swung 5 to 6 points against the holding party | An incumbency term |
| Poll base | Raw poll figures are compared with shares of votes cast (`data/models/us/_common.py:814-816`) | Rescale national polls as seat polls already are |
| President | Uniform swing has worked: state scatter 2.5 points in 2024, 2.9 in 2020 | Keep; add uncertainty |

Four fixes already written and never merged are in commit `44dd8336`: a Senate swing anchor (it took the 2022 Senate bias from +12.5 to +0.6), the phantom-party fix, a per-cycle Senate roster and poll evidence columns. They can be recovered.

### Timing

The next US elections are in November 2028. Only the 2028 President map is published, last run on 2026-08-17 from 17 polls of one hypothetical pairing. Polls this far out have missed the final margin by about ten points on average (cited in the research notes as a search-result summary of a FiveThirtyEight article, not opened).

## 7. Recommended direction

### Westminster

1. **Keep regional swing from crossbreaks, and correct its flattening.** Scotland and Wales stay separate whatever happens. For the English regions, the build tests three versions on both kinds of test: as now, stretched to undo the flattening, and pulled part-way to the England figure.
2. **Change the rule inside regions.** A falling party loses partly in proportion to its strength, more so the bigger its fall. A rising party gains flat. A fixed blend of about 0.6 is the simpler fallback.
3. **Make the swing-type uncertainty match the evidence.** Each party gets its own draw: falling parties around 0.6 with a wide spread, rising parties around zero.
4. **Repair the poll average.** Fix the two importer faults, limit any one pollster's share of the weight, and make the average faster as an election approaches.
5. **Judge it end to end.** Replace the 17-of-20 gate with three reported tests: seats misallocated given the actual votes on ten pairs, shown with and without the two landslides; end-to-end coverage and accuracy on the elections that have campaign polls; and the same with each election held out. Commit the ten-pair results and the old poll files as test fixtures.
6. **Show one answer.** Decide what the page leads with, so the central projection and the simulation stop disagreeing in public.

### US

Do it second. The order by value: uncertainty for all three; the Senate baseline blend and poll weight; the House baseline with redrawn maps and incumbency; the poll-base fix; recovery of the four unmerged fixes. Decide separately what the President page shows until candidates are known.

### What this will and will not do

- It will not make the central projection much more accurate in an ordinary election. Polling error dominates and no seat rule removes it.
- It would have scored worse on 2024's actual polls (section 2). The case for it rests on the ten pairs given the actual votes, the expected-error table and the MRP comparison, not on the three end-to-end elections.
- It should roughly halve the excess error in a collapse, and stop the model's centre sitting at the conservative edge of the published MRPs when a major party is far below its last result.
- It keeps ranges that already hold end to end, and makes them hold better when the polls are right.

## 8. Alternatives and why they lost

| Alternative | Why it lost |
|-|-|
| Drop regions for one national swing | Worse on ten pairs (326 against 256) and end to end (140 against 122) |
| Pool England, keep Scotland and Wales separate | Level in ordinary elections, 18 to 24 seats worse in the two landslides given the actual votes, and 46 seats worse on the independently collected 2024 polls; kept as a test in the build, not adopted |
| Keep the flat rule | 150 seats misallocated across the two landslides given the actual votes, against about 110; today's Labour fall is the same kind of case |
| Fully proportional for falling parties | Best given the actual votes, but the most exposed to a wrong poll level (Labour 516 in 2024) and slightly worse in ordinary years once polling error is included |
| Transfer rule | Best in both landslides, worst in the other eight; worth carrying into the build's tests as the main challenger |
| Strong transition | No gain in its plain form; the form that won 2024 needs survey data |
| Own MRP, demographic regression | Data or scale beyond a one-person site for now |
| Tactical or incumbency terms | No tested version improved seat totals |
| More error terms to pass the old gate | Three attempts widened ranges without moving the centre; the gate tested the wrong thing |

## 9. What would change my mind

- **The build's harness disagrees.** My scripts are quick re-implementations. If the real engine, scored on the same ten pairs, shows no gain from the new rule in 1997 and 2024, drop it.
- **The end-to-end record keeps disagreeing.** If the build's end-to-end runs, with the flattening corrected, still show the new rule behind the flat one once 2015 is added, keep the flat centre and put the evidence into the spread only.
- **2015 goes the other way.** The 2015 poll file is in a different format and I did not run it end to end. If crossbreaks did worse than a national swing there, the case for regions weakens to two wins in four.
- **A rising party stops being flat.** Reform's 2024 rise was 16.5 points in Conservative-held seats and 8.5 elsewhere (Curtice). If current polls show Reform's gains concentrated where Labour is falling, the transfer rule becomes the better choice.
- **The MRPs converge.** If the next round of MRPs agrees on a much more proportional picture, move the centre up.
- **The older results turn out to be wrong.** The 1983 to 2005 pairs come from Electoral Calculus's flat files (https://www.electoralcalculus.co.uk/flatfile.html). Every election matches the published GB seat totals exactly and each party's vote to within about 750 votes, after 15 source rows were corrected. Two soft spots remain: the 2001 notional results for the 59 new Scottish seats differ from the Norris database by over two points in 9 of 57 seats, and Scotland's 1992 notionals are unchecked seat by seat.

## 10. Decisions for Phil

1. **The Westminster direction.** Agree section 7, keep the flat rule and fix only the inputs and display, or go further (transfer rule, MRP blend)?
2. **What the page leads with.** Today the central map says Reform 41 and the simulation's median says 69. The options are the central projection with ranges shown by default, the simulation's expected seats as the headline, or today's tickbox. This reverses or confirms the earlier choice to put uncertainty behind an opt-in.
3. **US scope and order.** Westminster first with the US as a second issue, both in this issue, or US first? And what the President page shows meanwhile.
4. **Nowcast or forecast.** Keep "if an election were held today", clearly labelled, or add a forecast that drifts back towards the last result?
5. **The success test.** Replace the 17-of-20 gate with the three tests in section 7?
6. **Keeping the analysis.** The scripts and data files are in a scratch folder a reboot can clear. Save them into this issue's folder on the planner branch?

## 11. What I could not verify

- The engine itself was not rerun; simulated ranges here are approximations of it.
- The 2015 end-to-end run, and any election before 2017 with crossbreak polls.
- Whether today's importers would parse 2017 to 2024 tables the way the old poll file recorded them. Pollster quirks were ported from the original model's code.
- The independent poll cross-check covers 2024 only. For 2017 and 2019 the site's old poll file is the only source used.
- Seat-level accuracy of the Scottish notional results for 1992 and 2001 (section 9).
- Published intervals for the Economist, FT and Britain Predicts in 2024; a certified 2026 House vote; post-mortems from most US forecasters.
- Seat-level probability calibration, and Scotland and Wales crossbreaks against dedicated polls for this parliament.

## 12. Holyrood

Added on 2026-12-26 after Phil asked whether the direction can be applied to Holyrood at the same time.

### What the Holyrood model does today

One Scotland-wide swing per party and ballot, added flat to every constituency and every regional list, then the list seats are allocated by D'Hondt (`data/models/holyrood/run_holyrood_uns_model.py:545-611`). There are no regional swings, because Scottish polls are national. The poll average halves every 28 days over the last 365 (`run_holyrood_uns_model.py:75-76`). There is no simulation and no range. It is separate code from Westminster's and shares none of the projection or uncertainty modules. The next election is in 2031.

### The proposed rule does not help here

Given the actual Scotland-wide votes on both ballots, all 129 seats:

| Rule | 2011 to 2016 | 2016 to 2021 | 2021 to 2026 | Total | Constituencies only |
|-|-|-|-|-|-|
| Flat (today) | 7 | 4 | 2 | 13 | 10 |
| Falling parties 0.6 proportional | 8 | 3 | 6 | 17 | 15 |
| Falling parties fully proportional | 7 | 2 | 7 | 16 | 16 |

In 2026 the SNP and the Conservatives each fell about ten points in the constituency vote. Flat swing gives the SNP 60 seats and the proportional rule 64 or 65; they won 58. Flat swing is already within 13 seats of 387 across the three elections, so there is nothing here for a new rule to fix. Three elections is a small sample.

### A fault in the stored Holyrood polls

In 26 of the Holyrood polls stored for 31 March to 5 May 2026, Reform's figure is recorded under the Alba Party and Reform shows 2 to 4%. The rows also sum to 110 to 119. For example the YouGov poll ending 2026-05-05 is stored as SNP 39, Others 19, Labour 18, Alba 18, with no Reform row at all. Polls from the same weeks that were stored correctly have Reform on 17 to 20%.

This is why the site's last pre-election prediction had Reform on 12% of the vote and 12 seats, against 16.5% and 17. Stage 1 called that a polling miss. It was an import fault: the polls were about right. I have not traced the cause in the importer (`data/importers/polls/holyrood/holyrood_wikipedia_import.py`).

### What carries over and what does not

| Part of the direction | Holyrood |
|-|-|
| Rule inside regions | No. Flat tests better here, and there are no regions. |
| Poll-input repairs | Yes. Fix the Reform and Alba fault, repair the 26 stored polls, and add a check that a poll's rows sum to about 100. |
| Faster average near an election | Likely, but untested: my rebuild of the Holyrood average did not reproduce the model's, because of the fault above. |
| Seat ranges | Possible, but it is new work: Holyrood has no simulation today and would need its own error scales and a two-ballot simulation. |
| End-to-end testing | Yes, once the stored polls are repaired: the database has 294 Holyrood polls from 2021 to 2026. |

## 13. What the page leads with

Added on 2026-12-26 for the discussion of decision 1. Phil's point: with the tickbox on, the headline and the map give different numbers.

### Why the two numbers differ

Published run of 2026-12-22, Great Britain:

| | Lab | Con | Ref | LD | SNP |
|-|-|-|-|-|-|
| Seats coloured for the party on the map | 335 | 140 | 41 | 69 | 24 |
| Seats where the party is the simulation's favourite | 336 | 139 | 41 | 69 | 24 |
| Simulated average | 310 | 137 | 75 | 63 | 25 |
| 90% range | 233 to 382 | 80 to 201 | 26 to 146 | 50 to 75 | 14 to 37 |

The map is the same either way: each seat's favourite in the simulation is its central winner in all but one of 632 seats. The totals differ because a map gives a seat wholly to its favourite, and the simulation counts chances. Reform is the favourite in 41 seats, has a 25 to 50% chance in 81 more and a 10 to 25% chance in another 108. Adding up its chance in every seat gives 75.

How sure the favourite is, by seat: under 60% in 128 seats, 60 to 75% in 129, 75 to 90% in 136, and 90% or more in 239.

The page already has each seat's win chances (`prediction-simulation.json`, the fourth value of each `u` row), so shading the map needs no change to the pipeline. With the tickbox on today, the headline and the seat popup change and the map does not (`electionmapslogic/dom.js:1825`, `electionmapslogic/uncertainty.js:246-265`). The trends file stores both numbers for each run (`s` and `sm`).

### Which number was closer on past elections

Net seats misallocated, with today's engine approximated (`hl1.py`, 400 simulations):

| Test | Central count | Simulated average |
|-|-|-|
| Ten pairs given the actual votes | 256 | 236 |
| The eight ordinary elections of those | 106 | 101 |
| 2017, 2019 and 2024 from the real campaign polls | 122 | 117 |

The average was closer in five of the ten pairs, further off in four and level in one. The difference is small and not consistent. For Reform in 2024, given the actual votes, the central count gave 0 seats and the average 14; it won 5.

## Appendix: where the analysis lives

The scripts and research notes are saved in this issue's [analysis](analysis/README.md) folder (Phil, 2026-12-26). The data files they read are not stored; the folder's README says how to rebuild each. The working copy, data included, is in the scratch folder `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad`, which a reboot can clear.

| File | What it does |
|-|-|
| `ukdata.py` | Read-only loaders for the database's election pairs |
| `bt1.py` to `bt8.py` | Swing rules given the actual votes; `bt7.py` and `bt8.py` are the ten-pair tables |
| `e2e.py`, `e2e2.py`, `e2e_cov.py` | End-to-end runs and ranges from the site's old poll files |
| `e2e3.py`, `polls2024/polls2024.json` | The 2024 cross-check and the independently collected polls behind it |
| `att1.py` to `att3.py` | The flattening of regional poll figures, and what undoing it does |
| `bt9.py` | Nations against regions under each rule |
| `exp1.py` | Expected error with random polling error |
| `cov1.py`, `lam1.py`, `inc1.py`, `tac1.py`, `tac2.py` | Coverage given the actual votes, swing-type estimates, incumbency and tactical tests |
| `mrp1.py`, `now1.py` | MRP benchmark; rebuild of the published projections |
| `xb1.py` to `xb3.py`, `he1.py` | Crossbreak reliability and house effects |
| `us1.py` to `us4.py` | US scoring and backtests |
| `hr1.py` | Holyrood: the rule on three election pairs, both ballots |
| `hl1.py` | Central seat count against the simulated average on past elections |
| `oldsite/` | Poll files, predictions and model code extracted from git history |
| `hist2/pairs.json` | 1983 to 2005 results, four pairs, from Electoral Calculus's flat files, with its build and check scripts in `hist2/scripts/` |
| `historical-transitions-v1.json` | 1997, 2001 and 2005 results from commit `44dd8336` |
| `research-uk.md`, `research-us.md` | Source-by-source research notes with links |
| `old-records-digest.md`, `commit-44dd8336-digest.md`, `us-model-map.md` | Digests of the old issues, the old commit and the US code |
