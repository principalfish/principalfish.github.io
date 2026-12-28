# Alternative kinds of Westminster seat model: survey and test

Written 2026-12-28. Read-only research. Scripts beside this file: `alt.py` (models and leave-one-out test), `alt2.py` (nested leave-one-out, and random poll error), `alt3.py` (where the learned pattern comes from). Run with `python3 alt.py` from this folder; they read the two election JSON files and write nothing.

Evidence tags: **[T]** my own test result; **[R]** read on a fetched page (through a page reader, so reported from the page but not eyeballed in raw HTML); **[R-raw]** I extracted the text myself; **[N]** taken from the issue's existing research notes (`analysis/notes/research-uk.md`), not re-fetched; **[C]** my arithmetic; **[NF]** looked for, not found.

## Answer

**Neither replace the model nor build a second full model beside it.** No model that one person can run from public data has a record that beats a regional swing rule of the kind the site already has. The models that do beat it need data the site cannot get (tens of thousands of survey respondents, or an exit poll). On the ten past elections, with one election left out at a time, a regression that learns the swing pattern from the other nine scores 186 seats misallocated against the current rule's 213, but all of that gain is 1997 and 2024 each learning from the other; trained on the eight ordinary elections only, it is no better (28 and 87 against 27 and 82). That is not evidence to replace on.

Two things are worth carrying forward, both small:

