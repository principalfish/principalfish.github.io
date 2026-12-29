"""Validated raw-run access, conditional comparisons and exact seat explanations."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.typing import NDArray

from console.shared.uncertainty.run_data import RunRecord, mapping
from models.support.monte_carlo import (
    DrawsMeta,
    ErrorDraws,
    SimulationDraws,
    SimulationFileError,
    deterministic_projection,
    load_draws,
    swing_terms,
)
from models.support.simulation_replay import (
    ReplayedSimulation,
    input_fingerprint,
    replay_simulation,
)
from models.support.swing import share_after_swing, swing_beyond_flat

if TYPE_CHECKING:
    from models.support.two_ballot_replay import ReplayedElection


@dataclass(frozen=True, slots=True, eq=False)
class ReplayedRun:
    """One simulation worked out again: the constituencies and, if there is one, the list.

    Attributes:
        constituency: The errors, shares and scales behind every constituency.
        election: Both ballots and the list seats, in a parliament with a list ballot.
    """

    constituency: ReplayedSimulation
    election: ReplayedElection | None = None


@dataclass(frozen=True, slots=True, eq=False)
class RawRun:
    """A stored run's raw simulations, checked against what was stored.

    Attributes:
        draws: The simulations. Everything is the constituencies', except ``seats``,
            which counts seats of every kind.
        seat_count: How many seats of every kind there are.
        replay: Works one simulation out again, by its number.
        list_draws: The list ballot's simulations, whose "seats" are the regions and
            whose ``seats`` are the list seats won; None without a list ballot.
    """

    draws: SimulationDraws
    seat_count: int
    replay: Callable[[int], ReplayedRun]
    list_draws: SimulationDraws | None = None


def file_identity(path: Path) -> tuple[str, int, int, int]:
    """What a cached file is known by, so that a replaced one is read again.

    Raises:
        SimulationFileError: The file is missing or cannot be reached.
    """
    try:
        stat = path.stat()
    except OSError as err:
        raise SimulationFileError(
            "Raw simulations are unavailable. Run the model with raw saving enabled."
        ) from err
    return str(path.resolve()), stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size


@lru_cache(maxsize=2)
def _load(
    path: str, mtime: int, ctime: int, size: int
) -> tuple[SimulationDraws, DrawsMeta]:
    return load_draws(Path(path))


def raw_run(path: Path, run: RunRecord) -> SimulationDraws:
    """Read a one-ballot run's file and check it is the stored run's."""
    identity = file_identity(path)
    try:
        draws, meta = _load(*identity)
    except OSError as err:
        raise SimulationFileError(
            "Raw simulations are unavailable. Run the model with raw saving enabled."
        ) from err
    check_run(
        draws,
        meta,
        run,
        config_hash=draws.config_hash,
        input_hash=input_fingerprint(draws.replay.inputs) if draws.replay else None,
        seat_count=len(draws.seat_ids),
    )
    return draws


def one_ballot_run(path: Path, run: RunRecord) -> RawRun:
    """A run whose only seats are constituencies."""
    draws = raw_run(path, run)
    return RawRun(
        draws, len(draws.seat_ids), lambda index: ReplayedRun(replay(path, index))
    )


def check_run(
    draws: SimulationDraws,
    meta: DrawsMeta,
    run: RunRecord,
    *,
    config_hash: str,
    input_hash: str | None,
    seat_count: int,
) -> None:
    """Check that a raw file's simulations are the ones a run was summarised from.

    Args:
        draws: The simulations, with seats of every kind in ``seats``.
        meta: The run the file says it belongs to.
        run: The stored run.
        config_hash: The settings hash in the file.
        input_hash: The inputs' fingerprint, or None if the file has none to replay.
        seat_count: Seats of every kind in the parliament.

    Raises:
        SimulationFileError: The file is of another run, or its figures differ.
    """
    national = run.stored.national
    if (
        meta.election_id != run.election_id
        or meta.as_of_date != run.as_of
        or draws.seed != national.get("seed")
        or config_hash != national.get("config_hash")
        or draws.count != national.get("simulations")
        or set(map(str, draws.party_ids)) != set(mapping(national.get("parties")))
    ):
        raise SimulationFileError(
            "Raw file does not match this stored run (election/date/seed/config/axes). Only the matching saved run can be explored."
        )
    if run.stored.seats is not None and set(run.stored.seats) != set(
        map(str, draws.seat_ids)
    ):
        raise SimulationFileError("Raw seat ids do not match the stored run")
    if run.stored.regions is not None and set(run.stored.regions) != set(
        map(str, draws.region_ids)
    ):
        raise SimulationFileError("Raw region ids do not match the stored run")
    saved_hash = national.get("input_hash")
    if saved_hash and input_hash and saved_hash != input_hash:
        raise SimulationFileError(
            "Raw inputs do not match this stored run; a same-date rerun replaced it."
        )
    check_finite(draws)
    if (draws.seats < 0).any() or not (draws.seats.sum(axis=1) == seat_count).all():
        raise SimulationFileError("Raw file contains invalid seat totals")
    _check_outcomes(draws, run)


def check_finite(draws: SimulationDraws) -> None:
    """Refuse simulations with a missing or infinite figure."""
    for array in (
        draws.vote,
        draws.swing_type,
        draws.e_nat,
        draws.e_reg,
        draws.margin,
    ):
        if not np.isfinite(array).all():
            raise SimulationFileError("Raw file contains non-finite values")


def outcome_tail(national: Mapping[str, Any]) -> float:
    """Return the lower quantile of a stored run's central outcome interval.

    Rounded to 12 places so that, for example, a 0.9 interval gives exactly
    0.05 and the quantiles match the ones the model stored.

    Raises:
        SimulationFileError: The run stores no interval strictly between 0 and 1.
    """
    interval = national.get("interval")
    if not isinstance(interval, int | float) or not 0 < interval < 1:
        raise SimulationFileError("Stored run lacks a valid outcome interval")
    return round((1 - interval) / 2, 12)


def _check_outcomes(draws: SimulationDraws, run: RunRecord) -> None:
    """Detect stale same-date files, including legacy files without input hashes."""
    national = run.stored.national
    tail = outcome_tail(national)
    parties = mapping(national.get("parties"))
    for k, party in enumerate(draws.party_ids):
        item = mapping(parties.get(str(party)))
        counts = draws.seats[:, k]
        start = int(counts.min())
        histogram = {"start": start, "counts": np.bincount(counts - start).tolist()}
        seats = (
            np.quantile(counts, [tail, 0.5, 1 - tail], method="inverted_cdf")
            .astype(int)
            .tolist()
        )
        votes_match = votes_agree(draws.vote[:, k], item.get("v"), tail)
        # Summaries stored before mean seats have none; one that has a mean
        # must be this file's, rounded to its 2 dp.
        saved_mean = item.get("mean")
        mean_matches = saved_mean is None or (
            isinstance(saved_mean, int | float)
            and not isinstance(saved_mean, bool)
            and abs(float(saved_mean) - float(counts.mean())) <= 0.005 + 1e-9
        )
        if (
            item.get("hist") != histogram
            or item.get("s") != seats
            or not votes_match
            or not mean_matches
        ):
            raise SimulationFileError(
                "Raw outcomes do not match this stored run; the raw file may predate a rerun."
            )
    if run.stored.seats:
        for s, seat in enumerate(draws.seat_ids):
            wins = (
                np.bincount(draws.winner[:, s], minlength=len(draws.party_ids))
                / draws.count
            )
            stored = mapping(run.stored.seats.get(str(seat)))
            if any(
                round(float(wins[k]), 4) != mapping(stored.get(str(p))).get("w", 0)
                for k, p in enumerate(draws.party_ids)
            ):
                raise SimulationFileError(
                    "Raw seat winners do not match this stored run"
                )


def votes_agree(votes: NDArray[np.float32], saved: object, tail: float) -> bool:
    """Whether a party's simulated votes have the interval that was stored for them."""
    if not (
        isinstance(saved, list)
        and len(saved) == 2
        and all(
            isinstance(value, int | float) and math.isfinite(value) for value in saved
        )
    ):
        return False
    # Summaries round float64 quantiles to 0.01 points; raw votes retain
    # float32 precision. A value can cross a rounding boundary on storage.
    tolerance = 0.005 + float(np.spacing(np.abs(votes)).max())
    return all(
        abs(float(value) - stored) <= tolerance
        for value, stored in zip(np.quantile(votes, [tail, 1 - tail]), saved)
    )


