# UK seat projection from polls + regional crossbreaks: evidence review

Compiled 26 December 2026. Web research only.

## How to read the evidence tags

- **[R]** read on a fetched page. Most pages were read through an automated page reader that returns extracts, so a number tagged [R] was reported from the page itself but not eyeballed by me in the raw HTML.
- **[R-raw]** I extracted the document text myself (PDF or HTML) and read the passage directly. Highest confidence.
- **[S]** search-result snippet only; the page itself was not opened or could not be opened.
- **[C]** my own arithmetic on [R]/[R-raw] numbers.
- **[M]** from memory, unverified.
- **[NF]** looked for, not found or not verifiable.

Context that surfaced in fetched pages and that post-dates common knowledge: by autumn 2026 the polls are a three-way contest (YouGov MRP, Sept 2026: Lab 24, Reform 22, Con 21, LD 12, Green 12), down from a clear Reform lead through 2025 and the first half of 2026 (Reform 27% in YouGov Sept 2025 and More in Common July 2026). YouGov's Sept 2026 article describes itself as the first MRP "since Andy Burnham became PM" [R] https://yougov.com/en-gb/articles/55618-yougov-mrp-shows-labour-would-be-the-largest-party-in-a-hung-parliament-were-an-election-held-tomorrow

---

## Q1. UNS vs regional swing vs proportional vs mixed models: accuracy given the ACTUAL vote shares

### The most direct evidence: Electoral Calculus error decompositions (model re-run on actual shares)

Electoral Calculus (Martin Baxter) re-runs its seat model on the actual national vote shares after each election, and since 2019 also runs plain UNS on the same shares.

| Election | UNS on actual shares: seats wrongly called | EC model on actual shares: seats wrongly called | UNS party-total errors (actual shares) | Source |
|-|-|-|-|-|
| 2024 | 142 (22%) | 65 (10%) (regression/MRP-type model) | Con 232 vs 121 (+111); Lab 339 vs 412 (−73); LD 40 vs 72 (−32); Reform 0 vs 5; SNP 15 vs 9 | [R] https://www.electoralcalculus.co.uk/trackrecord_24errors.html (17 Oct 2024) |
| 2019 | 48 (7.6%) | 34 (5.4%) (regression model) | Con 351 vs 365 (−14); Lab 210 vs 203 (+7); LD 17 vs 11 (+6); SNP 50 vs 48 | [R] https://www.electoralcalculus.co.uk/trackrecord_dec19errors.html |
| 2017 | not given | 50 (STM-era model with corrected parameters; residual seat-total error 8) | not given | [R] https://www.electoralcalculus.co.uk/trackrecord_17errors.html |
| 2015 | not given | 36 (STM; party totals Con 322 vs 331, Lab 240 vs 232, LD 10 vs 8, SNP 55 vs 56) | not given | [R] https://www.electoralcalculus.co.uk/trackrecord_15errors.html |
| 2010 | 76 (additive, one GB swing) | 54–70 depending on model/geography (table below) | sum of abs seat-total error 32 | [R] https://www.electoralcalculus.co.uk/trackrecord_10models.html |

So on EC's numbers UNS-with-true-shares miscalled about 1 seat in 13 in 2019 and more than 1 in 5 in 2024. EC's own 2024 conclusion: the headline miss (Lab 453 predicted vs 412) was polling error; with true shares its model gave Con 123, Lab 411, LD 67, Reform 8, SNP 15 [R] (same page).

### National vs REGIONAL swing, same model, actual shares (the only like-for-like test found)

EC's 2010 model comparison ran each swing rule at six geographic granularities using the actual vote shares for each area [R] https://www.electoralcalculus.co.uk/trackrecord_10models.html

Seats mis-predicted, 2010:

| Geography of the swing | Additive (UNS) | Transition (multiplicative) | Strong Transition 20% | ST 25% | ST 30% |
|-|-|-|-|-|-|
| GB (one swing) | 76 | 65 | 73 | 70 | 68 |
| Scotland separate | 65 | 65 | 63 | 62 | 60 |
| Areas (regions) | 57 | 64 | 57 | 54 | 55 |
| Area × urban/rural | 56 | 54 | 55 | 55 | 55 |

Sum of absolute seat-total errors, 2010: additive GB 32 → Scotland-separate 24 → regions 20; ST25 regions 19; best cell 11.

Reading: going from one GB swing to regional swings cut additive-swing seat miscalls from 76 to 57 (−25%) [C]. Once the swing is regional, the choice of additive vs strong-transition made little difference in 2010 (57 vs 54–57). EC's conclusions on that page: GB least accurate, regions most accurate; additive "performs worst overall, but only moderately"; STM "slightly better". Caveat: this is one election (a low-drama one for the big two) and uses TRUE regional shares, not crossbreak estimates.

Supporting snippet: FiveThirtyEight's 2010 retrospective said its non-uniform model did no better or worse than uniform swing, and that "a uniform swing approach with a regional adjustment, like the ones used by PoliticsHome, would have outperformed both models" [S] https://fivethirtyeight.com/features/uk-forecasting-retrospective (page now redirects; could not open).

### Uniform vs proportional, older elections

Mark Pack (8 Jan 2010) re-ran 1997/2001/2005 on actual shares [R] https://markpack.org.uk/7556/uniform-versus-proportional-swing-which-is-best

| Election | Party | Actual | UNS | Proportional |
|-|-|-|-|-|
| 2005 | Con / Lab / LD | 197 / 355 / 62 | 184 / 369 / 62 | 181 / 371 / 68 |
| 2001 | Con / Lab / LD | 166 / 412 / 52 | 181 / 402 / 47 | 177 / 401 / 51 |
| 1997 | Con / Lab / LD | 165 / 418 / 46 | 207 / 395 / 28 | 207 / 394 / 29 |

Neither rule consistently better; both missed 1997 by ~42 Con seats (tactical voting, see Q4).

### Long-run UNS record

Dylan Difford (quoted by Mark Pack, The Week in Polls, 22 Dec 2024) [R] https://theweekinpolls.substack.com/p/how-useful-is-uniform-national-swing : over the last 18 elections UNS on the true shares "incorrectly called 1 in 12 seats on average, rising to a high of 3 in 10 at the 2024 election"; it projected the winner's seat share to within 4 points in 16 of 18 and within 2 points in 10; in 2019 it put the Conservatives within five seats; it misses Labour's 2015 Scottish losses and would have shown fewer Tory losses in 1992 and 1997. (Difford's "3 in 10" for 2024 vs EC's "22%" differ, presumably on baseline/definition; not reconciled.)

### 2015

- Fisher & Lewis-Beck, "Forecasting the 2015 British general election: the 1992 debacle all over again?" (Electoral Studies 2016; author manuscript) [R-raw] https://ora.ox.ac.uk/objects/uuid:5379074d-2e4d-4629-aeff-69976cbba74b/files/rht24wk45c :
  - "while uniform change from the correct vote shares pointed to practically the right seat totals, it was the wrong model. There were 152 constituencies where the Liberal Democrats could not have lost 15.5 points implied by uniform change because they had not won as much as 15.5 points in 2010."
  - Even with the right shares "the Tories outperformed uniform change ... in key marginals ... worth about ten seats to the Tories and is related to first-term incumbency".
  - Final polls + uniform projection (Scotland done from Scottish polls): Con 270, Lab 285, LD 19, SNP 55 vs actual 331, 232, 8, 56: the error was the polls.
  - Constituency polls correctly showed the SNP would "beat uniform change by taking more from Labour in their former heartlands".
