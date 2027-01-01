# Decisions: Show real majorities in US races where candidates share a party key

## Settled
- Separate from issue 0012 (Westminster), which another planner chat owns (2027-01-01)
- Builds after PR 98 merges (2027-01-01)
- No database write, import, export into the repo or publication without Phil's go-ahead at the time (2027-01-01)
- NYT's refusal (403) for 2020, 2022 and 2024 is not worked around (2027-01-01)
- Triage: present, 73 races; see `assessment.md` (2027-01-01)

## Open
- Scope: all 73 races, or leave out the same-party contests?
- Source for 2020, 2022 and 2024: FiveThirtyEight's candidate figures checked against the Clerk of the House?
- Route: individual candidates in the database (re-import), or read from the input files at export?
- Display: list the individual candidates in the popup, or keep party rows with issue 0012's `m` and `ru` keys?

## Assumed
- Only the affected races get individual candidates; every other race stays as it is
- In the three races whose totals differ slightly, the certified candidate figures replace ours
