# Digest of the old poll-error / uncertainty planning records

Written 2026-12-26 from a read-only pass over the planner worktree. Nothing in the repo, the planner branch or the live DB was changed.

## Path shorthands (all under `/home/philiph/workspace/principalfish.github.io/.planner/issues/`)

| Tag | Path |
|-|-|
| I1 | `0001-poll-errors-simulation/` |
| MR | `0001-poll-errors-simulation/threads/reviews/poll-errors-simulation-20261026-134d1fc4-uncertainty-methodology/review.md` |
| RES | `0001-poll-errors-simulation/threads/reviews/poll-errors-simulation-20261026-134d1fc4-uncertainty-methodology/checks/results/` |
| CHK | `0001-poll-errors-simulation/threads/reviews/poll-errors-simulation-20261026-134d1fc4-uncertainty-methodology/checks/` |
| FR | `0001-poll-errors-simulation/threads/reviews/poll-errors-simulation-20261026-134d1fc4-full/review.md` |
| FX | `0001-poll-errors-simulation/threads/fix-poll-errors-simulation-review-findings/` |
| WM | `0001-poll-errors-simulation/threads/add-monte-carlo-uncertainty-to-westminster-projection/` |
| US | `0001-poll-errors-simulation/threads/add-us-election-uncertainty-and-overall-poll-trackers/` |
| AN | `0001-poll-errors-simulation/threads/anchor-us-senate-swings-to-matching-house-national-baselines/` |
| I3 | `0003-refine-westminster-and-us-poll-error-models/` |
| I4 | `0004-us-poll-errors-uncertainty/` |

`GIT44` means a file read from commit `44dd8336` (in master's history, removed from master's tree), not from the planner records: `git show 44dd8336:data/models/westminster/<file>`. Used only in the appendix and where marked.

## 0. State of the three issues (read this first)