- EC 2015: with actual shares its STM gave Con 322 / Lab 240 / LD 10 / SNP 55 (36 seats wrong) [R] https://www.electoralcalculus.co.uk/trackrecord_15errors.html
- Fisher & Dibden: Scottish Labour 2015 (−18 points on average) was "broadly proportional" to prior strength [R] https://electionsetc.com/2024/06/26/breaking-the-swingometer-historical-precedents-for-proportional-change/

### 2017

- Fisher, Shorrocks & Kenny (20 Nov 2019): polls plus "simple uniform-change projections" were the best seat method over the final three weeks; YouGov's MRP was the best single forecast (Con 302) and the only one showing a lost majority; Ashcroft's MRP still had Con 357, so MRP was only as good as its data [R] https://electionsetc.com/2019/11/20/how-did-the-election-forecasts-do-in-2017/
- EC 2017 decomposition of its 108-seat total error: polls 50, its EU-referendum adjustment 18 (it made things worse), missing tactical voting 18, poll-bias correction 14, residual model 8 [R] https://www.electoralcalculus.co.uk/trackrecord_17errors.html

### 2019

- Fisher, Kenny & Shorrocks (29 May 2024): "Simple models (uniform change based on GB vote-intention polls) performed best on average across the campaign"; "uniform change projections are not a bad guide to seat outcomes" if the GB share is known. UNS from poll average: Con 345 / Lab 224 / LD 18 / SNP 41; YouGov MRP 339 / 231 / 15 / 41; EC 348 / 227 / 13 / 41; actual 365 / 203 / 11 / 48 [R] https://electionsetc.com/2024/05/29/how-did-the-election-forecasts-do-in-2019/
- That table lists **"Principal Fish — Uniform change — Con 354, Lab 214, LD 18, SNP 41"**, i.e. this site's own 2019 projection, which was closer on Con and Lab than the UNS-from-poll-average, YouGov MRP, Electoral Calculus and the betting markets [R] (same page).

### 2024

- Pre-election: uniform-change projections gave Con ~190; the average MRP gave under 100 (Fisher & Dibden, 26 Jun 2024) [R] https://electionsetc.com/2024/06/26/breaking-the-swingometer-historical-precedents-for-proportional-change/ . Final combined forecast table (3 Jul 2024): "simple models" (poll average + uniform swing) Con 206 / Lab 369 / LD 36; MRP average Con 85 / Lab 460 / LD 58; actual 121 / 412 / 72 [R] https://electionsetc.com/2024/07/03/sixth-and-final-combined-forecast-for-the-2024-general-election/ . So with polls that overstated Labour's lead by ~7 points, UNS was 85 too high on Con and MRPs 36 too low; the truth lay between, nearer the MRPs [C].
- Curtice (Journal of Liberal History 124, Autumn 2024) Table 1, mean change in share 2019–24 [R-raw] https://liberalhistory.org.uk/wp-content/uploads/2024/09/124-Curtice-The-2024-election-1.pdf :

| | Con/Lab seats | Con/LD seats | All Con-held | All opposition-held |
|-|-|-|-|-|
| Conservative | −26.2 | −23.6 | −25.3 | −13.9 |
| Labour | +6.1 | +0.1 | +4.8 | −2.1 |
| Lib Dem | −1.6 | +9.1 | +1.0 | −0.8 |
| Reform | +17.6 | +12.9 | +16.5 | +8.5 |
| Green | +3.0 | +1.8 | +2.8 | +6.7 |

  National Con change was −20.4. Where the 2019 Con lead exceeded 25 points the Con vote fell "on average by nearly 28 points". The Lib Dems gained 29 seats where the Con fall exceeded the 2019 majority "rather more than the twenty-three we would have anticipated from the national movement alone".