def majority_threshold(run: RunRecord, draws: SimulationDraws) -> int | None:
    if draws.replay:
        return draws.replay.config.majority_threshold
    value = mapping(mapping(run.stored.national.get("budget")).get("config")).get(
        "majority_threshold"
    )
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def filter_draws(
    draws: SimulationDraws,
    args: Mapping[str, str],
    threshold: int | None,
    seat_count: int | None = None,
) -> NDArray[np.bool_]:
    """Combine all requested predicates; reject invalid filters, never ignore them.

    ``seat_count`` is the number of seats of every kind, if not all are constituencies.
    """
    most = len(draws.seat_ids) if seat_count is None else seat_count
    mask = np.ones(draws.count, dtype=bool)
    for name in ("majority", "largest"):
        if not args.get(name):
            continue
        try:
            k = draws.party_ids.index(int(args[name]))
        except (ValueError, TypeError) as err:
            raise SimulationFileError(f"Choose a valid {name} party") from err
        if name == "majority":
            if threshold is None:
                raise SimulationFileError(
                    "Majority threshold was not stored for this run"
                )
            mask &= draws.seats[:, k] >= threshold
        else:
            mask &= draws.seats[:, k] == draws.seats.max(axis=1)
    if args.get("hung"):
        if args["hung"] not in ("yes", "no"):
            raise SimulationFileError("Choose yes or no for hung parliament")
        if threshold is None:
            raise SimulationFileError("Majority threshold was not stored for this run")
        hung = draws.seats.max(axis=1) < threshold
        mask &= hung if args["hung"] == "yes" else ~hung
    for k, party in enumerate(draws.party_ids):
        bounds = []
        for key in (f"min_{party}", f"max_{party}"):
            try:
                value = int(args[key]) if args.get(key) else None
            except ValueError as err:
                raise SimulationFileError("Seat bounds must be whole numbers") from err
            if value is not None and not 0 <= value <= most:
                raise SimulationFileError("Seat bounds must lie within the seat count")
            bounds.append(value)
        lo, hi = bounds
        if lo is not None and hi is not None and lo > hi:
            raise SimulationFileError("Minimum seats cannot exceed maximum seats")
        if lo is not None:
            mask &= draws.seats[:, k] >= lo
        if hi is not None:
            mask &= draws.seats[:, k] <= hi
    return mask


