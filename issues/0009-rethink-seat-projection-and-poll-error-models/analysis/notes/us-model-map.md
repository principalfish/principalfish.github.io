# US forecast models on `master`: how polls become projected results

Read from code on `master` @ 63489017 (2026-12-26). Paths are relative to
`/home/philiph/workspace/principalfish.github.io/`. `_common.py` means
`data/models/us/_common.py`. The live database was never opened; every concrete
number below comes from tracked JSON under `uselectionmaps/data/`.

Where a claim depends on what is stored in the database (which polls exist, which
matchups are tracked), it is marked **(DB-dependent, not checked)**.

## 0. The model in one paragraph

All three chambers run one function, `run_simulation` (`_common.py:2202-2407`), differing
only by a `UsModelSpec` (`_common.py:135-186`). It is a deterministic **additive uniform
national swing** on party vote shares, with an optional per-seat blend toward that seat's
own polls. Order of operations:

1. Resolve map + baseline election (`resolve_simulation_scope`, `_common.py:1604-1623`) and
   where the polls live (`resolve_poll_scope`, `_common.py:1711-1768`).
2. Load seats, regions, parties, pollster weights (`build_reference_data`, `_common.py:1560-1601`).
3. Sum baseline votes per seat, nationally, per region (`build_baseline_vote_state`, `_common.py:547-673`).
4. Read polls in the window, one weighted reading per poll (`collect_poll_window`
   `_common.py:1790-1876` -> `collect_poll_readings` `_common.py:676-774`), split into the
   national average (`aggregate_national`, `_common.py:777-833`) and per-seat averages
   (`aggregate_seat_polls`, `_common.py:1123-1258`).
5. Swing per region = national poll share minus national baseline share, per party
   (`compute_region_diffs`, `_common.py:836-919`).
6. Blend polled seats: `alpha = W/(W+k)` (`blend_seat_swings`, `_common.py:1304-1403`).
7. Apply swing to each seat's baseline shares, clamp at 0, renormalise to 100, plurality
   winner, votes at baseline turnout (`project_seat_votes`, `_common.py:1444-1524`).
8. Persist one model election per as-of date and rebuild the trend JSON
   (`persist_projection` `_common.py:2023-2067`, `publish_trends` `data/models/support/trends.py:451-474`).

No randomness, no simulation, no probabilities anywhere in this path (section 6).

## 1. Baselines

| | House | Senate | President |
|-|-|-|-|
| Spec | `data/models/us/run_us_house_model.py:25-36` | `data/models/us/run_us_senate_model.py:250-268` | `data/models/us/run_us_presidential_model.py:33-47` |
| Seat map | "US House Districts 2026" (map 24) | "US Senate 2024" (map 23) | "US Presidential 2024" (map 22) |
| Baseline election | "2026 US House Election" | "2022 US Senate Election", with per-seat overrides | "2024 US Presidential Election" |
| Field projected | every seat with baseline votes (435) | allowlist: 34 states holding a Class-3 seat | 56 elector units (50 states + DC + ME CD-1/2 + NE CD-1/2/3) |
| National poll series lives on | "US House Districts 2024" (generic ballot) | "US House Districts 2024" (same generic ballot) | own map, the tracked head-to-head |
| Seat polls read from | own map (2026) -> finds none, see 3.4 | own map | own map |
| Target cycle | 2028 (implicit) | 2028 (shell `nextElectionYear`) | `target_election_year=2028` |
| Console poll window | 60 days | 60 days | 120 days |

The cycle rolled on 2026-11-07 (commit 2f87352b). Before that the House spec was the
**2024** result on the **2024** district map and the Senate was the 2026 Class-2 field on
the 2020 result. The published trend files are still that archived 2026 series (last
point 2026-11-01); `data/docs/us-results.md:132-153` says the 2028 models have not been run.

### How the baseline is chosen

- Hard-coded names in each `SPEC`. `resolve_simulation_scope` requires the baseline
  election to sit on the spec's own map (`_common.py:1618-1621`), which is why the House
  spec moved to the 2026 map with a comment saying so (`run_us_house_model.py:26`).
