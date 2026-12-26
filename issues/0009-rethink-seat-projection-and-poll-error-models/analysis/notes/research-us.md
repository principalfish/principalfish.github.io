# US forecasting model: evidence review (compiled 26 December 2026)

## How to read this file

Every claim carries one of these tags:

- **[F]** read directly on a fetched page (URL given). Fetched pages were summarised by a small extraction model, so exact wording and digits should be re-checked before quoting publicly.
- **[S]** seen only in a search-result snippet (URL given); the page itself was not read (blocked, paywalled or not fetched).
- **[C]** my own calculation from public data files downloaded during this research (method and file URLs in the appendix). These are not published figures.
- **[M]** from memory, unverified.
- **[NV]** looked for and not found, or could not be verified.

Sign convention for errors: margin = Democrat minus Republican, in percentage points; positive error = polls or forecast too Democratic, unless stated.

Fetch failures worth knowing: cookpolitical.com, realclearpolitics.com, axios.com, centerforpolitics.org (Crystal Ball), hdsr.mitpress.mit.edu, votehub.com and electionlawblog.org returned 403; kalshi.com returned 429; fivethirtyeight.com now redirects every article to abcnews.com/politics; web.archive.org and projects.economist.com are not fetchable from this tool. Silver Bulletin forecast pages are paywalled past the introduction.

---

## 1. The 2026 midterms: results, polling error, forecasters, redistricting

### 1.1 Results

