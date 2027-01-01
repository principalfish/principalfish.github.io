# Database

The app uses a single local SQLite database. Point it at a file with the
`DATABASE_PATH` environment variable (see `.env_example`); the default is
`~/dbs/elections.db`. The ORM and the raw-sqlite model read/write
paths both read `DATABASE_PATH`. Copy `.env_example` to `.env` and adjust the
paths if needed.

`.env` is loaded with `override=True`, so a `DATABASE_PATH` set in `.env` beats one
exported in the shell: `DATABASE_PATH=/tmp/copy.db ./election_data/bin/python …`
still opens the database named in `.env`. To run a script against a copy, edit
`.env` (or call the script's functions with an explicit connection).

Tables are created automatically by `Database.create_tables()`
(`Base.metadata.create_all`). A fresh database can be populated with the base-data
importers below, or restored from a backup (below).

## Backups

The live database stays on local disk — SQLite must not run off a network or
synced mount. `data/core/backup.py` backs it up with SQLite's own backup API (safe mid-write) and
integrity-checks the copy:

- **Local archives** (`ELECTIONS_ARCHIVE_DIR`, default `~/dbs/elections`): a dated
  `elections-<UTC stamp>.db.gz` whenever the data has changed, plus a plain newest
  `elections.db`. The newest `ELECTIONS_BACKUP_KEEP` (default 30) are kept.
- **Off-machine (Backblaze B2)**: an hourly restic job outside the repo
  (`restic-backup.timer` → `~/.config/restic/backup.sh`) runs `backup_db.py` to
  refresh the plain newest copy, then sends `~/dbs/elections/elections.db` to B2
  (24 hourly, 30 daily, 12 weekly, 24 monthly snapshots). Google Drive was
  dropped on 2026-10-29.

The data console backs up by itself after any request that could write (including
the scripts it launches) and once on startup. That includes the POST that starts a
background job, even a dry run; a non-dry-run job also asks for a backup when it
ends. On the Admin page (`/admin`), **Backup now** archives immediately;
**Restore newest archive** restores from the newest local archive, keeping the
replaced database as `<db>.prerestore`. A restore is refused while a console run
(a model run, export, rebuild or import) holds the console's one run slot; a backup
is not.

From a terminal in `data/` — after running a writing script directly, for example:

```bash
./election_data/bin/python scripts/backup_db.py            # archive if changed
./election_data/bin/python scripts/backup_db.py --dry-run  # show paths and state only
./election_data/bin/python scripts/backup_db.py restore    # restore (stop the console first)
```

From B2 (no local archives, or an older version): list versions with
`~/.config/restic/versions.sh elections`, then, with the console stopped:

```bash
set -a; . ~/.config/restic/env; set +a
restic dump <snapshot> ~/dbs/elections/elections.db > /tmp/elections.restored.db
sqlite3 /tmp/elections.restored.db "PRAGMA integrity_check"
# move ~/dbs/elections.db and any -wal/-shm aside, then copy the restored file in
```

A backup of the full database takes about 20 s (most of it gzip and the integrity
check); the archive is about 136 MB.

## Quick checks and troubleshooting

From `data/`, a few counts show the database is the one you expect. The first two lines
pick the database the pipeline uses: `DATABASE_PATH` from `.env` if there is one, else
the shell's, else the default:

```bash
[ -f ../.env ] && { set -a; . ../.env; set +a; }
DB=${DATABASE_PATH:-$HOME/dbs/elections.db}; echo "$DB"
sqlite3 "$DB" "SELECT count(*) FROM maps;"
sqlite3 "$DB" "SELECT count(*) FROM elections;"
sqlite3 "$DB" "SELECT count(*) FROM polls;"
sqlite3 "$DB" "SELECT type, count(*) FROM elections GROUP BY type ORDER BY type;"
```

- **Wrong database or empty results:** check the path `echo "$DB"` printed. With a
  `.env`, its `DATABASE_PATH` wins over the shell's (see above); without one, the
  pipeline uses the shell's `DATABASE_PATH` or `~/dbs/elections.db`.
- **Database is locked:** SQLite uses WAL journaling; make sure no other writer (a
  model run, say) is mid-transaction, and never open the live database off a network
  or synced mount.
- **Westminster polls stored wrongly by an importer bug:** once the importer is fixed,
  `scripts/repair_westminster_polls.py --database "$DB"` lists the stored polls with a
  missing or short national row, or impossible regional rows, plus a few known-faulty
  ones by id, and the rows their source files give now. `--poll ID` reads one poll again
  even if no fault shows. It covers BMG, Find Out Now, Ipsos, More in Common, Opinium,
  Survation and YouGov, and downloads each listed poll's file. It also removes the stored
  polls that don't belong in the average (`POLLS_TO_REMOVE` in the script gives each one's
  reason), each matched on its id and source URL together; if a listed id holds another
  poll, `--apply` stops without writing. It writes nothing unless given `--apply`. Back
  up and save the dry run's output before that. `--apply` downloads the files again, so
  compare its output with the dry run you reviewed, then rerun the model and the export.
