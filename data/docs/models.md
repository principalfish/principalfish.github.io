# Models

## Run UNS retrospective

From `data/`, use the main runner's retrospective mode:

```bash
./election_data/bin/python models/westminster/run_uns_model.py \
  --start-date <first-date> --end-date <last-date> --continue-on-error
```

Useful options:

- `--start-date YYYY-MM-DD`
- `--end-date YYYY-MM-DD`
- `--lookback-days DAYS` and `--half-life-days DAYS`: a fixed polling window and
  half-life for every date. Leave them out to take each date's from
  [the poll average settings](#how-polls-are-weighed)
- `--dry-run`
- `--reset-existing` / `--no-reset-existing` (retained compatibility flags; both recompute every requested date and retain its previous result until replacement succeeds)

Backfills commit one date at a time. A failed calculation or insertion preserves
that date's previous result; successful neighbours remain committed. With
`--continue-on-error`, other dates still run, but the command reports failed dates
and exits unsuccessfully. The trend cache is regenerated from stored results at
the end, including after partial failure.

The console can run the same backfill, with a preview of what it would overwrite: see
[Run the model over a date range](console.md#run-the-model-over-a-date-range).

### Model input and output policies

These rules apply to Westminster, Holyrood, US House, US Senate and US
President. Their electoral allocation remains specific to each contest.

- **Incomplete national polls:** omission means no new swing evidence. If a
  party's baseline share is 10%, omitting it gives zero swing; explicitly
  reporting 0% gives a swing of −10 percentage points. A new party reported at
  5% starts from a zero baseline and receives +5 points. Shares are then applied
  to baseline turnout and normalised within each seat; zero swing does not
  guarantee an unchanged final share when other parties move.
- **Regional omissions:** a missing regional observation inherits that party's
  national swing. Holyrood applies these rules independently to constituency
  and list polling. When no list polling contributes, its list swing falls back
  to the constituency swing. Latest-poll metadata considers contributors from
  both ballots, with poll ID resolving otherwise equal latest dates.
- **Aliases and weights:** rows for one canonical party are summed inside each
  poll before averaging. Thus 3% `Other` plus 2% `Others` in the same poll is
  5%, counted with that poll's weight once. Missing/`None` pollster weight is
  1; zero or negative weight excludes the poll. Recency decay then applies.
- **US seat matchups:** only the tracked, usable matchup contributes. An absent
  named party in a complete seat matchup has zero support; the `Others`
  fallback remains. Polls missing a material candidate are rejected using
  reference polls from the selected window. Senate national swing still uses
  House generic-ballot polling; its contested field and special-election
  baselines remain restricted by the manifest. Presidential districts inherit
  their parent state's blended swing where applicable.
- **Date caps:** ordinary database-poll runs use the freshest contributing poll
  endpoint. Each candidate endpoint is checked in its own window of the
  requested length, including matchup/materiality, weight and row filters.
  The automatic windows of Westminster and Holyrood are instead [worked out for each
  endpoint](#how-polls-are-weighed).
  With no contributor the requested date remains, except in Holyrood, where a run with
  [no constituency poll](#which-polls-count-for-holyrood) is an error. Retrospective dates are
  explicit and uncapped. Holyrood manual `--poll-shares` is also an uncapped,
  single snapshot: omitted parties retain zero swing and no database-poll
  metadata is attached.
- **Allocation and recorded counts:** when every projected share clamps to zero,
  every model keeps the baseline shares. Holyrood does so for both its
  constituencies and its regional lists. Exact FPTP and D'Hondt ties keep the
  engine's first maximum in its existing iteration order.
  Holyrood retains two ballots and seeds list D'Hondt divisors with constituency
  wins. Allocation happens before whole-vote rounding (`round`, ties to even);
  stored winner flags survive a rounded vote-count tie. Popular-vote summaries
  use those recorded counts. Holyrood counts only constituency votes while
  retaining constituency and list seats. Presidential popular totals exclude
  Maine/Nebraska districts where their statewide parent is present; orphan
  districts still count, and every unit's winner and EV weight remains.

### Persistence, trends and previews

Stored outputs are identified by model election type, map ID and the model's
canonical dated name (including supported legacy suffixes). Replacing one date
deletes and inserts its election/votes in one SQLite transaction. A failed
insertion rolls back to the previous result; unrelated types/maps survive,
including a same-name row whose global uniqueness causes replacement to fail.

SQLite holds every successful date. Trend JSON is a derived, chronologically
ordered series that retains a point whenever recorded vote share (`v`, and
Holyrood's list share `lv`), seats or units won (`s`), or presidential electoral
votes (`e`) change. Comparisons use the serialized vote-share precision.
Westminster's and Holyrood's also keep the latest run, and a run where the ranges
start, stop or were made with different settings, because the poll tracker breaks
its lines there. Every publication reconstructs the
full scoped history, so changing a formerly compressed date can restore a
previously omitted successor. Historical batches publish once at finalization.

Trend files are published through a temporary sibling and atomic replacement.
SQLite and files are separate transactions: a publication failure after commit
reports that results were saved, returns failure, and supplies a repair command.
Regeneration reads SQLite directly and works with a missing, malformed or stale
cache. It repairs trends without recalculating elections or latest-poll metadata.

Default `--dry-run` writes no database results, trends, predictions or metadata.
Explicit previews are supported by Westminster `--output-csv` (also writes its
sibling regional-differences CSV) and Holyrood `--output` (also writes siblings
`<stem>-meta.json` and `<stem>-uncertainty.json`). For example, from `data/`:

```bash
./election_data/bin/python models/westminster/run_uns_model.py \
  --dry-run --output-csv /tmp/westminster-preview.csv
./election_data/bin/python models/holyrood/run_holyrood_uns_model.py \
  --dry-run --poll-shares '{"snp": 34, "lab": 29}' \
  --output /tmp/holyrood-preview.json
```

Holyrood `--no-output` suppresses prediction, metadata and ranges even with an explicit
`--output`; it does not suppress database/trend writes in a non-dry run. US dry
runs have no file-preview option. The trend repair CLI's `--dry-run` validates
and reconstructs without writing, even when `--output` is supplied.

### Refresh existing model history

This is an operator task after source deployment. Cache regeneration can recover
recorded vote/seat/EV changes from existing rows. Changed polling admission,
omission/weight rules and presidential baseline popular aggregation require
actual model recomputation for affected historical dates first.

1. Stop concurrent model writers and back up the configured SQLite database,
   using the [backup commands](database.md#backups). Resolve the intended map, baseline,
   affected date interval and polling window from that database and the model
   configuration. The runners load `.env` with override enabled, so merely
   setting a shell `DATABASE_PATH` does not select a different database; select
   the intended configured database before running them. The repair CLI accepts
   its source explicitly via `--database`.
2. Recompute affected history using the commands below. Replace angle-bracket
   placeholders with verified values. UK baseline names select their map
   (Westminster also accepts `--map-name`). US map and baseline names come from
   each runner's `SPEC`; Senate specials and overrides come from the manifest.
   US runners do not expose CLI map/baseline overrides.
3. After successful history refresh, run the ordinary current-date models to
   refresh latest-poll metadata and Holyrood's current prediction. A Westminster or
   Holyrood range run writes these itself, but only when its last successful date is the
   latest stored run. Keep matching baseline/map and polling-window choices for this
   run. Westminster and Holyrood need no window flags: their
   [settings files](#how-polls-are-weighed) give each date's.
4. Regenerate scoped trend caches from the refreshed database, then perform the
   final site export. Resolve each numeric map ID from its intended output map;
   the repair command checks that the map belongs to the selected model.

Run these from `data/`; choose the relevant models and ranges. First resolve
the configured path and inspect map/baseline identities without writes:

```bash
MODEL_DB=$(./election_data/bin/python -c \
  'from core.config import DatabaseConfig; print(DatabaseConfig.from_env().database_path)')
sqlite3 -readonly "$MODEL_DB" \
  'SELECT id, name, parliament FROM maps ORDER BY id;
   SELECT map_id, name, type FROM elections ORDER BY map_id, election_date;'
```

Use the map ID whose name/parliament matches the selected baseline and runner
scope; exclude model-output elections when choosing a baseline. Run each
applicable command separately, stopping on failure before the next stage:

```bash
./election_data/bin/python models/westminster/run_uns_model.py \
  --map-name '<map-name>' --baseline-election-name '<baseline-name>' \
  --start-date <first-date> --end-date <last-date> --continue-on-error
./election_data/bin/python models/holyrood/run_holyrood_uns_model.py \
  --election-name '<baseline-name>' \
  --start-date <first-date> --end-date <last-date> --continue-on-error

# Automatic US rebuild range, using the console's normal polling windows:
./election_data/bin/python models/us/run_us_house_model.py --since-days-back 60 --rebuild-history
./election_data/bin/python models/us/run_us_senate_model.py --since-days-back 60 --rebuild-history
./election_data/bin/python models/us/run_us_presidential_model.py --since-days-back 120 --rebuild-history

# For an explicit affected US interval instead of automatic rebuild:
./election_data/bin/python models/us/<runner>.py \
  --start-date <first-date> --end-date <last-date> \
  --lookback-days <window-days> --continue-on-error

# Ordinary current snapshot, using the chosen UK scope:
./election_data/bin/python models/westminster/run_uns_model.py \
  --map-name '<map-name>' --baseline-election-name '<baseline-name>'
./election_data/bin/python models/holyrood/run_holyrood_uns_model.py \
  --election-name '<baseline-name>'
./election_data/bin/python models/us/run_us_house_model.py --since-days-back 60
./election_data/bin/python models/us/run_us_senate_model.py --since-days-back 60
./election_data/bin/python models/us/run_us_presidential_model.py --since-days-back 120

# Repeat for westminster, holyrood, us-house, us-senate and us-president:
./election_data/bin/python scripts/rebuild_model_trends.py \
  --model <model> --map-id <map-id> --database "$MODEL_DB" --dry-run
./election_data/bin/python scripts/rebuild_model_trends.py \
  --model <model> --map-id <map-id> --database "$MODEL_DB"
# Optional isolated destination: add --output /tmp/repaired-trends.json

./election_data/bin/python export/export_elections.py
```

Stop before export on any failed refresh. Successful dates are retained, failed
dates keep their old results, and `--continue-on-error` still exits unsuccessfully.
Automatic US rebuild prunes out-of-scope history only after all required
replacements succeed. Retry failed refreshes or the supplied cache repair command
before exporting. Historical per-era EV modelling remains separate work.

## How polls are weighed

The Westminster and Holyrood averages weigh polls by age and limit any one pollster. The
code is in `models/support/poll_average.py`. Each parliament has its own
`poll_average_config.json`, in `models/westminster/` and `models/holyrood/`. The file must
exist and hold every setting; if not, the run stops with an error. The figures here are
Westminster's; [Holyrood's differences](#which-polls-count-for-holyrood) follow.

**Age.** A poll's weight halves every half-life. That is 15 days, until 42 days before a
known polling day. From there it falls in a straight line to 4 days on polling day. Polls
older than four half-lives are left out, but the window is never shorter than 21 days:

| Days to polling day | Half-life | Window |
|-|-|-|
| 42 or more, or not known | 15 days | 60 days |
| 21 | 9.5 days | 38 days |
| 0 | 4 days | 21 days |

`polling_day` is `null` until an election is called; set it to a date such as
`"2029-05-03"`. Nothing speeds up without it, and a run dated after it ignores it.

**Pollster.** No pollster has more than 25% of an average's weight. What it has above that
goes to the others in proportion to their weights, so the total stays the same. With fewer
than five pollsters the limit is 1.25 divided by their number: 31% for four, 63% for two
and none for one. The limit applies to each region and party on its own, and to the
national average, because not every poll covers them all. The averages, the area swings,
the regional correction and the sampling error all use the limited weights. In Holyrood
the limit applies to each ballot and party.

`--half-life-days`, and `--since-days-back`, `--since-date` or `--lookback-days` for the
window, override the settings for every date of a run. A window not given is still four of
the half-lives used (at least 21 days). The console's run form leaves both on "Automatic" unless a number is
chosen. The limit has no flag, and `--no-uncertainty` runs use it too.

Each Westminster run's uncertainty budget stores the half-life, window and settings used, and each
poll's weight before and after the limit. The console shows them, with every pollster's
share. A `--no-uncertainty` run has no budget, so it stores none of this.
The poll tracker's line breaks between runs that weighed polls by different rules. It
also breaks where a polling day starts to shorten the half-life, 42 days before it, unless
the half-life was given with `--half-life-days`.

Net seats misallocated from campaign polls, and how many of the 90% ranges hold, with
everything else as it is now:

| Weights | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| 15-day half-life, no limit | 49 | 19 | 102 | 170 | 68 | 12 of 15 |
| Limit only | 49 | 19 | 89 | 157 | 68 | 12 of 15 |
| Shorter half-life only | 40 | 22 | 77 | 139 | 62 | 15 of 15 |
| **Both (used)** | **40** | **21** | **72** | **133** | **61** | **15 of 15** |

The values were fixed before scoring.

### Which polls count for Holyrood

Three of Holyrood's settings differ from Westminster's:

| Setting | Westminster | Holyrood |
|-|-|-|
| `half_life_days` | 15 | 30 |
| `min_window_days` | 21 | 365 |
| `polling_day` | `null` | `"2031-05-01"` |

Scottish polls are rarer, so each counts for longer. The window is the longer of four
half-lives and `min_window_days`, so it is a year, and stays a year while the half-life
falls from 30 days to 4 before polling day. Only a half-life of more than 91 days, given
with `--half-life-days`, makes it longer.

**A poll counts only if its fieldwork began after the last election,** whatever the
window, including one given on the command line or in the console. A poll that straddles
election day does not count, nor does one that began on it. The last election is the
baseline election, by its `election_date` in the database; a baseline without a date is an
error, unless the run uses `--poll-shares`.

**A run with no constituency poll to average is an error,** not a forecast of no change.
When a run also fills in missing earlier dates, it prints `SKIPPED` for those with no such
poll and carries on. With no list polls, the list takes the constituency swing.

## How a Westminster regional swing reaches the seats

A party that rises, or loses a tenth or less of its regional baseline share, moves by
the same number of points in every seat of the region. A party that loses more loses
more where it was strong:

- **Fall fraction:** the regional fall divided by the regional baseline share.
- **Proportional fraction:** 0 up to a fall of 10%, 1 from 40%, a straight line between.
  At 0 every seat loses the same points; at 1 each seat loses the same fraction of what
  the party had there.

For example, a party on 25% in the region and 40% in a seat falls seven points
regionally. That is 28% of its share, so the proportional fraction is 0.6. The flat loss
is 7 points and the fully proportional one 11.2, so the seat loses 9.52.

**The rule has an odd side effect where a party is weak.** If its share in a seat is
under four sevenths of its regional share, a bigger regional fall can raise its projected
share there, because the move towards proportional losses spares weak seats faster than
the fall costs them. Take a party on 20% in the region and 5% in a seat. Regional falls
of 10%, 25% and 40% of its share leave it on 3.00%, 1.88% and 3.00% in that seat, before
the shares are scaled to sum to 100. Past 40% a bigger fall always lowers the share.

"Others", Northern Ireland and any party with no baseline share in the region always
move flat. The two limits are `proportional_fall_start` and `proportional_fall_full` in
`models/westminster/uncertainty_config.json`, and `--no-uncertainty` runs use them too.
The site's Westminster prediction page applies the same rule to the shares a reader
enters, Northern Ireland's included. Its copy of the two limits is `swingRule` in
`electionmaps/data/map-modes-shell.json`; change both together. "Use current forecast" there
loads the run's own swings from the prediction file
([`swings`](../../electionmaps/data/map-modes.md#forecast-swings-swings)), so it gives the
run's seats exactly. They come from the run's stored regional detail, so a
`--no-uncertainty` run publishes none.
The rule itself is in `models/support/swing.py`. The console shows both fractions, for
each region and party, in the uncertainty budget and in a simulated seat's breakdown. In
the simulation each party also has a
[random swing type](westminster-uncertainty.md#swing-type-in-the-simulation) of its own.

Given the actual votes (see the backtest below), net seats misallocated:

| Rule | All ten | 1997 and 2024 | Other eight | Without 2024 | Six committed |
|-|-|-|-|-|-|
| Flat (the baseline) | 256 | 150 | 106 | 146 | 171 |
| **10% to 40% (used)** | **213** | **109** | **104** | **131** | **141** |
| 15% to 45% | 219 | 114 | 105 | 136 | 141 |
| 20% to 50% | 224 | 121 | 103 | 139 | 143 |
| Every fall 0.6 proportional | 226 | 121 | 105 | 134 | 150 |

From campaign polls, before the regional correction below, the rule does worse in 2024:
82 seats misallocated against 29 flat. It is two worse in 2017 (43) and two better in 2019
(15). The 2024 poll average had the Conservatives on 20.0% when they won 24.4%, and Labour
on 39.6% against 34.7%. The rule turns the overstated fall into more lost seats: it
projects 49 for the Conservatives, against 110 flat and 121 won.

## How a Holyrood swing reaches the seats

Constituencies follow the [Westminster rule](#how-a-westminster-regional-swing-reaches-the-seats),
with the same limits: flat up to a fall of 10%, fully proportional from 40%. Holyrood polls
have no regional figures, so every region takes the Scotland-wide swing. The fall fraction
is still each region's own: that swing divided by the party's share of the region's
constituency votes. A fall of four points is flat where the party had 40% and fully
proportional where it had 10%.

"Others" and a party with no votes in the region move flat. Unlike in Westminster, a party
that stood only in some regions still takes the swing in the rest: the Scotland-wide polls
count its support everywhere, and it may stand there next time.

A region's list share moves by the Scotland-wide list swing, or the constituency swing when
there are no list polls. "Others" keeps its list votes but cannot win a list seat, because
it is several parties added together.

Once a region's list seats are shared out, they are numbered: each party keeps the "List N"
seats it holds in the last election's result, and the other winners fill the rest in the
order they won. So the site marks only real gains. The numbering changes no party's seats.

The settings are in `models/holyrood/uncertainty_config.json`: Westminster's values, with a
majority of 65 seats. The file must exist and hold every setting. If not, the run stops with
an error, because the built-in defaults are Westminster's. A `proportional_fall_start` of 1
(with `proportional_fall_full` above it) makes every swing flat. The site's Holyrood
prediction page applies the same rule. Its copy of the two limits is Holyrood's `swingRule`
in `electionmaps/data/map-modes-shell.json`; change both together. "Use current forecast"
there loads the swings the run used, so it gives the run's seats exactly.

### Ranges for Holyrood

Every run also simulates 10,000 elections for each date. It prints, for each party, its 90%
range of seats, its vote range on each ballot and its chances of a majority (65 of the 129)
and of being largest; then the seats in each region and every constituency's chances. A
range of dates prints this for its last date only. To see it without storing anything, from
`data/`:

```bash
./election_data/bin/python models/holyrood/run_holyrood_uns_model.py --dry-run
```

`--no-uncertainty` leaves the ranges out and `--simulations N` changes the number of
simulations. `--poll-shares` runs have no ranges, because shares given by hand have no
sample size. The seed is the run date, so the same date and data give the same ranges.

**What is stored.** The national ranges are stored with each run, in the `model_uncertainty`
table: of all seats, and of constituency and list seats apart. Only the latest-dated run
keeps its regional ranges and constituency chances. A list seat has no chances: its number
says nothing about how safe it is. The stored settings hash also
covers `poll_sampling_config.json`, so changing either of its settings breaks the poll
tracker's line, as changing an error size or the poll average's rules does.

The national ranges carry the run's error budget, for each ballot and party: every poll
with its share, weight and effective sample size, the average, the swing, and the size of
each error. The latest-dated run also keeps the budget of each region, and the unrounded
votes and constituency wins its list seats were shared out from, with the order they were
won in. A run with
`--no-uncertainty` or `--poll-shares` stores none of this, and one stored before the budget
was has only its half-life and window.

**Every simulated election** of the latest-dated run goes to `HOLYROOD_SIMULATIONS_PATH`
(default `~/dbs/simulations/holyrood-latest.npz`), so that a single one can be worked
through again. `--no-raw-sims` leaves the file alone, as do dry runs and runs without
ranges. A range of dates writes it only if its last date works, though the prediction files
are for the last date that worked. A run dated before the latest stored one, on any map,
does not touch it. It can be made again, so it is not backed up.
Westminster's runs have [their own file](westminster-uncertainty.md#archived-upgrade-scripts-and-the-evidence-builder),
in another format; if the two settings lead to one file, neither model runs.

**What is published.** The run writes these files in `electionmaps/data/results/` itself:

| File | Holds |
|-|-|
| `holyrood-prediction.json` | Every seat's result, each constituency's vote ranges and chances (`u`), and the swings on each ballot (`swings`) |
| `holyrood-prediction-uncertainty.json` | National and regional ranges ([the format](../../electionmaps/data/map-modes.md#uncertainty-summary-pf-uncertainty-v1)). Vote ranges are the constituency ballot's and seats are constituency and list together, with the ranges of each kind of seat and of each region's list vote beside them |
| `holyrood-prediction-meta.json` | The latest poll used |
| `holyrood-trends.json` | The stored runs' national results, ranges and chances, with the list vote beside the constituency vote, leaving out runs that change nothing |

The first two share an `uncertaintyId`, so a page never shows one run's ranges beside
another's result. A run without ranges removes the ranges file.

The first three describe the latest stored run, whichever map it is on. A run dated before
it is stored and joins the trends, but leaves those three alone and says so. A range of
dates writes them for its last date, or the last that worked with `--continue-on-error`.
Any other file, named with `--output`, is always written.

An ordinary single-date run is moved back to its latest poll. A `--poll-shares` run is not,
and a range can go past that poll, so either can leave a stored run that later ordinary
runs are older than. To refresh the files then, run a range that starts and ends on that
later date, which the message gives:

```bash
./election_data/bin/python models/holyrood/run_holyrood_uns_model.py \
  --start-date 2026-09-10 --end-date 2026-09-10
```

For a `--poll-shares` run, which takes no range, give the date with `--as-of-date`:

```bash
./election_data/bin/python models/holyrood/run_holyrood_uns_model.py \
  --poll-shares '{"snp": 35, "labour": 20}' --as-of-date 2026-09-10
```

Either replaces the stored run of that date. If that run is on another map, the message
gives the day after it instead, because two maps cannot both store a run for one date.

A run stored with a date far in the future by mistake blocks the files too, and the range
then fails, because no poll is recent enough for that date. Delete that run on the
console's Holyrood outputs page (`/holyrood/outputs`), then run the model again. That run
writes the files and takes the deleted one out of the trends.

Each simulation decides the constituencies first, then shares out each region's list seats
by D'Hondt from the constituencies won in that same simulation. All 129 seats are filled
every time. With no errors a simulation is the central forecast. The code is in
`models/support/two_ballot.py`, on top of Westminster's simulation. The errors, whose sizes
the run prints:

- **National and regional:** the same draws for both ballots, each scaled to the party's
  share of that ballot, because past misses moved together. Their sizes, like the local
  error's, are Westminster's. The [Holyrood backtest](#backtest-the-holyrood-model) scores
  them on three past elections.
- **Sampling:** one error per ballot for all of Scotland, not one per region, because the
  polls have no regional figures.
- **Local:** constituencies only, as in Westminster, with its random swing type. A list
  region has none, because the region is the unit.

If parties tie for the most seats, they share that simulation's "largest" equally, as in
Westminster.

**The two ballots' sampling errors are related,** because a survey asks the same people both
questions. The correlation is `ballot_sampling_correlation` in
`models/holyrood/poll_sampling_config.json`: 0 makes the errors independent, 1 the same. It
is 0.8, a judgement rather than a measurement: most people who name a party on one ballot
name it on the other. It is lowered where the two averages rest on different surveys. The
choice barely matters: on the polls to 24 August 2026 every party's 90% range is the same at
0, 0.5, 0.8 and 1, and the SNP's chance of a majority stays between 1.2% and 1.4%.

**A poll with no sample size counts as 1,000 people** (`default_sample_size` in the same
file). The run marks each one `ASSUMED`.

**With no list polls,** the list takes the constituency ballot's errors in points along with
its swing. Nothing is added for the list moving differently, so those ranges are too narrow.
They are stored and published all the same, and only the run's output says that the list had
no polls.

## How a poll of wide areas is read

Many polls publish one figure for several regions, such as "North". Their importers
store that figure in each region. Averaged as they stand, the copies would turn known
differences between the regions into swings: the party looks to be falling where it was
strong and rising where it was weak.

So before a poll enters the average, `models/westminster/poll_areas.py` gives each
region of the area its own baseline share plus the area's swing, which is the area's
figure less its own baseline share (weighted by votes cast). A share below zero becomes
zero. For example, a party polled on 30% in an area where it had 25% gains five points
in every region there: a region that gave it 40% enters as 45%, not 30%.

An area is a known grouping (`KNOWN_AREAS`) whose regions all have the same shares in
the poll. A new pollster's grouping must be added there. A partly published area is not
recognised as such: if Survation prints both "North" and "Yorkshire", its importer uses
the direct figure for Yorkshire, and the North East and North West keep copies of the
North's figure. That pair must not be added as an area, because the figure covers the
whole North. Likewise, if it prints both "South" and "East of England", the South East
and South West are read as an area of their own, so their swing is measured from those
two regions, not the whole South. The `split_from_macro` flag on
respondent counts is not used, because some polls of wide areas lack it. Regions with
only zeros count as unpublished. The console's uncertainty budget shows each regional
average with the areas' published figures and with their swings.

Net seats misallocated from campaign polls if each region took the area's figure
instead, with the correction below in use: 52, 15 and 78 in 2017, 2019 and 2024 (145 in
total), against 40, 21 and 72 (133).

## How regional polls are corrected

Polls are weighted to national targets, so their breakdowns show the English regions
closer to each other than elections find them. Over the 2017, 2019 and 2024 campaigns,
the Conservative, Labour and Liberal Democrat averages showed 0.82 of a region's true
distance from the England figure, with a 15-day half-life and no limit on one pollster.
(With the weights now used on polling day it is 0.84; the setting stays at 0.82.) Left
alone, that reads as a party falling where it is
strong and rising where it is weak.

`correct_regional_averages` in `models/westminster/regional_correction.py` undoes it
before any swing is taken, for the nine English regions and each party:

1. The England figure is the mean of the regions' averages, weighted by votes cast at the
   baseline election.
2. Each region's distance from it is divided by 0.82 (`regional_spread_kept` in
   `models/westminster/uncertainty_config.json`; 1 switches the correction off).
3. A share below zero becomes zero. The region's corrected shares are then scaled to the
   sum they had, which can move the England figure slightly.

For example, a party on 40% across England and 48.2% in one region goes to 50% there.

Scotland, Wales, "Others", the national average and parties that stood only outside
England are not changed by this correction. Nor is a region with no crossbreak for a
party, which takes the national swing. The central projection and the simulation use the same corrected figures,
and `--no-uncertainty` runs are corrected too. The sampling error is not stretched: it,
and whether a party counts as polled in a region, still come from the average before
this correction, with area swings applied. The console's uncertainty budget shows each
regional average before and after.

Net seats misallocated from campaign polls, and how many of the 90% ranges hold:

| Version | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| As polled | 43 | 15 | 82 | 140 | 58 | 15 of 15 |
| **Stretched by 1/0.82 (used)** | **40** | **21** | **72** | **133** | **61** | **15 of 15** |
| Half-way to the England figure | 53 | 7 | 114 | 174 | 60 | 14 of 15 |

The choice was fixed before scoring: fewest seats in total, with stretched winning if it
came within five of the best. **Without 2024 stretching loses three seats**: it is three
better in 2017 and six worse in 2019. The 0.82 was measured on these same campaigns, so
this is not an independent test.

**Inside an area the correction can overdo it.** The regions of an area published as one
figure differ as they did at the last election, which no poll flattened, and stretching
can push them further apart than the result (Conservatives in 2019: 1.61 points as
polled, 1.98 stretched, 1.90 in the result; the points are the spread of regions inside
the North, the Midlands and the South). Stretching those polls between areas only, and
leaving the differences inside each area alone, scores three seats worse in total:

| Version | 2017 | 2019 | 2024 | Total | Without 2024 | Ranges held |
|-|-|-|-|-|-|-|
| Stretched between areas only | 42 | 20 | 74 | 136 | 62 | 15 of 15 |

It is not used. `run_backtest.py --regional-spread` prints every version.

## Backtest the Westminster model

From `data/`:

```bash
./election_data/bin/python models/westminster/run_backtest.py
```

This scores the production projection, simulation and poll averaging on past
elections and prints each score beside the frozen baseline. It never opens the
elections database, and writes only the file named by `--json`. A miss is counted in
net seats misallocated: half the sum of the absolute seat errors by party, Great
Britain only.

90% ranges that hold, for the five parties with most seats:

| Test | Baseline | Now |
|-|-|-|
| Given the actual votes, six committed pairs | 18 of 30 | 22 of 30 |
| Given the actual votes, all ten pairs | 32 of 50 | 36 of 50 |
| End to end, three campaigns | 11 of 15 | 15 of 15 |

Net seats misallocated end to end, against the baseline: 40 against 54 in 2017, 21 against
12 in 2019 and 72 against 58 in 2024, or 133 against 124 in total and 61 against 66
without 2024. The rule for large falls is why 2024 is worse.

- **Given the actual votes:** ten election pairs from 1983 to 2024, with each region's
  true swing fed in. The ranges here come from the simulation with its polling errors
  switched off, so only the seat and swing-type errors are tested.
- **End to end:** the 2017, 2019 and 2024 campaign polls from the site's own history,
  averaged as on polling day, with that day set as the polling day. 90% ranges are checked for the five parties with most
  seats.

`tests/fixtures/westminster_backtest/` holds the inputs. `pairs.json` has six pairs.
The other four are derived from Electoral Calculus files, which state no terms for
reuse, so **they must not be committed**: they are read from
`~/dbs/westminster-backtest/historical-pairs.json` (`--extra-pairs`), and left out with
a message when it is absent.

`baseline.json` is a frozen record: the scores before the rule for large falls, with the
settings, simulation count and seed behind them. Its ranges came from one swing-type draw
shared by all parties, which the model no longer has, so they cannot be rerun. The tests
still reproduce its central projections by switching that rule, the regional correction,
the limit on one pollster and the shorter half-life off.

`current.json` holds the production model's scores, which the tests check. After a
deliberate model change, rewrite it with
`--json tests/fixtures/westminster_backtest/current.json` and all ten pairs present.

The poll files need two assumptions the live importers do not:

- The Great Britain figure is the areas' average, weighted by their votes at the
  previous election.
- A poll with percentages but no respondent counts is taken as 1,000 people.

One GB-wide poll is left out, Ipsos of 1 June 2017: its area rows are misplaced in every
version of the site's history, and give Wales negative counts.

Ranges near a boundary depend on the draw. In 2017 the Conservatives won 317 seats. Over
seeds 1 to 20 the baseline model's range started anywhere from 316 to 320, and four of
those seeds held 12 ranges of 15 where the frozen scores hold 11. This is a record: that
model can no longer be run.

## Backtest the Holyrood model

From `data/`:

```bash
./election_data/bin/python models/holyrood/run_backtest.py
```

This forecasts the 2016, 2021 and 2026 elections with today's settings, from the campaign
polls and from the actual votes, and rewrites [the report](holyrood-backtest.md)
(`--output` writes it elsewhere). It takes about 20 seconds. The report has the scores,
the polls behind each forecast, the known faults in the inputs, and what three elections
can and cannot show. The command fits nothing, but this is not a blind test: some of the
model's settings were chosen after trying them on these same three elections.

It never opens the elections database. Everything comes from `inputs/holyrood/`: the
results, `constituency_regions.json` and `holyrood-<year>-polls.json`. The 2026 forecast
starts from [the 2021 result recast on the 2026 boundaries](database.md#the-2021-holyrood-result-on-the-2026-boundaries),
which is Chris Hanretty's estimate. Each poll file
holds the polls that ended in the year to the day before polling, with the address of the
page and the date it was read. In them:

- Party keys are the results files', plus `ukip`, `rise` (which includes the Scottish
  Socialists in 2015) and `ssp`. The backtest counts those three in "Others", as the
  results do.
- A dash, "N/A" or "<1%" on the page is left out, as the live importer does.

A test reruns the whole backtest and compares it with the committed report, so a change to
the model, its settings or `inputs/holyrood/` can fail it. If the change is deliberate,
rerun the command and commit the new report.
