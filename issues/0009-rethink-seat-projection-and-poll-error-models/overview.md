# Stage 1: what the forecast models do today and what is wrong with them

Written 2026-12-26 from the code on `master` (`63489017`), the live database opened read-only, and the 0001/0003/0004 records. "Measured" means I ran it or the repo's own harness did; "suspected" means it follows from the code or the records but nothing here tests it. The analysis scripts are in the session scratchpad, not the repo.

## What the models do today

### Westminster

- **Poll average.** Every poll that ended in the last 60 days, its weight halving every 15 days. All pollster weights in the database are 1.0. Each poll contributes one reading per region and party from its regional crossbreak, and one national reading from its headline (`data/models/westminster/run_uns_model.py:884-1017`).
- **Swing.** For each of the 11 regions of Great Britain and each party: the crossbreak average minus the party's 2024 share in that region. The national swing is used only where a region has no crossbreak for a party (`run_uns_model.py:1203-1208`). Northern Ireland is frozen at 2024.
- **Seats.** The region's swing is added to every seat's 2024 share, negative shares are set to zero, the shares are rescaled to 100 and the largest wins (`run_uns_model.py:1288`). This single projection is the "central" one.
- **Uncertainty.** 10,000 simulated elections add a national polling error (SD 2.94 points for a party on 30%), a regional error (1.5, never fitted), regional sampling error, seat noise (4.9) and one swing-type factor shared by every party, drawn around zero with SD 0.38: 0 is flat swing, 1 is swing in proportion to the party's 2024 share (`data/models/support/monte_carlo.py:960,1040-1046`, `data/models/westminster/uncertainty_config.json`). It answers "if an election were held today"; nothing widens with time to the election.
- **Published.** The map, seat totals and trend chart show the central projection. The simulated means, ranges and probabilities sit behind an opt-in tickbox (0001 record, piece 7).

### US (House, Senate, President)

- One routine serves all three (`data/models/us/_common.py:2202`). The national swing for each party is the average poll figure minus the party's share at the baseline election (`_common.py:868-878`). It is added to every seat or state, negatives are set to zero, shares are rescaled, largest wins (`_common.py:1484-1491`). A seat with its own polls moves towards them with weight W/(W+1), W being its recency-weighted poll count.
- The nine Census divisions do nothing: no US poll row carries a region, so every division gets the national swing.
- No incumbency, no open-seat effect, no presidential lean, no redistricting adjustment, and no uncertainty of any kind.
- **Published.** Only the President forecast: a 2028 map for Vance v Newsom, last run 2026-08-17, Democrats 302 electoral votes to 236, from 17 national polls and one state poll. House and Senate export is switched off (`data/export/export_elections.py:144`); their 2028 models have not been run.

## What is wrong: Westminster, ranked by effect on what is published

| # | Problem | Evidence | Status |
|-|-|-|-|
| 1 | Swing is flat inside each region, but parties that fall lose roughly in proportion to how strong they were | Below | Measured |
| 2 | Landslide-sized misses in turning votes into seats are outside the simulated ranges | Below | Measured; cause partly suspected |
| 3 | The page shows two different answers | Below | Measured |
| 4 | The poll average depends on which pollsters happen to be in the window, and has two data faults | Below | Measured |
| 5 | Seat-level win probabilities are overconfident | In 2024, favourites given 95% or more lost 7.5–8.6% of the time (0001 methodology review) | Measured in the old record, not re-run |
| 6 | Scotland and Wales rest on crossbreaks of 100–200 people per poll, not on Scottish and Welsh polls | SNP range today is 14–37 seats | Suspected: no pre-election crossbreaks exist to score |
| 7 | Two error settings were never fitted | Regional error 1.5 is a guess; one swing-type factor is shared by all parties, which problem 1 contradicts | Measured that the shared factor is wrong; the regional scale is untested |
| 8 | It is a nowcast only | By design in 0001 | Design choice, not a defect |

**1. Flat swing inside regions.** Given the actual result in each region, I projected seats for six pairs of elections (1997→2001, 2005→2010, 2010→2015, 2015→2017, 2017→2019, 2019→2024) and counted seats given to the wrong party in total.