- **Many `0` regional poll rows:** some importers default missing regional values to
  `0.0` for some source formats. Audit them directly:

```bash
sqlite3 "$DB" "SELECT poll_id, COUNT(*) AS zero_rows FROM poll_rows WHERE percentage = 0 GROUP BY poll_id ORDER BY zero_rows DESC LIMIT 25;"
```

## Rebuild the database from source data

`scripts/rebuild_database.py` re-imports **every** base dataset — parties, maps,
regions, seats, and all historical election results (Westminster, Holyrood, US,
by-elections) — then re-exports the static site data. It runs each importer in
**ID-preserving `--refresh` mode**, so it never deletes a map/region/seat/party
or a historical-election row; it only clears+reinserts that election's votes.
**Polls and model runs are preserved** (their foreign keys stay valid), and one
failed step does not abort the run (a per-step summary is printed).

One command (from `data/`, environment active):

```bash
./election_data/bin/python scripts/rebuild_database.py            # full rebuild
./election_data/bin/python scripts/rebuild_database.py --dry-run  # list steps only
```

The data console exposes the same thing as a **Rebuild Database** button on the
Admin page (`/admin`). It runs as a background job (progress at `/runs/<id>`) that
holds the console's one run slot, so it is refused while another run is in progress.
Both are byte-idempotent: re-running produces no diff when the source data
hasn't changed.

The rebuild bootstraps US electoral-vote allocations immediately after importing
parties, before historical imports and export. It passes legacy forecast target
2028; review and classify legacy presidential runs before using it on an existing
database. A failed bootstrap is reported in the per-step summary, so check the
summary before treating the rebuilt outputs as complete.

### Underlying importers

The orchestrator chains these (all under `importers/`, run from `data/`);
you can also run any one directly with `--refresh`:

```bash
./election_data/bin/python importers/seed/import_parties.py
./election_data/bin/python importers/seed/migrate_us_electoral_votes.py \
  --legacy-forecast-target-year 2028
./election_data/bin/python importers/results/westminster/import_topojson.py --refresh
./election_data/bin/python importers/seed/import_region_populations.py \
	--map-name "UK Constituencies post 2022" \
	--input inputs/westminster/region_populations.csv
./election_data/bin/python importers/results/westminster/import_general_elections.py --refresh
./election_data/bin/python importers/results/holyrood/import_holyrood_seats.py --refresh
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py --refresh
./election_data/bin/python importers/results/us/import_house_elections.py \
	--file inputs/us/house-2024.json --year 2024 \
	--name "2024 US House Election" --refresh      # + senate / presidential per file
./election_data/bin/python importers/results/westminster/by_election_import.py \
	--url <wikipedia-url> --refresh                # one per line in
	                                               # inputs/westminster/by_elections.txt
```

Seat boundary geometry is **not** stored in the database — the site renders from
the committed `electionmaps/data/maps/map-*.topo.json`. `import_topojson.py`
(Westminster) creates seats from the committed files under `inputs/`; no PostGIS is
required.

`import_holyrood_seats.py` reads each Holyrood constituency's name and region from
`inputs/holyrood/constituency_regions.json` instead. With `--refresh` it also moves any
stored seat that is in another region, keeping its id. The Holyrood map files repeat the
region for the map's region borders, with 2026 names shortened as `regionNameOverride` in
`map-modes-shell.json` sets, so change both together; a test compares them.

