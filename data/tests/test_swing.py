"""Tests for ``models.support.swing``, and that every user of the rule takes it there.

The caller tests use a proportional fraction well away from 0, where the flat, blended
and proportional rules all give different answers.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from console.westminster.uncertainty.explorer_data import seat_decomposition
from models.support.calibration import (
    ElectionVotes,
    PairCells,
    SwingCell,
    build_pair_cells,
    fit_pair,
    predicted_shares,
)
from models.support.monte_carlo import (
    ErrorDraws,
    project_seats_vectorised,
    run_simulations,
)
from models.support.simulation_replay import replay_simulation
from models.support.swing import (
    FloatArray,
    proportional_swing,
    proportional_swing_where,
    share_after_swing,
    swing_beyond_flat,
)
from models.support.uncertainty import UncertaintyConfig
from models.westminster import run_uns_model
from models.westminster.westminster_validation import (
    HistoricalPair,
    _conditional_draws,
    historical_validation,
)
from tests.test_monte_carlo import WORLD, world_config

FRACTION = 0.6

# A party on 40% in a seat and 25% in its region, falling 10 points there: flat, it
# falls 10 to 30; in proportion, 16 to 24; at 0.6, 13.6 to 26.4.
SEAT, REGION, SWING = 40.0, 25.0, -10.0


def _to_percent(raw: FloatArray) -> FloatArray:
    clamped = np.maximum(raw, 0.0)
    shares: FloatArray = clamped / clamped.sum(axis=-1, keepdims=True) * 100.0
    return shares


# ── The rule ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("fraction", "share"), [(0.0, 30.0), (1.0, 24.0), (FRACTION, 26.4)]
)
def test_fraction_runs_from_flat_to_proportional(fraction: float, share: float) -> None:
    proportional = proportional_swing(SEAT, REGION, SWING)

    assert proportional == -16.0
    assert share_after_swing(SEAT, SWING, proportional, fraction) == pytest.approx(
        share
    )
    assert swing_beyond_flat(SWING, proportional, fraction) == pytest.approx(
        share - 30.0
    )


def test_fraction_zero_is_the_flat_swing_to_the_last_bit() -> None:
    rng = np.random.default_rng(4)
    seat, region, swing = rng.uniform(1, 60, (3, 500))

    share = share_after_swing(seat, swing, proportional_swing(seat, region, swing), 0.0)

    assert (share == seat + swing).all()


def test_arrays_match_floats_with_one_fraction_per_simulation() -> None:
    seat = np.array([[40.0, 10.0], [5.0, 60.0]])
    region = np.array([[25.0, 30.0], [25.0, 30.0]])
    swing = np.array([[-10.0, 4.0], [-10.0, 4.0]])
    before = seat.copy()
    fractions = np.array([-0.2, 0.0, FRACTION])

    shares = share_after_swing(
        seat, swing, proportional_swing(seat, region, swing), fractions[:, None, None]
    )

    assert shares.shape == (3, 2, 2)
    assert (seat == before).all()
    for (s, n, k), share in np.ndenumerate(shares):
        base, move = float(seat[n, k]), float(swing[n, k])
        proportional = proportional_swing(base, float(region[n, k]), move)
        assert share == share_after_swing(base, move, proportional, float(fractions[s]))


def test_a_party_the_rule_does_not_apply_to_stays_flat() -> None:
    swing = proportional_swing_where(
        np.array([True, False, False]),
        np.array([SEAT, SEAT, SEAT]),
        np.array([REGION, REGION, 0.0]),
        np.array([SWING, SWING, SWING]),
    )

    assert swing.tolist() == [-16.0, SWING, SWING]


# ── Every caller ──────────────────────────────────────────────────────────────


def test_central_projection(monkeypatch: pytest.MonkeyPatch) -> None:
    # The projection is flat today, so replace the fraction it passes and check that
    # its votes follow the shared rule.
    def blended(
        seat_baseline: float,
        regional_swing: float,
        proportional: float,
        fraction: float,
    ) -> float:
        assert fraction == 0.0
        return share_after_swing(
            seat_baseline,
            regional_swing,
            proportional_swing(seat_baseline, REGION, regional_swing),
            FRACTION,
        )

    monkeypatch.setattr(run_uns_model, "share_after_swing", blended)
    votes = {1: {1: 40_000_000.0, 2: 60_000_000.0}}

    projected, _ = run_uns_model.project_seat_votes(
        votes, {1: 9}, {1, 2}, {9: {1: SWING, 2: 5.0}}, {}
    )

    # 26.4 as above; 60 + 5 + 0.6 x (12 - 5) = 69.2.
    assert {row["party_id"]: row["vote_total"] for row in projected} == {
        1: round(26.4 / 95.6 * 1e8),
        2: round(69.2 / 95.6 * 1e8),
    }


def test_simulation() -> None:
    inputs = WORLD.inputs()
    errors = dataclasses.replace(
        ErrorDraws.zeros(inputs), swing_type=np.array([FRACTION])
    )
    region = inputs.seat_region
    raw = share_after_swing(
        inputs.seat_baseline,
        inputs.region_swing[region],
        proportional_swing_where(
            inputs.region_proportional[region],
            inputs.seat_baseline,
            inputs.region_baseline[region],
            inputs.region_swing[region],
        ),
        FRACTION,
    )

    share = project_seats_vectorised(inputs, errors).share[0]

    assert share == pytest.approx(_to_percent(raw), abs=1e-10)
    flat = _to_percent(inputs.seat_baseline + inputs.region_swing[region])
    assert abs(share - flat).max() > 0.5


def _pair() -> tuple[PairCells, ElectionVotes]:
    """Two seats, 70/30 and 10/90, in a region where party 1 falls from 40% to 25%."""
    regions = {1: 9, 2: 9}
    earlier = ElectionVotes(
        "E0", {1: {1: 700.0, 2: 300.0}, 2: {1: 100.0, 2: 900.0}}, regions
    )
    later = ElectionVotes(
        "E1", {1: {1: 400.0, 2: 600.0}, 2: {1: 100.0, 2: 900.0}}, regions
    )
    cells = build_pair_cells(
        earlier,
        later,
        excluded_seats=(),
        additive_party_ids=(),
        min_regional_share=1.0,
    )
    return cells, later


def _pair_shares(fraction: FloatArray | float) -> list[FloatArray]:
    """Each :func:`_pair` seat's shares from the shared rule, before clamping."""
    region, swing = np.array([40.0, 60.0]), np.array([-15.0, 15.0])
    return [
        share_after_swing(
            seat, swing, proportional_swing(seat, region, swing), fraction
        )
        for seat in (np.array([70.0, 30.0]), np.array([10.0, 90.0]))
    ]


