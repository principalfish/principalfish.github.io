# Decisions: Holyrood forecast: poll repairs, uncertainty and direction

Evidence: `analysis/first-findings.md`, `analysis/trial-of-issue-92.md`.

## Settled
- Use GitHub issue 97; no second one (2026-12-28, brief)
- Reruns, imports and exports each need Phil's go-ahead at the time (2026-12-28, brief)
- **The site shows the Holyrood forecast with ranges, and a poll tracker.** The prediction page stays off. (Phil, 2026-12-28: "Forecast with ranges"; "just make a visible prediction / polltracker on the page")
- **The stored polls from before the May 2026 election are not repaired.** The importer is fixed so polls are stored properly from now on. (Phil, 2026-12-28: "since we had the election i dont think we need to worry about stored polls for the lead up to that. lets make the logic work properly for storing polls")
- **This cycle's polls are imported as part of this issue.** (Phil, 2026-12-28: "lets import the polls from this cycle as part of this issue")
- **Others is left out when list seats are shared out.** (Phil, 2026-12-28: "Yes, leave Others out")
- **Polls from before the last election never count** towards the forecast for the next one: nothing before May 2026 counts for 2031. (Phil, 2026-12-28: "should absoluitely not count polls from before the 2026 election for the 2031 forecast")
- **The poll window is longer than Westminster's 60 days, and is a setting in a config file.** (Phil, 2026-12-28: "i am happy to extend the 60 day period for holyrood for now - it should just be a setting in the config file")
- **Holyrood gets the map shading tickbox,** for constituencies; a list seat is not a contest. (Phil, 2026-12-28: "map shading abolutely yes", to the recommendation of constituencies only)
- **Match Westminster wherever possible.** (Phil, 2026-12-28: "do everything the same as westminster as much as we can"). Planner's reading: Westminster's error sizes, poll weighting, tracker charts and layout are the default, and any difference needs a reason.

## Open
- Seat rule: Phil asked for issue 92's rule to be explained before settling it. Trial: level with flat swing. "Same as Westminster" points to using it, not yet confirmed. (2026-12-28)
- Half-life: 30 days for Holyrood against Westminster's 15. Recommend 30, because polls are rarer.
- How far back the tracker goes: recommend from the first poll of this cycle, 26 June 2026.

## Assumed
- 2026 result is the baseline, next election 2031.
- Window for now: every poll since the election, up to a year.
- One PR, since there is no separate repair to ship.
- Importing again updates a stored poll that Wikipedia has since corrected; both ballots of the August Survation poll need it.
- Prediction page faults HR1 to HR3 stay unfixed while that page is off.
