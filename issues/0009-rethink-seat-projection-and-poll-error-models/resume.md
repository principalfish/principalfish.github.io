# Resume point — read this first

## Where we are
Overnight run of 2026-12-27. `plan.md` is written (10 pieces), GitHub issue 92 is filed, and nothing is built: the app refused to start the builder from a scheduled message, so it waits as a card in the planner chat (task_83295f08, pieces 1 to 8, one-shot). Progress and every decision are in [overnight-briefing.md](overnight-briefing.md).
State checks: `python3 ~/.claude/lib/planner.py meta 0009` shows `planned` or `building` and `gh_issue` 92; `git log --oneline master..<meta.branch>` lists the pieces done.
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
Start the builder? Phil has already asked for it (his words are in `decisions.md`); the app needs his click on the card, or his words in the chat, then `start_session` with only the `proposal_id`. Later decisions for him are in `overnight-briefing.md` under "Needs Phil".

## What the next session does
1. If the builder is not running (`list_sessions`, linked), start it on Phil's word. Once it runs, `planner.py track` its session.
2. Relay for it through piece 8, logging each implementation decision in `overnight-briefing.md`.
3. Stop before piece 9 (live) and piece 10 (optional): both need Phil.
4. Brief Phil in full from `overnight-briefing.md` when he asks.

## Don't
- Don't write to the live database, run importers, models or exports, or commit to `master`. Open the database read-only only.
- Don't edit issues 0003 or 0004, their branches or GitHub issue 78.
- Don't rely on the scratch folder: a reboot can clear it. The scripts and notes are in `analysis/`; the data files they read are not stored, and `analysis/README.md` says how to rebuild them.
- Don't plan Holyrood or US work in this issue.
- Don't cut the build branch from the old 0003 or 0004 branches.
