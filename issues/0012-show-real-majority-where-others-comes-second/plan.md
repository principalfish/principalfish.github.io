# Plan: show-real-majority-where-others-comes-second

**Build model:** claude-opus-5-6

Frontier, because a wrong runner-up looks plausible and would not be noticed.

## Context

34 Westminster seats show too small a majority. Small parties and independents share one
"Others" total, and the page treats it as one candidate. GitHub issue 100; triage, with every
figure behind this plan, in `assessment.md`. Recipe: 2024, Slough, shown 1,198, should be 3,647.

### Settled with Phil (2027-01-01)

- The export writes the real majority and the runner-up's party only where Others is second and
  the source shows a different runner-up, and only when the source figure passes the vote check.
  The page uses them when present.
- A by-election that replaces a result drops the old majority. Its runner-up is worked out from
  the individual candidates.
- A short note in the popup of these seats.
- A seat-changes row, as its own piece, for any party that won seats last time but has none now.
- The US is a separate issue (its importer merges candidates, and it needs a re-import). The keys
  here are chosen so the US can use them: a margin, not the runner-up's votes, because there the
  winner's total can be merged too.
- Build starts after PR 98 merges. 2019 (changed boundaries) and the current prediction stay as
  they are: no data for a real runner-up.
- No database write is needed. The export into the repo (piece 4) needs Phil's go-ahead then.

### How it works today

- `Seat` in `electionmapslogic/state.js`: `#rankedRows()` feeds `majorityStats()` and
  `#secondPlaceParty()`. Callers: `renderSeatPopup` in `dom.js` and `Seat.matchesPrimaryFilters`.
- `Seat.fromRaw` builds a seat from the file. `ElectionData` then clones each with
  `new Seat(seat)`, so a field the constructor does not carry is lost.
- `cloneBaselineSeat` in `features/predict.js` copies a seat into a projection with new votes,
  and already blanks `candidates` and `candidateRows`.
- `build_result_payload` in `data/export/payload.py` adds votes up by party (`OTHERS_PARTY_ID`
  for Others and for no party) and writes `n r w p` and optional keys. It never writes `m`, `e`
  or `t`, though the engine README lists them.
- In the database a Westminster general election has one Others row per seat. By-elections have
  one row per candidate, several of them Others.
- `data/inputs/westminster/<year>election.json` has `seatInfo.majority` for every seat.
  `ELECTION_SPECS` in `import_general_elections.py` pairs election names with those files. Every
  seat name matched the exported names exactly.
- `_export_page` builds `current-parliament.json` by copying each 2024 seat and replacing `w` and
  `p` from the by-election's `changes`.

### The rule

Applied only when Others is the second row, the winner is the first row, and the seat is called.
W is the winner's votes, O the Others total, T the next row's votes (0 if none).

1. If the seat has several Others vote rows, take the largest as the best Others candidate: the
   runner-up is that candidate or the T party, whichever has more votes.
2. Otherwise take the source majority M, so the runner-up has R = W - M votes:
   - R = O: one person; write nothing.
   - R = T, T above 0: the runner-up is that party.
   - T < R < O: the runner-up is one of the Others.
   - anything else: print a `WARNING` naming the seat, and write nothing.
3. No source majority: write nothing.

