# Westminster uncertainty validation

Run the offline acceptance harness from `data/`:

```bash
./election_data/bin/python models/westminster/validate_westminster_uncertainty.py
```

This reads the configured SQLite database with `mode=ro` and `query_only`,
uses the committed final-poll evidence, the measured swing types in
`models/westminster/uncertainty_calibration_report.json`, the current uncertainty config
and frozen 22 October 2026 aggregate model inputs, and writes only
`models/westminster/uncertainty_validation_report.json`. It does not rerun or persist a forecast. The console's Westminster → Uncertainty →
Validation page (`/westminster/uncertainty/validation`) displays this saved report
and flags a changed config.

For an explicit input set and scratch output:

```bash
./election_data/bin/python models/westminster/validate_westminster_uncertainty.py \
  --database /path/to/elections.db \
  --replay /path/to/westminster-latest.npz \
  --output /tmp/westminster-validation.json
```

`--inputs` selects an alternate frozen aggregate-input fixture; `--replay` instead
uses an explicitly selected, supported raw-draw archive. The default fixture
contains shares, turnout, IDs and names, with the original archive SHA, config,
seed and input fingerprint. It contains no individual polls or simulated draws.
Its schema, content hash, source config hash and original input fingerprint
are checked before simulation, so raw-draw format upgrades do not lose the
baseline comparison.

`--config` and `--final-polls` select alternate local evidence. Default draw
counts are 4,000 for the historical checks and 10,000 for each runtime check;
`--simulations` and `--replay-simulations` override them. `--skip-replay`
explicitly omits runtime diagnostics. Missing
required inputs fail without replacing the report. Changing environment
variables is unnecessary: `--database` names the exact read-only input.

The report records config, historical-input, calibration-report, replay-input and source
hashes, fixed seeds, draw counts and NumPy version. Repeating the command with the
same inputs and source produces the same report. Runtime diagnostics identify
the original date, original archive and both saved and evaluated configs and
kernels; they evaluate current settings on frozen inputs even if polling has
moved on.

