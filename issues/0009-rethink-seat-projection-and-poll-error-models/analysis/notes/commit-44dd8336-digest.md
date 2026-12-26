# Digest: what commit 44dd8336 holds that master does not

Written 2026-12-26 from read-only git commands (`git show`, `git diff`, `git log`, `git ls-tree`). No repo
script was run and the live database was not opened. Pointers are `44dd8336:<path>:<line>`, with line
numbers as in `git show 44dd8336:<path> | cat -n`. Numbers in tables were extracted by script from the
saved report JSONs, not retyped. Where something is my own inference rather than a statement in the
commit, it says so.

Contents: 0 Orientation, 1 Files with no counterpart on master, 2 The historical fixture, 3 The
conversion experiments, 4 US uncertainty code, 5 Other calibration and validation docs, 6 Saved files,
7 Observations for the rethink.

## 0. Orientation

- `44dd8336` = "data: add failed six-transition Westminster conversion experiment report", 2026-10-30
  17:25 UTC.
- **It is an ancestor of master.** `git log --oneline master..44dd8336` prints nothing and
  `git merge-base master 44dd8336` is `44dd8336` itself; master is 152 commits ahead. The content is
  "not on master" because later commits on master deleted it from the tree:

| Commit on master | Date | What it removed |
|-|-|-|
| `5a96e52c` chore: remove the US work so this branch ships Westminster uncertainty only | 2026-11-07 | 162 files, 402,625 lines deleted: US uncertainty, US poll trackers, and four ungated US model fixes |
| `39610fb9` chore: remove the offline Westminster conversion experiment from this branch | 2026-11-07 | 21 files, 529,284 lines deleted: everything `ab3fc62e`, `eaa73607`, `88bfc2a0` and `44dd8336` added |
| `91f4528e` (US midterm import, piece 12) | later | `uselectionmaps/data/results/us-house-forecast.json`, `us-senate-forecast.json` |
| `9f7c03c5` (restructure, piece 7/10) | later | tests of one-off scripts that moved to `data/archive/` |
| `4a7a8b9e` (console redesign, piece 3/12) | later | `data/console/templates/holyrood_model_run.html` |
| `63489017` chore: remove TODO.txt | 2026-12-26 | `TODO.txt` |

- `git diff --stat master 44dd8336`: 844 files changed, 963,239 insertions, 187,590 deletions. With
  `-M50%`: 162 paths only in 44dd8336 (status A), 258 only on master (D), 278 modified, 146 renamed.
  Most of the D/M side is master's later work (route weather, planetsim, the 2026 US results import,
  the console redesign) plus the `data/` restructure; none of that is covered here.
- The four commits that make up the Westminster experiment: `ab3fc62e` (2026-10-29, the eight-variant
  four-transition experiment and its report), `eaa73607` (2026-10-30, the frozen fixture, its loader
  and builder), `88bfc2a0` (2026-10-30, the six-transition contract), `44dd8336` (2026-10-30, the
  six-transition report only: one file, 308,893 lines).
- **Branch state changed while this digest was being written.** At the start,
  `git branch -a --contains 44dd8336` listed local branches `refine-westminster-and-us-poll-error-models`,
  `us-poll-errors-uncertainty` and `claude/planner-refine-poll-error-models-f5f524`. They no longer
  resolve: the planner branch records issues 0003 and 0004 as "dropped: out of date, replaced by 0009
  (Phil)" followed by "local cleanup" (planner commits `91efdbfd`, `ad3422cd`, 19:46 UTC). The commit
  is still reachable as an ancestor of master and as the tip of `origin/us-poll-errors-uncertainty`,
  so every `git show 44dd8336:<path>` below still works.

### Restructure map (moves only, same content family on master)

| At 44dd8336 | On master |
|-|-|
| `data/model_support/{calibration,cli,history,io,monte_carlo,persistence,poll_bases,polling,public_uncertainty,simulation_replay,summaries,trends,uncertainty}.py` | `data/models/support/` (same names) |
| `data/model_support/westminster_{uncertainty,validation,validation_inputs,validation_replay}.py` | `data/models/westminster/` (same names) |
| `data/scripts/{build_final_poll_errors,calibrate_uncertainty,validate_westminster_uncertainty}.py` | `data/models/westminster/` (same names) |
| `data/scripts/export/*.py`, `data/scripts/export_elections.py` | `data/export/` |
| `data/console/blueprints/*`, `data/console/services/*` | `data/console/{admin,holyrood,polls,shared,us,westminster}/` |
| `data/models.py`, `data/db.py`, `data/config.py` | `data/core/` (`models.py` is `schema.py`) |
| `data/polls/importers/` | `data/importers/polls/` |
| `data/old_data/scripts/...`, `data/old_data/files/usa/senate-20{20,22,24}.json` | `data/importers/results/...`, `data/importers/seed/`, `data/inputs/us/` |
| `data/scripts/{migrate_*,repair_*,backfill_poll_bases,poll_sources,reset_us_poll_matchups,scrape_holyrood_2026}.py` | `data/archive/` |

Import paths inside the removed code use the old layout (`from model_support.monte_carlo import ...`,
`from scripts import calibrate_uncertainty`), so nothing from 44dd8336 runs on master without
re-pathing.

## 1. Files in 44dd8336 with no counterpart on master

Line counts are the deletion counts from `git show --stat 39610fb9` and `git show --stat 5a96e52c`.

### 1a. Westminster conversion experiment (removed by 39610fb9)

| Purpose | Path at 44dd8336 | Lines |
|-|-|-|
| Design: pair arrays, projection, cluster loadings, draws, fixture adaptor | `data/model_support/westminster_conversion_design.py` | 642 |
| Fit, fold evaluation, synthetic recovery, kernel parity, contracts | `data/model_support/westminster_conversion_validation.py` | 860 |
| Orchestration, fold plan, gate, report writer/reader | `data/model_support/westminster_conversion_report.py` | 372 |
| Atomic stage checkpoints (scratch state) | `data/model_support/westminster_conversion_checkpoint.py` | 82 |
| Fixture loader and validator | `data/model_support/westminster_historical_transitions.py` | 662 |
| Fixture builder (from downloaded sources) | `data/scripts/build_westminster_historical_fixture.py` | 1,140 |
| CLI to run the experiment | `data/scripts/validate_westminster_conversion.py` | 105 |
| Experiment specification | `data/models/westminster/conversion-prototype-method.md` | 228 |
| Frozen fixture | `data/models/westminster/historical-transitions-v1.json` | 35,357 |
| Four-transition report | `data/models/westminster/uncertainty_conversion_prototype_report.json` | 178,346 |
| Six-transition report | `data/models/westminster/uncertainty_conversion_historical_report.json` | 308,893 |
| Console page for the saved reports | `data/console/templates/uncertainty_conversion_validation.html` | 179 |
| Tests | `data/tests/test_westminster_conversion_validation.py` (407), `test_westminster_conversion_report.py` (449), `test_westminster_conversion_historical.py` (389), `test_westminster_historical_transitions.py` (1,073) | 2,318 |

Edits to files that still exist on master, reverted by 39610fb9:

- `44dd8336:README.md:81-107`: how to run the experiment, the two contracts, checkpoints.
- `44dd8336:data/console/blueprints/uncertainty.py:427-458`: routes
  `/westminster/uncertainty/conversion-validation` and `.../six-transition`.
- `44dd8336:data/model_support/westminster_validation.py:77-98`: `historical_pair()`, a helper that
  builds and fits one transition's cells from any vote source, with `additive_party_ids` and a hashed
  `identity`. Master inlines this inside `load_pairs` again, so a fixture-fed transition has no entry
  point on master.
- `44dd8336:data/model_support/westminster_validation_inputs.py:56`: `content_hash` made public
  (master has `_content_hash`).
- `data/console/templates/uncertainty_validation.html`: one link to the experiment page.

### 1b. US uncertainty and the US fixes that rode along (removed by 5a96e52c)

| Purpose | Paths at 44dd8336 (lines) |
|-|-|
| Monte Carlo kernel and config | `data/model_support/us_simulation.py` (756), `us_uncertainty.py` (328), `us_run.py` (450), `us_outcomes.py` (123) |
| Office-specific counting | `us_president.py` (73), `us_senate.py` (175), `senate_cycles.py` (427) |
| Calibration and comparison | `us_calibration.py` (1,228), `us_calibration_comparison.py` (792), `us_comparison_inputs.py` (195), `us_comparison_president.py` (123), `us_comparison_senate.py` (250) |
| Anchors and baseline audit | `us_house_anchors.py` (241), `us_house_baseline.py` (265), `us_senate_anchors.py` (132) |
| Release gate, replay, validation | `us_release.py` (277), `us_replay.py` (429), `us_validation.py` (437), `us_validation_contracts.py` (240), `us_validation_io.py` (229) |
| Poll evidence columns | `us_poll_evidence.py` (64), `data/scripts/migrate_add_us_poll_evidence.py` (104), `backfill_us_poll_evidence.py` (178) |
| Scripts | `data/scripts/calibrate_us_uncertainty.py` (89), `validate_us_uncertainty.py` (72), `audit_us_house_anchors.py` (183), `audit_us_house_baseline.py` (56), `export/us_uncertainty.py` (165), `export/senate.py` (141) |
| Docs | `data/models/us/simulation-kernel.md` (95), `uncertainty-calibration-sources.md` (168), `uncertainty-contracts.md` (328), `uncertainty-operations.md` (292), `uncertainty-readiness.md` (154), `validation-2026.md` (177), `poll-evidence.md` (59), `phantom-party-fix.md` (48), `senate-cycles.md` (48), `house-2024-baseline-audit.md` (158), `house_anchors/source-audit.md` (216) |
| Calibration evidence | `data/models/us/calibration/`: `house-{candidate,inputs,report}.json`, `house-report.md`, `president-{candidate,comparison-inputs,comparison-report}.json`, `president-comparison-report.md`, `senate-{candidate,comparison-inputs,comparison-report,comparison-report-house-anchor-v2}.json`, `senate-comparison-report.md`, `senate-comparison-report-house-anchor-v2.md`, `senate-comparison-house-anchor-v2-review.md` |
| Release and readiness state | `data/models/us/{house,senate,president}-release.json`, `uncertainty-readiness-2026-10-22.json` |
| Pinned inputs | `data/models/us/baseline_audit/house-2024.json` (25,872), `house_anchors/{accepted,candidates}-v1.json`, `senate_cycles/{cycles-v1,roster-2026-v1}.json` |
| Console | `data/console/blueprints/us_uncertainty_explorer.py` (147), the uncertainty routes in `blueprints/us.py:118-260`, `services/us_uncertainty_explorer.py` (452), `templates/us_uncertainty_{budget,calibration,comparison,explorer,hub,validation}.html` |
| Tests | `data/tests/test_us_{calibration,calibration_comparison,house_anchors,house_baseline,house_persistence,house_public,poll_evidence,president_uncertainty,review_export,review_guards,robustness,senate_anchor_comparison,senate_anchors,senate_console_provenance,senate_uncertainty,simulation,uncertainty_contracts,uncertainty_explorer,validation}.py`, `test_senate_cycles.py`, `data/tests/fixtures/us_uncertainty/*.json` (7 files) |
| Front end | `electionmapslogic/us-uncertainty.js` (183), `model-descriptors.js` (32), `features/polltracker-us.js` (143), `tests/us-{house,senate,president}-uncertainty.test.js`, `tests/seat-popup-uncertainty.test.js` |

5a96e52c also stripped US parts out of files that survive on master, most heavily
`data/models/us/_common.py` (867 lines changed), `data/model_support/trends.py` (295),
`public_uncertainty.py` (179), `persistence.py` (100), `data/scripts/export_elections.py` (135) and
`data/models/us/run_us_senate_model.py` (49). Section 4 covers what that code did.

### 1c. Present at 44dd8336, absent on master, but not model content

- `TODO.txt`: one line about map hover text.
- `uselectionmaps/data/results/us-house-forecast.json` and `us-senate-forecast.json`: plain central
  forecast exports (section 4, part H). The Senate one survives as a test fixture at
  `electionmapslogic/tests/fixtures/us-senate-forecast.json`.
- Tests of archived one-off scripts: `data/tests/test_{backfill_poll_bases,convert_wiki_presidential,migrate_add_model_uncertainty,migrate_add_poll_bases,migrate_add_us_poll_scope,migrate_drop_seat_geometry,repair_poll_records,repair_regional_poll_rows,reset_us_poll_matchups,scrape_holyrood_2026}.py`.
- `data/console/templates/holyrood_model_run.html` (console redesign).
- Two `data/election_data/lib/python3.10/site-packages/setuptools/...` entries (tracked venv noise).

Everything else flagged A by the diff is a moved file whose rename detection failed (for example
`data/model_support/westminster_validation_replay.py`, `data/scripts/export_elections.py`,
`data/console/blueprints/{home,site,db_admin,holyrood,westminster,uncertainty_explorer}.py`,
`data/console/services/runner.py`, `data/old_data/scripts/usa/*.py`); see the restructure map.

## 2. The fixture `historical-transitions-v1.json`

Path: `44dd8336:data/models/westminster/historical-transitions-v1.json` (35,357 lines, 744,371 bytes,
`content_sha256` `109cdba457cbdef9dcd57141c8487b3c9b9853afc8be0c2245f69858de373bdd` at `:2478`).
Added by `eaa73607`. Saved whole to
`/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/historical-transitions-v1.json`.

### Schema

Top-level keys (schema `westminster-historical-transitions-v1`, `:35332`):

| Key | Lines | Content |
|-|-|-|
| `audit` | 2-2477 | `elections` (per-election totals, shares, winners, reconciliation), `mapping` (:245), `open_questions` (:417), `party_mapping` (:427; every source party name with its key and votes), `spot_checks` (:2405) |
| `content_sha256` | 2478 | SHA-256 of the body as sorted-key compact JSON |
| `elections` | 2479-35169 | `1997` (:2480), `2001` (:13413), `2005n` (:24407); each has `boundaries`, `label`, `notional`, `polling_date`, `seats` |
| `parties` | 35170-35184 | 13 party keys mapped to database party names |
| `provenance` | 35185-35331 | `builder`, `database_crosswalk`, `retrieved_on` (2026-10-30), `sources` (16 files with URL, SHA-256, bytes, use), `unavailable_sources` |
| `schema` | 35332 | |
| `transitions` | 35333-35357 | two transitions with their excluded Speaker seats |

Each seat is keyed by constituency code and has: `name`, `nation`, `region`, `speaker` (bool),
`speaker_votes`, `unknown_other`, `valid_votes` (published per-seat valid vote, or null), `votes`
(party key to votes, only parties that stood and polled at least one vote), `winner`.

### Elections, geography and row counts

| Key | Label | Polling date | Boundaries | Seats | By nation (Eng / Sco / Wal / NI) | Candidate rows parsed | Party-vote entries | Total votes | `valid_votes` published |
|-|-|-|-|-|-|-|-|-|-|
| `1997` | 1997 General Election | 1997-05-01 | 1997 boundaries, actual results | 659 | 529 / 72 / 40 / 18 | 3,718 | 3,017 | 31,291,372 | none (all null) |
| `2001` | 2001 General Election | 2001-06-07 | 1997 boundaries, actual results | 659 | 529 / 72 / 40 / 18 | 3,320 | 3,078 | 26,370,191 | none (all null) |
| `2005n` | 2005 General Election on 2010 boundaries | 2005-05-05 | 2010 boundaries: England, Wales and NI notional (591), Scotland actual (59) | 650 | 533 / 59 / 40 / 18 | 3,358 (382 of them Scotland actual) | 2,954 | 27,148,510 | 591 seats; 59 Scottish null |

1,968 seat records in all. Regions are the 12 of the database map "UK Constituencies pre 2019": nine
English regions plus Scotland, Wales, Northern Ireland. 1997 and 2001 regional seat counts: South East
83, North West 76, London 74, Scotland 72, West Midlands 59, Yorkshire and The Humber 56, East of
England 56, South West 51, East Midlands 44, Wales 40, North East 30, NI 18. 2005n: South East 84,
North West 75, London 73, Scotland 59, West Midlands 59, East of England 58, South West 55, Yorkshire
54, East Midlands 46, Wales 40, North East 29, NI 18.

Transitions (`:35333-35357`; pinned in the loader at
`44dd8336:data/model_support/westminster_historical_transitions.py:97-115`):

| Label | Earlier | Later | How seats match | Excluded (Speaker) seats |
|-|-|-|-|-|
| `1997→2001` | fixture `1997` | fixture `2001` | by constituency code; both elections were fought on the 1997 boundaries, so **no notional results are needed** | `E14000498` West Bromwich West (Boothroyd, 1997), `S19970045` Glasgow Springburn (Martin, 2001) |
| `2005n→2010` | fixture `2005n` | the **database's** "2010 General Election" on map "UK Constituencies pre 2019" | by seat name and region (the fixture carries the database's names; 25 names were taken from the database, e.g. "Birmingham Edgbaston" for the source's "Birmingham, Edgbaston") | `S14000032` Glasgow North East (Martin, 2005), `E14000608` Buckingham (Bercow, 2010) |

So the 2010 result is not in the fixture: loading the 2005n→2010 transition needs a read-only database
connection (`44dd8336:data/model_support/westminster_conversion_design.py:278-372`).

How results were put on common boundaries:

- 1997→2001: same boundaries at both elections; nothing notional.
- 2005n→2010: for England, Wales and Northern Ireland the fixture uses "the official 2005 notional
  results" on the 2010 boundaries, from the UK Parliament election results site file
  `https://electionresults.parliament.uk/general-elections/7/candidacies.csv` (591 seats, with codes,
  regions, candidate votes and valid votes). The fixture does not name who compiled the notionals.
  Scotland's 59 seats use the actual 2005 result, because Scotland's boundaries changed in 2005 and
  were unchanged in 2010.
- 2001→2005 is not in the fixture. The audit notes 587 non-Scottish 2005 seats on 1997 boundaries
  (`audit.mapping.scotland_2005.other_2005_seats_on_1997_boundaries`), and the same source file
  carries the 2005 actual results, but the builder takes only Scotland's 59 from it. Whether a
  2001→2005 transition on those 587 seats is buildable from the retrieved sources is my inference; it
  was not attempted. 1992→1997 would need 1992 notionals, which were not retrieved.

### Parties

13 keys (`:35170-35184`): `con`, `lab`, `ld`, `green`, `ukip`, `snp`, `plaid`, `dup`, `uup`, `sdlp`,
`sf`, `alliance`, `other` (database "Others"). Seats in which each key has votes:

