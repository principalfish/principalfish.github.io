#!/usr/bin/env python3
"""Run a regional UNS simulation and persist results as a new model_uns election."""

from __future__ import annotations

import argparse
import csv
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import text

DATA_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = DATA_DIR.parent
TREND_CACHE_META_JSON = (
    REPO_ROOT / "electionmaps" / "data" / "results" / "model_output_trends_meta.json"
)
# Default baseline election the projection swings from (override with --baseline-election-name).
# Bump to the latest general election once it lands. Mirrors Holyrood's BASELINE_ELECTION_NAME.
BASELINE_ELECTION_NAME = "2024 General Election"

from core.config import DatabaseConfig
from core.db import Database
from core.schema import Election, Map, Region
from models.support.cli import (
    single_date_window,
    validate_date_range,
    validate_date_window,
    validate_day_count,
    validate_half_life,
    validate_run_arguments,
)
from models.support.history import HistoryRecomputationError
from models.support.io import (
    OutputPublicationError,
    publish_json,
    validate_output_target,
)
from models.support.monte_carlo import (
    DrawsMeta,
    SimulationInputs,
    SimulationRun,
    build_simulation_inputs,
    run_simulations,
    save_draws,
)
from models.support.persistence import (
    OutputVote,
    UncertaintyPayload,
    UncertaintyStoreError,
    delete_outputs,
    latest_saved_run,
    output_dates,
    replace_output,
    westminster_uns_scope,
)
from models.support.poll_bases import PollNIndex
from models.support.polling import (
    PollAggregation,
    PollContributor,
    PollSource,
    effective_pollster_weight,
    select_poll_endpoint,
)
from models.support.swing import (
    fall_fraction,
    proportional_fraction,
    proportional_swing,
    share_after_swing,
)
from models.support.trends import (
    default_trend_path,
    publish_trends,
    trend_batch,
    validate_trend_scope,
)
from models.support.uncertainty import (
    AverageVariance,
    UncertaintyConfig,
    UncertaintyError,
    load_uncertainty_config,
)
from models.westminster.poll_areas import (
    RegionBaseline,
    apply_area_swings,
    find_areas,
)
from models.westminster.poll_average import (
    PollAverageConfig,
    PollAverageConfigError,
    PollAveraging,
    averaging_for,
    cap_pollster_weights,
    load_poll_average_config,
)
from models.westminster.regional_correction import correct_regional_averages
from models.westminster.westminster_uncertainty import (
    NI_POLLING_EXCLUSION,
    NI_REGION_NAME,
    PollKey,
    PollSample,
    WestminsterPollAggregation,
    exclude_polling_regions,
    poll_sample,
    split_averages,
    uncertainty_payload,
)

TREND_CACHE_JSON = default_trend_path("westminster")


def default_sqlite_path() -> Path:
    """The configured database file, read from the environment on every call.

    Deliberately not a module constant: a path computed at import is whatever
    ``.env`` said when the module was first loaded, so a test (or any caller)
    that points ``DATABASE_PATH`` elsewhere afterwards would still write — and
    delete — against the original database.
    """
    return Path(DatabaseConfig.from_env().database_path)


def database_file(db: Database) -> Path:
    """The SQLite file ``db`` is connected to.

    The raw-``sqlite3`` writers below take a path rather than a
    :class:`Database`; the orchestration passes this one so a run writes to the
    same database it read its polls and baseline from.
    """
    return Path(db.config.database_path)


def _output_map_id(db: Database, map_name: str) -> int:
    poll_map = db.get_map_by_name(map_name)
    if poll_map is None:
        raise ValueError(f"Map not found: {map_name}")
    return poll_map.id


# Merge "Other" (named independents, id=7) into "Others" (catch-all aggregate, id=15)
# so that poll data reported under "Other" is applied to the same party that holds the
# ~555 baseline seats.  Without this alias, "Other" accumulates a large positive swing
# (polls show ~5 % vs a near-zero baseline) while "Others" keeps a zero swing, producing
# spurious "Others" wins in the seat projection.
PARTY_ID_ALIASES: dict[int, int] = {7: 15}


@dataclass
class SimulationConfig:
    """Configuration parameters for a single UNS simulation run.

    Attributes:
        map_name: Display name of the electoral map used to look up seats and regions.
        baseline_election_name: Display name of the election whose actual results form
            the vote-share and seat baseline.
        as_of_date: Upper bound for poll fieldwork end dates; the simulation projects
            the state of play as of this date.
        since_date: Lower bound for poll fieldwork end dates; only polls whose
            fieldwork ended on or after this date are included.
        half_life_days: Exponential decay half-life in days applied when weighting
            polls by recency. Larger values give older polls more weight. This and
            ``since_date`` are the values used, whatever ``poll_average`` would give.
        output_csv: Optional filesystem path for writing the projected seat CSV.
            If None, no CSV is written.
        dry_run: If True, perform all calculations but skip DB writes and trend
            cache updates.
        uncertainty: Monte Carlo settings, or None for the legacy deterministic
            programmatic API. The CLI loads the calibrated settings by default.
        keep_raw: Save raw simulations after a successful database write. The
            orchestration disables this for earlier retrospective dates.
        poll_average: Settings of the poll average, which hold the limit on one
            pollster's weight. The settings file by default.
        is_half_life_explicit: Whether the half-life was asked for, rather than taken
            from ``poll_average``. It changes no projection, only the stored record
            of how the polls were weighed.
        is_window_explicit: The same for the polling window.
    """

    map_name: str
    baseline_election_name: str
    as_of_date: date
    since_date: date
    half_life_days: float
    output_csv: str | None
    dry_run: bool
    uncertainty: UncertaintyConfig | None = None
    keep_raw: bool = True
    poll_average: PollAverageConfig = field(default_factory=load_poll_average_config)
    is_half_life_explicit: bool = True
    is_window_explicit: bool = True

    def __post_init__(self) -> None:
        validate_half_life(self.half_life_days)
        validate_date_window(self.since_date, self.as_of_date)

    def dated(
        self, as_of: date, half_life_days: float | None, window_days: int | None
    ) -> SimulationConfig:
        """The same run for another date, with that date's half-life and window.

        The two values are the ones asked for; None takes the settings' own.
        """
        averaging = PollAveraging.for_run(
            as_of,
            self.poll_average,
            half_life_days=half_life_days,
            window_days=window_days,
        )
        return replace(
            self,
            as_of_date=averaging.as_of,
            since_date=averaging.since,
            half_life_days=averaging.half_life_days,
            is_half_life_explicit=averaging.is_half_life_explicit,
            is_window_explicit=averaging.is_window_explicit,
        )


@dataclass
class SeatRef:
    """Lightweight reference to a seat row fetched from the database.

    Attributes:
        id: Primary key of the seat.
        region_id: ID of the region this seat belongs to, or None if the seat
            has no region assignment.
        seat_name: Human-readable display name of the seat.
    """

    id: int
    region_id: int | None
    seat_name: str = ""


@dataclass
class LatestPollUsage:
    """Records metadata about the most recent poll consumed during a simulation run.

    Used to populate the trend cache metadata JSON and the summary snippet printed
    at the end of each run.

    Attributes:
        pollster: Name of the polling company that conducted the poll.
        fieldwork_start: First day of the fieldwork period (inclusive).
        fieldwork_end: Last day of the fieldwork period (inclusive).
    """

    pollster: str
    fieldwork_start: date
    fieldwork_end: date
    poll_id: int = field(default=-1, compare=False)


def existing_trend_dates(
    trend_cache_json: Path | None = None,
    sqlite_path: Path | None = None,
    *,
    map_id: int,
) -> set[date]:
    """Return successful dates from the scoped SQLite archive.

    Cache dates lack model/map ownership and cannot establish a completed run.
    The cache path argument remains for compatibility.
    """
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    return output_dates(sqlite_path, westminster_uns_scope(map_id))


