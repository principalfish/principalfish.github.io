# Todo

Ideas and follow-ups not yet planned. When one is picked up, it goes through
`/planner build` (or `/quick-build` if small) and comes off this list.

## UK general elections back to 1987 on the map

GitHub issue 95, written 2026-12-28 (Phil: "write a GH issue to display elections back
oto 1987"). Replaces the pre-2010 maps note of 2026-11-08. Nothing planned or started.

Covers 1987, 1992, 1997, 2001 and 2005. The first question is whether the old boundary
shapes can be published. Also reusable: per-seat 1997, 2001 and 2005-notional results
were fetched and audited into a fixture since removed from master; read it with
`git show 44dd8336:data/models/westminster/historical-transitions-v1.json`.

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

## Holyrood forecast: uncertainty, poll fixes and direction

GitHub issue 97.

Added 2026-12-26 (Phil). Its own issue, after the Westminster one (0009). Nothing
planned or started; the analysis below is held, not agreed.

What is known, from `issues/0009-rethink-seat-projection-and-poll-error-models/direction.md`
section 12:

- **A fault in the stored polls.** In 26 stored Holyrood polls from 2026-03-31 to
  2026-05-05, Reform's figure is recorded under the Alba Party, Reform shows 2 to 4%,
  and the rows sum to 110 to 119. This is why the last 2026 prediction had Reform on
  12 seats against 17. The cause in
  `data/importers/polls/holyrood/holyrood_wikipedia_import.py` is not traced. Needs the
  importer fixed, the stored polls repaired, and a check that a poll's rows sum to
  about 100.
- **No uncertainty.** The Holyrood model has no simulation or ranges, and shares no
  projection or uncertainty code with Westminster.
- **The Westminster rule did not help.** On three election pairs given the actual
  votes, flat swing misallocates 13 of 387 seats; letting falling parties lose in
  proportion misallocates 16 or 17. Three elections is a small sample, so the issue
  should test its own direction.
- **Untested:** the poll average (28-day half-life over a year) against a faster one,
  and anything end to end, because the fault above blocked a rebuild.
- **Before Holyrood's prediction page is turned on:** its list seats treat "Others" as
  one party, so a small edit gives it seats nobody won (HR1 to HR3 in issue 0009's
  `analysis/predict-page-audit.md`).
- **Reuse the Westminster parts** (map shading, swing rule, ranges, tracker chances):
  shared code that turns on with the data or a manifest setting.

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