| Key | 1997 | 2001 | 2005n |
|-|-|-|-|
| con | 648 | 643 | 631 |
| lab | 639 | 640 | 631 |
| ld | 639 | 639 | 631 |
| other | 618 | 394 | 179 |
| ukip | 189 | 428 | 505 |
| green | 95 | 145 | 206 |
| snp | 72 | 72 | 59 |
| plaid | 40 | 40 | 40 |
| sdlp | 18 | 18 | 18 |
| sf | 17 | 18 | 18 |
| uup | 16 | 17 | 18 |
| dup | 9 | 14 | 18 |
| alliance | 17 | 10 | 0 (inside `unknown_other`) |

Rules (`44dd8336:data/scripts/build_westminster_historical_fixture.py:182-219`, `:304-327`): Labour
Co-op is Labour; NI Conservatives are `con`; Greens (NI) and Scottish Greens are `green`; the
Referendum Party (1997) is `other`, not UKIP's precursor; BNP, Respect and Health Concern are `other`.
The Speaker's votes are held apart as `speaker_votes` (23,969 / 16,053 / 15,153) and the seat is
flagged. **`unknown_other`**: the 2005 notional file names only Con, Lab, LD, UKIP, Green, BNP, Plaid,
the four large NI parties, Respect and Health Concern; everything else is an unnamed aggregate kept as
one per-seat total (339 seats, 333,843 votes, 1.23% nationally), never split or zeroed.

Audit figures (`:3-244`), pinned by `44dd8336:data/tests/test_westminster_historical_transitions.py:849-858`:

| Election | Lab share | Con share | LD share | Winners (Lab / Con / LD / others) |
|-|-|-|-|-|
| 1997 | 43.2268% | 30.6899% | 16.7595% | 418 / 165 / 46 / UUP 10, SNP 6, Plaid 4, SDLP 3, DUP 2, SF 2, other 2, Speaker 1 |
| 2001 | 40.6707% | 31.6944% | 18.2643% | 412 / 166 / 52 / UUP 6, DUP 5, SNP 5, SF 4, Plaid 4, SDLP 3, other 1, Speaker 1 |
| 2005n | 35.1859% | 32.3487% | 22.0471% | 348 / 210 / 62 / DUP 9, SNP 6, SF 5, SDLP 3, other 3, Plaid 2, UUP 1, Speaker 1 |

### How it was built and from what

Builder: `44dd8336:data/scripts/build_westminster_historical_fixture.py` (docstring `:1-39`). It
fetches nothing; it parses a directory of unmodified downloads and stops on any failed check. It opens
the project database read-only for the 2010 map's seat names, regions and party rows, so it was not
run for this digest.

| Source file | Origin | Used for |
|-|-|-|
| `uk-general-elections-download.csv` (9.0 MB) | `ukparliament/uk-general-elections` at commit `645fa501…`, `db/data/download.csv` (the data file behind `api.parliament.uk/uk-general-elections`) | 1997, 2001 and Scotland-2005 candidate votes |
| `2005n_candidacies.csv` (2.3 MB) | `electionresults.parliament.uk/general-elections/7/candidacies.csv` | the 591 notional seats |
| `psephology.db` (4.9 MB) | `ukparliament/psephology-datasette` at commit `cc94141c…` | constituency codes, nations and English regions on the 1997 and 2010 boundaries |
| `ge42.html`, `ge43.html`, `ge44.html` | api site index pages for 1997, 2001, 2005 | check the seat lists (659 / 659 / 646 listed and matched) |
| 10 election pages | api site | row-by-row spot checks (Aberavon, West Bromwich West, Tatton, Belfast West 1997; Glasgow Springburn, Wyre Forest, Aberavon 2001; Glasgow North East, Orkney and Shetland, Edinburgh South 2005), all matching |

Unavailable: House of Commons Library CBP-8647, HTTP 403 on 2026-10-30, so its per-seat and national
totals were not checked (`:35324-35331`).

Open questions recorded in the fixture (`:417-426`; source text at the builder `:304-327`):

1. No independent published total was retrieved for 1997, 2001 or Scotland 2005; those seats have
   `valid_votes` null and their national shares are unverified.
2. The 2005 notional total (24,814,623) is in the same file as the seat results, so it checks internal
   consistency only.
3. 2005n has no `alliance` and names `green` in only 190 notional seats; the rest is in `unknown_other`.
4. Referendum Party counted as `other`.
5. NI Conservatives as `con`; Greens (NI) and Scottish Greens as `green`.
6. The 1997-boundary Scotland and NI codes (`S1997…`, `N1997…`) are the results database's own
   identifiers, not ONS codes (90 such codes).
7. Only 10 election pages and three index pages were compared with the data file.
8. Downloaded HTML pages carry per-request tokens, so their hashes are not reproducible; the
   pinned-commit files are.

The loader (`44dd8336:data/model_support/westminster_historical_transitions.py`) needs no database. It
checks the schema, the content hash and every seat, and recomputes every audit figure the seats
determine; `party_mapping`, `spot_checks`, `mapping.index_pages` and `open_questions` are
informational and not validated (docstring `:1-28`).

### Sample

Aldershot across the three elections (`E14000001` in 1997 and 2001, `E14000530` in 2005n at `:24413-24428`):

```json
"1997":  {"name": "Aldershot", "nation": "England", "region": "South East England", "speaker": false,
          "speaker_votes": 0, "unknown_other": 0, "valid_votes": null,
          "votes": {"con": 23119, "lab": 13057, "ld": 16498, "other": 683, "ukip": 794}, "winner": "con"}
"2001":  {"name": "Aldershot", "nation": "England", "region": "South East England", "speaker": false,
          "speaker_votes": 0, "unknown_other": 0, "valid_votes": null,
          "votes": {"con": 19106, "green": 630, "lab": 11394, "ld": 12512, "other": 849, "ukip": 797}, "winner": "con"}
"2005n": {"name": "Aldershot", "nation": "England", "region": "South East England", "speaker": false,
          "speaker_votes": 0, "unknown_other": 1254, "valid_votes": 41962,
          "votes": {"con": 18474, "lab": 9113, "ld": 12129, "ukip": 992}, "winner": "con"}
```

A Speaker seat (`S19970045`, 2001, `:23233`):

```json
{"name": "Glasgow Springburn", "nation": "Scotland", "region": "Scotland", "speaker": true,
 "speaker_votes": 16053, "unknown_other": 0, "valid_votes": null,
 "votes": {"other": 3376, "snp": 4675}, "winner": "speaker"}
```

### How the experiment consumed it (`44dd8336:data/models/westminster/conversion-prototype-method.md:70-110`)

- Party, region and seat ids come from the database; fixture keys go through `PARTY_ID_ALIASES`.
  1997→2001 seats get synthetic ids from 1,000,000 in code order (`westminster_conversion_design.py:237`).
- The Speaker's seat at either election is excluded; the Speaker's votes join Others.
- For 2005n→2010 only, 2005n Scottish Green votes are folded into Others, because the database's 2010
  result codes every Scottish minor party as Others (`westminster_conversion_design.py:227-234`).
- `unknown_other` keeps its own party column (id -1, "Unnamed minor parties (2005 notional)"),
  additive like Others, never a calibration cell.
- Accepted limitations of 2005n→2010 (method doc `:98-110`): NI Alliance and Greens are unnamed in
  2005n, so their 2010 cells are excluded as "party absent"; English Greens are named in only 176
  2005n seats; and the **database's 2010 NI rows have no Conservative row and no UUP votes in Belfast
  West, Mid Ulster or Fermanagh and South Tyrone**, flagged as "a database data question, to be
  investigated separately; it also affects the existing 2010→2015 transition".

Seats scored per fold after exclusions (from the six-transition report): 2010→2015 649, 2015→2017 649,
2017→2019 648, 2019n→2024 649, 1997→2001 657, 2005n→2010 648.

## 3. The Westminster conversion experiments

### What "conversion error" means here

The production kernel projects each seat as
`share = baseline + swing + λ·(proportional − swing) + national/regional error + seat error`, clamped
at zero and renormalised (`44dd8336:data/model_support/monte_carlo.py:1038-1056`). The central
projection has λ = 0, which is uniform regional swing; λ pushes towards proportional swing. Production
scales (`44dd8336:data/models/westminster/uncertainty_config.json`, same on master): `sigma_nat` 2.94,
`sigma_reg` 1.5, `sigma_seat` 4.9, `sigma_lambda` 0.38, with seat and λ scales from four same-boundary
transitions (2010→2015, 2015→2017, 2017→2019, 2019n→2024).

The conversion test removes all polling error: the model is given the **actual regional vote swings**
of the held-out election, so only the votes-to-seats step (seat noise and λ) is left. The question is
whether the 90% interval for each party's seat total contains the actual seat total. Master's shipped
validation of the production Gaussian kernel on this test covers 12 of 20 cells
(`master:data/docs/westminster-uncertainty.md:57-63`; same sentence at `44dd8336:README.md:117-121`).

### The three attempts

| # | Attempt | Where the evidence is | Best variant | Candidate |
|-|-|-|-|-|
| 1 | Direct cluster fit (scratch scripts in `/tmp`, never committed) | **Not in 44dd8336.** Planner branch only: `planner:issues/0001-poll-errors-simulation/threads/fix-poll-errors-simulation-review-findings/plan.md:423-435` and `assessment.md` in the same folder | 15/20 | n/a |
| 2 | Eight-variant offline experiment, four transitions | `ab3fc62e`; report `44dd8336:data/models/westminster/uncertainty_conversion_prototype_report.json` | 15/20 (all four cluster variants) | 15/20 |
| 3 | Same experiment, six transitions | fixture `eaa73607`, contract `88bfc2a0`, report `44dd8336:data/models/westminster/uncertainty_conversion_historical_report.json` | 15/20 (V5, V6) | 14/20 |

Attempt 1 as the planner record states it (not verifiable from the commit): a three-band nation ×
party cluster term fitted by direct Monte Carlo moment matching, 3,000 training draws per pair and
6,000 held-out draws; leave-one-out cluster scales 7.295 (2015 held out), 7.365 (2017), 7.236 (2019)
and 1.295 (2024); all 15 earlier cells covered, no 2024 cell covered. Held-out 2024 intervals: Labour
321-361 (actual 411), Conservative 189-240 (121), LD 42-63 (72), SNP 11-21 (9), Others 1-3 (7);
leader/runner standardised misses +5.89 / −5.99. Two follow-up diagnostics (full-loading residual
calibration and regional balancing) also reached only 15/20.

### The model tested in attempts 2 and 3

Specification: `44dd8336:data/models/westminster/conversion-prototype-method.md` (228 lines). Code:
`44dd8336:data/model_support/westminster_conversion_design.py` and `westminster_conversion_validation.py`.

Per simulation, for seat n and party j (`westminster_conversion_design.py:116-132`, `:521-544`):

    x[n,j] = baseline[n,j] + additive[n,j] + λ·(proportional[n,j] − additive[n,j]) + e[n,j]
    x = max(x, 0); if the row sums to 0 use the baseline; shares = 100·x / Σx; winner = argmax
    e[n,j] = centre_q( s[n,j]·(σ_seat·u[n,j] + σ_cluster·η[c(n,j), j]) )

where `additive` is the held-out election's actual regional swing, `s` is the production share scale
`sqrt(p(1−p))/sqrt(p_ref(1−p_ref))` at the central share (`monte_carlo.py:481-495`, `p_ref` 0.3), and
`centre_q` subtracts `q·Σe` across parties so the errors sum to zero (`monte_carlo.py:893-897`). There
is no national or regional polling error in this experiment.

Three optional terms, crossed to give eight variants (`westminster_conversion_validation.py:55-75`):

| Term | Off | On |
|-|-|-|
| **Cluster** (the correlated conversion term) | `σ_cluster = 0` | `η ~ N(0,1)` drawn once per simulation for each of 12 clusters × each party. A seat's cluster for party j is its nation (England, Scotland, Wales, NI) × the tercile of **party j's own baseline share** among that nation's seats, ties kept together (`westminster_conversion_design.py:415-428`). So "Labour in the English seats where Labour was strongest" move together, with a different band membership for every party. |
| **Seat tails** | `u ~ N(0,1)` | `u ~ Student-t(ν)`, ν profiled over the grid 2.25, 2.5, 3, 4, 6, 10, 30 and Gaussian (`:46`); `σ_seat` is the t core scale, not its SD |
| **Predictive λ** | `λ ~ N(0, σ_λ²)` | `λ ~ σ_λ·t(df)`, df = number of training transitions (3 or 5), no variance normalisation |

In every variant λ is zero-centred and `σ_λ` is the RMS of the training transitions' fitted λ
(`westminster_conversion_validation.py:242-244`). The candidate is all three on:
`cluster-student-predictive_lambda`.

### How it was fitted

- **Folds.** Leave one transition out; every fitted quantity uses only the training transitions
  (`westminster_conversion_report.py:93-119`; leakage raises at `:263-267` and
  `westminster_conversion_validation.py:564-565`). Four-transition contract: train on 3. Six-transition
  contract: each of the four database transitions is held out in turn and trained on the other three
  plus both historical ones (5); two extra **report-only** folds hold out 1997→2001 and 2005n→2010 and
  train on the other five. All transitions have equal weight.
- **Estimator.** Simulation-based minimum distance, explicitly not maximum likelihood (method doc
  `:115-142`). For each training transition, refit λ by least squares on the fixed eligible cells,
  scale residuals by the share scale, and compute five summaries: total residual second moment, the
  cluster quadratic moment through the full loadings, and the 50th, 90th and 99th percentiles of
  absolute residuals (`westminster_conversion_design.py:470-487`). Objective = equal-transition mean of
  the sum of five squared standardised differences between observed and forward-simulated summaries
  (`westminster_conversion_validation.py:271-282`). Weights are fixed per fold from a 256-draw Gaussian
  no-cluster reference, floored at 0.001 and 5% of the reference mean (`:252-266`).
- **Search.** Bounded finite-difference Gauss-Newton on (`σ_seat`, `σ_cluster`) in [0, 16] points for
  each ν, at most 96 objective evaluations per profile, with backtracking and a resolution-stationarity
  probe (`westminster_conversion_validation.py:313-433`; contract `:139-195`). 128 training draws, then
  repeated at 256 to check Monte Carlo stability. Common random numbers; seeds 821741 (reference),
  821742 (fit), 821743 (evaluation), 821744 (recovery).
- **Evaluation.** 6,000 independent simulations per held-out fold (`:559-685`). Cells are the top five
  parties by actual seats in the fold; the interval is the 5th to 95th percentile of simulated seat
  totals (`:602-615`).
- **Synthetic recovery first.** Two fixed synthetic scenarios (384 seats per transition; seat 1.5,
  cluster 0, Gaussian, λ 0.3; and seat 1.5, cluster 1.0, ν 4, λ 0.3 with df 3) must be recovered, and
  the kernel must match production bit for bit with the new terms off, before any historical scoring
  (`:732-860`; method doc `:190-212`). Both passed in both reports.

### The gate

`44dd8336:data/model_support/westminster_conversion_report.py:307-316`. All eight checks must pass:

| Check | Rule |
|-|-|
| `coverage` | exactly 20 cells and at least **17** covered (the 20 cells are the four database folds × top five parties; report-only folds add none) |
| `standardized_rms` | RMS over the four folds of the leader's and the runner-up's standardised seat error, each inside the 5-95% range of the model's own paired predictive reference (`:122-145`) |
| `fit_stability` | 128- vs 256-draw fits: scales within max(0.25 pt, 20%), cluster variance fraction within 0.10 |
| `fit_identification` | optimiser converged, not at the scale bound or the lowest ν, λ attribution resolved, and near-optimal ν profiles (within 1 objective unit) not materially different |
| `lambda_attribution` | seat/cluster noise explains at most 25% of the observed training λ mean square |
| `vote_mean_bias` | simulated national mean vote share within 0.15 points of the central projection, every party, every fold |
| `evaluation_precision` | at least 6,000 evaluation draws |
| `declared_training_precision` | fit draws equal 128 |

The report's `decision` starts as `stop_before_engine` and becomes `offline_gate_passed` only if the
candidate passes (`:194`, `:337-340`).

### Results in one paragraph

No variant passes in either contract. Without the cluster term coverage is 13/20 in both contracts.
With it, 15/20 on four transitions; on six transitions 15/20 for the Gaussian-seat cluster variants and
14/20 for the Student-t ones, including the candidate. Every variant fails `standardized_rms` (leader
RMS 2.5 to 4.9 against a reference range of roughly 0.4 to 1.6). 2015→2017 and 2017→2019 are covered
5/5 by every variant. The misses are: 2019n→2024, where Labour, Conservative, Liberal Democrat and SNP
miss in every variant of every contract (only Sinn Féin is covered); 2010→2015 SNP (56 against an
upper bound of 54 or 55) in every variant; 2010→2015 Conservative and Labour in the no-cluster
variants; and 2010→2015 Conservative by one seat in the six-transition Student-t cluster variants.
The report-only folds miss the 1997→2001 Labour and Conservative totals in every variant (Labour 411
against 376-407 in the candidate), and 2005n→2010 Conservative and Liberal Democrat in the no-cluster
variants (Liberal Democrat by one seat in the Student-t cluster variants).

2024 in the candidate: four-transition Labour 317-361 against 411 actual and Conservative 181-242
against 121; six-transition Labour 322-358 and Conservative 188-237.

### Per-cell tables

Extracted by `gen_tables.py` from the two report JSONs. Intervals are the 5th to 95th percentile of
simulated seat totals; `Y` = actual inside, `MISS` = outside. `Central` is the deterministic
projection (λ = 0, no errors) given the actual regional swings. Seat totals exclude the Speaker's
seat at either election of the pair, so a few totals are one below the usual figure: Labour 411
not 412 in 2001 (West Bromwich West dropped), Labour 257 not 258 in 2010 (Glasgow North East),
Conservative 364 not 365 in 2019 (Buckingham). Labour's 411 in 2024 is the usual figure.
`sigma_seat` for a Student-t variant is the t core scale, not the SD.

#### Variant key

|Key|Variant name in report|
|-|-|
|V1 base|`no_cluster-gaussian-gaussian_lambda`|
|V2 +predλ|`no_cluster-gaussian-predictive_lambda`|
|V3 +t|`no_cluster-student-gaussian_lambda`|
|V4 +t+predλ|`no_cluster-student-predictive_lambda`|
|V5 +cluster|`cluster-gaussian-gaussian_lambda`|
|V6 +cluster+predλ|`cluster-gaussian-predictive_lambda`|
|V7 +cluster+t|`cluster-student-gaussian_lambda`|
|V8 candidate (cluster+t+predλ)|`cluster-student-predictive_lambda`|

