# Resume point — read this first

## Where we are
Issue 0009 is `investigating`. Stage 1 ([overview.md](overview.md)) and stage 2 ([direction.md](direction.md)) are written, saved and posted in the planner chat on 2026-12-26. The chat is stopped waiting for Phil to answer the six decisions in `decisions.md` under Open. There is no `issue.md`, `plan.md`, GitHub issue, build branch or builder, by instruction, until Phil agrees the direction.
State checks: `python3 ~/.claude/lib/planner.py meta 0009` shows state `investigating`; branch `rethink-seat-projection-and-poll-error-models` does not exist yet (`git branch --list 'rethink-seat*'` prints nothing); `master` is untouched by this issue.
If anything differs, stop and tell the user.

## How it got here — decisions already answered, in order
1. 2026-12-26 — Resume 0003/0004 or start again? → Start again as one fresh issue covering Westminster and the US; new branch from `master` when building starts (Phil, via the Orchestrator chat).
2. 2026-12-26 — How to run it? → Two stages: overview of the problems, then a deep dive on fixing them; no plan or builder until the direction is agreed (brief).
3. 2026-12-26 — Phil, mid-stage 2: consider how the model would have done on elections other than 2024 → done: ten election pairs 1983 to 2024, and end-to-end runs on the site's own 2017, 2019 and 2024 campaign polls.

## The pending decision (exact)
The first of six, asked in the chat: does Phil agree the Westminster direction in `direction.md` section 7 (keep regional swing and correct its flattening; falling parties lose partly in proportion, more the bigger the fall; per-party swing-type uncertainty; repair the poll average; judge it end to end), or prefer to keep the flat rule and fix only inputs and display, or go further? Recommendation: section 7 as written. The other five (headline figure, US scope and order, nowcast or forecast, the success test, saving the analysis files) are listed in `decisions.md`, each with a recommendation.

## What the next session does
1. Read `decisions.md`, then `direction.md` sections "Short answers", 7 and 10.
2. Record Phil's answers in `decisions.md` (Settled, with date) and save.
3. Keep asking, one to four questions a turn, until Open is empty; then present the ledger and ask if anything is missing.
4. Only then write `issue.md` and `plan.md`, create the GitHub issue and offer to start the builder, as the planner skill describes.

## Don't
- Don't write to the live database, run importers, models or exports, or commit to `master`. Open the database read-only only.
- Don't edit issues 0003 or 0004, their branches or GitHub issue 78.
- Don't treat the scratch analysis as durable: it is under `/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad` and a reboot can clear it. `direction.md` has every number that matters and its appendix lists the scripts.
- Don't cut the build branch from the old 0003 or 0004 branches.
