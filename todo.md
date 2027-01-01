# Todo

Ideas and follow-ups not yet planned. When one is picked up, it goes through
`/planner build` (or `/quick-build` if small) and comes off this list.

## Add the 1987 election to the UK map

Left out of issue 0010 on 2026-12-28 (Phil: "ok lets leave out 1987 for now to save adding
a new major party"). Needs the SDP-Liberal Alliance as a party. If issue 0010 builds the
1992 map, 1987 needs only the same 1983 shapes without the 1992 changes to Milton Keynes and
Buckingham. Sources: issue 0010's `analysis/`.

## Hover text on the maps

Moved 2026-12-26 from the old `TODO.txt`. Nothing planned or started.

Show text when the pointer is over a seat on the map. Hover is currently
disabled: `electionmapslogic/dom.js` sets the `mouseenter` handler to null. The
engine is shared, so this affects both the UK and US map pages.

## Westminster: correct for polling error

Added 2026-12-28 (Phil: "maybe we can build in a polling error factor eventually").
Nothing planned or started. After issue 0009.

The ranges already allow for polls being wrong in either direction. This would move
the central forecast itself. The question to answer first: have polls missed the same
way often enough to correct for it? A correction learned from too few elections could
make the next forecast worse.

## Westminster: shared errors by type of contest

GitHub issue 94, written 2026-12-28 (Phil: "lets file this as a possible issue to do
later", then "write up a GH issue with the summary"). Left out of issue 0009 after testing. Nothing planned or started.

The idea: seats of one type, such as Conservative first and Labour second, tend to miss
together, so the simulation would move them together. It would widen the 90% ranges and
leave the seat counts alone.

What the ten past elections show, given the actual regional votes:

- The errors point no consistent way (mean -0.13 points over 68, standard error 0.23),
  so they cannot correct the seat counts: 213 seats wrong, 210 with the average past
  error added, better in five elections and worse in five.
- A party's errors in a region nearly cancel, so any version must hold each region's
  totals. Then ranges catch 39 or 40 of 50, against 36 now. 2024 stays at 1 of 5.
- There is almost no history for Reform contests.

Worth another look after an election with Reform contests in it. Scripts and results:
`issues/0009-rethink-seat-projection-and-poll-error-models/analysis/research/check/`.

## Westminster: ideas from the December 2026 research

Added 2026-12-28 by the planner; not agreed by Phil. Reports:
`issues/0009-rethink-seat-projection-and-poll-error-models/analysis/research/`.

- **Seat patterns from published MRPs**, averaged, on the site's own poll level. Given
  the actual votes: 2024 error 81 seats to 24, 2019 level. Two elections of evidence,
  manual downloads, reuse terms to settle.
- **Even out standing differences between pollsters.** A steadier tracker line; no
  evidence it is more accurate. Measure it after the YouGov polls are repaired.
- **Published MRP totals beside ours in the console.** Small.

## Holyrood: all maps share one trends file

Found 2026-12-29 in issue 0011's piece 8 and older than it: a forecast run on the older
boundaries would replace the poll tracker's history. No ordinary run does that. (The
prediction page's two faults that were listed here are now in issue 0011's piece 12.)

## Holyrood: four small follow-ups from issue 0011

Found 2027-01-01 in issue 0011, which merged the same day (PR 98), so these can start.
Nothing planned or started. Phil asked for them to be kept here. The orchestrator
suggests the poll dates first, as polls across New Year could be arriving now.

- **Gains on past results.** The Gains filter also marks list seats where only the order of
  a region's seats changed: 2026 marks 41 against 24 real gains, 2021 7 against 5, 2016 40
  against 18. The forecast and Predict 2031 are right.
- **Poll dates across New Year.** The Wikipedia importer, shared with Westminster, reads
  "28 Dec 2026 – 3 Jan 2027" as 28 December only, and skips a date with no year without a
  warning. No Holyrood poll was written either way on 2027-01-01, but check every dry run's dates
  until it is fixed.
- **Older results.** Others differs from the Scottish Parliament's figures in 48 of 73 seats in
  2011, 30 in 2016 and 62 in 2021. Renfrewshire South Labour 2011 looks 10 too high, and
  two list totals are out (Highlands and Islands SNP 2011, Lothian Others 2021). No winner or
  seat total changes. Details in issue 0011's `analysis/holyrood-sources.md`.
- **Stale Westminster paragraph.** `data/docs/westminster-uncertainty.md` (line 58 on)
  says the committed report predates the per-party draw and covers 12 of 20 seat totals. The report
  has had the newer method since before issue 0011, and covers 14 of 20.

## US forecasts: uncertainty and direction

GitHub issue 96.

Added 2026-12-26 (Phil). Its own issue, after Westminster and Holyrood. Nothing
planned or started.

What is known, from `issues/0009-rethink-seat-projection-and-poll-error-models/direction.md`
section 6 and `overview.md`:

- No uncertainty is modelled for House, Senate or President.
- The Senate baseline does better blended with the state's presidential lean (state
  error about 6 points against 7 to 9 from the previous Senate race alone).
- The House model has no handling of redrawn maps (16 of 29 wrong calls in 2026 were
  in the nine redrawn states), incumbency or uncontested seats.
- National polls are compared on a different base from results
  (`data/models/us/_common.py:814-816`).
- Four fixes were written, then taken out again in `5a96e52c` with the rest of the US
  uncertainty work. They can be recovered from commit `44dd8336`: a Senate swing anchor,
  the phantom-party fix, a per-cycle Senate roster and poll evidence columns.
- To decide then: what the 2028 President page shows before candidates are known.
- **Prediction page, Senate only** (audit in issue 0009's `analysis/predict-page-audit.md`, H3, M6 and M4).
  Ohio and Florida are compared with 2022; they should be compared with their 2026
  specials, which the page projects them from. A "Full Senate" link opens on "Seats
  up". The tabs project edits that were never submitted, without the over-100 check.
- **President forecast stretches every state's lead by about 9%.** National head-to-head
  polls add up to about 93; the model takes swings from those raw figures, then scales
  each state back to 100. No state changes hands from this alone. `aggregate_national`
  in `data/models/us/_common.py` does not rescale, though state polls are rescaled. The
  House and Senate share that code, so check them too.
- **President prediction page can't carry a single state's polls.** It knows only
  regional shares, so Nevada, the one state with a poll, comes out Democrat by 0.1
  against Republican by 0.7 in the forecast. To decide: should "Use current forecast"
  keep each state's own difference from its region?
- **Smaller:** projected seats on the US prediction pages keep notes about the last
  count, such as "Decided in a runoff" (L2 in the same audit).
- **Reuse the Westminster parts.** Phil wants the code to work across elections. Map
  shading, the swing rule (`swingRule`), ranges and tracker chances are shared code
  that turns on with the data or a manifest setting.

## US results: wrong majorities where candidates were added together

Added 2027-01-01 from issue 0012 (Phil accepted making it a separate issue). Nothing planned or
started. The facts are in issue 0012's `assessment.md`, "US".

`data/importers/results/us/nyt/convert.py` adds candidates with the same party key together, so
the real runner-up never reaches the database. In 2018 and 2026, 17 House and Senate races show
a wrong majority, and 15 more between two candidates of one party show 0. 2020, 2022 and 2024
are unchecked: on 2027-01-01 NYT answered 403 for their files, and only 2026 is cached. The fix
needs a converter change and a re-import. Issue 0012 gives results files optional keys for the
real majority and runner-up (`m`, `ru`) that the US can use.