Both Holyrood importers have a `--dry-run` that writes nothing: the seat importer's lists
the seats `--refresh` would move, and the election importer's compares the files with the
stored votes.

### The 2026 Holyrood result

`holyrood-2026.json` and `holyrood-2026-list.json` in `inputs/holyrood/` hold official
figures, bar one in Mid Scotland and Fife with no official source found.
`holyrood-2026-sources.json` beside them records where each comes from, what was corrected
and where sources disagree. The tests compare the files with the totals recorded there, so
change them together.

To import the result again, keeping its election and seat ids, [back up](#backups), check
what would change, then run it:

```bash
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py --only-year 2026 --refresh --dry-run
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py --only-year 2026 --refresh
```

That changes only the database. Forecasts start from this result, so then
[rerun the Holyrood model](models.md) and [export](export.md), or the site keeps the old
figures.

### The 2021 Holyrood result on the 2026 boundaries

`holyrood-2021-2026boundaries.json` and `holyrood-2021-2026boundaries-list.json` in
`inputs/holyrood/` hold the 2021 votes recast on the 2026 boundaries, which the 2026 result
is compared with. They are an estimate by Chris Hanretty, credited here as the source:
[sp2026_notionals](https://github.com/chrishanretty/sp2026_notionals), commit `0ff3f940`,
`outputs/consty_notionals.csv` and `outputs/list_notionals.csv`. The repository states no
licence. The credit is also [shown under the map](#credit-lines-under-the-maps).

- **Constituency votes** are his, unchanged. A party he gives no votes is left out.
- **List votes** are his list-vote figure for each constituency (`list_notionals.csv`),
  added up by the regions in `constituency_regions.json`.
- **`constituencySeatsWon`** counts the winners in the constituency file. The importer
  works out the list seats from it.

If a 2026 region changes in `constituency_regions.json`, redo `regionVotes` and
`constituencySeatsWon` in `holyrood-2021-2026boundaries-list.json`, and
`constituencySeatsWon` and `seats` (d'Hondt on `regionVotes`, leaving out `others`) in
`holyrood-2026-list.json`. Then move the stored seats and import 2026 again:

```bash
./election_data/bin/python importers/results/holyrood/import_holyrood_seats.py --refresh
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py --only-year 2026 --refresh
```

Finally, import the recast again with the `--only-remapped --refresh` commands below.

The rebuild does not import the 2021 recast. To import it by itself, keeping its election
and seat ids:

```bash
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py --only-remapped --refresh --dry-run
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py --only-remapped --refresh
```

### The general elections of 1992 to 2005

These use inputs built from published data, all committed under `inputs/westminster/`:

| Input | Built by | From |
|-|-|-|
| `constituencies-1992.json` | `geometry/build_constituency_topojson.py` | parlconst.org, and the Boundary Commission for Scotland for Scotland; ONS boundaries for the coast and Milton Keynes |
| `constituencies-1997.json` (1997 and 2001), `constituencies-2005.json` | `geometry/build_constituency_topojson.py` | ONS boundaries, and parlconst.org for Northern Ireland |
| `1992election.json`, `1997election.json`, `2001election.json`, `2005election.json` | `fetch_historic_results.py`, then `convert_historic_results.py` | Parliament's results pages |

The scripts are in `importers/results/westminster/`.

To add the four elections to an existing database, [back it up](#backups), then import
the parties, the maps and the results, in that order. `--skip-existing` leaves the parties
and maps already there alone:

```bash
./election_data/bin/python importers/seed/import_parties.py --skip-existing
./election_data/bin/python importers/results/westminster/import_topojson.py --skip-existing
./election_data/bin/python importers/results/westminster/import_general_elections.py \
  --only-year 1992 1997 2001 2005
```

Name only the years to add: one that already has votes stops the run. To add 1992 to a
database that has the other three, use `--only-year 1992`.

The site shows them only after an [export](export.md). Each new map also needs an entry
under `mapModes` in `electionmaps/data/map-modes-shell.json`, keyed by the id the import
gave it (`"26": { "name": "westminster-1997" }`); without one the export prints a warning
and leaves out the map's regions.

With `--dry-run`, the last command writes nothing, and reports the seats it matched, any
party it would have to create and any election that already has votes. It needs the maps in
the database first, as the real run does. To load rebuilt results over an earlier import, add
`--refresh` to the results command. For the maps, `--refresh` in place of `--skip-existing`
only adds missing regions and seats: a seat whose region changed, or that was renamed or
removed, has to be handled separately.

Rebuild the inputs only when a source, a correction or the build changes. The maps need
`ogr2ogr` (GDAL) and `mapshaper` on the PATH; the build's docstring gives the versions the
committed files were built with. `--fetch DIR` downloads about 210 MB into `DIR`, which should be
outside the repo, and `--raw DIR` builds again from the same files:

```bash
./election_data/bin/python \
  importers/results/westminster/geometry/build_constituency_topojson.py --fetch DIR
```

The results come from about 2,600 pages, fetched one a second into `~/election-pages`
(`--out-dir DIR` changes that; then give the converter `--pages DIR`). A stopped run carries
on where it left off:

```bash
./election_data/bin/python importers/results/westminster/fetch_historic_results.py
./election_data/bin/python importers/results/westminster/convert_historic_results.py
```

The converter puts right the errors listed in its `VOTE_CORRECTIONS`, `PARTY_CORRECTIONS` and
`MISSING_CANDIDATES`, and writes nothing if the seats each party won don't match the published
totals. The [credits page](../../electionmaps/credits.html) names the sources of the corrections
for each map: update it only when a correction adds a source there or removes the last use of one
(a test compares them).

### Credit lines under the maps

The election importer holds the credit shown under each Westminster general election's map,
and writes it with the results. The EU referendum's is
[edited by hand](export.md#full-export-elections-and-latest-forecasts). To write only the
credits of elections already in the database, use `--notes-only`. [Back up](#backups)
first, and look at the dry run:

```bash
./election_data/bin/python importers/results/westminster/import_general_elections.py \
  --notes-only --only-year 2010 2015 2017 2019 2024 --dry-run
./election_data/bin/python importers/results/westminster/import_general_elections.py \
  --notes-only --only-year 2010 2015 2017 2019 2024
```

It prints each old and new credit and changes nothing else. 2019 also covers "2019 Election
(changed boundaries)", so these years are six rows. If any row is missing, nothing is
written.

Never use `--refresh` on 2010 to 2024 just to write credits: it deletes those elections'
votes and imports them again. `--notes-only` refuses it, and `--skip-existing` too.

The Holyrood importer does the same for its elections, storing each credit in the
constituency election's `elections.source_note`, and has its own `--notes-only`.
`--include-remapped` adds the 2021 result on the 2026 boundaries:

```bash
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py \
  --notes-only --include-remapped --dry-run
./election_data/bin/python importers/results/holyrood/import_holyrood_elections.py \
  --notes-only --include-remapped
```

The Holyrood forecast has no row to hold a credit: its line is `forecastSourceNote` in
`electionmaps/data/map-modes-shell.json`. Every credit reaches the site at the next
[export](export.md). The credits page lists the sources behind each Holyrood line, so change
them together; a test compares them.

### Presidential electoral-vote allocations

Database tables `us_electoral_vote_eras` and `us_electoral_vote_allocations`
are authoritative for presidential imports, forecasts, results, trends and
console comparisons. Actual elections select allocations by `elections.year`;
forecasts use the required `elections.target_election_year`. A forecast's
`year`, `election_date` and dated name still identify its **as-of run**, not its
target cycle. Current and baseline comparisons resolve their own allocations.
The old `seats.electoral_votes` column is no longer authoritative. Converter JSON
weights are descriptive only: the retired offline converters (now in `archive/`) used
the same bounded bootstrap dataset, independently of later operator edits in the database.

For an existing database, stop writing processes, confirm the configured file,
back it up ([Backups](#backups)), then inspect migration's read-only report. Run these
commands from `data/`, stopping on failure between stages:

```bash
EV_DB=$(./election_data/bin/python -c \
  'from core.config import DatabaseConfig; print(DatabaseConfig.from_env().database_path)')
printf '%s\n' "$EV_DB"
./election_data/bin/python scripts/backup_db.py
./election_data/bin/python importers/seed/migrate_us_electoral_votes.py --dry-run
```

Migration opens the configured **existing** file; it never creates a missing
database. `.env` overrides shell environment values, so use the printed path
and correct `.env` before proceeding rather than assuming an inline
`DATABASE_PATH=...` selects another file. The report shows legacy NULL-target
forecast counts, map IDs and run-date ranges, plus allocation and map-label
changes. Only when all reported legacy forecasts belong to the current 2028
pipeline, apply:

```bash
./election_data/bin/python importers/seed/migrate_us_electoral_votes.py \
  --dry-run --legacy-forecast-target-year 2028
./election_data/bin/python importers/seed/migrate_us_electoral_votes.py \
  --legacy-forecast-target-year 2028
```

If legacy runs mix target cycles, do not assign 2028 to them all. First classify
them from their provenance, not their as-of dates. In a backed-up database,
explicitly add `target_election_year INTEGER` to `elections` if absent and fill
the classified rows' targets in a transaction. Review any remaining NULL rows
before passing one target for that remaining group; omit the flag when none
remain. Migration never overwrites non-NULL targets. Reruns insert only missing
allocation rows and preserve edited weights. It also normalizes legacy
`maps.parliament = 'us_president'` to the sole canonical `us_presidential`;
there is no runtime alias. Pollster IDs ending in `_us_president` are unrelated.

For a fresh database, the party import creates the ORM schema, then the migration
seeds all seven eras (56 tally units and 538 EVs per era) before any presidential
import or forecast. The two commands appear in the underlying-importer sequence
above; the full rebuild runs them automatically. Neither consumers nor
`create_tables()` seed allocations on demand.

The presidential runner defaults to target **2028**, matching its current poll
input. Its presidential-only `--target-election-year` override changes allocation
selection, not the poll importer's cycle or tracked matchup. For example:

```bash
./election_data/bin/python models/us/run_us_presidential_model.py \
  --since-days-back 120 --target-election-year 2028 --dry-run
```

The target is retained through date caps, retrospective runs and history
rebuilds. Retargeting replaces the same map/type/as-of result rather than storing
two cycles for one date. A history rebuild uses the requested target throughout
its recomputed range; ordinary gap filling preserves unrelated stored targets.

Seeded finite intervals end at 2028. An unsupported year, overlapping era or
missing unit fails instead of inheriting the newest weights. To add a future
era, obtain verified official allocations, then transactionally insert a unique
`census_year`, inclusive `first_election_year`/`last_election_year` in
`us_electoral_vote_eras` and all 56 `(era_year, unit_name, electoral_votes)` rows
in `us_electoral_vote_allocations`. Match existing unit names exactly, including
DC, Maine/Nebraska statewide units and their five districts; require positive
integer weights, total 538, and no overlap with existing intervals. Do not clone
the latest weights or extend its range without verified allocations. Before
committing, check the full era's count and sum, for example for census 2030:

```sql
SELECT COUNT(*), SUM(electoral_votes)
FROM us_electoral_vote_allocations WHERE era_year = 2030;
-- Expected: 56, 538; also verify the interval and every unit/weight.
```

Database-added eras work for application readers; supporting them in offline
converters or future fresh rebuilds also requires updating the single canonical
bootstrap dataset in `data/importers/seed/us_electoral_votes.py` and its
bounded interval metadata.

After migration or a weight correction, republish old EV totals without
recalculating popular votes or model winners. First resolve the intended
presidential map (normally 22) and inspect its stored forecast targets:

```bash
sqlite3 -readonly "$EV_DB" \
  "SELECT id, name, parliament FROM maps WHERE parliament = 'us_presidential';
   SELECT map_id, name, year, target_election_year FROM elections
   WHERE type = 'us_presidential_model' ORDER BY map_id, election_date;"
./election_data/bin/python scripts/rebuild_model_trends.py \
  --database "$EV_DB" --model us-president --map-id <verified-map-id> --dry-run
./election_data/bin/python scripts/rebuild_model_trends.py \
  --database "$EV_DB" --model us-president --map-id <verified-map-id>
./election_data/bin/python export/export_elections.py --dry-run
./election_data/bin/python export/export_elections.py
```

Replace the map placeholder and repeat cache repair for each affected map before
export. These are operator actions that write derived site files. Existing
historical JSON files need not be reconverted or reimported just to repair EVs;
recompute projections only when their underlying votes or winners need to change.
