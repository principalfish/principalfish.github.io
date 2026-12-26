# Resume point — read this first

## Where we are
Issue 0009 is `investigating`. Stage 1 ([overview.md](overview.md)) and stage 2 ([direction.md](direction.md)) are written, saved and posted in the planner chat on 2026-12-26. Phil agreed the Westminster direction on 2026-12-26. The chat is stopped waiting for his answers to the six decisions in `decisions.md` under Open. There is no `issue.md`, `plan.md`, GitHub issue, build branch or builder, by instruction, until Phil agrees the direction.
State checks: `python3 ~/.claude/lib/planner.py meta 0009` shows state `investigating`; branch `rethink-seat-projection-and-poll-error-models` does not exist yet (`git branch --list 'rethink-seat*'` prints nothing); `master` is untouched by this issue.
If anything differs, stop and tell the user.

## How it got here — decisions already answered, in order
1. 2026-12-26 — Resume 0003/0004 or start again? → Start again as one fresh issue covering Westminster and the US; new branch from `master` when building starts (Phil, via the Orchestrator chat).
2. 2026-12-26 — How to run it? → Two stages: overview of the problems, then a deep dive on fixing them; no plan or builder until the direction is agreed (brief).
3. 2026-12-26 — Phil, mid-stage 2: consider how the model would have done on elections other than 2024 → done: ten election pairs 1983 to 2024, and end-to-end runs on the site's own 2017, 2019 and 2024 campaign polls.
4. 2026-12-26 — Does Phil agree the Westminster direction in `direction.md` section 7? → Yes ("i liek this direction"). He then asked whether it affects the uncertainty calculations; answered in the chat: yes, the swing-type draw changes, the other error terms stay.
5. 2026-12-26 — Phil: "can we apply this to westminster and holyrood at the same time?" → tested and answered: partly. The rule does not help at Holyrood; the input repairs do. Scope is the pending decision below.

## The pending decision (exact)
Asked in the chat on 2026-12-26, after Phil asked whether the direction can be applied to Holyrood at the same time: should Holyrood keep the flat rule and get only the poll-import fix and repaired polls in this issue (recommended, see `direction.md` section 12), have the new rule applied anyway, or be left out? Five more are listed in `decisions.md` under Open, each with a recommendation: what the page leads with, US scope and order, nowcast or forecast, the success test, and saving the analysis files.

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
