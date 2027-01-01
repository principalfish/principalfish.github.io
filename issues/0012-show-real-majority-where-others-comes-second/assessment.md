# Assessment: Show the real majority where Others comes second

## Summary
The results files hold one vote total per party, and small parties and independents share one
"Others" total. The page treats that total as one candidate. Checked on 2027-01-01 at
`95fc4eef` against every committed results file, the source files and the database (read-only).

## Verdict
**Present.**
- `electionmapslogic/state.js:658` `majorityStats()` subtracts the second-largest row from the
  largest; `#secondPlaceParty()` takes the party of the second row. Both use `#rankedRows()`.
- Callers: the seat popup (`dom.js`, `renderSeatPopup`) and the majority and second-place
  filters (`Seat.matchesPrimaryFilters`). Nothing else.
- `data/export/payload.py` `build_result_payload()` writes `n r w p` and optional status keys.
  It never writes `m`, `e` or `t`, which `electionmapslogic/README.md` lists; `Seat.fromRaw`
  does not read them either.

Recipe: open 2024, click Slough. Shown 1,198; should be 3,647 (14,666 less 11,019).

## GitHub issue 100's claims
- **34 seats: right.** 1992: 3, 1997: 1, 2001: 3, 2005: 5, 2010: 2, 2019: 3, 2024: 17.
  Current Parliament repeats 16 of the 17 (all but Holborn and St Pancras).
- **Five source mismatches: right.** None has Others second, so the rule below never reads them.
- **Second-place filter:** wrong in 14 of the 34, where a named party was second. In the other
  20 the runner-up is one of the "Others", so "Others" is the right answer.
- **The source majority proves itself.** Winner's votes less the majority gives the runner-up's
  votes R. In all 34, R equals the next named party's votes (14) or lies between that and the
  Others total (20). In 17 more seats R equals the whole Others total: one person, already right.
- **Not in the issue:** "2019 (changed boundaries)" has Others second in 4 seats. Its source
  majorities were worked out from the lumped totals, so they can't show a fault. Beaconsfield
  and Exmouth and Exeter East are probably slightly low. Nothing here can correct them.
- **Not in the issue:** the current prediction has Others second in 15 seats. The model moves
  Others as one block, so there is no real runner-up to show.

## Holyrood
Not affected. Others is second only in Orkney and Shetland in 2011, each a single independent.

## US
Affected, with a different cause: `data/importers/results/us/nyt/convert.py` `_seat()` adds
candidates of one party key together before the import, for every party, so neither the
committed inputs nor the database has the real runner-up. Compared with the unmerged NYT files:

| Year | House | Senate | Same party first and second, shown as 0 |
|-|-|-|-|
| 2018 | 7 | 1 | 5 House, 1 Senate |
| 2026 | 5 | 4 | 9 House |

2020, 2022 and 2024 not checked: NYT answers 403 for those files and they are not cached.
Examples: Idaho Senate 2026 shown 113,427, real 163,561; Nebraska Senate 2026 shown 26,935,
real 43,662. The same-party seats carry the note "Same-party contest: votes combined".
Fixing it means changing the converter, reconverting and re-importing (a database write).

## Missing seat changes
Right: `renderVoteTotals()` in `dom.js` builds rows only from `summary.parties`. Missing seats:
2010 Respect 1 and Health Concern 1; 1997 Ulster Popular Unionist 1; and, not in the issue,
1972 US President, where George Wallace's 1968 wins (independent) have no row. The current
prediction is not affected: its "Others" row exists.

## Things a fix must not break
- Current Parliament copies each 2024 seat and replaces `w` and `p` after a by-election
  (`export_elections.py`, composite block). New keys must go too: Holborn and St Pancras is one
  of the 34 and would otherwise show its old majority.
- `ElectionData` clones every seat with `new Seat(seat)`; a field the constructor does not carry
  is lost there.
- Predict clones baseline seats (`features/predict.js` `cloneBaselineSeat`); a projected seat
  must drop the published majority.

## Relevant code
`electionmapslogic/state.js`, `electionmapslogic/dom.js`, `electionmapslogic/features/predict.js`,
`electionmapslogic/README.md`, `data/export/payload.py`, `data/export/export_elections.py`,
`data/inputs/westminster/`, `data/importers/results/westminster/import_general_elections.py`
