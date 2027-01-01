# Resume point — read this first

## Where we are
All sixteen pieces are committed and pushed (last `f80156b5`), live steps L1 to L9 are done, and draft PR 98 passes its checks. Review 01 is done (`reviews/01-2027-01-01.md`) and its fixes are committed and pushed (`8d35ef3f`). Westminster's report is not yet regenerated.

## How it got here — decisions already answered, in order
1. 2026-12-28 — What the site shows → forecast with ranges, and a poll tracker
2. 2026-12-28 — Repair stored polls first → no; fix the importer, import this cycle's polls
3. 2026-12-28 — Others → left out of list seats
4. 2026-12-28 — Seat rule → "try" what issue 92 merged; done, see `analysis/trial-of-issue-92.md`
5. 2026-12-28 — Window → longer than 60 days, a config setting; polls before the last election never count; map shading yes; match Westminster wherever possible
6. 2026-12-28 — Seat rule → Westminster's; repair the stored 2021 to 2026 polls, to test on 2026
7. 2026-12-28 — Issue and plan → approved as drafted
8. 2026-12-28 — Start piece 1 → "Start piece 1"
9. 2026-12-28 — Piece 1's two small findings → "Fix both, then commit"
10. 2026-12-28 — Start piece 2, with its four recommendations → "Start piece 2"
11. 2026-12-28 — Piece 2's two findings, with the stricter removal rule → "Fix both, then commit"
9. 2026-12-28 — Piece 1's diff → "Fix both, then commit" (no second approval unless the re-check finds something new)
10. 2026-12-28 — Piece 2 and its four choices → "Start piece 2" (recommendations accepted; in `decisions.md`)
- 2026-12-28 — Piece 2's diff → "Fix both, then commit" (stricter removal guard and the missing test; no second approval unless the re-check finds something new)
- 2026-12-29 — Live step L1 → "Run the repair" (this step only; not L2, a model run, an export or piece 3)
- 2026-12-30 — Start piece 11, ranges by ballot → "ok go ahead" (this piece only; no live steps)
- 2026-12-30 — Piece 11 after the manual review → "Pages fine, commit" (one long comment line re-wrapped first)
- 2026-12-30 — PR 99 is merged (`95fc4eef`) → "elections are now merged, so merge in master next"
- 2026-12-30 — Choropleth legend beside the region key, and starting piece 12 → "loks good approve continue" (this piece only; no live steps)

## The pending decision (exact)
Commit and push the review 01 fixes (asked 2027-01-01). 14 files, uncommitted in the worktree; the planner read the diff and ran the 450 tests in the six changed test files (all pass); the builder's `check.sh` passed (9,004 pytest, 1,879 Vitest). Message: `fix(<slug>): review fixes — poll label, not-standing note, tests` (full text in the builder's request and its scratchpad). One low finding still stands: the importer writes the "(Holyrood list)" label and the model matches it again, linked only by a comment; builder and planner both recommend accepting it. The builder's request couldn't be delivered here, so the planner read it in the builder's chat; the user may also answer there.

## Next
1. Phil approves the fixes; the builder commits and pushes.
2. Regenerate Westminster's `uncertainty_validation_report.json` (own go-ahead). Rehearsed: 83 seconds, no result changes, only four source hashes, the numpy version and the report hash. From `data/` in the worktree: `./election_data/bin/python models/westminster/validate_westminster_uncertainty.py --database <the builder's scratch copy, scratchpad/wv/elections.db>`.
3. Ask Phil about deleting the backup folders `~/dbs/elections-before-l1`, `-l2`, `-l3`, `-l5`, `-l6`, `-l8`.
4. `planner.py cost <slug> --save`, then `/publish`. Phil merges.
5. Offer as later work: the stale paragraph in `data/docs/westminster-uncertainty.md` (12/20 against the report's 14/20), and the three Holyrood faults in `todo.md`.

L1 was run 2026-12-29 07:53 and checked read-only by the planner: 288 polls from the 2026 page, 29 with corrected figures, 286 sample sizes filled, 669 and 798 gone, no other table changed. Backup: `~/dbs/elections-before-l1/` (archive plus a plain copy, about 840 MB); keep until piece 6 has used the repaired polls, then ask Phil before deleting. Undo restores the whole database: `ELECTIONS_ARCHIVE_DIR=~/dbs/elections-before-l1 ./election_data/bin/python scripts/backup_db.py restore`, but it would also lose anything written since.

At piece 14's (go live) manual review, remind Phil to check Hanretty's credit under the map (asked for on 2026-12-29). It first reaches the live page with the L4 export; piece 10's review copy shows it too.

## Don't
- Write to the live database, or start a builder, without Phil's go-ahead.
- Touch issue 0010 (GitHub 95) or its part of `todo.md`: another chat owns it.