#### Four-transition report (`uncertainty_conversion_prototype_report.json`, schema `westminster-conversion-prototype-v1`, decision `stop_before_engine`, candidate `cluster-student-predictive_lambda`, 6000 evaluation draws/fold)

##### Gate checks by variant (four-transition)

|Variant|cluster|student-t seats|predictive lambda|Coverage (gated)|coverage|declared_training_precision|evaluation_precision|fit_identification|fit_stability|lambda_attribution|standardized_rms|vote_mean_bias|std RMS leader (ref 5-95%)|std RMS runner-up (ref 5-95%)|Gate|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|V1 base|False|False|False|13/20|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|4.13 (0.42-1.54)|4.15 (0.42-1.54)|FAIL|
|V2 +predλ|False|False|True|13/20|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|3.21 (0.40-1.56)|3.02 (0.39-1.58)|FAIL|
|V3 +t|False|True|False|13/20|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|4.55 (0.41-1.54)|4.21 (0.42-1.55)|FAIL|
|V4 +t+predλ|False|True|True|13/20|FAIL|pass|pass|FAIL|pass|pass|FAIL|FAIL|3.51 (0.39-1.54)|3.05 (0.39-1.59)|FAIL|
|V5 +cluster|True|False|False|15/20|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|4.01 (0.42-1.55)|4.02 (0.41-1.55)|FAIL|
|V6 +cluster+predλ|True|False|True|15/20|FAIL|pass|pass|pass|FAIL|pass|FAIL|FAIL|3.09 (0.40-1.57)|2.92 (0.40-1.59)|FAIL|
|V7 +cluster+t|True|True|False|15/20|FAIL|pass|pass|FAIL|FAIL|pass|FAIL|FAIL|3.11 (0.42-1.55)|2.99 (0.41-1.54)|FAIL|
|V8 candidate (cluster+t+predλ)|True|True|True|15/20|FAIL|pass|pass|FAIL|FAIL|pass|FAIL|FAIL|2.72 (0.41-1.57)|2.47 (0.40-1.56)|FAIL|

##### All 20 gate cells, 90% interval (5th-95th percentile of simulated seats) per variant (four-transition)

|Fold|Party|Actual|Central|V1|V2|V3|V4|V5|V6|V7|V8|
|-|-|-|-|-|-|-|-|-|-|-|-|
|2010→2015|Conservative|330|316|304-327 MISS|302-327 MISS|302-325 MISS|300-325 MISS|296-334 Y|295-333 Y|295-332 Y|294-331.1 Y|
|2010→2015|Labour|232|247|235-256 MISS|234-256 MISS|235-256 MISS|235-256 MISS|228.9-264 Y|228-263 Y|228-264 Y|228-263 Y|
|2010→2015|Scottish National Party|56|55|46-54 MISS|44-54 MISS|46-54 MISS|44-54 MISS|45-54 MISS|43-54 MISS|46-55 MISS|44-55 MISS|
|2010→2015|Liberal Democrats|8|9|4-28 Y|2-35 Y|4-28 Y|2-35 Y|4-29 Y|2-35 Y|4-29 Y|2-35 Y|
|2010→2015|Democratic Unionist Party|8|8|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|
|2015→2017|Conservative|317|319|305-325 Y|305-325 Y|305-325 Y|305-325 Y|298-332 Y|305-325 Y|298-332 Y|298-331 Y|
|2015→2017|Labour|262|262|259-281 Y|258-281 Y|257.9-279 Y|257-280 Y|252-287.1 Y|258-281 Y|252-286 Y|251-285 Y|
|2015→2017|Scottish National Party|35|37|26-37 Y|26-37 Y|27-38 Y|27-38 Y|26-38 Y|26-37 Y|26-38 Y|27-39 Y|
|2015→2017|Liberal Democrats|12|10|8-16 Y|8-16 Y|8-16 Y|8-16 Y|7-16 Y|8-16 Y|7-16 Y|7-16 Y|
|2015→2017|Democratic Unionist Party|10|10|8-11 Y|8-11 Y|8-11 Y|8-11 Y|8-11 Y|8-11 Y|8-11 Y|8-11 Y|
|2017→2019|Conservative|364|355|345-366 Y|345-367 Y|345-365 Y|345-365 Y|332-378 Y|334-376 Y|333-376 Y|334-375 Y|
|2017→2019|Labour|202|203|197-217 Y|196-218 Y|197-216 Y|196-217 Y|187-229 Y|187-228 Y|187-227 Y|187-226 Y|
|2017→2019|Scottish National Party|48|51|43-51 Y|43-51 Y|44-51 Y|44-51 Y|42-52 Y|42-52 Y|42-53 Y|43-53 Y|
|2017→2019|Liberal Democrats|11|17|6-25 Y|3-27 Y|6-26 Y|4-28 Y|5-25 Y|3-27 Y|6-26 Y|4-28 Y|
|2017→2019|Democratic Unionist Party|8|9|6-10 Y|6-10 Y|6-10 Y|6-10 Y|6-10 Y|6-10 Y|6-10 Y|6-10 Y|
|2019n→2024|Labour|411|333|328-357 MISS|325-360 MISS|324.9-352 MISS|322-356 MISS|328-357 MISS|325-360 MISS|318-358 MISS|317-361 MISS|
|2019n→2024|Conservative|121|223|192-230 MISS|185-234 MISS|194-231 MISS|186-236 MISS|192-230 MISS|185-234 MISS|186-239 MISS|181-242 MISS|
|2019n→2024|Liberal Democrats|72|52|45-60 MISS|44-61 MISS|45-60 MISS|44-61 MISS|45-60 MISS|44-61 MISS|42-63 MISS|41-64 MISS|
|2019n→2024|Scottish National Party|9|17|12-21 MISS|12-21 MISS|12-20 MISS|12-21 MISS|12-21 MISS|12-21 MISS|11-21 MISS|11-21 MISS|
|2019n→2024|Sinn Féin|7|7|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|

##### Candidate V8 cluster+t+predictive lambda: full per-cell detail (four-transition)

|Fold|Party|Actual|Central|Mean|Median|SD|5%|95%|Actual pctile|Covered|Miss by (seats outside interval)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|2010→2015|Conservative|330|316|313.2|314|11.6|294|331.1|0.9345|Y||
|2010→2015|Labour|232|247|245.5|246|10.8|228|263|0.1003|Y||
|2010→2015|Scottish National Party|56|55|49.9|50|4.1|44|55|0.9893|MISS|+1.0|
|2010→2015|Liberal Democrats|8|9|15.9|14|10.9|2|35|0.2291|Y||
|2010→2015|Democratic Unionist Party|8|8|7.4|7|1.0|6|9|0.6955|Y||
|2015→2017|Conservative|317|319|315.2|315|9.9|298|331|0.5585|Y||
|2015→2017|Labour|262|262|267.9|268|10.3|251|285|0.2914|Y||
|2015→2017|Scottish National Party|35|37|32.9|33|3.7|27|39|0.7149|Y||
|2015→2017|Liberal Democrats|12|10|11.6|12|2.7|7|16|0.5671|Y||
|2015→2017|Democratic Unionist Party|10|10|9.7|10|0.8|8|11|0.6320|Y||
|2017→2019|Conservative|364|355|355.1|355|12.5|334|375|0.7611|Y||
|2017→2019|Labour|202|203|206.2|206|12.0|187|226|0.3583|Y||
|2017→2019|Scottish National Party|48|51|47.7|48|3.1|43|53|0.5202|Y||
|2017→2019|Liberal Democrats|11|17|16.3|17|7.5|4|28|0.2432|Y||
|2017→2019|Democratic Unionist Party|8|9|8.2|8|1.2|6|10|0.4487|Y||
|2019n→2024|Labour|411|333|338.1|338|14.0|317|361|1.0000|MISS|+50.0|
|2019n→2024|Conservative|121|223|212.7|214|19.4|181|242|0.0008|MISS|-60.0|
|2019n→2024|Liberal Democrats|72|52|52.4|53|7.1|41|64|0.9972|MISS|+8.0|
|2019n→2024|Scottish National Party|9|17|16.0|16|3.2|11|21|0.0123|MISS|-2.0|
|2019n→2024|Sinn Féin|7|7|7.1|7|0.8|6|8|0.4454|Y||

##### Baseline V1 (no cluster, Gaussian seats, Gaussian lambda): full per-cell detail (four-transition)

|Fold|Party|Actual|Central|Mean|Median|SD|5%|95%|Actual pctile|Covered|Miss by (seats outside interval)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|2010→2015|Conservative|330|316|315.5|315|7.1|304|327|0.9822|MISS|+3.0|
|2010→2015|Labour|232|247|245.8|246|6.4|235|256|0.0190|MISS|-3.0|
|2010→2015|Scottish National Party|56|55|50.2|50|2.5|46|54|0.9963|MISS|+2.0|
|2010→2015|Liberal Democrats|8|9|15.1|15|7.5|4|28|0.1857|Y||
|2010→2015|Democratic Unionist Party|8|8|7.3|7|1.0|6|9|0.7287|Y||
|2015→2017|Conservative|317|319|315.4|315|6.2|305|325|0.5988|Y||
|2015→2017|Labour|262|262|269.5|270|6.7|259|281|0.1313|Y||
|2015→2017|Scottish National Party|35|37|31.6|32|3.3|26|37|0.8451|Y||
|2015→2017|Liberal Democrats|12|10|11.6|12|2.4|8|16|0.5636|Y||
|2015→2017|Democratic Unionist Party|10|10|9.6|10|0.8|8|11|0.6583|Y||
|2017→2019|Conservative|364|355|355.8|356|6.4|345|366|0.8962|Y||
|2017→2019|Labour|202|203|207.1|207|6.2|197|217|0.2090|Y||
|2017→2019|Scottish National Party|48|51|47.3|47|2.4|43|51|0.6103|Y||
|2017→2019|Liberal Democrats|11|17|15.7|16|5.7|6|25|0.2198|Y||
|2017→2019|Democratic Unionist Party|8|9|8.2|8|1.1|6|10|0.4229|Y||
|2019n→2024|Labour|411|333|342.3|342|8.7|328|357|1.0000|MISS|+54.0|
|2019n→2024|Conservative|121|223|211.4|212|11.5|192|230|0.0000|MISS|-71.0|
|2019n→2024|Liberal Democrats|72|52|52.4|52|4.5|45|60|1.0000|MISS|+12.0|
|2019n→2024|Scottish National Party|9|17|16.3|16|2.8|12|21|0.0048|MISS|-3.0|
|2019n→2024|Sinn Féin|7|7|7.1|7|0.8|6|8|0.4483|Y||

##### Fitted parameters and fold diagnostics, all variants (four-transition)

|Variant|Held-out fold|Training|sigma_seat|sigma_cluster|nu (seat df)|sigma_lambda|lambda_df|objective|converged|identified_for_prototype|stable (128 vs 256)|cluster var frac (per training pair)|max lambda meas. frac|fold cov|leader z|runner z|Brier|fav losses/favs|max abs vote-mean bias|vote tol passed|90% resid outside|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|V1|2010→2015|2015→2017, 2017→2019, 2019n→2024|6.887|0.000|Gaussian|0.4188|Gaussian|380.0|True|True|True|0.000/0.000/0.000|0.006|2/5|+2.05|-2.15|0.0928|1/379|0.115|True|0.055|
|V1|2015→2017|2010→2015, 2017→2019, 2019n→2024|7.185|0.000|Gaussian|0.3614|Gaussian|523.7|True|True|True|0.000/0.000/0.000|0.009|5/5|+0.26|-1.12|0.1179|1/382|0.219|False|0.053|
|V1|2017→2019|2010→2015, 2015→2017, 2019n→2024|7.447|0.000|Gaussian|0.4356|Gaussian|293.8|True|True|True|0.000/0.000/0.000|0.005|5/5|+1.28|-0.82|0.0945|0/394|0.229|False|0.045|
|V1|2019n→2024|2010→2015, 2015→2017, 2017→2019|6.439|0.000|Gaussian|0.2954|Gaussian|507.0|True|True|True|0.000/0.000/0.000|0.011|1/5|+7.89|-7.89|0.3044|21/322|0.099|True|0.141|
|V2|2010→2015|2015→2017, 2017→2019, 2019n→2024|6.765|0.000|Gaussian|0.4188|3|338.7|True|True|True|0.000/0.000/0.000|0.006|2/5|+1.89|-1.90|0.0933|1/369|0.174|False|0.053|
|V2|2015→2017|2010→2015, 2017→2019, 2019n→2024|7.055|0.000|Gaussian|0.3614|3|470.4|True|True|True|0.000/0.000/0.000|0.009|5/5|+0.29|-1.05|0.1178|1/378|0.247|False|0.054|
|V2|2017→2019|2010→2015, 2015→2017, 2019n→2024|7.272|0.000|Gaussian|0.4356|3|258.1|True|True|True|0.000/0.000/0.000|0.005|5/5|+1.26|-0.70|0.0938|0/396|0.199|False|0.047|
|V2|2019n→2024|2010→2015, 2015→2017, 2017→2019|6.379|0.000|Gaussian|0.2954|3|466.9|True|True|True|0.000/0.000/0.000|0.011|1/5|+6.00|-5.59|0.3038|19/316|0.124|True|0.143|
|V3|2010→2015|2015→2017, 2017→2019, 2019n→2024|4.332|0.000|3|0.4188|Gaussian|271.8|True|True|True|0.000/0.000/0.000|0.008|2/5|+2.33|-2.17|0.0886|1/385|0.149|True|0.066|
|V3|2015→2017|2010→2015, 2017→2019, 2019n→2024|4.565|0.000|3|0.3614|Gaussian|402.6|True|True|True|0.000/0.000/0.000|0.011|5/5|+0.27|-0.96|0.1166|1/385|0.230|False|0.066|
|V3|2017→2019|2010→2015, 2015→2017, 2019n→2024|4.124|0.000|2.50|0.4356|Gaussian|182.6|True|True|True|0.000/0.000/0.000|0.008|5/5|+1.43|-0.71|0.0907|0/402|0.272|False|0.062|
|V3|2019n→2024|2010→2015, 2015→2017, 2017→2019|3.463|0.000|2.50|0.2954|Gaussian|392.9|True|True|True|0.000/0.000/0.000|0.016|1/5|+8.68|-8.05|0.3156|21/323|0.165|False|0.184|
|V4|2010→2015|2015→2017, 2017→2019, 2019n→2024|4.255|0.000|3|0.4188|3|236.9|True|True|True|0.000/0.000/0.000|0.007|2/5|+2.12|-1.93|0.0894|1/377|0.189|False|0.062|
|V4|2015→2017|2010→2015, 2017→2019, 2019n→2024|4.483|0.000|3|0.3614|3|356.9|True|False|True|0.000/0.000/0.000|0.011|5/5|+0.28|-0.89|0.1165|1/386|0.256|False|0.066|
|V4|2017→2019|2010→2015, 2015→2017, 2019n→2024|4.026|0.000|2.50|0.4356|3|154.5|True|True|True|0.000/0.000/0.000|0.008|5/5|+1.40|-0.61|0.0902|0/407|0.241|False|0.063|
|V4|2019n→2024|2010→2015, 2015→2017, 2017→2019|3.431|0.000|2.50|0.2954|3|356.6|True|True|True|0.000/0.000/0.000|0.016|1/5|+6.54|-5.68|0.3143|19/315|0.190|False|0.184|
|V5|2010→2015|2015→2017, 2017→2019, 2019n→2024|6.679|1.506|Gaussian|0.4188|Gaussian|324.3|True|True|True|0.048/0.048/0.048|0.017|4/5|+1.29|-1.31|0.0928|1/380|0.115|True|0.056|
|V5|2015→2017|2010→2015, 2017→2019, 2019n→2024|6.963|1.478|Gaussian|0.3614|Gaussian|449.9|True|True|True|0.046/0.043/0.043|0.018|5/5|+0.16|-0.71|0.1177|1/383|0.212|False|0.054|
|V5|2017→2019|2010→2015, 2015→2017, 2019n→2024|6.992|2.429|Gaussian|0.4356|Gaussian|232.8|True|True|True|0.115/0.107/0.107|0.034|5/5|+0.60|-0.40|0.0943|0/394|0.221|False|0.046|
|V5|2019n→2024|2010→2015, 2015→2017, 2017→2019|6.439|0.000|Gaussian|0.2954|Gaussian|507.0|True|True|True|0.000/0.000/0.000|0.011|1/5|+7.89|-7.89|0.3044|21/322|0.099|True|0.141|
|V6|2010→2015|2015→2017, 2017→2019, 2019n→2024|6.569|1.439|Gaussian|0.4188|3|292.8|True|True|True|0.046/0.046/0.046|0.016|4/5|+1.31|-1.26|0.0933|1/370|0.174|False|0.054|
|V6|2015→2017|2010→2015, 2017→2019, 2019n→2024|7.055|0.000|Gaussian|0.3614|3|470.4|True|True|False|0.000/0.000/0.000|0.009|5/5|+0.29|-1.05|0.1178|1/378|0.247|False|0.054|
|V6|2017→2019|2010→2015, 2015→2017, 2019n→2024|6.871|2.265|Gaussian|0.4356|3|210.6|True|True|True|0.105/0.098/0.097|0.030|5/5|+0.63|-0.39|0.0937|0/398|0.192|False|0.049|
|V6|2019n→2024|2010→2015, 2015→2017, 2017→2019|6.379|0.000|Gaussian|0.2954|3|466.9|True|True|True|0.000/0.000/0.000|0.011|1/5|+6.00|-5.59|0.3038|19/316|0.124|True|0.143|
|V7|2010→2015|2015→2017, 2017→2019, 2019n→2024|4.205|1.446|3|0.4188|Gaussian|221.4|True|True|True|0.038/0.038/0.038|0.017|4/5|+1.45|-1.30|0.0887|1/386|0.149|True|0.066|
|V7|2015→2017|2010→2015, 2017→2019, 2019n→2024|4.428|1.411|3|0.3614|Gaussian|337.5|True|False|False|0.035/0.033/0.033|0.019|5/5|+0.16|-0.63|0.1166|1/388|0.226|False|0.067|
|V7|2017→2019|2010→2015, 2015→2017, 2019n→2024|3.894|2.321|2.50|0.4356|Gaussian|125.5|True|True|True|0.071/0.066/0.066|0.035|5/5|+0.69|-0.37|0.0912|0/405|0.260|False|0.060|
|V7|2019n→2024|2010→2015, 2015→2017, 2017→2019|2.959|1.376|2.25|0.2954|Gaussian|282.4|True|False|True|0.025/0.023/0.023|0.038|1/5|+6.00|-5.78|0.3180|21/330|0.160|False|0.199|
|V8|2010→2015|2015→2017, 2017→2019, 2019n→2024|4.134|1.388|3|0.4188|3|195.8|True|False|True|0.036/0.036/0.036|0.016|4/5|+1.45|-1.25|0.0895|1/378|0.188|False|0.063|
|V8|2015→2017|2010→2015, 2017→2019, 2019n→2024|3.755|1.359|2.50|0.3614|3|299.6|True|True|True|0.027/0.025/0.025|0.020|5/5|+0.18|-0.58|0.1163|1/393|0.243|False|0.077|
|V8|2017→2019|2010→2015, 2015→2017, 2019n→2024|3.814|2.201|2.50|0.4356|3|110.2|True|True|True|0.067/0.062/0.062|0.032|5/5|+0.71|-0.35|0.0907|0/408|0.230|False|0.062|
|V8|2019n→2024|2010→2015, 2015→2017, 2017→2019|2.933|1.352|2.25|0.2954|3|253.6|True|False|False|0.025/0.023/0.023|0.037|1/5|+5.19|-4.74|0.3167|19/319|0.185|False|0.199|

