#!/usr/bin/env python3
"""Fit the spread of each party's swing type from past elections.

Measures how proportional every large change in a party's vote was at the ten elections
the backtest covers, and how far that was from what the model's rule for large falls
gives. The root mean square of those differences, falls and rises apart, is
``sigma_lambda_fall`` and ``sigma_lambda_rise``. ``calibrate_uncertainty.py`` writes the
same fit to the settings and the calibration report.

It also prints what a refit of the seat and regional scales would give, for comparison
with the settings in use; nothing applies those.

Reads the backtest's committed fixtures and its local file of four older pairs. Never
opens the elections database and writes nothing.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Collection, Iterable, Mapping, Sequence
from pathlib import Path

import numpy as np

from models.support.calibration import (
    SWING_TYPE_MIN_MOVE,
    SWING_TYPE_MIN_SHARE,
    CalibrationError,
    ElectionVotes,
    PairCells,
    SeatSwing,
    SwingCell,
    SwingTypeCase,
    build_pair_cells,
    fit_swing_type_spreads,
    lambda_sums,
    robust_spread,
    rule_fractions,
    seat_predictions,
    seat_residuals,
    swing_type_case,
)
from models.support.monte_carlo import (
    FloatArray,
    centring_sd_ratio,
    centring_weights,
    share_scale_array,
)
from models.support.swing import total_fraction
from models.support.uncertainty import UncertaintyConfig, load_uncertainty_config
from models.westminster.backtest import (
    ALL_PAIRS,
    CAMPAIGNS,
    COMMITTED_PAIRS,
    EXTRA_PAIRS_PATH,
    OTHERS,
    PARTY_KEYS,
    BacktestSettings,
    ElectionPair,
    campaign_projection,
    load_campaign_polls,
    load_pairs,
    region_shares,
    vote_shares,
)


def load_fit_pairs(extra_pairs: Path = EXTRA_PAIRS_PATH) -> dict[str, ElectionPair]:
    """Load all ten election pairs, in date order.

    Raises:
        CalibrationError: The local file is absent or does not hold the other four:
            a fit on fewer elections would quietly give different spreads.
    """
    if not extra_pairs.exists():
        raise CalibrationError(
            f"{extra_pairs} does not exist; the swing-type fit needs all ten pairs"
        )
    pairs = load_pairs() | load_pairs(extra_pairs)
    if pairs.keys() != set(ALL_PAIRS):
        raise CalibrationError(f"{extra_pairs} does not complete the ten pairs")
    return {label: pairs[label] for label in ALL_PAIRS}


def _pair_cells(pair: ElectionPair, config: UncertaintyConfig) -> PairCells:
    regions = {
        seat: region
        for seat, region in pair.region_by_seat.items()
        if region is not None
    }
    return build_pair_cells(
        ElectionVotes("earlier", pair.base_votes, regions),
        ElectionVotes("later", pair.target_votes, regions),
        excluded_seats=(),
        additive_party_ids=(OTHERS,),
        min_regional_share=config.lambda_min_share,
    )


def _by_party(cells: Iterable[SwingCell]) -> dict[int, list[SwingCell]]:
    groups: dict[int, list[SwingCell]] = {}
    for cell in cells:
        groups.setdefault(cell.party_id, []).append(cell)
    return groups


def measure_swing_types(
    pairs: Mapping[str, ElectionPair], config: UncertaintyConfig
) -> list[SwingTypeCase]:
    """Measure every party whose Great Britain share moved enough to tell.

    Args:
        pairs: The election pairs by label.
        config: The settings, for the rule for large falls.

    Returns:
        One case per election and party, in that order.
    """
    cases = []
    for label, pair in pairs.items():
        before = vote_shares(pair.base_votes, pair.base_votes)
        after = vote_shares(pair.target_votes, pair.target_votes)
        groups = _by_party(_pair_cells(pair, config).cells)
        for party in sorted(groups):
            swing = after.get(party, 0.0) - before[party]
            if (
                before[party] >= SWING_TYPE_MIN_SHARE
                and abs(swing) >= SWING_TYPE_MIN_MOVE
            ):
                cases.append(
                    swing_type_case(
                        label, PARTY_KEYS[party], swing, groups[party], config
                    )
                )
    return cases


# ── What a refit of the other scales would give ───────────────────────────────


def refit_seat_scale(pairs: Iterable[ElectionPair], config: UncertaintyConfig) -> float:
    """Return the ``sigma_seat`` these elections suggest for the current model.

    As the calibration fits it (robust spread of the scaled seat residuals, in raw
    engine units), but around the swing the engine now draws: the rule for large falls
    plus each party's own fitted departure from it at that election.
    """
    residuals: list[float] = []
    for pair in pairs:
        pair_cells = _pair_cells(pair, config)
        ruled = seat_predictions(
            pair_cells.seats, lambda seat: rule_fractions(seat, config), config
        )
        departures = {}
        for party, cells in _by_party(pair_cells.cells).items():
            missed = sum(
                (
                    cell.y
                    - cell.additive
                    - cell.swing_beyond_flat(ruled[(cell.seat_id, party)].fraction)
                )
                * cell.swing_beyond_flat(1.0)
                for cell in cells
            )
            levers = lambda_sums(cells).lever_squares
            departures[party] = missed / levers if levers else 0.0

        def fitted(
            seat: SeatSwing, departures: Mapping[int, float] = departures
        ) -> FloatArray:
            own = np.array([departures.get(party, 0.0) for party in seat.party_ids])
            return total_fraction(rule_fractions(seat, config), own)

        predictions = seat_predictions(pair_cells.seats, fitted, config)
        residuals += seat_residuals(pair_cells.cells, predictions, config).raw
    return robust_spread(residuals).sd


def refit_regional_scale(
    years: Collection[int],
    pairs: Mapping[str, ElectionPair],
    settings: BacktestSettings,
) -> float:
    """Return the ``sigma_reg`` these campaigns' polls suggest.

    For each party polled in every region: how far its poll average missed the result
    in each region, beyond its miss over Great Britain. The sampling variance is taken
    off the squares, and what is left is put in raw engine units. Polls of an area
    covering several regions carry one swing to all of them, so part of this is their
    coarseness and not regional polling error.
    """
    config = settings.uncertainty
    squares: list[float] = []
    for year in years:
        pair = pairs[CAMPAIGNS[year][1]]
        inputs = campaign_projection(
            year, pair, load_campaign_polls(year), settings
        ).inputs
        results = region_shares(pair, pair.target_votes)
        actual = np.array(
            [
                [results[region].get(party, 0.0) for party in inputs.party_ids]
                for region in inputs.region_ids
            ]
        )
        average = inputs.region_average
        turnout = np.bincount(inputs.seat_region, weights=inputs.seat_turnout)
        missed = average - actual
        missed -= np.average(missed, axis=0, weights=turnout)
        scale = share_scale_array(average, config)
        weights = centring_weights(average, inputs.region_polled)
        applied = scale * centring_sd_ratio(scale, weights)
        everywhere = inputs.region_polled.all(axis=0) & (
            np.array(inputs.party_ids) != OTHERS
        )
        # Taking each party's own mean off removes one of R degrees of freedom.
        count = inputs.region_count
        excess = missed**2 * count / (count - 1) - inputs.region_variance
        squares += (excess / applied**2)[:, everywhere].ravel().tolist()
    return math.sqrt(max(0.0, float(np.mean(squares))))


# ── Command ───────────────────────────────────────────────────────────────────


def case_lines(cases: Iterable[SwingTypeCase]) -> list[str]:
    """Return the cases as a printable table."""
    header = (
        f"{'election':<12} {'party':<6} {'GB swing':>8} {'seats':>6} "
        f"{'measured':>9} {'rule':>6} {'deviation':>10}"
    )
    return [header] + [
        f"{case.election:<12} {case.party:<6} {case.national_swing:>+8.1f} "
        f"{case.cells:>6} {case.measured:>+9.2f} {case.rule:>+6.2f} "
        f"{case.deviation:>+10.2f}"
        for case in cases
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--extra-pairs",
        type=Path,
        default=EXTRA_PAIRS_PATH,
        help="Local file of the four pairs not in the repository (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    try:
        config = load_uncertainty_config()
        pairs = load_fit_pairs(args.extra_pairs)
        cases = measure_swing_types(pairs, config)
        spreads = fit_swing_type_spreads(cases)
        committed = [pairs[label] for label in COMMITTED_PAIRS]
        seat = refit_seat_scale(pairs.values(), config)
        seat_committed = refit_seat_scale(committed, config)
        settings = BacktestSettings.current()
        regional = refit_regional_scale(CAMPAIGNS, pairs, settings)
        by_year = {
            year: refit_regional_scale([year], pairs, settings) for year in CAMPAIGNS
        }
    except (OSError, ValueError) as err:
        print(f"Fit failed: {err}", file=sys.stderr)
        return 1
    print("\n".join(case_lines(cases)))
    falls = sum(case.is_fall for case in cases)
    print(
        f"\nsigma_lambda_fall {spreads.fall:.3f} from {falls} falls "
        f"(in use: {config.sigma_lambda_fall})"
        f"\nsigma_lambda_rise {spreads.rise:.3f} from {len(cases) - falls} rises "
        f"(in use: {config.sigma_lambda_rise})"
        "\n\nA refit of the other scales, not applied:"
        f"\nsigma_seat {seat:.2f} on all ten pairs, {seat_committed:.2f} on the "
        f"committed six (in use: {config.sigma_seat})"
        f"\nsigma_reg {regional:.2f} on the three campaigns, "
        + ", ".join(f"{year} {value:.2f}" for year, value in by_year.items())
        + f" (in use: {config.sigma_reg})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