def comparison(draws: SimulationDraws, selected: NDArray[np.bool_]) -> dict[str, Any]:
    """Describe associations, without claiming any error is a necessary condition."""
    count = int(selected.sum())

    def mean(array: NDArray[Any]) -> list[Any] | float | None:
        return np.mean(array, axis=0).tolist() if len(array) else None

    return {
        "count": count,
        "total": len(selected),
        "percent": 100 * count / len(selected),
        "swing_type_all": mean(draws.swing_type),
        "swing_type_selected": mean(draws.swing_type[selected]),
        "national_all": mean(draws.e_nat),
        "national_selected": mean(draws.e_nat[selected]),
        "regional_all": mean(draws.e_reg),
        "regional_selected": mean(draws.e_reg[selected]),
        "seats_all": np.median(draws.seats, axis=0).tolist(),
        "seats_selected": np.median(draws.seats[selected], axis=0).tolist()
        if count
        else None,
        "vote_all": np.median(draws.vote, axis=0).tolist(),
        "vote_selected": np.median(draws.vote[selected], axis=0).tolist()
        if count
        else None,
        "indices": np.flatnonzero(selected)[:100].tolist(),
    }


@lru_cache(maxsize=4)
def _replay(
    path: str, mtime: int, ctime: int, size: int, index: int
) -> ReplayedSimulation:
    draws, _ = _load(path, mtime, ctime, size)
    return replay_simulation(draws, index)