- **Senate field.** `next_senate_class()` reads `senateClassCycle` and
  `parliamentFeatures.us_senate.nextElectionYear` from
  `uselectionmaps/data/map-modes-shell.json` (`run_us_senate_model.py:102-117`, resolver
  `data/export/manifest.py:295-316`). `class_state_allowlist()` then reads
  `uselectionmaps/data/results/senate-current.json` and keeps states with a member of that
  class (`run_us_senate_model.py:120-143`). Today that gives 34 states. If the snapshot is
  unreadable the allowlist is `None` and every baseline-contested seat is projected
  (`run_us_senate_model.py:233-244`).
- **Senate per-seat baselines.** Two shell keys, parsed by the export's own parsers:
  `senateSpecialElections` (specials held in `nextElectionYear`, added to the allowlist;
  currently `[]`) and `senateBaselineOverrides` (currently Florida and Ohio, class 3 ->
  `2026-us-senate`). `run_us_senate_model.py:146-230`, `data/export/manifest.py:209-292`.
  The model resolves manifest ids to election rows in `resolve_special_baselines`
  (`_common.py:1626-1677`) and `resolve_seat_baselines` (`_common.py:1680-1708`); an
  unknown id raises.
- **How overrides enter the maths.** `build_baseline_vote_state` reads the spec's election
  for every seat except the overridden ones, and each override election only for the seats
  pointed at it (`_common.py:592-625`). The overridden seats' votes then go into the same
  national and regional totals as everyone else's (`_common.py:634-658`).
- The module-level `SENATE_SPECIALS` / `SENATE_BASELINE_OVERRIDES` are computed at import
  (`run_us_senate_model.py:247-248`), using `date.today().year` to expire a passed cycle
  (`run_us_senate_model.py:175-182`).

### Uncontested seats, and seats with no major-party opponent

Handling happens at results conversion, not in the model:

- NYT reports no votes for an unopposed race. The converter gives the sole candidate the
  earlier 538 totals when it has them, otherwise a **nominal 100 votes**
  (`data/importers/results/us/nyt/convert.py:69-73`, `:505-527`). Example in the current
  baseline: FL-10 = Democratic 100 votes.
- Candidates sharing a party key are merged into one party line
  (`convert.py:484-494`). So a same-party top-two race (flag `sp`) becomes a single party
  at 100%: nine California districts in the 2026 House file, Alaska in the 2022 Senate file.
- The model then treats such a seat like any other: baseline shares `{party: 100}`
  (`baseline_shares_for_seat`, `_common.py:460-472`), swing added per party, clamp, renormalise.
  Consequence: the absent party gets `max(0, 0 + swing)` (`_common.py:1487-1491`), so a
  positive national swing manufactures a small share for a party that fielded nobody
  ("phantom party"). The winner cannot flip unless the swing exceeds about 50 points.
- A seat whose baseline total is zero or negative is skipped entirely and emits no rows
  (`_common.py:1474-1476`).
- A seat with an independent rather than a major-party opponent keeps the independent's
  baseline share with zero national swing (section 5). Examples in the 2028 Senate field:
  Utah 2022 R 53.2 / Independent 42.8 / no Democrat; North Dakota 2022 Independent 18.5.
- Turnout for a nominal seat is 100 votes, so it barely registers in national vote share.

## 2. The national poll average

### Which polls

- House and Senate: polls on the map "US House Districts 2024" with `seat_id IS NULL`
  and `matchup` equal to that map's national tracked matchup, normally `None`
  (`_common.py:1728-1737`, filter `_common.py:805`). The Senate has no series of its own
  (`run_us_senate_model.py:260-262`).
- These are **not individual polls**. Wikipedia has no individual generic-ballot polls,
  so the importer takes the "Generic congressional ballot aggregate polls" table: one row
  per aggregator, dated by its "Dates updated" column, the closing "Average" row skipped
  (`data/importers/polls/us/us_wikipedia_polls.py:215-230`, `:793-815`;
  `data/importers/polls/us/us_polls_common.py:557-599`). Each import of a changed row is
  a new "poll" by that aggregator's "pollster".
- President: national polls (`seat_id IS NULL`) on "US Presidential 2024" whose `matchup`
  equals the one the user picked at `/president/matchup`. Without one the run exits 2
  and writes nothing (`_common.py:1739-1749`, `:2867-2871`). Every other pairing is ignored.