##### Synthetic recovery (four-transition)

Synthetic recovery passed: True; kernel parity passed: True (checks: {'all_zero_fallback': True, 'gaussian_disabled_components_bit_identical': True, 'mixture_seed_chunk_invariance': True, 'zero_scale_deterministic': True}).

|Scenario|Known parameters|Training pairs|Seats/pair|Fit draws|Fitted sigma_seat|Fitted sigma_cluster|Fitted nu|Known-point objective|Optimizer regret|Scales recovered|Passed|Reasons|
|-|-|-|-|-|-|-|-|-|-|-|-|-|
|gaussian_zero_cluster|{"lambda_df": null, "nu": null, "sigma_cluster": 0.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|3|384|128|1.507|0.029|None|2.206|-0.076|True|True||
|gaussian_zero_cluster|{"lambda_df": null, "nu": null, "sigma_cluster": 0.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|3|384|256|1.505|0.039|None|2.206|-0.076|True|True||
|student_cluster_predictive_lambda|{"lambda_df": 3, "nu": 4.0, "sigma_cluster": 1.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|3|384|128|1.553|1.004|4.0|17.532|-7.388|True|True||
|student_cluster_predictive_lambda|{"lambda_df": 3, "nu": 4.0, "sigma_cluster": 1.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|3|384|256|1.555|1.010|4.0|17.532|-7.388|True|True||

#### Six-transition report (`uncertainty_conversion_historical_report.json`, schema `westminster-conversion-historical-v1`, decision `stop_before_engine`, candidate `cluster-student-predictive_lambda`, 6000 evaluation draws/fold)

##### Gate checks by variant (six-transition; gate judged on the four database folds only)

|Variant|cluster|student-t seats|predictive lambda|Coverage (gated)|Report-only coverage|coverage|declared_training_precision|evaluation_precision|fit_identification|fit_stability|lambda_attribution|standardized_rms|vote_mean_bias|std RMS leader (ref 5-95%)|std RMS runner-up (ref 5-95%)|Gate|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|V1 base|False|False|False|13/20|6/10|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|4.55 (0.42-1.54)|4.66 (0.42-1.53)|FAIL|
|V2 +predλ|False|False|True|13/20|6/10|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|4.11 (0.42-1.55)|4.04 (0.41-1.55)|FAIL|
|V3 +t|False|True|False|13/20|6/10|FAIL|pass|pass|pass|FAIL|pass|FAIL|FAIL|4.88 (0.42-1.53)|4.73 (0.42-1.53)|FAIL|
|V4 +t+predλ|False|True|True|13/20|6/10|FAIL|pass|pass|pass|FAIL|pass|FAIL|FAIL|4.39 (0.41-1.56)|4.07 (0.41-1.57)|FAIL|
|V5 +cluster|True|False|False|15/20|8/10|FAIL|pass|pass|pass|pass|pass|FAIL|pass|3.32 (0.43-1.54)|3.48 (0.41-1.53)|FAIL|
|V6 +cluster+predλ|True|False|True|15/20|8/10|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|3.14 (0.42-1.54)|3.20 (0.41-1.55)|FAIL|
|V7 +cluster+t|True|True|False|14/20|7/10|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|3.52 (0.43-1.53)|3.51 (0.41-1.54)|FAIL|
|V8 candidate (cluster+t+predλ)|True|True|True|14/20|7/10|FAIL|pass|pass|pass|pass|pass|FAIL|FAIL|3.32 (0.43-1.54)|3.22 (0.41-1.54)|FAIL|

##### All 20 gate cells per variant (six-transition, gated folds; each trained on 3 database + 2 historical transitions)

|Fold|Party|Actual|Central|V1|V2|V3|V4|V5|V6|V7|V8|
|-|-|-|-|-|-|-|-|-|-|-|-|
|2010→2015|Conservative|330|316|304-326 MISS|304-326 MISS|304-325 MISS|303-325 MISS|300-330 Y|299-330 Y|299-329 MISS|298-329 MISS|
|2010→2015|Labour|232|247|236-256 MISS|236-256 MISS|236-256 MISS|236-256 MISS|232-261 Y|232-261 Y|232-261 Y|231-261 Y|
|2010→2015|Scottish National Party|56|55|47-54 MISS|47-54 MISS|48-55 MISS|47-55 MISS|47-55 MISS|47-55 MISS|47-55 MISS|47-55 MISS|
|2010→2015|Liberal Democrats|8|9|4-25 Y|3-28 Y|4-25 Y|3-28 Y|4-26 Y|3-28 Y|4-26 Y|3-28 Y|
|2010→2015|Democratic Unionist Party|8|8|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|
|2015→2017|Conservative|317|319|306-326 Y|307-325 Y|307-326 Y|307-326 Y|301-330 Y|301-330 Y|302-330 Y|302-330 Y|
|2015→2017|Labour|262|262|258-279 Y|258-279 Y|257-277 Y|257-278 Y|254-283 Y|254-284 Y|253-282 Y|253-282 Y|
|2015→2017|Scottish National Party|35|37|27-38 Y|27-38 Y|28-38 Y|28-38 Y|27-38 Y|27-38 Y|28-39 Y|28-39 Y|
|2015→2017|Liberal Democrats|12|10|7-15 Y|8-15 Y|8-15 Y|8-15 Y|7-15 Y|7-15 Y|7-15 Y|7-15 Y|
|2015→2017|Democratic Unionist Party|10|10|9-11 Y|9-11 Y|9-11 Y|9-11 Y|9-11 Y|9-11 Y|9-11 Y|9-11 Y|
|2017→2019|Conservative|364|355|346.9-366 Y|346-366 Y|346-365.1 Y|346-366 Y|343-369 Y|343-369 Y|343-368 Y|343-368 Y|
|2017→2019|Labour|202|203|197-215 Y|197-215 Y|196-215 Y|196-215 Y|194-218 Y|194-218 Y|194-218 Y|194-218 Y|
|2017→2019|Scottish National Party|48|51|45-52 Y|45-52 Y|45-52 Y|45-52 Y|44-52 Y|44-52 Y|44-52 Y|44-52 Y|
|2017→2019|Liberal Democrats|11|17|7-23 Y|5-24 Y|7-24 Y|6-25 Y|7-23 Y|5-25 Y|7-24 Y|5-25 Y|
|2017→2019|Democratic Unionist Party|8|9|7-10 Y|7-10 Y|7-10 Y|6-10 Y|7-10 Y|7-10 Y|7-10 Y|7-10 Y|
|2019n→2024|Labour|411|333|329-355 MISS|328-356 MISS|327-352 MISS|326-353 MISS|324-360 MISS|323-361 MISS|322-357 MISS|322-358 MISS|
|2019n→2024|Conservative|121|223|195-229 MISS|193-232 MISS|196-229 MISS|194-232 MISS|190-235 MISS|188-237 MISS|191-235 MISS|188-237 MISS|
|2019n→2024|Liberal Democrats|72|52|45-59 MISS|45-60 MISS|46-59 MISS|45-60 MISS|43-61 MISS|42-62 MISS|43-62 MISS|43-62 MISS|
|2019n→2024|Scottish National Party|9|17|12-20 MISS|12-21 MISS|12-20 MISS|12-20 MISS|11-21 MISS|11-21 MISS|11-20 MISS|11-21 MISS|
|2019n→2024|Sinn Féin|7|7|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|6-8 Y|

##### Report-only cells per variant (six-transition; 1997→2001 and 2005n→2010 held out; not in the gate)

|Fold|Party|Actual|Central|V1|V2|V3|V4|V5|V6|V7|V8|
|-|-|-|-|-|-|-|-|-|-|-|-|
|1997→2001|Labour|411|402|382-401 MISS|382-401 MISS|383-401 MISS|383-401 MISS|376-407 MISS|376-407 MISS|376-407 MISS|376-407 MISS|
|1997→2001|Conservative|166|181|176-198 MISS|176-198 MISS|176-197 MISS|176-197 MISS|167-206 MISS|168-206 MISS|168-205 MISS|168-205 MISS|
|1997→2001|Liberal Democrats|52|44|42-55 Y|42-55 Y|43-55 Y|42-55 Y|40-58 Y|40-58 Y|40-58 Y|40-58 Y|
|1997→2001|Ulster Unionist Party|6|7|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|6-9 Y|
|1997→2001|Scottish National Party|5|6|5-8 Y|5-8 Y|5-8 Y|5-8 Y|4-8 Y|4-8 Y|5-8 Y|5-8 Y|
|2005n→2010|Conservative|306|293|278-303 MISS|277-303 MISS|278-302 MISS|277-302 MISS|272-308 Y|272-309 Y|272-308 Y|271-308 Y|
|2005n→2010|Labour|257|262|249-273 Y|248-275 Y|248-272 Y|247-273 Y|244-278 Y|243-279 Y|243-277 Y|243-279 Y|
|2005n→2010|Liberal Democrats|57|62|59-74 MISS|59-74 MISS|60-75 MISS|60-75 MISS|57-77 Y|57-77 Y|58-78 MISS|58-78 MISS|
|2005n→2010|Democratic Unionist Party|8|9|6-9 Y|6-9 Y|7-9 Y|7-9 Y|6-9 Y|6-9 Y|7-9 Y|7-9 Y|
|2005n→2010|Scottish National Party|6|6|3-7 Y|3-7 Y|4-7 Y|4-7 Y|3-7 Y|3-7 Y|3-7 Y|3-7 Y|

##### Candidate V8: full per-cell detail, gated folds (six-transition)

|Fold|Party|Actual|Central|Mean|Median|SD|5%|95%|Actual pctile|Covered|Miss by (seats outside interval)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|2010→2015|Conservative|330|316|313.9|314|9.5|298|329|0.9586|MISS|+1.0|
|2010→2015|Labour|232|247|246.0|246|8.9|231|261|0.0576|Y||
|2010→2015|Scottish National Party|56|55|51.1|51|2.6|47|55|0.9851|MISS|+1.0|
|2010→2015|Liberal Democrats|8|9|14.5|14|7.7|3|28|0.2087|Y||
|2010→2015|Democratic Unionist Party|8|8|7.5|8|0.9|6|9|0.6893|Y||
|2015→2017|Conservative|317|319|316.3|317|8.5|302|330|0.5166|Y||
|2015→2017|Labour|262|262|267.2|267|8.9|253|282|0.2841|Y||
|2015→2017|Scottish National Party|35|37|33.2|33|3.4|28|39|0.7004|Y||
|2015→2017|Liberal Democrats|12|10|11.3|11|2.5|7|15|0.6254|Y||
|2015→2017|Democratic Unionist Party|10|10|9.7|10|0.7|9|11|0.6098|Y||
|2017→2019|Conservative|364|355|355.9|356|7.8|343|368|0.8533|Y||
|2017→2019|Labour|202|203|205.6|206|7.4|194|218|0.3127|Y||
|2017→2019|Scottish National Party|48|51|48.4|48|2.3|44|52|0.4322|Y||
|2017→2019|Liberal Democrats|11|17|15.8|16|5.9|5|25|0.2068|Y||
|2017→2019|Democratic Unionist Party|8|9|8.2|8|1.1|7|10|0.4293|Y||
|2019n→2024|Labour|411|333|339.5|339|11.3|322|358|1.0000|MISS|+53.0|
|2019n→2024|Conservative|121|223|213.4|214|14.9|188|237|0.0000|MISS|-67.0|
|2019n→2024|Liberal Democrats|72|52|52.3|52|5.9|43|62|0.9996|MISS|+10.0|
|2019n→2024|Scottish National Party|9|17|15.9|16|2.9|11|21|0.0086|MISS|-2.0|
|2019n→2024|Sinn Féin|7|7|7.1|7|0.8|6|8|0.4366|Y||

##### Candidate V8: full per-cell detail, report-only folds (six-transition)

|Fold|Party|Actual|Central|Mean|Median|SD|5%|95%|Actual pctile|Covered|Miss by (seats outside interval)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|1997→2001|Labour|411|402|392.1|393|9.4|376|407|0.9806|MISS|+4.0|
|1997→2001|Conservative|166|181|186.0|186|11.2|168|205|0.0302|MISS|-2.0|
|1997→2001|Liberal Democrats|52|44|48.9|49|5.3|40|58|0.7228|Y||
|1997→2001|Ulster Unionist Party|6|7|7.4|7|1.2|6|9|0.1309|Y||
|1997→2001|Scottish National Party|5|6|6.3|6|1.1|5|8|0.1238|Y||
|2005n→2010|Conservative|306|293|289.8|290|11.2|271|308|0.9284|Y||
|2005n→2010|Labour|257|262|260.3|260|11.0|243|279|0.3813|Y||
|2005n→2010|Liberal Democrats|57|62|67.7|68|6.0|58|78|0.0364|MISS|-1.0|
|2005n→2010|Democratic Unionist Party|8|9|8.2|8|0.9|7|9|0.4180|Y||
|2005n→2010|Scottish National Party|6|6|5.4|5|1.2|3|7|0.6792|Y||

##### V5 cluster only (best six-transition coverage, 15/20): full per-cell detail, gated folds

|Fold|Party|Actual|Central|Mean|Median|SD|5%|95%|Actual pctile|Covered|Miss by (seats outside interval)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|2010→2015|Conservative|330|316|315.3|316|9.4|300|330|0.9472|Y||
|2010→2015|Labour|232|247|246.3|246|8.8|232|261|0.0516|Y||
|2010→2015|Scottish National Party|56|55|51.1|51|2.4|47|55|0.9882|MISS|+1.0|
|2010→2015|Liberal Democrats|8|9|14.2|14|6.5|4|26|0.1789|Y||
|2010→2015|Democratic Unionist Party|8|8|7.4|7|0.9|6|9|0.7061|Y||
|2015→2017|Conservative|317|319|316.2|317|8.8|301|330|0.5217|Y||
|2015→2017|Labour|262|262|268.4|268|8.9|254|283|0.2357|Y||
|2015→2017|Scottish National Party|35|37|32.4|32|3.5|27|38|0.7635|Y||
|2015→2017|Liberal Democrats|12|10|11.2|11|2.5|7|15|0.6274|Y||
|2015→2017|Democratic Unionist Party|10|10|9.7|10|0.6|9|11|0.6159|Y||
|2017→2019|Conservative|364|355|356.2|356|7.9|343|369|0.8371|Y||
|2017→2019|Labour|202|203|206.0|206|7.4|194|218|0.2968|Y||
|2017→2019|Scottish National Party|48|51|48.3|48|2.4|44|52|0.4520|Y||
|2017→2019|Liberal Democrats|11|17|15.4|16|5.1|7|23|0.2031|Y||
|2017→2019|Democratic Unionist Party|8|9|8.3|8|1.1|7|10|0.4098|Y||
|2019n→2024|Labour|411|333|341.9|342|10.8|324|360|1.0000|MISS|+51.0|
|2019n→2024|Conservative|121|223|213.2|213|13.7|190|235|0.0000|MISS|-69.0|
|2019n→2024|Liberal Democrats|72|52|52.2|52|5.7|43|61|0.9992|MISS|+11.0|
|2019n→2024|Scottish National Party|9|17|15.9|16|2.9|11|21|0.0075|MISS|-2.0|
|2019n→2024|Sinn Féin|7|7|7.1|7|0.8|6|8|0.4345|Y||

##### Fitted parameters and fold diagnostics, all variants, gated folds (six-transition)

|Variant|Held-out fold|Training|sigma_seat|sigma_cluster|nu (seat df)|sigma_lambda|lambda_df|objective|converged|identified_for_prototype|stable (128 vs 256)|cluster var frac (per training pair)|max lambda meas. frac|fold cov|leader z|runner z|Brier|fav losses/favs|max abs vote-mean bias|vote tol passed|90% resid outside|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|V1|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.251|0.000|Gaussian|0.3380|Gaussian|573.5|True|True|True|0.000/0.000/0.000/0.000/0.000|0.035|2/5|+2.18|-2.33|0.0894|1/403|0.082|True|0.069|
|V1|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.280|0.000|Gaussian|0.2956|Gaussian|725.6|True|True|True|0.000/0.000/0.000/0.000/0.000|0.047|5/5|+0.14|-1.03|0.1164|1/419|0.153|False|0.073|
|V1|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|6.361|0.000|Gaussian|0.3505|Gaussian|538.9|True|True|True|0.000/0.000/0.000/0.000/0.000|0.034|5/5|+1.32|-0.72|0.0916|0/429|0.145|True|0.066|
|V1|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|5.886|0.000|Gaussian|0.2477|Gaussian|715.2|True|True|True|0.000/0.000/0.000/0.000/0.000|0.058|1/5|+8.73|-8.93|0.3091|24/338|0.075|True|0.169|
|V2|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.229|0.000|Gaussian|0.3380|5|563.0|True|True|True|0.000/0.000/0.000/0.000/0.000|0.035|2/5|+2.14|-2.28|0.0896|1/400|0.104|True|0.068|
|V2|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.257|0.000|Gaussian|0.2956|5|710.9|True|True|True|0.000/0.000/0.000/0.000/0.000|0.046|5/5|+0.15|-1.00|0.1165|1/418|0.160|False|0.073|
|V2|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|6.334|0.000|Gaussian|0.3505|5|526.4|True|True|True|0.000/0.000/0.000/0.000/0.000|0.034|5/5|+1.30|-0.68|0.0914|0/431|0.137|True|0.066|
|V2|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|5.871|0.000|Gaussian|0.2477|5|701.1|True|True|True|0.000/0.000/0.000/0.000/0.000|0.058|1/5|+7.83|-7.65|0.3090|23/336|0.075|True|0.169|
|V3|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.910|0.000|3|0.3380|Gaussian|476.6|True|True|True|0.000/0.000/0.000/0.000/0.000|0.042|2/5|+2.45|-2.36|0.0861|1/408|0.115|True|0.089|
|V3|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.940|0.000|3|0.2956|Gaussian|626.0|True|True|True|0.000/0.000/0.000/0.000/0.000|0.055|5/5|+0.10|-0.84|0.1164|1/424|0.166|False|0.094|
|V3|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|3.989|0.000|3|0.3505|Gaussian|450.9|True|True|True|0.000/0.000/0.000/0.000/0.000|0.040|5/5|+1.38|-0.65|0.0903|0/441|0.178|False|0.085|
|V3|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|3.676|0.000|3|0.2477|Gaussian|616.8|True|True|False|0.000/0.000/0.000/0.000/0.000|0.068|1/5|+9.35|-9.11|0.3169|24/340|0.120|True|0.197|
|V4|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.896|0.000|3|0.3380|5|467.1|True|True|True|0.000/0.000/0.000/0.000/0.000|0.041|2/5|+2.38|-2.30|0.0863|1/404|0.117|True|0.085|
|V4|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.926|0.000|3|0.2956|5|612.5|True|True|True|0.000/0.000/0.000/0.000/0.000|0.055|5/5|+0.11|-0.81|0.1163|1/424|0.171|False|0.094|
|V4|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|3.974|0.000|3|0.3505|5|439.6|True|True|True|0.000/0.000/0.000/0.000/0.000|0.040|5/5|+1.36|-0.62|0.0900|0/440|0.169|False|0.084|
|V4|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|3.667|0.000|3|0.2477|5|603.1|True|True|False|0.000/0.000/0.000/0.000/0.000|0.068|1/5|+8.33|-7.75|0.3166|24/339|0.126|True|0.196|
|V5|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.090|1.090|Gaussian|0.3380|Gaussian|488.7|True|True|True|0.031/0.031/0.031/0.031/0.031|0.043|4/5|+1.56|-1.62|0.0892|1/407|0.082|True|0.073|
|V5|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.099|1.110|Gaussian|0.2956|Gaussian|623.2|True|True|True|0.034/0.032/0.032/0.032/0.032|0.057|5/5|+0.10|-0.71|0.1163|1/419|0.146|True|0.077|
|V5|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|6.221|1.045|Gaussian|0.3505|Gaussian|486.2|True|True|True|0.029/0.027/0.027/0.027/0.027|0.039|5/5|+0.99|-0.54|0.0914|0/434|0.139|True|0.068|
|V5|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|5.664|1.128|Gaussian|0.2477|Gaussian|559.8|True|True|True|0.041/0.038/0.038/0.038/0.038|0.078|1/5|+6.39|-6.71|0.3102|25/342|0.070|True|0.173|
|V6|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.067|1.081|Gaussian|0.3380|5|481.0|True|True|True|0.031/0.031/0.031/0.031/0.031|0.042|4/5|+1.56|-1.60|0.0894|1/405|0.104|True|0.071|
|V6|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|6.074|1.102|Gaussian|0.2956|5|611.0|True|True|True|0.034/0.032/0.032/0.032/0.032|0.057|5/5|+0.10|-0.70|0.1163|1/419|0.152|False|0.077|
|V6|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|6.194|1.040|Gaussian|0.3505|5|475.2|True|True|True|0.029/0.027/0.027/0.027/0.027|0.039|5/5|+0.99|-0.52|0.0913|0/433|0.131|True|0.068|
|V6|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|5.653|1.122|Gaussian|0.2477|5|548.7|True|True|True|0.041/0.038/0.038/0.038/0.038|0.077|1/5|+6.00|-6.14|0.3099|25/339|0.069|True|0.173|
|V7|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.807|1.076|3|0.3380|Gaussian|395.6|True|True|True|0.026/0.026/0.026/0.026/0.026|0.046|3/5|+1.70|-1.60|0.0860|1/413|0.114|True|0.091|
|V7|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.823|1.094|3|0.2956|Gaussian|528.9|True|True|True|0.029/0.026/0.026/0.027/0.026|0.061|5/5|+0.07|-0.59|0.1164|1/428|0.162|False|0.096|
|V7|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|3.897|1.037|3|0.3505|Gaussian|401.4|True|True|True|0.025/0.023/0.023/0.023/0.023|0.043|5/5|+1.05|-0.50|0.0902|0/445|0.171|False|0.085|
|V7|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|3.537|1.117|3|0.2477|Gaussian|464.7|True|True|True|0.034/0.032/0.032/0.032/0.032|0.082|1/5|+6.75|-6.80|0.3172|25/344|0.110|True|0.200|
|V8|2010→2015|2015→2017, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.795|1.067|3|0.3380|5|389.0|True|True|True|0.026/0.026/0.025/0.026/0.025|0.045|3/5|+1.70|-1.58|0.0862|1/409|0.116|True|0.087|
|V8|2015→2017|2010→2015, 2017→2019, 2019n→2024, 1997→2001, 2005n→2010|3.808|1.085|3|0.2956|5|518.0|True|True|True|0.028/0.026/0.026/0.026/0.026|0.060|5/5|+0.08|-0.59|0.1164|1/427|0.164|False|0.096|
|V8|2017→2019|2010→2015, 2015→2017, 2019n→2024, 1997→2001, 2005n→2010|3.884|1.030|3|0.3505|5|391.5|True|True|True|0.025/0.023/0.023/0.023/0.023|0.043|5/5|+1.04|-0.48|0.0899|0/444|0.162|False|0.085|
|V8|2019n→2024|2010→2015, 2015→2017, 2017→2019, 1997→2001, 2005n→2010|3.529|1.110|3|0.2477|5|454.1|True|True|True|0.034/0.032/0.032/0.032/0.032|0.082|1/5|+6.34|-6.20|0.3167|25/342|0.116|True|0.200|

##### Fitted parameters and fold diagnostics, all variants, report-only folds (six-transition)

|Variant|Held-out fold|Training|sigma_seat|sigma_cluster|nu (seat df)|sigma_lambda|lambda_df|objective|converged|identified_for_prototype|stable (128 vs 256)|cluster var frac (per training pair)|max lambda meas. frac|fold cov|leader z|runner z|Brier|fav losses/favs|max abs vote-mean bias|vote tol passed|90% resid outside|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|V1|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|6.574|0.000|Gaussian|0.3526|Gaussian|500.4|True|True|True|0.000/0.000/0.000/0.000/0.000|0.022|3/5|+3.37|-3.19|0.0989|4/382|0.199|False|0.039|
|V1|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|6.547|0.000|Gaussian|0.3433|Gaussian|541.9|True|True|True|0.000/0.000/0.000/0.000/0.000|0.038|3/5|+2.07|-0.52|0.1486|7/323|0.140|True|0.041|
|V2|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|6.541|0.000|Gaussian|0.3526|5|488.8|True|True|True|0.000/0.000/0.000/0.000/0.000|0.022|3/5|+3.37|-3.19|0.0988|4/385|0.196|False|0.039|
|V2|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|6.512|0.000|Gaussian|0.3433|5|529.4|True|True|True|0.000/0.000/0.000/0.000/0.000|0.037|3/5|+1.97|-0.49|0.1486|7/325|0.139|True|0.041|
|V3|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|4.129|0.000|3|0.3526|Gaussian|401.2|True|True|True|0.000/0.000/0.000/0.000/0.000|0.026|3/5|+3.40|-3.19|0.0932|4/389|0.209|False|0.045|
|V3|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|4.121|0.000|3|0.3433|Gaussian|440.0|True|True|True|0.000/0.000/0.000/0.000/0.000|0.045|3/5|+2.24|-0.43|0.1442|7/329|0.166|False|0.051|
|V4|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|4.107|0.000|3|0.3526|5|390.8|True|True|True|0.000/0.000/0.000/0.000/0.000|0.026|3/5|+3.41|-3.18|0.0931|4/390|0.206|False|0.047|
|V4|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|4.104|0.000|3|0.3433|5|428.6|True|True|True|0.000/0.000/0.000/0.000/0.000|0.044|3/5|+2.11|-0.40|0.1443|7/329|0.166|False|0.051|
|V5|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|6.376|1.360|Gaussian|0.3526|Gaussian|424.4|True|True|True|0.047/0.043/0.043/0.043/0.043|0.053|3/5|+1.98|-1.78|0.0986|4/385|0.203|False|0.040|
|V5|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|6.394|1.086|Gaussian|0.3433|Gaussian|483.0|True|True|True|0.030/0.028/0.028/0.028/0.028|0.041|5/5|+1.40|-0.38|0.1484|7/328|0.133|True|0.042|
|V6|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|6.346|1.343|Gaussian|0.3526|5|416.2|True|True|True|0.046/0.043/0.043/0.043/0.042|0.052|3/5|+1.99|-1.79|0.0985|4/385|0.201|False|0.041|
|V6|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|6.371|1.073|Gaussian|0.3433|5|472.1|True|True|True|0.030/0.027/0.027/0.027/0.028|0.041|5/5|+1.38|-0.38|0.1484|7/329|0.133|True|0.043|
|V7|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|4.002|1.325|3|0.3526|Gaussian|330.6|True|True|True|0.038/0.035/0.035/0.035/0.035|0.055|3/5|+1.99|-1.78|0.0933|4/391|0.213|False|0.047|
|V7|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|4.026|1.066|3|0.3433|Gaussian|384.3|True|True|True|0.025/0.023/0.023/0.023/0.023|0.048|4/5|+1.47|-0.31|0.1442|7/331|0.159|False|0.052|
|V8|1997→2001|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 2005n→2010|3.984|1.311|3|0.3526|5|323.8|True|True|True|0.037/0.035/0.035/0.035/0.035|0.054|3/5|+2.00|-1.79|0.0932|4/392|0.210|False|0.047|
|V8|2005n→2010|2010→2015, 2015→2017, 2017→2019, 2019n→2024, 1997→2001|4.010|1.058|3|0.3433|5|374.6|True|True|True|0.024/0.023/0.023/0.023/0.023|0.048|4/5|+1.44|-0.30|0.1442|7/333|0.159|False|0.053|

##### Synthetic recovery (six-transition)

Synthetic recovery passed: True; kernel parity passed: True (checks: {'all_zero_fallback': True, 'gaussian_disabled_components_bit_identical': True, 'mixture_seed_chunk_invariance': True, 'zero_scale_deterministic': True}).

|Scenario|Known parameters|Training pairs|Seats/pair|Fit draws|Fitted sigma_seat|Fitted sigma_cluster|Fitted nu|Known-point objective|Optimizer regret|Scales recovered|Passed|Reasons|
|-|-|-|-|-|-|-|-|-|-|-|-|-|
|gaussian_zero_cluster|{"lambda_df": null, "nu": null, "sigma_cluster": 0.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|5|384|128|1.527|0.055|None|18.587|-1.054|True|True||
|gaussian_zero_cluster|{"lambda_df": null, "nu": null, "sigma_cluster": 0.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|5|384|256|1.525|0.054|None|18.587|-1.054|True|True||
|student_cluster_predictive_lambda|{"lambda_df": 3, "nu": 4.0, "sigma_cluster": 1.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|5|384|128|1.562|1.008|4.0|36.244|-8.232|True|True||
|student_cluster_predictive_lambda|{"lambda_df": 3, "nu": 4.0, "sigma_cluster": 1.0, "sigma_lambda": 0.3, "sigma_seat": 1.5}|5|384|256|1.564|1.014|4.0|36.244|-8.232|True|True||

### The experiment's own conclusion

- Both reports: `"decision": "stop_before_engine"`
  (`44dd8336:data/models/westminster/uncertainty_conversion_prototype_report.json:165`,
  `uncertainty_conversion_historical_report.json:182`).
- Commit `ab3fc62e`: "Record the complete failed experiment: the combined candidate covers 15/20
  outcomes against the unchanged 17/20 gate and fails additional calibration guards. Piece 2a remains
  unresolved; no production integration or activation is included."
- Method doc `:223-228`: "No numerical coverage result overrides failed recovery, unstable fits,
  unresolved variance allocation, excessive drift or disagreement with the actual projection. ... If
  the joint candidate fails, leave conversion uncertainty unresolved and stop before engine/archive
  changes. Do not lower acceptance or postpone this failure to final recalibration."
- Limitations stated in the reports (`prototype_report.json:196-202`, `historical_report.json:218-226`):
  retrospective diagnostics on elections that already informed the design; actual regional swings are
  central inputs and simulated aggregates are not constrained to match them; minimum-distance fitting
  is not maximum likelihood and stability does not establish identification; the λ RMS treats fitted
  λ as latent draws; nothing is written to the model, config, archive, release flag or database; the
  two historical folds feed no gate; the 2005 unnamed remainder is its own additive column.
- Every fit carries `identification_proven: false` and the note "summary fit and bounded profiles do
  not identify every component" (`westminster_conversion_validation.py:81-89`).

Where to find a cell in the raw JSON (keys are sorted, so each variant block runs `coverage`, `folds`,
`gate`, `name`, `settings`, `standardized_rms`). Four-transition report: `variants` starts at `:5879`;
the candidate's block starts at `:146547`, its 2024 Labour cell is at `:173566`, its `gate` at
`:178307` and its `name` at `:178320`. Six-transition report: `variants` starts at `:7345`; the
candidate's block starts at `:259171`, gated folds at `:259176` (2024 Labour at `:285996`), `gate` at
`:291821`, report-only folds at `:291840` (1997→2001 Labour at `:293774`).

### Supporting pieces

- CLI `44dd8336:data/scripts/validate_westminster_conversion.py`: `--contract four-transition|six-transition`,
  `--output`, `--checkpoint-dir`, `--no-checkpoint`; refuses to overwrite the other contract's report
  or the audit baseline report. Opens the database read-only.
- Checkpoints `44dd8336:data/model_support/westminster_conversion_checkpoint.py`: per-stage atomic
  files under the temp directory's `westminster-conversion-checkpoints/`, keyed by source, config,
  NumPy version, contract and stage inputs. The planner notes record the six-transition run as about
  57 minutes.
- Console page `44dd8336:data/console/templates/uncertainty_conversion_validation.html`: reads the
  saved report only; never runs the experiment.

### Tests (all removed with the experiment)

| File | What it pins |
|-|-|
| `data/tests/test_westminster_conversion_validation.py` (21 tests) | explicit region-to-nation mapping; the eight variants and the ν > 2 contract; Gaussian-off components bit-identical to the production kernel; all-zero fallback; cluster loadings include other parties; analytic covariance and λ measurement variance match direct draws; band membership uses earlier shares and keeps ties; every synthetic election refits its λ; seed and chunk invariance; training fit has df 3 and no held-out input; recovery rejects a fit that misses a better known point; the stationarity probe; cached latent draws bit-identical to uncached; both contracts pinned, with the six-transition one changing only declared fields; five training transitions give λ df 5 |
| `data/tests/test_westminster_conversion_report.py` (18 tests) | failed recovery prevents historical scoring; all variants and folds reported; coverage cannot override an unstable fit; a small diagnostic run cannot clear the gate; CLI is read-only and protects the audit baseline; interrupted runs resume; changed inputs recompute only affected fits; checkpoint corruption rejected; a fold never trains on its own holdout; six-transition trains on five and gates on twenty cells; report-only folds feed no gate or guard; the four-transition report is unchanged by the new contract |
| `data/tests/test_westminster_conversion_historical.py` (8 tests) | a fixture cell equals the database cell on a known seat; fixture design equals database design; Speaker seat excluded but its votes join Others; `unknown_other` keeps its own additive total; unmatched seat or unknown party fails closed; Scottish Greens join Others for a database-2010 successor |
| `data/tests/test_westminster_historical_transitions.py` (62 tests) | fixture loads and its hashes verify; one winner per seat matching the audit; Speakers flagged and excluded; candidate sums reconcile with published valid votes; national totals and shares match the audit; pinned shares and winners (`:849-858`); every tampered or resealed variant of the file is rejected; builder parsers reject malformed rows |

## 4. US uncertainty code

Removed from master by `5a96e52c`. This section was produced by a parallel pass over the US files;
its own caveats about what was read in full and what only in outline are in part I.

All pointers are `44dd8336:<path>:<line>` (line numbers from `git show 44dd8336:<path> | cat -n`).
Saved copies of every `data/models/us/**/*.{md,json}` file are under
`/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/44dd8336-reports/us/`.

### 0. Summary in one screen

- One shared Monte Carlo kernel (`us-source-graph-v1`) serves House, Senate and President. It is a
  **Gaussian, zero-sum, source-graph** model: one national draw, one draw per state, one per race,
  plus a local polling floor and per-poll sampling noise for seats with their own polls. No t-tails,
  no turnout error, no cross-office correlation, no regional (Census-division) factor.
- Only the **House** ever got numerical candidate scales (national margin sigma 2.438, state 1.865,
  race 4.182, local floor 4.182 assumed). **Senate and President have no runtime scale values at
  all**, only "comparison reports" that bracket what a single combined fallback scale would have to be.
- **Nothing was accepted or released.** All three `*-release.json` have `"enabled": false`, all three
  candidates have `"accepted": false`. No US odds were ever stored or published; there are no stored
  US uncertainty summaries (`uncertainty-readiness-2026-10-22.json` `stored_uncertainty` is empty).
- The work was built 22-29 October 2026 (commits e2a8e6fa .. f1e7d0cb), days before the 3 November
  2026 midterms. A preregistered 2026 scoring harness exists but no score was ever produced.
- Four model fixes that are independent of uncertainty rode along and are **also absent from master**:
  the Senate House-anchor fix, the phantom-party fix, per-cycle Senate rosters, and poll evidence
  columns (section G). `git grep` on master finds none of `has_baseline_party_support`,
  `senate_fallback_swings`, `senate_cycles`, `evidence_kind`, `model_context`.

Commit trail (`git log 44dd8336 -- data/model_support/us_*.py ...`):

| Commit | Date | Subject |
|-|-|-|
| e2a8e6fa | 2026-10-22 | feat: retain US poll evidence provenance |
| c0d62535 | 2026-10-23 | fix: restrict US fallback swings to locally eligible parties (phantom party) |
| 15611eed | 2026-10-23 | feat: add US House uncertainty kernel and parity diagnostics |
| 0dcd8bb3 | 2026-10-23 | feat: pin Senate forecast fields and rosters by cycle |
| e770a063 | 2026-10-23 | feat: add reproducible House uncertainty calibration candidates |
| fecbbd0c | 2026-10-23 | feat: persist and replay gated US House simulations |
| a48ecdf6 | 2026-10-24 | feat: add gated House map uncertainty and overall tracker |
| f70496e6 | 2026-10-24 | feat: add gated Senate chamber simulations and replay |
| d71845aa | 2026-10-24 | feat: add gated presidential uncertainty and electoral vote replay |
| aafc7be2 | 2026-10-25 | feat: add reproducible Senate and President calibration comparisons |
| c7c994af | 2026-10-25 | feat: add frozen 2026 US uncertainty validation |
| 087afcfc | 2026-10-26 | fix: anchor Senate swings to matching House baselines |
| 282dd916 | 2026-10-28 | feat: rebuild Senate comparisons with matching House anchors |
| f1e7d0cb | 2026-10-29 | fix: harden uncertainty simulation and Senate replay |

### A. Error components, distributions, correlation, and how draws become outcomes

#### A.1 The shared kernel (all three offices)

Source: `44dd8336:data/model_support/us_simulation.py` (756 lines); prose in
`44dd8336:data/models/us/simulation-kernel.md:1-62`.

Every error **source** has a party-proportion vector `t` and a scale `s`. One draw of a source is
(`us_simulation.py:562-577`):

    z ~ N(0, I_k)                       # k = number of parties, standard normal only
    e = s * ( sqrt(t) * z  -  t * sum(sqrt(t) * z) )

so `Cov(e) = s^2 * (diag(t) - t t^T)` (multinomial-shaped, sums to zero across parties). At a 50/50
two-party shape each party's SD is `s/2` and the D-R margin SD is `s` (`us_simulation.py:3-7`,
`simulation-kernel.md:19-23`). Scales are therefore "margin points at 50/50", not per-party SDs.

The five source kinds (`us_simulation.py:736`, built in `build_us_simulation_inputs`,
`us_simulation.py:259-498`):

| Kind | One source per | Shape `t` | Scale | Loading on a seat's party j | Lines |
|-|-|-|-|-|-|
| `national` | simulation (one shared draw) | turnout-weighted pooled baseline shares of the reference population | `national_scale` | `broad_mask[j]` (1 if party has baseline votes there, else 0); **not** reduced by alpha | 452-458, 471-473 |
| `state` | actual state (not Census division) | pooled baseline shares of that state's reference seats | `state_scale` | `broad_mask[j]`; not reduced by alpha | 459-469, 474 |
| `race` | seat (`race:<seat_id>`) | that seat's baseline shares | `race_scale` | `(1 - alpha)` for a polled seat, 1 for an unpolled seat (and 1 for Others when Others is absent from the seat's polls); masked by `broad_mask` | 383-402 |
| `local_floor` | polled seat (`local:<seat_id>`) | the seat's local poll average | `local_scale` | `alpha` for parties named in the local average | 403-411 |
| `sampling` | admitted individual local poll (`poll:<id>`) | that poll's shares | `100/sqrt(n_eff)` | `alpha * poll_weight / (sum of weights of polls naming party j)` | 412-437 |

- `alpha = W/(W+k)` is the central model's own poll-blend weight (`44dd8336:data/models/us/_common.py:539`),
  frozen per seat (`_common.py:2693-2696`).
- `n_eff = min(n_eff_cap, N * decided_fraction * population_fraction / design_effect)`
  (`us_simulation.py:209-227`); `decided_fraction = min(1, sum of named shares / 100)`.
- Generic-ballot **aggregates** (House national snapshots) get no sampling source and no N; their
  whole error is meant to live in the national factor (`simulation-kernel.md:48-51`; only polls
  with a `seat_id` reach the sampling branch, `us_simulation.py:314-323, 420-437`; test at `44dd8336:data/tests/test_us_simulation.py:312-327`).
- Parent/child units (President's Maine/Nebraska districts): a child inherits the parent's residual
  graph (race, local floor, sampling loadings multiplied through) when the parent is polled or itself
  inherits; national/state are applied once, not duplicated (`us_simulation.py:363-402`,
  tests `test_us_simulation.py:265-285, 453`).
- Seeding: `seed = first 8 bytes of sha256("<model>:<as_of_date>")` (`us_simulation.py:175-180`); each
  source has its own generator `SeedSequence([seed, hash(source_id)])` so chunk size does not change
  draws (`us_simulation.py:539-556`).

Projection of one draw (`project_us_seats`, `us_simulation.py:501-521`):

    x = central_raw + where(eligible, errors, 0)     # central_raw = baseline share + central swing
    x = max(x, 0)                                    # clamp
    if sum(x) <= 0: x = baseline                     # all-zero fallback
    shares = x / sum(x) * 100                        # renormalise
    votes  = rint(shares/100 * baseline_turnout)     # turnout is FIXED at the baseline's
    winner = argmax(shares)                          # first maximum wins ties

`assert_zero_error_parity` (`us_simulation.py:524-536`) requires that zero errors reproduce the
deterministic runner's recorded rows exactly; the central estimate is never a simulated mean/median.

Run (`run_us_simulations`, `us_simulation.py:606-700`): default 10,000 draws
(`_common.py:2902`), default interval 0.9, chunk 1000; seat-count ranges use
`np.quantile(..., method="nearest")`; per-seat share ranges and 101-bin share histograms kept;
resource caps 256 MiB / 512 MiB.

What the kernel does **not** have: any t/fat-tail family (the candidate JSON says
`"distribution": "Gaussian"`, `house-report.md:21` "no fitted t degrees of freedom"); any turnout
error; any explicit third-party term beyond the multinomial shape; any regional block between state
and nation; any correlation between House, Senate and President runs (each is a separate run with its
own seed); any time/drift term (these are "held-today" nowcasts, `uncertainty-contracts.md:3`).

Implied correlations are purely structural. Derived by me (not in the repo) from the House candidate
scales, pre-clamp, two-party 50/50 shapes, unpolled seats: margin variance = 2.438^2 + 1.865^2 +
4.182^2 = 26.9 (SD about 5.2 points); correlation between two unpolled districts about 0.35 in the
same state and about 0.22 in different states.

#### A.2 The single adapter used by all three offices

`_house_uncertainty` in `44dd8336:data/models/us/_common.py:2815-2926` (despite the name it serves all
three, via `US_UNCERTAINTY_MODELS`, `_common.py:2618-2621`):

1. Load the office's release file; if not enabled and `--simulations` was not asked for, return None
   (central-only); if asked for, raise with the blockers (`_common.py:2827-2831`).
2. `config = release.error_config()` takes `state_scale`, `race_scale`, `local_scale`,
   `design_effect`, `n_eff_cap` and the four population fractions from the accepted calibration JSON
   (`44dd8336:data/model_support/us_release.py:53-67`).
3. The national scale is **not** stored: it is recomputed per run from the calibration's
   `national_margin_sigma` and the run's own national source shape:
   `scale = national_margin_sigma / sqrt(q)`, `q = t_D + t_R - (t_D - t_R)^2`
   (`_common.py:2844-2864`; `44dd8336:data/model_support/us_calibration.py:369-385`).
4. Freeze context, run 10,000 draws, build the office-specific payload.

Seat inputs are frozen by `freeze_house_central_inputs` (`_common.py:2634-2706`): state = text before
the hyphen for House/Senate seat names, parent state for President districts; `broad_mask` uses the
phantom-party rule `has_baseline_party_support` (`_common.py:509-519`); `eligible = broad or party
named in the seat's own active poll average`.

#### A.3 House

- Field: 435 districts; states are real states. Sources: national (one), state (per state), race
  (per district), local floor + sampling for polled districts.
- Outcomes (`44dd8336:data/model_support/us_run.py:266-315`): `house_seats` ranges (low/median/high,
  nearest-rank), `national_vote_share` ranges; `majority[party] = mean(seat_total >= 218)`;
  `no_majority = mean(no party >= 218)`. Private block also stores P(largest party).
- Region bands (`pf-us-region-summary-v1`): per UI region, seat-count and vote-share quantiles taken
  from whole simulations, not summed district quantiles (`us_simulation.py:681-695`,
  `us_run.py:379-401`).
- Per-district: win probability, central share, share range, share histogram (`us_run.py:356-378`).

#### A.4 Senate

- Same kernel on the contested field (35 races in 2026: 33 Class 2 + Florida and Ohio Class 3
  specials). The "national" source is the **House generic-ballot** error applied after the local
  blend; recorded as an explicit assumption string `generic_ballot_exposure`
  (`44dd8336:data/model_support/us_senate.py:169-172`); "there is no state generic ballot".
- No House-Senate joint draw: the House anchor (section G) changes only the deterministic fallback
  swing; "Pooled Senate baseline composition remains the stochastic source shape"
  (`senate-comparison-report-house-anchor-v2.md:104`).
- Counting (`us_senate.py:58-111`): each draw = 35 contested winners + 65 fixed holdovers from the
  pinned roster; raw party totals (`senate_contested_seats`, `senate_full_seats` = 100) are kept
  separate from caucus totals. Caucus alignment is candidate-specific (`us_senate.py:23-45`): King
  and Sanders count as Democratic caucus, the Nebraska independent (Osborn) is unaligned.
- Outcomes (`us_senate.py:114-137`): `majority[caucus] = mean(caucus >= 51)`;
  `tied_caucuses = mean(50-50)`; `control = majority OR (tied AND configured VP caucus)`;
  `unresolved_control`, `no_caucus_majority`. 2026 policy: VP = republican
  (`44dd8336:data/models/us/senate_cycles/cycles-v1.json`, `control_policy`).
- 2028 field has no verified roster, so `require_chamber()` fails and no full-chamber odds are
  possible (`senate-cycles.md:11-13`).

#### A.5 President

- Field: 56 allocation units (50 states + DC + ME-1, ME-2, NE-1, NE-2, NE-3); validated in
  `44dd8336:data/model_support/us_president.py:19-43`. The **reference population** for the national
  and state source shapes and the popular vote is the 51 states/DC only, so district duplicates do
  not double-count (`us_president.py:13-16`, `simulation-kernel.md:65-72`).
- Districts have `parent_id` = their state; they share the state source and inherit the parent's
  race/local/sampling residuals when the parent is polled.
- National error policy constant: `"total-national-average-error-proxy-without-extra-national-srs"`
  (`us_president.py:13`): the historical total error of the national polling average is used as the
  national factor, with **no separate national sampling term**; individual state polls still get
  sampling sources. The release loader blocks if the calibration's `national_error_policy` differs or
  `national_sampling` is not `false` (`us_release.py:134-141`).
- Outcomes (`us_president.py:46-73`, `us_run.py:327-347`): EV per draw = sum of unit winners x frozen
  target-cycle allocation (must total 538); `electoral_majority[party] = mean(EV >= 270)`;
  `no_electoral_majority` includes 269-269 and multi-party splits; no contingent-election winner is
  assigned. `national_vote_share` ranges from the 51 reference units.

### B. Where each scale value comes from

#### B.1 Runtime defaults

`UsErrorConfig` defaults are all zero systematic scale: `national_scale = state_scale = race_scale =
local_scale = 0.0`, `sampling = True`, `design_effect = 1.0`, `n_eff_cap = 100000`, population
fractions 1.0 (`us_simulation.py:30-50`). A non-empty `assumption_label` is mandatory. The console
budget page used sampling-only settings (`simulation-kernel.md:14-17`).

#### B.2 House candidate (`44dd8336:data/models/us/calibration/house-candidate.json:1-28`)

| Coefficient | Value | Status | Source |
|-|-|-|-|
| `national_margin_sigma` | 2.438083476146288 (raw D-R input-margin points) | fitted proxy | equal-election zero-origin RMS of (final RCP generic-ballot margin minus official House margin), 6 cycles (`us_calibration.py:328-366`; `house-report.md:13`) |
| `national_reference_source_scale` | 2.4586702276200922 | derived reference only | `sigma / sqrt(q)` with `q = 0.9833238605740573` for the measured 2022 baseline shape; recomputed per run (`house-report.md:14`) |
| `state_scale` | 1.865337803444325 | jointly fitted conditional candidate | 315 stable contested districts, one 2022->2024 transition, zero-origin between-state moment B0 and within-state W, inverted through the kernel (`us_calibration.py:596-732`) |
| `race_scale` | 4.182389589821625 | jointly fitted conditional candidate | same joint inversion, conditional on the observed national D/R change (so no double count with national) |
| `local_scale` | 4.182389589821625 | **assumed** (1x race scale) | "unidentified assumption proposed for approval"; sensitivity 0/0.5/1/2x (`us_calibration.py:919, 989`) |
| `design_effect` | 2 | **assumed** | sensitivity 1/2/3 (`us_calibration.py:929, 990`) |
| `n_eff_cap` | 2000 | **assumed** | sensitivity 1000/2000/100000 (`us_calibration.py:939, 990`) |
| `lv/rv/adult/unknown_fraction` | 1 each | **assumed** | sensitivity 1/0.75/0.5 |
| `distribution` | Gaussian | structural assumption | "no fitted t degrees of freedom" (`house-report.md:21`) |
| `central_bias_correction` | null | deliberate | measured +1.67 bias is not corrected; represented as symmetric zero-mean RMS |

There is no df and no fitted correlation coefficient anywhere; correlation comes only from sharing
the national and state sources.

#### B.3 Senate (`44dd8336:data/models/us/calibration/senate-candidate.json:1-8`)

No numbers: `"assumption_label": "No Senate numerical calibration has been proposed or accepted"`.
The comparison reports only bracket a single combined fallback scale (all "unaccepted", "not
separately identified"), in kernel units:

| Report | Family | Zero-origin state / race | Centered state / race |
|-|-|-|-|
| legacy (`senate-comparison-report.md:41-56`) | raw | 18.52 / 18.54 | 12.87 / 12.90 |
| legacy | decided | not fittable ("collapsed D/R denominator" at probe scale 32) | 11.90 / 11.93 |
| House-anchor v2 (`senate-comparison-report-house-anchor-v2.md:41-56`) | raw | 15.28 / 15.28 | 15.52 / 15.52 |
| House-anchor v2 | decided | 12.43 / 12.45 | 12.57 / 12.59 |

The national target used in the Senate probes is the House generic-ballot proxy, RMS 2.438 (same six
cycles).

#### B.4 President (`44dd8336:data/models/us/calibration/president-candidate.json:1-13`)

No numbers; only the policy (`national_sampling: false`). The comparison report gives:

- National proxy: final RCP national average vs FEC result, 2016/2020/2024: errors +1.101, +2.744,
  +1.572 (poll margin minus result margin; positive = polls overstated the Democrat); mean +1.806,
  **RMS 1.933** raw, 2.116 decided (`president-comparison-report.md:9-32`).
- Combined state/race fallback scale brackets (`president-comparison-report.md:36-45`): raw
  zero-origin 5.26 / 5.27 (state / race), raw centered 5.08 / 5.09, decided zero-origin 5.01 / 5.02,
  decided centered 4.77 / 4.78. Target second moments 25.2 / 23.1 / 24.6 / 21.8 (margin points
  squared), i.e. roughly a 4.7-5.0 point RMS state margin error around uniform swing.

### C. Calibration evidence

#### C.1 Sources (`44dd8336:data/models/us/uncertainty-calibration-sources.md`)

- Polling: RealClearPolitics/RealClearPolling historical archive final averages (generic ballot,
  national presidential, state presidential, Senate races) (`:9-15`). Stated to be a **proxy** for
  the deployed multi-provider recency-weighted blend, not a validation of it (`:28-30`).
- Results: FEC official compilations, plus the House Clerk 2024 report and a NYC BOE correction
  (`:17-22`, `:146-150`).
- Why external: the DB has one US poll ending before the 2024 election, House results for 2022 and
  2024 only, Senate 2020/2022/2024, President 1964-2024 (`uncertainty-readiness.md:95-107`).

RCP final generic-ballot averages used (`uncertainty-calibration-sources.md:38-46`) with the fitted
errors (from `house-report.json` `national.signed_errors_poll_minus_outcome`):

| Cycle | RCP D | RCP R | Window | Error (poll D-R minus result D-R) | In primary fit |
|-|-|-|-|-|-|
| 2012 | 47.3 | 47.5 | 10/29-11/5 | -1.356 | yes |
| 2014 | 43.2 | 45.6 | 10/15-11/2 | +3.328 | yes |
| 2016 | 46.0 | 45.4 | 11/1-11/7 | +1.739 | yes |
| 2018 | 49.7 | 42.4 | 10/13-11/3 | (sensitivity only) | no: uncertified NC-09 |
| 2020 | 49.3 | 42.5 | 10/25-11/2 | +3.713 | yes |
| 2022 | 45.5 | 48.0 | 10/18-11/6 | +0.172 | yes |
| 2024 | 46.7 | 47.0 | 10/14-11/2 | +2.431 | yes |

#### C.2 House (`house-report.md`, `house-report.json`, `us_calibration.py`)

Method:
- National: equal-election zero-origin RMS over 6 cycles; genuine leave-one-election-out
  (`us_calibration.py:340-353`): sigma refit on 5, held-out error tested against a 90% normal band.
- State/race: one transition (2022 baseline -> 2024 result). The full measured 433-district 2022
  baseline defines the source shapes; 315 districts in 43 states are scored (120 excluded: 67 in the
  five states whose boundaries changed between 2022 and 2024 (AL, GA, LA, NC, NY), the other 53 for
  an absent major party or unmeasured votes in either year). The observed national raw D/R level
  changes (`national_d_raw_shift = -0.0337`, `national_r_raw_shift = +0.0255` percentage points;
  these match the final-RCV 2022 shares 47.868 / 50.539 against the 2024 audit totals, so the
  national vote barely moved on this measure) are passed through the real deterministic helper;
  residual = observed margin minus projected margin. Two moments (within-state mean square W = 15.7386, between-state B0 =
  5.3912) are matched by a bounded 2x2 inversion through the nonlinear kernel with 2,048 fit draws
  (seed 20221024) and checked with 8,192 independent recovery draws (seed 20241105).
- Gate: recovery within 4 Monte Carlo SEs plus 1% (`house-report.md:23`). This is a numerical-unit
  check, "not an independent election validation".

Results:

| Item | Value | Pointer |
|-|-|-|
| National RMS / signed bias / demeaned SD | 2.4381 / +1.6711 / 1.9447 | `house-report.md:5` |
| Leave-one-election-out 90% coverage (national) | 5/6 = 0.833 (2020 missed: error 3.71 vs training sigma 2.09, z = 1.78) | `house-report.json` `national.leave_election_out`; pinned in `test_us_calibration.py:71` |
| Decided-share sensitivity RMS | 2.5759 | `house-report.json` `sensitivities.national_decided_share` |
| Including uncertified 2018: RMS / bias / LOO coverage | 2.3112 / +1.2446 / 6 of 7 | `sensitivities.national_including_uncertified_2018` |
| District residual mean / RMS / sample SD | -0.745 / 4.357 / 4.299 points | `house-report.json` `conditional` |
| Recovered mean district margin SD | 4.352 | same |
| In-sample 90% conditional coverage (315 districts) | 0.9206 | `house-report.md:26` |
| Moment recovery | compatible (targets W 15.7386 / B 5.3912; recovered 15.7289 / 5.4092) | `house-report.md:24` |
| Largest residual | NJ-08, -25.58 points vs fitted SD 3.93 = 6.51 SDs; then RI-02 +13.07, CO-04 +12.83, OH-09 -12.57, AK-01 -12.32 | `house-report.md:26`; JSON `untrimmed_largest_residuals` |
| National output margin SD probe (G only / G+H+R) | 2.292 / 2.326 for input sigma 2.438 | JSON `response_probes` |

Scale sensitivities (state / race / in-sample 90% coverage): panel-centered between 1.761 / 4.182 /
0.9175; excluding final-RCV units 1.717 / 4.190 / 0.9201; excluding NJ-08 (diagnostic only) 1.769 /
3.949 / 0.9045; two-party output margins 1.858 / 4.331 / 0.9206.

No Brier score, no seat-count or chamber-control back-test exists for the House.

#### C.3 President (`president-comparison-report.md`, `us_calibration_comparison.py`)

Method (`us_calibration_comparison.py:170-286, 328-401, 428-467`): for each target cycle the baseline
is the prior election (installed baselines 2012, 2016, 2020 for targets 2016, 2020, 2024); the
**official** national result is fed through the central uniform-swing helper, so the residual is
"observed state margin minus uniform-swing projection given the true national result" (swing-model
error, not polling error). 51 units per cycle, alpha = 0, exact zero-error parity. A single scale is
bisected (16 steps, 2,048 draws, seed 402701) so the kernel's mean squared innovation equals the
target moment, then checked with 8,192 recovery draws (seed 809117), tolerance `4*hypot(SEs) + 1%`.
Whole-election holdouts refit on the other two cycles.

Per-cycle conditional residuals, raw family (from the JSON `references`): 2016 mean -1.859, RMS
7.644; 2020 mean +0.697, RMS 3.014; 2024 mean +1.568, RMS 2.845.

Holdout table (`president-comparison-report.md:64-77`), 90% conditional coverage, 51 units each,
state and race boundaries identical:

| Family | Held out | Training | Coverage |
|-|-|-|-|
| official-all-vote-raw | 2016 | 2020, 2024 | 0.647 |
| official-all-vote-raw | 2020 | 2016, 2024 | 1.000 |
| official-all-vote-raw | 2024 | 2016, 2020 | 1.000 |
| official-all-vote-decided | 2016 | 2020, 2024 | 0.549 |
| official-all-vote-decided | 2020 | 2016, 2024 | 1.000 |
| official-all-vote-decided | 2024 | 2016, 2020 | 1.000 |

Reading: one scale cannot serve all three; 2016 is far too wide a miss when trained without it and
2020/2024 are over-covered when 2016 is in the training set.

State polling-average diagnostics (`president-comparison-report.md:81-172`): 53 RCP final state
averages (24 in 2016, 14 in 2020, 15 in 2024); D-R error (poll minus result) mean +1.476, RMS 3.752
raw; by cycle RMS 4.42 / 3.73 / 2.34 and mean +1.08 / +1.81 / +1.79; equal-election mean square
12.98 raw. Source coverage ledger (153 rows): 53 verified, 82 "no published average on current
page", 18 unretrievable. These are diagnostics only; no local floor is estimated from them.

All eight scenarios recover (`Recovery compatible = True`). No EV outcome, tail or early-date
validation is claimed (`president-comparison-report.md:54, 58`).

#### C.4 Senate (`senate-comparison-report.md` legacy; `...-house-anchor-v2.md` corrected)

Same method; conditional cycles 2022 (35-race field, 31 singleton targets) and 2024 (34-race field,
30 targets); paired same-state slots stay in the field but are excluded from the moment.

Legacy report (central estimator before the anchor fix), per-cycle conditional residual means
(observed minus projected, D-R points): 2022 +12.50 raw / +13.79 decided; 2024 +12.53 / +13.68; RMS
18.8 and 15.5 raw. That +12.5-point bias is the defect the House anchor fixes.

Legacy holdouts (`senate-comparison-report.md:75-92`):

| Family | Held out | Training | Coverage | Units |
|-|-|-|-|-|
| raw (both NOTA policies) | 2022 | 2024 | 0.774 | 31 |
| raw (both NOTA policies) | 2024 | 2022 | 0.967 | 30 |
| decided (both) | 2022 | 2024 | unavailable | - |
| decided (both) | 2024 | 2022 | 0.967 | 30 |

House-anchor v2 report (`senate-comparison-house-anchor-v2-review.md:24-27`), 2022 only:

| Contrast | Legacy official-input signed mean | Corrected official-input signed mean | Corrected raw-poll signed mean | Corrected centered second moment |
|-|-|-|-|-|
| Raw | 12.496944 | 0.643275 | 0.832158 | 197.367184 |
| Decided D/R | 13.786474 | 1.208175 | 1.528081 | 144.023048 |

So the anchor removes the bias but a centered RMS of about 14.0 points (raw) / 12.0 (decided)
remains. With 2018's House anchor unavailable (uncertified NC-09) the whole 2024 conditional field is
excluded, leaving **one** usable cycle: every v2 holdout row is `None`
(`...-house-anchor-v2.md` holdout table) and "No scale-transfer or deployable coverage validation is
claimed" (`...-v2-review.md:52-55`). All 16 v2 scenario fits recover within tolerance.

Senate race polling-average diagnostics: 24 RCP final race averages (13 in 2022, 11 in 2024); D-R
error mean -0.42, RMS 4.45 raw; 2022 mean -2.41 RMS 5.24; 2024 mean +1.93 RMS 3.27; equal-election
mean square 19.1 (`senate-comparison-report.md:96-166`). Coverage ledger: 24 verified, 23 no
average on page, 25 unretrievable.

#### C.5 Big JSONs by structure

| File (under `44dd8336:data/models/us/calibration/`) | Size | Top-level content |
|-|-|-|
| `house-inputs.json` | 605 KB | curated national observations and 2022/2024 district facts with provenance and hashes |
| `house-report.json` | 257 KB | `national`, `conditional`, `response_probes`, `sensitivities` (6 variants + 43 leave-state-out targets), `local_assumptions` (22 synthetic cases), `coefficient_ledger` (9), `candidate`, `reference` (120 excluded districts), `provenance`, `national_observations` (7), `limitations` (13) |
| `president-comparison-inputs.json` | 285 KB | 156-row source inventory + 3 installed baselines (embedded 2012/2016/2020 result files) |
| `president-comparison-report.json` | 1.6 MB | `national`, `national_response_probes`, `references` (6, each with a per-unit ledger), `scenarios` (8), `whole_election_holdouts` (6, with per-state interval rows), `local_proxy_diagnostics` (53), `source_coverage_ledger` (153), `assumption_ledger` (7, all "unresolved; no runtime value nominated") |
| `senate-comparison-inputs.json` | 604 KB | Senate source inventory and baselines |
| `senate-comparison-report.json` | 5.1 MB | legacy: `references` (8), `scenarios` (16), `whole_election_holdouts` (8), `local_proxy_diagnostics` (48), `source_coverage_ledger` (72) |
| `senate-comparison-report-house-anchor-v2.json` | 4.8 MB | corrected: adds `central_estimator`, anchor hashes, `reference_availability` (4), `national_proxy_holdouts` (6); `references` (4, 2022 only) |
| `../baseline_audit/house-2024.json` | 575 KB | candidate/ballot-line facts for all 435 districts from the Clerk PDF |

#### C.6 Preregistered 2026 validation (never scored)

`44dd8336:data/models/us/validation-2026.md` (fixed 25 October 2026) and
`44dd8336:data/model_support/us_validation.py`, `us_validation_contracts.py`, `us_validation_io.py`,
`44dd8336:data/scripts/validate_us_uncertainty.py` (`capture`, `score`, `readiness` subcommands,
House/Senate only).

- Final nowcast = latest saved run dated strictly before polling day (`validation-2026.md:10-15`).
- Metrics (`validation-2026.md:132-170`; code `us_validation.py:121-152, 320`): inclusive interval
  coverage and width for party shares (primary: top two central-share parties per race); multiclass
  Brier `sum((p_j - y_j)^2)`, range 0-2, mean across races; favourite reliability in ten fixed bins;
  chamber range coverage per raw party (Senate: contested and full 100); a House generic-ballot
  standardized residual `(estimator - outcome) / (s * sqrt(t_D + t_R - (t_D - t_R)^2))`, labelled a
  diagnostic, "not an observed latent G factor".
- There is no default scoring basis; without a reviewed evaluation policy the scorer returns
  `unavailable_evaluation_basis` (`validation-2026.md:61-66`).
- "Only one correlated election is observed" (`validation-2026.md:172`). Because the release was
  never enabled, no saved uncertainty run existed to capture; I found no validation report file.

### D. Release and readiness state

| Office | Release file | enabled | Validation flag | Calibration | Blockers |
|-|-|-|-|-|-|
| House | `44dd8336:data/models/us/house-release.json` | false | `geography_validated: false` | `house-candidate.json`, `accepted: false` | target-cycle map/baseline unresolved (2024 map vs 2026 field); calibration and assumptions not accepted; missing metadata and sample sizes on contributing polls |
| Senate | `44dd8336:data/models/us/senate-release.json` | false | `roster_validated: true` | `senate-candidate.json`, `accepted: false`, no numbers | Senate-specific calibration and generic-ballot exposure assumption not accepted; contributing poll metadata/N repairs. Also lacks the `central_estimator` / `house_anchor_policy_sha256` keys the loader requires (`us_release.py:124-133`), so it would be blocked on that too |
| President | `44dd8336:data/models/us/president-release.json` | false | `allocation_validated: false` | `president-candidate.json`, `accepted: false`, no numbers | national proxy and state/local/district assumptions not accepted; target-cycle allocation and baseline provenance unverified; poll metadata/N repairs |

Gate logic: `us_release.py:73-164` (fail closed; a candidate is never upgraded implicitly);
publication additionally requires both today's release and the saved run's own frozen release and
calibration to be accepted (`us_release.py:175-277`).

Readiness audit (`44dd8336:data/models/us/uncertainty-readiness.md`, snapshot 22 October 2026 at
`35e527a1`, read-only):

- Stored polls: 47 House national aggregate snapshots (N not applicable), 265 House district surveys
  (11 missing N), 495 Senate race surveys (3 missing N), 50 national + 1 state presidential surveys
  (`:12-18`). The 47 generic snapshots come from 7 providers (`:34-38`).
- 14 individual polls lack N; 8 of them were in the 60-day window on 2026-10-19 (`:42-54`).
  "Do not impute N=1000" (`:60`).
- Stored central history: House 113 runs and Senate 113 runs (2026-06-29 to 2026-10-19), President
  603 runs (2024-12-23 to 2026-08-17) (`:119-123`).
- 15 House districts have a single-party 2024 baseline (`:109-115`).
- Operations runbook status on 25 October 2026: "all three production releases and calibrations
  remain unaccepted"; pilot table is all "Pending" / "Not measured"
  (`44dd8336:data/models/us/uncertainty-operations.md:3-6, 204-208`).

### E. Known gaps and caveats recorded in the commit

Kernel and structure:
- Gaussian only; NJ-08 at 6.51 SDs "is poorly represented by the Gaussian family"; moment matching
  and in-sample coverage "do not validate 1% tails or election-control odds" (`house-report.md:26, 46`).
- National and state errors load at full weight on polled seats (post-blend). For Senate this
  "generic-ballot exposure after local blending is an explicit assumption"
  (`uncertainty-contracts.md:275-276`); "Post-blend broad-mask G is retained. Raw national/generic
  counterfactual exposure is different; its transfer is an unresolved modelling assumption"
  (`president-comparison-report.md:51`).
- Turnout is fixed at the baseline; "tails and turnout weighting" is an unresolved ledger item.
- Third-party error is whatever the multinomial shape implies: "National source-shape transfer
  determines unfitted third-party contrasts; raw D+R mass errors are not identified by D-R matching"
  (`house-report.md:47`).
- Budget SDs are pre-clamp references, not outcome ranges (`simulation-kernel.md:57-58`).
- Held-today only: "Early held-today forecasts versus an eventual election result include
  campaign/opinion movement and do not establish same-day nowcast coverage" (`validation-2026.md:172-174`).

Evidence:
- RCP final average is a proxy; the deployed multi-provider blend and lookback are not reconstructed
  (`house-report.md:36`; `uncertainty-calibration-sources.md:124-127`).
- Six national observations (three for President); signed bias of +1.67 (House) and +1.81
  (President) is folded into a symmetric zero-mean RMS, central predictions are not bias-corrected
  (`house-report.md:44`).
- 315 districts share one transition, "not 315 independent elections" (`house-report.md:38`).
- State vs race split is not identified for Senate/President: "State-only/race-only and
  centered/zero-origin rows are sensitivity boundaries" (`president-comparison-report.md:52`).
- Local polling floor, design effect, population fractions and cap are assumptions, never fitted;
  no historical individual-poll N exists (`house-report.md:30, 37`).
- House coefficients "are not transferable defaults" for Senate/President (`house-report.md:48`).
- 2018 excluded everywhere (uncertified NC-09), which also removes 2024 from the Senate conditional
  fit; Alaska 2024 final-round count is not hash-verified (`house-report.md:40-41`;
  `house_anchors/source-audit.md:200-216`).

Senate House-anchor v2 review (`senate-comparison-house-anchor-v2-review.md`):
- Status unaccepted; only one usable conditional cycle (2022); no holdout possible (`:52-55`).
- "a smaller bias does not establish a calibrated uncertainty model or remove candidate-specific
  error" (`:29-31`).
- Vote-stage/population transport between the national proxy (final-RCV) and the anchors
  (published-general) is unresolved, including a 2022 Alaska general vs tabulator discrepancy
  (263,610 vs 264,589) (`:62-68`; `source-audit.md:116-119`).
- Structural candidate zeros, observed winners unreachable without own polls, minor-party aliases
  and RCV limits are unchanged (`:69-75`).

House 2024 baseline audit (`44dd8336:data/models/us/house-2024-baseline-audit.md`):
- 51 district party aggregates change, no winner changes; the stored baseline included invalid
  categories (blank/void/over/under votes counted as Others), partial New York fusion counts and a
  WA-09 misclassification (`:6-7, 32-38, 67-69`). Examples: NY-07 Democratic 61,668 -> 172,795;
  NY-20 D +180,034 / R +113,332; WA-09 Chaudhry 90,601 moved from Republican to Democratic.
- Proposed totals: 147,989,033 (R 74,830,301; D 70,788,932) vs original 148,713,135 (`:63-67`).
- Marked "Review artifact; no live correction has been applied" (`:3`), but
  `uncertainty-operations.md:122-123` says the corrections "were already separately applied to the
  live database". I did not (and must not) check the live DB, so which is current is unconfirmed.
- AK-01 keeps unverified final-round counts; FL-20 and OK-03 keep nominal 100-vote placeholders.

Phantom party (`44dd8336:data/models/us/phantom-party-fix.md`): see G.

Operational: House 2026 field vs 2024 map alignment unresolved; 2028 Senate has no roster; persistence
replaces same-date output and prunes historical race detail, and election rows have no creation
timestamp, so a dated row is not proof a forecast predated results (`validation-2026.md:17-28`).

### F. Tests (all removed by 5a96e52c)

One-liners are from test names plus the bodies I read (`test_us_simulation.py:206-330`,
`test_us_calibration.py:63-112, 321-360`, `test_us_president_uncertainty.py:229-256`); I did not read
every test body.

| File (`44dd8336:data/tests/`) | Lines | Pins |
|-|-|-|
| `test_us_simulation.py` | 493 | kernel maths: zero-error parity incl. clamp/fallback/rounding/first-max ties; sampling variance = 10000 p(1-p)/N within 2% over 120,000 draws (`:206-222`); `n_eff` 450 and 200 with design effect 2 and alpha-squared weighting (`:225-243`); parent/child loadings {0.5, 0.25, 0.5} (`:265-285`); national shared by all seats, state shared within state only, cross-state correlation < 0.03, national budget SD = 2 for scale 4 (`:288-309`); aggregates add no sampling and 19 snapshots give identical draws to 1 (`:312-327`); seed/chunk invariance; resource bounds |
| `test_us_calibration.py` | 425 | House fit: cycles [2012, 2014, 2016, 2020, 2022, 2024], RMS 2.438083476146288, bias 1.6711083945645981, SD 1.9447306559850281, LOO coverage 5/6, decided RMS 2.575917110657412 (`:63-75`); holdout excludes held-out data; `national_source_scale` identities (`:97-110`); joint fit + independent recovery; candidate `local_scale == race_scale`, design effect 2, cap 2000, never accepted (`:343-360`); CLI writes nothing by default |
| `test_us_calibration_comparison.py` | 507 | Senate/President comparison plumbing: pinned offline inventory, zero-error parity, raw vs decided denominators never mixed, NOTA/fusion handling, whole-election holdouts remove fitted data, report deterministic and never nominates runtime values, legacy Senate report not readable as current |
| `test_us_president_uncertainty.py` | 488 | 56-unit parity and replay; district turnout never changes reference shapes or popular vote; 269-269 and third-party cases give no electoral majority, 270 is a majority (`:229-233`); popular-vote and EV winners can differ (`:236-252`); allocation must total 538 and reference must be 51 units; gates; extra national sampling policy rejected |
| `test_us_senate_uncertainty.py` | 547 | 50-50 tie separate from 51 majority; independents counted raw and caucused per candidate; Nebraska independent stays unaligned; VP resolution frozen; 2028 chamber fails closed; trends use full-chamber metric; export needs current and saved acceptance |
| `test_us_house_persistence.py` | 560 | storage/replay: uncertainty-on rows equal central-only rows; replay ignores mutated config; failures preserve prior date; older reruns cannot replace newer draws; dry run writes nothing; calendar rollover needs matching approved target; accepted release rejects invalid national error |
| `test_us_house_public.py` | 269 | public sidecar golden file excludes all private fields; frozen region membership; both release gates; stale sidecar removed when gated; trend envelope compression and summary gaps |
| `test_us_uncertainty_contracts.py` | 215 | schema contracts: exclusive odds sum to one, central need not lie inside its interval, Senate control vs majority, EV not relabelled seats, segment ids break on context change not date; Westminster reader unaffected |
| `test_us_validation.py` | 509 | scorer arithmetic (interval endpoints, bins, Brier), capture/score round trip, strict pre-polling-day cutoff, pruned detail is "unavailable" not zero, no score without a reviewed evaluation basis, CLI never loads `.env` or the database |
| `test_us_uncertainty_explorer.py` | 394 | console explorer views, bounded archive reads, 400s on bad queries, no fallback to latest on wrong ids, corrupt archives fail safely |
| `test_us_senate_anchors.py` | 421 | anchor estimator: a seat is unchanged when the House reference is unchanged; masks/new entrants preserved; own regional poll keeps region swing; named minor party cannot use aggregate Other; changed policy bytes fail closed; uncertainty and central-only rows identical; old calibration cannot enable the corrected estimator |
| `test_us_senate_anchor_comparison.py` | 291 | each slot uses its own baseline year; 2018 unavailable excludes the whole 2024 field; committed v2 reports byte-pinned; legacy report preserved |
| `test_us_senate_console_provenance.py` | 261 | console decomposition keeps frozen mixed-year anchors; absent national evidence is zero fallback, not a zero poll level |
| `test_us_house_anchors.py` | 253 | anchor catalogue integrity: two explicit unaccepted views per year, byte pinning, workbook extraction groups fusion and ignores FEC id collisions |
| `test_us_house_baseline.py` | 187 | baseline audit: official examples reconcile, audit read-only, apply atomic and idempotent, stale/partial scope rejected, missing DB never created |
| `test_us_poll_evidence.py` | 209 | evidence columns: import round trip, nullable idempotent migration, repair rechecks under lock, only actual contributors validated, aggregates get no synthetic N |
| `test_senate_cycles.py` | 552 | cycle boundaries, 2026 roster slots and control policy, saved context survives later file edits, history/gap-fill/rebuild resolve each cycle, export uses the frozen roster |
| `test_us_review_export.py` | 69 | export writes House trends and removes absent-model sidecars |
| `test_us_review_guards.py` | 107 | kernel rejects invalid fields before simulating; tampered replay snapshots cannot restore |
| `test_us_robustness.py` | 49 | truncated archive is a read error; interval rounding at half-rank boundaries |

Fixtures: `44dd8336:data/tests/fixtures/us_uncertainty/{house,senate,president}-public.json`,
`{house,senate,president}-trend.json`, `senate-legacy-trend.json` (synthetic ids and numbers, "not
calibrated forecasts", `uncertainty-contracts.md:6-9`).

JS tests removed: `electionmapslogic/tests/us-house-uncertainty.test.js` (145),
`us-senate-uncertainty.test.js` (134), `us-president-uncertainty.test.js` (130),
`seat-popup-uncertainty.test.js` (81).

Existing tests edited rather than deleted by 5a96e52c (US-model-driven cases ported to Westminster
fixtures): `test_console_us.py`, `test_model_consumers.py`, `test_model_history.py`,
`test_model_trends.py`, `test_us_model.py` (-109 lines), `test_us_wikipedia_polls.py`.

### G. Ungated US model fixes that rode along (all absent from master)

**Senate House anchor** (`senate-house-anchor-v1`).
`44dd8336:data/models/us/_common.py:2399-2446` (`senate_fallback_swings`),
`44dd8336:data/model_support/us_senate_anchors.py`, `us_house_anchors.py`,
`44dd8336:data/models/us/house_anchors/{accepted-v1.json,candidates-v1.json,source-audit.md}`.
The Senate's national signal is the House generic ballot. The old estimator subtracted the pooled
baseline of the selected Senate races from that House poll level; the fix subtracts the **House
national result of each race's own baseline year** (D/R/Other shares, published-general view, Other
kept in the denominator): 2020 for regular 2026 races, 2022 for the Florida/Ohio specials. Accepted
anchor years 2016, 2020, 2022; 2018 and 2024 unavailable. A region with its own polls keeps its own
swing. Measured effect on 2022 back-test: signed mean 12.50 -> 0.64 points. On master the national
swing is still `national_poll - baseline_national_shares` (`master:data/models/us/_common.py:876`),
which looks like the pre-fix behaviour; I did not trace master's Senate path further.

**Phantom party** (`44dd8336:data/models/us/phantom-party-fix.md`; helper
`_common.py:509-519`). National/regional swings used to hand positive votes to a party with zero
baseline votes in a seat. The fix zeroes broad swings for such parties seat by seat (Others keeps its
policy; a party named in the seat's own polls can still enter). On the 19 October 2026 House nowcast
it changed 21 of 435 seats and 56 party rows, no winners (D 242 / R 193 before and after); 19 seats
lost a phantom Democratic share entirely (about 5,700-9,100 votes each; OK-03 lost 3 of its nominal
100), and NV-02 and TX-09 kept Democratic votes from their own seat polls.

**Senate roster per cycle** (`44dd8336:data/model_support/senate_cycles.py`,
`44dd8336:data/models/us/senate_cycles/{cycles-v1.json,roster-2026-v1.json}`, `senate-cycles.md`).
The contested field, baselines, 100-member roster and control policy are resolved from versioned
config by the run's as-of date instead of the live `senate-current.json` and wall clock. 2026: 33
Class 2 on 2020 results + Florida/Ohio Class 3 specials on 2022, 65 holdovers (31 R, 32 D, 2 I), VP
republican, King/Sanders Democratic caucus, Osborn unaligned. 2027-2028: 34 Class 3 on 2022, field
only. The frozen context is saved with each run in a `model_context` table.

**Poll evidence columns** (`44dd8336:data/models/us/poll-evidence.md`,
`44dd8336:data/model_support/us_poll_evidence.py`, `data/scripts/migrate_add_us_poll_evidence.py`,
`data/scripts/backfill_us_poll_evidence.py`). Three nullable poll columns: `evidence_kind`
(`individual_poll` / `aggregate_estimate`), `population_type` (LV/RV/A), `evidence_source`. New
imports label rows; existing rows stay unknown until re-fetched and matched. `validate_contributor`
(`us_poll_evidence.py:37-59`) stops an uncertainty run when a contributing individual poll has
unknown kind or no N. `uncertainty-operations.md:122-123` says the nullable migration was already
applied to the live database (unverified by me); master's ORM has no `evidence_kind`.

Also riding along: the House 2024 baseline audit and its apply tool
(`data/model_support/us_house_baseline.py`, `data/scripts/audit_us_house_baseline.py`), section E.

### H. Front end and export

Export (`44dd8336:data/scripts/export/us_uncertainty.py:44-144`, one function for all three offices):
returns nothing unless the saved run and today's release are both accepted, the recorded central
votes equal the frozen central rows exactly, identities re-hash, and seat names/regions match. Then
it emits:

- public core (`pf-us-public-uncertainty-v1`), exactly five keys: `schema`, `model`, `context`,
  `result_identity`, `summary`;
  - `context`: `model`, `map_id`, `as_of_date`, `target_cycle`, `matchup_id`, `field_id`,
    `baseline_id`, `central_options_id`, `comparability_id`, `roster_id`, `control_policy_id`,
    `electoral_allocation_id`;
  - `summary`: `simulations`, `interval`, `metrics`, `outcomes`;
  - metrics by office: House `house_seats` (total 435) + `national_vote_share`; Senate
    `senate_contested_seats` + `senate_full_seats` (100); President `electoral_votes` (538) +
    `national_vote_share`. Each metric: `unit`, `domain`, `total`, `central{party_id}`,
    `ranges{party_id: [low, median, high]}`;
  - outcomes by office: House `majority{domain, probabilities}` + `no_majority`; Senate `control`,
    `majority`, `tied_caucuses`, `unresolved_control`, `no_caucus_majority`; President
    `electoral_majority` + `no_electoral_majority`;
- extensions added after validation: `basis` (reading-guide label), `uncertaintyId` (cache id, also
  stamped into the central result), House-only `regional_bands` (`pf-us-public-regions-v1`: per
  region `members`, per party `s` [low, median, high] seats and `v` [low, high] share), President-only
  `display` {`target_cycle`, `matchup`};
- per-seat `u` rows in the central result: `[party_id, low_share, high_share, win_probability]`
  (`uncertainty-contracts.md:225-226`);
- trend envelope `pf-us-model-trends-v1`: `{schema, model, points[]}`, each point `election_id`,
  `election_name`, `as_of_date`, `context`, `parties`, `metrics`, `summary`
  (`uncertainty-contracts.md:111-138`).

Other export pieces: `44dd8336:data/scripts/export/senate.py` (141 lines; Senate forecast metadata
and a hidden roster result from the saved cycle snapshot), and edits to `export_elections.py`,
`export/manifest.py`, `export/uncertainty.py`.

Front end: `44dd8336:electionmapslogic/us-uncertainty.js` (183 lines): `validUsContext`,
`decodeHouseSummary`, `decodeSenateSummary`, `decodePresidentSummary`, `presidentDisplay`,
`decodeUsUncertainty`; strict decoding, any mismatch hides uncertainty and leaves central data usable.
Also `electionmapslogic/model-descriptors.js` (32), `features/polltracker-us.js` (143), and edits to
the shared poll-tracker and uncertainty controller.

Console: `44dd8336:data/console/blueprints/us_uncertainty_explorer.py` (routes
`/us/<model>/uncertainty/{results,history,simulations,saved-budget,races/<seat_id>}`),
`console/blueprints/us.py`, `console/services/us_uncertainty_explorer.py` (452), templates
`us_uncertainty_{hub,budget,calibration,comparison,explorer,validation}.html`. GETs never run a model.

`uselectionmaps/data/results/us-house-forecast.json` and `us-senate-forecast.json` at 44dd8336 are
**not uncertainty output**. They are ordinary central forecast exports, schema `pf-results-v4`, keys
`schema` + `seats[{n, r, w, p}]` with no `u` rows and no `uncertaintyId`: House 435 seats (winners
D 242 / R 193), Senate 35 seats (D 19 / R 16). They are absent on master because commit 91f4528e
("sort the US election lists in code and switch off the House and Senate forecasts", part of the 2026
midterm results import) removed them, not because of 5a96e52c; master has `us-house-2026.json` and
`us-senate-2026.json` results instead.

### I. Not confirmed

- I read the docs, `us_simulation.py`, `us_uncertainty.py`, `us_president.py`, `us_senate.py`,
  `us_outcomes.py`, `us_release.py`, `us_senate_anchors.py` and the adapter in `_common.py` in full;
  `us_calibration.py`, `us_calibration_comparison.py`, `us_run.py`, `us_validation.py` in part;
  `us_replay.py`, `us_validation_io.py`, `us_house_anchors.py`, `us_house_baseline.py`,
  `senate_cycles.py`, the console explorer service and most test bodies only by outline/docstring.
- Whether the House baseline corrections and the poll-evidence migration are in the live database:
  the 22 October audit says no correction was applied, the 25 October runbook says both were already
  applied. The live DB was not opened.
- Whether master's Senate model has any other compensation for the pooled-field subtraction beyond
  what `master:data/models/us/_common.py:876` shows.

## 5. Other calibration and validation docs in 44dd8336 that master lacks

Westminster:

- `44dd8336:data/models/westminster/conversion-prototype-method.md` (section 3).
- `44dd8336:README.md:81-107`, the experiment's run instructions.
- The two experiment reports (section 3) and the fixture's embedded audit (section 2).
- `data/models/westminster/uncertainty_validation_report.json` differs between master and 44dd8336
  only in provenance: source paths and hashes, three replay-provenance fields, two reworded limitation
  strings and the report hash. Master's copy was regenerated from the frozen replay inputs by
  `2618c0dd`. The measured results are the same file.
- `uncertainty_config.json`, `uncertainty_calibration_report.json`, `uk_final_poll_errors.json` and
  `validation-inputs-2026-10-22-v1.json` are identical on both sides.

US (all detailed in section 4; listed here as an inventory):

| Doc | What it is |
|-|-|
| `44dd8336:data/models/us/simulation-kernel.md` | the kernel's error sources and projection |
| `uncertainty-calibration-sources.md` | every polling and results source, with hashes and qualifications |
| `uncertainty-contracts.md` | the stored and public payload contracts |
| `uncertainty-operations.md` | gated rollout runbook: scratch isolation, timing, live steps needing approval |
| `uncertainty-readiness.md`, `uncertainty-readiness-2026-10-22.json` | per-office readiness and blockers |
| `validation-2026.md` | the preregistered 2026 capture and scoring rules (never scored) |
| `calibration/house-report.md` and `.json` | House candidate scales, holdouts, sensitivities |
| `calibration/president-comparison-report.md` and `.json` | President national proxy and state fallback brackets |
| `calibration/senate-comparison-report.md`, `senate-comparison-report-house-anchor-v2.md`, `senate-comparison-house-anchor-v2-review.md` and JSONs | Senate legacy and corrected comparisons, and the review proposal |
| `house-2024-baseline-audit.md`, `baseline_audit/house-2024.json`, `house_anchors/source-audit.md` | House baseline and anchor audits |
| `poll-evidence.md`, `phantom-party-fix.md`, `senate-cycles.md` | the ungated fixes |
| `44dd8336:README.md:1113-1161` | "Offline uncertainty calibration comparisons" |
| `44dd8336:README.md:1163-1172` | "2026 validation preregistration" |
| `44dd8336:README.md:1174-1181`, `:1229-1256` | gated model runs; Senate cycles and specials |

## 6. Saved files

All under `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/`:

| File | What |
|-|-|
| `commit-44dd8336-digest.md` | this digest |
| `historical-transitions-v1.json` | the whole fixture |
| `44dd8336-reports/westminster/conversion-prototype-method.md` | experiment specification |
| `44dd8336-reports/westminster/uncertainty_conversion_prototype_report.json` | four-transition report (6.3 MB) |
| `44dd8336-reports/westminster/uncertainty_conversion_historical_report.json` | six-transition report (10.5 MB) |
| `44dd8336-reports/us/` | every `.md` and `.json` under `data/models/us/` at 44dd8336, same sub-folders (35 files, including `calibration/`, `house_anchors/`, `senate_cycles/`, `baseline_audit/`) |
| `digest-part-westminster-tables.md`, `digest-part-us.md` | the generated tables and the US section on their own |
| `gen_tables.py` | the script that produced the per-cell tables from the two report JSONs |

Per-fold report JSON structure, for further analysis: `variants[i].folds[j].evaluation.seat_totals[]`
(party, actual, central, mean, median, sd, low, high, covered, actual_percentile),
`.evaluation.leader_runner_z`, `.evaluation.reliability` (Brier, favourites, bins),
`.evaluation.aggregate_drift` (national and per-region vote drift), `.evaluation.residual_tails`,
`.fit.parameters`, `.fit.profiles[]` (one per ν, with every visited point),
`.fit.component_allocation[]`, `.fit_stability`; six-transition adds `variants[i].report_only_folds[]`.

## 7. Observations for the rethink

These are my readings of the numbers above, not statements in the commit.

1. **The 2024 miss is a bias in the central projection, not a shortage of spread.** With the actual
   2024 regional swings as input, the central projection gives Labour 333 (actual 411), Conservative
   223 (121), Liberal Democrats 52 (72), SNP 17 (9). The candidate's seat-total SD for Labour is 11 to
   14. A symmetric interval centred near 338 would need an SD of about 44 seats to reach 411, which
   would make the 2017 and 2019 intervals absurdly wide. The planner record adds that even λ = 1 gives
   Labour only 354.
2. **The 17/20 gate cannot be met without covering more of 2024.** 2015→2017 and 2017→2019 are 10/10
   everywhere and 2010→2015 tops out at 4/5 (SNP), so with 2024 at 1/5 the best seen is 15. Reaching
   17 needs two more of the five cells still missed (SNP 2015 and the four 2024 cells), so at least
   one more 2024 cell. The nearest are SNP 2024 (9 against a lower bound of 11) and SNP 2015 (56
   against 55); Labour and Conservative 2024 are 50 to 70 seats outside.
3. **More history tightened the model.** Adding 1997→2001 and 2005n→2010 to training cut the
   candidate's fitted cluster scale from 1.35-2.2 to about 1.03-1.11 and the λ scale from 0.30-0.44 to
   0.25-0.35, and the candidate lost a cell (2010→2015 Conservative, 330 against 298-329). In the
   four-transition contract the Gaussian cluster variants (V5, V6) fitted a cluster scale of exactly 0
   when 2024 was held out: the three earlier transitions alone gave them no cluster signal.
4. **The misses are directional.** In 2019n→2024 and in report-only 1997→2001 the winning party in a
   landslide gets more seats than uniform regional swing projects (Labour 411 against central 333 and
   402), and the loser fewer. In 2010→2015 the SNP's sweep is under-called. That pattern is what a
   zero-mean symmetric term cannot produce.
5. **λ is positive in all four database transitions** (0.2385, 0.4372, 0.1177, 0.5667; mean 0.34;
   `44dd8336:data/models/westminster/uncertainty_calibration_report.json`, `swing.pairs[].lambda`,
   identical on master), yet both production and the experiment centre λ at zero.
6. **Seat-level reliability shows the same thing.** In the 2024 fold 19 to 25 of about 315-345 seats
   called at 95% or more were lost (6-7%) and the Brier score is 0.30-0.32; in the other three gated
   folds it is 0 or 1 loss in about 370-445 and Brier 0.09-0.12. Report-only: 1997→2001 4 losses in
   about 385, 2005n→2010 7 in about 328 (Brier 0.14-0.15).
7. **Four of the 20 gate cells are Northern Ireland parties** (DUP three times, Sinn Féin once) with
   6 to 11 seats and near-fixed outcomes. They are always covered, so the gate is effectively 13 of
   the 16 Great Britain cells.
8. **A data question is parked in the method doc**: the database's 2010 Northern Ireland rows have no
   Conservative row and lack UUP votes in three seats, which also touches the existing 2010→2015
   transition.
9. **The fixture is reusable as it stands** for any new approach that wants pre-2010 seat-level
   transitions: it is self-validating and needs the database only for the 2010 side of 2005n→2010.
   Its loader and the `historical_pair()` entry point are gone from master and use the old import
   paths.
10. **US**: one Gaussian source-graph kernel for all three offices, with no fat tails, no regional
    block and no cross-office correlation; only the House ever had numeric scales and nothing was
    accepted or released. The four ungated US model fixes (section 4, part G) are absent from master
    as well, independent of any uncertainty decision.