def dates_to_run_for_cfg(
    cfg: SimulationConfig,
    sqlite_path: Path | None = None,
    *,
    map_id: int,
) -> list[date]:
    """Determine which simulation dates must be run for the given configuration.

    In dry-run mode only ``cfg.as_of_date`` is returned.

    Otherwise the function compares the existing trend cache dates against
    ``cfg.as_of_date`` and returns any calendar-day gaps between the most-recent
    cached date and ``cfg.as_of_date``. If there are no gaps the list contains
    only ``cfg.as_of_date``.

    Args:
        cfg: The simulation configuration, used for ``as_of_date`` and ``dry_run``.
        sqlite_path: Path to the SQLite archive file, passed to
            :func:`existing_trend_dates`. ``None`` resolves the configured
            database when called.

    Returns:
        An ordered list of dates to simulate, oldest first.
    """
    if cfg.dry_run:
        return [cfg.as_of_date]

    existing = existing_trend_dates(sqlite_path=sqlite_path, map_id=map_id)
    previous_dates = [value for value in existing if value < cfg.as_of_date]
    if not previous_dates:
        return [cfg.as_of_date]

    previous = max(previous_dates)
    missing: list[date] = []
    current = previous + timedelta(days=1)
    while current <= cfg.as_of_date:
        if current not in existing:
            missing.append(current)
        current += timedelta(days=1)

    if missing:
        return missing
    return [cfg.as_of_date]


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for single-date or retrospective simulation mode.

    Single-date flags (default mode):

    - ``--as-of-date`` (ISO date, optional): upper-bound date for poll inclusion.
    - ``--as-of-days-back`` (int ≥ 0, default 0): fallback when ``--as-of-date`` absent.
    - ``--since-date`` (ISO date, optional): lower-bound date for poll inclusion.
    - ``--since-days-back`` (int ≥ 0): fallback when ``--since-date`` absent. With
      neither, the window comes from ``poll_average_config.json``.
    - ``--output-csv`` (str, optional): path for projected seat output CSV.
    - ``--no-archive`` (flag): skip auto-archiving after simulation.

    Retrospective mode (triggered by ``--start-date`` + ``--end-date``):

    - ``--start-date`` (ISO date): first date to simulate.
    - ``--end-date`` (ISO date): last date to simulate.
    - ``--lookback-days`` (int ≥ 0): poll history window per date. By default each
      date gets the window ``poll_average_config.json`` gives it.
    - ``--reset-existing`` / ``--no-reset-existing``: recompute dates while retaining previous results until replacement succeeds (default: enabled).
    - ``--continue-on-error`` (flag): finish other dates, then report failures with a non-success outcome.
    - ``--progress-every`` (int, default 25): print progress every N successes.

    Shared flags:

    - ``--map-name``, ``--baseline-election-name``, ``--dry-run``.
    - ``--half-life-days`` (float > 0): poll-weighting half-life, by default the one
      ``poll_average_config.json`` gives each date. A window not given follows from it.
    - ``--simulations`` (int, optional): Monte Carlo elections per date; the
      calibrated configuration's count when absent.
    - ``--no-uncertainty`` (flag): run only the deterministic projection,
      without uncertainty or raw draws.
    - ``--no-raw-sims`` (flag): store uncertainty summaries without writing
      the raw simulations file.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--map-name", default="UK Constituencies post 2022")
    parser.add_argument(
        "--baseline-election-name",
        default=BASELINE_ELECTION_NAME,
        help=f"Baseline election the projection swings from (default: {BASELINE_ELECTION_NAME!r})",
    )
    parser.add_argument(
        "--half-life-days",
        type=float,
        default=None,
        help="Days over which a poll's weight halves (default: poll_average_config.json)",
    )
    parser.add_argument(
        "--simulations",
        type=int,
        default=None,
        help="Monte Carlo elections per date (default: calibrated configuration)",
    )
    parser.add_argument(
        "--no-uncertainty",
        action="store_true",
        help="Run only the deterministic projection, without uncertainty or raw draws",
    )
    parser.add_argument(
        "--no-raw-sims",
        action="store_true",
        help="Store uncertainty summaries without writing the raw simulations file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute without writes, except explicitly requested --output-csv previews",
    )
    # Single-date flags
    parser.add_argument("--as-of-days-back", type=int, default=0)
    parser.add_argument(
        "--since-days-back",
        type=int,
        default=None,
        help="Start of the polling window (default: poll_average_config.json)",
    )
    parser.add_argument("--as-of-date", default=None)
    parser.add_argument("--since-date", default=None)
    parser.add_argument(
        "--output-csv",
        default=None,
        help="Write projected votes and a sibling regional-differences CSV, including in dry runs",
    )
    # Retrospective mode flags
    parser.add_argument(
        "--start-date",
        default=None,
        help="First date for retrospective backfill (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end-date",
        default=None,
        help="Last date for retrospective backfill (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=None,
        help="Polling window per retrospective date (default: poll_average_config.json)",
    )
    parser.add_argument(
        "--reset-existing",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Recompute dates, retaining previous results until each replacement succeeds (default: enabled)",
    )
    parser.add_argument("--continue-on-error", action="store_true")
    parser.add_argument("--progress-every", type=int, default=25)
    return parser.parse_args()


def _uncertainty_from_args(args: argparse.Namespace) -> UncertaintyConfig | None:
    """Enable calibrated uncertainty unless explicitly disabled."""
    simulations = getattr(args, "simulations", None)
    if simulations is not None and simulations <= 0:
        raise ValueError("--simulations must be positive")
    if getattr(args, "no_uncertainty", False):
        return None
    config = load_uncertainty_config()
    return config if simulations is None else replace(config, simulations=simulations)


def _automatic_window_days(
    args: argparse.Namespace, config: PollAverageConfig
) -> Callable[[date], int]:
    """The settings' polling window for a date, given any explicit half-life."""
    return lambda as_of: averaging_for(
        as_of, config, half_life_days=args.half_life_days
    )[1]


def _has_explicit_window(args: argparse.Namespace) -> bool:
    return bool(args.since_date) or args.since_days_back is not None


def _build_config_from_args(args: argparse.Namespace) -> SimulationConfig:
    """Construct a SimulationConfig from parsed single-date CLI arguments.

    Parses ``--as-of-date``/``--as-of-days-back`` and ``--since-date``/``--since-days-back``
    into concrete dates, validates ordering, and populates a ``SimulationConfig``. A
    half-life or window not given comes from the poll average settings.

    Args:
        args: Parsed argument namespace from :func:`parse_args`.

    Returns:
        A ``SimulationConfig`` with ``as_of_date``, ``since_date``, and other
        simulation parameters populated from the CLI arguments.

    Raises:
        ValueError: If ``since_date`` is later than ``as_of_date``.
    """
    poll_average = load_poll_average_config()
    since_date, as_of_date = single_date_window(
        args, date.today(), _automatic_window_days(args, poll_average)
    )
    half_life_days, _window = averaging_for(
        as_of_date, poll_average, half_life_days=args.half_life_days
    )
    return SimulationConfig(
        map_name=args.map_name,
        baseline_election_name=args.baseline_election_name,
        as_of_date=as_of_date,
        since_date=since_date,
        half_life_days=half_life_days,
        output_csv=args.output_csv,
        dry_run=args.dry_run,
        uncertainty=_uncertainty_from_args(args),
        keep_raw=not getattr(args, "no_raw_sims", False),
        poll_average=poll_average,
        is_half_life_explicit=args.half_life_days is not None,
        is_window_explicit=_has_explicit_window(args),
    )


def reset_existing_model_outputs(
    start_date: date,
    end_date: date,
    sqlite_path: Path | None = None,
    trend_cache_json: Path | None = None,
    *,
    map_id: int,
) -> tuple[int, int, int]:
    """Delete scoped model_uns dates and reconstruct its trend cache.

    Only the specified map, model type and supported dated names are selected.
    The cache is reconstructed from remaining scoped database rows and published atomically.

    Args:
        start_date: Inclusive lower bound of the date range to clear.
        end_date: Inclusive upper bound of the date range to clear.
        map_id: The resolved map whose model outputs belong to this operation.
        sqlite_path: Path to the SQLite archive file. ``None`` resolves the
            configured database when called.
        trend_cache_json: Path to the trend cache JSON. ``None`` reads the
            module's ``TREND_CACHE_JSON`` when called.

    Returns:
        A 3-tuple ``(deleted_elections, deleted_votes, stripped_csv_rows)``; the compatibility third field is always zero.
    """
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    trend_cache_json = (
        trend_cache_json if trend_cache_json is not None else TREND_CACHE_JSON
    )
    if not sqlite_path.exists():
        return 0, 0, 0
    validate_trend_scope(sqlite_path, westminster_uns_scope(map_id))
    deleted_elections, deleted_votes = delete_outputs(
        sqlite_path, westminster_uns_scope(map_id), start_date, end_date
    )

    stripped_json_entries = 0
    publish_trends(sqlite_path, westminster_uns_scope(map_id), trend_cache_json)

    return deleted_elections, deleted_votes, stripped_json_entries


def run_retrospective(db: Database, args: argparse.Namespace) -> None:
    """Run daily UNS simulations across a date range for retrospective backfill.

    A run that gets through its dates, and is not a dry run, writes the latest-poll
    metadata for the last date that worked, when no later run is stored.

    Args:
        db: Open Database instance.
        args: Parsed CLI arguments containing start_date, end_date, lookback_days,
            half_life_days, reset_existing, continue_on_error, progress_every,
            dry_run, map_name, and baseline_election_name.

    Raises:
        ValueError: If ``end_date`` is before ``start_date``, ``lookback_days``
            is negative, or ``half_life_days`` is not positive.
        Exception: Re-raises any exception thrown by ``run_simulation`` for a
            given date when ``args.continue_on_error`` is ``False``.
    """
    start_date = date.fromisoformat(args.start_date)
    end_date = date.fromisoformat(args.end_date)

    validate_date_range(start_date, end_date)
    if args.lookback_days is not None:
        validate_day_count(args.lookback_days, "--lookback-days")
    if not args.dry_run:
        validate_output_target(TREND_CACHE_META_JSON, database=database_file(db))
    poll_average = load_poll_average_config()
    first = SimulationConfig(
        map_name=args.map_name,
        baseline_election_name=args.baseline_election_name,
        as_of_date=start_date,
        since_date=start_date,
        half_life_days=poll_average.half_life_days,
        output_csv=None,
        dry_run=args.dry_run,
        uncertainty=_uncertainty_from_args(args),
        poll_average=poll_average,
    ).dated(start_date, args.half_life_days, args.lookback_days)

    _, baseline, _ = resolve_simulation_scope(db, first)
    build_baseline_vote_state(db, baseline.id, {})

    with trend_batch(
        database_file(db),
        westminster_uns_scope(_output_map_id(db, args.map_name)),
        TREND_CACHE_JSON,
        enabled=not args.dry_run,
    ):
        if args.reset_existing:
            print(
                "RESET skipped for dry-run mode"
                if args.dry_run
                else "RESET recomputing dates; previous results retained until replacement succeeds",
                flush=True,
            )

        current = start_date
        success_count = 0
        failed_count = 0
        failures: list[tuple[str, str]] = []
        last_success: tuple[SimulationConfig, LatestPollUsage | None] | None = None

        while current <= end_date:
            try:
                cfg = replace(
                    first.dated(current, args.half_life_days, args.lookback_days),
                    keep_raw=current == end_date
                    and not getattr(args, "no_raw_sims", False),
                )
                election_name, projected_votes, _, _, latest_poll_usage = (
                    run_simulation(db, cfg)
                )
                success_count += 1
                last_success = cfg, latest_poll_usage

                if args.progress_every > 0 and success_count % args.progress_every == 0:
                    print(
                        f"PROGRESS success={success_count} failed={failed_count} "
                        f"as_of={current.isoformat()} election={election_name} "
                        f"rows={len(projected_votes)}",
                        # Into a pipe, lines would otherwise wait for a full buffer:
                        # the console would show nothing for many dates, and a run
                        # whose console has gone would carry on without it.
                        flush=True,
                    )
            except Exception as exc:
                failed_count += 1
                failures.append((current.isoformat(), str(exc)))
                print(f"ERROR as_of={current.isoformat()} err={exc}", flush=True)
                if not args.continue_on_error:
                    raise

            current += timedelta(days=1)

        print("SUMMARY")
        print(f"START={start_date.isoformat()} END={end_date.isoformat()}")
        lookback = "auto" if args.lookback_days is None else args.lookback_days
        half_life = "auto" if args.half_life_days is None else args.half_life_days
        print(f"LOOKBACK_DAYS={lookback} HALF_LIFE_DAYS={half_life}")
        print(f"DRY_RUN={args.dry_run}")
        print(f"SUCCESS={success_count} FAILED={failed_count}")

        if failures:
            print("FAILURES")
            for when, message in failures:
                print(f"{when}\t{message}")

        if last_success is not None and not args.dry_run:
            _write_meta_if_latest_run(db, *last_success)

        if failures:
            raise HistoryRecomputationError(failures)