- The importer URLs are hard-coded to the **2026** House and Senate articles and the 2028
  presidential articles (`us_wikipedia_polls.py:74-91`).

### Window, decay, weights

- A poll counts when its fieldwork **end** is in `[since_date, as_of_date]`
  (`_common.py:709-710`).
- Weight = `exp(-ln2 * days_since_end / half_life) * pollster_weight` (`_common.py:712-720`).
- `--half-life-days` default **30** (`_common.py:2616`).
- `--since-days-back` default **30** on the CLI (`_common.py:2628`); the console passes
  **60** for House and Senate and **120** for President
  (`data/console/us/models.py:200`, `:210`, `:221`). A retrospective backfill uses
  `--lookback-days`, default **365** (`_common.py:2636`). Three different windows.
- Pollster weight: `None` -> 1.0, negative -> 0 (`data/models/support/polling.py:17-21`).
  The US importer creates every pollster at `weight=1.0` (`us_wikipedia_polls.py:1737-1741`),
  per chamber (`<slug>_us_house` etc.), so weights are flat unless hand-edited.
- **Not used**: sample size (stored on `polls.sample_size`, never read by the model),
  population (LV/RV/A, parsed but not stored), partisan sponsor tags (shown at review
  only), house effects, any poll-quality rating.
- **As-of cap.** A single-date run moves `as_of_date` back to the fieldwork end of the
  latest contributing poll and keeps the window length (`_common.py:2886-2908`,
  `data/models/support/polling.py:81-112`). There is no lower bound, so with no newer
  polls the forecast stays frozen on the last poll's date indefinitely. With no polls at
  all there is no cap, the swing is zero and the run writes the baseline as today's point.
- Missing dates between the last stored run and the capped as-of are back-filled daily
  (`dates_to_run_for_cfg`, `_common.py:2169-2196`).

### Undecideds, others, normalisation

- Each poll's rows are summed per party within the poll (`_common.py:738-749`), so two
  same-party candidates count once.
- The national average is a **per-party weighted mean of raw topline percentages**
  (`_common.py:814-816`, `weighted_average` `_common.py:396-404`). Nothing is rescaled:
  undecided and "other" columns are never imported
  (`_common.py:428-432` says so) and the remaining shares are left summing to roughly 85-95.
- Each party is averaged over the polls that include it, with its own weight total.
- "Others", Libertarian, Green, Independent have no national reading, so no national swing.

## 3. Swing

### 3.1 National swing

Per party, in percentage points, additive:

`national_swing[p] = weighted mean raw poll share[p] - baseline national share[p]`
(`_common.py:870-878`).

- **Not two-party**, despite the runner docstrings saying "two-party" (`run_us_house_model.py:4`,
  `run_us_presidential_model.py:4`). Democratic and Republican each get their own delta.
- The baseline national share is the share of **all votes cast** in the projected seats
  (`_common.py:653-658`). So a raw topline (which leaves undecideds out) is compared with a
  share of votes cast: both major parties' swings are biased downward by the undecided
  share. The later per-seat renormalisation hands those points back proportionally.
- Net effect on who wins a two-party seat: the seat's margin moves by
  `(poll D - poll R) - (baseline D - baseline R)`, i.e. a uniform swing in the **raw**
  poll margin. The projected margin is then scaled up by `100 / (100 + sum of swings)`.
- What "national baseline" means differs by chamber:
  - House: all 435 districts of the 2026 result. In the tracked file that is D 56.4 / R 42.1,
    including the nine single-party California seats and nominal-vote seats.
  - Senate: **only the 34 allowlisted seats**, from their own baseline elections
    (`seat_id_filter`, `_common.py:621-622`). That is the 2022 Senate vote in 32 states
    plus Florida and Ohio 2026: D 50.0 / R 47.8. It is compared with the **House** generic
    ballot. For reference the 2022 House national vote in the tracked file is R 50.7 / D 47.8.
  - President: statewide units only; the five ME/NE district units are left out of the
    national total when their parent state has votes (`_common.py:532-544`, `:629-642`).