- "The British General Election of 2024" (Ford, Bale, Jennings, Surridge), as reported by Peter Kellner, Prospect, 13 Jan 2026 [R] https://www.prospectmagazine.co.uk/culture/72090/peter-kellner-review-the-british-general-election-of-2024 : had uniform swing held (applied in England, Scotland and Wales), the Tories "would have won twice as many seats as they did (249 rather than 121)" and Labour would have won 90 fewer and been four short of a majority; "the departure from uniform swing cost the Tories 65 seats beyond those they would have lost on uniform swing, while tactical voting cost them a further 45". Kellner calls these estimates; 249 − 65 − 45 = 139, not 121, and the page does not reconcile it [C].
- Hanretty's Survation MRP post-mortem (5 Jul 2024, hosted by the BPC) [R-raw] https://www.britishpollingcouncil.org/wordpress/wp-content/uploads/2025/04/ge24-survation-mrp-postmortem.pdf : constituency vote-share RMSE **given known national shares**: MRP 5.08 vs UNS 7.07 overall (Con 4.31 vs 7.92; Lab 6.30 vs 9.59; LD 5.37 vs 6.38; Reform 4.41 vs 5.94; but UNS better for Green 4.18 vs 4.89, Plaid 3.44 vs 6.21, SNP 3.59 vs 3.93). His UNS used separate swings for Scotland, England and Wales. UNS seat tallies from the (wrong) forecast shares: Con 195, Lab 379, LD 36.
- Hanretty's post-election note on his 3 Jul 2024 post: Labour's large seat haul on a modest share suggests "swing was proportional rather than uniform"; pre-election he argued UNS "sets a plausible lower bound on the Labour seat tally" (370 on Curtice's UNS calculation) [R] https://chrishanretty.co.uk/posts/why_wait_for_survation/index.html
- Models actually published in 2024 (see Q3 for the full table): the best seat-total score went to a non-MRP model, the New Statesman's Britain Predicts (a modified Strong Transition Model), ahead of the exit poll and YouGov's MRP [R] https://inglesp.github.io/apogee/leaderboard

### What "mixed" models are

- **Strong Transition Model** (Baxter, Oct 2007): split each party's vote in a seat into "weak" (the first 20% of the vote; later 25%) and "strong" (the excess). When a party falls nationally the weak voters defect first and proportionally; strong voters stay. Result is piecewise-linear in prior share, never negative, and protects incumbents. Example: LD 22.7% → 12.4% nationally; a seat at 45% goes to 33.3% under STM, 24.6% under pure multiplicative [R], and 34.7% under additive [C] https://www.electoralcalculus.co.uk/blogs/strongmodel.html . Fisher & Lewis-Beck class STM with UNS as a "similar alternative" that got the 2015 Lib Dem pattern wrong [R-raw] (ORA link above).
- **Britain Predicts** (New Statesman, Ben Walker et al.): STM engine with per-party, per-seat strong/weak thresholds derived from BES switching rates (29–35% of voters switched since the last election) and each seat's historic volatility at parliamentary and council level; Scotland and Wales modelled separately; tactical voting included; Reform not linked to the 2019 Brexit Party vote [R] https://sotn.newstatesman.com/2024/05/britainpredicts
- **Exit poll** (Curtice & Firth 2008 method): models CHANGE in share at re-sampled polling stations, then regresses the change on constituency characteristics (previous result, geography, census) to predict seat-level change, and sums win probabilities instead of counting leaders. "Even uniform swing is a model" [R] https://warwick.ac.uk/fac/sci/statistics/staff/academic-research/firth/exit-poll-explainer . Largest-party seat error: 0 (2005), 0 (2010), 15 (2015), 4 (2017), 3 (2019), 2 (2024) [R] (same page).
- **YouGov "unwinding"**: an algorithm that refits MRP constituency shares to the historical spread of each party's vote, controlling how proportional the swing is; YouGov expected 2024 swing to "approach 1:1 proportionality but stop short" [R] https://yougov.com/en-gb/articles/49968-how-yougovs-seat-and-vote-projections-fared-at-the-2024-uk-general-election and https://yougov.com/en-gb/articles/49950-final-yougov-mrp-shows-labour-on-course-for-historic-election-victory

### When is swing proportional rather than uniform? (Fisher & Dibden, 26 Jun 2024) [R]

https://electionsetc.com/2024/06/26/breaking-the-swingometer-historical-precedents-for-proportional-change/

| Case | Size of fall | Pattern |
|-|-|-|
| Con 1997 | −11 | mostly uniform; lost 171 seats, 43 beyond uniform projection, largely tactical switching |
| Lab 1983 | −9 | fairly uniform |
| Scottish Labour 2015 | −18 | broadly proportional |
| Con 1945 | −15 | variable, somewhat proportional |
| Con 1929 | | broadly proportional; safest seats fell more than proportional |
| Con 1906 | | more than proportional in most seats |
| Canada PCs 1993 | −27 (43 → 16) | worse than proportional in strongest seats |
| Lib Dems 2015 | 23.6 → 8.1 | close to uniform overall because incumbents held up: MPs defending fell 14.9 vs 24.6 where not defending and 25.7 expected under proportional change |

Their rule of thumb: losses are proportional when the collapse is overwhelming or widespread; uniform when moderate; incumbency and tactical voting protect strongholds.

**[NF]** A published, like-for-like table of UNS vs regional swing vs proportional vs STM for every election 1997–2024 does not appear to exist. EC's 2010 page is the only multi-model, multi-geography test found. PS: Political Science & Politics has no 2024 UK forecasting symposium that I could find (its 2024 symposium is US) [S].

---

## Q2. Are regional crossbreaks reliable inputs?

- **Size and weighting.** Regional and demographic breakdowns "come from the crosstabs of national polls, not from dedicated demographic samples, so each group is small — usually 100 to 250 people"; at 200 respondents the margin on a 30% share is about ±6 points, vs ±2 on 1,800 (PollCheck, 2026) [R] https://www.pollcheck.co.uk/path-to-no10.html . Scottish subsamples are "usually 100 or fewer" respondents, margin roughly ±10 points vs ±3 for a full Scottish poll, and they "are not weighted to match Scotland's population" nor recruited to mirror it, "so their variance may exceed what the margin of error suggests" (Mark McGeoghegan, Centre on Constitutional Change, 2 Jul 2024) [R] https://centreonconstitutionalchange.ac.uk/node/1908
- **Published warnings.** Mark Pack summarising Anthony Wells (28 Jul 2013): "picking out one sub-group from within a national voting intention poll often produces ludicrous results" [R] https://markpack.org.uk/44549/conservatives-overtake-snp-in-scottish-poll-aka-listen-to-anthony-wells . Ballot Box Scotland: don't "hook entire theories on one subsample from one poll"; it "very rarely, if ever" uses subsamples [S] https://ballotbox.scot/understanding-scotland-messy-maths/ . Rob Johns (Scottish Election Study, 7 May 2021): a single poll has too few voters per region; pooling the eight most recent polls gives each Scottish region roughly a full poll's sample (about ±3 points) [R] https://scottishelections.ac.uk/?p=433
- **Does aggregation rescue them? Largely yes for the big parties in Scotland, on the evidence found.**
  - Final week of the 2024 campaign: aggregated Scottish subsamples vs Scotland-only polls: SNP 30.6 vs 30.6; Labour 35.2 vs 36.0; largest gap 1.9 points (Reform). Conclusion: unreliable poll-by-poll, "in aggregate ... useful" [R] https://centreonconstitutionalchange.ac.uk/node/1908 . The actual Scottish result was SNP 30%, Labour 35% [S] https://www.abdn.ac.uk/socsci/blog/uk-general-election-2024-when-voters-fell-out-of-love-with-the-snp/
  - A hobbyist series (Neil Lovatt, 17 Apr 2026): YouGov weekly Scottish subsamples, 6-week rolling mean, vs 125 full Scottish polls Mar 2020–Jul 2024: correlation 93.5% for SNP and Labour with MAE "about 2–3" points; Conservatives 78.4%; Greens only 43% [R] https://rwbblog.blogspot.com/2026/04/sub-poll-series-proof-in-pudding.html . Unreviewed, single pollster, compared against other polls and not against results.
- **What aggregation cannot fix.**
  - Sampling arithmetic [C]: at n = 150 and p = 0.27 the standard error is 3.6 points; pooling 20 such crossbreaks takes it to about 0.8. Pooled noise is small. Bias is not: crossbreaks are weighted to national, not regional, targets, so any regional skew in a panel persists across every poll from that house.
  - Polling error is regionally patterned. The 2015 inquiry found the polls "particularly underestimated the Conservative lead in regions where the Conservative vote share was higher than the national average; the East, East Midlands, South West and South East" (Sturgis et al., JRSS-A 2018) [R-raw] https://discovery.ucl.ac.uk/10066361/1/Lauderdale_An%20assessment%20of%20the%20causes%20of%20the%20errors%20in%20the%202015%20UK%20general%20election%20opinion%20polls_VoR.pdf . Regional swings estimated from the same polls inherit that.
  - Small parties: the Lovatt Green correlation (43%) shows the crossbreak signal is weak for parties under ~10%.
- **Dedicated regional polls** exist only for Scotland, Wales and London (&Elections methodology, 19 Jul 2025) [R] https://andelections.substack.com/p/and-elections-the-methodology . That model uses real regional polls there and a uniform swing, reconciled to the national figure, elsewhere; it does not use crossbreaks.
- **YouGov's weekly voting intention is now itself an MRP** on about 2,000 panel respondents (Anthony Wells, 10 Mar 2026) [R] https://yougov.com/en-gb/articles/54278-how-yougov-conducts-voting-intention-polling . Whether its published regional breaks are MRP estimates or raw cells was not stated on the page [NF].
- Hanretty notes in the Survation post-mortem that his UNS comparison "would not change if we were to take subsamples from the most recent national Survation polling" in place of model-derived nation shares (England/Scotland/Wales level only) [R-raw] (BPC PDF above).

**[NF]** No BPC rule or statement specifically about regional crossbreaks. No academic study scoring aggregated English-region crossbreaks against actual regional results at 2015–2024. No direct Anthony Wells / UK Polling Report text (site defunct; only Pack's paraphrase). No pollster table footnote text retrieved.

---

## Q3. MRP seat models

### 2024: every published model against the result

Actual: Lab 412 (411 excl. Speaker), Con 121, LD 72, SNP 9, Reform 5, Plaid 4, Green 4.

Final MRPs listed by the BPC (8 Jul 2024) [R-raw] https://www.britishpollingcouncil.org/?p=1214

| MRP | Con | Lab | LD | SNP | Reform | Sample |
|-|-|-|-|-|-|-|
| YouGov | 102 | 431 | 72 | 18 | 3 | 42,758 |
| More in Common | 126 | 430 | 52 | 16 | 2 | 13,556 |
| JL Partners (SRP) | 111 | 442 | 58 | 15 | 1 | 16,334 |
| Survation | 68 | 470 | 59 | 14 | 15 | 34,558 |
| Focaldata/Prolific | 108 | 444 | 57 | 15 | 2 | 36,726 |
| Stonehaven | 115 | 420 | 67 | 22 | 2 | 14,400 |
| Electoral Calculus/Find Out Now | 78 | 453 | 67 | 19 | 7 | 19,393 |
| **Average** | **101** | **441** | **62** | **17** | **5** | |
| **Result** | **121** | **412** | **72** | **9** | **5** | |
| Difference | −20 | +29 | −10 | +8 | 0 | |

Other finals: Ipsos Lab 453 / Con 115 / LD 38; Savanta Lab 516 / Con 53; We Think/Economist Lab 465 / Con 76 [R] https://electionsetc.com/2024/07/03/sixth-and-final-combined-forecast-for-the-2024-general-election/

Independent scoring (Peter Inglesby's Apogee leaderboard) [R] https://inglesp.github.io/apogee/leaderboard :

| Model | Type | Seat-total RMSE | Seats called correctly | Constituency share RMSE |
|-|-|-|-|-|
| Britain Predicts (New Statesman) | modified STM | 7.4 | 551 (87.3%) | 5.0 |
| Exit poll | | 9.9 | 552 (87.5%) | |
| YouGov | MRP | 10.2 | 573 (90.8%) | 3.2 |
| More in Common | MRP | 10.4 | 548 (86.8%) | 4.5 |
| electionmaps | nowcast | 11.1 | 569 (90.2%) | 4.1 |
| The Economist | polls + blended MRPs | 11.2 | 555 (88.0%) | 4.0 |
| JL Partners | SRP | 13.0 | 540 (85.6%) | 4.5 |
| Focaldata | MRP | 14.9 | 551 (87.3%) | 4.5 |
| FT | seat model from vote shares | 16.2 | 538 (85.3%) | 4.9 |
| Ipsos | MRP | 19.4 | 538 (85.3%) | 5.1 |
| Electoral Calculus MRP | MRP | 26.4 | 508 (80.5%) | 5.3 |
| WeThink | MRP | 26.9 | 497 (78.8%) | 5.3 |
| Electoral Calculus STM | STM | 29.6 | 538 (85.3%) | 4.5 |
| Survation | MRP | 34.6 | 531 (84.2%) | 4.8 |
| Savanta | MRP | 45.0 | 497 (78.8%) | 5.8 |

Martin Rosenbaum's count of wrong-winner seats (6 Jul 2024): YouGov 53, Election Maps 62, Economist 76, Britain Predicts 80, Focaldata 80, More in Common 83, JL Partners 91, FT 93, EC 93, Ipsos 93, Survation 100, We Think 134, Savanta 134; 12 seats were wrong in all 13 models [R] https://rosenbaum.org.uk/?p=635

Points:
- No UNS baseline is on the leaderboard. EC's figure for UNS on the TRUE shares is 142 seats wrong (Q1), which would rank with the two worst published models (Savanta and We Think, 134 wrong on Rosenbaum's count) even though those had the handicap of wrong national shares. Fisher's "simple models" (UNS on the final polls) had Con 206, an error of +85, larger in absolute size than every MRP's Con error (worst MRP: Savanta −68) [C].
- MRP spread was huge: Lab 420–516, Con 53–126, with similar inputs. Fisher et al.: "The variance between them continues to be remarkable" [R].
- "Not one MRP over-estimated the Lib Dem seat number"; Ipsos had LD 38 vs 72 (Mark Pack, 4 Aug 2024) [R] https://theweekinpolls.substack.com/p/how-did-the-mrps-cope-with-the-liberal . That is the tactical-vote and attenuation problem (Q4).
- YouGov: 92% of seats right, mean share error 1.4 points, "marginally better than the exit poll" on seats [R] https://yougov.com/en-gb/articles/51186-a-summary-of-yougovs-review-into-our-2024-general-election-performance . Focaldata: 87.3% right, one seat fewer than the exit poll; diagnosed "attenuation bias" (constituency distributions too flat) and built a "regradienting" correction [R] https://www.focaldata.com/blog/review-into-our-performance-at-the-2024-uk-general-election . Survation/Hanretty: attenuation visible ("over-estimating a party's strength where it is weak and under-estimating it where it is strong"), no unwinding used; with true national shares the same model gives Lab 406 (366–448), Con 112 (72–154), LD 66, Reform 17 (6–33) [R-raw] (BPC PDF).

### 2019

YouGov final MRP (10 Dec 2019; 105,612 interviews): Con 339 (311–367), Lab 231, SNP 41, LD 15; actual 365 / 203 / 48 / 11 [R] https://yougov.com/en-gb/articles/26828-final-2019-general-election-mrp-model-small- . Errors: Con −26, Lab +28, worse than UNS from the poll average (Con −20, Lab +21); its "main error was underestimating the Conservative lead (9 points instead of 12)", and it "slightly misjudged the direction of the Conservative and Labour performance relative to uniform change" [R] https://electionsetc.com/2024/05/29/how-did-the-election-forecasts-do-in-2019/ . Datapraxis MRP: Con 344, Lab 221 [R] (same).

### 2017

YouGov MRP: Con 302 (269–334), Lab 269 (238–302) vs 318 / 262 [S] https://yougov.com/en-gb/articles/18355-how-yougovs-election-model-compares-final-result (the Elections Etc table as returned to me shows "302 / 296" for YouGov, which looks like a transcription slip; treat Lab 269 as the figure). Seats right: YouGov 93%, Ashcroft's model 88%, Hanretty 86%; in 85 Con–Lab marginals YouGov got 68 right, Ashcroft 53, Hanretty 42; all three missed Labour's six Scottish gains and overestimated the SNP by 12–16 seats (Johnston et al., LSE blog, 30 May 2018) [R] https://blogs.lse.ac.uk/politicsandpolicy/constituency-level-estimates/

### 2026 devolved and local elections

- Senedd (7 May 2026): result Plaid 43, Reform 34, Labour 9. YouGov's final MRP "exactly predicted" Plaid, Reform, Green, LD and other seats; share error 1.3 points (YouGov, 11 May 2026) [R] https://yougov.com/en-gb/articles/54735-yougovs-was-the-most-accurate-seat-projection-of-the-2026-welsh-senedd-election . More in Common's MRP had Plaid and Reform tied on 34 [S].
- Holyrood (7 May 2026): SNP 58. Pre-election MRPs put the SNP on 60–67; proportional-swing models 59–62; the one UNS model 62 (McGeoghegan, Glasgow, 6 May 2026) [R] https://www.gla.ac.uk/research/az/publicpolicy/news/headline_1264794_en.html . YouGov got 63 of 73 constituencies right, overestimating SNP by 4 (12 May 2026) [R] https://yougov.com/en-gb/articles/54738-how-yougov-accurately-called-the-2026-scottish-parliament-election . Eoghan Kelly ("MRPs: a false dawn", May 2026): YouGov's final MRP was "roughly as accurate as swing-based seat projections"; every other MRP was no better than the least accurate projection site; the swing-based Ballot Box Scotland "topped every accuracy measure"; several MRPs projected Green constituency votes in the 67 seats with no Green candidate, and JL Partners misapplied D'Hondt [R] https://www.electionanalysis.uk/?p=4176
- English locals (7 May 2026): council-level MRP share error YouGov 3.0, More in Common 3.5, JL Partners 4.5 points; YouGov named a "slope problem" for the Lib Dems in London (29 May 2026) [R] https://yougov.com/en-gb/articles/54868-how-yougov-accurately-called-the-2026-local-elections . No swing-model comparison there.
- A full MRP-vs-projection table for 2026 exists at https://www.devolvedelections.co.uk/accuracy but loads dynamically and could not be read [NF].

### Data needs; can a hobbyist run one?

MRP needs individual-level responses with demographics and constituency, plus a census post-stratification frame. 2024 samples ran 13,556–42,758 (table above); YouGov 2019 used 105,612; Hanretty: "MRP requires large samples" (>20,000) and the full model "takes hours to run" [R-raw]. Electoral Calculus says about 5,000 respondents suffice for its regression variant [R] https://www.electoralcalculus.co.uk/blogs/ec_pred_regress_20191130.html and published an MRP on 5,549 in Sept 2026 [R] https://www.electoralcalculus.co.uk/blogs/ec_vipoll_20260924.html . Without raw respondent data it cannot be done.

### Using PUBLISHED MRP outputs instead

Precedents found:
- The Economist's 2024 "blended" model pooled all published MRPs with its own polls-based swing model [R] https://thenightly.com.au/politics/the-economists-final-prediction-points-to-a-tory-wipeout-in-britain-c-15159752
- Fisher's combined forecast averages MRPs as one of four method families [R] (Elections Etc, 3 Jul 2024).
- &Elections (2025): a "foundational" seat map blending a linear swing model with an accuracy-, sample- and recency-weighted aggregation of pollsters' MRP constituency estimates; current regional voting intention is then mapped onto it [R] https://andelections.substack.com/p/and-elections-the-methodology
- Calibrating the swing "slope" from MRP output: Hanretty's metric is the change in predicted share per point of previous share: 1.0 = uniform, below 1 = proportional. In BES data the Lib Dem slope was about 0.33 in Feb 2014 and rose towards (not quite to) 1.0 by the 2017 campaign: mid-term MRPs look proportional and firm up towards uniform as the election nears [R] https://chrishanretty.co.uk/posts/changing_consty_fx/index.html (13 Apr 2024). So a slope fitted to a mid-parliament MRP will overstate proportionality at an eventual election; it is right for a "today" nowcast.
- Caveats when borrowing MRP output: attenuation (too-flat distributions) unless the pollster unwinds; pollsters disagree widely (Q5); MRPs carry the same national polling error as everything else.

---

## Q4. Structural effects a swing model misses, and corrections used

- **Tactical voting.**
  - 2024: Lab +6.1 and LD −1.6 in Con/Lab seats; Lab +0.1 and LD +9.1 in Con/LD seats (Curtice Table 1, Q1) [R-raw]. Among the 48 seats where the LDs started within 30 points of the Conservatives, Labour out-gained the LDs in only five [R-raw]. BGE2024 estimate: tactical voting cost the Conservatives about 45 seats and the SNP about 7 (via Kellner) [R].
  - 1997: Conservatives lost 43 seats beyond the uniform projection, "largely from tactical switching" (Fisher & Dibden) [R].
  - 2017: EC attributes 18 of its 108 seat-error points to missing tactical voting [R].
  - Miori & Green (Political Quarterly 96(1), Jan 2025): Labour doubled its seats on +1.6 points through Lab/LD tactical voting, Reform lowering the winning threshold, and Scotland [R] https://ora.ox.ac.uk/objects/uuid:6b5d1266-9475-4de3-b3fa-de5c0ab1f1e0
  - Now (anti-Reform and anti-Labour): YouGov Sept 2026: in a Lab-vs-Reform seat 63% of Greens and 68% of Lib Dems back Labour; 37% of Conservatives back Reform and 18% Labour; in Con-vs-Reform 43% of Labour voters back the Conservative [R] https://yougov.com/en-gb/articles/55613-what-is-the-tactical-voting-landscape-in-september-2026 . Electoral Calculus/Find Out Now (n = 10,684, Sept–Oct 2026): Labour supporters voting Conservative to stop Reform 50% (38% in 2025); seat effect of tactical voting Con +23, Lab +11, Reform −19, SNP −16 [R] https://www.electoralcalculus.co.uk/blogs/pseph_tactical_2026.html . EC's rule: apply tactical transfers fully if the 2nd–3rd gap is ≥10 points, not at all under 5, partially between [R]. Earlier EC estimates of Reform's tactical loss: −43 (Sept 2026 MRP: 127 → 84) [R]; −39 (July 2026), −63 (Jan 2026), over −75 (Oct 2025) [S]; EC/PLMR Oct 2025: Reform 445 without vs 367 with (−78) [R] https://fullfact.org/politics/reform-mrp-poll-results/ . Kellner applying YouGov's tactical figures to YouGov's autumn 2025 MRP: Reform −102 seats (19 Nov 2025) [R] https://kellnerp.substack.com/p/one-hundred-ways-to-thwart-reform . More in Common Jan 2026: about −70 [S]. Hope not hate found "very little evidence of tactical coordination" at the May 2026 locals [S]. So the modelled effect is 20–100 seats and is assumption-driven.
- **Incumbency / first-term bonus.** 2015: Conservative first-term incumbents worth "about ten seats" beyond uniform change (Fisher & Lewis-Beck) [R-raw]. Lib Dem MPs defending in 2015 fell 14.9 points vs 24.6 elsewhere, a 10.8-point gap vs proportional expectation (Fisher & Dibden) [R]. STM builds this in mechanically (strong voters stay) [R].
- **Party-specific geography.** Hanretty: Lib Dem support is concentrated "for idiosyncratic local reasons", so it suffers most in models that spread support across seats [R]. 2024: every MRP under-called the Lib Dems [R]. Independents: EC's 65 residual 2024 misses include 4 heavily Muslim seats won by independents and 2 heavily Hindu seats that went Conservative; Survation's worst seats (Blackburn, Dewsbury & Batley, Leicester South, Bethnal Green) "involve a strong independent candidate" [R], [R-raw]. Scotland: SNP over-predicted by every MRP in 2024 (average 17 vs 9) [R-raw] and by all three 2017 modellers by 12–16 [R].
- **Brexit realignment.** EC's 2017 EU-referendum adjustment added 18 points of seat error [R]; its 2019 residual misses include 7 pro-Leave and 4 pro-Remain seats [R]. In 2024 Reform's rise (+16.5 in Con-held vs +8.5 elsewhere) and the Con fall tracked Leave/Con strength (Curtice) [R-raw].
- **Turnout.** YouGov's 2024 review: samples had too many voters; demographic turnout modelling beat self-reported likelihood [R]. Hanretty: turnout thresholds had "negligible" effect on his MRP shares [R-raw].
- **Simple corrections and how much they helped.**
  - Regional (vs national) swing: −25% seat miscalls in 2010 with true shares (EC) [C].
  - STM instead of additive: small gain in 2010 (EC); Britain Predicts' STM variant topped the 2024 seat-total table [R].
  - Fisher's votes-on-polls regression (reversion to the previous result and to government recovery) for forecasting the vote; seats then by uniform change with Curtice–Firth win probabilities [R-raw] (Q6).
  - Ad hoc adjustments can hurt: EC 2017 (above); Fisher & Lewis-Beck say 2015 "speaks ... badly for ad hoc adjustments (made by several teams) to cope with the apparent uniqueness of the current election" [R-raw].

**[NF]** No BES-published seat estimate of 2024 tactical voting was retrieved. No published before/after accuracy test of a tactical-voting correction on a swing model.

---

## Q5. A party surging from a low base

- **What additive swing does wrong.**
  - Negative shares for the party that falls. 2024: with a 20-point Con drop "almost 90 seats would go negative", about 350,000 votes or one point of national share to reallocate (Hanretty) [R]; 102 seats (16%) had a notional 2019 Con share below the 24-point poll drop (Fisher & Dibden) [R]. 2015: 152 seats where the LDs could not lose 15.5 points [R-raw]. EC: UNS implied a negative Lib Dem vote in over 150 seats in its 2007 example [S].
  - Flat geography for the party that rises. Additive swing adds the same points everywhere, but Reform's 2024 rise was +16.5 in Con-held seats and +8.5 in opposition-held seats (Curtice) [R-raw]; UKIP 2015 needed EC's "shaped" STM because spreading gains evenly overstated UKIP in Scotland/Wales/ex-Lib Dem areas and understated it in Essex and Lincolnshire [R] https://www.electoralcalculus.co.uk/blogs/Analysis_shapedstm.html ; the SNP in 2015 beat uniform change "by taking more from Labour in their former heartlands" [R-raw].
  - On the 2024 true shares UNS gave Reform 0 seats (actual 5) and the regression model 8 [R] (EC).
- **Rules used.**
  - Multiplicative / transition: the falling party loses proportionally in each seat, and gainers receive fixed shares of the released votes (EC Transition and STM) [R].
  - Shaped STM: seat-level demographic shaping of a rising party's gains [R].
  - Demographic regression / MRP: Reform gains concentrate in non-graduate, Leave-voting seats, Green gains in young, urban, graduate seats (PollCheck calculator; method not specified numerically) [R] https://www.pollcheck.co.uk/seat-calculator.html
  - Not linking a new party to a predecessor: Britain Predicts chose "not to link the Reform Party to the Brexit Party vote of 2019" and redistributed 2019 Brexit Party votes [R]; Hanretty blames Reform attenuation on "the absence of any past track record unaffected by stand-down arrangements" [R-raw].
- **Reform's vote is evenly spread, so seats are very non-linear in share.** Nationalisation score (1 − Gini) Reform 0.71 vs Lib Dems 0.48; on uniform swing the seat curve is steepest around 26% (Matthew Price, Polling Station, 7 Mar 2025) [R] https://pollingstation.substack.com/p/how-many-seats-could-reform-win . In June 2024 a uniform 12-point swing to Reform gave 3 seats and Reform never exceeded 30% in any seat of the MRP (Telegraph via Yahoo, 14 Jun 2024) [R] https://uk.news.yahoo.com/why-reform-struggle-win-seats-174247605.html
- **Sensitivity in the published MRPs.** YouGov Sept 2025: Reform 27% → 311 seats (271–342), Lab 21% → 144 (118–185), Con 17% → 45; 82 Reform seats won by under 5 points; average winning share 34%; lowest 22% [R] https://yougov.com/en-gb/articles/53059-yougov-mrp-shows-a-reform-uk-government-a-near-certainty-if-an-election-were-held-tomorrow . YouGov Sept 2026: Reform 22% → 123 (86–166), Lab 24% → 241 (197–274), Con 21% → 130 (105–150), LD 12% → 71, SNP 40, Plaid 15, Green 9; 234 seats (37%) decided by 5 points or less; 67% of Reform's seats that close [R] https://yougov.com/en-gb/articles/55618-yougov-mrp-shows-labour-would-be-the-largest-party-in-a-hung-parliament-were-an-election-held-tomorrow . Five points of Reform share moved 188 seats, about 38 seats per point [C].
- **MRP vs a published calculator at the same shares.** I entered three MRPs' national shares into Electoral Calculus's public user-defined predictor (2024 boundaries; a regression-based distributional model, not UNS; the page does not state its method) [R] https://www.electoralcalculus.co.uk/fcgi-bin/usercode.py (query strings carried only the vote shares):

| Shares (Con/Lab/LD/Ref/Grn) | Source MRP seats (Con/Lab/LD/Ref/Grn/SNP/PC) | EC calculator seats |
|-|-|-|
| 17/21/15/27/11 (YouGov, Sept 2025) | 45 / 144 / 78 / 311 / 7 / 37 / 6 | 35 / 154 / 73 / 308 / 12 / 45 / 4 |
| 21/24/12/22/12 (YouGov, Sept 2026) | 130 / 241 / 71 / 123 / 9 / 40 / 15 | 119 / 258 / 68 / 126 / 12 / 44 / 4 |
| 21/21/12/27/10 (More in Common, July 2026) | 96 / 110 / 66 / 293 / 10 / 37 / 9 | 81 / 155 / 62 / 278 / 8 / 44 / 3 |

  YouGov and the EC calculator agree within 3 seats on Reform and within 17 on every party; More in Common is 45 seats lower on Labour than EC for near-identical shares [C]. Between MRPs published in autumn 2025 Reform ranged from 311 (YouGov) to 367–445 (EC/PLMR) [R]; More in Common had Reform 381 in Jan 2026, 324 in April, 293 in July [S]/[R] https://www.moreincommon.org.uk/?p=6378 .
- An open-source projection tool reports Reform's swing varying most across regions (τ = 0.80 vs Con 0.33, LD 0.40, Green 0.39) [S] https://hibasameen.github.io/election-projections/ (the figure was in the search snippet; the fetched page did not show it).

**[NF]** A published run of plain UNS (or uniform regional swing) and an MRP on the SAME 2025–26 poll. No published test of a multiplicative rule for Reform specifically.

---

## Q6. Polling-error modelling

### Final-poll error

- Cross-national: 30,000+ polls, 351 elections, 45 countries, 1942–2017; mean absolute error per party about 2.1 points in the 1940s–50s and about 2 since 2000; no upward trend; errors larger for bigger parties (Jennings & Wlezien, Nature Human Behaviour 2018; Southampton release) [R] https://www.southampton.ac.uk/news/2018/03/opinion-poll-errors.page , abstract [R] https://ideas.repec.org/a/nat/nathum/v2y2018i4d10.1038_s41562-018-0315-6.html . The paper's own tables could not be opened (403) [NF].
- UK, error on the Con–Lab lead of the final poll average, per Electoral Calculus's track record [R] https://www.electoralcalculus.co.uk/trackrecord.html : 1992 9.5; 1997 3.5; 2001 6.5; 2005 2.9; 2010 0.6 (plus LD 3.7 too high); 2015 6.3; 2017 4.3; 2019 2.3; 2024 6.7. Mean absolute 4.7 points, root-mean-square 5.4 points over nine elections [C]. Direction: error in Labour's favour in 7 of 9; 2017 went the other way; 2010 was near zero [R].
- FiveThirtyEight: UK final polls have missed the Con–Lab margin by about 4 points on average; Conservatives beat their polls by 4.5 on average since 1992, 1.8 since 1945 (not significant) [S] https://fivethirtyeight.com/features/are-the-u-k-polls-skewed
- 2015: lead understated by 7 points on average; MAE Con 3.9, Lab 2.7, LD 0.9, UKIP 1.4, Green 1.3, other 1.1; primary cause unrepresentative samples; late swing at most about 1.5 points of the lead error; "polling errors of the approximate magnitude of 2015 occur at not infrequent intervals" (Sturgis et al. 2018) [R-raw].
- 2024 (BPC, 8 Jul 2024): average of 19 final polls Con 21.4 / Lab 38.6 / LD 11.3 / Green 6.5 / Reform 16.3 vs result 24.4 / 34.7 / 12.5 / 6.9 / 14.7; errors −3.0 / +3.9 / −1.2 / −0.4 / +1.6; lead 17.2 vs 10.3 = 6.9 points [R-raw], [C] https://www.britishpollingcouncil.org/?p=1214 . BPC event summary (May 2025): "the largest overestimation of Labour since 1979"; cause unclear; 2028/29 "may present even greater polling challenges due to fragmentation, especially for MRP estimates ... given knife-edge races" [R-raw] https://www.britishpollingcouncil.org/?p=1345 . YouGov's causes: late swing, turnout, Con/Reform balance in past-vote weighting [R].
- Older points from a secondary source (AMSR archive summary, 2026): 1951 average share error 2.2; 1955 and 1959 under 1; 1970 share error 2.2 and lead error 6.6; 1992 polls Lab +1.3 vs result Con +7.6 [R-raw] https://www.amsr.org.uk/wp-content/uploads/2026/08/AMSR-Polling-in-UK-Elections-since-1945-v2.pdf
- Typical SDs to carry into a simulation [C]: per-party final-poll error about 2–2.5 points for the two largest parties (MAE 2 ≈ SD 2.5 under normality), about 1–1.5 for parties at 5–15%; lead error SD about 5; errors on the top two parties are negatively correlated (2015, 2024: one over, one under). In a five-party system the relevant "lead" is whichever pair is contesting a seat, which no historical series measures [NF].

### Error versus time before the election

- Stephen Fisher, long-range forecasting working paper (v3, 10 Feb 2014) [R-raw] https://users.ox.ac.uk/~nuff0084/ge15forecast/LongRangeElectionForecastingFeb14.pdf :
  - Mean overall error (half the sum of absolute errors across Con, Lab, LD, Other) of the raw poll average since 1974: 9.6 at 20 months out, 6.8 at 12 months, 6.8 at 6 months. The best regressions cut this to about 5.2–5.7, 4.5–4.9 and 3.2–4.0.
  - Relative-change model (change in vote since last election regressed on change in polls since last election): slope "typically close to 0.5 between twenty months to a year before the election", i.e. parties "lose roughly half their gains (or recoup half their losses)"; it "approaches one, but remains somewhat below one until the final week".
  - 95% prediction intervals for election-day share from polls 576 days out (8 Oct 2013): Con ±12.0 or ±7.3 depending on model (average ±9.7); Lab ±6.6 / ±7.8 (±7.2); LD ±15.7 / ±9.2 (±12.5). As SDs: Con about 3.7–6.1, Lab about 3.4–4.0, LD about 4.7–8.0 [C]. Seat intervals: Con 211–436, Lab 162–372.
  - Seats: uniform change applied to each constituency, then Curtice–Firth win probabilities; seat SD taken as a quarter of the 95% interval width.
- Jennings & Wlezien, "The Timeline of Election Campaigns" (EPOP 2013 draft; 23,500 polls, 41 countries) [R-raw] https://www.lancaster.ac.uk/fass/events/epop2013/docs/Jennings%20and%20Wlezien%20EPOP%202013.pdf : polls two and a half years out explain "over 75% of the variance" in the final vote; R² reaches 0.9 four to five months out and keeps rising in the last month; a year out, polls explain almost 0.90 in parliamentary systems vs just over 0.60 in presidential ones. (These are cross-party R², dominated by party size; they overstate how well a mid-term LEAD predicts the final lead.)
- Whiteley (LSE blog, 12 Jul 2022), 21 UK elections: correlation of polls one month out with the result 0.90 (Con), 0.84 (Lab); "much weaker" two years out [R] https://blogs.lse.ac.uk/politicsandpolicy/how-accurate-are-polls-when-forecasting-election-outcomes

### Nowcast vs forecast

- Pollsters and MRP producers frame output as "if an election were held tomorrow" (YouGov 2025, 2026 [R]); Hanretty: MRP "estimates what would happen if an election were held today. No election is being held" [R]; Britain Predicts: "how the country would vote if an election were held today" [R] https://jonskeet.uk/election2024/introduction ; PollCheck: "a central estimate, not a forecast" [S].
- A nowcast's uncertainty is final-poll-type error (sampling/averaging error plus industry bias: per-party SD about 2–2.5, lead SD about 5). A forecast adds drift between now and polling day plus mean reversion: Fisher's intervals imply total SDs of about 4–6 points per major party at 19 months, and a best estimate that moves each party halfway back to its last result [C].
- Fisher on 2017: the day before the election close to 50% of polls pointed to a Conservative majority under uniform swing, while other methods were far more confident [R].

**[NF]** Jennings & Wlezien's lead-time error curve in points (the "about 4 points at 200 days, 3 at 50, 2 at the end" figure appeared only in a search summary of secondary coverage [S]); Will Jennings's own 2024 error post; the NCRM inquiry report's 1945–2015 table (403).

---

## Q7. Calibration of probabilistic UK seat forecasts

Published intervals against results:

| Forecast | Interval (level) | Result | Inside? | Source |
|-|-|-|-|-|
| YouGov MRP 2017 | Con 302 (269–334); Lab 269 (238–302) | 318; 262 | yes; yes | [S] https://yougov.com/en-gb/articles/18355-how-yougovs-election-model-compares-final-result |
| Electoral Calculus 2017 (90%) | Con 314–418; Lab 166–269; LD 0–8; SNP 34–55; Plaid 0–3 | 318; 262; 12; 35; 4 | yes (by 4); yes (by 7); no; yes (by 1); no | [R] https://www.electoralcalculus.co.uk/trackrecord_17errors.html |
| YouGov MRP 2019 | Con 339 (311–367) | 365 | yes (by 2) | [R] https://yougov.com/en-gb/articles/26828-final-2019-general-election-mrp-model-small- |
| YouGov MRP 2024 | Lab 431 (391–466); Con 102 (78–129); LD 72 (57–87) | 412; 121; 72 | yes; yes; yes | [R] https://yougov.com/en-gb/articles/49950-final-yougov-mrp-shows-labour-on-course-for-historic-election-victory |
| Survation MRP 2024 (95%) | Lab 470 (439–500); Con 68 (40–100); LD 59 (48–70); Reform 15 (5–27); SNP 14 (7–23); Green 4 (1–7); Plaid 3 (1–5); Other 0 (0–1) | 411; 121; 71; 4; 10; 4; 4; 6 | no; no; no; no; yes; yes; yes; no | [R-raw] BPC PDF |
| Ipsos first MRP 2024 | Lab 453 (439–462); Con 115 (99–123) | 412; 121 | no; yes | [S] https://www.ipsos.com/en-uk/node/1025061 |
| Electoral Calculus 2024 | bounds not found; EC says the result was "inside the confidence bounds which we gave in advance" | Lab 453 → 412 | claimed yes | [R] https://www.electoralcalculus.co.uk/blogs/ec_summary24_20240706.html |
| Fisher long-range, Oct 2013 (95%) | Con 211–436; Lab 162–372 | 331; 232 | yes; yes (very wide) | [R-raw] Fisher 2014 |

- Survation 2024: 5 of 8 party totals outside nominal 95% intervals; the model put the chance of Labour under 418 "close to zero"; multi-class Brier score 0.243 with 83.8% of seats right ("Neither of these numbers is good"); Hanretty: "Not only were our MRP predictions wrong, they were over-confident" [R-raw].
- 2015: Fisher & Lewis-Beck on the twelve academic forecasts: probability and uncertainty estimates "were clearly overconfident, not least because they often did not include the actual result"; only one forecaster (Prosser) put more than a small probability on a Conservative majority [R-raw]. Hanretty, Lauderdale & Vivyan's own paper reports a total seat error of 110 and "over-confident predictions" [S] https://durham-repository.worktribe.com/OutputFile/1401882 (403 when fetched). Their election-day forecast: Con 278, Lab 267, LD 27, SNP 53 vs 331 / 232 / 8 / 56 [R-raw] (Fisher & Lewis-Beck Table 1).
- 2017 electionforecast.co.uk: Con 366, Lab 207 vs 318 / 262, the fourth-worst Con error of 16 forecasts listed [R] https://electionsetc.com/2019/11/20/how-did-the-election-forecasts-do-in-2017/ . Its interval was not found [NF].
- 2024 seat-level scoring exists only as RMSE and percent correct (Apogee, Q3); no cross-model Brier or interval-coverage comparison was found [NF].
- YouGov 2026 locals: actual share outside YouGov's council-level interval in 2 of 45 councils for Reform, 0 for Greens, 4 for Labour, 9 (20%) for Conservatives; nominal level not stated [R].
- Current published ranges: YouGov Sept 2026 Lab 241 (197–274), Reform 123 (86–166), Con 130 (105–150), i.e. half-widths of 20–40 seats for a nowcast [R]. More in Common and Electoral Calculus publish no ranges on their 2026 MRPs [R].
- Pattern: intervals built from model/sampling uncertainty alone (Survation, Ipsos, HLV 2015) failed whenever there was an industry-wide polling miss; the intervals that held were either very wide (Fisher; EC 2017 at about ±50 seats for the big two) or centred well (YouGov 2024), and several "passes" were by under 10 seats [C].

**[NF]** The Economist's 2024 seat intervals and any self-evaluation (economist.com not fetchable; only central estimates of 27 Jun 2024 found: Lab 429, Con 117, LD 42, SNP 23, Reform 2 [R] https://thenightly.com.au/politics/the-economists-final-prediction-points-to-a-tory-wipeout-in-britain-c-15159752 ; Rosenbaum cites a final median of 427 [R]). I found no Economist UK seat model for 2019. The FT's 2024 model ranges. Britain Predicts ranges (the Nov 2026 relaunch article is paywalled [R] https://www.newstatesman.com/politics/polling/2026/11/who-would-win-a-general-election-today-what-the-britain-predicts-model-says ). electionforecast.co.uk's 2015 and 2017 final intervals. Electoral Calculus's 2024 numeric bounds.

---

## Overall assessment for an additive regional-swing + Monte Carlo site

1. Regional beats national swing when the regional shares are right (EC 2010: 76 → 57 seats wrong). That is the strongest support for the current design.
2. Additive swing is adequate in elections with modest change (2019: 48 wrong on true shares; 2017 and 2015 fine on totals) and breaks when a major party collapses or a diffuse party surges (2024: 142 wrong, Con +111). The 2024–26 movement (Labour −11 to −14, Reform +7 to +12 on the shares in Q5) is of the second kind. Inference, not sourced: Labour polled below that fall in many Con/LD-facing seats in 2024 [M], so additive swing will hit negative shares there and under-call Labour's losses in its strongest seats.
3. The cheapest credible upgrade is a strong-transition (piecewise multiplicative) rule applied regionally: the 2024 seat-total winner was exactly that, with seat-level thresholds. Published MRP constituency tables can be used to set or check the proportionality slope and Reform's geography, with the caveat that mid-term MRPs over-state proportionality and disagree with each other by 50+ seats per party.
4. Aggregated crossbreaks look usable for large parties (Scotland 2024: within about 1–2 points of dedicated polls) but carry un-averageable bias; the Monte Carlo should include a shared regional bias term, not just independent sampling noise.
5. Polling-error SDs: about 2–2.5 points per large party and about 5 on a lead for a nowcast; roughly double, with reversion towards the last result, for a forecast a year or more out. Errors should be correlated across regions (industry-wide misses dominate) and a seat-level residual added on top: constituency share RMSE given true national shares was 5.1 (MRP) vs 7.1 (UNS) in 2024 (Hanretty, Q1).
6. Tactical voting is the largest unmodelled term today: published estimates move Reform by 20–100 seats.