def delete_model_uns_for_as_of_date(
    as_of_date: date,
    sqlite_path: Path | None = None,
    *,
    map_id: int,
) -> tuple[int, int]:
    """Delete only this model/map/date and its supported legacy run names."""
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    return delete_outputs(
        sqlite_path, westminster_uns_scope(map_id), as_of_date, as_of_date
    )


def weighted_average(weighted_sum: float, total_weight: float) -> float | None:
    """Compute a weighted average from pre-aggregated numerator and denominator.

    Args:
        weighted_sum: Sum of (value × weight) across all observations.
        total_weight: Sum of weights across all observations.

    Returns:
        The weighted average ``weighted_sum / total_weight``, or ``None`` if
        ``total_weight`` is zero or negative.
    """
    if total_weight <= 0:
        return None
    return weighted_sum / total_weight


def resolve_simulation_scope(
    db: Database, cfg: SimulationConfig
) -> tuple[Map, Election, date]:
    """Validate config references and resolve the map, baseline election, and since_date.

    Looks up the map and baseline election by name. If ``cfg.since_date`` is the
    sentinel ``date(1900, 1, 1)``, replaces it with the first day of the baseline
    election year.

    Args:
        db: The active database connection wrapper.
        cfg: The simulation configuration providing map name, baseline election
            name, and since_date.

    Returns:
        A ``(poll_map, baseline, since_date)`` triple where ``since_date`` may
        have been adjusted from the sentinel value.

    Raises:
        ValueError: If the map is not found, the baseline election is not found,
            or the baseline election's ``map_id`` does not match the resolved map.
    """
    poll_map = db.get_map_by_name(cfg.map_name)
    if poll_map is None:
        raise ValueError(f"Map not found: {cfg.map_name}")

    baseline = db.get_election_by_name(cfg.baseline_election_name)
    if baseline is None:
        raise ValueError(f"Baseline election not found: {cfg.baseline_election_name}")
    if baseline.map_id != poll_map.id:
        raise ValueError(
            f"Baseline election map_id={baseline.map_id} does not match map '{cfg.map_name}'"
        )

    since_date = cfg.since_date
    if since_date == date(1900, 1, 1):
        since_date = date(baseline.year, 1, 1)

    return poll_map, baseline, since_date


def fetch_seat_refs(db: Database, map_id: int) -> list[SeatRef]:
    """Fetch all seat rows for a map and return them as ``SeatRef`` objects.

    Queries the ``seats`` table filtered by ``map_id`` and ordered by
    ``seat_name``.

    Args:
        db: The active database connection wrapper.
        map_id: Primary key of the electoral map.

    Returns:
        A list of ``SeatRef`` instances, one per seat on the map.
    """
    with db.session() as session:
        rows = session.execute(
            text(
                """
                SELECT id, region_id, seat_name
                FROM seats
                WHERE map_id = :map_id
                ORDER BY seat_name
                """
            ),
            {"map_id": map_id},
        ).fetchall()

    return [
        SeatRef(
            id=int(row.id), region_id=row.region_id, seat_name=str(row.seat_name or "")
        )
        for row in rows
    ]


def build_reference_data(
    db: Database, map_id: int
) -> tuple[
    list[SeatRef],
    Any,
    dict[int, SeatRef],
    dict[int, Region],
    dict[int, int | None],
    dict[int, str],
    dict[int, float],
    dict[int, str],
]:
    """Load all static reference data needed to run a simulation for a given map.

    Fetches seats, regions, parties, and pollsters from the database and builds
    several lookup dictionaries used throughout the simulation pipeline.

    Args:
        db: The active database connection wrapper.
        map_id: Primary key of the electoral map.

    Returns:
        An 8-tuple containing:

        - **seats** (``list[SeatRef]``): all seats on the map.
        - **regions** (``Any``): raw region objects returned by
          ``db.get_regions_for_map``.
        - **seat_by_id** (``dict[int, SeatRef]``): seats keyed by seat ID.
        - **region_by_id** (``dict[int, Region]``): regions keyed by region ID.
        - **region_by_seat_id** (``dict[int, int | None]``): maps seat ID to its
          region ID (``None`` for unassigned seats).
        - **party_name_by_id** (``dict[int, str]``): party display names keyed by
          party ID.
        - **pollster_weight_by_id** (``dict[int, float]``): pollster credibility
          weights keyed by pollster ID; defaults to ``1.0`` for unweighted
          pollsters.
        - **pollster_name_by_id** (``dict[int, str]``): pollster display names
          keyed by pollster ID.
    """
    seats = fetch_seat_refs(db, map_id)
    regions = db.get_regions_for_map(map_id)
    seat_by_id = {seat.id: seat for seat in seats}
    region_by_id = {region.id: region for region in regions}
    region_by_seat_id = {seat.id: seat.region_id for seat in seats}

    all_parties = db.get_all_parties()
    party_name_by_id = {party.id: party.name for party in all_parties}
    pollster_weight_by_id = {
        pollster.id: effective_pollster_weight(pollster.weight)
        for pollster in db.get_all_pollsters()
    }
    pollster_name_by_id = {
        pollster.id: pollster.name for pollster in db.get_all_pollsters()
    }

    return (
        seats,
        regions,
        seat_by_id,
        region_by_id,
        region_by_seat_id,
        party_name_by_id,
        pollster_weight_by_id,
        pollster_name_by_id,
    )


def build_baseline_vote_state(
    db: Database, baseline_election_id: int, region_by_seat_id: dict[int, int | None]
) -> tuple[
    dict[int, dict[int, float]],
    dict[int, float],
    dict[int, float],
    dict[int, dict[int, float]],
]:
    """Compute per-seat, national, and regional vote-share baselines from a baseline election.

    Aggregates raw vote totals from the baseline election's ``Vote`` rows into
    several baseline structures used to derive swings. Party ID aliases defined
    in ``PARTY_ID_ALIASES`` are applied before aggregation.

    Args:
        db: The active database connection wrapper.
        baseline_election_id: Primary key of the baseline election.
        region_by_seat_id: Maps seat ID to its region ID (``None`` for
            unassigned seats).

    Returns:
        A 4-tuple containing:

        - **seat_party_vote_totals** (``dict[int, dict[int, float]]``): raw vote
          totals keyed by ``seat_id`` then ``party_id``.
        - **national_party_totals** (``dict[int, float]``): summed raw votes
          across all seats, keyed by ``party_id``.
        - **baseline_national_shares** (``dict[int, float]``): national vote
          share percentages (0–100) keyed by ``party_id``.
        - **baseline_region_shares** (``dict[int, dict[int, float]]``): regional
          vote share percentages (0–100) keyed by ``region_id`` then
          ``party_id``.

    Raises:
        ValueError: If the baseline election has no vote rows, or if no
            seat-party vote totals could be derived.
    """
    baseline_votes = db.get_votes_for_election(baseline_election_id)
    if not baseline_votes:
        raise ValueError("Baseline election has no votes")

    seat_party_vote_totals: dict[int, dict[int, float]] = defaultdict(
        lambda: defaultdict(float)
    )
    region_party_totals: dict[int, dict[int, float]] = defaultdict(
        lambda: defaultdict(float)
    )
    region_totals: dict[int, float] = defaultdict(float)
    national_party_totals: dict[int, float] = defaultdict(float)
    national_total = 0.0

    for vote in baseline_votes:
        if vote.vote_total is None or vote.party_id is None:
            continue
        seat_id = vote.seat_id
        party_id = PARTY_ID_ALIASES.get(vote.party_id, vote.party_id)
        value = float(vote.vote_total)
        seat_party_vote_totals[seat_id][party_id] += value

        national_party_totals[party_id] += value
        national_total += value

        region_id = region_by_seat_id.get(seat_id)
        if region_id is None:
            continue
        region_party_totals[region_id][party_id] += value
        region_totals[region_id] += value

    if not seat_party_vote_totals:
        raise ValueError("No baseline seat-party vote totals available")

    baseline_national_shares: dict[int, float] = {}
    if national_total > 0:
        baseline_national_shares = {
            party_id: (value / national_total) * 100.0
            for party_id, value in national_party_totals.items()
        }

    baseline_region_shares: dict[int, dict[int, float]] = defaultdict(dict)
    for region_id, totals in region_party_totals.items():
        denom = region_totals[region_id]
        if denom <= 0:
            continue
        for party_id, value in totals.items():
            baseline_region_shares[region_id][party_id] = (value / denom) * 100.0

    return (
        seat_party_vote_totals,
        national_party_totals,
        baseline_national_shares,
        baseline_region_shares,
    )