### 3.2 Regional swing (9 Census divisions)

- Seats carry a `region_id` for one of the 9 divisions
  (`data/importers/results/us/regions.py`).
- `compute_region_diffs` supports a regional path: if a region has its own poll rows it
  swings by `region poll - region baseline` (`_common.py:895-901`); otherwise it takes the
  national swing delta (`_common.py:902-905`).
- **The regional path is dormant.** The US importer writes every poll row with
  `region_id=None` (`us_wikipedia_polls.py:1762`, `:1937`), so every region receives the
  identical national swing. The divisions change nothing in the projection today.
- A seat with no `region_id` gets **no swing at all** (`_common.py:1482-1485`). All seats
  in the tracked result files have a region.

### 3.3 Fallback order for a seat's swing

1. The seat's own blended swing, if it has usable polls (`_common.py:1480`).
2. For `Maine CD-n` / `Nebraska CD-n`: the parent state's blended swing, if the state was
   blended (`_common.py:1367-1377`, parent lookup `data/core/us_geography.py:302-323`).
3. The seat's region swing, which today equals the national swing.
4. Zero, when the party has no national reading or the seat has no region.

### 3.4 Seat and state polls: the blend

Which polls count (`aggregate_seat_polls`, `_common.py:1190-1212`):

- Seat-scoped polls on the **spec's own map**, for seats this run projects
  (`_common.py:1835-1864`).
- Senate and House (`per_seat`): only polls carrying the seat's tracked matchup. That is
  set automatically to the race's lead Wikipedia table (`us_wikipedia_polls.py:1958-2003`)
  or overridden by hand. A seat with no tracked row contributes nothing; a row with a
  NULL matchup means "ignore this race".
- President (`national`): state polls carrying the national tracked matchup.
- **House district polls are not used on master.** The importer stores them on
  "US House Districts 2024" (`us_wikipedia_polls.py:232-241`) while the model reads seat
  polls from "US House Districts 2026". `data/docs/us-results.md:144-146` confirms it.
  Nothing warns at run time.

Averaging:

- Each reading is first rescaled so its named candidates sum to 100
  (`decided_vote_shares`, `_common.py:425-439`, applied at `:1207`). This is the opposite
  convention from the national series, which stays raw.
- A reading that lacks a **material** candidate is dropped: one whose mean raw share over
  the race's complete readings is at least `MATERIAL_CANDIDATE_SHARE = 10.0`
  (`_common.py:121`, rule `_common.py:980-1120`). With no complete reading, a missing
  major-party candidate blocks and anyone else does not.
- Per-party weighted mean of the decided shares; `W` is the sum of reading weights for
  the seat (`_common.py:1226-1246`).

Blend, per party (`_common.py:1379-1399`):

`swing = alpha * (target - base) + (1 - alpha) * fallback`, `alpha = W / (W + k)`

- `k` = `--seat-prior-weight`, default **1.0** (`_common.py:2657-2667`). One fresh
  full-weight poll gives 0.5, three give 0.75 (`poll_blend_alpha`, `_common.py:442-457`).
- `base` = the seat's baseline share of all votes cast.
- `target` = the party's decided share in the seat's polls.
- **Party missing from the seat's polls**: `target = 0`, so it is pulled toward zero in
  proportion to alpha (`_common.py:1396-1397`). Exception: a party literally named
  "Other"/"Others" keeps the fallback (`_common.py:1393-1395`, `is_others_party` `:407-422`).
- A party that appears only in seat polls is added to the party universe so it can be
  projected (`_common.py:2304-2314`).
- `W` is absolute, not relative: it shrinks as polls age, so alpha falls back toward the
  uniform swing over time. `W` has no cap and no allowance for sample size, pollster
  quality, partisan sponsorship or repeated polls by one pollster.
- `--ignore-seat-polls` skips the whole step (`_common.py:2302`, `:2668-2672`).

## 4. Seat projection

`project_seat_votes` (`_common.py:1444-1524`):

1. Baseline votes -> percentage shares (`_common.py:1478`).
2. For every party in the universe: `max(0, baseline share + swing)` (`_common.py:1487-1491`).
   The universe is every party with baseline votes anywhere, plus polled parties
   (`_common.py:863-864`).
