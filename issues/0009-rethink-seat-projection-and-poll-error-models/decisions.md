# Decisions: Rethink how the Westminster and US forecasts project seats and model polling error

Brief (Phil, 2026-12-26, relayed by the Orchestrator chat): "issues 3 and 4 are very out of date i feel. i think want to start them again, give a separate fable planner investigate an overview of the problems then tell it to take a deep dive look on how to go about fixing it. look at the following: is the original region based approach wrong? assess other models. but also anything else judged to be relevant ... i want a fresh issue / branch to work with for this"

## Settled
- This is a fresh issue. It does not resume 0003 or 0004, which the Orchestrator chat marks as dropped; they are read here for background only and not edited. (Phil, 2026-12-26)
- It covers both Westminster and the US: how polls become seats, and how polling error is modelled. (Phil, 2026-12-26)
- The build branch is new and cut from `master` when building starts, not from the 0003 or 0004 branches. (Phil, 2026-12-26)
- The work runs in two stages: an overview of the problems, then a deep dive on fixing them. The deep dive must answer whether the region-based approach is wrong and must assess other models. (Phil, 2026-12-26)
- No `issue.md`, `plan.md`, GitHub issue or builder until Phil has agreed the direction. (Brief, 2026-12-26)

## Open
- Is Westminster's region-based swing the wrong approach? To be tested against past elections, not assumed either way.
- Which alternative models are credible and practical here, for the UK and the US: the data each needs and how it has performed.
- How polling error should be modelled for each, and how to judge whether a model is good enough. The choices 0003 called settled, such as the 17-of-20 coverage gate and the landslide term, are open again and are kept only if justified afresh.
- What else affects the published forecasts enough to belong in this issue.

## Assumed
- Investigation reads the live database read-only and keeps analysis scripts out of the repo. No imports, model reruns, exports or publication without Phil's go-ahead at the time. (Brief)
- The findings in the 0001, 0003 and 0004 records are leads to re-check against current code and data, not facts. (Brief)
- Holyrood's model is in scope only as a comparison, unless the overview shows it shares the same problems. (Planner default, not raised with Phil)