def load_region_baseline(
    db: Database, map_id: int, baseline_election_id: int
) -> RegionBaseline:
    """Read what :func:`collect_poll_shares` needs from the baseline election."""
    region_by_seat_id = {
        seat.id: seat.region_id for seat in fetch_seat_refs(db, map_id)
    }
    seat_votes, _, _, region_shares = build_baseline_vote_state(
        db, baseline_election_id, region_by_seat_id
    )
    names = {region.id: region.name for region in db.get_regions_for_map(map_id)}
    return RegionBaseline.from_votes(
        names, seat_votes, region_by_seat_id, region_shares
    )


def aggregate_poll_shares(
    db: Database,
    map_id: int,
    since_date: date,
    as_of_date: date,
    half_life_days: float,
    pollster_weight_by_id: dict[int, float],
    pollster_name_by_id: dict[int, str],
) -> tuple[
    dict[tuple[int | None, int], float],
    dict[tuple[int | None, int], float],
    LatestPollUsage | None,
]:
    """Compute time-decayed, pollster-weighted average vote shares from recent polls.

    A poll of wide areas counts as stored, with the area's figure in each region, and
    a pollster's weight is not limited. The model itself uses
    :func:`collect_poll_shares`, which can give each region its area's swing and limit
    each pollster.

    For each poll whose fieldwork end date falls in ``[since_date, as_of_date]``,
    a combined weight is computed as ``exp(-λ × days_since) × pollster_weight``
    where ``λ = ln(2) / half_life_days``. Vote-share percentages from each poll
    row are combined within the poll by ``(region_id, party_id)`` before one
    poll weight is accumulated into ``total_weights`` for that observation.
    ``region_id`` is ``None`` for national-level rows.

    Party ID aliases defined in ``PARTY_ID_ALIASES`` are applied before
    accumulation.

    Args:
        db: The active database connection wrapper.
        map_id: Primary key of the electoral map; used to fetch relevant polls.
        since_date: Lower bound for poll fieldwork end date (inclusive).
        as_of_date: Upper bound for poll fieldwork end date (inclusive); also the
            reference date for decay calculation.
        half_life_days: Exponential decay half-life in days, finite and positive.
        pollster_weight_by_id: Credibility weight per pollster ID; missing entries
            default to ``1.0``.
        pollster_name_by_id: Display name per pollster ID; used when recording
            ``LatestPollUsage``.

    Returns:
        A 3-tuple containing:

        - **weighted_sums** (``dict[tuple[int | None, int], float]``): accumulated
          ``percentage × weight`` values keyed by ``(region_id, party_id)``.
        - **total_weights** (``dict[tuple[int | None, int], float]``): accumulated
          weights keyed by ``(region_id, party_id)``.
        - **latest_poll_usage** (``LatestPollUsage | None``): metadata about the
          most recent poll included, or ``None`` if no polls were consumed.
    """
    result = collect_poll_shares(
        db,
        map_id,
        since_date,
        as_of_date,
        half_life_days,
        pollster_weight_by_id,
        pollster_name_by_id,
        baseline=None,
        poll_average=None,
    )
    latest = result.latest
    latest_usage = (
        LatestPollUsage(
            pollster=latest.pollster,
            fieldwork_start=latest.fieldwork_start,
            fieldwork_end=latest.fieldwork_end,
            poll_id=latest.poll_id,
        )
        if latest is not None
        else None
    )
    return result.weighted_sums, result.total_weights, latest_usage


def collect_poll_shares(
    db: Database,
    map_id: int,
    since_date: date,
    as_of_date: date,
    half_life_days: float,
    pollster_weight_by_id: dict[int, float],
    pollster_name_by_id: dict[int, str],
    *,
    baseline: RegionBaseline | None,
    poll_average: PollAverageConfig | None,
    is_half_life_explicit: bool = True,
    is_window_explicit: bool = True,
    source: PollSource | None = None,
    uncertainty: UncertaintyConfig | None = None,
) -> WestminsterPollAggregation:
    """Collect weighted UK observations and their admitted poll metadata.

    With a *baseline*, a poll that published one figure for several regions gives each
    of them its own baseline share plus the area's swing. ``None`` averages the stored
    rows, which hold the area's figure in every region.

    With *poll_average*, one pollster's share of each average's weight is limited. The
    limit is worked out for each region and party on its own, since not every poll
    covers them all. ``None`` leaves the weights as they are. The half-life and dates
    are always the ones given; the two ``is_..._explicit`` flags only record whether
    they were asked for or came from the settings.
    """
    polls = list(
        db.get_polls_for_map(map_id)
        if source is None
        else (poll for poll in source.polls if poll.map_id == map_id)
    )
    observations: dict[PollKey, list[_Observation]] = defaultdict(list)
    contributors: list[PollContributor] = []
    pollsters = db.get_all_pollsters() if source is None else source.pollsters
    ashcroft = {p.id for p in pollsters if p.identifier == "lord_ashcroft"}
    excluded_regions = {
        region.id: NI_POLLING_EXCLUSION
        for region in db.get_regions_for_map(map_id)
        if region.name == NI_REGION_NAME
    }
    n_index: PollNIndex | None = None
    if uncertainty is not None:
        with db.session() as session:
            n_index = PollNIndex.load(
                session,
                (
                    poll.id
                    for poll in polls
                    if since_date <= poll.fieldwork_end <= as_of_date
                ),
            )

    validate_half_life(half_life_days)
    validate_date_window(since_date, as_of_date)

    for poll in polls:
        if poll.fieldwork_end < since_date or poll.fieldwork_end > as_of_date:
            continue

        days_since = (as_of_date - poll.fieldwork_end).days
        if days_since < 0:
            continue

        decay_weight = math.exp(-math.log(2.0) * float(days_since) / half_life_days)
        pollster_weight = effective_pollster_weight(
            pollster_weight_by_id.get(poll.pollster_id)
        )
        poll_weight = decay_weight * pollster_weight
        if poll_weight <= 0:
            continue

        rows = (
            db.get_rows_for_poll(poll.id)
            if source is None
            else source.rows.get(poll.id, ())
        )
        if not rows:
            continue

        poll_shares: dict[tuple[int | None, int], float] = defaultdict(float)
        for row in rows:
            if row.party_id is None or row.percentage is None:
                continue
            if row.region_id in excluded_regions:
                continue
            party_id = PARTY_ID_ALIASES.get(row.party_id, row.party_id)
            key = (row.region_id, party_id)
            poll_shares[key] += float(row.percentage)

        if not poll_shares:
            continue
        totals: dict[int | None, float] = defaultdict(float)
        for (region_id, _), share in poll_shares.items():
            totals[region_id] += share
        # Importers retain all-zero placeholders for unpublished regions.
        # They are missing observations, not polls putting every party on 0:
        # including their weights dilutes genuine crossbreaks from other polls.
        # A zero party share within a reported region remains an observation.
        poll_shares = {
            key: share
            for key, share in poll_shares.items()
            if key[0] is None or totals[key[0]] > 0
        }
        if not poll_shares:
            continue
        is_ashcroft = poll.pollster_id in ashcroft
        if is_ashcroft:
            for key, share in poll_shares.items():
                total = totals[key[0]]
                if total > 0:
                    poll_shares[key] = share / total * 100.0
        published = poll_shares
        in_area: frozenset[int | None] = frozenset()
        if baseline is not None:
            areas = find_areas(published, baseline.names)
            poll_shares = apply_area_swings(published, areas, baseline)
            in_area = frozenset().union(*areas)
        pollster = pollster_name_by_id.get(
            poll.pollster_id, f"Pollster {poll.pollster_id}"
        )
        contributors.append(
            PollContributor(
                poll_id=int(poll.id),
                pollster=pollster,
                fieldwork_start=poll.fieldwork_start,
                fieldwork_end=poll.fieldwork_end,
            )
        )

        for key, share in poll_shares.items():
            sample = None
            if uncertainty is not None and n_index is not None:
                sample = poll_sample(
                    poll.id,
                    pollster,
                    poll_weight,
                    n_index.resolve(poll.id, key[0]),
                    uncertainty,
                    share=share,
                    area_share=published[key] if key[0] in in_area else None,
                    ashcroft_party_total=totals[key[0]] if is_ashcroft else None,
                )
            observations[key].append(
                _Observation(poll.pollster_id, poll_weight, share, sample)
            )

    weighted_sums: dict[PollKey, float] = defaultdict(float)
    total_weights: dict[PollKey, float] = defaultdict(float)
    samples: dict[PollKey, tuple[PollSample, ...]] = {}
    for key, observed in observations.items():
        weights = _limited_weights(observed, poll_average)
        weighted_sums[key] = sum(
            item.share * weight for item, weight in zip(observed, weights, strict=True)
        )
        total_weights[key] = sum(weights)
        if uncertainty is not None:
            samples[key] = tuple(
                replace(item.sample, weight=weight)
                for item, weight in zip(observed, weights, strict=True)
                if item.sample is not None
            )
    return WestminsterPollAggregation(
        weighted_sums,
        total_weights,
        tuple(contributors),
        samples,
        uncertainty,
        excluded_regions,
        None
        if poll_average is None
        else PollAveraging(
            poll_average,
            since_date,
            as_of_date,
            half_life_days,
            is_half_life_explicit,
            is_window_explicit,
        ),
    )


