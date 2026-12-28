# Research, 2026-12-28

Asked for by Phil: three independent `fable` agents, read only, with web research. `brief.md` is what they were all given. Downloaded data is not stored here (YouGov's file is non-commercial with attribution; others have no stated terms).

- `augment/report.md`: additions to the current model. Range test rerun by the planner chat (`t5_ranges.py`): engine 36 of 50, shared error per contest type 43 to 45.
- `alternatives/report.md`: other kinds of model. Rerun by the planner chat: learned regression 186 against 213, but 28 and 87 on 1997 and 2024 when it never sees a landslide.
- `mrp/report.md`: whether to build MRP. Not rerun.

## Planner's reading

1. SUPERSEDED by the last section (Phil's regional-sum point): one shared error per type of contest in the simulation. The only tested fix for ranges that hold 36 of 50 given the actual votes. Moves no seat count. Caveats: from real campaign polls the ranges already held 15 of 15, so there it only widens them; no history for Reform contests; 2024 still holds 1 of 5.
2. Next issue: borrow the seat pattern from several published MRPs. The only thing found that improves the count given the actual votes (2024: 81 to 24; 2019: level at 10). Two elections, manual downloads, reuse terms to settle, no pattern for early dates.
3. Next issue: remove standing differences between pollsters. Steadier line, no evidence of better accuracy. Measure it after the YouGov repair, since YouGov was missing from the test.
4. Small, any time: published MRP totals beside ours in the console.
5. Not now: a new model, our own MRP, a tactical term, voter flows, shifting the centre for polling error.

Summed win chances instead of leaders: 213 to 190 in one approximation, 256 to 236 for the old rule, 122 to 117 from campaign polls. The page keeps leaders, as Phil decided, so the table matches the map.

## Size of the shared error (planner's check, `check/tau.py`)

Taking out the noise in small contest types, the shared error is 1.23 points added to the leader and taken from the runner-up (left one out: 1.00 to 1.31, 68 observations). Ranges then hold 42 or 43 of 50 (three seeds), against 36 now. Use this size: the agent's 1.9, which holds 45, counts chance scatter in small groups as real error.

## Do the contest errors point a way, and do they add up? (`check/contest.py`, `check/compare.py`, `check/results.txt`)

Phil asked for both before building anything.

- **No usable direction.** Over 68 contest errors the mean is -0.13 (standard error 0.23). Adding the average past error, learned from the other nine elections, moves the misallocated total from 213 to 210: better in five elections, worse in five.
- **They do add up.** Given the actual regional votes, a party's errors across a region's contests cancel to within 0.1 to 0.5 points on average (1.4 at most; the rest is the floor at zero and the rescaling).
- **The earlier range test broke that rule,** so part of its gain was extra regional vote error, which the simulation already has from the polls. With each region's totals held, and the contest error scaled back up to its measured size, ranges hold 39 or 40 of 50 (three seeds), not 42 to 45. 2024 stays at 1 of 5.
- **Planner's reading now: not worth adding.** Three or four more of 50, all near misses, and no history for Reform contests.
