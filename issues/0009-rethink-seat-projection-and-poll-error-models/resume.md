# Resume point — read this first

Draft PR #93 has its final description (Phil, 2026-12-28: "Yes, use it"). All 16 pieces are on `claude/hopeful-hofstadter-a3a35d` at `966f4dd6`, and hosted CI passed. Phil is checking the pages in a browser; marking the PR ready and merging are Phil's.

- Until the merge, no poll imports from the main checkout: its importers still have the faults this branch fixes.
- After the merge: offer the cleanup (`planner.py cleanup 0009`). The old builder session (`local_e307292a-bbd5-41ad-a9c1-a17c7436eba1`) was taken over by the planner chat and has not been told.
- Database copies from the repair are in `/home/philiph/dbs/elections-before-rerun-2026-12-28/`; ask Phil before deleting them.
- Don't write to the live database, run importers, models or exports, or commit to `master` without Phil's go-ahead at the time.