| Item | Figure | Source |
|-|-|-|
| House seats | D 260, R 175 (D +45) | [F] https://en.wikipedia.org/wiki/2026_United_States_House_of_Representatives_elections ; [S] Cook "2026 House Election Results by the Numbers", 14 Dec tally after the 12 Dec Louisiana runoffs, https://www.cookpolitical.com/analysis/house/house-overview/2026-house-election-results-numbers |
| House seats, earlier count | D at least 258, R at least 173, 4 uncalled (MN, TN, 2 in LA), D +44 so far | [F] AP via 6abc, 23 Nov 2026, https://6abc.com/story/democrats-clinch-historic-house-majority-least-258-seats-largest-1992/20070002/ |
| National House vote | D 56.3%, R 42.1% (D +14.2); D 67.31m, R 50.34m; turnout 48.8% | [F] Wikipedia, same page (not marked preliminary there, but no certified tally was found; Cook's tracker runs until all states certify) |
| National House vote, Cook | "56 percent to 42 percent" | [S] https://www.cookpolitical.com/analysis/national/national-politics/how-far-will-democratic-waters-recede-next-cycle |
| 2024 House vote for comparison | R +2.6 (2022: R +2.7) | [F] Silver Bulletin, 22 Jan 2026, https://www.natesilver.net/p/midterm-polls-have-good-news-great |
| Swing 2024 to 2026 | about 16.8 points on the margin (my subtraction); Silver called it "around 15" on early counts, second-biggest midterm swing to Democrats since WWII | [F] Daily Beast, 5 Nov 2026, https://www.thedailybeast.com/nate-silver-drops-ominous-2028-warning-for-trumps-party |
| Senate | D caucus 56, R 44 (D +9) | [F] https://en.wikipedia.org/wiki/2026_United_States_Senate_elections ; [F] AP via 6abc (56 seats) |
| Senate flips (all R to D) | AK, IA, KS, ME, MS, NC, OH (special), SC, TX | [F] Wikipedia Senate page; [F] https://californiatoday.com/guides/elections/2026-midterm-election-results-master-guide/ (AP count of 14 Nov, 8 flips, Alaska then uncalled) |
| Close Senate margins | MS D +0.8; LA R +1.8; FL special R +2.9; IA D +4.2; AK D +4.4; SC D +4.5; OH D +5.3; KS D +5.4; NE R +5.7 (vs independent); ME D +5.7; MI D +7.1; TX D +12.1; NC D +19.7; GA D +18 | [F] Wikipedia Senate page; [F] californiatoday guide |
| Races decided by under 10 points (House) | 127 | [F] Wikipedia House page |
| Democrats in Trump-2024 seats after the election | 59 | [S] Cook, results-by-the-numbers page |

Caveat: the Wikipedia infobox and results table disagree by a few votes/tenths, and the Senate page gives two different popular-vote totals [F]. Treat D +14.2 as approximate until a certified figure is checked.

### 1.2 Generic ballot versus the national House vote

| Aggregator (final, 3 Nov 2026) | D | R | Margin |
|-|-|-|-|
| Decision Desk HQ | 51.4 | 42.8 | D +8.6 |
| FiftyPlusOne | 52.8 | 44.1 | D +8.6 (as listed) |
| NBC News | 52.0 | 44.0 | D +8.0 |
| RealClearPolitics | 52.1 | 43.3 | D +8.8 |
| Silver Bulletin | 51.8 | 43.0 | D +8.8 |
| Average | 52.0 | 43.4 | D +8.6 |

Source: [F] Wikipedia Senate and House pages (same table). Silver Bulletin's frozen average of D +8.8 is confirmed at [S] https://www.natesilver.net/p/generic-ballot-average-2026-nate-silver-bulletin-congress-polls and [F] https://www.ibtimes.com/pollsters-underestimated-democratic-midterm-victory-3809456 ; WJLA quotes 8.9 [F] https://wjla.com/news/nation-world/polling-miss-2026-midterms-democratic-vote-house-election-pollsters-election-polling-silver-bulletin-atlasintel-cook-political-report-pew-research-center

- Error: D +8.6 to +8.8 polled versus D +14.2 actual is a miss of about 5.4 to 5.6 points (my subtraction from the two [F] figures). Pew, on counts to 11 Nov (D "a little less than 14"), put it at 4.7 points [F] https://www.pewresearch.org/short-reads/2026/11/12/a-first-look-at-polling-performance-in-2026/markdown . WJLA/Cook on 10 Nov: lead "more than 13", miss "roughly 4" [F].
- Size in context: similar to 2020 in the other direction, larger than 2016 and 2024 [F] WJLA. Axios headline "Polls missed bigger on the midterms than in 2016" [S] https://www.axios.com/2026/11/04/polling-midterms-accuracy-atlasintel
- Best single pollster: AtlasIntel, final poll D +14.1 [F] ibtimes, WJLA. Focaldata/FT had D +7.4 [F] ibtimes.
- Like-for-like caveat: 18 districts had no Democrat or no Republican on the ballot [S] https://www.prolific.com/resources/what-our-midterm-poll-got-right-what-it-got-wrong-and-why ; none of the fetched post-mortems adjusted for that [F] Pew, WJLA.
- Explanations offered so far: more than 70% of national polls weighted on party or past vote, which pinned the electorate to 2024 (Lakshya Jain, quoted) [F] WJLA. Pew says it is "way too early" to identify causes [F].
- The lead grew late: D +5.3 in January, D +6.5 on 7 Sept, D +8.9 by 29 Sept [F] https://www.natesilver.net/p/midterm-polls-have-good-news-great , https://www.natesilver.net/p/midterm-waves-are-the-rule-not-the

### 1.3 State polling error (Senate and governor)

Pew, averages of RCP, Silver Bulletin and FiftyPlusOne, unofficial counts to 11 Nov, Alaska excluded [F] Pew URL above:

| Race | Senate error | Governor error |
|-|-|-|
| Texas | 8.9 | 8.9 |
| Georgia | 8.9 | 8.2 |
| North Carolina | 8.5 | n/a |
| South Carolina | 5.7 | n/a |
| New Hampshire | 5.4 | 1.8 |
| Minnesota | 4.3 | 0.6 |
| Iowa | 3.6 | 3.4 |
| Florida | 3.3 | 2.9 |
| Maine | 2.1 | 6.9 |
| Ohio | 2.0 | 3.5 |
| Michigan | 1.8 | 2.4 |
| Kansas | 0.9 | 0.6 |
| New York, Nevada, Arizona, Wisconsin, Pennsylvania (governor only) | | 7.4, 6.7, 4.3, 2.8, -2.2 |

(Positive = polls understated the Democrat.)

- Polls understated the Democratic margin by at least 2 points in 21 of 27 races; mean understatement "about 4 points" [F] Pew. From the table: 12 Senate races, mean signed error 4.6, mean absolute error 4.6; 15 governor races, 3.9 and 4.2 (computed by the extraction model from Pew's table, so re-check).
- Every Senate error in the table has the same sign. That is the practical lesson for the model: the miss was a shared, correlated error of 4 to 5 points, not independent state noise.
- RCP's own tally: Texas Senate average D +2.6 versus D +12.1; Georgia Senate D +8.6 versus D +18.0; NC Senate D +11.0 versus D +19.6; SC Senate R +2.6 versus D +4.5; nine toss-up Senate races missed by 3.5 on average versus a 2008 to 2024 Senate average of 3.8 and 2.0 in 2024 [F, secondary] https://theworlddata.com/us-midterm-election-polling-accuracy/ (quoting RCP, 9 Nov; the RCP page itself returned 403).
- Pew expects the final average error (4 to 5) to exceed 2018 and 2022 midterm errors, slightly exceed 2024, and roughly match 2020 [F] Pew.

### 1.4 How the forecasters did

Final pre-election forecasts:

| Forecaster | House: P(D) | House seats (D) | Senate: P(D) | Senate seats (D) | Source |
|-|-|-|-|-|-|
| FiftyPlusOne / Strength In Numbers (G. Elliott Morris) | 98% (99% in the 3 Nov post) | median 239 [S] | 79% | median 53 [S] | [F] https://blog.fiftyplusone.news/p/fiftyplusone-first-among-forecasters ; [F] https://blog.fiftyplusone.news/p/the-final-polls-and-race-ratings-show-dem-wave |
| Silver Bulletin (FLIPR) | 96% | 238.7 mean on 8 Oct [S]; final not public | 82% (80% on 2 Nov [S]) | 52.2 mean on 8 Oct [S] | [F] FiftyPlusOne scorecard; [S] https://www.newsweek.com/democrat-chances-of-winning-house-senate-hit-new-high-nate-silver-forecast-12545290 |
| The Economist | 92 to 93% | 235 | about 50% | 51 | [F] https://newsweek.com/who-will-win-the-midterms-what-6-major-forecasters-predict-12651907 ; [F] FiftyPlusOne scorecard |
| Split Ticket / The Argument | 92 to 93% | [NV] | [NV] for the final figure (an undated earlier snapshot had R 53% to hold [S]) | "pickup of six" (53) [F] | [F] FiftyPlusOne scorecard; [F] https://www.theargumentmag.com/p/split-ticket-2026-midterms-model |
| Decision Desk HQ | 84% | 241 | 65% | [NV] | [F] Newsweek roundup |
| VoteHub | 89% | [NV] | 68% | [NV] | [F] FiftyPlusOne scorecard |
| Polymarket / Kalshi | 94.5% / 94% | | 76% / 75.5% | | [F] FiftyPlusOne scorecard |
| Sabato's Crystal Ball | favoured | 239 | favoured | [NV] | [F] Newsweek roundup |
| Cook Political Report | 18 toss-ups | 235 (median implied by ratings, per FiftyPlusOne) | 7 toss-ups | | [F] Newsweek roundup; [F] FiftyPlusOne 3 Nov post |
| Inside Elections | | 236 (implied median) | | | [F] FiftyPlusOne 3 Nov post |
| Race raters averaged | | | about 76% | median 52 | [F] FiftyPlusOne 3 Nov post |
| Cornell (Enns et al., district-level, Sept) | 80% | 226 (range 206 to 258) | | | [F] https://news.cornell.edu/node/333563 |
| Action Network | 85.1% | 229 | 65.0% | 52 | [S] https://thesource.com/2026/11/03/action-network-2026-midterm-election-model-forecast/ |
| Brookings (Barker, Sept, "take the over") | | D gain of 25 to 30 vs consensus about 17 | | | [F] https://www.brookings.edu/articles/democrats-on-track-to-outperform-2026-house-forecasts/ |
| UCSB regression (fundamentals) | | R lose about 43 | | R lose about 12 | [S] https://www.presidency.ucsb.edu/analyses/the-2026-midterm-elections-are-historical-data-relevant |
| Race to the WH | [NV] | [NV] | [NV] | [NV] | no 2026 numbers found |

Actual: D 260 House, 56 Senate. Every quantitative model and rater had the direction right and the size wrong: point forecasts of 235 to 241 House seats were 19 to 25 low, and 51 to 53 Senate seats were 3 to 5 low. FiftyPlusOne's own final forecast gave only a 10% chance of 255+ House seats [F]. The one fundamentals-only regression that looked extreme before the election (UCSB: Republicans to lose about 43 House seats) was closest on House seats [S]; it overshot in the Senate (12 against 9).

FiftyPlusOne's scorecard (5 Nov, corrected 9 Nov; written by a competitor, on races called by then) [F] https://blog.fiftyplusone.news/p/fiftyplusone-first-among-forecasters :

- Chamber-level Brier, House: FiftyPlusOne 0.0003, Silver Bulletin 0.0016, Polymarket 0.003, Kalshi 0.004, Economist 0.005, Split Ticket 0.006, VoteHub 0.012, DDHQ 0.026. Senate: Silver Bulletin 0.032, FiftyPlusOne 0.043, Polymarket 0.056, Kalshi 0.060, the rest 0.10 to 0.23.
- Race-level Brier, House (421 races): markets 0.026, Silver Bulletin 0.030, Sabato and Split Ticket 0.032, FiftyPlusOne 0.034.
- Average margin error, House (377 contested races): FiftyPlusOne 4.3, Split Ticket 4.7, Silver Bulletin 4.9, Economist 5.2. Senate: 3.5, 4.4, 4.2, 6.2. The search snippet describes these as the amount by which Democrats beat the predicted margins, i.e. a bias, not a scatter [S].
- Race calls: FiftyPlusOne and Silver Bulletin 400 of 417 House races (96%); Inside Elections best at 404 (96.9%); FiftyPlusOne 31 of 32 Senate races.
- For scale, FiftyPlusOne's 2016 to 2024 backtest: 96.2% of 1,959 House forecasts right, Brier 0.029 House and 0.049 Senate [F] https://blog.fiftyplusone.news/p/2026-forecast-methodology

Not found: post-election reviews by Silver Bulletin, The Economist, Split Ticket, DDHQ, Cook, Sabato, Inside Elections, VoteHub or Race to the WH [NV]. A Kalshi working paper comparing markets with Split Ticket exists but could not be fetched [S] https://kalshi.com/research/publications/polls-models-and-markets-2026-midterms

### 1.5 Mid-decade redistricting

Which maps were used in November 2026 [F] https://en.wikipedia.org/wiki/2025%E2%80%932026_United_States_redistricting :

| State | Enacted | Intended effect | Seat change in 2026 | Estimated effect of the map itself |
|-|-|-|-|-|
| Texas | 29 Aug 2025 | R +5 | D +1 | R +1 |
| California (Prop 50) | 4 Nov 2025 | D +5 | D +5 | D +0 to 1 |
| North Carolina | 22 Oct 2025 | R +1 | D +7 | D +1 |
| Ohio | 31 Oct 2025 | R +2 | D +3 | 0 |
| Utah (court-ordered) | 10 Nov 2025 | D +1 | D +1 | R +2 (as listed) |
| Florida | 4 May 2026 | R +4 | 0 | R +1 |
| Tennessee | 7 May 2026 | R +1 | 0 | R +1 to 2 |
| Louisiana | 29 May 2026 | R +1 | R +1 | R +1 |
| Alabama | 2 Jun 2026 | R +1 | 0 | 0 |
| Missouri | signed 28 Sep 2025 | R +1 | not used (referendum petition; 2022 map kept) | |
| Virginia | referendum 21 Apr 2026 | D | not used (state supreme court voided it 8 May) | |

- Totals: intended R +9 net; actual seat change in those states D +16; the maps themselves are estimated to have been worth R +4 to 7 seats relative to the old lines (attributed to a New York Times analysis by Cohn and Washington, 13 Nov 2026, which I could not open) [F] Wikipedia redistricting page. The page calls the outcome a "dummymander".
- Ballotpedia (as of 23 Nov): the nine new maps added a net nine Trump-2024 districts (15 added, 6 Harris districts added in CA and UT); Democrats netted 17 seats in the eight states other than Louisiana (16 to 18 with Louisiana). In NC, OH and TX the maps added eight Trump-won districts and Democrats gained 11 seats [F] https://news.ballotpedia.org/2026/11/25/democrats-on-track-to-net-16-to-18-u-s-house-seats-in-nine-states-that-used-new-congressional-maps-this-year-2/
- AP, 4 Nov: Republicans lost most of the Democratic-held seats they targeted and others they expected to keep; "some line-drawers got cocky" (Levitt); Texas mappers made "unrealistic assumptions about a shift in Latino voting" (Jones) [F] https://www.pbs.org/newshour/politics/trump-backed-redistricting-sought-a-midterm-edge-for-republicans-it-didnt-work
- Pre-election expectations: Brookings said the redraws made the median district about two points more Republican [F] Brookings URL above; Axios worst case for the GOP was R +7 against D +6 [S] https://www.axios.com/2026/10/20/republicans-redistricting-boost-shrinking-midterms ; PBS/AP in June had Republicans hoping for up to 16 [S].
- One inconsistency in the fetched material: the Wikipedia redistricting summary says Democrats flipped nothing in Tennessee, while the House page lists TN-4 as a Democratic flip by 0.18 points and Ballotpedia says Tennessee had two offsetting gains. Net zero is consistent across all three.

How modellers handled the new districts:

- FiftyPlusOne: recomputed historical results on the new lines; an incumbent in a redrawn seat keeps about 70% of incumbency advantage and personal vote; redrawn seats get slightly more uncertainty; Missouri reverted to its old map in the September changelog [F] https://blog.fiftyplusone.news/p/2026-forecast-methodology
- Silver Bulletin FLIPR: estimates use the new boundaries; incumbency advantage is cut when there is little overlap between a member's old and new district; blank districts are adjusted for in the prior House vote [F] https://www.natesilver.net/p/flipr-midterms-model-methodology
- 538 (2024 method): district-level error is set higher in redistricting cycles [F] https://abcnews.com/538/538s-2024-house-election-forecast-works/story?id=114446291
- The Economist (April 2026): simulated on then-current boundaries and flagged that as an assumption likely to break [F] https://theeconomistoffthecharts.substack.com/p/our-prediction-model-for-americas
- The common ingredient is the last presidential result recalculated on the new lines (The Downballot publishes 2024 results on 2026 lines, section 7). None of them carries a previous House result across a redraw. A model built on "last House result + swing" has no baseline in a redrawn seat.
- Split Ticket's write-up does not describe redistricting handling [F]; Economist final handling [NV].

---

## 2. Uniform swing for the House versus richer models

### 2.1 What the published models use and what they report

538's last House model (2024) [F] https://abcnews.com/538/538s-2024-house-election-forecast-works/story?id=114446291 :

- Fundamentals regression on every contested House race since 1998. Partisan lean = about four parts last presidential result to one part the one before, relative to the nation. Incumbency starts at about 3.6 points of margin (2.9 for first-termers). About 40% of an incumbent's previous over-performance carries forward. Experience gap about 2 points. Each extra 10 points of individual-contribution share is worth about 0.3 points of vote share. Polarisation shrinks the incumbency and experience terms. The generic ballot sets the national level.
- Weights found best over 2000 to 2022: expert ratings about 36%, district polls about 12%, fundamentals plus generic ballot about 52%. Competitive seat with no polls: 42% ratings, 56% fundamentals, 2% imputed polls. Seat with a dozen polls: 9% ratings, 20% fundamentals, 71% polls.
- Ratings converted to margins: Toss-up 0 (SD 9), Tilt/Lean about 6 (SD 9), Likely about 11 (SD 10), Safe about 33 (SD 17).
- Error: about 8 points on each seat's margin in total, made of about 3 national, 2 regional, 2 state, 2 demographic cluster and 6 district-specific, plus about 2 for generic-ballot error.
- Backtest 2006 to 2022: wrong winner in about 4% of contested races (about 17 seats a year); median seat-total error five seats.
- 538's original 2018 Lite/Classic/Deluxe write-up is offline. Snippet only: Classic miscalled 3.3% of races in 1998 to 2016 training data against 3.8% for Lite [S] (search result citing fivethirtyeight.com/features/2018-house-forecast-methodology). 538's 2018 review with per-version results [NV].

Silver Bulletin FLIPR (2026) [F] https://www.natesilver.net/p/flipr-midterms-model-methodology : "simple fundamentals" are just generic ballot plus district partisan lean and get "almost half the weight in many cases"; "fancy fundamentals" add incumbency, fundraising (home-state contributions weighted 5x), elected experience, party loyalty and scandals; expert ratings are about one-sixth of the forecast in polled Congressional races (down from about a third). The previous House result is not a per-race input, except through "the incumbent's margin in her last competitive race". No coefficients or error SDs are published.

FiftyPlusOne (2026) [F] https://blog.fiftyplusone.news/p/2026-forecast-methodology : five predictors (partisan lean from the last two presidential elections, 80/20; incumbency with half credit for first-termers; candidate experience; Democratic share of individual receipts; incumbents' personal vote), plus ratings scored +3 to -3. Stacked ensemble ends near 50% polls, 40% fundamentals, 10% ratings in a typical House cycle; fundamentals lead four months out. A point of experience is worth about 1.3 points of margin in the House. Unpolled seats carry about 9 points of imputation uncertainty.

Split Ticket [F] https://split-ticket.org/2024/06/01/introducing-our-2024-house-model/ , https://split-ticket.org/2025/01/15/our-2024-wins-above-replacement-war-models/ , https://split-ticket.org/2024/12/06/how-did-split-tickets-models-perform-in-2024/ : inputs are district partisanship, prior over-performance (WAR), fundraising, incumbency and polling. 2024: missed 8 of 435 House races (20 in 2022). Incumbency "worth about 3% in margin" in 2024, "not very different from previous years". Incumbents kept about half of their prior-cycle over-performance. 2020 estimate: about 1.7 points of vote share, about 3.5 of margin, with presidential lean "the single most predictive factor" and about $1m of net spending per point of margin [F] https://split-ticket.org/2022/01/12/2020-house-wins-above-replacement-quantifying-the-impacts-of-incumbency-and-spending/

Academic and seat-level models:

- Jacobson, "It's Nothing Personal" (Journal of Politics, 2015): incumbency advantage fell to levels not seen since the 1950s by 2012 to 2014, because of party loyalty, straight-ticket voting and president-centred nationalisation [S] https://www.journals.uchicago.edu/doi/10.1086/681670 . One excerpt gives 3.0 to 3.7 points without saying for which years [S]. District-level correlation of House and presidential vote: 0.51 in 1972, 0.92 in 2012 [S] (search result citing Jacobson 2015).
- Gelman and King's incumbency estimates (rising to roughly 8 to 10 points of vote share by the 1980s) [M].
- Bafumi, Erikson and Wlezien: national vote from generic polls plus a presidential-party term, then district simulation. 2018 forecast 53.6% Democratic two-party share against 54.0% actual; seat forecast -27 for Republicans against about -40 actual [F] https://ar5iv.arxiv.org/html/1811.12466 . Coefficients and district error SD [NV] (PS article paywalled).
- The same review of 2018: academic forecasts ranged from 27 to 44 seats; 538 said 39 and The Economist 36 against 39 to 40 actual; "the universal underperformance of fundamentals in predicting this election points to their power potentially weakening" [F] same URL.
- Abramowitz generic-ballot model: each point of generic-ballot margin is worth about 2.6 House seats and 0.36 Senate seats; each extra seat the president's party defends costs 0.54 House seats; explains "more than 80%" of House variance; 16 of 20 House predictions within 10 seats; missed 1994 by 22 [F] https://www.rasmussenreports.com/public_content/political_commentary/commentary_by_alan_i_abramowitz/generic_ballot_model_gives_democrats_strong_chance_to_take_back_house_in_2026 . At D +8.7 that slope gives about 13 + 23 = 36 seats; at the actual D +14.2 about 50; actual 45 (my arithmetic from the [F] coefficients).
- Cornell (Enns et al.): past district vote, expert assessments, unopposed status, donations, incumbency and national polls; claims 96% of seats right through 2024 [F] https://news.cornell.edu/node/333563
- FairVote (2018): past results plus the generic ballot get to about 95% of the accuracy of 538's fundamentals-only model; 538 itself treated only 14 seats as true toss-ups [F] https://fairvote.org/what_fivethirtyeight_s_projections_tell_us_about_us_house_structural_dysfunction/
- The Economist's House model write-up [NV] beyond the newsletter summary in section 1.5.

No published source was found that scores plain "last House result + national swing" seat by seat [NV]. So I tested it.

### 2.2 My backtest: uniform swing against presidential lean, 2014 to 2024 [C]

Data: 538's election-results file for House results and The Downballot's presidential results by district on each cycle's lines. Seats contested by both major parties. Every model is given the true national environment for that year (a cycle-specific constant), so this measures only the district-level structure, not generic-ballot error. Incumbency is +1 for a Democratic incumbent, -1 for a Republican, 0 for an open seat; coefficients for model C are fitted on the other cycles.

- A = previous House margin + mean swing (usable only where the seat was contested both times on unchanged lines)
- B = presidential lean + environment
- C = b x presidential lean + g x incumbency + environment (b about 0.87, g about 6 to 7 points of margin when pooled)

| Cycle | Seats where A is usable | A: MAE / RMSE / winners right | C on same seats | 50/50 blend of A and C | C on all contested seats |
|-|-|-|-|-|-|
| 2014 | 328 of 355 | 6.2 / 8.3 / 93.6% | 7.4 / 9.6 / 95.7% | 5.9 / 7.7 / 95.7% | 7.2 / 9.4 / 96.1% |
| 2016 | 280 of 340 | 6.7 / 8.8 / 97.1% | 7.7 / 9.6 / 96.4% | 6.1 / 7.7 / 98.2% | 7.5 / 9.4 / 97.1% |
| 2018 | 323 of 388 | 6.4 / 8.2 / 89.5% | 5.2 / 6.7 / 93.8% | 4.5 / 5.9 / 90.7% | 5.2 / 6.7 / 94.3% |
| 2020 | 358 of 402 | 4.4 / 5.8 / 94.1% | 4.4 / 5.8 / 96.6% | 3.5 / 4.5 / 96.4% | 4.4 / 5.8 / 97.0% |
| 2022 | 0 of 394 (all redrawn) | not usable | | | 4.5 / 5.9 / 95.2% |
| 2024 | 315 of 394 | 3.3 / 4.4 / 96.5% | 3.8 / 5.0 / 96.8% | 2.7 / 3.7 / 96.5% | 3.9 / 5.1 / 97.0% |
| Pooled | 1,604 | 5.35 / 7.22 | 5.62 / 7.50 | 4.49 / 6.07 | 5.36 / 7.15 (2,273 seats) |

What it shows:

- Where it can be applied, uniform swing is about as accurate as presidential lean plus incumbency (pooled MAE 5.35 against 5.62). It is not a bad baseline.
- The two carry different information: a plain average of them cuts MAE to 4.5 and RMSE to 6.1, a 16% improvement on uniform swing alone, with no fitting.
- Uniform swing fails where it matters. It has no answer for a redrawn seat (all of 2022, and TX, CA, NC, OH, UT, FL, TN, LA, AL in 2026) or a seat one party skipped last time (27 to 69 seats a cycle lacked a major-party candidate, 34 in 2024). It is also worse in open seats: MAE 9.1 against 5.8 with an incumbent in 2014, 8.6 against 6.0 in 2018, 6.8 against 4.1 in 2020 (3.7 against 3.2 in 2024).
- In a wave (2018), it called 89.5% of winners against 93.8% for lean plus incumbency, and 73% against 83% in seats decided by under 15.
- Presidential lean alone (B) is worse than both (pooled MAE 6.3 on the comparable seats); the incumbency term is what makes it competitive.
- District presidential and House margins correlate at 0.942 (2014), 0.949, 0.974, 0.981, 0.982 and 0.984 (2024). The slope of House margin on presidential lean is 0.81 to 0.95, i.e. House results are slightly compressed.
- Per-cycle incumbency coefficient, in points of margin for the incumbent's party relative to an open seat: 9.9 (2014), 11.0 (2016), 4.9 (2018), 5.1 (2020), 3.8 (2022), 4.4 (2024). This is a raw regression without money or candidate controls, so it sits above Split Ticket's 3 and 538's 3.6, but the decline matches Jacobson.
- District-level error left over once the national environment is known has shrunk: RMSE about 7 to 9.5 in 2014 to 2016, about 5 to 6 since 2020. 538's 6-point district term plus 2-point state, regional and cluster terms is consistent with the earlier period.

Caveats: one quick pass, not reviewed; the coefficients for C use later cycles as well as earlier ones; the national environment is taken as known; top-two and fusion states are handled roughly; Louisiana excluded.

### 2.3 Uncontested and redistricted seats

- Uncontested: 34 seats in 2024 had no Democrat or no Republican (or a token under 5%) [C]; "over thirty" a year per Split Ticket, which imputes a two-party result for them before computing a national vote; its adjusted 2024 House vote is R +2.1 against the raw R +2.6 [F] https://split-ticket.org/2025/03/05/what-was-the-2024-congressional-popular-vote/ . The academic convention credits the unopposed party with 75% [S] (search result citing Gelman and King). Silver Bulletin adjusts the prior House vote for blank districts [F]. Practical rule: take uncontested seats out of the swing calculation, impute their baseline from presidential lean, and compare the generic ballot with an all-seats-contested national vote.
- Redistricted: use the last presidential result on the new lines, keep a discounted incumbency term (FiftyPlusOne keeps about 70%), and widen the error slightly (section 1.5).
- Is presidential vote a better baseline than the previous House result? Not better on its own. Better as the foundation, because it exists for every seat on any lines and is not distorted by one unusual opponent, and best when the previous House result is kept as the incumbent's "personal vote", shrunk by half (Split Ticket) or to 40% (538) [F].

---

## 3. The generic ballot

### 3.1 Final averages versus the vote

- 538's retroactive Election Day averages missed the House vote by 3.0 points on average over its set of cycles; 1.3 points over 2008 to 2018; 3.1 in presidential years [S] (search results citing fivethirtyeight.com/features/why-was-the-national-polling-environment-so-off-in-2020 and the companion midterm articles).
- 2020: average D +7.3, result D +3.0, the biggest generic-ballot miss since 2006 [S] same.
- 2026: D +8.6 to +8.8 against D +14.2, a miss of about 5.5, the largest in this series [F, section 1.2].
- Economist: its generic-ballot-based estimate missed by 0.9 points of vote share on election day across midterms since 1942 (about 1.8 on the margin) [F] https://theeconomistoffthecharts.substack.com/p/our-prediction-model-for-americas
- Pew (older): average error 1.1 points in midterms since 1954 [S] https://www.pewresearch.org/global/2006/10/26/are-national-polls-reliable-predictors-of-midterm-elections/
- My calculation from 538's raw_polls.csv, simple unweighted mean of every generic-ballot poll in the last 21 days [C]:

| Year | 1998 | 2000 | 2002 | 2004 | 2006 | 2008 | 2010 | 2012 | 2014 | 2016 | 2018 | 2020 | 2022 |
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
| Error | +2.3 | +2.5 | +5.6 | +5.0 | +4.5 | -2.1 | +1.2 | -0.2 | +4.5 | +4.8 | -1.1 | +4.2 | +3.4 |

  Thirteen cycles: mean bias +2.7 (too Democratic), MAE 3.2, RMSE 3.6. Midterms: bias +2.9, MAE 3.2. Presidential years: bias +2.4, MAE 3.1. A 21-day unweighted window is cruder than a published final average (2022 comes out at +3.4 here; the published final averages were closer), so read this as an upper bound for a careful average. Adding 2026 (about -5.5) gives 14 cycles with RMSE about 3.8 and a mean bias near +2.1.
- Take-away for the model: SD of final generic-ballot error on the margin is about 3.5 to 4 points, with no reliable difference between midterm and presidential years, and no stable direction (ten of thirteen cycles too Democratic through 2022, then the largest miss in the other direction in 2026).

### 3.2 Predictive power well before the election

- About 285 days out, the generic ballot correlates 0.53 with the eventual House vote; the empirical margin of error on the January average is 5.7 points; the out-party has won the midterm House vote by 4.4 on average [F] https://www.natesilver.net/p/midterm-polls-have-good-news-great
- Economist: 190 days out the average miss is 1.4 points of vote share (2.8 on the margin). In midterms the president's party's share drifts 1.3 points toward the out-party between spring and election day; in presidential years the in-party gains 0.6 [F] Economist newsletter URL above.
- 538: the average from September of the previous year overstates the president's party's eventual midterm margin by 3.5 points [S] (search result citing fivethirtyeight.com); early generic polling in the year before a presidential election was "mildly predictive" [S] https://fivethirtyeight.com/features/our-best-tool-for-predicting-midterm-elections-works-in-presidential-years-too
- FiftyPlusOne, polls-only: expected national shift of 3 points over the whole cycle and 1.7 points from 30 July, margin of error about 4 points; variance grows with the square root of days remaining [F] FiftyPlusOne methodology URL.
- 2026 itself moved from D +5.3 (January) to D +8.8 (final) to D +14.2 (result) [F].
- Bafumi, Erikson and Wlezien model the vote from polls 5 to 6 months out plus a presidential-party term; each party does worse at midterm when it holds the presidency [S] https://andrewgelman.com/2018/10/01/the-2018-midterms/
- Twenty-three months out (now, for 2028): no source quantifies generic-ballot accuracy at that range [NV]. What exists is directional. Silver: "2006 is the only modern lame-duck term with a wave like this", conceding cherry-picking [F] Daily Beast URL. Cook has a piece titled "How far will Democratic waters recede next cycle" [S, title only]. Midterm losses do not settle the next presidential race (2010 to 2012, 1982 to 1984) [S] https://newsweek.com/presidential-power-ranking-2028-frontrunners-assessed-midterms-12661279
- Reasonable prior for 2028 House, labelled as judgement: centre the national House margin between the 2026 result and the long-run mean, and give it an SD of 6 or more. History of what followed earlier waves (1996, 2008, 2012, 2020) [M].

---

## 4. Senate

### 4.1 How accurate are state Senate polls?

- Shirani-Mehr, Rothschild, Goel and Gelman (JASA 2018): 4,221 polls in the final three weeks of 608 state-level presidential, Senate and governor elections, 1998 to 2014. RMSE on the Republican two-party share: 3.7 points for Senate polls, 3.9 governor, 2.5 presidential, against 2.0 to 2.1 expected from sampling alone. Overall RMSE about 3.5, "about twice" the stated margins of error. Average absolute election-level bias: 2.1 points Senate, 2.3 governor, 1.2 presidential. Nominal 95% intervals cover the result for only 73% of Senate polls. Bias is correlated within a state across offices: 0.45 governor/Senate, 0.50 president/Senate, 0.39 governor/president [F, PDF text] https://sites.stat.columbia.edu/gelman/research/published/polling-errors.pdf . These are on vote share; double them for the margin: single Senate poll RMSE about 7.4, shared bias about 4.2.
- AAPOR 2020 task force: Senate and governor polls in the final two weeks of 2020 overstated the Democratic margin by 6.0 points on average; average absolute error 6.7, the largest in at least 20 years; errors were often shared within a state [F, PDF text] https://aapor.org/wp-content/uploads/2022/11/AAPOR-Task-Force-on-2020-Pre-Election-Polling_Report-FNL.pdf
- Silver Bulletin on 2024: Senate poll error 4.1 points, "the lowest in our records"; all polls since 1998 average 5.9; bias D +3 in 2016, D +4.7 in 2020, D +2.9 in 2024; almost all polls off in the same direction; herding reduces the benefit of averaging [F] https://www.natesilver.net/p/so-how-did-the-polls-do-in-2024-its
- Silver, October 2026: across nine cycles since 2008 polls were biased against Democrats once (2012), against Republicans four times (2014, 2016, 2020, 2024) and roughly unbiased four times including 2018 and 2022; in the three Trump presidential years they overstated Democrats by 3.8 on average; in off-year and special elections in Trump years they overstated Republicans by 1.3 [F] https://www.natesilver.net/p/what-if-the-polls-are-wrong-again . Then 2026: Senate averages understated Democrats by 4.6 [F, section 1.3].
- 538's office-by-office historical error table ("The polls weren't great...") [NV]; the figures "about 5 points for Senate, 6 for House, 4 for president" are [M].
- My calculation from raw_polls.csv, error of the simple average of final-21-day polls, per race [C]:

| Office | Races | MAE | RMSE | Races with 3+ polls: MAE / RMSE | Single poll RMSE | RMS of cycle-wide bias | Within-cycle SD | Implied average correlation between races |
|-|-|-|-|-|-|-|-|-|
| Senate, 1998 to 2022 | 400 | 4.95 | 6.66 | 4.42 / 5.83 | 7.01 | 2.8 | 5.1 | 0.23 |
| Governor | 305 | 5.16 | 6.74 | 4.71 / 6.12 | 7.38 | 3.5 | 5.2 | 0.32 |
| President, by state, 2000 to 2020 | 313 | 4.43 | 5.78 | 4.15 / 5.39 | 6.12 | 2.9 | 4.5 | 0.29 |
| House district polls | 1,060 | 6.11 | 7.93 | 5.04 / 6.33 | 8.60 | 2.9 | 7.4 | 0.13 |

  Senate cycle-wide bias by year: 1998 -3.1, 2000 -1.7, 2002 +0.4, 2004 +1.6, 2006 -2.4, 2008 -0.9, 2010 -1.5, 2012 -3.6, 2014 +3.2, 2016 +4.3, 2018 +0.4, 2020 +5.2, 2022 +2.7 [C]; 2026 about -4.6 [F Pew]. Excess kurtosis of Senate race errors about 1.2 to 1.8, i.e. fatter tails than normal, roughly a t-distribution with 7 to 9 degrees of freedom [C].

So "about 5 points" is the mean absolute error of a Senate polling average on the margin; the SD is about 6, of which about 3 is a shared national miss and about 5 is race-specific.

### 4.2 How models blend polls and fundamentals

- 538 (2024): average weights 2000 to 2022 were polls 48%, fundamentals plus generic ballot 37%, ratings 15%; no polls: 62% fundamentals, 35% ratings; a dozen polls: 58% polls, 36% fundamentals, 6% ratings. Partisan lean is about three parts last presidential result to one part the one before. Incumbents carry about 30% of previous over-performance. Each extra 10 points of contribution share is worth about 1 point of margin. Error on the margin: about 4.8 national, 2.8 regional, 4.8 state, about 7 in total. Backtest 2010 to 2022: wrong winner in about 7% of contested races (18 misses in 449). The page as extracted gives a Senate incumbency starting value of only 0.6 points, which looks low against every other estimate here; re-read before using [F] https://abcnews.com/538/538s-2024-senate-election-forecast-works/story?id=114997770
- FiftyPlusOne: Senate experience on a 0 to 3 scale worth about 0.9 points each; historical house-effect prior capped at a tenth of the blend; less weight on fundamentals and ratings in open Senate seats [F] FiftyPlusOne methodology URL.
- Silver Bulletin: in midterms the error is spread fairly evenly over four layers (uniform national, demographic/regional, within-state, single race), whereas in presidential years it is concentrated in the national layer [F] https://www.natesilver.net/p/what-if-the-polls-are-wrong-again
- Split Ticket: Monte Carlo with correlated error at demographic, state and national level; no numbers published [F] Argument URL.
- My test, Senate general elections 2012 to 2024 [C]: fundamentals = environment + 0.8 x state presidential lean + about 7 to 8 points of margin for an elected incumbent's party (coefficients from the other cycles, environment taken as known). Pooled RMSE 8.4 (9.6 with lean alone); 6.4 in 2022 and 6.3 in 2024. In the 138 races with three or more polls: polls RMSE 6.1, fundamentals 8.1, a fixed 60/40 polls/fundamentals blend 5.1. The blend beat polls alone in every cycle from 2012 to 2022 except 2018, where it tied.

### 4.3 The simple structure that captures most of it

Blend a state polling average (about 60% when there are several polls, falling to zero with none) with state presidential lean + national environment + an incumbency term; then simulate with one shared national error (SD about 3 to 4.5) plus a state error (SD about 5) with fat tails. 2026 is the worked example: shared error of -4.6, and nine flips where raters had mostly toss-ups.

---

## 5. President

### 5.1 Polling error sizes

AAPOR 2020 task force, Table 3, polls in the final two weeks, error on the margin [F, PDF text] AAPOR URL above:

| Year | National: signed | National: absolute | State-level: signed | State-level: absolute |
|-|-|-|-|-|
| 2000 | -1.1 | 2.8 | -1.9 | 4.6 |
| 2004 | +1.4 | 2.1 | +0.8 | 3.2 |
| 2008 | +0.7 | 1.8 | -0.1 | 3.4 |
| 2012 | -2.4 | 2.9 | -2.3 | 3.5 |
| 2016 | +1.3 | 2.2 | +3.0 | 5.1 |
| 2020 | +3.9 | 4.5 | +4.3 | 5.1 |

- 2020 was the worst national performance in 40 years and worst state-level in at least 20; in states Trump won by more than five in 2016 the signed error was 5.3, against 3.5 in states Clinton won by more than five [F] same.
- 2024: the average poll in competitive states missed by 2.94 points (2.2 in the seven main swing states); state polls overstated Harris by 2.7 on average; 2016 and 2020 averaged about 4.7; 2012 was 3.2 [F] https://abcnews.com/538/2024-polls-accurate-underestimated-trump/story?id=115652118 . Silver Bulletin: presidential poll error 3.4 in 2024, second-lowest in its database; only 63% of presidential polls "called" the winner; historically a lead under 3 points calls the winner 56% of the time, 3 to 6 points about 70%, 6 to 10 points 86% [F] Silver Bulletin 2024 polls URL above.
- 538 (2024 method): industry-wide bias in a competitive state averages just over 2 points per party's share, about 3.8 on the margin, drawn from a Student's t with five degrees of freedom and correlated across states [F] https://abcnews.com/538/538s-2024-presidential-election-forecast-works/story?id=110867585
- My calculation [C]: national polling average (21-day simple mean) errors 2000 to 2020: -1.3, 0.0, -2.7, -2.3, +1.9, +4.0; MAE 2.05, RMSE 2.4. State polling averages 2000 to 2020: MAE 4.4, RMSE 5.8 (5.4 with three or more polls); cycle-wide bias +0.7, +0.4, -2.6, -1.1, +4.4, +4.7; within-cycle SD 4.5; implied average cross-state correlation of error 0.29. In 2016 and 2020 the shared part dominated.

So: national polling error SD about 2.5 on the margin (2 to 3 is right); a state average's total error SD about 5.5; roughly 3 points of that is common to all states.

### 5.2 Cross-state correlation

- Economist 2020 (Heidemanns, Gelman, Morris): the between-state correlation matrix is built from correlations of past state results and state predictors such as education; negative correlations are set to zero; a constant is added to every element to raise all correlations; the same matrix, scaled, is used for state polling-error terms; state and national polling-error terms sit on top of each poll's sampling error; the fundamentals forecast is the prior for election day, reached by a backward random walk; starting value "3% polling error for each poll" [F, PDF text of the July 2020 technical note] https://sites.stat.columbia.edu/gelman/research/published/hdsr_forecasting.pdf . Numeric correlations [NV]; the full HDSR article returned 403; that typical values ran from about 0.3 up to 0.9 for similar states is [M].
- Economist repository: R and Stan code for 2008 to 2020, MIT licence, Economist-generated data CC BY 4.0. Backtest Brier scores (unweighted by state): 0.029 in 2008, 0.019 in 2012, 0.051 in 2016, with 49, 50 and 48 states right [F] https://github.com/TheEconomist/us-potus-model
- 538 (2024): state correlations come from two-party vote correlation over 19 elections since 1948, demographics, urban density and regional clusters; values not published [F] 538 presidential method URL.
- Silver Bulletin: 2024 model "largely unchanged" from 538's 2020 model, which is offline; numbers [NV] https://www.natesilver.net/p/model-methodology-2024
- Empirical anchors: 0.29 average correlation of state polling-average error [C]; 0.39 to 0.50 for election-level bias across offices in the same state [F] Shirani-Mehr et al.

### 5.3 Early polls

- Polls about a year out missed the final margin by 10.6 points on average, 1944 to 2012; about 3 in 2016 [S] https://fivethirtyeight.com/features/a-year-out-ignore-general-election-polls
- Hypothetical match-ups 20 to 24 months out "have a poor track record": Bush at 78% against Cuomo in March 1991 and lost by 6; Dole led Clinton by up to 6 in February 1995 and lost by 8; Nixon led Muskie by 4 in March 1971 and beat McGovern by 23 [F] https://www.pewresearch.org/politics/2007/02/14/how-reliable-are-the-early-presidential-polls/markdown
- 538 (2024 method): the polling margin in the average state moves 12 points over a full campaign, 9 from 160 days out, 6 from September [F] 538 presidential method URL.
- Jennings and Wlezien (2018; more than 30,000 polls, 351 elections, 45 countries, 1942 to 2017): mean absolute error about 2 points on share at the end, no increase over time, lower in presidential systems; about 4 points at 200 days, 3 at 50 days [F] https://www.southampton.ac.uk/news/2018/03/opinion-poll-errors.page for the totals; [S] Smithsonian summary for the timeline.
- Early polls have improved in recent cycles (300 days before 2016: off by about 4) [S] https://voterstudygroup.org/blog/a-more-decisive-electorate-may-be-making-early-polls-better
- For 2028 at 23 months: candidates unknown; Vance and Rubio lead Republican markets [F] Daily Beast URL. A national-polls-driven swing is not usable yet.

### 5.4 Uniform swing from the last presidential result [C]

State margin predicted as previous state margin plus the national swing, with the true national swing supplied (so this is the structural error only). 50 states plus DC. Data: 538 election-results file.

| Year | National swing | MAE | Median | RMSE | RMSE without worst state | Winners wrong | States within 10 points: RMSE |
|-|-|-|-|-|-|-|-|
| 2012 | -3.5 | 3.3 | 2.5 | 4.6 | 4.0 (UT -16) | 1 (FL) | 3.5 |
| 2016 | -1.8 | 5.4 | 4.4 | 7.5 | 6.1 (UT +32) | 5 (IA, OH, PA, WI, MI) | 5.7 |
| 2020 | +2.2 | 2.4 | 2.1 | 2.9 | 2.8 | 3 (GA, FL, AZ) | 3.0 |
| 2024 | -5.8 | 2.4 | 2.7 | 2.8 | 2.7 | 0 | 2.8 |

- Using a 75/25 blend of the last two elections' lean instead of the last one alone made it slightly worse in 2016, 2020 and 2024 (RMSE 7.6, 3.1, 3.1) and slightly better in 2012 (4.4).
- Comparison: state polling averages had RMSE 4.5 (2012), 7.2 (2016), 6.6 (2020) [C], and about 3 in 2024's competitive states [F]. With the national margin known, uniform swing matched or beat state polls in 2020 and 2024 and was no worse in 2016. The catch is the national margin, which polls miss by about 2.5.
- 2024 was the first election since 1976 in which every state moved the same way; county margins correlated 0.995 with 2020 (0.933 for 2004 to 2008, 0.945 for 2012 to 2016) [F] https://abcnews.com/538/americas-swing-2024-wide-deep/story?id=116639076
- 538's full fundamentals model (economy, approval, incumbency, state lean) expects to miss the average state by 6.5 points and has an SD of about 6, before polls [F] 538 presidential method URL. Most of that is national uncertainty, not state structure.

---

## 6. Polling-error modelling: numbers to use

### 6.1 Total error on the margin

| Quantity | Typical size | Source |
|-|-|-|
| Final generic-ballot average vs House vote | MAE about 3, RMSE 3.6 to 3.8; 2020: 4.3; 2026: about 5.5 | [S] 538; [C]; [F] section 1.2 |
| Single generic-ballot poll | RMSE 5.1 | [C] |
| House district polling average | RMSE 7.9 (6.3 with 3+ polls); single poll 8.6 | [C] |
| Senate polling average | MAE 5.0, RMSE 6.7 (5.8 with 3+ polls); single poll 7.0 to 7.4 | [C]; [F] Shirani-Mehr (3.7 on share) |
| Presidential state polling average | MAE 4.4, RMSE 5.8 (5.4 with 3+ polls); polls: absolute error 3.2 to 5.1 by year | [C]; [F] AAPOR |
| National presidential polling average | MAE 2.0, RMSE 2.4; polls: 1.8 to 4.5 by year | [C]; [F] AAPOR |
| 538 full-model seat error, House | about 8 | [F] |
| 538 full-model race error, Senate | about 7 | [F] |

### 6.2 Sampling versus systematic error

- Actual error is about twice the stated sampling error; the shared election-level bias (about 2 points of share for Senate and governor, 1.2 presidential) is about as large as sampling error and does not shrink when polls are averaged [F] Shirani-Mehr et al.
- My decomposition of polling-average error: cycle-wide (industry) component RMS about 2.8 to 3.5 on the margin for Senate, governor and presidential-state polls, against a race-specific SD of 4.5 to 5.2; for House district polls 2.9 against 7.4 [C].
- 538: industry-wide bias about 3.8 on the margin in competitive states [F]. Silver Bulletin: 3.8 average in the Trump presidential years [F].
- Direction is not predictable: 2012 and 2026 against Democrats; 2014, 2016, 2020, 2024 against Republicans; 2018 and 2022 neutral [F] Silver; [F] Pew.

### 6.3 Tails

- 538 (2024 presidential): Student's t, five degrees of freedom [F].
- FiftyPlusOne: Student's t with degrees of freedom equal to the number of training cycles (about ten); fat-tailed generic-ballot error added after 2020 [F].
- Silver Bulletin FLIPR: fat tails kept but "dialed down" from earlier years; value not published [F].
- Economist 2020: multivariate normal state and time structure in the technical note [F]; any t-distribution in later Economist models [NV].
- Empirical excess kurtosis of polling-average error: Senate 1.2 to 1.8, presidential state 0.4 to 0.6, governor 0.5 to 0.6 [C]. That is a t with roughly 7 to 15 degrees of freedom; five is the cautious choice.

### 6.4 Correlation between states and races

- About 0.2 to 0.3 on average between any two state polling-average errors in the same year (Senate 0.23, presidential 0.29, governor 0.32), 0.13 for House district polls [C]; 0.4 to 0.5 between offices in the same state [F] Shirani-Mehr.
- All the published models build this from a shared national term plus regional/demographic terms plus a race term (538: 3 / 2 / 2 / 2 / 6 for the House; 4.8 / 2.8 / 4.8 for the Senate) [F]. A single national term plus an independent race term reproduces the average correlation; regional terms mainly matter for the presidential electoral college.

### 6.5 Widening with time

- Square root of days remaining (FiftyPlusOne) [F].
- Generic ballot: margin of error 5.7 at about 285 days (correlation 0.53) [F] Silver; 2.8 at 190 days against 1.8 on the day (Economist, on the margin) [F]; expected movement 3 points over a cycle, 1.7 from 30 July [F] FiftyPlusOne.
- Presidential state margins: 12 points of movement over a campaign, 9 from 160 days, 6 from September [F] 538. A year out, polls miss by about 10.6 [S].
- Ratings lag: a toss-up seat rated 180 days out finished about 3 points toward the out-party on average [F] FiftyPlusOne.

---

## 7. Public data for a one-person model

| Need | Source | Status |
|-|-|-|
| Presidential results by congressional district, including 2024 on 2026 lines | The Downballot (formerly Daily Kos Elections): Google Sheets for 2024 on 2026 lines, 2020 and 2024 on 2024 lines, 2020 on 2022 lines, 2008 to 2020 on 2020 lines, and earlier; methodology document linked. Free; no licence stated; "© The Downballot, LLC". The sheets export as CSV (I downloaded six of them without logging in). 2026-lines sheet: https://docs.google.com/spreadsheets/d/1eZfaFI-c-PFOoKx1-zZA2MP0_dxRq_LVK0re3BOQqy0/ | [F] https://www.the-downballot.com/p/the-downballots-calculations-of-presidential |
| House, Senate, presidential results by seat/state with candidate ids, 1998 to 2024 (House also 1976 to 1982) | 538 election-results repository: election_results_house.csv, election_results_senate.csv, election_results_presidential.csv. Still downloadable from raw.githubusercontent.com on 26 Dec 2026; includes 2024; has `unopposed`, `winner`, `politician_id` (usable to infer incumbency). No 2026 results. | [F/C] https://github.com/fivethirtyeight/election-results |
| Same, longer history | MIT Election Data and Science Lab: U.S. House 1976 to 2024 by district; Senate and President by state (site lists 1976 to 2020; Dataverse reportedly has 1976 to 2024 versions); county presidential 2000 to 2024; precinct files 2016 to 2024. Hosted on Harvard Dataverse (CC0 per an aggregator [S]); the Dataverse API refused an anonymous scripted request, so download by hand. | [F] https://electionlab.mit.edu/data |
| Historical polls with results | 538 `pollster-ratings/raw_polls.csv`: 20,466 polls in the final 21 days of races from 1998 to 2023, with `margin_poll` and `margin_actual`, including generic ballot (House-G-US), House district, Senate, governor and presidential state and national polls. Repository still online, not marked archived, CC BY 4.0. Frozen: nothing for 2024 or 2026. | [F/C] https://github.com/fivethirtyeight/data/tree/master/pollster-ratings |
| 538 polls and averages after the March 2025 closure | Site redirects to abcnews.com/politics; old article URLs are dead; methodology pages for the 2024 models survive under abcnews.com/538/. Mirrors of some poll files exist on datahub.io [S] https://datahub.io/core/polls-us-presidential | [F] (redirects observed); [S] |
| Current polls | VoteHub polling API (beta): Senate, House, governor, generic ballot, approval; CC BY 4.0 per a third-party listing; pricing and limits not confirmed (site returned 403/404 to this tool) | [S] https://api.votehub.com , https://votehub.com/polls/api/ |
| Current polls and averages | Silver Bulletin (generic-ballot dataset back to 1994 mentioned; mostly paywalled) [S]; FiftyPlusOne / Strength In Numbers (uses "every publicly available poll"; download terms not found) [NV]; RealClearPolitics averages (pages 403 to this tool); Race to the WH [NV]; electoral-vote.com offers CSV downloads of the polls it uses [S] https://electoral-vote.com/evp2026/Info/data.html ; Wikipedia race pages carry aggregator tables [F] | mixed |
| Pollster quality | 538 `pollster-ratings-combined.csv` (frozen) [F]; Silver Bulletin ratings and VoteHub scorecard exist (Split Ticket uses the latter) [F] Argument URL; downloads [NV] | |
| Fundraising | FEC bulk data: candidate summary files back to 1979 to 1980, "House/Senate current campaigns" files 1995 to 1996 onward, CSV summaries 2007 to 2008 onward; OpenFEC API | [F] https://www.fec.gov/data/browse-data/?tab=bulk-data |
| Precinct results and boundaries (to recompute a district yourself) | VEST / UF Election Lab 2024 precinct files, some fee-for-service, some CC BY-NC-ND [S] https://election.lab.ufl.edu/precinct-data/ ; Redistricting Data Hub, free account [S] https://redistrictingdatahub.org ; Dave's Redistricting App district statistics export [NV]; NYT 2024 precinct map repository [S] https://github.com/nytimes/presidential-precinct-map-2024 | |
| Expert ratings | Cook, Sabato, Inside Elections; 270toWin and Wikipedia race pages tabulate them [F] | |
| Generic ballot history | raw_polls.csv (final three weeks only, to 2022) [C]; Wikipedia election pages for final aggregator values [F]; datahub mirror of 538's generic-ballot file [S] https://datahub.io/fivethirtyeight/congress-generic-ballot | |
| 2026 district-level results | Not in any file I downloaded; Cook's House vote tracker (403) and state certifications are the sources | [NV] |

For this project the cheapest complete set is: The Downballot sheets (lean on current lines), 538 election-results (history, incumbency), raw_polls.csv (error calibration), FEC summaries (optional), and the site's existing poll intake.

---

## 8. Minimal model and honest evaluation

Recommendations are mine; the evidence each rests on is cited by section.

### (a) House

1. Baseline per district = national environment + district presidential lean (2024 result on current lines minus the national 2024 margin, scaled by about 0.87) + incumbency (about +3 to +4.5 points of margin for the incumbent's party; half for first-termers; about 70% in a redrawn seat). Evidence: 2.1, 2.2, 1.5.
2. Where the seat was contested by both parties last time on the same lines, average that baseline with "last House margin + swing". This is the cheapest gain available: MAE 4.5 against 5.35 for uniform swing alone (2.2). Where it was not, use the baseline alone. That removes the two holes in the current model (redrawn seats and uncontested seats).
3. National environment = generic-ballot average, compared against an all-seats-contested House vote (2.3).
4. Seat polls: keep the W/(W+k) blend but with a large k. District polling averages have RMSE 6 to 8, worse than the structural baseline since 2020; 538 gave them 12% on average (2.1, 6.1).
5. Optional, high value for little work: expert ratings as an input (538 found they deserved about a third of the weight in the House; conversion table in 2.1). They stand in for fundraising and candidate quality. Fundraising itself is the next step after that.
6. Uncertainty by simulation: national error t(5) with SD about 4 on election day (wider earlier, section 6.5), plus an independent seat error with SD about 6 (5 if only 2020 to 2024 is trusted, 7 for redrawn or open seats). A state or regional term is a refinement.

### (b) Senate

Blend of state polling average and (national environment + 0.8 x state presidential lean + incumbency of about 6 to 8 points for an elected incumbent). Weight on polls about 60% with several polls, by the existing W/(W+k) form. Shared national error SD about 3 to 4.5 (the same draw as the House in a given simulation), state error SD about 5, t(5). Evidence: 4.2, 4.3. Fundamentals alone had RMSE 8.4, polls alone 6.1, the blend 5.1.

### (c) President

State margin = national margin + state lean from the last election (uniform swing), blended with state polls where they exist. Uniform swing's structural RMSE was 2.8 to 2.9 in 2020 and 2024 and 4.6 to 7.5 in 2012 and 2016 (5.4); state polls' was about 5.4. Error: national SD about 2.5 to 3 on election day, state SD about 3 to 4, t(5), with a shared draw across states (average correlation about 0.3). At 23 months out, national polls of hypothetical match-ups carry almost no information (5.3): show the uniform-swing map with a national SD of 6 or more, or say plainly that it is a baseline, not a forecast.

### How to evaluate it honestly

- Backtest 2018, 2020, 2022, 2024 and 2026 with only data available before each election (the generic-ballot average as published, lean from the previous presidential election on that cycle's lines). 2022 and 2026 test the redistricting path.
- Score against the current uniform-swing model as the baseline, on the same seats: MAE and RMSE of margins, share of winners right, Brier score and log loss of win probabilities, and a calibration table (of seats given 70 to 80%, how many were won).
- Check interval coverage for seat totals and for the national vote: does the 80% interval contain the result in about four of five cycles? 2026 is the stress test: point forecasts were 19 to 25 seats low, and a well-built model gave 255+ seats 10% (1.4).
- Published yardsticks: race-level House Brier 0.026 to 0.034 in 2026 and 0.029 over 2016 to 2024 (FiftyPlusOne); 96 to 97% of House races called; Senate Brier about 0.05; 538's polls-plus-fundamentals missed 4% of House and 7% of Senate winners (1.4, 2.1, 4.2).
- Known traps: five cycles is five observations of the national error, so do not tune the national SD to them; fit seat-level coefficients leave-one-cycle-out; do not score a model with the true national swing and then present it as forecast accuracy (my tables in 2.2, 4.2 and 5.4 do exactly that and are labelled as structural error only).

---

## What I could not find or verify

- A certified 2026 national House vote; Cook's final tracker figures (site blocks fetches). D +14.2 rests on Wikipedia plus a Cook snippet.
- Post-election reviews from Silver Bulletin, The Economist, Split Ticket, DDHQ, Cook, Sabato, Inside Elections, VoteHub and Race to the WH; final seat medians for Silver Bulletin and Split Ticket; any Race to the WH 2026 numbers.
- The New York Times estimate of the redistricting effect (R +4 to 7), seen only as cited on Wikipedia.
- RealClearPolitics and Axios polling post-mortems (403); the Kalshi working paper (429).
- 538's 2018 Lite/Classic/Deluxe methodology and review, its office-by-office polling error table, and its generic-ballot history articles: the site is gone and the Internet Archive is not reachable from this tool. Figures from them are snippet-only or from memory.
- Numeric state correlations and polling-error SDs in the Economist and Silver Bulletin presidential models; the full HDSR paper (403).
- Bafumi, Erikson and Wlezien's coefficients; Jacobson's and Gelman and King's exact incumbency figures by year; The Economist's House model write-up.
- Any published seat-by-seat scoring of plain uniform swing for the House, and any study of generic-ballot accuracy two years out. My own calculations fill the first gap and nothing fills the second.
- How uniform swing would have done seat by seat in 2026: no district-level 2026 results file was obtained.
- Download terms for FiftyPlusOne, Silver Bulletin and Race to the WH polling data; VoteHub API pricing; a Dave's Redistricting export of district presidential results.
- The 0.6-point Senate incumbency figure attributed to 538's 2024 Senate method looks wrong and should be re-read at the source.

---

## Appendix: data and method for the [C] figures

Files, all downloaded 26 Dec 2026 with a generic client string and no personal details:

- https://raw.githubusercontent.com/fivethirtyeight/data/master/pollster-ratings/raw_polls.csv (20,466 polls, 1998 to 2023)
- https://raw.githubusercontent.com/fivethirtyeight/election-results/main/election_results_house.csv , election_results_senate.csv , election_results_presidential.csv
- The Downballot sheets (CSV export) for 2012 presidential results on 2014 and 2016 lines, 2016 on 2018 and 2020 lines, 2020 on 2022 and 2024 lines; sheet ids are listed on https://www.the-downballot.com/p/the-downballots-calculations-of-presidential

Method notes:

- Polling error: Democrat-versus-Republican general-election polls only, even-year cycles; race-level error is the unweighted mean of all polls in the file for that race (all are within 21 days of the election) minus the actual margin. No pollster weighting, no house-effect or partisan-poll adjustment. "Implied average correlation" is the share of pooled error variance explained by cycle means, using races with three or more polls (all races for House districts).
- State uniform swing: state margin as a share of all votes cast; national margin from the sum of the 50 states and DC.
- House backtest: regular general elections, top Democrat and top Republican by votes, margin as a share of all votes; "contested" means both exist and the smaller has at least 5%; Louisiana excluded; incumbency inferred from whether the candidate won a House election in that state in the previous cycle (or a special election since); seats in states redrawn mid-decade (FL, NC, VA in 2016; PA in 2018; NC in 2020; AL, GA, LA, NC, NY in 2024) and all of 2022 are excluded from the uniform-swing arm; national presidential margins used to form lean: D +3.86 (2012), D +2.10 (2016), D +4.45 (2020).
- Senate test: Democrat-versus-Republican general elections 2012 to 2024 where both have at least 15%; lean from the most recent prior presidential election; incumbency means the candidate won a Senate election in that state within the previous six years (appointed senators count as open); polls matched by state and cycle where the state had one such race and three or more polls.
- Scripts and downloaded files are in the session scratchpad under `tools/`, `dl538/`, `dlres/` and `dldb/`. They were written quickly and have not been reviewed or tested beyond sanity checks against known results (for example, national presidential margins of D +3.9, +2.2, +4.4 and R +1.4 for 2012 to 2024).