3. If everything clamps to zero, fall back to the baseline shares (`_common.py:1493-1501`).
4. Renormalise to 100 (`_common.py:1503-1506`).
5. Winner = highest share, plain plurality (`_common.py:1507`). No runoff, RCV or
   top-two logic.
6. Vote counts = share x the seat's **baseline turnout** (`_common.py:1512-1522`), rounded
   to integers (`data/models/support/summaries.py:13-23`). Turnout is never modelled.

President:

- 56 units, each winner-take-all. Electoral votes come from the database allocation for
  the target year (`_common.py:2340-2359`, `data/core/electoral_votes.py:77-166`).
- Maine and Nebraska: the statewide unit carries 2 EV and each district 1 EV (visible as
  `ev` in `uselectionmaps/data/results/us-president-forecast.json`). The state and each
  district are projected independently from their own 2024 baselines with the same swing;
  a district inherits its state's blended swing when the state is polled and it is not.
- The EV total is summed in `summarize_votes` (`data/models/support/summaries.py:53-74`)
  for the run log and trend file; the front end recomputes it from unit winners.
- National vote share excludes the district units to avoid double counting.

## 5. Structural factors

| Factor | Modelled? | Evidence |
|-|-|-|
| Incumbency | No | no such term anywhere in `data/models/us/` |
| Open seats / retirements | No | same |
| Candidate quality, fundraising | No | same; only via seat polls |
| Fundamentals / midterm penalty / presidential approval prior | No | swing is polls minus baseline only |
| Partisan lean (PVI) or presidential vote by district | No | each chamber uses only its own last result |
| Regional or state elasticity | No | additive uniform swing; regional path dormant |
| Redistricting (House) | Not handled | see below |
| Third-party / independent candidates | Frozen at baseline | see below |
| Top-two / RCV / runoff | Only at results conversion | see below |
| Senate 6-year gap vs national environment then | Not handled correctly | see below |
| Turnout change | No | held at baseline seat total |
| Poll house effects, LV/RV, sample size | No | section 2 |
| Correlated or any error | No | section 6 |

**Redistricting.** The model never moves results between district sets; it requires the
baseline to be on the spec's map (`_common.py:1618-1621`). The archived 2026 forecast swung
the 2024 result on the 2024 lines, so the nine redrawn states (AL, CA, FL, LA, NC, OH, TN,
TX, UT; `data/docs/us-results.md:61-64`) were projected on their old districts. For 2028
the baseline is the 2026 result on the 2026 map, so no transposition is needed unless
lines change again. The results export knowingly compares a redrawn district with its old
namesake (`data/export/manifest.py:26-28`).

**Third parties and independents.** Every independent is the single party "Independent"
(`data/importers/polls/us/us_polls_common.py:650-658`). With no national reading its swing
is zero, so an independent's baseline share carries straight into the next cycle: Utah's
42.8% (McMullin, 2022) stays in the 2028 Class-3 projection, with the Democrat starting
from zero. An independent in seat polls (the Osborn case the comments cite,
`_common.py:1323-1326`, `:2304-2309`) enters through the blend, and the unpolled major party
is pulled toward zero. Sanders and King sit in Class 1, outside the 2028 field. "Others"
keeps its baseline share and is never pulled to zero.

**Top-two / RCV / runoff (CA, WA, AK, LA, GA).** The converter merges same-party
candidates into one party line and uses the deciding round's votes: `rcv-final` for
Alaska, `runoff` for Georgia 2022 (`data/importers/results/us/nyt/convert.py:20-25`,
`:484-494`). The model sees party lines and picks a plurality winner. So a same-party
final (Alaska 2022 Senate, nine CA House seats in 2026) is a 100% one-party baseline, and a
runoff baseline is on runoff turnout. Polls: same-party candidates in one poll are summed.

**Senate and the environment six years ago.** The swing is "House generic ballot now"
minus "aggregate Senate vote of this class's seats at their own baselines"
(`_common.py:621-658`, `:870-878`). That reference is not the national environment of the
baseline year: it depends on which states are in the class, on candidates, and it mixes
2022 results with two 2026 results under one swing. From the tracked files: the 2028
field's reference is D 50.0 / R 47.8 (D+2.2) while the 2022 House vote was R 50.7 / D 47.8
(R+2.8), a gap of about five points of margin.

