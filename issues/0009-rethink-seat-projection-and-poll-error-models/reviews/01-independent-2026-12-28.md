# Independent assessment · 2026-12-28 · model logic and backfill safety

Asked for by Phil. A fresh agent (`fable`), not shown review 01, on `52eb9dee`. It read the live database with `mode=ro` only. Claims marked "checked" were confirmed by the planner chat.

**Verdict:** no coding flaw in the model; the evidence for it is weaker than the headline numbers. Per-date writes are safe and resumable; the way back needs one extra step.

## Backfill

1. High · `backup_db.py restore` takes the newest archive (`data/core/backup.py:239`), and an hourly job archives whenever the database has changed, so within an hour of starting the newest is a half-finished run. Checked. Answer: copy the pre-run archive to its own folder and restore from that folder with `backup.restore_latest(archive_dir=...)`.
2. Medium · History moves most at Labour's low point: 2026-03-26 Reform 287 to 342, Labour 133 to 81 (before poll repairs). The before-and-after table should cover more than the latest date.
3. Low · A kill skips the trends rewrite and leaves mixed hashes; rerun from the first old-hash date. A terminal run does not hold the console's run slot. `--apply` downloads again. Polls enter by fieldwork end, not publication.
4. Sound: each date is one transaction; only `model_uns` on map 2 is touched; no orphans; removals match id and URL together; the backup is integrity-checked.

## Model

5. Medium · From real campaign polls the centre is worse overall: 133 seats misallocated against 124 (2017 54 to 40, 2019 12 to 21, 2024 58 to 72). Checked. Known since piece 3; reported, not gated.
6. Medium · "213 against 256" comes from 2024 (28 seats) and 1997 (13); the other eight score 104 against 106. Checked. The thresholds are not over-fitted: 33 settings score 209 to 241, leave-one-out 216.
7. Medium · "15 of 15" is not proof of calibration. Given the actual votes, 90% ranges hold 36 of 50 (72%). Checked; the old model held 32 of 50.
8. Medium, judgement · The map count is not the middle of its range. Reform on today's polls: map 45, simulated median 77, range 29 to 163. Predates this work, but the page now leads with it.
9. Medium, judgement · The falling spread (0.59) leans on Labour 1997 to 2001; 0.41 without it. Where the rule gives over 0.3, the measured value averages 0.27 lower.
10. Low · In the blend, a weak seat can lose slightly more at a 25% fall than at a 40% one. The 0.82 stretch moves at most 5 seats today.

Not checked by it: importer fixes, repair downloads, validation report, export, front end, a restore drill.
