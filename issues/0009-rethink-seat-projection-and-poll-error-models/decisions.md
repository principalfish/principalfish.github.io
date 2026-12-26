# Decisions: Rethink how the Westminster forecast projects seats and models polling error

Brief (Phil, 2026-12-26, relayed by the Orchestrator chat): "issues 3 and 4 are very out of date i feel. i think want to start them again, give a separate fable planner investigate an overview of the problems then tell it to take a deep dive look on how to go about fixing it. look at the following: is the original region based approach wrong? assess other models. but also anything else judged to be relevant ... i want a fresh issue / branch to work with for this"

## Settled
- This is a fresh issue. It does not resume 0003 or 0004, which the Orchestrator chat marks as dropped; they are read here for background only and not edited. (Phil, 2026-12-26)
- It started as covering both Westminster and the US: how polls become seats, and how polling error is modelled. (Phil, 2026-12-26; narrowed to Westminster later the same day, below)
- The build branch is new and cut from `master` when building starts, not from the 0003 or 0004 branches. (Phil, 2026-12-26)
- The work runs in two stages: an overview of the problems, then a deep dive on fixing them. The deep dive must answer whether the region-based approach is wrong and must assess other models. (Phil, 2026-12-26)
- No `issue.md`, `plan.md`, GitHub issue or builder until Phil has agreed the direction. (Brief, 2026-12-26)
- Every finding is tested on elections other than 2024 as well, and reported with and without it. (Phil, 2026-12-26: "its worth considering how well the model would have done on previous elections other than 2024")
- **The Westminster direction is agreed** as [direction.md](direction.md) section 7 sets it out: keep regional swing and correct its flattening; a falling party loses partly in proportion to its strength, more the bigger its fall, and a rising party gains flat; swing-type uncertainty drawn per party and centred on the evidence; repair the poll average. (Phil, 2026-12-26: "i liek this direction", after asking for it to be explained simply)
- **One parliament at a time, as three issues.** This issue is Westminster only. Holyrood (uncertainty, poll fixes, its own direction) and the US (uncertainty, its own direction) are separate later issues, in that order, and are listed in the planner branch's `todo.md`. The Holyrood analysis in [direction.md](direction.md) section 12 is held, not agreed. (Phil, 2026-12-26: "lets just do this one parliament at a time, hold this holyrood analysis for now ... we'll do 3 issues")

## Open
Stage 2 ([direction.md](direction.md)) answered the four questions this ledger opened with, and Phil has agreed the Westminster direction. What is left is for Phil to decide:

1. **What the page leads with.** The central map and the simulation disagree (Reform 41 against a median of 69 on 2026-12-22). Options: central projection with ranges shown by default (recommended), the simulation's expected seats as the headline, or today's opt-in tickbox. This revisits the earlier choice to put uncertainty behind a tickbox.
2. **Nowcast or forecast.** Recommended: stay a nowcast ("if an election were held today"), clearly labelled.
3. **The success test.** Recommended: replace the 17-of-20 gate with three reported tests: ten election pairs given the actual votes, with and without the two landslides; end-to-end accuracy and coverage on elections with campaign polls; and each election held out.
4. **Keeping the analysis.** The scripts and data files are in a scratch folder a reboot can clear. Recommended: save them into this issue's folder on the planner branch.

## Assumed
- Investigation reads the live database read-only and keeps analysis scripts out of the repo. No imports, model reruns, exports or publication without Phil's go-ahead at the time. (Brief)
- The findings in the 0001, 0003 and 0004 records are leads to re-check against current code and data, not facts. (Brief)
- Holyrood was assumed to be a comparison only; Phil has since made it its own later issue. (Planner default, superseded 2026-12-26)
- The 0003 choices that were reopened (the 17-of-20 gate, the landslide term) are not carried forward: stage 2 found the gate tested the votes-to-seats step alone, and no added error term moved the centre. Pending Phil's answer to Open 3. (Planner, from stage 2)