## 6. Uncertainty

**None for the US models on master.** Evidence:

- `grep -i "uncertain|monte|probab|sigma|interval|band"` over `data/models/us/*.py` finds
  nothing.
- `persist_projection` calls `replace_output` without its `uncertainty=` argument
  (`_common.py:2051-2067`; parameter at `data/models/support/persistence.py:256-265`).
- The only importers of `models.support.monte_carlo`, `uncertainty`, `public_uncertainty`,
  `calibration`, `simulation_replay` are `data/models/westminster/*`,
  `data/console/westminster/uncertainty/*`, `data/console/polls/views.py` (poll margin of
  error display), `data/export/uncertainty.py`, `data/export/payload.py` (the `SeatBand`
  type) and `data/models/support/trends.py`.
- The export attaches uncertainty only when `election.type == ElectionType.model_uns`
  (`data/export/export_elections.py:1584-1586`); `data/export/uncertainty.py:1` is titled
  "The Westminster model run's published uncertainty".
- `trends.py` would merge a stored summary into any scope's trend entry
  (`data/models/support/trends.py:314`, `:367-417`), but US runs never store one. The
  published US trend entries carry only `s`, `v` and (President) `e`; no US file under
  `uselectionmaps/data/` has `hung`, `pm`, `pl`, `vl`, `vh`, `sl`, `sh` or `uncertaintyId`.

What `public_uncertainty.py` does: it is the whitelist between a stored Monte Carlo
summary and the public JSON. It copies named fields only, validates them and rounds them
(shares 1 dp, probabilities 3 dp, whole seats by largest remainder)
(`data/models/support/public_uncertainty.py:1-19`). Entry points: `trend_uncertainty`
(`:324`), `seat_bands` (`:372`), `public_document` (`:496`). Callers:
`data/models/support/trends.py:72-76`, `data/export/uncertainty.py:34`,
`data/export/payload.py:16`, `data/console/westminster/uncertainty/export_preview.py:36`,
`data/console/westminster/uncertainty/hub.py:49`.

History: commit 5a96e52c (2026-11-07, "remove the US work so this branch ships Westminster
uncertainty only") deleted `data/model_support/us_*.py` (simulation, uncertainty,
calibration, validation, Senate/House anchors), the console US uncertainty explorer and
867 lines of `_common.py`. Its message says the work is preserved on
`origin/us-poll-errors-uncertainty` at 44dd8336, including "ungated US model fixes
(Senate House anchor, phantom party, Senate roster per cycle, poll evidence columns)".
That branch's `data/models/us/phantom-party-fix.md` and
`data/model_support/us_senate_anchors.py` address two of the problems in section 10.

## 7. What is published today

Export flag: `EXPORT_US_CHAMBER_FORECASTS = False`
(`data/export/export_elections.py:136-145`). House and Senate model elections are skipped
when selecting the latest runs (`:1188-1205`) and dropped again in `export_pages`
(`:1376-1380`). The presidential forecast is independent of the flag (`:198-210`).

| File (under `uselectionmaps/data/`) | Written by | Fields |
|-|-|-|
| `results/us-president-forecast.json` | export | `schema: pf-results-v4`; `seats[]` with `n` name, `r` region id, `w` winning party id, `p` rows `[party id, votes, name]`, `ev` |
| `map-modes.json` entry `current-us-president` | export | name "2028 Prediction", `type: us_presidential_model`, `mapId 22`, `model: true`, `comparisonElectionId: 2024-us-president` |
| `results/us-president-trends.json` | model runner | per run: `election_id`, `election_name`, `as_of_date`, `parties{id: {s, v, e}}` (units won, national %, EV); 27 entries, last 2026-08-17 |
| `results/us-president-trends_meta.json` | model runner | `as_of_date`, `since_date`, `matchup` ("Vance (R) vs Newsom (D)"), `latest_poll_snippet`, `latest_poll{pollster, fieldwork_start, fieldwork_end}`, `target_election_year` |
| `results/us-house-trends.json`, `us-senate-trends.json` | model runner | same shape with `s`, `v` only; archived 2026 series, last point 2026-11-01 (House D 245 / R 190; Senate 35 seats) |
| `results/us-house-trends_meta.json`, `us-senate-trends_meta.json` | model runner | as above with `matchup: null` |
| `results/us-president-trends-by-state.json` | export | `pf-state-trends-v1`; past results by state, not a forecast (`export_elections.py:1839-1849`) |