def replay(path: Path, index: int) -> ReplayedSimulation:
    return _replay(*file_identity(path), index)


def normal_term(value: float, sd: float) -> dict[str, float | None]:
    """A two-sided marginal normal tail, not a joint simulation probability."""
    z = value / sd if sd > 0 else None
    tail = math.erfc(abs(z) / math.sqrt(2)) if z is not None else None
    return {
        "value": value,
        "sd": sd,
        "z": z,
        "one_in": 1 / tail if tail and tail > 1e-300 else None,
    }


def seat_decomposition(
    draws: SimulationDraws, result: ReplayedSimulation, seat_id: int
) -> dict[str, Any]:
    """Expose the very same arithmetic and fallback used by the vectorised engine."""
    if draws.replay is None:
        raise SimulationFileError("No supported input snapshot for exact decomposition")
    inputs = draws.replay.inputs
    try:
        s = inputs.seat_ids.index(seat_id)
    except ValueError as err:
        raise SimulationFileError("Seat is not in this simulation run") from err
    r = int(inputs.seat_region[s])
    base = inputs.seat_baseline[s]
    config = draws.replay.config
    terms = swing_terms(inputs, result.errors, config)
    region_swing, fraction = terms.region_swing[0, r], terms.fraction[0, r]
    proportional = terms.proportional[0, s]
    national = result.errors.national_by_region[0, r]
    regional = result.errors.regional[0, r]
    noise = result.errors.seat[0, s]
    swing_type_term = swing_beyond_flat(region_swing, proportional, fraction)
    x = share_after_swing(base, region_swing, proportional, fraction)
    x += noise
    clamped = np.maximum(x, 0)
    scales = result.scales
    q = scales.seat_weight[s]
    raw = scales.seat_sd[s]
    applied = np.sqrt(np.maximum(0, raw**2 * (1 - 2 * q) + q**2 * (raw**2).sum()))
    central = deterministic_projection(inputs, config).share[0, s]
    rows = [
        {
            "party": str(party),
            "baseline": float(base[k]),
            "uniform": float(inputs.region_swing[r, k]),
            "national": float(national[k]),
            "regional": float(regional[k]),
            "region_swing": float(region_swing[k]),
            "fall_fraction": float(terms.fall[0, r, k]),
            "rule_fraction": float(terms.rule_fraction[0, r, k]),
            "swing_type_draw": float(result.errors.swing_type[0, k]),
            "swing_type_sd": float(terms.spread[0, r, k]),
            "swing_type_error": float(terms.random[0, r, k]),
            "proportional_fraction": float(fraction[k]),
            "proportional": float(proportional[k]),
            "swing_type_term": float(swing_type_term[k]),
            "seat": float(noise[k]),
            "seat_raw_sd": float(raw[k]),
            "seat_sd": float(applied[k]),
            "x": float(x[k]),
            "clamped": float(clamped[k]),
            "share": float(result.projection.share[0, s, k]),
            "central": float(central[k]),
        }
        for k, party in enumerate(inputs.party_ids)
    ]
    return {
        "rows": rows,
        "region": str(inputs.region_ids[r]),
        "fallback": bool(clamped.sum() <= 0),
        "winner": str(inputs.party_ids[int(result.projection.winner[0, s])]),
    }


def central_decomposition(
    draws: SimulationDraws, result: ReplayedSimulation, seat_id: int
) -> dict[str, Any]:
    """The central forecast's working for a seat: a simulation with no errors.

    Args:
        draws: The ballot's simulations.
        result: Any replayed simulation of theirs, for the error sizes.
        seat_id: The seat.
    """
    if draws.replay is None:
        raise SimulationFileError("No supported input snapshot for exact decomposition")
    inputs, config = draws.replay.inputs, draws.replay.config
    central = replace(
        result,
        errors=ErrorDraws.zeros(inputs),
        projection=deterministic_projection(inputs, config),
    )
    return seat_decomposition(draws, central, seat_id)
