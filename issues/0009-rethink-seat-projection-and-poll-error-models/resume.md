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
None. On 2026-12-26 at about 21:40 Phil delegated the rest overnight (his words are in `decisions.md`, last Settled entry). A one-shot scheduled prompt in the planner chat fires at 01:02 on 2026-12-27; it lives only in that session, so it is lost if the app closes or the machine sleeps. If it did not fire, do the steps below when Phil next says continue.

## What the next session does
1. Map the Westminster code the plan touches, read-only.
2. Write `plan.md`, making the planning decisions and logging each in `overnight-briefing.md` (this folder) and in `decisions.md`, marked as delegated. Include the live step that regenerates every stored prediction (Phil's go-ahead and a backup at the time) and a last optional piece for map shading.
3. File the GitHub issue from `issue.md`, add the `## Plan` checklist, set the state to planned.
4. Start the builder (new branch from `master`, `--one-shot`) and relay for it through as many pieces as it can do, logging every implementation decision in `overnight-briefing.md`.
5. Stop before any live step, and pause on anything really breaking.
6. Brief Phil in full from `overnight-briefing.md` when he asks.

## Don't
- Don't write to the live database, run importers, models or exports, or commit to `master`. Open the database read-only only.
- Don't edit issues 0003 or 0004, their branches or GitHub issue 78.
- Don't rely on the scratch folder: a reboot can clear it. The scripts and notes are in `analysis/`; the data files they read are not stored, and `analysis/README.md` says how to rebuild them.
- Don't plan Holyrood or US work in this issue.
- Don't cut the build branch from the old 0003 or 0004 branches.
