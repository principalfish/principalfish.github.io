# Holyrood forecast: poll repairs, uncertainty and direction

_GitHub text before the plan replaced it, last updated 2026-12-28T20:00:14Z_

_For after #92, and before the US work in #96. Nothing is planned or started._

The Holyrood counterpart of #92: repair the polls, give the forecast ranges, and decide which seat rule suits it.

## Faults to fix alongside

- [ ] **Reform's polls are recorded under Alba.** This affects 26 stored polls from 31 March to 5 May 2026: Reform shows 2 to 4%, and each poll's rows add up to 110 to 119. It is why the last 2026 prediction gave Reform 12 seats when it won 17. The cause in the importer has not been traced. It needs the importer fixed, the stored polls repaired, and a check that each poll adds up to about 100.
- [ ] **The prediction page can give "Others" seats nobody won.** The list seats treat "Others" as one party, so a small edit can give it two. The page is switched off for Holyrood today; fix this before turning it on.
- [ ] **Two smaller faults on the same page:** a shared link does not remember whether the Constituency or List tab was open, and a list seat can look changed when only the order of the winners differs.

The prediction page faults are HR1 to HR3 in the [prediction page audit](https://github.com/principalfish/principalfish.github.io/blob/planner/issues/0009-rethink-seat-projection-and-poll-error-models/analysis/predict-page-audit.md).

## What is known about the forecast

- It has no simulation or ranges.
- Westminster's new seat rule did not help here. Given the actual votes at three elections, the present flat swing gets 13 of 387 seats wrong; letting falling parties lose in proportion gets 16 or 17 wrong. Three elections is a small sample, so this needs its own test.
- Not tested yet: a faster poll average than today's (28-day half-life over a year), or the forecast from start to finish, because the poll fault blocked a rebuild.

The analysis so far is in section 12 of the [direction notes](https://github.com/principalfish/principalfish.github.io/blob/planner/issues/0009-rethink-seat-projection-and-poll-error-models/direction.md).

## Reuse from Westminster

Map shading by certainty, the ranges, the tracker's chances and the seat rule for large falls are shared code. They turn on with the data or a manifest setting, so Holyrood should be able to use them once its forecast supplies it.