Not present: `us-house-forecast.json`, `us-senate-forecast.json`, and no
`current-us-house` / `current-us-senate` manifest entry. The manifest's `files.meta` still
lists all three meta paths (`export_elections.py:2018-2026`). Naming lives in
`data/export/naming.py:213-220`, `:281-288`, `:341-348`; House and Senate would still be
labelled "2026 Prediction" and compare against `2024-us-house` / `2020-us-senate`
(`data/export/manifest.py:35-39`).

The model's persisted output is one `elections` row per as-of date named
`"<prefix> YYYY-MM-DD"` plus `votes` rows of seat, party, vote count, elected flag
(`data/models/support/persistence.py:256-366`). Candidate name is the party name
(`_common.py:2060`).

## 8. Constants, magic numbers, admitted simplifications

| Value | Where | Meaning |
|-|-|-|
| half-life 30 days | `_common.py:2616`; console `data/console/us/model_form.py:28` | recency decay |
| window 30 / 60 / 120 / 365 days | `_common.py:2628`, `:2636`; `data/console/us/models.py:200-221` | CLI default / console House+Senate / console President / backfill |
| `k = 1.0` | `_common.py:216`, `:2657-2667` | seat prior weight |
| `MATERIAL_CANDIDATE_SHARE = 10.0` | `_common.py:121` | missing-candidate rule |
| `OTHERS_PARTY_NAMES = {"other","others"}` | `_common.py:113` | matched by name |
| `MAJOR_PARTY_NAMES = {Democratic, Republican}` | `data/importers/polls/us/us_polls_common.py:1002` | fallback materiality |
| pollster `weight=1.0` | `us_wikipedia_polls.py:1740` | flat weights |
| `UNOPPOSED_NOMINAL_VOTES = 100` | `data/importers/results/us/nyt/convert.py:73` | unopposed baseline |
| "<1%" read as half the bound | `us_polls_common.py:1110-1137` | poll cell parsing |
| `SENATE_MAP_MODE_KEY = "23"` | `run_us_senate_model.py:62` | hard-coded map id |
| `target_election_year=2028` | `run_us_presidential_model.py:46` | EV allocation year |
| 2026 Wikipedia URLs | `us_wikipedia_polls.py:74-77`, `:116-125` | House/Senate poll sources |
| "2026 Prediction" labels, 2024/2020 comparison ids | `data/export/naming.py:341-348`, `data/export/manifest.py:35-39` | stale after rollover |
| `PARTY_ID_ALIASES = {}` | `_common.py:106` | identity map kept for symmetry |

Comments that admit a simplification or a trap:

- Design statement: national-only polling, "state-ready" regional path (`_common.py:9-17`).
- Undecided and Other columns are never imported (`_common.py:428-432`, `:416-420`).
- "Absence is real evidence" for a party missing from seat polls (`_common.py:1322-1328`).
- Turnout held at baseline (`_common.py:1465-1468`, `:1517-1518`).
- The as-of cap exists so "decay-only drift never invents movement" (`_common.py:2824-2826`).
- Rebuild uses the daily window, not the backfill's 365 (`_common.py:2503-2507`).
- The generic ballot is aggregator snapshots because Wikipedia lists no individual polls
  (`us_wikipedia_polls.py:796-799`).
- Redrawn districts compared with their old namesakes (`data/export/manifest.py:26-28`).
- Rollover to-do list (`data/docs/us-results.md:132-153`).

No `TODO` / `FIXME` markers in `data/models/us/`.

## 9. Tests that pin the behaviour

