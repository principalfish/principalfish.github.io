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
- **Planning and building are delegated overnight.** The planner chat resumes at 01:02 on 2026-12-27, maps the code, writes the plan making its own planning decisions, files the GitHub issue, starts a builder and takes it through as many pieces as it can, making its own implementation decisions. Phil is briefed on every such decision when he asks. Anything really breaking pauses. Planner's reading: this does not cover live steps (database writes, imports, model reruns, exports into the repo, publication), which still wait for Phil. (Phil, 2026-12-26: "Map the code + Write the plan. Make your own planning decisions and brief me when i as tomorrow ... File the issue ... Start a builder implementing the plan. Go through as many pieces as you can. Make your own implemtnation decisions and brief me of them tomorrow. Any really breaking - just pause")

## Open
Nothing open. Phil said "Go ahead" on the full ledger on 2026-12-26.

## Delegated decisions
Made by the planner chat overnight; reasons and alternatives are in [overnight-briefing.md](overnight-briefing.md) under the same numbers. Any of them can be reversed by Phil. (Planner, delegated by Phil 2026-12-26)
- P1: the four Electoral Calculus pairs are not committed; they are read from a local file.
- P2, P3: backtest and frozen baseline first; the swing rule moves to one shared function before it changes.
- P4, P5: the rule's centre is the size of the fall (10% to 40%); thresholds are not tuned to pass.
- P6: only the swing-type spread is fitted; the seat and regional error scales stay.
- P7: flattening is corrected by 1/0.82, with the choice between versions fixed in advance.
- P8, P9: one pollster capped at 25%; the average speeds up only near a configured polling day.
- P10: pass mark 2 takes the stricter of 12 and today's engine's own score.
- P11, P12, P13: a "90% range" column; the subtitle leads with the map result; the poll tracker line is the map count.
- 2026-12-27, Phil: "fire through each piece, making decisions and briefing me when i ask / up to a manual check / action". Read as: pieces 1 to 8 run back to back with no stop between them; Phil is briefed on request; stop at anything needing their own check or action, and before piece 9.
- 2026-12-27, Phil, on pass mark 2 landing at 11 of 15: "lets pause if this hhappens". The target stays 12.
- 2026-12-27, Phil: the "make your own prediction" tool should use the new rule ("yes it should"). A follow-up after this issue; in `todo.md`.
- 2026-12-27, Phil: stop copying wide-area poll figures into every region ("yes do the fix for 1"). Added as piece 11, run straight after piece 5.
- 2026-12-27, Phil, on the page's first line: "Probably want seat total in there too. Seats on map". Now "Labour majority: 20 · 335 seats on map", with the chances on the second line. The rest of the proposed layout was not objected to.
- 2026-12-27, Phil, in the Orchestrator chat: add a page in the data console for rerunning the Westminster model over a date range. Asked "Shall I ask the planner to add a date-range rerun page to the console?", answered "Yes, add it". Added as piece 12. Building the page only: not a go-ahead for piece 9 or any live step.
- 2026-12-27, Phil: Ipsos national figures stay on the likely-to-vote table ("Keep it"), in the importer and in the repair of the seven stored polls.
- 2026-12-27, Phil: remove the four stored polls that are not standard voting-intention polls ("Remove them"): Find Out Now 246, 259, 248 and More in Common 252. A step in piece 9, listed in the dry run first.
- 2026-12-27, Phil: with a region selected, the page's first line stays national ("Keep it national").
- 2026-12-27, Phil: the removal of Find Out Now 246, 259 and 248 stands ("Still remove them"), asked again after their description was corrected: they do ask a voting question, naming Rupert Lowe's party.
- 2026-12-28, Phil, on the independent assessment ("Discuss it first", "piece by piece"): the swing rule should be judged on the results on the day, not on campaign polls, because the polls were wrong. That is the 213 against 256 test. Maybe a polling-error correction eventually; in `todo.md`.
- 2026-12-28, Phil: "can we just redo everything from jul 2024 with the same methodology?" That is piece 9's rerun of every date. A question about the method, not a go-ahead to run it.
- 2026-12-28, for Phil's question on the Reform gap: Electoral Calculus headlines the leader in each seat too, not the average, and has the same lopsided range (27 Nov 2026: Reform 61, 90% range 22 to 208, on 21.2%). Sources: electoralcalculus.co.uk `prediction_main.html`, `blogs/ec_expseats_20240620.html`, `blogs/ec_snpparadox_20200709.html`. Phil: "yes short line - at the bottom"; added in `3a93cc6c`.
- 2026-12-28, Phil: "go ahead" for piece 9's first stage only (backup, restore drill, fresh dry run). Done.
- 2026-12-28, Phil asked for the US faults to go on a GitHub issue "as things to fix alongside". None covered the US work, so 96 was created.
- 2026-12-28, Phil, on the prediction page's faults: fix the five that Westminster has. Whole numbers only in the grid; the forecast button alone holds exact shares behind them ("if the forecast share is 45.4 it should show 45 but used 45.4 in that special case. the down arrow would take to 44"). "lets leave the US ones til we look at US elections in a future issue".
- 2026-12-28, Phil: "throughout all these processes we should be looking for modularity acorss elections. eg the map shading code should definitely be useable by other elections". Shared code first, manifest settings for what differs.
- 2026-12-28, Phil, on the tracker: "lets just make 4 radios - seats, votes, chances, majority" with the Uncertainty box below on Seats and Votes. Chances is read as the chance of being the largest party.
- 2026-12-28, Phil, on "Latest poll used": inside the white box on the tracker, off Predict 2029, "only needs to be on current prediction and polltracker".
- 2026-12-28, hosted CI failed on bb192df2 because pip took numpy 2.6.0 (2.5.5 before), whose types are stricter: 5 mypy errors, 4 of them on master too. Fixed in the code, not pinned.
- 2026-12-28, Phil, on moving the own-prediction page to the forecast's seat rule before the merge: "Yes, do it now". Piece 15; its todo entry goes.
- 2026-12-28, Phil, after the preview: "looks good", and the footer's Beta line "Can go".
- 2026-12-28, Phil, after the preview page of the tracker and the shading: "Commit and push". 1628d5b5 and bb192df2.
- 2026-12-28, Phil, on map shading: "we'll do shading". Piece 10 is in, as planned: a tick box, off by default, four steps. Built after piece 14.
- 2026-12-28, Phil, on the poll tracker, replacing the entry below: "Radio group - Seats, Votes, Chances", the first two with an uncertainty toggle "Defaulting to off", and no more seats and votes on the same graph. Piece 14.
- 2026-12-28, Phil, extra task: the poll tracker shows its uncertainty by default, with "Chances" as the toggle. Read as: the Uncertainty tick box goes, the ranges are always drawn, and one Chances tick box replaces the view switch. Piece 14.
- 2026-12-28, Phil: "Commit and push" the accuracy report and the three prediction files. Pushed as 02fa219b.
- 2026-12-28, Phil, on the rerun of all 901 dates beside the planet survey: "Start it now". One core at low priority.
- 2026-12-28, Phil, after the repair list: "Apply them". The 198 repairs and 4 removals are in the live database; the rerun needs its own go-ahead.
- 2026-12-28, Phil, on the shared contest error, after seeing it tested election by election: "Leave them out", then filed for later as GitHub issue 94. The model is final for this issue; the live step is next, each stage on its own go-ahead.
- 2026-12-28, Phil: three independent `fable` agents, read only with web research: ways to add to the model, entirely different models, and whether to build MRP. Research, not a change to the plan.
- 2026-12-27, Phil, after seeing the page: "ok remove - 335 seats on map". Replaces the earlier wish for a seat total in the first line. The majority line is now just "Labour majority: 20".
- P21 (2026-12-28): prediction links carry exact shares to four decimals, because at two some seats changed on reopening. An England figure that takes the row over 100 is refused as typed, even with the regions hidden; regions are scaled into 100 only while the row itself is within it. Big cuts to England may still read a little above what was typed, because regions stop at 0. Piece 16.
- P20 (2026-12-27): with no majority the first line keeps the largest party's seat count, without "on map" ("Hung parliament · Labour largest party: 316 seats"), as other elections' lines do.
- P19 (2026-12-27): Find Out Now polls 289 and 951 are added to the repair (Restore Britain and Your Party to Others), and importers refuse a poll whose national shares sum below 90, Lord Ashcroft excepted. Piece 13.
- P18 (2026-12-27): piece 12 runs after piece 8, before the stop. Its first step is a quick preview, because a dry run over a range takes as long as the real one.
- P17 (2026-12-27): piece 7 also repairs five Survation polls whose grouped English regions are stored as zeros, found in piece 11.
- P16 (2026-12-27): piece 7 widened to the Opinium, Ipsos and More in Common faults found when Phil asked which polls are wrong.
- P14, P15: the poll repair script is only dry-run; every prediction is regenerated together, in one live step.

## Assumed
- Investigation reads the live database read-only and keeps analysis scripts out of the repo. No imports, model reruns, exports or publication without Phil's go-ahead at the time. (Brief)
- The findings in the 0001, 0003 and 0004 records are leads to re-check against current code and data, not facts. (Brief)
- Holyrood was assumed to be a comparison only; Phil has since made it its own later issue. (Planner default, superseded 2026-12-26)
- The 0003 landslide term is not carried forward: stage 2 found no added error term moved the centre. Its 17-of-20 gate is replaced (Settled). (Planner, from stage 2)
