# Decisions: Show the real majority where Others comes second

## Settled
- Linked to the existing GitHub issue 100; no new one is opened (2027-01-01)
- No database write, import, model rerun, export into the repo or publication without Phil's go-ahead at the time (2027-01-01)
- Triage: present, as described; see `assessment.md` (2027-01-01)
- Phil accepted all six recommendations, "Yes, draft the plan" (2027-01-01):
  - The export writes the real majority and the runner-up's party only where Others is second and the source shows a different runner-up, and only when the source figure passes the vote check; the page uses them when present
  - By-elections: a replaced result drops the old majority, and the runner-up is worked out from the individual candidates
  - A short note in the popup of these seats
  - A seat-changes row, as its own piece, for any party that won seats last time but has none now
  - The US is a separate issue; this fix's format is one the US can share
  - Plan now, build after PR 98 merges
- 2019 (changed boundaries) and the current prediction stay as they are: no data for a real runner-up (2027-01-01)
- Issue text and plan approved, with one manual review, in piece 4: "Approve both" (2027-01-01)
- The US issue is planned in its own chat, which Phil started (2027-01-01)
- This issue is built and merged first, then the US issue (0013), with no overlap: "ok lets just do sequentially" (2027-01-01)
- Piece 1's diff: "Approve with rewrap"; committed as 0bca2c0b (2027-01-01)
- Piece 2 may start: "go ahead" (2027-01-01)
- Piece 2's diff: "Approve with test fix" (`m: 240` in `dom-uncalled.test.js`), after being told the predict page keeps the combined-Others majority (2027-01-01)
- Piece 3 may start, and its zero row appears in filtered views too: "Start, all views" (2027-01-01)
- Piece 3's diff: "Approve piece 3", after being told that party and Gains filters also add loss rows, some for parties that did stand (Holyrood 2026 under Reform) (2027-01-01)
- Piece 4 may start and run its export into the builder's worktree: "Run the export" (2027-01-01)
- Piece 4's manual review and diff: "Tried it, approved" (2027-01-01)

## Open

## Assumed
