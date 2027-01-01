# Decisions: Show the real majority where Others comes second

## Settled
- Linked to the existing GitHub issue 100; no new one is opened (2027-01-01)
- No database write, import, model rerun, export into the repo or publication without Phil's go-ahead at the time (2027-01-01)
- Triage: present, as described; see `assessment.md` (2027-01-01)

## Open
- The fix. Recommended: the export writes `m` (real majority) and `ru` (runner-up's party) only where Others is second and the source majority shows a different runner-up; the page uses them when present
- Wording in the popup, which would still show an Others bar that doesn't match the majority. Recommended: a short note on these seats
- US scope. Recommended: a separate issue, since it needs a converter change and a re-import; this fix's keys are chosen so the US can use them
- The missing seat-changes row. Recommended: in, as its own piece, for parties that won seats last time
- Order against PR 98. Recommended: plan now, build after it merges

## Assumed
- 2019 (changed boundaries) and the current prediction stay as they are: no source for a real runner-up
- By-elections: where several "Others" candidates are stored, work out the runner-up from them, so a future by-election can't repeat the fault