@dataclass(frozen=True, slots=True)
class _Observation:
    """One poll's share in one average, before pollsters' weights are limited."""

    pollster_id: int
    weight: float
    share: float
    sample: PollSample | None


def _limited_weights(
    observed: list[_Observation], poll_average: PollAverageConfig | None
) -> list[float]:
    """Each poll's weight once no pollster is over the limit.

    A pollster's polls keep their weights relative to each other.
    """
    if poll_average is None:
        return [item.weight for item in observed]
    by_pollster: dict[int, float] = defaultdict(float)
    for item in observed:
        by_pollster[item.pollster_id] += item.weight
    limited = cap_pollster_weights(by_pollster, poll_average)
    return [
        item.weight * (limited[item.pollster_id] / by_pollster[item.pollster_id])
        for item in observed
    ]


def latest_poll_snippet(latest_poll_usage: LatestPollUsage | None) -> str:
    """Format a human-readable description of the latest poll used in a simulation.

    Args:
        latest_poll_usage: Metadata about the most recent poll, or ``None`` if
            no polls were consumed.

    Returns:
        A string of the form ``"Latest poll used: <Pollster> (<date>)"`` where
        ``<date>`` is either a single ISO date (if start == end) or a range
        ``"YYYY-MM-DD to YYYY-MM-DD"``. Returns an empty string if
        ``latest_poll_usage`` is ``None``.
    """
    if latest_poll_usage is None:
        return ""

    start = latest_poll_usage.fieldwork_start.isoformat()
    end = latest_poll_usage.fieldwork_end.isoformat()
    fieldwork_text = start if start == end else f"{start} to {end}"
    return f"Latest poll used: {latest_poll_usage.pollster} ({fieldwork_text})"


def write_trend_cache_meta(
    as_of_date: date,
    since_date: date,
    latest_poll_usage: LatestPollUsage | None,
    trend_cache_meta_json: Path | None = None,
) -> None:
    """Overwrite the trend cache metadata JSON with the current simulation's metadata.

    Creates the metadata JSON, ``TREND_CACHE_META_JSON`` by default (and any
    missing parent directories), with a JSON object containing the simulation
    date range and latest-poll information.

    The written JSON has the following structure::

        {
            "as_of_date": "YYYY-MM-DD",
            "since_date": "YYYY-MM-DD",
            "latest_poll_snippet": "<human-readable string>",
            "latest_poll": {
                "pollster": "<name>",
                "fieldwork_start": "YYYY-MM-DD",
                "fieldwork_end": "YYYY-MM-DD"
            } | null
        }

    Args:
        as_of_date: The simulation's upper-bound date.
        since_date: The simulation's lower-bound date for poll inclusion.
        latest_poll_usage: Metadata about the most recent poll used, or ``None``
            if no polls were consumed.
        trend_cache_meta_json: Path to write. ``None`` reads the module's
            ``TREND_CACHE_META_JSON`` when called.
    """
    trend_cache_meta_json = (
        trend_cache_meta_json
        if trend_cache_meta_json is not None
        else TREND_CACHE_META_JSON
    )

    payload = {
        "as_of_date": as_of_date.isoformat(),
        "since_date": since_date.isoformat(),
        "latest_poll_snippet": latest_poll_snippet(latest_poll_usage),
        "latest_poll": (
            {
                "pollster": latest_poll_usage.pollster,
                "fieldwork_start": latest_poll_usage.fieldwork_start.isoformat(),
                "fieldwork_end": latest_poll_usage.fieldwork_end.isoformat(),
            }
            if latest_poll_usage is not None
            else None
        ),
    }

    publish_json(
        payload,
        trend_cache_meta_json,
        repair="Rerun this model to regenerate latest-used-poll metadata.",
    )


def compute_region_diffs(
    seats: list[SeatRef],
    region_by_id: dict[int, Region],
    party_name_by_id: dict[int, str],
    national_party_totals: dict[int, float],
    weighted_sums: dict[tuple[int | None, int], float],
    total_weights: dict[tuple[int | None, int], float],
    baseline_national_shares: dict[int, float],
    baseline_region_shares: dict[int, dict[int, float]],
) -> tuple[set[int], dict[int, dict[int, float]], list[dict[str, Any]]]:
    """Derive per-region poll-vs-baseline swings for every party.

    For each region present on the map, computes a swing in percentage points
    between the weighted-average regional poll share and the regional baseline.
    A party with baseline support elsewhere gets no swing in regions where it
    had none. Parties with no baseline anywhere remain eligible as new entrants,
    matching the simulation engine's regional eligibility rule.

    When a region has no cross-break poll for a party, we do NOT converge that
    region toward the national poll level. Instead we apply the *uniform
    national swing* — the delta between the national poll average and the
    national baseline — on top of that region's own baseline share. This keeps
    poll-less regions anchored to their distinctive baseline profile while still
    moving them by the national trend, matching the US model in ``_common.py``.

    Args:
        seats: All seats on the map, used to enumerate region IDs.
        region_by_id: Region display names keyed by region ID.
        party_name_by_id: Party display names keyed by party ID.
        national_party_totals: Raw national vote totals from the baseline election,
            keyed by party ID. Used to define the party universe.
        weighted_sums: Accumulated ``percentage × weight`` values from polls,
            keyed by ``(region_id, party_id)`` (``None`` region = national).
        total_weights: Accumulated poll weights, keyed by
            ``(region_id, party_id)``.
        baseline_national_shares: National vote-share percentages from the
            baseline election, keyed by party ID.
        baseline_region_shares: Regional vote-share percentages from the baseline
            election, keyed by region ID then party ID.

    Returns:
        A 3-tuple containing:

        - **party_universe** (``set[int]``): union of all party IDs present in
          the baseline and in the polls.
        - **region_swings** (``dict[int, dict[int, float]]``): swing in
          percentage points keyed by region ID then party ID.
        - **region_diff_rows** (``list[dict[str, Any]]``): flat list of per-
          region/party diff records suitable for CSV export, each with keys
          ``region_id``, ``region_name``, ``party_id``, ``party_name``,
          ``baseline_share``, ``weighted_share``, ``swing``, and ``applicable``.
          Ineligible cells carry zero swing internally and display as N/A.
    """
    party_universe: set[int] = set(national_party_totals.keys())
    party_universe.update(party_id for _, party_id in weighted_sums)
    region_ids = sorted(
        {seat.region_id for seat in seats if seat.region_id is not None}
    )
    parties_with_baseline = {
        party_id
        for shares in baseline_region_shares.values()
        for party_id, share in shares.items()
        if share > 0
    }

    # National swing delta per party, used as the fallback for regions with no
    # cross-break poll for that party.
    national_swing: dict[int, float] = {}
    for party_id in party_universe:
        national_poll = weighted_average(
            weighted_sums[(None, party_id)],
            total_weights[(None, party_id)],
        )
        if national_poll is not None:
            national_swing[party_id] = national_poll - baseline_national_shares.get(
                party_id, 0.0
            )

    region_swings: dict[int, dict[int, float]] = defaultdict(dict)
    region_diff_rows: list[dict[str, Any]] = []
    for region_id in region_ids:
        region_name = (
            region_by_id[region_id].name
            if region_id in region_by_id
            else str(region_id)
        )
        for party_id in sorted(
            party_universe, key=lambda party: party_name_by_id.get(party, "")
        ):
            baseline_share = baseline_region_shares.get(region_id, {}).get(
                party_id,
                0.0,
            )
            applicable = baseline_share > 0 or party_id not in parties_with_baseline
            region_poll = weighted_average(
                weighted_sums[(region_id, party_id)],
                total_weights[(region_id, party_id)],
            )
            if not applicable or region_name == NI_REGION_NAME:
                current_share = baseline_share
                swing = 0.0
            elif region_poll is not None:
                current_share = region_poll
                swing = region_poll - baseline_share
            else:
                # No regional poll: apply the uniform national swing delta.
                swing = national_swing.get(party_id, 0.0)
                current_share = baseline_share + swing
            region_swings[region_id][party_id] = swing
            region_diff_rows.append(
                {
                    "region_id": region_id,
                    "region_name": region_name,
                    "party_id": party_id,
                    "party_name": party_name_by_id.get(party_id, str(party_id)),
                    "baseline_share": baseline_share,
                    "weighted_share": current_share,
                    "swing": swing,
                    "applicable": applicable,
                }
            )

    return party_universe, region_swings, region_diff_rows


def _proportional_fractions(
    swings: Mapping[int, float],
    baseline_shares: Mapping[int, float],
    config: UncertaintyConfig,
) -> dict[int, float]:
    """Each party's proportional fraction for its swing in one region."""
    baseline = np.array([baseline_shares.get(party, 0.0) for party in swings])
    named = np.array(
        [party not in PARTY_ID_ALIASES.values() for party in swings], dtype=np.bool_
    )
    fall = fall_fraction(
        named & (baseline > 0), baseline, np.array(list(swings.values()))
    )
    fractions: list[float] = proportional_fraction(
        fall, config.proportional_fall_start, config.proportional_fall_full
    ).tolist()
    return dict(zip(swings, fractions, strict=True))