Write `m` (majority in votes, a whole number) and `ru` (the runner-up's party id). Also write
nothing when rule 1 gives the same majority as the lumped total.

## Approach

Read the source majority at export. Rejected:
- **Copying the source majority for every seat:** it disagrees with the votes in five seats.
- **Storing it in the database:** a schema change and a live write for 34 figures already in the repo.
- **A hand-kept list like `seat_overrides.json`:** it would need updating after each election.
- **Two Others rows in `p`** (the repeated-party format): the source doesn't say how the rest of
  Others splits, and those popups lose their changes since last time.
- **Naming the candidates:** the 2010 to 2024 sources don't have them.

## Pieces

1. Export the real majority and runner-up
   - Files: `data/export/runner_up.py` (new), `data/export/payload.py`, `data/export/export_elections.py`, `data/docs/export.md`, `electionmapslogic/README.md` (results schema), pytest
   - What: the rule above. `runner_up.py` reads the source majorities for an election by name and applies the rule; `build_result_payload` takes them as an optional argument. `_export_page` passes them for `uk_general` elections. The by-election `changes` carry `m` and `ru`; the composite removes the old pair from a seat whose votes are replaced, then sets the new pair if there is one. README: drop `e` and `t`, which are never written, describe `m` and `ru` as optional, and say when they appear.
   - Functions: new loader and rule in `runner_up.py`; `build_result_payload`, `_export_page`, and `missing_export_inputs`, so a missing source file stops the export before anything is written
   - Depends on: PR 98 merged
   - Acceptance: a scratch export (`--output-base`, `--sections westminster --content results`) differs from the committed files only by `m` and `ru`, in exactly the 34 seats and 16 of them again in `current-parliament.json`. Holyrood, US and 2019 (changed boundaries) payloads gain nothing.
   - Tests: a named runner-up (Luton North's figures); a runner-up inside Others (Slough's); a single Others candidate writes nothing; Others third writes nothing even where the source majority is wrong (Middlesbrough 2010's figures); an impossible source majority warns and writes nothing; several Others rows in the database, with the best one second and with a named party second; an uncalled seat writes nothing; a by-election removes the old pair, and brings its own when it has one; a missing source file is reported before any write; over the committed inputs, the rule picks exactly the 34 seats, with each one's majority and runner-up written out

2. Use them on the page
   - Files: `electionmapslogic/state.js`, `electionmapslogic/dom.js`, `electionmapslogic/features/predict.js`, both bundles, `electionmapslogic/tests/seat.test.js`, `predict.test.js`, `uncalled-results.test.js` (one test compares the whole `statusNotes()` object), a popup test
   - What: `Seat` carries the majority and the runner-up's party through `fromRaw` and the constructor. `majorityStats()` and `#secondPlaceParty()` use them when present. `cloneBaselineSeat` blanks them, as it does `candidates`. `statusNotes()` gains a runner-up note, shown like the other status notes: "Others is several candidates. Runner-up: Conservative", or, when the runner-up is one of the Others, "Others is several candidates. Runner-up had 11,019 votes".
   - Depends on: 1 (the format)
   - Acceptance: with a file that has the keys, Slough shows 3,647 and the note, and the filters use the real figures; a seat without them is unchanged on both pages.
   - Tests: majority and share from the real figure (the Slough regression test); both survive the `ElectionData` clone; the second-place filter finds Luton North under Conservative, not Others, and Slough under Others; the majority filter uses the real share; both notes' wording, and none on an ordinary seat; a projected seat drops all three

3. Show losses of parties that did not stand again
   - Files: `electionmapslogic/dom.js` (`renderVoteTotals`), both bundles, `electionmapslogic/tests/vote-totals-view.test.js`
   - What: when there is a comparison, add a row with no seats and no votes for each party that won seats in the comparison and has no row now. Parties that won no seats last time are not added. The rule also applies when a filter is on, to the seats in view (Phil, 2027-01-01). Sorting, `hiddenVoteTotalsParties` and the seven-row limit work as for any row, so these usually sit under "Show all".
   - Depends on: none (after 2, because both rebuild the bundles)
   - Acceptance: 2010 lists Respect and Health Concern at -1 each, 1997 lists the Ulster Popular Unionist Party at -1, and 1972 US President lists the independent's losses. No other comparison gains a row, unfiltered or in a single region. In a region, those rows appear only where the seats were: London, West Midlands, Northern Ireland; East South Central, West South Central and South Atlantic.
   - Tests: a party that won seats and is gone gets a row with its seat and vote losses; one that had votes but no seats does not; a hidden party stays hidden; no comparison adds nothing; a region filter shows the row in the party's region and not in another; a Senate comparison gains none; the committed 2010 and 1997 pages show the rows

4. Re-export the Westminster results
   - Files: `electionmaps/data/results/uk-general-{1992,1997,2001,2005,2010,2019,2024}.json`, `electionmaps/data/results/current-parliament.json`, `data/tests/test_exported_westminster_seats.py`
   - What: run the Westminster results export into the repo.
   - **Live step,** with its own go-ahead: from the worktree's `data/`, `./election_data/bin/python export/export_elections.py --sections westminster --content results`. It reads the live database and writes only repo files. First run it with `--output-base` and compare. Undo is `git restore` on the files it changed.
   - Depends on: 1, 2, 3
   - Acceptance: the diff adds `m` and `ru` to 50 seats in those eight files and changes nothing else; `map-modes.json` and every other results file are unchanged. Anything more is brought to Phil before the commit.
   - Tests: the committed files have exactly the 34 seats with their majorities and runners-up, and `current-parliament.json` has 16, without Holborn and St Pancras
   - Manual review: run `./server.sh` in the worktree and open the UK maps. In 2024, Slough (3,647), Luton North (Conservative second) and the second-place filter; in Current Parliament, Holborn and St Pancras (by-election, 3,364, no note); in 2010, the vote totals under "Show all".

## Checkpoints
- [x] 1. The scratch export changes exactly the 34 seats, and 16 in Current Parliament
- [x] 2. Slough shows 3,647 with its note, from a file with the keys
- [x] 3. Respect, Health Concern and the Ulster Popular Unionists show their losses
- [x] 4. Corrected files committed, and the pages tried by Phil

## Verification
`./check.sh` after each piece, `npm run minify:electionmaps` after any engine change, and
`git diff --check`. Piece 1's check over the committed inputs needs no database. To drive the
pages without a browser, see the engine README.

## Notes
- PR 98 merged on 2027-01-01 (2731dc94), and the plan was checked against it. The seat class,
  ranking, `cloneBaselineSeat`, `renderVoteTotals` rows, the README's seat-keys line,
  `payload.py` and `missing_export_inputs` still work as described above.
- A scratch export of the Westminster results from 2731dc94 is byte-identical to the committed
  files, so piece 4's diff should hold only the new keys.
- The zero rows in piece 3 were recounted on the new data: 2010, 1997 and 1972 US President only.
  Holyrood gains none on either ballot. `ElectionSummary.summarize` folds `other` into `others`,
  so the current prediction gains none either; a row must be built from the folded summaries, not
  from raw winners.
- Piece 1 committed as 0bca2c0b. The scratch export of the final code changed exactly the 34 seats
  (1992 3, 1997 1, 2001 3, 2005 5, 2010 2, 2019 3, 2024 17) and 16 in Current Parliament, with no
  warnings. `ru` is a party id (15 is Others). Keys are written only on called seats, always as a pair.
- Piece 1 choices the plan left open: a general election the importer does not know works from its
  candidate rows only; on an exact tie between the best Others candidate and the next party, `ru` is
  Others; `--dry-run --output-file` prints the missing-source line itself, as it skips the input check.
- Seen in passing, not part of this issue: the committed `uselectionmaps/data/map-modes.json` lacks
  five parties that a scratch US export adds.
- Piece 2 committed as 49699ab0. `Seat` holds the pair as one `runnerUp` field (`{party, majority}`
  or null). The note also shows in the Senate special block, which no current data reaches.
  Projected seats drop the figure even with no swing applied, as planned; Phil was told.
- Subagents run their own scripts by exact path only: a wildcard once ran another session's script.
- Piece 3 committed as 54547a8e. Published elections gain rows only as the acceptance says. Party and
  Gains filters (Holyrood included), Predict with extreme shares and the saved Senate forecast also
  gain rows by the same rule; Phil was told about the filter ones, and they stay.
- Piece 4 trial export from 54547a8e (2027-01-01, scratch only): 8 files differ, 50 seats gain `m` and
  `ru` (3, 1, 3, 5, 2, 3, 17 and 16 in Current Parliament), nothing else differs. It takes about 1s.
- Piece 4's export ran on 2027-01-01 on the go-ahead "Run the export": identical to the trial (8 files,
  50 seats, only `m` and `ru` added). The 34-seat table moved to `data/tests/runner_up_seats.py`, shared
  with the new committed-data test. A by-election in one of the 16 Current Parliament seats, or one that
  brings its own pair, will fail that test until its expected list is updated.
- Piece 4 committed as 7261adab, after Phil's manual review: "Tried it, approved".
- All pieces done. Changed-lines coverage of the branch against origin/master: 98% (79 lines, 1
  uncovered: `data/export/export_elections.py:1648`, a general election the importer does not know).
  The reason first offered for leaving it was wrong and review 01 rejected it: a full export drops the
  2019 changed-boundaries election before that line, so no full export runs it.
- The coverage script runs pytest serially: 17.5 minutes, not the 2 to 3 that `project.md` says.
- Review 01 fixes committed as 5859e31f on the words "Approve, fix A and B" (9037 pytest, 1899
  Vitest, 3 skipped). `:1648` is now run by a test; the full coverage run was not repeated.
- Accepted (re-check, low): no test pins the `next_id is not None` guard in `runner_up.py`. Only a
  wrong published figure in a two-candidate seat would reach it. Left as is on the planner's advice;
  Phil chose A and B only.
