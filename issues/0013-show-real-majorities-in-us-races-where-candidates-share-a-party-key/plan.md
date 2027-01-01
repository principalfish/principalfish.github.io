# Plan: show-real-majorities-in-us-races-where-candidates-share-a-party-key

**Build model:** claude-opus-5-6

Frontier, because a wrong candidate figure looks plausible and would not be noticed.

## Context

73 House and Senate races (2018 to 2026) show a wrong majority, or 0, because candidates of one
party are added together before the import. Race lists, figures and checks are in `assessment.md`.
Recipe: US Senate 2026, Idaho, shown 113,427, should be 163,561. US Senate 2018, California, shown 0,
should be 925,480.

### Settled with Phil (2027-01-01)

- All 73 races, including the 37 same-party contests.
- 2018 and 2026 come from the NYT files. 2020, 2022 and 2024 use official figures: FiveThirtyEight's
  file finds the numbers, each is checked against the Clerk of the House or the state, and the
  official source is credited. NYT's refusal for those years is not worked around.
- Through the database: one vote row per candidate in the affected races.
- The popup lists each candidate; these popups lose the change since last time.
- Separate from issue 0012, which another planner chat owns. Starts after 0012's PR merges (PR 98 has merged).
- Every live step (import, export into the repo) needs Phil's go-ahead at the time.

### How it works today

- `_seat()` in `data/importers/results/us/nyt/convert.py` adds votes up by party key into `partyInfo`.
- `_plan_seat()` in `data/importers/results/us/us_import.py` makes one vote row per `partyInfo` entry.
- The `votes` table already allows several rows per party in a seat. No schema change.
- `build_result_payload()` in `data/export/payload.py` adds rows of one party together again. The
  by-elections rely on that, so it must stay the default.
- When a party is repeated in a seat's `p` rows, `Seat.fromRaw` fills `candidateRows`. The majority,
  both filters and the popup then use the individual candidates (`state.js` `#rankedRows()`,
  `dom.js` `renderSeatPopup`). Party totals, tallies and comparisons still add the rows up.
- Projections drop `candidateRows` (`cloneBaselineSeat` in `features/predict.js`).

### The rule

A race is **affected** when its top two candidates, by party and votes, are not its top two party
totals. Only an affected race carries individual candidates, and it carries all of them. Every race
with the same-party flag (`sp`) is affected.

## Approach

Add an optional `candidates` list beside `partyInfo`, store it as vote rows, and export it in the
repeated-party format the page already reads. `partyInfo` keeps its meaning, so every other reader
of the input files is untouched.

Rejected:
- **Read the input files at export, with no database write:** the database would keep the combined votes.
- **Issue 0012's `m` and `ru` keys:** they would fix the majority but still hide the candidates.
- **Individual candidates for every race:** popups of the other races would lose their changes since
  last time, and the source for 2020 to 2024 covers only what we look up.
- **FiveThirtyEight alone:** one wrong party label, and no licence that I could find.
- **Hand-kept entries in `seat_overrides.json`:** it is for uncalled seats and leaves the database wrong.

## Pieces

1. Converter keeps the candidates
   - Files: `data/importers/results/us/nyt/convert.py`, `data/tests/test_us_results_convert.py`
   - What: an affected race gains `"candidates": [{"name", "party", "total", "elected"}, ...]`, most votes first, leaving out candidates with no votes. `elected` marks the called winner only. `partyInfo` is unchanged. The module docstring describes the list and the rule.
   - Functions: `_seat()`, a new helper for the rule
   - Depends on: issue 0012's PR merged
   - Acceptance: converting the 2018 and 2026 files adds `candidates` to exactly 14 and 18 races and changes no other seat data.
   - Tests: two independents behind a Republican (Idaho's figures); a same-party contest (California 2018's figures); a winner's party with a second candidate (Louisiana 1st 2026's figures); a third-placed party with two candidates gains nothing; an ordinary race gains nothing; an uncalled race whose leader's rival party has two candidates is affected, with no one elected; an unopposed race gains nothing

2. Importer and export carry them
   - Files: `data/importers/results/us/us_import.py`, `data/export/payload.py`, `data/export/export_elections.py`, `data/docs/us-results.md`, `electionmapslogic/README.md` (the repeated-party paragraph), `data/tests/test_usa_house.py`, `test_us_results_convert.py`, `test_us_results_cli.py`, `test_export_payload.py`, `test_export_elections.py`
   - What: a seat with `candidates` imports one vote row each instead of one per party. Refuse the file if a party's candidates do not add up to its `partyInfo` total, a party key is unknown, or the elected candidate is not of the `current` party. `build_result_payload` gains an option, off by default, that keeps rows of one party separate; the export turns it on for House and Senate results and for the same-day Senate specials. An uncalled seat's `w` is then its leading candidate's party. `senate_results_by_class` adds repeated parties up, so `pv` keeps one row per party.
   - Functions: `_plan_seat()`, `build_result_payload()`, `build_special_entries()`, `senate_results_by_class()`, and the results calls in `export_elections.py`
   - Depends on: 1 (the format)
   - Acceptance: files without `candidates` import and export exactly as before. Westminster by-elections still merge.
   - Tests: an affected seat imports one row per candidate with only the winner elected; each refusal leaves an existing election untouched; a refresh replaces party rows with candidate rows and keeps the election id; the diff report shows no vote change when only the split is new; the payload lists both candidates of a party; by-election rows still merge; an uncalled seat is led by the leading candidate, not the larger party total; `pv` has one row per party; House model baselines are the same from split and merged rows