def project_seat_votes(
    seat_party_vote_totals: dict[int, dict[int, float]],
    region_by_seat_id: dict[int, int | None],
    party_universe: set[int],
    region_swings: dict[int, dict[int, float]],
    party_name_by_id: dict[int, str],
    *,
    baseline_region_shares: Mapping[int, Mapping[int, float]],
    config: UncertaintyConfig,
) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Apply regional swings to baseline seat vote-shares and project a winner per seat.

    For each seat, converts baseline raw vote totals to shares, applies each
    party's regional swing (clamped to zero), normalises the result to sum to
    100 %, scales it back to vote counts at the seat's baseline turnout, and
    records the party with the highest projected share as the winner.

    A swing adds the same points in every seat, except that a party losing a
    large part of its regional share loses more where it was strong
    (``models.support.swing``). "Others" and a party with no regional baseline
    always move flat, and Northern Ireland has no swing.

    Seats with a zero or negative baseline total are skipped.

    Args:
        seat_party_vote_totals: Raw baseline vote totals keyed by seat ID then
            party ID.
        region_by_seat_id: Maps seat ID to its region ID (``None`` for
            unassigned seats).
        party_universe: Complete set of party IDs to include in projections.
        region_swings: Swing in percentage points keyed by region ID then party
            ID.
        party_name_by_id: Party display names keyed by party ID.
        baseline_region_shares: Baseline regional shares in percent, keyed by
            region ID then party ID.
        config: The settings that say how large a fall must be to be shared out
            in proportion (the two ``proportional_fall_*`` fields).

    Returns:
        A 2-tuple containing:

        - **projected_votes** (``list[dict[str, Any]]``): one record per
          seat/party combination with keys ``seat_id``, ``party_id``,
          ``vote_total`` (a vote count, turnout held at the baseline seat
          total), and ``elected`` (``True`` for the projected winner). Storing
          counts, not shares, keeps national aggregation turnout-weighted and
          consistent with actual/baseline elections.
        - **winners_by_party** (``Counter[str]``): count of projected seat wins
          keyed by party display name.
    """
    projected_votes: list[dict[str, Any]] = []
    winners_by_party: Counter[str] = Counter()
    fractions = {
        region_id: _proportional_fractions(
            swings, baseline_region_shares.get(region_id, {}), config
        )
        for region_id, swings in region_swings.items()
    }

    for seat_id, base_vote_totals in seat_party_vote_totals.items():
        seat_total = sum(base_vote_totals.values())
        if seat_total <= 0:
            continue

        base_share_by_party = {
            party_id: (value / seat_total) * 100.0
            for party_id, value in base_vote_totals.items()
        }

        region_id = region_by_seat_id.get(seat_id)
        swing_for_region = (
            region_swings.get(region_id, {}) if region_id is not None else {}
        )
        fraction_by_party = (
            fractions.get(region_id, {}) if region_id is not None else {}
        )

        projection_raw: dict[int, float] = {}
        for party_id in party_universe:
            baseline_share = base_share_by_party.get(party_id, 0.0)
            swing = swing_for_region.get(party_id, 0.0)
            fraction = fraction_by_party.get(party_id, 0.0)
            proportional = swing
            if region_id is not None and fraction > 0:
                proportional = proportional_swing(
                    baseline_share, baseline_region_shares[region_id][party_id], swing
                )
            projection_raw[party_id] = max(
                0.0, share_after_swing(baseline_share, swing, proportional, fraction)
            )

        projection_sum = sum(projection_raw.values())
        if projection_sum <= 0:
            projection_raw = {
                party_id: base_share_by_party.get(party_id, 0.0)
                for party_id in party_universe
            }
            projection_sum = sum(projection_raw.values())
            if projection_sum <= 0:
                continue

        normalized = {
            party_id: (value / projection_sum) * 100.0
            for party_id, value in projection_raw.items()
        }
        winner_party_id = max(normalized, key=lambda k: normalized.get(k, 0.0))
        winners_by_party[
            party_name_by_id.get(winner_party_id, str(winner_party_id))
        ] += 1

        for party_id, pct in normalized.items():
            projected_votes.append(
                {
                    "seat_id": seat_id,
                    "party_id": party_id,
                    # Scale the projected share back to a vote count at the seat's baseline
                    # turnout so national totals aggregate turnout-weighted (see docstring).
                    "vote_total": round((pct / 100.0) * seat_total),
                    "elected": party_id == winner_party_id,
                }
            )

    return projected_votes, winners_by_party


def output_csv_paths(output_csv: str) -> tuple[Path, Path]:
    """Return the projection CSV and its regional-differences sibling."""
    output_path = Path(output_csv)
    return output_path, output_path.with_name(
        f"{output_path.stem}_regional_diffs{output_path.suffix}"
    )


def validate_csv_outputs(output_csv: str | None, database: Path) -> None:
    """Check both CSV destinations before calculation or either file write."""
    if output_csv is not None:
        for destination in output_csv_paths(output_csv):
            validate_output_target(destination, database=database)


def write_output_csvs(
    output_csv: str,
    projected_votes: list[dict[str, Any]],
    region_diff_rows: list[dict[str, Any]],
    seat_by_id: dict[int, SeatRef],
    party_name_by_id: dict[int, str],
) -> None:
    """Write projected seat votes and regional diffs to CSV files.

    Creates (or overwrites) two files:

    1. ``output_csv`` — one row per seat/party with columns ``seat_id``,
       ``seat_name``, ``party_id``, ``party_name``, ``predicted_pct``
       (4 decimal places), ``elected``.
    2. A sibling file named ``<stem>_regional_diffs<suffix>`` — one row per
       region/party with columns ``region_id``, ``region_name``, ``party_id``,
       ``party_name``, ``baseline_share``, ``weighted_share``, ``swing``
       (all shares formatted to 4 decimal places).

    Parent directories are created automatically if they do not exist.

    Args:
        output_csv: Filesystem path for the projected seat output CSV.
        projected_votes: Seat/party projection records as produced by
            ``project_seat_votes``.
        region_diff_rows: Regional diff records as produced by
            ``compute_region_diffs``.
        seat_by_id: Seat display names keyed by seat ID.
        party_name_by_id: Party display names keyed by party ID.
    """
    # projected_votes now carry vote counts; recover each party's within-seat share
    # for the ``predicted_pct`` column by normalising against the seat's projected total.
    seat_projected_totals: dict[int, float] = defaultdict(float)
    for row in projected_votes:
        seat_projected_totals[int(row["seat_id"])] += float(row["vote_total"] or 0.0)

    output_path, diff_output_path = output_csv_paths(output_csv)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "seat_id",
                "seat_name",
                "party_id",
                "party_name",
                "predicted_pct",
                "elected",
            ],
        )
        writer.writeheader()
        for row in projected_votes:
            seat_id = int(row["seat_id"])
            party_id = int(row["party_id"])
            seat_total = seat_projected_totals.get(seat_id, 0.0)
            predicted_pct = (
                (float(row["vote_total"]) / seat_total * 100.0)
                if seat_total > 0
                else 0.0
            )
            writer.writerow(
                {
                    "seat_id": seat_id,
                    "seat_name": seat_by_id[seat_id].seat_name
                    if seat_id in seat_by_id
                    else "",
                    "party_id": party_id,
                    "party_name": party_name_by_id.get(party_id, ""),
                    "predicted_pct": f"{predicted_pct:.4f}",
                    "elected": bool(row["elected"]),
                }
            )

    with diff_output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "region_id",
                "region_name",
                "party_id",
                "party_name",
                "baseline_share",
                "weighted_share",
                "swing",
            ],
        )
        writer.writeheader()
        for row in region_diff_rows:
            writer.writerow(
                {
                    "region_id": int(row["region_id"]),
                    "region_name": str(row["region_name"]),
                    "party_id": int(row["party_id"]),
                    "party_name": str(row["party_name"]),
                    "baseline_share": f"{float(row['baseline_share']):.4f}",
                    "weighted_share": (
                        f"{float(row['weighted_share']):.4f}"
                        if row.get("applicable", True)
                        else "N/A"
                    ),
                    "swing": (
                        f"{float(row['swing']):.4f}"
                        if row.get("applicable", True)
                        else "N/A"
                    ),
                }
            )


def persist_projection(
    map_id: int,
    as_of_date: date,
    election_name: str,
    projected_votes: list[dict[str, Any]],
    party_name_by_id: dict[int, str],
    sqlite_path: Path | None = None,
    *,
    uncertainty: UncertaintyPayload | None = None,
) -> tuple[str, int]:
    """Replace this model/map/date and all its vote rows in one transaction.

    An insertion failure restores the previous complete result.

    Args:
        map_id: Primary key of the electoral map the election belongs to.
        as_of_date: The simulation date; used as the election year source.
        election_name: Display name for the new election row.
        projected_votes: Seat/party projection records as produced by
            ``project_seat_votes``.
        party_name_by_id: Party display names keyed by party ID; used to
            populate ``candidate_name`` on each vote row.
        sqlite_path: Path to the SQLite file to write into. ``None`` resolves the
            configured database when called.
        uncertainty: Optional summary and diagnostics committed with the votes.

    Returns:
        A ``(election_name, election_id)`` tuple with the persisted election's
        display name and primary key.
    """
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    return replace_output(
        sqlite_path,
        westminster_uns_scope(map_id),
        as_of_date,
        election_name,
        (
            OutputVote(
                seat_id=int(row["seat_id"]),
                party_id=int(row["party_id"]),
                candidate_name=party_name_by_id.get(int(row["party_id"]), ""),
                vote_total=float(row["vote_total"]),
                elected=bool(row["elected"]),
            )
            for row in projected_votes
        ),
        uncertainty=uncertainty,
    )


def update_trend_cache_json(
    election_id: int,
    election_name: str,
    as_of_date: date,
    projected_votes: list[dict[str, Any]],
    trend_cache_json: Path | None = None,
    *,
    sqlite_path: Path | None = None,
    map_id: int,
) -> None:
    """Reconstruct the scoped recorded series; projected arguments are compatibility-only."""
    publish_trends(
        sqlite_path if sqlite_path is not None else default_sqlite_path(),
        westminster_uns_scope(map_id),
        trend_cache_json if trend_cache_json is not None else TREND_CACHE_JSON,
    )


def build_poll_simulation_inputs(
    config: UncertaintyConfig,
    aggregation: WestminsterPollAggregation,
    sampling: Mapping[PollKey, AverageVariance],
    seat_party_vote_totals: dict[int, dict[int, float]],
    region_by_seat_id: dict[int, int | None],
    party_universe: set[int],
    region_swings: dict[int, dict[int, float]],
    baseline_region_shares: dict[int, dict[int, float]],
    polled_averages: Mapping[PollKey, float],
) -> SimulationInputs:
    """Turn the poll averages and the swings taken from them into engine inputs.

    Args:
        config: The simulation settings.
        aggregation: The poll averages the swings were taken from, after
            ``correct_regional_averages``.
        sampling: The sampling variances of the averages with area swings applied
            (``sampling()`` of the aggregation before the correction).
        seat_party_vote_totals: Baseline votes by seat id then party id.
        region_by_seat_id: Region id of each seat.
        party_universe: The set ``project_seat_votes`` iterates.
        region_swings: Swings by region id then party id
            (``compute_region_diffs``).
        baseline_region_shares: Baseline regional shares in percent.
        polled_averages: The averages before the correction, with area swings
            applied. They decide which parties count as polled in a region, so
            the correction cannot switch a party's polling errors on or off.

    Returns:
        The inputs, with the regions GB polling does not cover left unpolled.
    """
    national_average, regional_average = split_averages(aggregation.averages)
    _, regional_polled = split_averages(polled_averages)
    national_variance, regional_variance = split_averages(
        {key: value.variance for key, value in sampling.items()}
    )
    # A printed zero column is still a regional observation, rather than
    # a missing crossbreak that should acquire national fallback noise.
    for key, average in polled_averages.items():
        region, party = key
        if average == 0:
            if region is None:
                national_variance[party] = 0.0
            else:
                regional_variance.setdefault(region, {})[party] = 0.0
    inputs = build_simulation_inputs(
        config=config,
        seat_party_vote_totals=seat_party_vote_totals,
        region_by_seat_id=region_by_seat_id,
        party_universe=party_universe,
        region_swings=region_swings,
        region_baseline_shares=baseline_region_shares,
        region_average_shares=regional_average,
        region_variances=regional_variance,
        region_polled_shares=regional_polled,
        national_average_shares=national_average,
        national_variances=national_variance,
        additive_party_ids=set(PARTY_ID_ALIASES.values()),
    )
    return exclude_polling_regions(inputs, aggregation.excluded_regions)


def run_simulation(
    db: Database,
    cfg: SimulationConfig,
    *,
    poll_aggregation: PollAggregation[tuple[int | None, int]] | None = None,
) -> tuple[
    str,
    list[dict[str, Any]],
    list[dict[str, Any]],
    Counter[str],
    LatestPollUsage | None,
]:
    """Run a full UNS simulation for a single date and optionally persist results.

    Orchestrates the complete simulation pipeline:

    1. Resolves the map, baseline election, and effective since_date.
    2. Loads reference data (seats, regions, parties, pollsters).
    3. Builds baseline vote-share structures from the baseline election.
    4. Aggregates time-decayed, pollster-weighted poll shares, giving each region
       its area's swing where a poll published only wide areas, and limiting one
       pollster's share of each average.
    5. Undoes the flattening of the English regions in those averages, and
       computes per-region poll-vs-baseline swings.
    6. Projects seat winners by applying swings to baseline seat shares.
    7. Optionally writes output CSVs (always, if ``cfg.output_csv`` is set).
    8. In non-dry-run mode: deletes any prior model_uns rows for the date,
       persists the new election and votes, and updates the trend cache CSV and
       metadata JSON.

    Args:
        db: The active database connection wrapper.
        cfg: Simulation configuration for a single ``as_of_date``.
            ``cfg.uncertainty=None`` runs only the central projection, which
            still takes its rule for large falls from the settings file; the
            CLI enables calibrated uncertainty unless disabled.

    Returns:
        A 5-tuple containing:

        - **election_name** (``str``): display name of the persisted (or
          hypothetical, in dry-run mode) election.
        - **projected_votes** (``list[dict[str, Any]]``): seat/party projection
          records.
        - **region_diff_rows** (``list[dict[str, Any]]``): regional diff records.
        - **winners_by_party** (``Counter[str]``): projected seat counts keyed by
          party name.
        - **latest_poll_usage** (``LatestPollUsage | None``): the most recent poll
          consumed, or ``None`` if no polls were available.

    Raises:
        ValueError: If the map or baseline election cannot be found, if the
            baseline election's map does not match the configured map, or if the
            baseline election has no vote rows.
    """
    validate_csv_outputs(cfg.output_csv, database_file(db))
    raw_path: Path | None = None
    if cfg.uncertainty is not None and cfg.keep_raw and not cfg.dry_run:
        raw_path = Path(DatabaseConfig.from_env().simulations_path)
        validate_output_target(raw_path, database=database_file(db))
        protected = [TREND_CACHE_JSON, TREND_CACHE_META_JSON]
        if cfg.output_csv:
            csv_path = Path(cfg.output_csv)
            protected.extend(
                [csv_path, csv_path.with_name(f"{csv_path.stem}_regional_diffs.csv")]
            )
        if any(raw_path.resolve() == path.resolve() for path in protected):
            raise ValueError(
                "SIMULATIONS_PATH must not overwrite a trend or CSV output"
            )
    poll_map, baseline, since_date = resolve_simulation_scope(db, cfg)
    cfg.since_date = since_date

    (
        seats,
        _regions,
        seat_by_id,
        region_by_id,
        region_by_seat_id,
        party_name_by_id,
        pollster_weight_by_id,
        pollster_name_by_id,
    ) = build_reference_data(db, poll_map.id)

    (
        seat_party_vote_totals,
        national_party_totals,
        baseline_national_shares,
        baseline_region_shares,
    ) = build_baseline_vote_state(db, baseline.id, region_by_seat_id)

    region_names = {
        region_id: region.name for region_id, region in region_by_id.items()
    }
    if poll_aggregation is None:
        poll_aggregation = collect_poll_shares(
            db,
            poll_map.id,
            cfg.since_date,
            cfg.as_of_date,
            cfg.half_life_days,
            pollster_weight_by_id,
            pollster_name_by_id,
            baseline=RegionBaseline.from_votes(
                region_names,
                seat_party_vote_totals,
                region_by_seat_id,
                baseline_region_shares,
            ),
            poll_average=cfg.poll_average,
            is_half_life_explicit=cfg.is_half_life_explicit,
            is_window_explicit=cfg.is_window_explicit,
            uncertainty=cfg.uncertainty,
        )
    # The central projection is the same with uncertainty switched off.
    config = cfg.uncertainty or load_uncertainty_config()
    as_polled = poll_aggregation
    polled_averages = as_polled.averages
    poll_aggregation = correct_regional_averages(
        as_polled,
        region_names,
        seat_party_vote_totals,
        region_by_seat_id,
        baseline_region_shares,
        unstretched_parties=set(PARTY_ID_ALIASES.values()),
        spread_kept=config.regional_spread_kept,
    )
    weighted_sums = poll_aggregation.weighted_sums
    total_weights = poll_aggregation.total_weights
    latest = poll_aggregation.latest
    latest_poll_usage = (
        LatestPollUsage(
            latest.pollster,
            latest.fieldwork_start,
            latest.fieldwork_end,
            latest.poll_id,
        )
        if latest is not None
        else None
    )

    party_universe, region_swings, region_diff_rows = compute_region_diffs(
        seats,
        region_by_id,
        party_name_by_id,
        national_party_totals,
        weighted_sums,
        total_weights,
        baseline_national_shares,
        baseline_region_shares,
    )

    projected_votes, winners_by_party = project_seat_votes(
        seat_party_vote_totals,
        region_by_seat_id,
        party_universe,
        region_swings,
        party_name_by_id,
        baseline_region_shares=baseline_region_shares,
        config=config,
    )

    simulation: SimulationRun | None = None
    payload: UncertaintyPayload | None = None
    if cfg.uncertainty is not None:
        if (
            not isinstance(as_polled, WestminsterPollAggregation)
            or not isinstance(poll_aggregation, WestminsterPollAggregation)
            or as_polled.uncertainty_config != cfg.uncertainty
        ):
            raise UncertaintyError(
                "Uncertainty requires aggregation with matching sampling settings"
            )
        sampling = as_polled.sampling()
        inputs = build_poll_simulation_inputs(
            cfg.uncertainty,
            poll_aggregation,
            sampling,
            seat_party_vote_totals,
            region_by_seat_id,
            party_universe,
            region_swings,
            baseline_region_shares,
            polled_averages,
        )
        simulation = run_simulations(
            inputs,
            cfg.uncertainty,
            cfg.as_of_date.toordinal(),
            keep_raw=raw_path is not None,
        )
        payload = uncertainty_payload(
            inputs,
            simulation,
            cfg.uncertainty,
            poll_aggregation,
            sampling,
            baseline_national_shares,
            polled_averages,
        )
        if cfg.dry_run:
            print(
                f"Uncertainty ({simulation.summary.simulations} simulations, if an election were held today):"
            )
            for party, outcome in simulation.summary.national.items():
                if outcome.seats[2] > 0:
                    lo, median, hi = outcome.seats
                    print(
                        f"- {party_name_by_id.get(party, str(party))}: "
                        f"seats {lo}/{median}/{hi}; "
                        f"majority {outcome.p_majority:.1%}; largest {outcome.p_largest:.1%}"
                    )
            print(f"Hung parliament: {simulation.summary.p_hung:.1%}")

    base_election_name = f"UNS {cfg.as_of_date.isoformat()}"
    election_name = base_election_name

    if cfg.output_csv:
        write_output_csvs(
            cfg.output_csv,
            projected_votes,
            region_diff_rows,
            seat_by_id,
            party_name_by_id,
        )

    if cfg.dry_run:
        return (
            election_name,
            projected_votes,
            region_diff_rows,
            winners_by_party,
            latest_poll_usage,
        )

    sqlite_path = database_file(db)

    validate_trend_scope(sqlite_path, westminster_uns_scope(poll_map.id))
    persisted_name, persisted_election_id = persist_projection(
        poll_map.id,
        cfg.as_of_date,
        election_name,
        projected_votes,
        party_name_by_id,
        sqlite_path,
        uncertainty=payload,
    )

    update_trend_cache_json(
        persisted_election_id,
        persisted_name,
        cfg.as_of_date,
        projected_votes,
        sqlite_path=database_file(db),
        map_id=poll_map.id,
    )

    if raw_path is not None and simulation is not None and simulation.draws is not None:
        # The raw file belongs with the run that keeps the detailed summary:
        # the scope's latest dated run. Re-running an older date must not
        # replace it with draws the console would then pair with stale detail.
        keeper = latest_saved_run(sqlite_path, westminster_uns_scope(poll_map.id))
        if keeper is None or keeper[0] != persisted_election_id:
            latest_date = keeper[1].isoformat() if keeper is not None else "none"
            print(
                f"Raw simulations not written: {persisted_name} is not the latest "
                f"dated run (latest: {latest_date}); the raw file is left unchanged."
            )
            raw_path = None
    if raw_path is not None and simulation is not None and simulation.draws is not None:
        try:
            save_draws(
                raw_path,
                simulation.draws,
                DrawsMeta(persisted_election_id, cfg.as_of_date),
            )
        except OSError as exc:
            raise OutputPublicationError(
                f"Election {persisted_election_id} ({persisted_name}) and its uncertainty "
                f"were committed, but raw simulations could not be published to {raw_path}. "
                "The previous raw file is unchanged. Fix the destination and rerun this date."
            ) from exc

    return (
        persisted_name,
        projected_votes,
        region_diff_rows,
        winners_by_party,
        latest_poll_usage,
    )


def _write_meta_if_latest_run(
    db: Database, cfg: SimulationConfig, latest_poll_usage: LatestPollUsage | None
) -> None:
    """Write the trend metadata for ``cfg``'s date, or say why it was left alone.

    The meta file describes the current prediction, so it is written only when the
    date is the scope's latest dated run.
    """
    keeper = latest_saved_run(
        database_file(db), westminster_uns_scope(_output_map_id(db, cfg.map_name))
    )
    if keeper is not None and keeper[1] == cfg.as_of_date:
        write_trend_cache_meta(cfg.as_of_date, cfg.since_date, latest_poll_usage)
        return
    latest_date = keeper[1].isoformat() if keeper is not None else "none"
    print(
        f"Trend metadata not written: {cfg.as_of_date.isoformat()} is not "
        f"the latest dated run (latest: {latest_date}); the metadata is left "
        "unchanged."
    )


def main(db_factory: Callable[[], Database] | None = None) -> None:
    """CLI entry point: parse arguments and run single-date or retrospective simulation.

    Pass ``--start-date`` and ``--end-date`` for retrospective backfill mode.
    Without those flags, runs a single-date simulation (with automatic backfill
    of any gap between the most-recent cached date and ``as_of_date``).

    Args:
        db_factory: Builds the database to read from and write to. ``None``
            opens the configured database.
    """
    args = parse_args()
    validate_run_arguments(
        args,
        date.today(),
        _automatic_window_days(args, load_poll_average_config()),
    )
    # Read polls and elections from SQLite, and write the model runs back to
    # the same SQLite file.
    db = db_factory() if db_factory is not None else Database(DatabaseConfig.from_env())

    if args.start_date and args.end_date:
        run_retrospective(db, args)
        return

    cfg = _build_config_from_args(args)
    validate_csv_outputs(cfg.output_csv, database_file(db))
    if not cfg.dry_run:
        validate_output_target(TREND_CACHE_META_JSON, database=database_file(db))

    latest_map, baseline, effective_since = resolve_simulation_scope(db, cfg)
    cfg.since_date = effective_since
    # Choose the newest contributing endpoint, each in its own window. An explicit window
    # keeps its length when the date moves; an automatic one is worked out again for each
    # date, as is the half-life.
    window_days = (
        (cfg.as_of_date - cfg.since_date).days if _has_explicit_window(args) else None
    )

    def collect(as_of: date) -> WestminsterPollAggregation:
        dated = cfg.dated(as_of, args.half_life_days, window_days)
        return collect_poll_shares(
            db,
            latest_map.id,
            dated.since_date,
            dated.as_of_date,
            dated.half_life_days,
            weights,
            names,
            baseline=region_baseline,
            poll_average=dated.poll_average,
            is_half_life_explicit=dated.is_half_life_explicit,
            is_window_explicit=dated.is_window_explicit,
            source=source,
            uncertainty=dated.uncertainty,
        )

    region_baseline = load_region_baseline(db, latest_map.id, baseline.id)
    source = PollSource.load(db, [latest_map.id], cfg.as_of_date)
    weights = {
        pollster.id: effective_pollster_weight(pollster.weight)
        for pollster in source.pollsters
    }
    names = {pollster.id: pollster.name for pollster in source.pollsters}
    _, latest_poll_date, selected_polls = select_poll_endpoint(
        (poll.fieldwork_end for poll in source.polls),
        cfg.as_of_date,
        cfg.since_date,
        lambda _since, end: collect(end),
        lambda result, end: (
            result is not None
            and any(poll.fieldwork_end == end for poll in result.contributors)
        ),
    )
    if latest_poll_date is not None and cfg.as_of_date > latest_poll_date:
        print(
            f"CAPPING as_of_date from {cfg.as_of_date.isoformat()} "
            f"to latest poll date {latest_poll_date.isoformat()}"
        )
        cfg = cfg.dated(latest_poll_date, args.half_life_days, window_days)

    run_dates = dates_to_run_for_cfg(cfg, database_file(db), map_id=latest_map.id)
    if len(run_dates) > 1:
        print(
            "AUTO-BACKFILL "
            f"missing_dates={len(run_dates)} "
            f"from={run_dates[0].isoformat()} "
            f"to={run_dates[-1].isoformat()}"
        )

    with trend_batch(
        database_file(db),
        westminster_uns_scope(_output_map_id(db, cfg.map_name)),
        TREND_CACHE_JSON,
        enabled=not cfg.dry_run,
    ):
        for index, run_date in enumerate(run_dates, start=1):
            run_cfg = replace(
                cfg.dated(run_date, args.half_life_days, window_days),
                keep_raw=cfg.keep_raw and index == len(run_dates),
            )

            (
                election_name,
                projected_votes,
                region_diff_rows,
                winners_by_party,
                latest_poll_usage,
            ) = run_simulation(
                db,
                run_cfg,
                poll_aggregation=selected_polls if run_date == cfg.as_of_date else None,
            )

            seat_ids = {int(row["seat_id"]) for row in projected_votes}

            print("UNS simulation complete")
            print(f"Map: {run_cfg.map_name}")
            print(f"Baseline election: {run_cfg.baseline_election_name}")
            print(f"As-of date: {run_cfg.as_of_date.isoformat()}")
            print(f"Since date: {run_cfg.since_date.isoformat()}")
            print(f"Half-life days: {round(run_cfg.half_life_days, 2)}")
            print(f"Election name: {election_name}")
            print(f"Projected seats: {len(seat_ids)}")
            print(f"Projected vote rows: {len(projected_votes)}")
            if len(run_dates) > 1:
                print(f"Backfill progress: {index}/{len(run_dates)}")
            snippet = latest_poll_snippet(latest_poll_usage)
            if snippet:
                print(snippet)

            print("Top projected seat winners:")
            for party_name, seats in winners_by_party.most_common(8):
                print(f"- {party_name}: {seats}")

            print("Weighted regional diffs (swing) snapshot:")
            by_region: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for row in region_diff_rows:
                by_region[str(row["region_name"])].append(row)

            key_parties = {
                "Conservative",
                "Labour",
                "Liberal Democrats",
                "Reform UK",
                "Green",
                "Scottish National Party",
                "Plaid Cymru",
                "Others",
            }

            for region_name in sorted(by_region.keys()):
                rows = [
                    row
                    for row in by_region[region_name]
                    if str(row["party_name"]) in key_parties
                ]
                rows.sort(key=lambda row: str(row["party_name"]))
                if not rows:
                    continue
                summary = ", ".join(
                    f"{row['party_name']}: {float(row['swing']):+.2f}"
                    if row.get("applicable", True)
                    else f"{row['party_name']}: N/A"
                    for row in rows
                )
                print(f"- {region_name}: {summary}")

    # Write meta once for cfg.as_of_date (the capped latest-poll date).
    # If that date was not in run_dates (already cached from a prior run),
    # re-run the poll aggregation in dry-run mode to get latest_poll_usage.
    if cfg.as_of_date not in run_dates:
        meta_cfg = SimulationConfig(
            map_name=cfg.map_name,
            baseline_election_name=cfg.baseline_election_name,
            as_of_date=cfg.as_of_date,
            since_date=cfg.since_date,
            half_life_days=cfg.half_life_days,
            output_csv=cfg.output_csv,
            dry_run=True,
            poll_average=cfg.poll_average,
        )
        _, _, _, _, latest_poll_usage = run_simulation(
            db, meta_cfg, poll_aggregation=selected_polls
        )

    if not cfg.dry_run:
        _write_meta_if_latest_run(db, cfg, latest_poll_usage)


if __name__ == "__main__":
    try:
        main()
    except (
        PollAverageConfigError,
        UncertaintyError,
        UncertaintyStoreError,
        OutputPublicationError,
    ) as exc:
        raise SystemExit(f"error: {exc}") from exc