Historical seat-total and favourite-reliability checks condition on **actual
regional votes**. They use the rule for large falls, the fitted seat scale and a
swing-type draw for each party, with the held-out election left out of both fits. They
are not an end-to-end forecast backtest: that is the
[backtest](models.md#backtest-the-westminster-model). Only four transitions and nine
national final-poll elections are available. Any new conversion-error component must also
be added to this conditional experiment before its historical coverage can validate that
component.
Runtime bias and Monte Carlo precision use the real model kernel.

**The committed report predates the per-party swing-type draw and the rule for large
falls**, and the console flags its config as changed. It describes a flat swing with one
shared draw of SD 0.38: 12/20 seat-total cells covered at 90%, 34/396 (8.59%) of 2024
≥95% favourites lost under held-out scales and 28/371 (7.55%) under the then current
ones, and 30/35 (85.7%) national cells covered with lead z RMS 1.177. Rerun the harness
to replace it.

## Swing type in the simulation

Each simulated election has its own regional swing for each party: the central swing plus
the national and regional polling errors. The
[rule for large falls](models.md#how-a-westminster-regional-swing-reaches-the-seats) is
applied to that simulated swing, so the same party can fall flat in one simulation and
proportionally in another.

A random part λ is then added to the rule's fraction, because parties depart from the
rule. **Each party has its own draw**, one per simulated election and independent of the
other parties'. The draw is multiplied by `sigma_lambda_fall` in regions where the
party's simulated swing is negative and by `sigma_lambda_rise` where it is positive. The
total fraction is kept between −0.25 and 1.5. λ applies only to named parties with at
least `lambda_min_share` in the region; that threshold does not affect the rule for large
falls.

The console shows the spread each party uses in the uncertainty budget, and each party's
draw, spread and total fraction in a simulated seat's breakdown.

### Where the two spreads come from

A case is a named party on at least 3% of the Great Britain vote whose share then moved
by 2 points or more. *Measured* is how proportional its change was over the seats it
stood in both times: 0 is flat, 1 fully proportional. *Rule* is what the rule gives the
same regional swings. The spread is the root mean square of measured less rule, because
each draw is added to the rule.

**Keeping the total between −0.25 and 1.5 shifts and narrows the simulated errors**, so
they are not centred exactly on the rule:

| Direction | Rule | Mean error | RMS error |
|-|-|-|-|
| Falling, SD 0.59 | 0 | +0.13 | 0.44 |
| Falling, SD 0.59 | 0.5 | +0.02 | 0.51 |
| Falling, SD 0.59 | 1 | −0.06 | 0.49 |
| Rising, SD 0.28 | 0 | +0.03 | 0.24 |

Falling parties, **SD 0.59** over 11 cases:

| Election | Party | GB swing | Measured | Rule | Difference |
|-|-|-|-|-|-|
| 1983→1987 | Liberal Democrats | −2.9 | −0.20 | 0.29 | −0.49 |
| 1987r→1992 | Liberal Democrats | −4.8 | +0.24 | 0.62 | −0.38 |
| 1992n→1997 | Conservative | −11.3 | +0.51 | 0.64 | −0.13 |
| 1997→2001 | Labour | −2.4 | +1.51 | 0.02 | +1.49 |
| 2001n→2005 | Labour | −5.8 | +0.99 | 0.16 | +0.83 |
| 2005n→2010 | Labour | −6.5 | +0.41 | 0.59 | −0.17 |
| 2010→2015 | Liberal Democrats | −15.5 | +0.43 | 1.00 | −0.57 |
| 2015→2017 | Green | −2.2 | +0.66 | 1.00 | −0.34 |
| 2015→2017 | UKIP | −11.0 | +0.83 | 1.00 | −0.17 |
| 2017→2019 | Labour | −8.1 | +0.16 | 0.39 | −0.22 |
| 2019n→2024 | Conservative | −20.4 | +0.83 | 0.98 | −0.16 |

Rising parties, **SD 0.28** over 9 cases:

| Election | Party | GB swing | Measured | Rule | Difference |
|-|-|-|-|-|-|
| 1983→1987 | Labour | +3.3 | +0.57 | 0.00 | +0.57 |
| 1987r→1992 | Labour | +3.7 | +0.29 | 0.00 | +0.29 |
| 1992n→1997 | Labour | +9.2 | +0.07 | 0.00 | +0.07 |
| 2001n→2005 | Liberal Democrats | +3.8 | −0.23 | 0.00 | −0.23 |
| 2005n→2010 | Conservative | +3.7 | −0.32 | 0.00 | −0.32 |
| 2010→2015 | UKIP | +9.7 | +0.23 | 0.00 | +0.23 |
| 2015→2017 | Labour | +9.8 | +0.22 | 0.00 | +0.22 |
| 2015→2017 | Conservative | +5.8 | −0.05 | 0.00 | −0.05 |
| 2017→2019 | Liberal Democrats | +4.3 | −0.04 | 0.00 | −0.04 |

**The falling spread leans on one small move.** Labour's 2.4-point fall in 2001 supplies
57% of the sum of squares. A small fall gives a noisy measurement, and all cases count
equally.

To rerun the fit, from `data/`:

```bash
./election_data/bin/python models/westminster/fit_swing_types.py
```

It never opens the database and writes nothing. It needs all ten
[backtest](models.md#backtest-the-westminster-model) pairs, so the local file must be
present. `calibrate_uncertainty.py` makes the same fit and writes it to the settings and
the calibration report.

The script also prints what a refit of the other scales would give, which nothing
applies: `sigma_seat` 4.05 on all ten pairs and 4.44 on the committed six, against 4.90
in use; `sigma_reg` 2.52 on the three campaigns, against 1.5 in use. Part of the regional
figure is the coarse areas of the campaign polls, not regional polling error.

## Archived upgrade scripts and the evidence builder

`SIMULATIONS_PATH` (see `.env_example`; default
`~/dbs/simulations/westminster-latest.npz`) is where each
Westminster model run saves its raw Monte Carlo draws, unless run with
`--no-raw-sims`. The console's Explore simulations pages read that file. It is
reproducible and not part of the database backups.

An existing database once needed five one-off scripts, run in this order. They now
live in `archive/`, are not maintained, and **may no longer run**; a fresh setup uses
`scripts/rebuild_database.py` instead, which builds the current schema and data.
The record, for reference:

1. `archive/migrate_add_poll_bases.py` created `poll_bases`.
2. `archive/migrate_add_model_uncertainty.py` created `model_uncertainty`.
3. `archive/repair_poll_records.py` fixed wrong sample sizes and dates.
4. `archive/repair_regional_poll_rows.py` fixed wrong regional shares.
5. `archive/backfill_poll_bases.py` filled `poll_bases` from the sources.

Steps 3 to 5 re-fetched poll sources, and step 5's matching relied on the values steps 3
and 4 corrected, which fixed the order.

`models/westminster/build_final_poll_errors.py PATH/TO/PollBase.xlsx` is separate and
needs no database: it rebuilds
`data/models/westminster/uk_final_poll_errors.json` from a new PollBase edition, and
`models/westminster/calibrate_uncertainty.py` then reads that table.