- `data/tests/test_us_model.py` (5,860 lines) is the main one. Classes worth reading:
  `TestComputeRegionDiffs` (204), `TestProjectSeatVotes` (331), `TestCollectPollReadings`
  (536), `TestResolvePollScope` (724), `TestAggregateNational` (829), `TestAsOfCap` (1002),
  `TestDecidedVoteShares` (1377), `TestPollBlendAlpha` (1398), `TestAggregateSeatPolls`
  (1452), `TestBlendSeatSwings` (1639), `TestRunSimulationSeatBlending` (1952),
  `TestSenateBaselineOverrides` (3037), `TestBuildBaselineVoteStateOverrides` (3555),
  `TestSenateSpecialsEndToEnd` (3624), `TestPartialSeatReadings` (4332),
  `TestPresidentialRecordedSummaries` (3373), `TestCandidateUsPollCaps` (5456).
- Cross-model contracts: `data/tests/test_model_support.py`, `test_model_trends.py`,
  `test_model_persistence.py`, `test_model_history.py`, `test_model_dry_runs.py`.
- Electoral votes: `data/tests/test_electoral_votes.py`, `test_presidential_ev_consumers.py`,
  `test_us_electoral_votes.py`.
- Export: `data/tests/test_export_elections.py` (flag test at line 1383),
  `test_export_manifest.py`, `test_export_naming.py`.
- Poll inputs: `data/tests/test_us_wikipedia_polls.py`, `test_us_polls_import.py`,
  `test_us_poll_queue.py`, `test_us_geography.py`.
- Baseline inputs: `data/tests/test_us_results_convert.py` (unopposed and merged seats),
  `test_usa_house.py`, `test_usa_senate.py`, `test_usa_presidential.py` (results importers,
  not the model).
- Uncertainty tests (`test_monte_carlo.py`, `test_public_uncertainty.py`,
  `test_uncertainty.py`) are Westminster only.

## 10. Most questionable for forecast accuracy

1. **Senate swing reference.** House generic ballot minus the class's own aggregate
   Senate vote, with 2022 and 2026 baselines pooled under one swing
   (`_common.py:621-658`, `:870-878`; `run_us_senate_model.py:250-268`). About five points
   of margin away from a House-anchored reference on the tracked data.
2. **Raw toplines against votes cast, and two conventions in one blend.** National shares
   keep undecideds in (`_common.py:814-816`, `:872-878`); seat polls are rescaled to 100
   (`_common.py:425-439`, `:1207`); both are differenced against shares of votes cast and
   mixed by alpha, then renormalised (`_common.py:1487-1506`).
3. **Zero-baseline and frozen parties.** Every party in the universe gets
   `baseline + swing` in every seat (`_common.py:1487-1491`): phantom shares in unopposed
   and same-party seats, and independents carried over at their old share.
4. **Polls have no cycle.** Selection is map + seat + matchup + date only
   (`_common.py:709-710`, `:805`, `:1190-1205`), the as-of cap has no floor
   (`data/models/support/polling.py:81-112`, `_common.py:2886-2908`), Senate seats are
   states rather than class seats, and the importers still point at 2026
   (`us_wikipedia_polls.py:74-77`). A 2028 run would reuse 2026 generic-ballot snapshots
   against a 2026 baseline, and 2026 race polls for states that also have a Class-3 seat
   **(DB-dependent, not checked)**.
5. **House district polls silently unused** after the map move
   (`us_wikipedia_polls.py:232-241` vs `run_us_house_model.py:25-36`, `_common.py:1835-1848`).
6. **National series is an average of aggregator averages**, flat weights, superseded
   snapshots still counted at decayed weight, no sample size, LV/RV, sponsor or house-effect
   adjustment (`us_wikipedia_polls.py:215-230`, `:1737-1741`; `_common.py:712-720`).
7. **Seat blend weight.** `alpha = W/(W+1)` on raw summed weights; one fresh poll of any
   quality moves a seat halfway, and named parties absent from the table are driven to zero
   (`_common.py:442-457`, `:1391-1399`).
8. **Pure uniform swing with nothing structural**: dormant regions
   (`us_wikipedia_polls.py:1762`), plurality on party lines (`_common.py:1507`), baseline
   turnout including 100-vote placeholder seats (`convert.py:73`), three different default
   windows (`_common.py:2616-2636`, `data/console/us/models.py:200-221`), and no
   uncertainty of any kind.
