# Piece 7 live steps (none run; each needs Phil's own go-ahead)

All from the builder's worktree `data/` folder, on `~/dbs/elections.db`. Rehearsed on 2026-12-29
on a scratch copy of the live database (steps 2 to 5 and both database undo commands).

1. Backup (about 30 s; writes only archives):
   `./election_data/bin/python scripts/backup_db.py`
   `mkdir -p ~/dbs/elections-before-1992-import && cp "$(ls -t ~/dbs/elections/elections-*.db.gz | head -1)" ~/dbs/elections-before-1992-import/`
2. 1992 map (6 s; one map, 12 regions, 651 seats; rerun with `--refresh` if it stops part way):
   `./election_data/bin/python importers/results/westminster/import_topojson.py --skip-existing`
3. 1992 election (17 s; 1 election, 2,749 votes; rerun with `--refresh` if it stops part way):
   `./election_data/bin/python importers/results/westminster/import_general_elections.py --only-year 1992 --dry-run`
   `./election_data/bin/python importers/results/westminster/import_general_elections.py --only-year 1992`
4. Credit lines (1 s; `source_note` on rows 1, 2, 3, 4, 5 and 2522, nothing else):
   `./election_data/bin/python importers/results/westminster/import_general_elections.py --only-year 2010 2015 2017 2019 2024 --notes-only --dry-run`
   then the same without `--dry-run`
5. Worktree only: copy `map-modes.json` and `map-modes-shell.json` aside, add the new map's id (28
   in the rehearsal) to `mapModes` in the shell as `{"name": "westminster-1992"}`, then
   `./election_data/bin/python export/export_elections.py --sections westminster --content results,metadata`
   (3 s; the 1992 map and results, and the manifest).

Undo 4:
`./election_data/bin/python -c 'import sqlite3; c=sqlite3.connect("/home/philiph/dbs/elections.db"); c.execute("update elections set source_note=null where id in (1,2,3,4,5,2522)"); c.commit()'`

Undo 2 and 3 (one transaction; finds the rows by name):

```
./election_data/bin/python - <<'PY'
import sqlite3
db = sqlite3.connect("/home/philiph/dbs/elections.db")
db.execute("PRAGMA foreign_keys=ON")
with db:
    election = db.execute("select id from elections where name='1992 General Election'").fetchone()
    if election:
        db.execute("delete from votes where election_id=?", election)
        db.execute("delete from elections where id=?", election)
    map_row = db.execute("select id from maps where name='UK Constituencies 1992'").fetchone()
    if map_row:
        db.execute("delete from seats where map_id=?", map_row)
        db.execute("delete from regions where map_id=?", map_row)
        db.execute("delete from maps where id=?", map_row)
print("removed: election", election, "map", map_row)
PY
```

Undo 5: copy the two files back and delete `maps/map-28.topo.json` and
`results/uk-general-1992.json`.

Not during 1 to 4: console saves, model runs, poll imports, a restore.

## Run record, 2026-12-29 (all five done, each once; Phil: "Yes, run all five")

No process held the database open. Counts before: elections 1814, votes 8,225,247, seats 4,274,
maps 11, regions 109, parties 29. After: 1815, 8,227,996, 4,925, 12, 121, 29.

1. The script made no new archive (unchanged since `elections-2026-12-29-180626.db.gz`); that one is
   copied into `~/dbs/elections-before-1992-import/`, `gzip -t` OK, and its unpacked copy passed
   `integrity_check` with the same row counts as live.
2. Map 28, 12 regions, 651 seats.
3. Dry run as rehearsed; election 107288, 2,749 votes.
4. Dry run as rehearsed; six notes written.
5. Exported. The diff is map 28, `uk-general-1992.json`, the manifest (1992, seven notes, 1997
   against 1992) and the shell's new `mapModes` entry; no other result file changed.
