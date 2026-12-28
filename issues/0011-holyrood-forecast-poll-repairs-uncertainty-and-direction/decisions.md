# Decisions: Holyrood forecast: poll repairs, uncertainty and direction

Evidence: `analysis/first-findings.md`, `analysis/trial-of-issue-92.md`.

## Settled
- Use GitHub issue 97; no second one (2026-12-28, brief)
- Reruns, imports and exports each need Phil's go-ahead at the time (2026-12-28, brief)
- **The site shows the Holyrood forecast with ranges, and a poll tracker.** The prediction page stays off. (Phil, 2026-12-28: "Forecast with ranges"; "just make a visible prediction / polltracker on the page")
- **The stored polls from before the May 2026 election are not repaired.** The importer is fixed so polls are stored properly from now on. (Phil, 2026-12-28: "since we had the election i dont think we need to worry about stored polls for the lead up to that. lets make the logic work properly for storing polls")
- **This cycle's polls are imported as part of this issue.** (Phil, 2026-12-28: "lets import the polls from this cycle as part of this issue")
- **Others is left out when list seats are shared out.** (Phil, 2026-12-28: "Yes, leave Others out")

## Open
- Seat rule: Phil asked to try what issue 92 merged. Tried: level with flat swing. Recommend using it as merged, inside regions, so both parliaments share it.
- Poll average: recommend Westminster's shared code with Holyrood's own settings: 30-day half-life, polls back to the last election, the limit on any one pollster, and the speed-up near polling day.
- Map shading: whether Holyrood gets the tickbox, and what a list seat shows.
- Error sizes: Westminster's held 14 of 16. Recommend borrowing them.
- How far back the tracker goes: recommend from the first poll of this cycle, 26 June 2026.

## Assumed
- 2026 result is the baseline, next election 2031.
- Polls from before the last election never count in the average. Without this, the unrepaired polls would keep affecting the forecast until May 2027.
- One PR, since there is no separate repair to ship.
- Importing again updates a stored poll that Wikipedia has since corrected; both ballots of the August Survation poll need it.
- Prediction page faults HR1 to HR3 stay unfixed while that page is off.