- **0001: done.** `I1/meta.json:6,13` (state done, 2026-11-08 15:05). Westminster uncertainty shipped as built, UK only, behind a "Show with modelled uncertainty" tickbox with a beta note (`I1/issue.md:5`, `I1/plan.md:190-206,398`). `I1/resume.md:9` still says "PR #74 is open; merging is Phil's" (stale; `I3/resume.md:9` records the merge on 2026-11-08).
- **0003: dropped 2026-12-26, replaced by issue 0009.** `I3/resume.md:3`, `I3/meta.json` (state `dropped`). Nothing was built ("Nothing has been built here yet", `I3/resume.md:9`). Only Piece 1 (choose 2a's direction) was done.
- **0004: dropped 2026-12-26, replaced by issue 0009.** `I4/plan.md:3`. It was a holding plan, "draft, not approved", "nothing is scheduled" (`I4/plan.md:1,5`).
- **Where the removed code and reports live.** Commit `44dd8336` holds the offline conversion experiment, the 1997–2010 historical fixture, both experiment reports and all the US uncertainty code (`I3/resume.md:3`, `I4/issue.md:13`). Removed from master by `5a96e52c` (US) and `39610fb9` (experiment) (`I1/plan.md:217-218`).
- **Shipped Westminster config** (calibration of 2026-10; hash `730a3349d3836bc6`): σ_nat 2.94, σ_seat 4.90, σ_λ 0.38, σ_reg 1.5 (guess), deff 1.5, n_eff cap 3000, decided_fraction 0.80, likely_voters_fraction 0.9, p_ref 0.30, min_polled_share 0.5 pt, lambda_min_share 1 pt, 10,000 sims (`WM/briefs.md:623-630`, `WM/briefs.md:263-264`, `WM/plan.md:871`). Poll weighting at ship: 15-day half-life, 60-day window (was 30/30) (`I1/plan.md:77`, `I1/decisions.md:30`, `I1/issue.md:7`).

---

## 1. Measured findings, with numbers

### 1.1 Seat-total coverage given actual regional results (the "perfect-regional-swing backtest")

Method: actual regional result shares are fed in as the swing, leaving only independent seat noise and one shared λ; parameters are leave-one-pair-out; 4,000 draws; the five largest actual parties per transition are scored (`MR:80-82`, `CHK/wm_seat_total_backtest.py:1-45`).

**Result: 12 of 20 party × transition cells inside the conditional 90% interval** (`MR:97`, `RES/wm_seat_total_backtest.txt:1-24`). Reproduced by the repo harness in Piece 0 (`FX/plan.md:302`) and again later (`FX/plan.md:456`).

| Transition | Party | Actual | Deterministic (λ=0) | Sim 5/50/95 | Percentile | In? | Source line (RES/wm_seat_total_backtest.txt) |
|-|-|-|-|-|-|-|-|
| 2010→2015 | Con | 330 | 316 | 305/315/326 | 0.994 | no | 2 |
| 2010→2015 | Lab | 232 | 247 | 237/246/256 | 0.004 | no | 3 |
| 2010→2015 | SNP | 56 | 55 | 48/52/55 | 0.977 | no | 4 |
| 2010→2015 | LD | 8 | 9 | 2/13/27 | 0.266 | yes | 5 |
| 2010→2015 | DUP | 8 | 8 | 6/8/9 | 0.661 | yes | 6 |
| 2015→2017 | Con | 317 | 319 | 309/317/325 | 0.504 | yes | 8 |
| 2015→2017 | Lab | 262 | 262 | 257/267/276 | 0.195 | yes | 9 |
| 2015→2017 | SNP | 35 | 37 | 29/34/38 | 0.677 | yes | 10 |
| 2015→2017 | LD | 12 | 10 | 7/11/14 | 0.718 | yes | 11 |
| 2015→2017 | DUP | 10 | 10 | 9/10/10 | 0.570 | yes | 12 |
| 2017→2019 | Con | 364 | 355 | 348/357/367 | 0.883 | yes | 14 |
| 2017→2019 | Lab | 202 | 203 | 196/205/213 | 0.303 | yes | 15 |
| 2017→2019 | SNP | 48 | 51 | 46/49/52 | 0.309 | yes | 16 |
| 2017→2019 | LD | 11 | 17 | 4/16/24 | 0.256 | yes | 17 |
| 2017→2019 | DUP | 8 | 9 | 7/8/10 | 0.410 | yes | 18 |
| 2019n→2024 | Lab | 411 | 333 | 328/341/354 | 1.000 | no | 20 |
| 2019n→2024 | Con | 121 | 223 | 197/216/234 | 0.000 | no | 21 |
| 2019n→2024 | LD | 72 | 52 | 45/52/59 | 1.000 | no | 22 |
| 2019n→2024 | SNP | 9 | 17 | 11/16/20 | 0.006 | no | 23 |
| 2019n→2024 | Others | 7 | 1 | 1/2/3 | 1.000 | no | 24 |

- Misses: 3 in 2010→2015 (Con under, Lab over, SNP under by one seat), 5 in 2019n→2024 (all five). 2015→2017 and 2017→2019 are 5/5 each.
- 2024: Labour 57 and Conservatives 76 seats outside the range, 70 and 95 from the medians (`MR:34`).
- Actual minus simulated median, RMS over the four pairs: 36 seats (leader), 48 (runner-up); model conditional SD about 6–8 seats. Excluding 2024: 9–10 seats, "still above the model's". 2024 is "roughly a tenfold break" (`MR:101-102`). I rechecked the arithmetic from the table: 36.0 and 48.1; ex-2024 9.6 and 8.8.
- LOO parameters per fold: σ_seat_raw 4.93 / 4.99 / 5.17 / 4.54, σ_λ 0.42 / 0.36 / 0.44 / 0.30 (`RES/wm_seat_total_backtest.txt:1,7,13,19`).

### 1.2 Swing type (λ) cannot reproduce 2024 or 2015 even with actual regional shares

`RES/wm_2024_swing_type.txt:1-4`, `MR:98-100`. Seat totals from actual regional shares, no noise:

| Transition | Party | Actual | λ=0 | λ̂ | λ=1 |
|-|-|-|-|-|-|
| 2010→2015 (λ̂ 0.24) | Con | 330 | 316 | 317 | 323 |
| | Lab | 232 | 247 | 248 | 250 |
| | SNP | 56 | 55 | 55 | 52 |
| | LD | 8 | 9 | 7 | 0 |
| 2015→2017 (λ̂ 0.44) | Con | 317 | 319 | 319 | 311 |
| | Lab | 262 | 262 | 264 | 272 |
| | SNP | 35 | 37 | 38 | 36 |
| | LD | 12 | 10 | 8 | 10 |
| 2017→2019 (λ̂ 0.12) | Con | 364 | 355 | 356 | 351 |
| | Lab | 202 | 203 | 202 | 199 |
| | SNP | 48 | 51 | 51 | 50 |
| | LD | 11 | 17 | 17 | 26 |
| 2019n→2024 (λ̂ 0.57) | Lab | 411 | 333 | 346 | 354 |
| | Con | 121 | 223 | 205 | 188 |
| | LD | 72 | 52 | 55 | 59 |
| | SNP | 9 | 17 | 18 | 22 |

So in 2024 uniform regional swing on the true regional result gives Labour 333 (−78) and the Conservatives 223 (+102); fully proportional still leaves −57 and +67.

### 1.3 Fitted scales

**σ_nat (national poll error), from PollBase final polls 1992–2024.** `WM/plan.md:869-871`, `WM/briefs.md:571-590`.
- Realised RMS 2.551 (elections weighted equally, all parties); every-cell RMS 2.622; Con/Lab/LD only 2.350 (`WM/plan.md:869`, `WM/briefs.md:590`).
- Engine (raw, pre-centring) value: first 3.11 with a median top-two factor 0.821 (`WM/plan.md:870`), then **2.944** with the per-cell centring correction (`WM/plan.md:871`). Config holds 2.94. Centring ratios: top two 0.795/0.821/0.843 (p10/median/p90), others 0.877/0.927/0.987 (`WM/plan.md:871`).
- Per election (final-poll average A vs result R; RMS z scaled to a 30% party) (`WM/briefs.md:578-588`):

| Election | Final polls | Con A/R | Lab A/R | LD A/R | Others | RMS z |
|-|-|-|-|-|-|-|
| 1992 | 5 | 38.3/42.8 | 39.4/35.2 | 19.0/18.3 | | 3.38 |
| 1997 | 5 | 30.8/31 | 46.6/44 | 16.4/17 | | 1.45 |
| 2001 | 3 | 31.3/32.7 | 45.3/42.0 | 18.3/18.8 | | 1.97 |
| 2005 | 6 | 32.5/33.2 | 37.7/36.2 | 22.5/22.6 | | 0.90 |
| 2010 | 9 | 35.6/36.9 | 27.6/29.7 | 27.4/23.6 | | 2.80 |
| 2015 | 12 | 33.6/37.7 | 33.0/31.2 | 8.9/8.1 | Grn 5.2/3.8, UKIP 12.8/12.9 | 2.49 |
| 2017 | 11 | 43.1/43.4 | 36.5/41.0 | 7.7/7.6 | Grn 2.0/1.7, UKIP 4.4/1.9 | 4.19 |
| 2019 | 12 | 43.1/44.7 | 33.8/32.9 | 11.9/11.8 | Grn 3.0/2.8, BXP 2.9/2.1 | 1.43 |
| 2024 | 19 | 21.3/24.4 | 38.8/34.7 | 11.3/12.6 | Grn 6.7/6.9, Ref 16.2/14.7 | 2.59 |

- Largest single cell: UKIP 2017, z = +8.3 (polled 4.4 vs 1.9, stood in 378 seats); kept by user decision (`WM/plan.md:869`, `WM/briefs.md:590-591`).
- 1997's result row is whole numbers in PollBase (±0.5 pt rounding; kept, flagged) (`WM/plan.md:869`).
- PollBase results match the DB's GB shares to ≤0.05 pt for 2010–2024 (`WM/plan.md:869`).

**λ and σ_seat, from four same-boundary pairs.** `WM/briefs.md:601-612`, `WM/plan.md:869-871`, `RES/wm_seat_coverage.txt:1`.

| Pair | Cells (u) | λ̂ | σ_seat realised | σ_seat raw | Note |
|-|-|-|-|-|-|
| 2010→2015 | 2,719 | +0.238 | 4.32 | 4.857 | LD collapse; SNP surge near-uniform (SNP λ̂ −0.36) |
| 2015→2017 | 3,104 | +0.437 | 4.18 | 4.642 | 179 UKIP-type cells predicted to 0, left out |
| 2017→2019 | 2,870 | +0.118 | 3.65 | 4.152 | |
| 2019n→2024 | 2,611 | +0.567 | 5.71 | **6.302** | Reform and Brexit Party left out (946 cells) |
| Pooled | 11,304 | σ_λ = RMS = **0.3818**; mean λ̂ = **+0.340** (not applied) | 4.414 | **4.903** | |

- Per party in 2019→2024: Con λ̂ +0.82, LD +0.82, Lab +0.12, Green +0.18 (`WM/briefs.md:609-610`).
- σ_seat is 1.4826·MAD of scaled residuals, pooled; earlier version (scaled by s(p⁰), before the p̂ and centring fixes) gave 4.267 pooled over 11,603 cells with per-pair 4.602/3.352/3.986/6.205 (`WM/plan.md:869`).
- Centring ratios for seats: top two 0.774/0.822/0.871 over 5,072 cells; others 0.904/0.962/0.991 over 6,232 (`WM/plan.md:871`).
- σ_reg = 1.5 is not fitted; after centring its effective size on a leading party is about 1.2 (`WM/briefs.md:626-628`).
- decided_fraction 0.7987 → 0.80 from 34 polls (MiC 0.75×15, Survation 0.81×13, Focaldata 0.89×4, BMG 0.86, Ipsos 0.84) (`WM/briefs.md:619-621`).

### 1.4 National poll-error evidence beyond the fit

`RES/wm_national_loo.txt:1-13`, `MR:162-163,280`.
- All-election σ_raw 2.9436. LOO σ_raw ranges 2.690 (drop 2017) to 3.098 (drop 2005).
- LOO coverage of the nominal 90% interval: **30/35 cells = 85.7%**. Misses: 1992 (1/3 in), 2010 (2/3), 2017 (3/5).
- Lead (top-two) error per election and LOO z:

| Election | Lead error (pts) | Model SD | z | Model ρ |
|-|-|-|-|-|
| 1992 | −8.70 (Con−Lab) | 4.13 | −2.11 | −0.56 |
| 1997 | +2.80 (Lab−Con) | 4.54 | +0.62 | −0.51 |
| 2001 | +4.70 (Lab−Con) | 4.47 | +1.05 | −0.52 |
| 2005 | +2.17 (Lab−Con) | 4.55 | +0.48 | −0.47 |
| 2010 | +0.80 (Con−Lab) | 4.21 | +0.19 | −0.45 |
| 2015 | −5.92 (Con−Lab) | 4.33 | −1.37 | −0.43 |
| 2017 | +4.24 (Con−Lab) | 4.10 | +1.03 | −0.61 |
| 2019 | −2.48 (Con−Lab) | 4.60 | −0.54 | −0.52 |
| 2024 | +7.17 (Lab−Con) | 4.11 | +1.75 | −0.36 |

- Lead z RMS **1.177** (1.0 = calibrated); |z| > 1.645 in 2 of 9 (`RES/wm_national_loo.txt:12`).
- Historical corr(Con error, Lab error): −0.63 zero-origin, −0.527 centred (`RES/wm_national_loo.txt:13`). Model's induced ρ(Lab, Ref) on 2026-10-22 is −0.35, lead SD 3.85 pt (`RES/wm_components.txt:16`).

### 1.5 Error budget on the 2026-10-22 run (national vote SD by component, pts)

`RES/wm_components.txt:15-21`, `MR:379`.

| Component | Lab | Ref | Con | LD | Grn | SNP | Lead (Lab−Ref) |
|-|-|-|-|-|-|-|-|
| National only | 2.28 | 2.36 | 2.24 | 1.68 | 1.83 | 0.10 | 3.81 |
| Regional systematic only | 0.42 | 0.42 | 0.42 | 0.31 | 0.33 | 0.12 | 0.68 |
| Sampling only | 0.18 | 0.18 | 0.17 | 0.13 | 0.13 | 0.06 | 0.30 |
| Seat only | 0.23 | 0.24 | 0.23 | 0.17 | 0.18 | 0.07 | 0.39 |
| λ only | 0.20 | 0.19 | 0.18 | 0.13 | 0.14 | 0.06 | 0.31 |
| Full | 2.29 | 2.39 | | | | | 3.85 |

- National sampling variance is 0.6% of national variance; sampling inside PollBase final-poll averages is roughly 2–7% of σ_nat²; double counting under 5% (`MR:50`).
- Regional sampling SD per region for the five GB parties: 0.33–0.99 pts (e.g. region 21: 0.99/0.90/0.81/0.56/0.64), all "exact" multinomial fits (`RES/wm_components.txt:2-14`).

### 1.6 Seat-level tails, kurtosis and coverage

`RES/wm_seat_coverage.txt:1-12`, `MR:122-131`.
- Raw seat residuals: plain SD 6.831 vs robust SD 4.903; **excess kurtosis 22.60**.
- Share outside the Gaussian band: 90% band 15.0% (nominal 10%); 99% band 5.1% (1%); 99.9% band 2.6% (0.1%), i.e. 26× nominal.
- In-sample fraction inside the engine's 90% seat-noise interval: 0.850.
- LOO seat+λ coverage of 90% (all cells / contenders): 2010→15 0.886/0.878 (n=2664); 2015→17 0.879/0.890 (n=3011); 2017→19 0.910/0.925 (n=2869); **2019n→24 0.724/0.658** (n=2589).
- LOO training scales when 2024 is held out: σ_seat_raw 4.540, σ_λ 0.295 (held-out λ̂ 0.567) (`RES/wm_seat_coverage.txt:12`).

### 1.7 Favourite reliability (seat win probabilities, perfect regional swing)

`RES/wm_seat_reliability.txt`, `MR:133-142`.

| Transition | Params | Mean Brier | Favourites ≥95% | Lost | Source line |
|-|-|-|-|-|-|
| 2010→2015 | LOO | 0.0845 | 452 | 1 (0.22%) | 1 |
| 2010→2015 | prod | 0.0840 | 454 | 1 (0.22%) | 14 |
| 2015→2017 | LOO | 0.1166 | 462 | 2 (0.43%) | 27 |
| 2015→2017 | prod | 0.1163 | 461 | 3 (0.65%) | 40 |
| 2017→2019 | LOO | 0.0893 | 467 | 0 | 53 |
| 2017→2019 | prod | 0.0892 | 478 | 0 | 66 |
| 2019n→2024 | LOO | 0.3222 | 396 | **34 (8.59%)** | 79 |
| 2019n→2024 | prod | 0.3170 | 371 | **28 (7.55%)** | 92 |

- 2024 "0–5%" bin: mean forecast 0.7–0.8%, observed 6.9% (prod, n=506) and 9.1% (LOO, n=449) (`RES/wm_seat_reliability.txt:80,93`).
- 2024 mid bins (prod): forecast 0.856 → observed 0.629; 0.928 → 0.700 (`RES/wm_seat_reliability.txt:102-103`).
- Variants (`RES/wm_seat_reliability_variants.txt:6-10`, `MR:139-142`): 2024 favourite losses 8.56% as built; 8.48% with λ centred at the training mean; 7.27% with t₄ seat tails at the same MAD; 5.85% with both. None reaches nominal. 2015→17 under the same variants: 0.43% / 1.06% / 0.24% / 0.24% (lines 2–5).
- Current export at audit time: 24 seats at "win 100%", 103 at ≥99%, 178 at ≥95% (`MR:143`).

### 1.8 Parameter uncertainty and tail sensitivity (2026-10-22 replay)

`RES/wm_param_uncertainty.txt:1-5`, `MR:164-173`.

| Variant | Lab P(maj) | Lab P(largest) | Hung | Lab seats 5/50/95 | Ref P(maj) | Ref P(largest) |
|-|-|-|-|-|-|-|
| As built | 0.1856 | 0.9397 | 0.8142 | 201/283/359 | 0.0002 | 0.0555 |
| t₉ national | 0.1945 | 0.9179 | 0.8023 | 191/282/365 | 0.0029 | 0.0678 |
| t₄ seat tails | 0.1489 | 0.9395 | 0.8509 | 199/277/351 | 0.0002 | 0.0560 |
| t₉ + t₄ | 0.1588 | 0.9203 | 0.8387 | 192/277/357 | 0.0024 | 0.0673 |

- MC SE on P(Lab maj) ≈ 0.39 pp; five-seed SD 0.33 pp (audit) (`RES/wm_param_uncertainty.txt:1,5`). The repo harness later measured 0.392 pp and 0.266 pp, "reported without claiming an exact audit match" (`FX/plan.md:306-308`).

### 1.9 Central projection vs the simulated distribution

`RES/wm_bias.txt`, `RES/wm_central_outside_band.txt`, `MR:186-191`.
- 2026-10-22: Labour deterministic 300 vs MC mean 281.3 / median 282 (5–95: 199–359); Reform 109 vs 127.2 / 122 (51–219); Con 113 vs 113.2 / 111; LD 70 vs 67.3 / 68 (`RES/wm_bias.txt:4-8`).
- Vote-share mean minus central: ≤0.15 pt for every party (Others +0.15, LD +0.09) (`RES/wm_bias.txt:4-16`).
- No seat noise: Lab mean 294.0 / median 295 (line 22). No seat noise and no λ: 294.5 / 296 (line 40). **Seat noise only: Lab 285.8 / 286, with 300 at the 95th percentile (272–300)**; Reform 122.8 (108–138) (lines 58–59).
- 56 seats where the central winner has P(win) < 0.5 (line 17); 41 with seat noise only (line 71).
- Across 840 stored runs: Labour central minus MC median mean +2.6, min −21, max +42; central outside its own 90% range in 37 runs (2024-07-05 to 2024-10-02) (`RES/wm_central_outside_band.txt:4-5`).
- After the ship-time reweighting, 2026-10-30: Labour 354 uniform swing vs 317 simulated mean (median 319, range 238–389), majority 44%, hung 56% (`I1/issue.md:7`, `I1/plan.md:99,169`).

### 1.10 λ centre

`RES/wm_lambda_centre.txt:1-4`, `MR:349`. Central seats on 2026-10-22 inputs:

| λ | Lab | Ref | Con | LD | SNP |
|-|-|-|-|-|-|
| 0.00 | 300 | 109 | 113 | 70 | 17 |
| 0.34 (historical mean) | 284 | 137 | 98 | 69 | 20 |
| 0.57 (2024's λ̂) | 275 | 148 | 96 | 68 | 20 |
| 1.00 | 244 | 179 | 89 | 64 | 27 |

### 1.11 House effects and sparse windows

- 2026-10-22 window: 15 polls, 6 pollsters, 4.83 effective (Kish on pollster weight); Find Out Now 27.9% of weight (`RES/wm_house_effects.txt:1-3`).
- Pollster-mean SD (house-effect proxy) and implied house-effect SD of the deployed average: Lab 1.25 → 0.57; Ref 2.03 → 0.92; Con 1.53 → 0.70; LD 0.99 → 0.45; Grn 2.20 → 1.00 (equal-weight-by-pollster: 0.51/0.83/0.62/0.40/0.90) (`RES/wm_house_effects.txt:4-8`).
- Of 440 published trend entries: 11 with ≤3 polls in window, 7 with 4–6, 422 with >6; 12 with ≤2 distinct pollsters, 18 with ≤3 (`RES/wm_window_density.txt:1-3`).
- Largest one-day P(hung) jumps: 0.531 (2024-11-18), 0.474 (2024-11-07), 0.333 (2024-11-04), 0.29 (2024-09-07), 0.272 (2024-10-04), 0.248 (2024-08-29) (`RES/wm_window_density.txt:5`).
- Piece 11 sanity check found 21 odds jumps >15 pt, all Aug–Dec 2024, none from 2025 on (`WM/plan.md:1262`).

### 1.12 Anything on regional vs national swing accuracy

**No record compares regional-swing accuracy with national-swing accuracy.** What exists:
- The backtests above use the *actual regional result* as the swing, so they measure seat-level deviation from regional swing only. Nothing was run with national (UNS) swing as the comparator.
- Regional poll evidence is noisy per poll and decent on average: a London crossbreak with base 200 has n_eff 133 and MoE ±6.5 pt (`WM/issue.md:134`); real examples ±5.4 pt and ±4.8 pt (`WM/briefs.md:273-276`); the London average over 23 crossbreaks has sampling SD ≈0.67 pt, ±1.1 pt at 90% (`WM/briefs.md:278-284`).
- 346 of 374 Westminster polls carried 12-region crossbreaks at planning time (`WM/plan.md:12-14`).
- Regional systematic error is an unfitted guess because "no historical regional poll data exists in the database" (`WM/briefs.md:521-522`, `WM/issue.md:193-194`).
- Sanity numbers from the 840-run backfill: safe seats ≥95% except Basingstoke (94.5%) and North Herefordshire (92.5%); 50 marginals <1 pt at 33–53% (median 50%); leading-party national 90% band median 7.9 pt wide (`WM/plan.md:1262`).

### 1.13 Sensitivity of the central seat count to the poll window (measured at ship time)

- Stored 2026-10-22 run: Labour 300. A dry run of the same date after two later-imported polls: Labour 322 (220–298–369), P(maj) 27.5% vs 18.9% (`I1/plan.md:343-344`).
- 2026-10-30, same code, window only: 30-day window Labour 358; 365-day lookback Labour 317 (`I1/plan.md:348`). With the chosen 15-day half-life / 60-day window: 354 (`I1/issue.md:7`).

### 1.14 Engine facts verified by the audit ("what works")

`MR:25-30`, `FR:37-45`: zero-error parity exact; zero-sum sampling covariance correct; national error drawn once per simulation; centring and engine-unit calibration consistent; MC vote means within 0.15 pt; seeds reproduce; draws chunk-invariant; seed-to-seed SD 0.33 pp.

### 1.15 US measured numbers

See section 4.

---

## 2. Review findings by label

Severity key: P1 wrong or materially misstates published probabilities; P2 material; P3 minor (`MR:64-68`). "Deferred to 0003" now means **open and never built**, because 0003 was dropped on 2026-12-26 (`I3/resume.md:3`). Likewise 0004.

| ID | Sev | What it says | Evidence | Recorded status | Sources |
|-|-|-|-|-|-|
| W-1 | P1 | Vote-to-seat conversion uncertainty is missing: seat deviations are independent normals, so they cancel in national totals; λ is the only shared conversion term. | 12/20 cells; 2024 Lab 411 vs 328–354, Con 121 vs 197–234; RMS 36/48 seats vs SD 6–8 | **Open.** Three offline attempts failed (15, 15, 14 of 20). Deferred to 0003 as 2a, re-planned as 2a-L1…L4, never built. Shipped with no caveat label (later a generic "Beta" note). | `MR:74-114`, `FR:75`, `FX/assessment.md`, `I1/decisions.md:10,16,18`, `I3/plan.md:17-25` |
| W-2 | P2 | Seat-level win probabilities have thin tails (Gaussian with MAD-based σ). | Kurtosis 22.6; 2.6% beyond 99.9% band; 2024 ≥95% favourites lost 7.5–8.6% | **Open.** Deferred to 0003 as 2b (Student-t scale mixture; user chose tails only, no fragmentation scaling). Only the display part shipped (">99%"). | `MR:118-154`, `FX/plan.md:148-154,327-328`, `I3/plan.md:91-92` |
| W-3 | P2 | Error scales treated as known (plug-in Gaussian); σ_nat from 9 elections, US G from 6 or 3 cycles. | LOO coverage 85.7%; t₉: Ref P(maj) 0.02% → 0.29% (×14) | **Open.** Deferred to 0003 as 2c (Westminster) and 4b (US t₆ House, t₃ President). | `MR:156-180`, `FX/plan.md:156-162,202-203`, `I3/plan.md:93-94,102-103` |
| W-4 | P2 | Headline seat count (deterministic) is not the centre of the published distribution. | Lab 300 vs median 282; 37 runs outside own 90% range | **Fixed and shipped** (`860b0d85`, MC median headline; then mean in 6g `be4222f5`; then moved behind the opt-in tickbox in piece 7 `5902f98f`, where the default view is uniform swing again). | `MR:182-201`, `I1/plan.md:72,167-169,190-195,231-232`, `I1/decisions.md:29,40,44` |
| W-5 | P3 | Sparse early windows publish volatile, overconfident odds; σ_nat is constant whatever the pollster count. | 12 entries ≤2 pollsters; P(hung) jumps to 0.53 | **Open.** Deferred to 0003 as 2d (low-confidence flag below ~3 effective pollsters). | `MR:249-257`, `FX/plan.md:164-169`, `I3/plan.md:95-96` |
| W-6 | P3 | House effects absent from sampling variance V. | 4.8 effective pollsters; house-effect SD 0.45–1.00 pt vs sampling 0.18 | **Open.** Deferred to 0003 as 2d (term σ_h²·max(0, ΣW_p² − ΣW_cal²)). | `MR:259-265`, `FX/plan.md:164-167` |
| W-7 | P3 | Nation-only parties (SNP, Plaid) get national error scaled by GB share. | SNP raw ≈0.9 pt; in Scotland total SD ≈1.6 vs ≈2.75 for a GB party of the same share | **Open.** Deferred to 0003 as 2e. | `MR:267-271`, `FX/plan.md:171-174` |
| W-8 | P3 | Rival-lead variance not calibrated; lead inherits whatever correlation centring induces. | Lead z RMS 1.18; 2024 lead error 7.2 pt, z 1.75 | **Open.** Deferred to 0003 as 2e (top-two swing factor, only if lead z RMS still >1.1 after 2a–2d). | `MR:273-282`, `FX/plan.md:173-174` |
| S-1 | P3 | Displayed probability precision exceeds MC precision; "win 100%". | SE 0.39 pp; seed SD 0.33 pp | **Fixed and shipped** (`860b0d85`): whole percentages, "<1%", ">99%", published to 3 dp. | `MR:284-292`, `I1/plan.md:72,220,285` |
| S-2 | P3 | Tracker band smoothing looks ahead (centred 5-update window). | | **Fixed and shipped** (`f417a14e`, trailing five-update average; user choice). | `MR:294-298`, `FX/plan.md:294-296,400-401` |
| S-3 | P3 | No segment boundary on config change in the Westminster tracker. | All 840 runs shared hash `730a3349d3836bc6` | **Fixed and shipped** (`f417a14e`; kernel version `pf-westminster-mc-v1` and config identity in trend segments). | `MR:300-306`, `FX/plan.md:395-399` |
| US-1 | P2 (gated) | Senate state/race allocation unidentified, yet it decides whether polls reduce uncertainty. | One race per state; one cycle (2022, 31 races, centred MS 197.4 pt²); legacy 2024 moment 82.4 (2.4× smaller) | **Open.** Deferred to 0003 as 4c; never built. | `MR:203-223`, `FR:154`, `FX/plan.md:205-209`, `I3/plan.md:104-105` |
| US-2 | P2 (gated) | No inter-state correlation beyond the national factor. | State errors cluster (2016 Midwest +, CA/IL −) | **Open.** Deferred to 0003 as 4d; user chose historical state-swing factors over census regions (`FX/plan.md:330-332`), yet 0003 lists the source as still open (`I3/decisions.md:18`). | `MR:225-245`, `FX/plan.md:211-214` |
| US-3 | P3 | National error G independent across chambers (per-model seeds). | | **Open.** Piece 4a, moved to 0004; briefed (seed G by date only, one normal per party id), not built. | `MR:308-312`, `I4/plan.md:21` |
| US-4 | P3 (gated) | ME/NE districts not nested in the statewide residual; correlation ≈ H²/(H²+R²) ≈ 0.17. | | **Open.** 4a in 0004; decision: new `district_scale`, default 0. | `MR:314-318`, `I4/plan.md:22` |
| US-5 | P3 (gated) | House G calibrated on input error (2.44) not output error (2.29). | | **Open.** 4a in 0004; decision: document the shrinkage. | `MR:320-324`, `I4/plan.md:23` |
| A-1 | P3 (ops) | Fixed Senate estimator not applied to any live or published run; legacy fallback shifted unpolled 2026 races ≈ +5.4 pt D−R; regional own-poll branch still subtracts the Senate-field baseline. | 113 legacy runs; pooled 2020 Senate field D−R −2.26 vs House anchor +3.09 | **Open.** Moved to 0004 (`I4/plan.md:25,27`); waits for 2020 House results by district. | `MR:326-334`, `RES/us_senate_2026_legacy_shift.txt:1-4` |
| C-1…C-10 | P3 | Code robustness in the US comparison/replay code (legacy report regeneration, bare StopIteration, hard-coded years, page size, duplicated helpers, EOFError, quantile rounding, constants, test selectors). | | **Fixed on the branch** (`f1e7d0cb`), but all US code was then removed from master (`5a96e52c`); lives in `44dd8336`. | `FR:94-105`, `FX/plan.md:78-88,335-354,498` |
| D (test gaps 1–4 + medium) | | US replay mismatch, zero-average → zero variance, identity-mismatch skips, House trends export. | | **Fixed** (`73fadb68`). | `FR:107-129`, `FX/plan.md:90-97,356-378,499` |
| E (style) | | Formatting, imports, TypeError, templates. | | **Fixed** (`000fbd9f`), with listed exceptions. | `FR:131-148`, `I1/plan.md:221,309` |

Earlier reviews (all resolved before the methodology audit):
- 2026-10-14 Westminster review: [P2] backfill revalidation; [P2, design] sampling variance halved by centring (2.5 → 1.25 pt², one million draws gave 1.24924). Both fixed in `d2a80a7e` (`I1/threads/reviews/add-monte-carlo-uncertainty-to-westminster-projection-2026-10-14/review.md:17-42`, `WM/plan.md:874-876`).
- 2026-10-25 US independent review: five correctness findings (Senate CLI poll window, legacy Senate arrays, repair identity, regular class, popup refresh), fixed in `76be5ea8` (`I1/threads/reviews/add-us-election-uncertainty-and-overall-poll-trackers-20261025-03bbf46d-independent/review.md:16-64`, `US/plan.md:910-916`).
- Self-reviews 01–03 of the shipping branch are code, test and doc findings only; 20 + 3 low items were "left for #78" and are therefore open (`I1/review.md:3-5`, `I1/reviews/03-2026-11-08.md:72,89`, `I3/plan.md:146-154`).

---

## 3. Experiments tried to improve the model

Common frame for all W-1 attempts: the perfect-regional-swing benchmark of 1.1; gate ≥17/20 cells; each fold's parameters fitted on the other transitions only; equal transition weights; λ centred at 0 (`FX/assessment.md:25-33`, `FX/plan.md:121,135-140`).

### 3.1 Attempt A: single-scale Gaussian cluster term, direct nonlinear moment fit (2026-10-28)

- **Term.** One shared Gaussian shock per party × nation × three baseline-share quantile bands (bands from each party's own earlier-election shares within nation; ties kept together) (`FX/plan.md:121,323-325`).
- **Fit.** Direct nonlinear Monte Carlo moment matching with common random numbers: 3,000 training draws per pair, root tolerance 0.02 pt, 6,000 held-out draws; the moment equates the equal-pair mean of (actual − MC mean)² to simulated variance (`FX/plan.md:423-427`, `FX/assessment.md:30`).
- **Result. 15/20.** LOO cluster scales 7.295 (2015 held out), 7.365 (2017), 7.236 (2019), **1.295 (2024 held out)**. All 15 non-2024 cells covered, no 2024 cell covered. Held-out 2024: Lab 321–361 (411), Con 189–240 (121), LD 42–63 (72), SNP 11–21 (9), Others 1–3 (7). Leader/runner standardised misses 5.89 / −5.99; overall RMS ≈2.95/3.00 (`FX/plan.md:428-432`, `FX/assessment.md:15,21`).
- **Why it failed.** The cluster scale is set almost entirely by whether 2024 is in training: ≈7.3 pt with it, 1.3 without. "A single pooled Gaussian cluster scale is not demonstrated to predict an unusually large transition when trained on the other three" (`FX/assessment.md:37`).

### 3.2 Attempt B: full-loading residual covariance fit

- **Term.** Same clusters. **Fit.** Uses the full party-centred cluster loading matrix, projects out fitted λ, accounts for independent-seat covariance in two variance-component moment equations (`FX/assessment.md:31`).
- **Result. 15/20.** Held-out cluster scales 2.264, 2.341, 2.486, 1.468; leader/runner RMS 2.78/2.85; 2024 Lab 320–363, Con 187–242 (`FX/assessment.md:16,23`).
- **Why it failed.** Steadier scales, but every 2024 cell still misses.

### 3.3 Attempt C: residual covariance with a regional-balancing diagnostic

- **Term.** As B, but subtracting turnout-weighted regional means (later-turnout weights in fitting, earlier-turnout in simulation) before clamping. Described as an approximation, "not an approved production transformation" (`FX/assessment.md:32`).
- **Result. 15/20.** Scales 3.375, 3.495, 3.738, 2.130; RMS 3.18/3.38; 2024 Lab 323–360, Con 191–238 (`FX/assessment.md:17,23`).

### 3.4 Attempt D: eight-variant offline joint experiment, four transitions (2026-10-29; commit `ab3fc62e`)

- **Terms.** Factorial: cluster off/on × Gaussian/Student-t seat errors × Gaussian/predictive λ. Student-t is a per seat × party scale mixture; predictive λ is a scaled inverse-χ² with df = number of training λ̂ (3) (`FX/plan.md:126-127,132`).
- **Fit.** Joint simulation-based minimum-distance fit on five summaries (total residual second moment, full-loading cluster quadratic moment, 50th/90th/99th percentiles of |residual|); 128 and 256 training draws; ν profiled over 2.25, 2.5, 3, 4, 6, 10, 30, Gaussian; bounded Gauss–Newton, scales 0–16 pt (GIT44 `conversion-prototype-method.md:117-165`; summarised `FX/plan.md:457`).
- **Synthetic recovery passed** before scoring: Gaussian seat 1.5051 / cluster 0.0390 vs truth 1.5 / 0; joint seat 1.5547 / cluster 1.0099 / ν 4 vs truth 1.5 / 1 / 4 (`FX/plan.md:458`).
- **Result.** All four no-cluster controls 13/20; all four cluster variants 15/20; decision `stop_before_engine` (`FX/plan.md:487`, `FX/assessment.md:69`).
- **Full candidate (cluster + Student-t + predictive λ).** 15/20: 2015 4/5, 2017 5/5, 2019 5/5, 2024 1/5. Held-out 2024: Lab 317–361 (411), Con 181–242 (121), LD 41–64 (72), SNP 11–21 (9), "party 13" 6–8 (7, the only covered cell). 2024-fold fit: seat core 2.933, cluster 1.352, ν 2.25 (lower grid boundary), σ_λ 0.2954, λ df 3 (`FX/plan.md:478-479`).
- **Other failed guards.** Leader/runner RMS 2.7201/2.4726 vs predictive 5–95% reference 0.4053–1.5694 / 0.3989–1.5579. Mean-vote drift above 0.15 pt in all four folds (maxima 0.1879, 0.2428, 0.2302, 0.1853). 2024 fold's cluster scale fails the 128/256 stability guard; the 2015 fold has materially different near-optimal tail profiles (`FX/plan.md:480`, `FX/assessment.md:71`).
- **Why judged to fail.** Coverage below 17/20 and four further guards failed. "The evidence does not support implementing this candidate" (`FX/assessment.md:75`). Runtime about 28 min (`I1/plan.md:264`).

### 3.5 H1–H3: more history (2026-10-30; commits `eaa73607`, `88bfc2a0`, `44dd8336`)

- **H1 (data).** Fixture `historical-transitions-v1.json` with 1997→2001 and 2005 notional→2010, built from Parliament's psephology.db at a pinned commit (not scraped HTML). No independent national totals (CBP-8647 returned 403; `independent: false`). Mappings: Referendum → other, NI Con → con, NI/Scottish Greens → green; zero-vote 2005n party entries dropped (5 seats) (`I1/plan.md:261-262`). Earlier research: 1997→2001 has 659 matching constituency names; 2005→2010 notional CSV has 591 constituencies plus 59 Scottish ones retrieved separately (382 candidate rows, 2,333,887 valid votes); 349 rows in the 2005 notional file are unnamed minor-party aggregates (`FX/plan.md:505-506`).
- **H2 (contract).** Six transitions weighted equally; the two new ones join every fold's training set and are also held out as report-only folds with no gate or guard; gate stays 17/20 on the original 20 cells; λ predictive df 5 (`I1/plan.md:263-265`, `I1/decisions.md:13-15,24`). 2005n `unknown_other` is its own additive, unfitted column; Scottish 2005n Green votes folded into Others to match the DB's 2010 coding (`I1/plan.md:264-265`).
- **H3 (run).** ~57 min. **Result: fail, `stop_before_engine`.** No-cluster 13/20 (unchanged); cluster-Gaussian 15/20 (unchanged); cluster-Student, including the candidate, **14/20** (was 15; 2015 SNP and Con now missed). RMS fails in every variant (candidate 3.32/3.22 vs reference ≈0.42–1.54). Drift fails in 7 of 8. 2024 still 1/5: Lab 322–358 vs 411; Con 188–237 vs 121. Report-only: 1997→2001 3/5 (Lab 376–407 vs 411; Con 168–205 vs 166, "same direction as 2024"); 2005n→2010 4/5 for the candidate (`I1/plan.md:268`).
- **Why judged to fail / what was learned.** The added elections are "low/moderate-change elections and may not contain a 2024-sized miss" (risk accepted beforehand, `I1/decisions.md:13`); they "tightened the scales in H3" (`I3/decisions.md:12`, `I3/plan.md:45`). "The misses are directional: the model under-calls landslides" (`I3/plan.md:25`).

### 3.6 Planned but never run: the 2a "landslide/efficiency" term (0003)

- **Decision (2026-11-07).** Route (a): a pre-registered landslide/efficiency term, judged by the same offline gate. Rejected: (b) 1983–92 history first (unverified boundaries and sources; Alliance mapping; 1983 needs notional 1979; moderate Con-led elections); (c) deferring 2a. This "explicitly authorises a regime/lead-dependent term for 2a only" (`I3/decisions.md:12`, `I3/plan.md:43-45`).
- **Form: diagnose, then choose.** 2a-L1 was a fit-free decomposition of each of the six transitions' misses into projection bias (actual − deterministic at λ̂), noise shift (deterministic − MC median) and spread, against covariates (leader's lead and its change, each party's national change, effective number of parties, total absolute swing), plus a seat-level breakdown for 2024 and 1997→2001 by incumbent's baseline-share band and actual winner (`I3/plan.md:59-71`, `I3/decisions.md:13`).
- Then L2 (pre-register formula, fit, gate; say how the zero-error parity invariant is restated if the term is directional), L3 (run), L4 (engine, off by default, only on a pass) (`I3/plan.md:72-90`).
- **Status: none of L1–L4 was started.** The stated motivation "the miss looks like projection bias rather than missing spread" (`I3/plan.md:43`) is therefore an untested reading.
- Acknowledged weakness: one training landslide per fold (1997→2001 when 2024 is held out) is "thin but real" evidence (`I3/plan.md:44`).

### 3.7 Smaller variants measured in the audit (not adopted)

- λ centred at the historical mean and t₄ seat tails: section 1.7. t₉ national: section 1.8.
- The optional regime term (σ_seat scaled by effective number of parties) was offered and declined by the user (`FX/plan.md:153,327-328`).

---

## 4. The US models

### 4.1 Structure as built

- Ordinary-race spec: `x = baseline + central_swing + G + H_state + (1−α)·R_race + α·L_local`; G shared national error, H shared state residual, R baseline-extrapolation residual, L local sampling variance plus a local polling-error floor (`US/plan.md:144`).
- Generic-ballot aggregates: G calibrated as the total error of the deployed aggregate estimator; no invented N; no extra sampling term (`US/plan.md:18,142,146`). President: total national polling-average error proxy with no additional national SRS term (`US/plan.md:802`).
- Westminster's λ is not transplanted (`US/plan.md:150`).
- Nowcast, not forecast; no joint House/Senate/President probability (`US/plan.md:13,122`).
- All three release files `enabled: false`; Senate and President candidate configs carry no numeric scales, so they fail closed (`FR:53`, `MR:56`).

### 4.2 Error scales and their evidence

| Model | Scale | Value | Evidence base | Source |
|-|-|-|-|-|
| House | G (national input-margin RMS) | 2.43808348 pts | six "clean" cycles (seven RCP final generic averages 2012–2024; 2018 excluded, NC-09 uncertified) | `US/plan.md:735,703` |
| House | signed bias in G | +1.67110839 (poll minus outcome), treated as zero-mean RMS, central not bias-corrected | same six cycles | `US/plan.md:735`, `MR:358` |
| House | H (state) | 1.8653 | one 2022→2024 transition, 315 eligible districts in 43 states | `US/plan.md:735` |
| House | R (race) | 4.1824 | same single transition | `US/plan.md:735` |
| House | local floor L | = R by an "unfitted transfer assumption" | assumption | `US/plan.md:737` |
| House | DEFF 2, n cap 2000, population fractions 1, Gaussian tails | proposals, not accepted | assumption | `US/plan.md:737` |
| House | G-only output margin SD | 2.29 (≈6% below 2.44) | house-report probes | `MR:322` |
| Senate | none nominated | state-only or race-only boundary scale ≈15.5 at α=0 | 2022 only: 31 singleton races, centred MS 197.37 pt² (SD ≈14 pt) | `MR:205,210`, `AN/plan.md:336-338` |
| President | national proxy raw-margin RMS | 1.933302868 pts ("not engine input sigma") | 3 cycles (2016/2020/2024) | `US/plan.md:848` |

Other measured US numbers:
- House 2022→24 residual structure: 315 districts, mean margin swing −0.8, SD 4.29; regression on margin terms R² 0.072; between-state variance 4.83, within 13.59; 97 competitive districts (|baseline margin| < 15) (`RES/us_house_residual_structure.txt:1-6`).
- NJ-08's −25.58 pt residual is 6.51 fitted SDs; 92.06% training coverage "do[es] not establish reliable rare-event tails" (`US/plan.md:737`).
- House national LOO: 5/6 (`MR:53`).
- Senate anchor bug: baseline-only observed-minus-projected raw D−R mean +12.4973 (2022, 31 units, RMS 18.7754) and +12.5325 (2024, 30 units, RMS 15.4735); with House national levels of each race's baseline year: +0.6436 and +1.6955 (RMS 14.0635, 9.2551) (`US/plan.md:880`, `AN/assessment.md:13`). After the fix: 2022 mean +0.643275 (legacy +12.496944), raw-poll mean +0.832158, centred second moment 197.367184 (`AN/plan.md:336-338`, `RES/us_senate_anchor_check.txt:3-4`).
- Legacy zero-origin Senate fits were bias-inflated: 18.5 vs 12.9 centred (+44%) (`MR:58`). Legacy 2024 centred moment 82.4, 2.4× smaller than 2022 (`MR:211`).
- Legacy shift on unpolled 2026 Senate races: +5.35 pt D−R (33 Class-2 states; pooled 2020 Senate field D 47.10 / R 49.36; 2020 House anchor D 50.80 / R 47.72) (`RES/us_senate_2026_legacy_shift.txt:1-4`).
- President state polling errors, poll minus result (`MR:231-235`): 2016 25 states, mean +1.1, SD 4.3 (IN +8.5, WI +7.3, IA +6.4, OH +5.9, MI +3.8, PA +2.8; CA −7.8, IL −5.6, NV −3.2, NM −3.2, OR −3.0); 2020 15 states, +1.9, SD 3.3 (OH +7.0, IA +6.2, WI +6.1, FL/TX +4.3; MN −2.8, MD −3.9); 2024 16 states, +1.8, SD 1.5. No saved output file exists for this check (script only: `CHK/us_president_state_errors.py`).
- ME/NE district vs state swing differs by ≈3.8 margin pts RMS across 20 district-transitions 2008–2024, ≈2.2 without 2016 (`I4/plan.md:22`).
- Presidential swing history in the DB: 16 elections 1964–2024, 51 statewide units, 15 transitions; first three PCA components of centred relative swing explain 57.7%, 13.5%, 8.3%. "Source characterization, not calibrated poll error" (`FX/plan.md:379-382`).

### 4.3 Why the scales were judged not identifiable

- **Senate state vs race split.** Every 2026 state has exactly one Senate race, so H and R cannot be separated by Senate data (`MR:209`). The plan had anticipated this: "Senate state versus race residuals may not be separately identifiable from one race per state" (`US/plan.md:152`); "state/race/local error splits are not jointly identified" (`US/plan.md:776`). The split matters: state-only puts ≈15 pt of margin SD on every polled race (a 10-pt race is close to a coin flip whatever its polls say); race-only lets polls suppress the fallback term by (1−α) (`MR:212-216`).
- **One conditional cycle.** The 2018 House anchor is unavailable (NC-09 uncertified), which removes the whole 2024 field, leaving 2022 only; holdout scales are "explicitly unavailable, not zero" (`AN/plan.md:343-345`, `MR:361-365`).
- **House H and R** "are exactly identified by 2 moments of one transition" (`MR:56`): no degrees of freedom left to test them.
- **National scales** rest on 6 cycles (House) and 3 (President), implying t₆ (predictive variance ×1.5) and t₃ (`MR:173`).
- **No inter-state factor** although state errors cluster (`MR:225-239`).
- Final RCP averages do not recover historical individual weights or α (`US/plan.md:776`).
- A held-today nowcast far from election day "has no directly observable same-day election outcome" (`US/plan.md:154`).

### 4.4 Data that was available

- Live inventory (read-only audit 2026-10-22): 47 national generic-ballot aggregate snapshots; 265 House seat polls (11 missing N); 495 Senate seat polls (3 missing N); 17 national polls on the selected presidential matchup and one state poll; 35 Senate races and 65 holdovers; seven EV eras totalling 538 (`US/plan.md:647`).
- "The DB holds no US polls from past elections", so national and state poll errors come from a committed history table (`US/briefs.md:31`). Source: RealClearPolitics archive, one curated source per series; FEC and House Clerk results (`US/plan.md:35,649,800`).
- Senate: 72 event records for 2022/2024, 24 retrieved final RCP averages with official joins; 35 distinct 2022 slots, 34 in 2024 (`US/plan.md:713,850`).
- President: 53 final-state averages plus 3 national (56 verified RCP averages), complete 51-state official outcomes for 2016/2020/2024 (`US/plan.md:713,848`).
- House results by district in the DB: 2022 and 2024 only (`I1/plan.md:273`). 51 House 2024 baseline corrections were applied to the live DB on 2026-10-22 (`US/plan.md:683`).
- Missing or blocked: five selected House contributors with no verified N (polls 1894, 1677, 1117, 1149, 1676) (`US/plan.md:695`); House 2026 target geography unresolved (boundary changes in AL, CA, FL, LA, NC, OH, TN, TX, UT) (`US/plan.md:728-730`); 2028 Senate roster unverified; historical rosters/VP/caucus policies absent (`US/plan.md:850`).
- Out-of-sample test intended: scoring the 2026 nowcasts against the November 2026 result, "the only genuine out-of-sample test this pipeline will get" (`US/plan.md:31`). Software prepared (`c7c994af`); the actual scoring was never done (`US/plan.md:573`).

### 4.5 What 0004 planned (never re-planned, now dropped)

`I4/plan.md:19-28`:
1. Merge master, revert the US-removal commit `5a96e52c`, leave the experiment removal applied.
2. 4a small fixes: US-3 (G seeded by date only), US-4 (`district_scale`, default 0), US-5 (document shrinkage).
3. A-1 Senate regional own-poll branch (needs 2020 House results by district).
4. US calibration acceptance (go/no-go on House, Senate, President scales).
5. US back-run including the anchored Senate rerun.
6. US scoring against imported results (two open decisions: provisional vs certified; whether a pre-election-input replay counts).
7. Publication decision.
8. Decide the three ungated deterministic fixes (Senate anchor, phantom-party, Senate roster pin), each of which changes published US output on its next run.

Preconditions the user set: the full US data pipeline, and a more refined UK model (`I4/issue.md:7-9`, `I1/decisions.md:21`). 0003 separately held US refinements 4b (t-predictive G), 4c (Senate allocation, calibrate polled-race error on the 24 final averages, ≥2 conditional cycles; "2026 can be one once its results are imported") and 4d (low-rank state factor model, whole-cycle holdout) (`I3/plan.md:102-107`).

---

## 5. Design decisions and stated reasons

| Decision | Stated reason | Source |
|-|-|-|
| Point estimates unchanged: keep the decay-weighted average and additive regional swing; uncertainty is a layer on top; sample size not added to weighting. | Settled in discussion ("do not re-litigate"); the engine must reproduce the published projection at zero error. | `WM/plan.md:55-60,275-276` |
| **Regional swing from poll crossbreaks.** | **No reason is recorded.** It is the pre-existing model, listed as "Existing model (unchanged)". The only evaluative remark is the independent note's "Regional swings provide a reasonable, interpretable baseline". | `WM/issue.md:41-75`, `WM/independent-note.md:21` |
| Region with no crossbreak rows falls back to the national average; NI held at baseline (GB polls collapse NI parties into Other); empty regional columns excluded; a party gets national/regional error only where it has a real poll average ≥0.5 pt. | Placeholders are not observations of zero support; before the rule the SNP picked up a national error in every English seat. | `WM/issue.md:64-65,248-253`, `WM/briefs.md:394-401,696-705` |
| Correlated national → regional → seat error structure, not independent seat errors. | "538's 2016 lesson: it makes national odds far too confident." | `WM/plan.md:287-288`, `WM/briefs.md:334-338` |
| Not sampling error only. | Real multiparty poll variance ≈2× nominal (Chen et al., POQ 2023); final UK polls miss by ≈2 pt (Jennings & Wlezien 2018). Literature, not measured here. | `WM/plan.md:279-281` |
| No Kalman/Bayesian aggregator, no browser-side MC. | Would move point estimates; heavy toolchain; duplicates the error model. | `WM/plan.md:282-286` |
| **λ centred at 0** although all four λ̂ > 0. | "Centred on 0 so the simulations stay centred on the published projection"; applying the mean "would move point estimates". User decision; listed as out of scope for the fix thread and carried into 0003. | `WM/issue.md:226-228,283-284`, `WM/plan.md:186-189`, `FX/plan.md:21`, `I3/decisions.md:10` |
| One shared λ per simulation for all parties and regions. | "so seats move together". | `WM/plan.md:112-113` |
| "Others" always additive; λ only for named parties with regional baseline ≥1 pt. | Others pools unrelated local candidates (Islington North example). | `WM/briefs.md:402-406` |
| σ_nat as RMS, not SD; elections equally weighted; all parties kept, including UKIP 2017. | "A consistent industry-wide bias is still error." User decisions. | `WM/issue.md:354-357`, `WM/plan.md:870` |
| PollBase as the single final-poll source; final-poll rule (fieldwork ending within 3 days, published by polling day, last poll per pollster, equal pollster weight). | One curated source per series. | `WM/plan.md:106-107,869` |
| σ_seat by MAD, pooled across the four pairs. | So one-off outliers "don't inflate σ_seat"; pooled by user decision although 2024 alone gives 6.30. | `WM/issue.md:403-405`, `WM/briefs.md:632-633` |
| Calibrate in engine units, per-cell centring correction. | History shows realised zero-sum errors; the engine draws raw then centres, shrinking a big party's error to ≈82%. | `WM/plan.md:870-871`, `WM/briefs.md:559-568` |
| Share scaling s(p) = √(p(1−p))/√(0.21). | "A party on 3% can't plausibly be 5 points out." | `WM/issue.md:157-167`, `WM/briefs.md:340-341` |
| Zero-sum centring ẽ = e − q·Σe. | An overstated party implies others understated; small parties stay small. | `WM/plan.md:115-117` |
| Sampling term drawn as a zero-sum multinomial, not centred. | Centring halved the sampling variance (review fix). | `WM/briefs.md:407-427` |
| Design effect 1.5, n_eff cap 3000, n = unweighted decided base. | Literature 1.5–2 for UK online panels; cap guards mis-parsed n; shares exclude don't-knows. | `WM/issue.md:117-122`, `WM/plan.md:125-133` |
| Nowcast framing, no time-to-election drift. | "If an election were held today." | `WM/plan.md:97-99` |
| 90% intervals everywhere; 10,000 sims; seed = date ordinal. | Reproducible, stable backfill. | `WM/plan.md:72,196-198` |
| Majority threshold 326; Sinn Féin abstention not modelled. | Stated, no reason. | `WM/issue.md:313` |
| **17/20 gate**, never lowered, older outcomes never added to its denominator. | "Do not broaden a prior against the known 2024 miss, lower 17/20, or silently postpone the requirement." The number itself has no recorded derivation (17/20 = 85%, below the nominal 90% of 18/20). | `FX/plan.md:137,140,508`, `I1/decisions.md:14,52`, `I3/plan.md:28` |
| **Equal transition weights.** | User choice when resolving "how 2024 is weighted in the fit". | `FX/plan.md:323-325` |
| **Training-only fits**; LOO results called retrospective. | "These four transitions have already informed model choice... not fresh external validation." | `FX/assessment.md:45`, `FX/plan.md:129,138` |
| Cluster definition: party × nation × three baseline-share bands. | User choice. | `FX/plan.md:323-325` |
| Experiment offline first; no engine infrastructure before the gate passes. | User chose investigation over "build it switched off and defer 17/20". | `I1/decisions.md:8-10` |
| More history before new assumptions; scope A (1997→2001, 2005→2010), not the 1980s. | Recommended route; risk accepted. | `I1/decisions.md:11,13` |
| Every new term off by default, own child RNG stream appended after the existing four. | Keeps existing draws bit-identical. | `FX/plan.md:51,106` |
| Ship as built, refine afterwards; no caveat label. | "Producing something that works and refining it after is best." | `I1/plan.md:20-24`, `I1/decisions.md:16,18` |
| Ship UK only. | US waits for the full data pipeline and a more refined UK model. | `I1/decisions.md:21` |
| Headline: MC median, then mean with largest-remainder rounding; finally UNS by default with opt-in uncertainty and a beta note. | The UNS line ("Labour majority: 58", 354 seats) contradicted the MC line (319 seats, majority 44%, hung 56%); the user wanted the table to add to 650. | `I1/plan.md:99,351,367`, `I1/decisions.md:44-45` |
| Poll weighting 15-day half-life / 60-day window. | Chosen after a 365-day lookback slipped into the first backfill; no accuracy argument recorded. "Calibration isn't affected" because σ_nat is fitted on final-poll errors (3-day window). | `I1/plan.md:348` |
| US: one curated source per series; keep generic-ballot aggregates with calibrated aggregate error; calibration is a go/no-go gate. | Westminster/PollBase precedent; aggregates are not fresh respondents. | `US/plan.md:35,18,313` |

---

## 6. Known weaknesses, unverified assumptions, missing data (as the records flag them)

Westminster:
- **Only four election pairs** inform σ_λ and the conversion gate (`WM/issue.md:421`, `MR:53`). 9 elections inform σ_nat.
- **σ_reg = 1.5 is a guess**; no historical regional poll data (`WM/issue.md:422`, `MR:350`).
- **No full-pipeline backtest is possible**: "Historical polls before July 2024 are not stored" (`MR:353`); the published 90% intervals "have not been validated end to end" (`MR:37`).
- **Calibration estimator ≠ deployed estimator**: σ_nat is from final-poll averages; the runtime uses a decayed multi-week average (`MR:351`, `WM/independent-note.md:119`).
- **Boundaries.** Calibration uses three old-boundary pairs plus 2019 notional→2024 (`WM/issue.md:381-382`). "Is the 2019 notional result trustworthy enough to calibrate against?" was raised and not answered (`WM/briefs.md:531-535`). 2005 is notional too in the fixture.
- **Pre-2010 history.** 1997→2001 and 2005n→2010 exist only as an offline fixture with unnamed minor parties (349 rows), no independent totals, Green naming gaps (English Greens named in only 176 seats, GIT44 `conversion-prototype-method.md:104-105`), and are not in `elections.db` (`I1/plan.md:261,265`, `I3/plan.md:31`). 1983–92 unverified (`I3/plan.md:45`). 2001→2005 was not acquired.
- **Open data-quality issue:** the DB's 2010 NI rows have no Conservative row (UCUNF apparently stored as UUP) and no UUP votes in three seats; it also feeds 2010→2015 (`I1/plan.md:266`).
- **SNP absent from σ_nat** (PollBase has no SNP column) (`WM/plan.md:869`). Scotland and Wales not checked separately (`WM/independent-note.md:73`).
- **New parties.** In 2019n→2024 Reform and the Brexit Party are dropped from the λ/σ_seat cells (946 cells) (`WM/plan.md:869`). Cells with p⁰ = 0 are excluded as "a new candidacy, not a swing" (`WM/issue.md:414-416`).
- **Single λ for all parties** although per-party λ̂ differ sharply (2024 Con +0.82 vs Lab +0.12; 2015 SNP −0.36) (`WM/briefs.md:603,609-610`, `WM/independent-note.md:83-87`).
- **Gaussian tails** at seat and national level (`WM/briefs.md:483-484`, `MR:118-120`).
- **Clamp and renormalise** can shift expected shares near zero (`WM/independent-note.md:101`).
- **Fixed deff, cap and decided_fraction**; house effects not modelled; a frequent pollster can dominate (`WM/independent-note.md:109-115`, `WM/briefs.md:294-296`).
- **NI** held at baseline plus seat noise; Sinn Féin abstention not modelled (`MR:352`).
- **Sparse windows** in Aug–Dec 2024 (`MR:251-255`).
- **UK-basis polls** (Savanta, Survation, Techne 2024) used as published in σ_nat (≈2.5% relative understatement) (`WM/plan.md:869`).
- **The benchmark is not exact conditioning**: actual regional swing is the central input; simulated regional totals drift (`FX/assessment.md:43`).
- **Experiment fits are not identified**: "summary fit and bounded profiles do not identify every component" (GIT44 report `limitations`; `FX/assessment.md:71`).
- Historical backfill runs "apply the current model assumptions to historical polls; they are not archived forecasts or independent calibration evidence" (`WM/briefs.md:1001`).

US: see 4.3 and 4.4, plus `MR:354-367` (House geography unresolved; local floor = race scale by assumption; +1.67 bias untreated; RCP final average is a proxy for the deployed multi-provider blend; Senate generic-ballot loading of 1 is an assumption; vote-stage/population transport unaccepted; President allocation and baseline provenance unaccepted).

---

## 7. Measured vs suspected

Where the records make the distinction themselves:
- The independent note raised correlated seat errors as "an inference about the present model's structure, not a demonstrated measurement" (`WM/independent-note.md:77`); the audit then says "The backtest above demonstrates it" (`MR:108`).
- LOO results after the first attempt are "retrospective diagnostic evidence, not untouched validation" (`FX/assessment.md:69`).
- The failed fits "do not prove that every correlated conversion model must fail" (`FX/assessment.md:39`).
- US: "Every candidate acceptance flag remains false"; proposals are listed apart from fitted values (`US/plan.md:737`; `accepted=false` again at `US/plan.md:822`); the PCA of state swings is "source characterization, not calibrated poll error" (`FX/plan.md:382`).
- The anchor diagnostics "do not establish complete calibration or remove candidate effects" (`AN/assessment.md:13`).

My classification where the records do not say:

| Claim | Status | Why |
|-|-|-|
| 12/20 coverage; per-cell intervals; 2024 misses | Measured | Saved outputs; reproduced twice (`FX/plan.md:302,456`). |
| Conversion error is "close to absent" | Measured | Model SD 6–8 seats vs realised RMS 36/48. |
| The missing piece is *correlated* seat deviations from "tactical voting, vote efficiency and party-specific concentration" (`MR:78`) | Suspected mechanism | No decomposition by cause was run; 2a-L1 was designed to do it and never ran. |
| "The miss looks like projection bias rather than missing spread" (`I3/plan.md:43`) | Suspected, with supporting measurement | λ=1 still gives Lab 354 vs 411 (measured); the formal split was never done. |
| "The misses are directional: the model under-calls landslides" (`I3/plan.md:25`) | Pattern from two cases | 2024 and 1997→2001 only; see appendix for how different the two are. |
| Published odds "likely overconfident" in a five-party race (`MR:107`) | Inference | Extrapolated from 2024; no multi-party validation exists. |
| Kurtosis 22.6, tail shares, favourite losses | Measured | |
| t₄ / t₉ would be better | Partly measured | Variants move numbers in the right direction; none validated. |
| σ_nat 2.94, σ_seat 4.90, σ_λ 0.38, mean λ 0.34 | Measured (fitted) | Sample sizes 9, 4, 4. |
| σ_reg 1.5, deff 1.5, cap 3000, likely_voters 0.9 | Assumed | Labelled guess/literature in the records. |
| 2024's wide seat spread is "tactical voting and the uneven Reform surge both landing in the residual" (`WM/briefs.md:611-612`) | Suspected attribution | Spread measured (6.30), cause asserted. |
| The 354 vs 317 gap is "the cost of error falling on Labour's many narrow seats" (`I1/issue.md:7`) | Explanation, measured only on another date | `RES/wm_bias.txt:58` shows seat noise alone moving 300 → 286 on 2026-10-22; not re-measured for 2026-10-30. |
| 37 runs with central outside range are "asymmetric seat noise around the post-landslide projection" (`WM/plan.md:1262`) | Asserted | Accepted without a check. |
| House effects add "roughly 5–9% of national variance" (`MR:263`) | Derived, derivation unclear | See doubts below. |
| "Historically SNP Westminster polling errors were 2–5 pt (2017, 2024)" (`MR:269`) | Unsourced in the records | PollBase table has no SNP column. |
| "Calibration isn't affected" by the window change (`I1/plan.md:348`) | True of the fit inputs; validity untested | The estimator mismatch (section 6) widened or narrowed by the change was not measured. |
| US-1 "≈15 pt margin SD on every polled race" | Derived from the fitted boundary scale | One cycle. |
| US-2 regional clustering | Measured table, no saved output | "Demographically" is not measured. |
| Senate legacy shift +5.35 pt; anchor means | Measured | Saved outputs. |

---

## 8. Things that looked internally inconsistent or doubtful

1. **12/20 vs 13/20 baselines score a different fifth cell in 2024.** The audit's 2024 fifth party is "Others" (7 vs 1–3, a miss: `RES/wm_seat_total_backtest.txt:24`). The experiment's no-cluster controls score Sinn Féin (7 vs 6–8, a hit; "party 13" in `FX/plan.md:479`). So 12 → 13 is not a model effect. The planner notes record both numbers (`FX/plan.md:456,460`) without explaining the difference. Verified from the report in `44dd8336` (appendix).
2. **15/20 comes from wider intervals only.** In every cluster variant the two extra cells are 2010→2015 Con and Lab, covered because the interval widens (e.g. 296–334 vs 304–327) while the median stays at 316 against an actual 330 (appendix). In Attempt A all 15 non-2024 cells are covered because the cluster scale is 7.3 pt once 2024 is in training.
3. **The experiment's "Gaussian control" is not the shipped model.** Its seat scale is 5.9–7.4 (moment fit on the total second moment), not the shipped MAD-based 4.90 (appendix; `FX/plan.md:314` says the audit-compatible baseline was kept separately).
4. **The 0.15-pt vote-mean guard fails in the no-cluster controls too** (all four in the four-transition run; 7 of 8 variants in H3), so it is not specific to the cluster term (appendix; `I1/plan.md:268`). The shipped run sits at exactly 0.15 for Others (`RES/wm_bias.txt:16`).
5. **The 20 cells are uneven evidence.** Three of the twelve hits are DUP (8–10 seats, NI barely modelled) and the fifth 2024 cell is Others or Sinn Féin. The contest between the top two is 8 cells, of which 4 miss. My observation; the records do not discuss it.
6. **"Landslide" lumps two different misses.** For 1997→2001 the deterministic count is 402 vs 411 actual (9 short) and the MC median is 392, so most of the gap is the noise shift. For 2024 the deterministic count is 333 vs 411 (78 short) and the MC median is 342, so it is almost all projection bias, with noise shifting the other way (appendix; my reading, not in the records).
7. **House-effect numbers.** `MR:50` says 0.6–1.0 pt; `MR:263` and the results file say 0.45–1.00. "5–9% of national variance" does not follow from the per-party figures (0.92² / 2.36² is 15% for Reform, 1.00² / 1.83² is 30% for the Greens).
8. **US-2 table vs inventory.** The table has 25 + 15 + 16 = 56 state rows (`MR:231-235`); the inventory says 53 final-state averages plus 3 national (`US/plan.md:713,848`). No results file for that check.
9. **US-2 data source.** Chosen on 2026-10-28 (historical state-swing factors, `FX/plan.md:330-332`) but listed as open in 0003 (`I3/decisions.md:18`, `I3/resume.md:26`).
10. **Stale cross-references.** `I3/decisions.md:7` and `I3/plan.md:142` say US 4a stays in 0001; it moved to 0004 the same day (`I1/decisions.md:21,23`). `I1/resume.md:9` says the PR is still open.
11. **Seed-spread figure.** Audit 0.33 pp, harness 0.266 pp (`FX/plan.md:306-308`).
12. **Review emphasis.** W-8 cites 2024's lead z of 1.75, but 1992 is larger (−2.11) (`RES/wm_national_loo.txt:2`). 2017 has the largest RMS z (4.19), driven by UKIP.
13. **The 17/20 threshold has no recorded derivation**, and at 85% it is below nominal 90% coverage.
14. **Central count instability.** The same date gives Labour 317, 354 or 358 depending on the window (section 1.13). The records treat this as a settings choice; no accuracy evidence was used to pick 15/60.
15. **How new entrants were handled in the 2024 backtest is not stated.** `WM/plan.md:869` says Reform cells are excluded from the λ/σ_seat fit; `WM/plan.md:870` says predicted shares renormalise over "every party with votes anywhere at either election". Worth checking in code whether Reform's 14% is in the 2019n→2024 backtest vector at all.

---

## Appendix: per-fold numbers from the experiment reports in commit `44dd8336` (not planner records)

Extracted read-only with a scratch script from `uncertainty_conversion_prototype_report.json` (four transitions) and `uncertainty_conversion_historical_report.json` (six transitions). Format: actual vs 5–95% interval (median; deterministic). Full dumps: `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/proto_dump.txt` and `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/h3_dump.txt`.

### Four-transition run: variant summary

| Variant | Covered | RMS leader/runner | Failed gates |
|-|-|-|-|
| no cluster, Gaussian seat, Gaussian λ | 13 | 4.13 / 4.15 | coverage, RMS, vote-mean |
| no cluster, Gaussian, predictive λ | 13 | 3.21 / 3.02 | coverage, RMS, vote-mean |
| no cluster, Student, Gaussian λ | 13 | 4.55 / 4.21 | coverage, RMS, vote-mean |
| no cluster, Student, predictive λ | 13 | 3.51 / 3.05 | coverage, identification, RMS, vote-mean |
| cluster, Gaussian, Gaussian λ | 15 | 4.01 / 4.02 | coverage, RMS, vote-mean |
| cluster, Gaussian, predictive λ | 15 | 3.09 / 2.92 | coverage, stability, RMS, vote-mean |
| cluster, Student, Gaussian λ | 15 | 3.11 / 2.99 | coverage, identification, stability, RMS, vote-mean |
| cluster, Student, predictive λ (candidate) | 15 | 2.72 / 2.47 | coverage, identification, stability, RMS, vote-mean |

RMS reference interval ≈0.40–1.57 in every variant.

### Four-transition run: control vs candidate, per fold

| Fold | Variant | Fit (seat / cluster / ν) | Con | Lab | Third | Fourth | Fifth |
|-|-|-|-|-|-|-|-|
| 2010→2015 | control | 6.887 / 0 / – | 330 vs 304–327 (315; 316) miss | 232 vs 235–256 (246; 247) miss | SNP 56 vs 46–54 miss | LD 8 vs 4–28 | DUP 8 vs 6–9 |
| 2010→2015 | candidate | 4.134 / 1.388 / 3 | 330 vs 294–331 (314) | 232 vs 228–263 (246) | SNP 56 vs 44–55 miss | LD 8 vs 2–35 | DUP 8 vs 6–9 |
| 2015→2017 | control | 7.185 / 0 / – | 317 vs 305–325 | 262 vs 259–281 | SNP 35 vs 26–37 | LD 12 vs 8–16 | DUP 10 vs 8–11 |
| 2015→2017 | candidate | 3.755 / 1.359 / 2.5 | 317 vs 298–331 | 262 vs 251–285 | SNP 35 vs 27–39 | LD 12 vs 7–16 | DUP 10 vs 8–11 |
| 2017→2019 | control | 7.447 / 0 / – | 364 vs 345–366 | 202 vs 197–217 | SNP 48 vs 43–51 | LD 11 vs 6–25 | DUP 8 vs 6–10 |
| 2017→2019 | candidate | 3.814 / 2.201 / 2.5 | 364 vs 334–375 | 202 vs 187–226 | SNP 48 vs 43–53 | LD 11 vs 4–28 | DUP 8 vs 6–10 |
| 2019n→2024 | control | 6.439 / 0 / – | 121 vs 192–230 (212; 223) miss | 411 vs 328–357 (342; 333) miss | LD 72 vs 45–60 miss | SNP 9 vs 12–21 miss | SF 7 vs 6–8 |
| 2019n→2024 | candidate | 2.933 / 1.352 / 2.25 | 121 vs 181–242 (214) miss | 411 vs 317–361 (338) miss | LD 72 vs 41–64 miss | SNP 9 vs 11–21 miss | SF 7 vs 6–8 |

Standardised leader/runner misses in the 2024 fold: control z = +7.89 / −7.89; candidate +5.19 / −4.74. In the cluster-Gaussian variants the 2024 fold's fitted cluster scale is 0.000 (training without 2024 finds no cluster variance).

### Six-transition run (H3): variant summary

| Variant | Covered (gated 20) | Report-only (10) | RMS leader/runner | Failed gates |
|-|-|-|-|-|
| no cluster, Gaussian, Gaussian λ | 13 | 6 | 4.55 / 4.66 | coverage, RMS, vote-mean |
| no cluster, Gaussian, predictive λ | 13 | 6 | 4.11 / 4.04 | coverage, RMS, vote-mean |
| no cluster, Student, Gaussian λ | 13 | 6 | 4.88 / 4.73 | coverage, stability, RMS, vote-mean |
| no cluster, Student, predictive λ | 13 | 6 | 4.39 / 4.07 | coverage, stability, RMS, vote-mean |
| cluster, Gaussian, Gaussian λ | 15 | 8 | 3.32 / 3.48 | coverage, RMS |
| cluster, Gaussian, predictive λ | 15 | 8 | 3.14 / 3.20 | coverage, RMS, vote-mean |
| cluster, Student, Gaussian λ | 14 | 7 | 3.52 / 3.51 | coverage, RMS, vote-mean |
| cluster, Student, predictive λ (candidate) | 14 | 7 | 3.32 / 3.22 | coverage, RMS, vote-mean |

### Six-transition run: candidate per fold

| Fold | Fit (seat / cluster / ν / σ_λ) | Cells |
|-|-|-|
| 2010→2015 (3/5) | 3.795 / 1.067 / 3 / 0.338 | Con 330 vs 298–329 miss; Lab 232 vs 231–261; SNP 56 vs 47–55 miss; LD 8 vs 3–28; DUP 8 vs 6–9 |
| 2015→2017 (5/5) | 3.808 / 1.085 / 3 / 0.296 | Con 317 vs 302–330; Lab 262 vs 253–282; SNP 35 vs 28–39; LD 12 vs 7–15; DUP 10 vs 9–11 |
| 2017→2019 (5/5) | 3.884 / 1.030 / 3 / 0.350 | Con 364 vs 343–368; Lab 202 vs 194–218; SNP 48 vs 44–52; LD 11 vs 5–25; DUP 8 vs 7–10 |
| 2019n→2024 (1/5) | 3.529 / 1.110 / 3 / 0.248 | Lab 411 vs 322–358 (339; 333) miss; Con 121 vs 188–237 (214; 223) miss; LD 72 vs 43–62 miss; SNP 9 vs 11–21 miss; SF 7 vs 6–8 |
| 1997→2001, report-only (3/5) | 3.984 / 1.311 / 3 / 0.353 | Lab 411 vs 376–407 (393; **402**) miss; Con 166 vs 168–205 (186; **181**) miss; LD 52 vs 40–58 (49; 44); UUP 6 vs 6–9; SNP 5 vs 5–8 |
| 2005n→2010, report-only (4/5) | 4.010 / 1.058 / 3 / 0.343 | Con 306 vs 271–308 (290; 293); Lab 257 vs 243–279 (260; 262); LD 57 vs 58–78 (68; 62) miss; DUP 8 vs 7–9; SNP 6 vs 3–7 |

No-cluster Gaussian control on the report-only folds: 1997→2001 Lab 411 vs 382–401 (392; 402) miss, Con 166 vs 176–198 (187; 181) miss; 2005n→2010 Con 306 vs 278–303 (291; 293) miss, LD 57 vs 59–74 (67; 62) miss.

### Fit definition used by D and H3 (GIT44 `conversion-prototype-method.md`)

- Estimator: joint, simulation-based minimum distance, "not a latent-variable maximum-likelihood fit" (lines 117–120).
- Summaries: total residual second moment, full-loading cluster quadratic moment, 50th/90th/99th percentiles of absolute residuals; objective is the equal-transition mean of five squared standardised differences (lines 130–134).
- Standardisation by the larger of the reference draw SD, 0.001 and 5% of the reference mean; "estimator weights, not standard errors" (lines 139–142).
- ν grid 2.25, 2.5, 3, 4, 6, 10, 30, Gaussian; scales bounded 0–16 pt; at most 96 objective evaluations per profile (lines 144–152).
- Stability guards: 128 vs 256 draws; variance fractions within 0.10; scales within max(0.25 pt, 20%) (lines 167–169).
- λ: zero-mean, scale = RMS of training λ̂, predictive df = training count (3 or 5); a 25% measurement-overlap warning guard (lines 178–188).
- Gates: ≥17/20; leader/runner RMS within a paired predictive reference; vote-mean tolerance; ≥6,000 evaluation draws (lines 214–221).