3. Candidate votes in the input files
   - Files: `data/inputs/us/house-{2018,2020,2022,2024,2026}.json`, `data/inputs/us/senate-{2018,2020,2022,2024,2026}.json`, `data/docs/us-results.md`, a new test over the committed files
   - What: reconvert 2018 (downloaded to a temporary cache folder) and 2026 (`--offline`, newest cached file). For the 41 races of 2020, 2022 and 2024, add `candidates` from the official figures, found through FiveThirtyEight's CSVs and read beside each name in the Clerk's PDFs (`https://clerk.house.gov/member_info/electionInfo/<year>/statistics<year>.pdf`). Party keys follow ours, not FiveThirtyEight's: a party's candidates must add up to its committed total. In LA-05 2020, Alaska 2022 and Maine 2024 the official figures also replace the party totals. Footnote marks run into LA-05's numbers in the PDF text ("149,183" is footnote 1 and 49,183). The source note of those six files gains "Candidate votes in some seats: Clerk of the U.S. House.", plus the Alaska Division of Elections for Senate 2022. The doc says where these figures came from, and that reconverting a year replaces them with NYT's.
   - Depends on: 1, 2
   - Acceptance: 73 races have `candidates`. No other seat changes, and party totals change only in the three named races.
   - Tests: over the committed files, exactly the 73 races have `candidates`, each with its real majority and runner-up written out; candidates add up to party totals; the winner is the leading candidate; no race meets the rule for a missing list (`sameParty` without `candidates`)
   - Manual review: a table of the 41 races, each with its figures and the Clerk page. Open `https://www.elections.alaska.gov/results/22GENR/US%20SEN.pdf` in a browser and check the final round, 136,330 and 117,534: the site refuses scripted downloads.

4. Popup note
   - Files: `electionmapslogic/state.js`, both bundles, `electionmapslogic/tests/uncalled-results.test.js`, `dom-uncalled.test.js`
   - What: "Same-party contest: votes combined" becomes "Same-party contest". Nothing else on the page changes.
   - Depends on: none (kept after 2 so the wording and the data land together)
   - Acceptance: a same-party seat with both candidates shows the short note, both names, and the gap between them as its majority.
   - Tests: the note's wording; California 2018's figures give 925,480 and both names; the second-place filter finds it under Democrat; the majority filter uses the real share; Idaho's figures give 163,561

5. Re-import and re-export
   - Files: `uselectionmaps/data/results/us-{house,senate}-{2018,2020,2022,2024,2026}.json`, `uselectionmaps/data/map-modes.json` (source notes, five parties), a new test over the committed results
   - **Live step A, database,** with its own go-ahead: back up with `./election_data/bin/python scripts/backup_db.py` and stop anything using the database. Then, for each year and chamber, `./election_data/bin/python importers/results/us/nyt/cli.py import --year <year> --chamber <chamber> --refresh`, first with `--dry-run`. It replaces the votes and statuses of ten elections (and re-imports their Senate specials unchanged) and keeps election ids. Undo: `scripts/backup_db.py restore`.
   - **Live step B, export,** with its own go-ahead: `./election_data/bin/python export/export_elections.py --sections house,senate --content results`, first with `--output-base` and compared. It reads the database and writes only repo files. Undo: `git restore` on those files.
   - Depends on: 1, 2, 3, 4
   - Acceptance: the dry run shows vote changes only in the three named races. The export changes the 73 seats in those ten files and, in `map-modes.json`, the six source notes and five added parties (see Notes), and nothing else. Anything more goes to Phil before the commit.
   - Tests: the committed results give the 73 real majorities and runners-up; every other seat still has one row per party
   - Manual review: run `./server.sh` in the worktree and open the US maps. Senate 2026 Idaho (163,561) and Nebraska (43,662); Senate 2018 California (925,480, both names); House 2020 WA-10 (46,897); Senate 2022 Alaska; the second-place and majority filters; the source line under House 2020; and the 2028 Senate prediction page, which should look as it did.

## Checkpoints
- [ ] 1. Converting 2018 and 2026 adds candidates to exactly 14 and 18 races
- [ ] 2. Candidate rows import and export; files without them are unchanged
- [ ] 3. 73 races have candidates, checked by Phil against the official figures
- [ ] 4. The note reads "Same-party contest"
- [ ] 5. Database re-imported, results exported, pages tried by Phil

## Verification
`./check.sh` after each piece, `npm run minify:electionmaps` after piece 4, and `git diff --check`.
To drive the pages without a browser, see the engine README.

## Notes
- PR 98 changes `export_elections.py`, `state.js` and both bundles. Branch from `master` after it
  merges and re-read those files first.
- Issue 0012 changes `payload.py`, `export_elections.py`, `state.js`, the engine README and both
  bundles too. Issue 0012 is built and merged first (Phil's decision). This plan does not need its `m` and `ru` keys.
- The committed `uselectionmaps/data/map-modes.json` lacks five parties that the UK one has
  (`healthconcern`, `referendum`, `respect`, `ukunionist`, `ulsterpopularunionist`; checked on
  2027-01-01). The next US export adds them to its `parties` list, unrelated to this fix. Confirm in
  the `--output-base` comparison.
- Louisiana's 5th district in 2026 still waits for its December runoff file. A later refresh of that
  year keeps the candidates, because the converter writes them.
- Before live step A, tell the Holyrood planner chat (issue 0011) if it is still open: restoring its
  backup of 2027-01-01 (`~/dbs/elections-before-l3`) would lose this import.
