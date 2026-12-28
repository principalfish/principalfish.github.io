# Resume point — read this first

## Where we are
Pieces 1 to 8, 11, 12 and 13 are built, reviewed, committed and pushed on `claude/hopeful-hofstadter-a3a35d` (last commit `3a93cc6c`, 2026-12-28). The builder has stopped before piece 9 (live) and piece 10 (optional); both need Phil. Nothing has been written to the live database.
State checks: `python3 ~/.claude/lib/planner.py meta 0009` shows `review`; `git log --oneline master..claude/hopeful-hofstadter-a3a35d` lists the pieces.
If anything differs, stop and tell the user.

## How it got here — decisions already answered, in order
1. 2026-12-26 — Resume 0003/0004 or start again? → Start again as one fresh issue covering Westminster and the US; new branch from `master` when building starts (Phil, via the Orchestrator chat).
2. 2026-12-26 — How to run it? → Two stages: overview of the problems, then a deep dive on fixing them; no plan or builder until the direction is agreed (brief).
3. 2026-12-26 — Phil, mid-stage 2: consider how the model would have done on elections other than 2024 → done: ten election pairs 1983 to 2024, and end-to-end runs on the site's own 2017, 2019 and 2024 campaign polls.
4. 2026-12-26 — Does Phil agree the Westminster direction in `direction.md` section 7? → Yes ("i liek this direction"). He then asked whether it affects the uncertainty calculations; answered in the chat: yes, the swing-type draw changes, the other error terms stay.
5. 2026-12-26 — Phil: "can we apply this to westminster and holyrood at the same time?" → tested and answered: partly. The rule does not help at Holyrood; the input repairs do.
6. 2026-12-26 — Phil: one parliament at a time, as three issues: Westminster (this one), then Holyrood, then the US; hold the Holyrood analysis → recorded; the other two are in `todo.md`; the issue is retitled.
7. 2026-12-26 — Nowcast or forecast? → Stay a nowcast (Phil).
8. 2026-12-26 — Save the analysis? → Scripts and notes saved to `analysis/`; data files left out (Phil).
9. 2026-12-26 — What does the page lead with? → The map count, with ranges shown prominently and always; the old tickbox goes; a tickbox for map shading is a maybe, decided at the end (Phil).
10. 2026-12-26 — The success test? → Two pass marks and one report (Phil: "Yes, two pass marks").
11. 2026-12-26 — Is the ledger complete? → "Go ahead" (Phil). He added: regenerate every stored modelled prediction, overwriting the existing ones, as a live step.

## The pending decision (exact)
The model is final for this issue: Phil said "Leave them out" of the shared contest error (2026-12-28). Research is in `analysis/research/`. Code is complete at `3a93cc6c`, CI passed.
Piece 9, stage 1 is done (2026-12-28, Phil: "go ahead"). Nothing was written to the live database.
- The newest archive already matched the live database. Separate copy: `/home/philiph/dbs/elections-before-rerun-2026-12-28/elections-2026-12-23-090249.db.gz` (sha256 starts `25cf5520`).
- Restore tried on a scratch copy with `backup.restore_latest(db_path=<scratch>, archive_dir=<that folder>)`: every table the same as live, `integrity_check` ok. To go back for real: stop the console, same call with `db_path` the live database.
- Fresh dry run: `analysis/piece9-dry-run.txt`, readable page `analysis/piece9-repair-list.md`. Same as 2026-12-27: 198 to repair, 4 to remove.
With Phil: read the list, then the go-ahead for stage 2 (`repair_westminster_polls.py --database <live> --apply`, run from the build worktree's `data/`). The rerun needs its own go-ahead after that.
Phil is away from the desktop machine, so the builder session and the app's own tools are out of reach; builder work runs as subagents of the planner chat, in the builder's worktree. Tell the old builder it was taken over before it does anything else.

## What the next session does
1. On a yes, apply the repairs; then a dry run should list nothing, and counts outside Westminster polls should be unchanged.
2. The rest of piece 9 as `plan.md` has it, each step on Phil's go-ahead at the time.
3. Piece 10 (map shading): ask Phil yes or no.
4. `/publish`, then Phil merges.

## Don't
- Don't write to the live database, run importers, models or exports, or commit to `master`. Open the database read-only only.
- Don't edit issues 0003 or 0004, their branches or GitHub issue 78.
- Don't rely on the scratch folder: a reboot can clear it. The scripts and notes are in `analysis/`; the data files they read are not stored, and `analysis/README.md` says how to rebuild them.
- Don't plan Holyrood or US work in this issue.
- Don't cut the build branch from the old 0003 or 0004 branches.