| Rule, fed the actual votes | Seats misallocated, six pairs | 2019→2024 alone |
|-|-|-|
| One swing for Great Britain | 232 | 144 |
| Separate swings for England, Scotland, Wales | 195 | 128 |
| 11 regions, flat swing (today's model) | 171 | 110 |
| 11 regions, falling parties lose in proportion, rising parties gain flat | 138 | 81 |
| 11 regions, every party in proportion | 209 | 135 |

Seat by seat inside regions, parties that collapsed lost in proportion to their strength: UKIP in 2017 (0.83 on a scale where 0 is flat and 1 is fully proportional), the Conservatives in 2024 (0.83), the Liberal Democrats in 2015 (0.43). Parties that rose gained evenly: Reform in 2024 (−0.07), Labour in 2017 (0.22). Today's crossbreaks show the same thing between regions: Labour's losses since 2024 are larger where it was stronger (slope 1.0 to 1.5 in every quarter of 2025–26), and Reform's gains are flat (about 0). (Stage 2 correction: part of this between-region pattern is an artefact. Poll breakdowns flatten regional differences, which looks like a party falling where it is strong; see [direction.md](direction.md), section 1.)

Effect on the published numbers, from the model's own poll inputs (my rebuild reproduces the stored seat totals exactly at four dates):

| Date | Published (flat) | Falling parties in proportion |
|-|-|-|
| 2025-11-15 (Reform 32, Labour 19) | Reform 361, Labour 120, Con 39 | Reform 405, Labour 73, Con 29 |
| 2026-06-01 (Reform 26, Labour 18) | Reform 288, Labour 132, SNP 38 | Reform 337, Labour 78, SNP 46 |
| 2026-12-22 (Labour 28, Con 23, Reform 21) | Labour 335, Reform 41, SNP 24 | Labour 321, Reform 47, SNP 40 |

**2. Landslide misses.** Even the best rule above gives Labour 359 seats in 2024 against 411 won. What is left is a pattern no swing rule has: in Conservative-held seats the runner-up did 3.5 points (Labour) or 4.8 points (Liberal Democrat) better than projected and the third party 2.3 worse, while Labour did 2.3 worse in its own seats. In the other five pairs these figures are within about a point. The repo's harness scores 12 of 20 party-by-election seat totals inside the 90% range given actual regional votes (`data/docs/westminster-uncertainty.md`); all eight misses are in 2010→2015 (three) and 2019→2024 (five). I tested a bonus for the party holding a marginal seat: it did not reduce the total error (138 to 139–178), so I dropped it.

**3. Two answers.** On 2026-12-22 the central projection gives Reform 41 seats and Labour 335; the simulation's median gives 69 and 311. On 2025-11-15 it was Reform 361 against 336. Against the past pairs, averaging over seat-level noise is slightly closer than the central count (134 against 141 seats misallocated over the four database pairs; 102 against 116 under the better rule).

**4. The poll average.**
- Three pollsters carry 83% of today's weight (More in Common 28%, Survation 28%, Find Out Now 27%). Their standing differences from other pollsters over the last year are large: Find Out Now has Labour 3.9 points lower and the Greens 4.3 higher; More in Common has the Conservatives 3.5 higher and the Greens 3.3 lower. Nothing corrects for this, so the average moves when the mix in the window changes. The 0001 record found the same date gave Labour 317, 354 or 358 seats depending only on the window.
- 49 of YouGov's 50 polls in the last year have regional rows but no national row, so YouGov shapes the seats but is missing from the national average and the poll tracker.
- BMG's national rows sum to 85 on average while its regional rows sum to 98, so its national figures look like they include undecided voters. The cause is unverified.
- Crossbreaks add back up to their own headline within half a point for the main pollsters (Reform +0.3, Labour −0.4), so the gap between seats and headline from this source is small.

## What is wrong: US, ranked the same way

| # | Problem | Evidence | Status |
|-|-|-|-|
| 1 | No uncertainty at all; the one published forecast is a single map from 17 polls of one hypothetical pairing, 27 months before the election | Code; export files | Measured |
| 2 | The House model missed the 2026 result by 15 seats | Below | Measured |
| 3 | The Senate model starts from the wrong baseline | Below | Measured |
| 4 | No incumbency or open-seat term, and swing was not uniform | Below | Measured |
| 5 | Poll handling: raw poll figures that leave out undecided voters are compared with shares of votes cast; third-party and independent shares carry over from the baseline; unopposed seats enter at a nominal 100 votes; the House national figure is an average of other people's averages | `_common.py:806-816`, `:1484-1491`; subagent code map | From code, spot-checked |
| 6 | The 2028 runs are not ready: House district polls are stored on the old map so the model cannot see them; polls are not filtered by cycle; the Senate swing reference mixes 2022 and 2026 baselines | `data/docs/us-results.md` ("2028 model run: before you start"); subagent code map | From code and docs, not checked against the database |

**2. House 2026.** The final run (2026-11-01) gave Democrats 245 seats; they won 260. 29 seats were called wrong, 16 of them in the nine states redrawn for 2026, where the model was still on the old map. In the 242 seats contested by both parties in 2024 and 2026 and not redrawn, the real swing in the two-party margin averaged 14.2 points and the model's 11.8. Seat-by-seat scatter around a uniform swing was 6.4 points (SD). A uniform swing with the true national figure would still have called 12 of those 242 wrong, the same as the model.

**3. Senate.** The final run gave Democrats 20 of 35 seats; they won 22 (Mississippi and South Carolina were the misses). The model's baseline is each state's previous Senate race. Predicting 2024 and 2026 state margins three ways, allowing each the true national swing:

| Baseline | 2024 error (SD, points) | 2026 error |
|-|-|-|
| Previous Senate race (today's model) | 9.4 | 7.0 |
| State's lean at the last presidential election | 6.4 | 6.6 |
| Half and half | 6.0 | 5.9 |

**4. Incumbency and uniformity.** In 2018→2020 and 2022→2024, seats where the sitting member did not stand again swung 5.4 and 5.9 points against the party holding them, relative to the rest. In 2026, seats Republicans had won by ten points or more in 2024 swung about 17 points; the rest swung about 12.

**President.** Uniform swing from the last result has worked well recently: state scatter was 2.5 points in 2024 and 2.9 in 2020 (6.1 in 2016). The weakness is the input, not the swing.

**Holyrood, for comparison.** The last prediction before the May 2026 election gave SNP 60, Labour 18, Conservative 14, Green 13, Reform 12, Liberal Democrat 11; the result was 58, 17, 12, 15, 17, 10. Seven seats misallocated of 129, the largest miss being Reform (12 predicted, 17 won). (Stage 2 correction: this was an import fault, not a polling miss. In 26 stored polls from the last five weeks, Reform's figure sits under the Alba Party; see [direction.md](direction.md), section 12.)

## The old leads, checked

| Lead from the old records | Finding |
|-|-|
| 12 of 20 seat-total checks inside the 90% range | Stands (repo harness). Three of the twelve hits are the DUP, and the fifth 2024 cell is Others. For the two leading parties it is 4 of 8 |
| Three attempts at a shared conversion term reached 15, 15, 14 | Stands. All three widened the ranges and left the central projection alone; the extra hits came only from wider ranges |
| 2024 Labour range 322–358 against 411, read as bias not spread | Supported. Changing the swing rule moves the 2024 centre by 26 seats; the rest is a one-directional pattern |
| US error scales not identifiable | Still true for splitting state from race error in the Senate. The 2026 results now give a second cycle, and were never scored until today |
| The 17 of 20 gate | No derivation is recorded. Not justified afresh; stage 2 proposes a replacement |
| Why regional swing | No reason is recorded and no test against national swing was ever run. It was the existing model, kept so point estimates did not change |

## What I could not verify

- Whether crossbreak-based regional swings match real results: the database has no polls from before the 2024 election.
- Any landslide before 2024: the fixture has no 1992→1997 pair, so the 2024 pattern rests on one election.
- The US points marked "from code" against the database's contents.
- The 2026 US results are the New York Times / AP figures in the database, marked provisional until certified.
