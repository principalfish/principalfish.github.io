# Piece 5 live steps (all five approved by Phil on 2026-12-29: "Yes, run all five")

All from the builder's worktree `data/` folder, on `~/dbs/elections.db`. They run after the three small fixes are checked. A rerun after a failure, or the undo, needs a new go-ahead.

1. Backup: `./election_data/bin/python scripts/backup_db.py`. About 20 s, about 153 MB. It skips the archive if nothing changed since the last one. Copy the newest archive into a new folder, `~/dbs/elections-before-1997-2005-import/`, so it can't be pruned (only 30 archives are kept, and there are 30 now).
2. `./election_data/bin/python importers/seed/import_parties.py --skip-existing`: 5 party rows, seconds. Preview with `--dry-run` (writes nothing here: the live database already has every table).
3. `./election_data/bin/python importers/results/westminster/import_topojson.py --skip-existing`: 2 maps, 24 regions, 1,305 seats, under a minute (estimate). No preview. If it stops part way, rerun with `--refresh`, not `--skip-existing`, which would skip a half-built map (checked read-only: every seat and region name for maps 1 and 2 is already live, so it adds nothing to them).
4. `./election_data/bin/python importers/results/westminster/import_general_elections.py --only-year 1997 --only-year 2001 --only-year 2005`: 3 elections, 9,696 votes, about 3 minutes. Preview with `--dry-run` (writes nothing; needs step 3 done). If it stops part way, rerun with `--refresh`.
   Then, before step 5, a worktree edit with no database: add `mapModes` entries for the two new map ids (read back read-only) to `map-modes-shell.json`. Without them the new maps don't draw.
5. Export into the worktree: `./election_data/bin/python export/export_elections.py --sections westminster --content results,metadata`. Seconds. Undo with git. It also moves the EU referendum between 2017 and 2015, copies `creditsUrl` into the manifest and adds the five parties to the page's party list.

Undo for 2 to 4: not `backup_db.py restore`, which takes the newest archive, and the hourly job may have archived the import by then. Stop all writers, unzip the copy from step 1 to a new file, run `PRAGMA integrity_check`, move `elections.db` and its `-wal` and `-shm` aside, move the copy in. Anything written after the backup is lost.

Not during 1 to 4: console saves, model runs, poll imports, a restore, or the issue 97 chat's database writes.

After the import and until the merge: no full export, no Westminster `results` export and no by-election save (it runs a full export) from a checkout without this branch. Those would draw 1997 to 2005 on the 2010 shapes. The daily Westminster model run writes only the forecast files, so it is safe.

Planner's read-only checks, 2026-12-29: the five parties are missing from the live database, its highest map id is 25, and the three inputs hold 9,696 votes. Again before asking for the go-ahead: no 1997, 2001 or 2005 general election is stored, maps 1 and 2 have 650 seats each, and no console, import, model run or export was running.

## Planner's check afterwards

All five steps ran once. Checked read-only by the planner: 5 parties (ids 25 to 29), maps 26 (659 seats) and 27 (646), 24 regions, 3 elections (ids 107285 to 107287), 9,696 votes; winners match the published totals; no other table's row count changed. The safety copy, `~/dbs/elections-before-1997-2005-import/`, unpacks cleanly and matches the live database as it was before the import. The export changed only the new files, the manifest and 2010's comparison.

The export rule above is now in force, until the PR is merged.

## Run record, 2026-12-29 (all five done, each once)

Nothing else held the database open. 1: the script made no new archive (unchanged since
`elections-2026-12-29-080518.db.gz`); that one is copied into
`~/dbs/elections-before-1997-2005-import/`, `gzip -t` OK, same SHA-256. 2: five parties
created, none updated. 3: maps 26 (1997, 659 seats) and 27 (2005, 646 seats), 12 regions
each. 4: elections 107285 to 107287, 9,696 votes. 5: the export's diff is the two maps,
three result files and `map-modes.json` (three elections, 2010 totals-only against 2005,
referendum moved, `creditsUrl`, five parties); no other file changed.