1. A **benchmark line** from other people's published figures (the average of published MRPs and Electoral Calculus) in the console. Combining independent forecasts is the alternative with the best record: in 2024 the average of the four method families was about 25 seats out, against 36 for this site, 53 for the MRP average and 88 for plain uniform swing [C from R].
2. The **challenger term** the regression found (the second-placed party gains extra when the seat's holder is collapsing) is the one new pattern in my test. It belongs to the researcher looking at additions, with a warning: its evidence is two elections, and its direction today is uncertain.

## 1. What is used and published

"One person, public data?" means: could the site's owner run it from freely available data with no survey of his own.

| Kind of model | Who | How it works, in plain words | Record | Data | One person, public data? |
|-|-|-|-|-|-|
| Uniform or regional swing from polls | This site; Fisher's "simple models"; many hobby sites | Add the change in the polls since the last election to every seat | 2017 and 2019: best method on average across the campaign (Fisher et al.) [N]. 2024: Con 206, Lab 369, about 88 seats misallocated [C from R] | Polls, last result | Yes |
| Proportional or blended swing, by region | CBC Poll Tracker and The Writ (Grenier, Canada); 338Canada's core | Scale each seat's last result by the regional change; The Writ uses half proportional, half uniform, then adjusts for incumbents, leaders, by-elections | 338Canada: 299 of 343 ridings right in 2025 (87%); 2,120 of 2,382 (89%) over all its elections [R]. CBC 2021 called 137 Lib, 124 Con, 39 Bloc, 35 NDP; its own review says "not as close as it could have been" [R, search summary] | Polls with regional breaks, last result | Yes. Both Canadian sites are one-person operations |
| Transition models (Electoral Calculus's Transition and Strong Transition; Britain Predicts) | Electoral Calculus to 2017; New Statesman | A falling party's lost voters are handed to the rising parties seat by seat; "strong" voters stay loyal | EC's own 2010 test on true votes: 54 to 57 seats wrong with regional swings, against 57 for flat [N]. EC's STM in 2024: seat-total error 29.6, among the worst. Britain Predicts (a tuned STM): 7.4, the best of 2024 [N] | Plain form: nothing new. Britain Predicts: survey switching rates per seat | Plain form yes; the tuned form no |
| Regression of swing on seat characteristics | Electoral Calculus since 2019; 338Canada's adjustments; PollCheck | Fit how vote change varies with a seat's make-up (age, education, Leave vote, density), then apply it | EC on the true 2024 national shares: 65 seats wrong against 142 for uniform swing; 2019: 34 against 48 [N] | Census by seat (free) plus something to fit the pattern on: a large poll with respondents' seats, or published MRP tables | Only if the pattern is borrowed from published MRPs or a past election |
| MRP (comparison point only) | YouGov, More in Common, Survation, Focaldata, EC | Model each kind of voter from a very large survey, then count those kinds in each seat | 2024: seat-total error 10 (YouGov) to 45 (Savanta); the average of the MRPs was about 53 seats misallocated [C from N]. 2019: YouGov worse than uniform swing from the poll average [N] | 13,000 to 100,000 respondents | No |
| Exit-poll method (Curtice and Firth) | BBC, ITV, Sky | Measure change at the same polling stations as last time, regress the change on seat characteristics, add up win chances instead of counting leaders | Largest-party error 0, 0, 15, 4, 3, 2 seats for 2005 to 2024 [N] | Interviews at about 130 polling stations on the day | No. Two parts are borrowable: modelling change, and summing win chances |
| Poll and MRP blends | The Economist 2024; &Elections; Fisher's combined forecast | Average several models, or pull a swing model towards published MRP seat estimates | Economist 2024: seat-total error 11.2, 555 seats right. Fisher's combined average: Con 131, Lab 422, LD 53, SNP 18, about 25 misallocated [C from R] | Other people's published seat tables | Yes, when others publish; between elections that means a few MRPs a year |
| Dynamic Bayesian poll models with a seat layer | Hanretty, Lauderdale and Vivyan 2015 and 2017; FiveThirtyEight 2015 | Track the polls as a drifting average, pull towards the last result, share out by seat using survey and constituency-poll data | 2015: Con 278, Lab 267, LD 27, SNP 53; about 55 misallocated. Uniform swing from the final polls: 63 [C from R-raw] | Polls, constituency polls, individual survey data | The poll-tracking half yes; the seat half no |
| Fundamentals ("political economy", PM approval, pendulum) | Lewis-Beck, Nadeau and Bélanger; Lebo and Norpoth; Whiteley et al.; Kenny and Lewis-Beck 2025 | Predict the national vote or seats months ahead from the economy, approval and time in office | 2015: Lebo and Norpoth had the Tory lead right (7.1 against 6.5) and still Con 287 against 331; Lewis-Beck et al. Con 286 [R-raw] | A handful of national series | Yes, but it gives two or three national numbers months ahead, not a seat map today |
| Local and by-election models | Prosser; Rallings, Thrasher and Borisyuk | Translate council election results into a general election vote | 2015: Prosser closest on Con seats (296) but tenth on Labour; RTB Con 276 [R-raw] | Council results | Yes, once a year, national figures only |
| Citizen forecasting | Murr; Murr, Stegmaier and Lewis-Beck | Ask people who they think will win their seat and aggregate | 2015: Con 292, Lab 262, SNP 40; second on Con, about 52 misallocated [C from R-raw]. 2019: Con 360, Lab 190 against 365 and 203 [R, search summary]. 2024 [NF] | A purpose-run survey with respondents' seats | No |
| Betting markets | Bookmakers' seat lines | The market's implied seat totals | 2024: Con 107, Lab 434, LD 61, SNP 18, Ref 5; about 28 misallocated [C from R]. 2019: behind this site's own figure [N] | Market prices | Only in a campaign; no seat lines exist mid-parliament |
| Machine learning on aggregate data | Collins 2025 (Australia) | Use a tree model to correct the uniform-swing pendulum with state, unemployment and vote history | "Up to 15 additional seats" right, three to six months out, five elections [R, abstract only] | Seat history, seat-level statistics | Yes in principle; ten UK elections is very little to train on (section 3) |

### The same election, like for like

**2015** (Fisher and Lewis-Beck's table of twelve academic teams, text extracted from the paper [R-raw]). Result: Con 331, Lab 232, LD 8, SNP 56. Net seats misallocated on those four parties [C]:

| Forecast | Kind | Con | Lab | LD | SNP | Misallocated |
|-|-|-|-|-|-|-|
| Fisher | Polls, swing back, uniform change with win chances | 285 | 262 | 25 | 53 | 48 |
| Murr | Citizen forecasting | 292 | 262 | 28 | 40 | 52 |
| Hanretty, Lauderdale, Vivyan | Bayesian polls and seat model | 278 | 267 | 27 | 53 | 55 |
| Ford, Jennings, Pickup, Wlezien | Poll tracking | 274 | 272 | 24 | 53 | 58 |
| This site (from `direction.md`) | Regional swing | 273 | 275 | 24 | 53 | 61 |
| Mellon and Fieldhouse | BES survey | 274 | 278 | 23 | 52 | 61 |
| Rallings, Thrasher, Borisyuk | Local by-elections | 276 | 280 | 22 | 48 | 62 |
| Final polls, uniform change | Baseline | 270 | 285 | 19 | 55 | 63 |

Every kind of model missed by 48 to 63. The paper's own conclusion: "inaccurate overall share forecasting was the main problem", and "making a call closer to election day did not really seem to improve accuracy". It also says ad hoc adjustments for the election's "apparent uniqueness" made things worse.

**2024** (seat-total error from the Apogee leaderboard [N]; family averages from Fisher's final combined forecast [R]). Result: Lab 411, Con 121, LD 72, SNP 9, Reform 5.

| Forecast | Kind | Misallocated (approx.) [C] |
|-|-|-|
| Average of all four families | Combination | 25 |
| Betting markets | Market | 28 |
| This site (from `direction.md`) | Regional swing | 36 |
| MRP average | MRP | 53 |
| Uniform swing on polls ("simple models") | Baseline | 88 |

The leaderboard's ordering by seat-total error: Britain Predicts 7.4, exit poll 9.9, YouGov 10.2, More in Common 10.4, electionmaps 11.1, Economist 11.2, JL Partners 13.0, Focaldata 14.9, FT 16.2, Ipsos 19.4, EC MRP 26.4, EC STM 29.6, Survation 34.6, Savanta 45.0 [N]. The spread inside the MRP family (10 to 45) is as wide as the spread between families.

**What the records say together.** (a) In ordinary elections (2017, 2019) a swing model on the polls was as good as anything. (b) When the polls are wrong (2015) every kind of model is wrong by about the same amount. (c) In a collapse (2024) plain uniform swing is clearly worst, and the winners used survey data per seat. (d) No family wins twice running: EC's regression was among the best on true shares and among the worst published; YouGov's MRP was best in 2017, behind uniform swing in 2019, near the top in 2024.

## 2. Which alternatives could be tested here

A fair test needs the model to run on ten elections from 1983, with nothing but the previous result and the regional votes. That rules out anything needing surveys, census tables matched to old boundaries, or markets. What is left:

- **Transition (transfer) rule**: the freed votes of falling parties go to rising parties seat by seat.
- **Multiplicative (log-ratio) swing**: every party in a region is scaled by one factor and the seat renormalised; the factors are solved so the regional shares come out right. This is the form most Bayesian seat models use underneath.
- **Learned regression**: the stand-in for the regression and machine-learning families. It predicts how far each party in each seat departs from flat swing, from things known beforehand: the seat's strength relative to the region (for fallers and risers separately), the size of the fall, whether the party holds the seat, and whether it is second or third where the holder's party is falling. Coefficients are fitted on nine elections and applied to the tenth.
- **Summed win chances** (the exit poll's way of counting) on top of each rule.
- **Simple averages** of the rules (the ensemble idea).

## 3. Test results [T]

All given the actual regional votes, Great Britain, same seats and regions as the repo's backtest. My rebuild matches the published figures election by election: flat 256, current rule 213.

### Net seats misallocated

| Model | 1987 | 1992 | 1997 | 2001 | 2005 | 2010 | 2015 | 2017 | 2019 | 2024 | All ten | 1997 and 2024 | Other eight |
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
| Flat regional | 7 | 22 | 40 | 17 | 16 | 13 | 16 | 4 | 11 | 110 | 256 | 150 | 106 |
| **Current rule** | 7 | 24 | 27 | 17 | 14 | 9 | 16 | 7 | 10 | 82 | **213** | 109 | 104 |
| Transfer | 13 | 29 | 17 | 16 | 9 | 9 | 15 | 12 | 9 | 76 | 205 | 93 | 112 |
| Multiplicative | 18 | 18 | 22 | 19 | 4 | 10 | 25 | 14 | 21 | 76 | 227 | 98 | 129 |
| Learned regression, all terms, left-out | 8 | 29 | 20 | 14 | 13 | 10 | 13 | 9 | 8 | 85 | 209 | 105 | 104 |
| Learned regression, strength and challenger terms, left-out | 8 | 27 | 16 | 15 | 13 | 10 | 16 | 7 | 9 | 65 | **186** | 81 | 105 |
| Same, fitted on all ten (not a fair test) | 10 | 26 | 16 | 14 | 12 | 10 | 15 | 7 | 9 | 50 | 169 | 66 | 103 |
| Average of current and transfer | 10 | 25 | 23 | 15 | 12 | 9 | 15 | 9 | 9 | 79 | 206 | 102 | 104 |

I tried six sets of terms. To avoid picking the winner after seeing the answer, `alt2.py` chooses the set using only the other nine elections each time: it picks "strength and challenger terms" all ten times and scores the same 186.

### Why 186 is not what it seems

- **The gain is the two landslides teaching each other.** Fitted on the eight ordinary elections only, the same regression scores 28 in 1997 and 87 in 2024, against the current rule's 27 and 82. Left-one-out, 1997 is predicted with 2024 in the training data and the reverse.
- **The challenger effect changes sign between elections.** Fitted one election at a time, the extra gain for the second-placed party per point the holder's party falls is 0.42 (1987), -0.06 (1992), 0.30 (1997), 0.07, 0.16, 0.17, 0.17, -0.03 (2017), -0.12 (2019), 0.24 (2024). It is positive in seven of ten and large in the two landslides.
- **In ordinary elections it adds nothing**: 105 against 104.
- **With polling error added it shrinks.** Giving the national level a random error of the size the engine assumes, the expected totals are flat 374, current 361, transfer 369, learned regression 351. That is 3%.
- **Individual seats called wrong** (all ten): flat 507, current 488, transfer 505, multiplicative 533, learned regression 473.
- **Even the best version leaves 2024 far out.** Given the true regional votes it has the Conservatives on 177 (current rule 193, flat 223, result 121) and Reform on 0 (result 5). Electoral Calculus's regression, given only the true national shares, had the Conservatives on 123 [N]. The missing information is which kinds of seat moved, which previous results cannot supply: the Brexit Party stood down in Conservative seats in 2019, so Reform's base there is zero.

### Counting seats as summed win chances

With a seat error of 4.9 points (the engine's value) and 400 draws, my approximation, not the engine:

| Model | Leader in each seat | Summed win chances |
|-|-|-|
| Flat regional | 256 | 230 |
| Current rule | 213 | 190 |
| Transfer | 205 | 184 |
| Learned regression, all terms | 209 | 189 |

Every rule improves by about 20 seats in total; for the current rule it is better in seven elections, worse in two (2001 and 2010) and level in one. This matches the issue's own finding for the old rule (256 to 236) and is the one element of the exit-poll method that can be borrowed for nothing. It is a choice about what the page leads with, which the owner has already discussed; I flag it only because the gain is the same size as the gain from any change of model tested here.

### What ten elections can and cannot show

They can show that a rule is clearly bad (multiplicative swing in ordinary years, 129 against 104) and that the differences between sensible rules are confined to 1997 and 2024. They cannot rank sensible rules: two landslides are two data points, and one election moves a total by 20 to 30 seats. They say nothing about a five-party contest, since nine of the ten pairs are from two or three-party politics.

## 4. Options, ranked

| # | Option | What it would improve | Evidence | Data | Size | Main risk |
|-|-|-|-|-|-|-|
| 1 | Keep the current model as the only model | Nothing new; avoids a worse one | Sections 1 and 3: no runnable alternative beats it outside the two landslides; in 2015 all kinds missed alike | None | None | Stays 80 seats out in a 2024-style collapse even with the right votes |
| 2 | Benchmark line from published MRPs and Electoral Calculus (seat totals only), shown in the console, not fed into the model | A sanity check that uses information the site cannot collect; shows when the model is an outlier | Combination was the best "method" of 2024 (about 25); the Economist's blend scored 11.2 on seat totals | Headline seat totals from each release: free, public facts. Constituency tables vary in terms and format; do not assume they can be republished | Small (hand-entered totals) to medium (scraping) | MRPs disagree by 50 or more seats a party and share the polls' errors; few are published between elections |
| 3 | Hand the challenger term to the "additions" discussion | Perhaps 15 to 25 seats in a collapse | 186 against 213 left-one-out, but only from the landslides; sign unstable | None | Small | Today it would move seats to whoever was second to Labour in 2024, mostly Reform and the Conservatives, while current surveys point to tactical voting against Reform [N]. It could point the wrong way |
| 4 | Borrow seat patterns from published MRPs (a regression of MRP seat estimates on census data, applied to the site's own regional swing) | The 2024 failure: which kinds of seat move | EC on true shares: 65 wrong against 142; 338Canada and &Elections work this way | MRP constituency tables (terms unclear), census by 2024 seat (free) | Large | Cannot be back-tested before 2024; inherits each pollster's flattening and house style; this overlaps with the MRP researcher's question |
| 5 | Replace with a transfer or multiplicative model | Landslides only | Transfer 205, but worst in ordinary years (112); multiplicative 227 | None | Medium | Worse in the kind of election that happens eight times in ten |
| 6 | Fundamentals, local-election, citizen or market models | A forecast for polling day, not a nowcast | 2015: no better than polls | Varies | Medium | A different product; no seat detail |

## 5. Sources

- Fisher and Lewis-Beck, "Forecasting the 2015 British general election: the 1992 debacle all over again?" (author manuscript; Table 1 and discussion extracted): https://ora.ox.ac.uk/objects/uuid:5379074d-2e4d-4629-aeff-69976cbba74b/files/rht24wk45c
- Fisher et al., final combined forecast 2024: https://electionsetc.com/2024/07/03/sixth-and-final-combined-forecast-for-the-2024-general-election/
- Fisher et al. on 2017 and 2019: https://electionsetc.com/2019/11/20/how-did-the-election-forecasts-do-in-2017/ and https://electionsetc.com/2024/05/29/how-did-the-election-forecasts-do-in-2019/ [N]
- Apogee leaderboard, 2024 models scored: https://inglesp.github.io/apogee/leaderboard [N]
- Electoral Calculus error pages: https://www.electoralcalculus.co.uk/trackrecord_24errors.html , https://www.electoralcalculus.co.uk/trackrecord_dec19errors.html , https://www.electoralcalculus.co.uk/trackrecord_10models.html ; Strong Transition Model: https://www.electoralcalculus.co.uk/blogs/strongmodel.html [N]
- Britain Predicts method: https://sotn.newstatesman.com/2024/05/britainpredicts [N]
- Exit poll explainer (Firth): https://warwick.ac.uk/fac/sci/statistics/staff/academic-research/firth/exit-poll-explainer [N]
- 338Canada method and record: https://338canada.com/about.htm , https://338canada.com/record-ca2025.htm , https://338canada.com/record.htm
- The Writ (Grenier) method: https://www.thewrit.ca/p/vote-and-seat-projection-methodology ; CBC Poll Tracker method: https://amp.cbc.ca/lite/story/1.4054947 (search summary only)
- YouGov MRP at the 2025 Canadian election (average seat error 4.9): https://yougov.com/en-us/articles/52105-how-yougovs-seat-projection-fared-at-2025-canadian-federal-election-polls-mrp
- Collins, "Predicting Australian federal electoral seats with machine learning", Int. J. Forecasting 41(4), 2025 (abstract): https://ideas.repec.org/a/eee/intfor/v41y2025i4p1620-1635.html
- Murr, Stegmaier and Lewis-Beck, citizen forecasting 2019: https://blogs.lse.ac.uk/politicsandpolicy/citizen-forecasting-2019-a-big-win-for-the-conservatives (search summary only)
- &Elections method: https://andelections.substack.com/p/and-elections-the-methodology [N]

## 6. What I could not verify

- **The Economist's and the FT's 2024 methods.** The Economist's page refused the fetch; the FT's was not found. Their scores are from the leaderboard; the descriptions ("polls plus blended MRPs", "seat model from vote shares") are second-hand.
- **Election Maps UK's method.** Its page returned only navigation. Its 2024 score (11.1, 569 seats right) is from the leaderboard.
- **338Canada's and CBC's seat totals against results**, and any like-for-like Canadian comparison of swing models with MRP. Only ridings-right percentages and YouGov's own average seat error were found. 338Canada's 87% is from real polls in one election and is not comparable with the "given the actual votes" figures here.
- **Kenny and Lewis-Beck 2025** (political economy model, 2024 forecast): the paper was blocked. **Murr's 2024 citizen forecast**: not found. **A published evaluation of all 2024 forecasts by Fisher's team**: not found.
- **New Zealand**: proportional representation makes seat projection a different problem; not pursued. **Australia**: only the abstract of one paper read.
- **The 2015 and 2024 "misallocated" figures in section 1 are my arithmetic** on the parties listed (four in 2015, five in 2024), so they are slightly lower than a full count and are approximate.
- **My test is a rebuild, not the engine.** It reproduces the central counts exactly (256 and 213, election by election) but the summed-win-chance figures use a single seat error, without the engine's swing-type draw.
- **The learned regression was not run from real campaign polls** (2017, 2019, 2024). The owner judges on results on the day, and the test given actual votes already fails to support it.
- **The terms in the regression were chosen by me knowing the history** (that 1997 and 2024 had heavy tactical voting). Leaving an election out does not remove that hindsight.
