# Resume point — read this first

## Where we are
Issue 0009 is `investigating`. Stage 1 ([overview.md](overview.md)) and stage 2 ([direction.md](direction.md)) are written, saved and posted in the planner chat on 2026-12-26. Phil agreed the Westminster direction on 2026-12-26. The issue is now Westminster only; Holyrood and the US are later issues, parked in the planner branch's `todo.md`. The chat is stopped waiting for his go-ahead on the full ledger (see below). There is no `issue.md`, `plan.md`, GitHub issue, build branch or builder, by instruction, until Phil agrees the direction.
State checks: `python3 ~/.claude/lib/planner.py meta 0009` shows state `investigating`; branch `rethink-seat-projection-and-poll-error-models` does not exist yet (`git branch --list 'rethink-seat*'` prints nothing); `master` is untouched by this issue.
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
None from the discussion: Phil said "Go ahead" on the full ledger on 2026-12-26, then added that every stored modelled prediction must be regenerated, overwriting the existing ones. The planner chat is writing `issue.md` and `plan.md`. Still to ask Phil: approval of the issue text before the GitHub issue is created, and which `Manual review:` lines to keep.

## What the next session does
1. Read `decisions.md`, then `direction.md` sections "Short answers", 7 and 10.
2. Record Phil's answers in `decisions.md` (Settled, with date) and save.
3. Keep asking, one to four questions a turn, until Open is empty; then present the ledger and ask if anything is missing.
4. Only then write `issue.md` and `plan.md`, create the GitHub issue and offer to start the builder, as the planner skill describes.

## Don't
- Don't write to the live database, run importers, models or exports, or commit to `master`. Open the database read-only only.
- Don't edit issues 0003 or 0004, their branches or GitHub issue 78.
- Don't rely on the scratch folder: a reboot can clear it. The scripts and notes are in `analysis/`; the data files they read are not stored, and `analysis/README.md` says how to rebuild them.
- Don't plan Holyrood or US work in this issue.
- Don't cut the build branch from the old 0003 or 0004 branches.
