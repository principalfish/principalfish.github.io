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
- **It stays a nowcast**: "if an election were held today", labelled clearly. No drift to polling day is modelled. (Phil, 2026-12-26)
- **The analysis scripts and research notes are saved** in this issue's [analysis](analysis/README.md) folder. Third-party data files are left out; the README says how to rebuild them. (Phil, 2026-12-26)
- **The page leads with the map count, with each party's range shown prominently beside it**, for example "Labour 330 · 260 to 355". The ranges are always shown and the "Show with modelled uncertainty" tickbox is removed. (Phil, 2026-12-26: "lead with map count. display ranges prominently ... remove the tickbox")
- **Shading the map by how sure each seat is: decided at the end.** A new tickbox to show shading is a maybe. The plan keeps it as a last, optional piece, and Phil decides then. (Phil, 2026-12-26: "maybe add a new tickbox to show shading we can make this decision at the end though". Planner's reading: "this decision" is the shading tickbox, not the headline.)
- **The success test is two pass marks and one report**, replacing the 17-of-20 gate. Pass mark 1: over ten past elections given the actual votes, the new rule misallocates fewer seats than today's, and is no worse on the eight ordinary ones. Pass mark 2: on the real 2017, 2019 and 2024 campaign polls, the 90% ranges hold at least as often as today's (12 of 15). Central accuracy on those polls is reported, not gated. (Phil, 2026-12-26: "Yes, two pass marks")
- **Every stored modelled prediction is regenerated with the new model, overwriting the existing ones**, at some point in the process. It writes to the live database and the published files, so it is a live step that needs Phil's go-ahead and a backup at the time. (Phil, 2026-12-26: "ensure we re-generate all modelled predictions at some point in the process. overwriting existing")

## Open
Nothing open. The full ledger was put to Phil on 2026-12-26 with the question whether anything is missing; the discussion ends only on his explicit go-ahead.

## Assumed
- Investigation reads the live database read-only and keeps analysis scripts out of the repo. No imports, model reruns, exports or publication without Phil's go-ahead at the time. (Brief)
- The findings in the 0001, 0003 and 0004 records are leads to re-check against current code and data, not facts. (Brief)
- Holyrood was assumed to be a comparison only; Phil has since made it its own later issue. (Planner default, superseded 2026-12-26)
- The 0003 landslide term is not carried forward: stage 2 found no added error term moved the centre. Its 17-of-20 gate is replaced (Settled). (Planner, from stage 2)
