# Resume point — read this first

## Where we are
Pieces 1 to 8, 11, 12 and 13 are built, reviewed, committed and pushed on `claude/hopeful-hofstadter-a3a35d` (last commit `3a93cc6c`, 2026-12-28). The builder has stopped before piece 9 (live) and piece 10 (optional); both need Phil. The poll repairs were applied to the live database on 2026-12-28; the stored predictions were all rerun the same day.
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
Piece 9, stage 1 is done (2026-12-28, Phil: "go ahead").
- The newest archive already matched the live database. Separate copy: `/home/philiph/dbs/elections-before-rerun-2026-12-28/elections-2026-12-23-090249.db.gz` (sha256 starts `25cf5520`).
- Restore tried on a scratch copy with `backup.restore_latest(db_path=<scratch>, archive_dir=<that folder>)`: every table the same as live, `integrity_check` ok. To go back for real: stop the console, same call with `db_path` the live database.
- Fresh dry run: `analysis/piece9-dry-run.txt`, readable page `analysis/piece9-repair-list.md`. Same as 2026-12-27: 198 to repair, 4 to remove.
Stage 2 is done (2026-12-28 12:19, Phil: "Apply them"): 198 polls repaired, 4 removed.
- What was applied matched the approved list line for line. A fresh dry run has nothing left to do; `integrity_check` ok; no foreign key problems or orphan rows.
- Against a full snapshot taken just before: only `polls` (1,794 to 1,790), `poll_rows` (43,210 to 43,534) and `poll_bases` (3,482 to 3,782) changed, only for the 202 listed polls, all on map 2 (Westminster). Every other table is identical, `votes` and `model_uncertainty` included. Comparison script: `analysis/piece9-compare.py`.
- The separate copy above is from before the repair. The repaired database is archived as `elections-2026-12-28-123259.db.gz`, with a separate copy in `after-repair/` inside that folder.
Stage 3 is done (2026-12-28, 12:33 to 18:19, Phil: "Start it now"): 901 dates, 0 failed, acceptance checks pass. Before-and-after table for Phil: `analysis/piece9-before-after.md`. Latest date, Labour 335 → 306: 335 → 316 from the model, 316 → 306 from the poll repairs. Of Labour's 29 lost seats, 18 are in Scotland.
Stage 4 and the export are done (2026-12-28, Phil: "go ahead with the report and export"). Four files changed: `data/models/westminster/uncertainty_validation_report.json` (past seat totals inside the range 12 → 14 of 20) and, in `electionmaps/data/results/`, `model_output_trends.json`, `prediction-simulation.json`, `prediction-uncertainty.json`. No US, Holyrood or past-election file changed. Committed and pushed as `02fa219b` (Phil: "Commit and push"). He has not seen the page in a browser. Piece 14 (poll tracker, `plan.md`) is being built by a subagent of this chat.
- Script, log and process id: `rerun.sh`, `rerun.log`, `rerun.pid` in `/home/philiph/dbs/elections-before-rerun-2026-12-28/`. One core, low priority, because Phil's planet survey shares the machine.
- It leaves out `--continue-on-error`, so it stops itself at the first failed date. The log ends with `EXIT 0` when all is well.
- New config hash `05ef123ef35a57df`, kernel `pf-westminster-mc-v3`. If it was killed, find the first date with another hash and run `rerun.sh <that date>`.
- It also rewrites `model_output_trends.json` and its meta file in the build worktree at the end; those are committed only in stage 5.
Phil is away from the desktop machine, so the builder session and the app's own tools are out of reach; builder work runs as subagents of the planner chat, in the builder's worktree. Tell the old builder it was taken over before it does anything else.

## What the next session does
14 pieces are committed and pushed (last: `bb192df2`). All uncommitted work below is reviewed and passes every check, waiting for Phil's yes to commit: the numpy 2.6.0 type fix (CI is red without it), piece 15, and the tracker's four radios with the latest poll line and Beta line changes. The bug review of the whole Predict page is in `analysis/predict-page-audit.md`; Phil has yet to pick which to fix. Under way in the build worktree, uncommitted: the footer's Beta line removed (Phil: "Can go"), and piece 15 (`plan.md`), each to be its own commit on Phil's yes. Then:
1. `/publish 0009`: write `pr.md`, Phil approves the text.
2. Phil looks at the page in a real browser, then merges.
3. After the merge: poll imports from the main checkout are safe again (the importer fixes are on the branch until then).

## Don't
- Beyond the stage Phil has just approved, don't write to the live database, run importers, models or exports, or commit to `master`. Open the database read-only only.
- Don't edit issues 0003 or 0004, their branches or GitHub issue 78.
- Don't rely on the scratch folder: a reboot can clear it. The scripts and notes are in `analysis/`; the data files they read are not stored, and `analysis/README.md` says how to rebuild them.
- Don't plan Holyrood or US work in this issue.
- Don't cut the build branch from the old 0003 or 0004 branches.
