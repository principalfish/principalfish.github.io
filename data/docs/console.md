# The data console

A local Flask app for the data: poll imports, model runs, outputs, the site export
and the database. Start it as in [Run local server](../README.md#run-local-server);
it listens on `http://127.0.0.1:5055/`. The app is `console.create_app`, and the code
is under `console/`.

## Layout

The console has five sections, one per contest it manages: **Westminster**
(`/westminster`), **Holyrood** (`/holyrood`), **US House** (`/house`), **US Senate**
(`/senate`) and **US President** (`/president`). Each has a landing page with a
section bar of its tools, and a **Recent runs** link to its entries in the
[run log](#run-log).

The top bar on every page holds the five sections, then **All polls** (`/polls`),
**Export** (`/export`), **Runs** (`/runs`) and **Admin** (`/admin`). The front page
(`/`) holds links only.

### What each section offers

Every section has the same four tools:

- **Polls** at `/<section>/polls`: that section's polls, with Delete. A poll's own
  page is `/polls/<poll_id>`. **All polls** at `/polls` lists every section's polls.
- **Import**: the way new polls get in (below).
- **Run model** at `/<section>/model`: the model run form. Every form has a dry run
  (default Yes) and an **Export when done** checkbox.
- **Outputs** at `/<section>/outputs`, with `/<section>/outputs/<election_id>` for
  one run: the section's saved model runs, with Delete and bulk delete.

Beyond those:

| Section | Import | Also |
|-|-|-|
| Westminster | **Import poll** at `/westminster/polls/import`: the single-poll import and the **Catch Up from Wikipedia** queue | **By-elections** (`/westminster/by-elections`), **Run date range** (`/westminster/model/range`, see [below](#run-the-model-over-a-date-range)), **Poll coverage** (`/westminster/polls/coverage`), **Uncertainty** (`/westminster/uncertainty`, see [Westminster uncertainty validation](westminster-uncertainty.md)) |
| Holyrood | **Import Scottish Polls**, a form on the landing page (no import page), see [below](#import-holyrood-polls) | **Run date range** (`/holyrood/model/range`, see [below](#run-the-model-over-a-date-range)), **Uncertainty** (`/holyrood/uncertainty`, see [below](#holyrood-uncertainty)) |
| US House | **Auto import** at `/house/polls/import` | **Matchups** (`/house/matchups`), **Results** (`/house/results`) |
| US Senate | **Auto import** at `/senate/polls/import` | **Matchups** (`/senate/matchups`), **Results** (`/senate/results`), and **Rebuild Current Senate** on the results page (`/senate/results/current-senate`) |
| US President | **Auto import** at `/president/polls/import` | **Matchup** (`/president/matchup`) |

The US auto import is the review queue described in
[US polls and forecasts](us-polls-and-forecasts.md#review-queue); the NYT results
flow is in [US results from NYT](us-results.md). The Westminster catch-up queue is
walked through in [Import Westminster polls](#import-westminster-polls).

**Export when done** works differently from the Export page: on the Westminster form
it refreshes only the current simulation file (`--current-simulation`), and on the
Holyrood and US forms it runs the full export. It follows a successful run only, and
never a dry run.

## Import Westminster polls

Open **Westminster**, then **Import poll** (`/westminster/polls/import`), and use
**Catch Up from Wikipedia**:

1. Optionally set **Only polls ending on or after**. The cutoff includes polls
   whose fieldwork ends on that date. Leaving it blank uses the latest stored
   Westminster poll's fieldwork end date; if none is stored, every row in the
   fetched index is in the window. Set an earlier date to backfill older gaps.
2. Choose whether to keep **Run the UNS model and export once the queue is
   finished** checked. It runs once at the end if at least one poll was imported.
3. Click **Catch Up from Wikipedia**. The console fetches the Westminster
   voting-intention index, excludes polls already stored, and presents missing
   polls oldest first for review and import or skip (**Approve & Import**,
   **Skip this poll**, or **Abandon queue**).
4. Check the summary for failed imports, rows without an importer, and unreadable
   Wikipedia rows.

The same page also has **Import Poll**, for a single poll: pick the pollster, give the
poll's source URL and **Preview Import**, then **Confirm Import**.

Both routes refuse a poll whose national shares sum to less than 90, naming the parties
and labels read: the table counts undecided voters, asks something else, or has a party
the importer doesn't know. Lord Ashcroft's polls are exempt, since their tables include
don't-knows by design.

The queue lives in memory. Restarting the console, or a code reload under
`CONSOLE_DEBUG=1`, discards a catch-up in progress; confirmed polls remain stored.

If the catch-up skips everything, check its summary's window and already-imported
count: set an earlier cutoff to include older missing polls, and read its failed,
no-importer and unreadable-row reports.

## Import Holyrood polls

The form on the **Holyrood** landing page reads the Wikipedia page for the next Scottish
Parliament election, first the constituency table and then the list table. It stores the
polls that are new and shows how the page compares with those already stored: changed
figures (old and new), changed sample sizes, and polls the page no longer has.

- **Preview Scottish poll import** shows the comparison and writes nothing.
- **Update stored polls that differ from the page** gives them the page's figures and
  sample size and keeps their ids. A stored sample size stays when the page shows none.
- **Delete stored polls the page no longer lists** removes them. Preview first: a poll
  whose dates or pollster were corrected on the page shows as one new and one unlisted.
  After an election the "next election" page moves on to the following one, so all the
  previous cycle's polls stored under it would show as unlisted.

Deleting is refused when the page gives no polls, lists none of the polls stored from it,
or would lose more than 3 and more than a tenth of them, counted for each table. That
table's run then writes nothing at all, new polls and updates included, and the page
gives the reason under **Stderr**. A refusal on the constituency table also stops the
import, so the list table is not imported. A refusal on the list table leaves the
constituency changes saved. With the delete box ticked, a preview covers both tables and
reports a refusal in a line starting `REMOVAL WOULD BE REFUSED`; without it, a preview
says nothing about refusals. Check the Wikipedia page, or import without the delete
option.

Both options are off by default and apply only to polls stored from that same page. Each
table is written in one transaction. For an earlier election's page, run the importer
from `data/` with its `--url`; it writes to the live database unless given `--dry-run`:

```bash
./election_data/bin/python importers/polls/holyrood/holyrood_wikipedia_import.py \
  --url https://en.wikipedia.org/wiki/Opinion_polling_for_the_2026_Scottish_Parliament_election \
  --ballot list --refresh --remove-unlisted --dry-run
```

`--ballot` is `constituency` unless given.

## Run the model over a date range

**Run date range** (`/westminster/model/range`, `/holyrood/model/range`) recomputes that
parliament's prediction for every date from a first to a last, for example after a change
to the model. The first can be no earlier than the day after the election the model swings
from: the 2024 general election, or the 2026 Scottish Parliament election. The window and
half-life are left to the model's settings unless you choose a number.

1. **Preview** runs no model. It shows how many dates already have a prediction, which the
   run would overwrite, how many are new, and a rough duration: 24 to 33 seconds a date for
   Westminster, 1 to 3 for Holyrood.
   It warns when the [poll tracker's line would break](models.md#how-polls-are-weighed),
   because predictions outside the range were made with other settings, and when dates fall
   after the newest poll, where an ordinary run would stop.
2. Back up first: **Backup now** on the Admin page, or `scripts/backup_db.py`.
3. Tick the box to confirm the overwrite, then **Run and overwrite**. It runs exactly the
   range previewed, and asks again if the figures have changed since. **Export when
   done** is a separate choice, unticked. **Start the dry run** instead computes every
   date without saving, which takes as long as the real run.

The run is `run_uns_model.py` (or `run_holyrood_uns_model.py`) with `--start-date <first>
--end-date <last> --continue-on-error --progress-every 1`, so the job page gains a line for
each date. If some dates fail, the job is marked failed and names them; the others are
saved, and nothing is exported.

A Holyrood date fails if no constituency poll begun since the last election had ended by
then. Its run writes the Holyrood prediction files itself, for the last date that worked,
unless a later prediction is stored. Its **Export when done** is the full export.

The time limit is 30 minutes plus, for each date, two minutes for Westminster or 15
seconds for Holyrood (the ordinary run has 30 minutes).
Stopping or reloading the console stops the run after the date in hand at the latest. A run
stopped by the time limit leaves the tracker's file as it was until the next model run;
the saved dates are in the database either way.

## Holyrood uncertainty

`/holyrood/uncertainty` shows where a stored Holyrood prediction's figures come from. It has
Westminster's pages except the calibration and validation:

- **Results** (`/holyrood/uncertainty/results`): each party's seats, split into
  constituency and list, with its ranges on each ballot and in total, its vote on both
  ballots and its chances, for Scotland and each region, and how the region's list seats
  were shared out; then every constituency's ranges and chances.
- **Error budget** (`/holyrood/uncertainty/budget`): for each ballot, the polls behind
  each party's average with their weights, the swing, and the size of each error.
- **Odds history** (`/holyrood/uncertainty/history`): the chances and ranges of every
  stored run.
- **Explore simulations** (`/holyrood/uncertainty/sims`): the simulations beside the
  central forecast, which can be filtered by the outcome. Add `/<number>` for one of them:
  both ballots, and every region's list seats round by round.

**To follow one constituency** from the polls to its region's list seats, open it from the
results page (`/holyrood/uncertainty/sims/seat/<id>`). It shows its chances, then the
central forecast's working: the swing, the constituency's share, who won the region's
other constituencies, the region's list share, and each D'Hondt round's quotients and
winner. `/holyrood/uncertainty/sims/<number>/seat/<id>` shows the same for one simulation,
with its errors. The polls behind the swing are in the error budget.

Results and the budget open on the latest run; add `/<election_id>` for another. Only
the latest-dated run keeps its regions and constituencies, and only it has a file of
simulations (`HOLYROOD_SIMULATIONS_PATH`). The simulation pages say so if that file is
missing, or is not the stored run's. A run made with `--no-uncertainty` shows its
central projection alone, and one stored before the error budget, or before the seat
ranges by ballot, shows its other ranges without them. Each page says what is missing;
to fill it in, run the model for that date again. [Ranges for
Holyrood](models.md#ranges-for-holyrood) explains the errors.

### Where the site's Holyrood figures are

| File | Figure | Page |
|-|-|-|
| `holyrood-prediction.json` | Each seat's winner and votes | `/holyrood/outputs/<id>` |
| | A constituency's vote ranges and chances (`u`) | Results, under Constituencies |
| | Each party's swing in each region, on each ballot (`swings`) | Error budget |
| `holyrood-prediction-uncertainty.json` | Seat and vote ranges, mean seats (`mean`, and `m` as whole seats), chances, seat histograms | Results |
| | Constituency and list seat ranges (`constituency_seats`, `list_seats`), and each region's list vote range (`list_vote`) | Results |
| `holyrood-trends.json` | Each date's seats, constituency vote, ranges and chances | Results for that run |
| | Each date's list vote (`lv`) and its range (`lvl`, `lvh`) | Results for that run |
| `holyrood-prediction-meta.json` | The latest poll used | Error budget |

The console shows more decimal places than the files. On an output's own page the two
ballots are counted apart, and a region's list votes, which are stored with each of its list
seats, are counted once.

## Export

`/export` (**Export**) is a global form. Tick the sections and what to write
(results, current forecast, metadata), then **Run export**. Dry run is on by default
and lists what would be written; choosing No writes the files into the repository,
after a confirmation. It runs `export/export_elections.py` once with `--sections`
and `--content`. The form and the flags are described in [Export](export.md).

Other pages link here with the boxes pre-ticked (for example **Export to site** after an
NYT results import); a link never changes the dry-run choice.

## Background runs and the run slot

A model run (with its **Export when done** step), the "rebuild history" box on
`/house/matchups`, `/senate/matchups` and `/president/matchup`, the Export page and
**Rebuild Database** run as background jobs. Submitting the form redirects to
`/runs/<id>`, a page that polls once a second and shows the live output; when the job
ends it shows the result block. The job carries on if you leave the page.

The console runs **one thing at a time**, through a single run slot. A job holds it for
its whole life, and so do the other long actions: the Holyrood import, confirming a
US results import, **Rebuild Current Senate**, the model step that finishes a poll
queue (Westminster or US), a Westminster single-poll model step and a by-election's
export step. A second action is refused, not queued, with "another run is in
progress" and, when a background job holds the slot, a link to it. Where an import
has already been committed (a poll queue's polls and matchup tracking, a Westminster
single-poll import, a by-election) only the model or export step after it is refused.
The slot lives in the console's process: it does not guard against a second console
or a script run by hand.

**Restore newest archive** (`/db/restore`, on the Admin page) is refused while a run
holds the slot, since the database file would be replaced under it. **Backup now**
is not.

The console asks for a [backup](database.md#backups) after any request that could
have written, including the POST that starts a job (even a dry run), and a
non-dry-run job asks for one again when it ends.

## Run log

Every command the console launches is recorded in `console-runs/`, a folder beside
the database file (the folder that holds `DATABASE_PATH`; by default
`~/dbs/console-runs/`). Each run has its own folder with:

- `record.json`: the run's id, section, label, argument vector, working directory,
  start and end times, duration, status, exit code, time limit, whether it was a dry
  run, and any error. It never holds the environment.
- `stdout.txt` and `stderr.txt`: the output, kept whole, including the partial
  output of a run that timed out.

A job that ran no command (a skipped US chamber, or one that failed before its
first step) gets a record of its own under its job id.

The status is `ok`, `failed` (non-zero exit), `timeout`, `crashed` (it could not
start, or raised something unexpected), `running` or `interrupted`.

The newest 200 runs are kept; set `CONSOLE_RUN_LOG_KEEP` to change that (a value that
is not a whole number of at least 1 means 200). The folder is not in git and not in
the off-machine backup.

`/runs` (**Runs**) lists the runs newest first; `?section=<slug>` keeps one section's
(`?section=other` the runs with no section, such as the export and the database
rebuild). `/runs/<id>` shows one run with its output. The pages are read-only. Backup
and Restore run inside the console, not as commands, so they are not in the log.

A record still marked `running` when the console starts is marked **interrupted**:
the console stopped while the run was in progress. Its command may have been stopped
or may have finished, and may still be writing the database, so check the output and
the database before running again.

## Model runs and the site files

Unticking **Export when done** skips the site export, but a model run can still
change a file in the repository, because the runners write some of them themselves:

- A Westminster model run writes `electionmaps/data/results/model_output_trends.json`,
  and `model_output_trends_meta.json` beside it when the run is the latest one.
- A Holyrood model run publishes `electionmaps/data/results/holyrood-trends.json`. Unless
  it is older than the latest stored run, it also writes `electionmaps/data/results/holyrood-prediction.json`
  and its meta and ranges files.
  The export only keeps Holyrood's manifest entry, so there is no Holyrood forecast
  to export (see [Export](export.md#filtered-exports)).
- The US runners write their poll-tracker trend JSON themselves, and a history
  rebuild rewrites it.

A dry run writes none of these and never exports, with one exception: a Westminster
dry run with an Output CSV chosen still writes that CSV and its `_regional_diffs`
sibling, under `models/westminster/output/` (relative to `data/`).

## Debug mode

The Werkzeug debugger and reloader are off. `CONSOLE_DEBUG=1` turns them on (see
[Run local server](../README.md#run-local-server)). A reload discards an in-flight
catch-up queue and marks a running job interrupted.

## Limits

- A stopped job (a timeout or a crash) does not stop processes its script started.
- A `CONSOLE_DEBUG=1` reload marks a running job interrupted.
- Restore is refused while a run is going.