def test_calibration_prediction() -> None:
    cells, _later = _pair()

    for seat, raw in zip(cells.seats, _pair_shares(FRACTION), strict=True):
        assert predicted_shares(seat, FRACTION) == pytest.approx(_to_percent(raw))


def test_calibration_cell() -> None:
    cell = SwingCell(
        seat_id=1,
        party_id=1,
        region_id=1,
        p0=SEAT,
        p1=0.0,
        region0=REGION,
        region1=REGION + SWING,
    )

    assert cell.proportional == proportional_swing(SEAT, REGION, SWING)
    assert cell.swing_beyond_flat(FRACTION) == swing_beyond_flat(
        SWING, cell.proportional, FRACTION
    )


def test_historical_validation() -> None:
    cells, later = _pair()
    config = UncertaintyConfig()
    pair = HistoricalPair(fit_pair("x", "E0", "E1", cells, config), cells, later, "")
    count = 200

    # With no seat noise the winners depend on the drawn fractions alone.
    totals, probabilities, _actual, _central = _conditional_draws(
        pair, config, 0.0, 3.0, count, np.random.default_rng(5), shared_lambda=True
    )

    fractions = 3.0 * np.random.default_rng(5).standard_normal(count)[:, None]
    winners = [np.maximum(raw, 0.0).argmax(axis=1) for raw in _pair_shares(fractions)]
    assert totals[:, 0].tolist() == sum(winner == 0 for winner in winners).tolist()
    assert probabilities[:, 0].tolist() == [(w == 0).mean() for w in winners]
    # Flat, party 1 keeps the first seat 55 to 45; a fraction over 2.67 loses it.
    assert 0 < probabilities[0, 0] < 1


def test_historical_residual_coverage() -> None:
    cells, later = _pair()
    config = UncertaintyConfig()
    fit = fit_pair("held", "E0", "E1", cells, config)
    # Training scales of exactly σ_λ = 1 and σ_seat = 4 (1.4826 x the median deviation).
    deviation = 4.0 / 1.4826
    training = dataclasses.replace(
        fit,
        label="training",
        lam=1.0,
        residuals=dataclasses.replace(fit.residuals, raw=(-deviation, 0.0, deviation)),
    )
    pairs = [HistoricalPair(f, cells, later, "") for f in (fit, training)]

    held = historical_validation(pairs, config, {}, count=2)["pairs"][0]

    assert held["sigma_lambda"] == 1.0
    assert held["sigma_seat"] == pytest.approx(4.0)
    # Flat, the first seat goes to 55/45 and the second to 0/100, which has no seat
    # noise and is left out. Both cells of the first seat miss the flat swing by 15.
    # Seat noise has SD 4 x 1.086 x 0.711 = 3.09 for each. The swing type adds
    # 26.25 - 15 = 11.25 for party 1 and 15 - 7.5 = 7.5 for party 2, so 1.645 SDs are
    # 19.2 (covered) and 13.3 (not). Seat noise alone would reach only 5.1.
    coverage = held["residual_coverage"]
    assert (coverage["covered"], coverage["count"]) == (1, 2)


def test_console_seat_breakdown() -> None:
    inputs = WORLD.inputs()
    draws = run_simulations(inputs, world_config(), 11, keep_raw=True).draws
    assert draws is not None
    index = int(np.argmax(np.abs(draws.lam)))
    result = replay_simulation(draws, index)
    fraction = float(result.errors.swing_type[0])
    assert abs(fraction) > 0.5

    for n, seat_id in enumerate(inputs.seat_ids):
        r = int(inputs.seat_region[n])
        swing = inputs.region_swing[r]
        proportional = proportional_swing_where(
            inputs.region_proportional[r],
            inputs.seat_baseline[n],
            inputs.region_baseline[r],
            swing,
        )
        errors = (
            result.errors.national_by_region[0, r]
            + result.errors.regional[0, r]
            + result.errors.seat[0, n]
        )
        x = share_after_swing(inputs.seat_baseline[n], swing, proportional, fraction)

        rows = seat_decomposition(draws, result, seat_id)["rows"]

        assert [row["proportional"] for row in rows] == proportional.tolist()
        assert [row["lambda_term"] for row in rows] == pytest.approx(
            swing_beyond_flat(swing, proportional, fraction).tolist()
        )
        assert [row["x"] for row in rows] == pytest.approx((x + errors).tolist())
