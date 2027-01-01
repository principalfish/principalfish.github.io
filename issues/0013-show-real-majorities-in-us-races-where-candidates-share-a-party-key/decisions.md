# Decisions: Show real majorities in US races where candidates share a party key

## Settled
- Separate from issue 0012 (Westminster), which another planner chat owns (2027-01-01)
- Builds after PR 98 merges (2027-01-01); it merged that day (2731dc94)
- Build order: issue 0012 first, then this one, once 0012's PR has merged. Phil, in issue 0012's planner chat, as relayed by that chat: "ok lets just do sequentially" (2027-01-01)
- No database write, import, export into the repo or publication without Phil's go-ahead at the time (2027-01-01)
- NYT's refusal (403) for 2020, 2022 and 2024 is not worked around (2027-01-01)
- Triage: present, 73 races; see `assessment.md` (2027-01-01)
- Scope: all 73 races, including the 37 same-party contests that show 0 (Phil, 2027-01-01)
- Source for 2020, 2022 and 2024: official figures. FiveThirtyEight's file is used to find the numbers, each is checked against the Clerk of the House or the state, and the official source is credited (Phil, 2027-01-01)
- Route: through the database, one row per candidate in the affected races, with a backup and a re-import of the ten House and Senate elections (Phil, 2027-01-01)
- Popup: each candidate with their own share; these popups lose the change since last time (Phil, 2027-01-01)
- Issue text and plan approved, with the assumptions below: "approve the plan and open the GitHub issue" (Phil, 2027-01-01)

## Open

## Assumed
- Only the affected races get individual candidates; every other race stays as it is
- In the three races whose totals differ slightly (LA-05 2020, Alaska 2022, Maine 2024), the official figures replace ours
- The popup note "Same-party contest: votes combined" becomes "Same-party contest", because the votes are no longer combined
- The source line under the 2020, 2022 and 2024 maps gains "Candidate votes in some seats: Clerk of the U.S. House.", with the Alaska Division of Elections added for Senate 2022
- Popups keep their limit of eight rows, so Louisiana's 13 and 15 candidate Senate races show the top eight
