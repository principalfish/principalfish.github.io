# MRP for the Westminster forecast: should the site build one?

Research date 2026-12-28. Read-only. Markers: **[V]** verified in this session (link, file or test), **[N]** taken from the issue's existing research notes (`analysis/notes/research-uk.md`, not re-fetched), **[I]** my inference, **[R]** recollection I could not re-verify today, **[NF]** looked for and not found.

## Answer

Do not build a full MRP as the engine of the page. Do the cheapest relative first: show published MRP seat tables as a separate, clearly labelled comparison (console first, page second), and use them as a standing benchmark for the swing rule. Keep one medium-sized experiment in reserve: a backtest of a simplified, area-level model on the free British Election Study (BES) panel, which is the only honest way to find out whether a home-built MRP-type "seat pattern" would beat the current rule.

The earlier verdict ("not possible without raw data", direction.md section 4) is wrong as stated, but its practical conclusion mostly survives:

- Raw respondent-level data with constituency **does** exist free: the BES internet panel, about 30,000 respondents a wave [V].
- But it is refreshed about **once a year** and released about four months after fieldwork [V]. Three waves exist since the 2024 election. It cannot drive a nowcast that changes with each day's polls.
- Fresh data on demand costs money every time (thousands of pounds per refresh) [V prices, I total].
- The record does not show MRP reliably beating a good swing rule on seat totals; it shows large gains in realignment elections, none in 2019, and very large disagreement between MRPs given the same election [N].

## 1. What MRP needs, in plain words

MRP is two steps.

1. **Regression.** Take a big survey where you know each respondent's vote intention, their characteristics (age, sex, education, past vote, sometimes ethnicity, tenure) and their constituency. Fit a model of "what kind of person, in what kind of place, votes for whom". The "multilevel" part lets small groups and small areas borrow strength from similar ones. Constituency-level predictors (last result, share of graduates, Leave vote and so on) do most of the work: Hanretty, Lauderdale and Vivyan found most of the improvement over raw estimates comes from constituency-level predictors, with individual predictors plus post-stratification mainly correcting an unrepresentative sample [V, abstract via search: https://www.cambridge.org/core/product/60701055350642BFA9BD5FF6EE469BC2].
2. **Post-stratification.** Count how many people of each type live in each constituency (the "frame", from the census), apply the model's prediction to each type, and add up.

What a credible UK one uses:

| Ingredient | Typical |
|-|-|
| Sample | 2024 finals ran 13,556 to 42,758; YouGov 2019 used 105,612 [N]. Since 2024: 5,444 to 45,335 [V, Wikipedia poll list]. Hanretty: more than 20,000 for the full model [N]. Electoral Calculus claims about 5,000 is enough for its regression variant and publishes on about 5,500 [N] |
| Respondent fields | Vote intention, turnout likelihood, age, sex, highest qualification, past vote (2024, often 2019 and EU referendum), constituency (from postcode). The Economist's 2024 model: age, sex, ethnic group, highest qualification, constituency, voting history, 16 million cells [V: https://awesome.ecosyste.ms/projects/github.com%2Ftheeconomist%2Fbritain-mrp-2024-estimates] |
| Constituency predictors | 2024 result by party, census demographics, region, sometimes local and devolved election results (More in Common includes English locals and the 2026 Scottish and Welsh results but not by-elections [V: https://www.moreincommon.org.uk/research/the-final-mrp-of-keir-starmers-premiership/]) |
| Frame | Census 2021 (England, Wales, NI) and 2022 (Scotland) joint counts per 2024 constituency, extended with past vote, which the census does not record, by a second model or by raking to the 2024 result |
| After the model | Turnout model, tactical-voting adjustment, and since 2024 a correction for flattening ("unwinding" at YouGov, "regradienting" at Focaldata) [N] |

Survation's 2024 model had just under 10,000 parameters [V: https://www.chrishanretty.co.uk/posts/changing_consty_fx/].

## 2. Where respondent-level data could come from

| Source | Access and cost | Size | Refresh | Lag | Geography | Publish results? |
|-|-|-|-|-|-|-|
| BES internet panel (YouGov fieldwork) | Free; registration on the BES site or UK Data Service (SN 8202) [V via ESRC review, UKDS record] | Wave 30: 30,342; wave 31: 31,392 [V] | About yearly since the election: W29 post-election 2024, W30 2 to 22 May 2025, W31 8 May to 3 June 2026 [V] | W30 fielded May 2025, released Sept 2025: about 4 months [V] | Constituency: Hanretty sums BES responses per constituency and wave [V]. A Dec 2025 patch "corrected ethnicity and geographic variables" [V]. That the variable is on 2024 boundaries is [I]. GB only, no Northern Ireland [V] | Almost certainly yes for derived estimates with citation: ESRC describes it as open, used by media "for forecasting models" and by commercial pollsters for MRP [V: ESRC review, Sept 2026]. Exact licence wording [NF]: the BES site refused automated fetches |
| UK Data Service generally | Same BES files under the End User Licence. No other large, current, constituency-coded voting-intention file found [NF]. Scottish and Welsh Election Studies are also there (YouGov panel) [V] | | Election-time | Months | | EUL terms not read [NF]; my recollection is non-commercial use, cite, no redistribution of microdata [R] |
| Pollsters' published tables | Free | 1,000 to 2,500 a poll | Daily to weekly | Days | Region only, one crossbreak at a time. No respondent rows, no constituency. YouGov's MRP releases publish constituency **estimates** and an unweighted baseline PDF, not respondents [V] | n/a: not usable for a true MRP |
| Open MRP releases | The Economist/WeThink 2024: constituency estimates only (18,595 respondents, not released) [V]. Hanretty's 2020 tutorial has replication data and a previously published frame (https://doi.org/10.7910/DVN/IPPPNU) on pre-2024 boundaries [V link, contents not opened]. His simplified BES model code is a public gist [V] | | | | | |
| Buying a sample | Find Out Now public price list: representative omnibus £500 for the first question and £250 for each further one per 2,000 respondents; sample-only "from £1.50 per interview" [V: https://findoutnow.co.uk/pricing/]. Yonder £285 to £340 and Opinium £250 per question per 2,000 [V via search]. A 5,000 to 10,000 MRP-grade sample is therefore roughly £5,000 to £15,000 a time [I]. Whether respondent rows with constituency are handed over [NF]; MRP products are priced on request | As bought | As paid for | Days | Postcode to constituency if the vendor supplies it | By contract; BPC rules would apply to the pollster, not the site |

Bottom line: only the BES is free, and its timing makes it a calibration source, not a live feed. No free source gives fresh respondent rows more than once a year.

## 3. The post-stratification frame

All the official ingredients are free and openly licensed; the work is in joining them.

- **England and Wales.** ONS added "post-2019 Westminster parliamentary constituencies" (the boundaries first used in 2024) to Census 2021, including the "create a custom dataset" tool, on 28 Nov 2023 [V: https://www.ons.gov.uk/releases/post2019westminsterparliamentaryconstituenciesandseneddelectoralregionsdataenglandandwalescensus2021]. That tool builds multivariate tables (age by sex by qualification and so on); the Commons Library uses it for its constituency dashboard [V]. Large joint tables hit disclosure limits, so a 4- or 5-way table per seat usually has to be completed by raking [R].
- **Scotland.** Census 2022 flexible table builder combines variables; release 2 goes down to data zone; NRS publishes an output-area to UK Parliamentary Constituency 2024 lookup, and the UK Data Service lists Scottish tables at "United Kingdom Parliamentary Constituency 2024" level [V via search]. Whether the builder offers the 2024 constituency directly for multivariate tables [NF].
- **Northern Ireland.** NISRA's flexible table builder had constituency geography added in 2023 [V via search snippet]. But the BES and every published MRP are GB only, so an MRP could not cover the 18 NI seats anyway.
- **Microdata.** Census 2021 public teaching sample: 1%, 604,351 people, open. Safeguarded 5% samples: UK Data Service End User Licence, region or grouped-authority geography. Secure samples: accredited researchers only [V via search]. Use: learn the joint pattern from microdata, then rake it to each constituency's published margins.
- **Ready-made.** "2024 UK General Election Census constituency summaries" (University of Bristol, Harvard Dataverse, method on GitHub) covers all 632 GB seats [V via search; page itself refused fetch, licence not seen].
- **2024 result.** Already in the site's database. The Commons Library publishes it under the Open Parliament Licence [R].
- **Licences.** ONS, NRS and NISRA outputs are Open Government Licence [R, standard].

How the joint table would be built: (1) pull constituency margins and whatever 2- and 3-way tables disclosure control allows; (2) take the joint structure from the microdata sample for the seat's region; (3) iterative proportional fitting so each seat's table matches its margins; (4) add past vote by modelling 2024 vote given demographics on the BES and raking to the seat's actual 2024 result and turnout. Step 4 is where houses differ most and where much of the between-MRP disagreement is thought to arise [I]. A one-off job of a few days to a couple of weeks for one person; it then lasts until the next census or boundary review [I].

## 4. Track record

All from the issue's notes unless marked; sources are listed there and repeated at the end.

- **2017.** YouGov's MRP: Con 302, Lab 269 against 318 and 262; 93% of seats right; the only forecast showing a lost majority. Ashcroft's MRP still had Con 357, so "only as good as its data".
- **2019.** YouGov's final MRP (105,612 interviews): Con 339, Lab 231 against 365 and 203. That was worse than uniform swing from the poll average (Con 345, Lab 224). Fisher, Kenny and Shorrocks: simple uniform-change models "performed best on average across the campaign".
- **2024.** MRP average Con 101, Lab 441, LD 62 against 121, 412, 72. Uniform swing on the final polls had Con 206. Spread between MRPs: Lab 420 to 516, Con 53 to 126. Best seat totals went to a non-MRP (Britain Predicts). Wrong-winner seats: YouGov 53, Focaldata 80, More in Common 83, Survation 100, Savanta 134. Given the **true** national shares, Hanretty's Survation model has constituency share error 5.08 against 7.07 for uniform swing, but uniform swing was better for Greens, Plaid and SNP.
- **2026 devolved.** YouGov's Senedd MRP was exact on most parties. At Holyrood, YouGov was "roughly as accurate as swing-based seat projections" and every other MRP was no better than the weakest projection site (Kelly, "MRPs: a false dawn").
- **Flattening.** MRPs overstate parties where they are weak and understate them where strong. Focaldata named it "attenuation bias"; Hanretty saw it in Survation's model; YouGov's "unwinding" is a hand-set correction for it. So the feature that most affects seats in a collapse, how proportional the swing is, is in practice a modeller's choice, not something the survey settles.
- **Timing.** Hanretty shows on BES waves that the same model gives much more proportional patterns mid-term and moves towards uniform as an election nears (Lib Dem coefficient about 0.33 in Feb 2014 against 1.0 for uniform swing) [V: https://www.chrishanretty.co.uk/posts/changing_consty_fx/]. A mid-term MRP is a snapshot whose seat pattern is known to drift.

**My own test [V], `mrp_vs_swing.py` on YouGov's Sept 2026 constituency table (632 seats) against the 2024 result in the database, with each swing rule given the MRP's own regional shares:**

| Rule at the MRP's regional shares | Lab | Con | Reform | LD | Seats with a different winner from the MRP (of 626) |
|-|-|-|-|-|-|
| YouGov MRP itself | 239 | 130 | 122 | 71 | |
| Flat swing | 261 | 152 | 85 | 74 | 115 |
| Approximation of the site's rule | 234 | 153 | 101 | 74 | 99 |
| Fully proportional for fallers | 235 | 143 | 107 | 75 | 83 |

- Within regions the MRP's Labour loss is fully proportional (fraction 1.02), the Conservative loss more than proportional (1.47), and Reform's gain is slightly larger where it was weaker (−0.21). The spread of Labour's share across seats shrinks from 13.9 points in 2024 to 10.5 in the MRP; flat swing would leave 12.9.
- So even with identical regional votes, an MRP and a swing rule name a different winner in roughly one seat in six, while party totals differ by up to 37 seats (Reform under flat swing) and as little as 4 (Labour under proportional).
- Limits: one release from one house; whole-number shares in the file; my copy of the site's rule works on regional loss only; about 8 seats go to "Other" under the swing rules because I held independents at their 2024 share. It shows how far apart the two kinds of model are, not which is right. The compression is exactly what attenuation would produce, and equally what real proportional loss would produce.

## 5. Cheaper relatives

### 5a. Published MRP seat tables

Who publishes, since the election [V, from the Wikipedia poll list unless marked; about 22 MRPs listed across 2025 and 2026, about 12 of them in 2026]:

| Publisher | Releases | Sample | Format | Reuse terms |
|-|-|-|-|-|
| YouGov | Three: June 2025, Sept 2025, Sept 2026 | 11,500 to 16,758 | CSV of 632 seats with share and low/high per party and winner [V, downloaded] | CC BY-NC 4.0 with required attribution; non-commercial use including personal blogs allowed; derivatives under the same licence; no commercial datasets [V: https://yougov.com/en-gb/about/terms/public-data-license] |
| More in Common | About seven, latest fieldwork 5 Nov to 15 Dec 2026 | 11,282 to 19,520 | Excel data tables linked from each article [V] | "All rights reserved", no stated terms [V]: needs permission |
| Find Out Now / Electoral Calculus | About seven, several commissioned (PLMR, others) | 5,444 to 10,684 | Web pages; no download seen on the home page [V] | None stated [NF]; clients may hold rights |
| Survation (38 Degrees) | Two | about 8,100 to 8,500 | Not checked | [NF] |
| Focaldata, Stack Data, Convergent | One each | 9,301 to 45,335 | Not checked | [NF] |

- Frequency: roughly one MRP a month across all houses in 2026, but bunched (five in Aug to Oct 2026) and each house only two to four times a year.
- An aggregator, election2029.uk, shows 17 providers' projections by individual permission and states "Data providers retain all rights" and that inclusion "does not imply that the data may be further reproduced" [V: https://election2029.uk/providers]. So permission is obtainable, and is needed.
- Precedents for blending: The Economist 2024, Fisher's combined forecast, &Elections [N].

Two uses:

1. **Separate view (recommended).** A small table on the page or console: "Latest published MRPs" with date, sample, seat totals and the site's own figure for the same date. Totals alone are facts and can be quoted with a link; no seat data needed. Small job. It also answers the reader's obvious question ("why does YouGov say something different?").
2. **Blend into the seat projection.** Take each MRP's seat-level departure from the site's rule at the same regional shares, average across houses, decay with age, add to the projection. Medium to large, and I advise against it for now: the houses disagree by 50 or more seats a party, the freshest table is often months old in a fast-moving parliament (Reform went from 27% to 22% in YouGov's own MRPs within a year [N]), the seat pattern depends on each house's flattening correction, there is no way to backtest it before the next election, and the terms are restrictive for derived data.

### 5b. MRP-like models on published crossbreaks

- **What published tables allow.** Region, age, sex, 2024 vote, sometimes education and social grade, each as a one-way break. No constituency, no joint cells.
- **Past-vote post-stratification.** Pool the "2024 vote by current intention" tables, by region where samples allow, and apply the flows to each seat's 2024 result. This is post-stratifying on the one characteristic known exactly for every seat. But a single flow table applied everywhere is arithmetically a fully proportional loss for every falling party with gains shared out by where the losers were [I]. The issue's own evidence says falling parties average about 0.58 proportional, so this would overshoot unless damped, at which point it is the current rule with a better-informed "who gains" step. It belongs with the transition-model work the other researchers cover; I flag it only as the nearest thing to MRP that the present data supports.
- **Demographic post-stratification from crossbreaks** (age, education margins per seat from the census). Possible, and the literature has methods for margins-only frames (Leemann and Wasserfallen's synthetic post-stratification [R]; "Bounding MrP", arXiv 2610.16726 [V exists, not read]). But with no constituency in the survey data all seat variation comes from demographics, which is a weaker predictor than the last result, and the crossbreak cells are small and weighted to national targets [N]. Not worth building on its own.
- **Multilevel regression on area results.** There is no current seat-level outcome to regress on between elections except by-elections and local elections. More in Common feeds local and devolved results into its MRP [V]. A model of swing on census variables fitted to past election pairs is the "demographic regression" already listed in direction.md and is for the other researchers.

### 5c. The one home-built relative worth testing: an area-level BES model

Hanretty's simplified model is the template: per constituency and wave, count BES respondents by vote intention; regress on the seat's previous shares; multinomial; 40 parameters instead of 10,000; code public [V]. Extended with a handful of census predictors and region, it yields per-seat estimates and, more usefully, a measured answer to "how proportional is the swing right now, by party" with an uncertainty attached.

- **What it could improve.** It would replace the fixed thresholds (flat to 10%, proportional from 40%) with a value measured on 30,000 people, once a year, and would give a data-based centre and spread for the simulation's proportionality draw.
- **Backtest available.** BES waves exist before 2015, 2017, 2019 and 2024 at about 30,000 each [V N for W27: 30,445], so the model can be scored against results on the day, at the actual votes, exactly as the owner judges the current rule. Four elections is thin, and Hanretty's finding that the pattern drifts towards uniform as polling day nears means a May wave may mislead about an election years away. That drift is itself measurable on the 31 waves.
- **Size.** Medium for the backtest (data wrangling across boundary sets is the bulk), small to add if it wins.

## 6. Running it

| Question | Answer |
|-|-|
| Hardware | An ordinary PC is enough for all options here |
| Tools | R with brms or rstanarm (Stan) is the standard; Python options are PyMC, NumPyro or cmdstanpy. The site is Python, so a Stan or PyMC model called from Python avoids a second language [I] |
| Full MRP fit time | "Takes hours to run" for more than 20,000 respondents (Hanretty) [N]. A forum report of a 40,000-respondent brms MRP not finishing in 12 hours shows how badly a naive specification can go [V: https://discourse.mc-stan.org/t/brms-sampling-speed-errors-in-multi-level-model/9115]. Expect several hours to overnight per fit for a multi-party model with 632 seat effects, minutes for approximate fits [I] |
| Area-level BES model | Minutes [I from 40 parameters and 632 rows] |
| Hours per refresh | Full MRP: a day of the owner's time per wave once built (download, recode, fit, check, export) [I]. Published-table view: 10 to 20 minutes per release to enter totals |
| Every past date? | No. Respondent data exists for three dates since July 2024. A daily history is only possible as a hybrid: seat pattern from the latest wave, level from the polls. Published MRPs exist for about 22 dates, none before Dec 2024 |
| Upkeep | Full MRP: frame rebuild at each boundary change or census, recoding each BES wave's variables, model checks, turnout and tactical adjustments, and a flattening correction that needs a judgement call each time. That is a second model to maintain alongside the existing one |

## Options ranked

| Rank | Option | Improves | Evidence | Data | Size | Main risk |
|-|-|-|-|-|-|-|
| 1 | Published MRP totals as a separate comparison (console, then page) | Context and a standing external check; no change to the model | MRPs differ from swing rules in about one seat in six at the same votes [V test]; houses differ by 50+ seats [N] | Free; totals are quotable facts; seat files need attention to terms | Small | Readers treat it as a rival forecast; manual upkeep lapses |
| 2 | Backtest an area-level BES model, adopt only if it wins | A measured, yearly value for how proportional the swing is, per party | Hanretty's simplified model [V]; BES waves before four elections | Free with registration; licence wording to confirm | Medium | Four elections; mid-term pattern drifts; may show no gain |
| 3 | Blend published MRP seat patterns into the projection | Individual seat calls | Economist and &Elections do it [N]; no backtest possible | YouGov CC BY-NC; others need permission | Medium to large | Stale tables, house disagreement, licence, untestable |
| 4 | Full MRP on BES as a yearly "anchor", polls moving the level | A second, independent seat pattern | 2017 and 2024 MRP wins; 2019 and Holyrood 2026 no win [N] | Free | Large, plus permanent upkeep | Flattening correction is a judgement; one refresh a year; GB only |
| 5 | Full MRP on bought samples | A true live MRP | As 4 | £5,000 to £15,000 per refresh [I] | Large | Cost; no budget |

## What would change my mind

- **Towards building (option 4):** the option 2 backtest shows a clear gain at the actual votes in at least three of the four elections; or the BES moves to quarterly waves with fast release (the Sept 2026 ESRC review records users asking for more timely data and continuous collection [V]); or a pollster releases respondent-level MRP data openly.
- **Towards blending (option 3):** the published MRPs converge on one seat pattern for two or three rounds running, and at least YouGov and More in Common confirm reuse terms for derived seat data.
- **Towards doing nothing:** permission for even totals is refused (unlikely), or the owner would rather the page stay one model with no outside figures.

## Sources

Verified this session:
- ESRC, Review of ESRC's Elections Portfolio, Sept 2026: https://www.ukri.org/wp-content/uploads/2026/09/ESRC-24092026-Elections_Review_Key_Finding.pdf
- BES wave 30 and 31 details (via search of the BES site and UKDS codebook): https://www.britishelectionstudy.com/data-objects/panel-study-data/ , https://doc.ukdataservice.ac.uk/doc/8202/mrdoc/pdf/8202_bes_waves_1-30_documentation.pdf , https://www.britishelectionstudy.com/uncategorized/release-note-for-wave-31-of-the-british-election-study-internet-panel/
- UK Data Service record SN 8202: https://datacatalogue.ukdataservice.ac.uk/studies/study/8202
- Hanretty, "Why is the MRP so variable when the uniform national swing is so predictable?", 13 Apr 2024: https://www.chrishanretty.co.uk/posts/changing_consty_fx/ ; code https://gist.github.com/chrishanretty/9d6599a819a892103683104b118cf987
- Hanretty, "Why wait for Survation?", 3 Jul 2024: https://chrishanretty.co.uk/posts/why_wait_for_survation
- Hanretty 2020 tutorial and replication data: https://chrishanretty.co.uk/pubs/10.1177_1478929919864773/index.html , https://doi.org/10.7910/DVN/IPPPNU
- Hanretty, Lauderdale, Vivyan 2018: https://www.cambridge.org/core/product/60701055350642BFA9BD5FF6EE469BC2
- YouGov MRP, 24 Sept 2026, and its CSV: https://yougov.com/en-gb/articles/55618-yougov-mrp-shows-labour-would-be-the-largest-party-in-a-hung-parliament-were-an-election-held-tomorrow
- YouGov public data licence: https://yougov.com/en-gb/about/terms/public-data-license
- More in Common MRP, 19 Jul 2026: https://www.moreincommon.org.uk/research/the-final-mrp-of-keir-starmers-premiership/
- Electoral Calculus home page: https://www.electoralcalculus.co.uk/homepage.html
- election2029.uk providers: https://election2029.uk/providers
- Wikipedia poll list (MRP rows): https://en.wikipedia.org/wiki/Opinion_polling_for_the_next_United_Kingdom_general_election
- The Economist 2024 MRP estimates: https://github.com/theeconomist/britain-mrp-2024-estimates (read via https://awesome.ecosyste.ms/projects/github.com%2Ftheeconomist%2Fbritain-mrp-2024-estimates)
- Find Out Now prices: https://findoutnow.co.uk/pricing/
- ONS census data for post-2019 constituencies: https://www.ons.gov.uk/releases/post2019westminsterparliamentaryconstituenciesandseneddelectoralregionsdataenglandandwalescensus2021
- Scotland's Census flexible table builder: https://www.scotlandscensus.gov.uk/scotlands-census-2022-flexible-table-builder ; NISRA updates: https://nisra.gov.uk/ftb-updates
- Census 2021 microdata: https://www.ons.gov.uk/census/aboutcensus/censusproducts/microdatasamples
- Bristol census constituency summaries: https://research-information.bris.ac.uk/en/datasets/2024-uk-general-election-census-constituency-summaries/
- Stan forum, slow brms MRP: https://discourse.mc-stan.org/t/brms-sampling-speed-errors-in-multi-level-model/9115

From the issue's notes (not re-fetched): BPC list of final 2024 MRPs https://www.britishpollingcouncil.org/?p=1214 ; Apogee leaderboard https://inglesp.github.io/apogee/leaderboard ; Rosenbaum https://rosenbaum.org.uk/?p=635 ; Hanretty's Survation post-mortem https://www.britishpollingcouncil.org/wordpress/wp-content/uploads/2025/04/ge24-survation-mrp-postmortem.pdf ; Elections Etc 2017, 2019 and 2024 reviews https://electionsetc.com/2019/11/20/how-did-the-election-forecasts-do-in-2017/ , https://electionsetc.com/2024/05/29/how-did-the-election-forecasts-do-in-2019/ , https://electionsetc.com/2024/07/03/sixth-and-final-combined-forecast-for-the-2024-general-election/ ; YouGov and Focaldata 2024 reviews https://yougov.com/en-gb/articles/51186-a-summary-of-yougovs-review-into-our-2024-general-election-performance , https://www.focaldata.com/blog/review-into-our-performance-at-the-2024-uk-general-election ; Kelly, "MRPs: a false dawn" https://www.electionanalysis.uk/?p=4176 ; Electoral Calculus on sample size https://www.electoralcalculus.co.uk/blogs/ec_pred_regress_20191130.html ; &Elections method https://andelections.substack.com/p/and-elections-the-methodology

## Not verified

- The BES licence wording, and that its constituency variable is on 2024 boundaries. The BES site returned 403 to every fetch; the UKDS record page rendered empty.
- The UK Data Service End User Licence text.
- Wave 31's release date, so the four-month lag rests on wave 30 alone.
- Which year a few rows of the Wikipedia MRP list belong to (the extract dropped years), so "about 22" and the per-house counts are approximate.
- Reuse terms for Electoral Calculus, Survation, Focaldata and More in Common seat data.
- Whether any vendor hands over respondent rows with constituency, and at what price; Prolific pricing.
- Whether Scotland's table builder offers 2024 constituencies for multivariate tables; the Bristol dataset's licence.
- Hanretty's tutorial text (PDF unreadable here): the frame and software details for it are not quoted.
- Fit times for a full model are estimates, not measurements.

## Files

- `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/research/mrp/mrp_vs_swing.py`: the test in section 4 (database opened read-only).
- `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/research/mrp/dl_yougov/yougov_mrp_2609.csv`: YouGov's file, CC BY-NC, kept for the test only.
- `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/research/mrp/pdftxt.py`: a throwaway PDF text helper.
