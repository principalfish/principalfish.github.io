"""Tests for ``models.support.two_ballot``: constituencies and list seats together."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from models.holyrood.run_holyrood_uns_model import dhondt_allocate_ordered
from models.support.monte_carlo import FloatArray
from models.support.two_ballot import (
    BallotInputs,
    TwoBallotInputs,
    TwoBallotStreams,
    allocate_list_seats,
    ballot_scales,
    build_ballot_inputs,
    count_list_seats,
    list_rounds,
    run_two_ballot_simulations,
)
from models.support.two_ballot_replay import replay_election
from models.support.uncertainty import UncertaintyConfig, UncertaintyError

CONFIG = UncertaintyConfig(simulations=300, chunk_size=100, majority_threshold=65)
NO_ERRORS = replace(
    CONFIG,
    sigma_nat=0.0,
    sigma_reg=0.0,
    sigma_seat=0.0,
    sigma_lambda_fall=0.0,
    sigma_lambda_rise=0.0,
)


# ── allocate_list_seats ───────────────────────────────────────────────────────


@pytest.mark.parametrize("highest_vote", [3, 12, 1_000_000])
def test_list_allocation_matches_the_scalar_version(highest_vote: int) -> None:
    """The same winners in the same order; the small vote totals force many ties."""
    rng = np.random.default_rng(highest_vote)
    votes = rng.integers(0, highest_vote, (400, 3, 6), endpoint=True).astype(float)
    held = rng.integers(0, 4, votes.shape)
    list_seats = np.array([7, 0, 3])
    can_win = np.array([True, True, False, True, True, True])

    winners = allocate_list_seats(votes, held, list_seats, can_win)

    expected = np.full_like(winners, -1)
    for sim, region in np.ndindex(votes.shape[:2]):
        allocated = dhondt_allocate_ordered(
            dict(enumerate(votes[sim, region].tolist())),
            dict(enumerate(held[sim, region].tolist())),
            int(list_seats[region]),
            ineligible_party_ids={2},
        )
        expected[sim, region, : len(allocated)] = allocated
    np.testing.assert_array_equal(winners, expected)
    counts = count_list_seats(winners, 6)
    for party in range(6):
        np.testing.assert_array_equal(
            counts[..., party], (winners == party).sum(axis=-1)
        )


def test_a_tie_goes_to_the_first_party() -> None:
    # 100/1, 200/2 and 300/3 are level, then 100/2 and 200/3 and 300/4 are not.
    winners = allocate_list_seats(
        np.array([[[100.0, 200.0, 300.0]]]),
        np.array([[[0, 1, 2]]]),
        np.array([3]),
        np.ones(3, dtype=np.bool_),
    )

    assert winners.tolist() == [[[0, 1, 2]]]


def test_no_party_that_can_win_leaves_the_seats_empty() -> None:
    winners = allocate_list_seats(
        np.array([[[5.0, 0.0]]]),
        np.zeros((1, 1, 2), dtype=np.int32),
        np.array([2]),
        np.array([False, True]),
    )

    assert winners.tolist() == [[[-1, -1]]]
    assert count_list_seats(winners, 2).tolist() == [[[0, 0]]]


# ── A small world: two regions, three parties ─────────────────────────────────


def test_list_rounds_show_the_divisions_behind_each_seat() -> None:
    votes = {1: 90.0, 2: 50.0, 3: 1000.0}

    first, second = list_rounds(votes, {1: 1}, [2, 1], cannot_win=[3])

    assert (first.winner, first.quotients) == (2, {1: 45.0, 2: 50.0})
    assert (second.winner, second.quotients) == (1, {1: 45.0, 2: 25.0})
    assert second.held == {1: 1, 2: 1, 3: 0}


@pytest.mark.parametrize("winner", [1, 3])
def test_a_list_winner_without_the_largest_quotient_is_an_error(winner: int) -> None:
    with pytest.raises(UncertaintyError, match="did not win list seat 1"):
        list_rounds({1: 90.0, 2: 50.0, 3: 1000.0}, {1: 1}, [winner], cannot_win=[3])


def _ballot(
    votes: dict[int, dict[int, float]],
    regions: dict[int, int | None],
    average: dict[int, float],
    variance: float,
    *,
    flat: bool,
) -> BallotInputs:
    shares: dict[int, dict[int, float]] = {}
    for seat, row in votes.items():
        region = regions[seat]
        assert region is not None
        total = shares.setdefault(region, dict.fromkeys(average, 0.0))
        for party, value in row.items():
            total[party] += value
    for row in shares.values():
        size = sum(row.values())
        row.update({party: 100 * value / size for party, value in row.items()})
    return build_ballot_inputs(
        config=CONFIG,
        votes=votes,
        region_by_seat_id=regions,
        party_universe=average,
        region_swings={},
        region_baseline_shares=shares,
        average_shares=average,
        sampling_variances={
            party: variance * share * (100 - share) for party, share in average.items()
        },
        flat_party_ids=average if flat else (),
    )


AVERAGE = {1: 50.0, 2: 30.0, 3: 20.0}


def _world(
    *,
    variance: float = 0.001,
    list_average: dict[int, float] = AVERAGE,
    correlation: float = 0.6,
) -> TwoBallotInputs:
    constituencies = {
        11: {1: 60.0, 2: 40.0},
        12: {1: 45.0, 2: 55.0},
        # Party 3 stands in region 2 only.
        21: {1: 40.0, 2: 20.0, 3: 40.0},
        22: {1: 50.0, 2: 30.0, 3: 20.0},
        23: {1: 20.0, 2: 50.0, 3: 30.0},
    }
    lists = {1: {1: 50.0, 2: 30.0, 3: 20.0}, 2: {1: 40.0, 2: 35.0, 3: 25.0}}
    return TwoBallotInputs(
        constituency=_ballot(
            constituencies,
            {seat: seat // 10 for seat in constituencies},
            AVERAGE,
            variance,
            flat=False,
        ),
        list_ballot=_ballot(lists, {1: 1, 2: 2}, list_average, variance, flat=True),
        list_seats=np.array([4, 3]),
        can_win_list_seats=np.array([True, True, True]),
        sampling_correlation=np.full(3, correlation),
    )


def _errors(
    inputs: TwoBallotInputs, config: UncertaintyConfig, count: int
) -> tuple[FloatArray, FloatArray]:
    """The polling errors each ballot applies, shape (S, R, K)."""
    scales = (
        ballot_scales(inputs.constituency, config),
        ballot_scales(inputs.list_ballot, replace(config, sigma_seat=0.0)),
    )
    first, second = TwoBallotStreams.from_seed(1).next(
        scales, inputs.sampling_correlation, count
    )
    assert not second.seat.any()
    return (
        first.national_by_region + first.regional,
        second.national_by_region + second.regional,
    )


def test_equal_shares_get_the_same_national_and_regional_errors_on_both_ballots() -> (
    None
):
    first, second = _errors(_world(variance=0.0), CONFIG, 50)

    np.testing.assert_allclose(first, second)
    # A regional error of its own, and so not one error for the whole country.
    assert (first[:, 0] != first[:, 1]).all()


def test_errors_follow_each_ballots_own_share() -> None:
    smaller = {1: 55.0, 2: 35.0, 3: 10.0}

    first, second = _errors(_world(variance=0.0, list_average=smaller), CONFIG, 5000)

    assert np.corrcoef(first[:, 0, 2], second[:, 0, 2])[0, 1] > 0.95
    assert second[:, 0, 2].std() < 0.85 * first[:, 0, 2].std()


def test_a_party_with_no_votes_in_a_region_has_the_errors_there() -> None:
    first, _ = _errors(_world(), CONFIG, 50)

    assert (first[:, 0, 2] != 0).all()


def test_the_sampling_error_is_national_and_correlated_across_ballots() -> None:
    first, second = _errors(_world(), NO_ERRORS, 40_000)

    # One poll average covers both regions, so its error does not average out.
    np.testing.assert_array_equal(first[:, 0], first[:, 1])
    np.testing.assert_array_equal(second[:, 0], second[:, 1])
    np.testing.assert_allclose(first.sum(axis=-1), 0.0, atol=1e-9)
    expected = [np.sqrt(0.001 * share * (100 - share)) for share in AVERAGE.values()]
    for errors in (first, second):
        np.testing.assert_allclose(errors[:, 0].std(axis=0), expected, rtol=0.02)
    for party in range(3):
        measured = np.corrcoef(first[:, 0, party], second[:, 0, party])[0, 1]
        assert measured == pytest.approx(0.6, abs=0.02)


def test_the_constituency_ballot_ignores_the_correlation() -> None:
    runs = [
        run_two_ballot_simulations(_world(correlation=value), _small(CONFIG), 5)
        for value in (0.0, 1.0)
    ]

    np.testing.assert_array_equal(
        runs[0].constituency_shares, runs[1].constituency_shares
    )
    assert (runs[0].list_shares != runs[1].list_shares).any()


# ── Runs ──────────────────────────────────────────────────────────────────────


def _small(config: UncertaintyConfig) -> UncertaintyConfig:
    """*config* for the small world's 12 seats."""
    return replace(config, majority_threshold=7)


def test_a_seed_fixes_the_result_whatever_the_chunk_size() -> None:
    inputs = _world()
    first = run_two_ballot_simulations(inputs, _small(CONFIG), 5)
    again = run_two_ballot_simulations(
        inputs, replace(_small(CONFIG), chunk_size=77), 5
    )
    other = run_two_ballot_simulations(inputs, _small(CONFIG), 6)

    assert first.summary == again.summary
    assert first.ballots == again.ballots
    assert first.region_ballots == again.region_ballots
    np.testing.assert_array_equal(first.seats, again.seats)
    np.testing.assert_array_equal(first.list_shares, again.list_shares)
    assert (first.list_shares != other.list_shares).any()


def test_each_ballots_ranges_are_those_of_the_simulations() -> None:
    inputs = _world()
    # Regions of different sizes, so that a plain average of them is not the national share.
    lists = inputs.list_ballot
    simulation = replace(lists.simulation, seat_turnout=np.array([300.0, 100.0]))
    inputs = replace(inputs, list_ballot=replace(lists, simulation=simulation))
    config = replace(_small(CONFIG), simulations=100, chunk_size=30)
    run = run_two_ballot_simulations(inputs, config, 5, keep_raw=True)
    assert run.draws is not None

    # Counted again from the winners of each simulation, and its replayed list shares.
    elections = [replay_election(run.draws, index) for index in range(100)]
    held = np.zeros((100, 2, 3), dtype=int)
    won = np.zeros((100, 2, 3), dtype=int)
    region_of = inputs.constituency.simulation.seat_region
    for sim in range(100):
        for seat, winner in enumerate(run.draws.constituency.winner[sim]):
            held[sim, region_of[seat], winner] += 1
        for r, number in np.argwhere(run.draws.list_winners[sim] >= 0):
            won[sim, r, run.draws.list_winners[sim, r, number]] += 1
    shares = np.array([e.list_ballot.projection.share[0] for e in elections])

    def expected(seats: Any) -> dict[int, tuple[int, int, int]]:
        # The 5th, 50th and 95th of the 100 results in order.
        ordered = np.sort(seats, axis=0)
        return {k + 1: tuple(ordered[[4, 49, 94], k].tolist()) for k in range(3)}

    for ballots, regions in (
        (run.ballots, slice(None)),
        (run.region_ballots[1], slice(0, 1)),
        (run.region_ballots[2], slice(1, 2)),
    ):
        assert ballots.constituency_seats == expected(held[:, regions].sum(axis=1))
        assert ballots.list_seats == expected(won[:, regions].sum(axis=1))
    for area, region in enumerate(run.region_ballots.values()):
        for k, band in enumerate(region.list_vote.values()):
            expected_band = np.quantile(shares[:, area, k], [0.05, 0.95])
            assert band == pytest.approx(expected_band)
    turnout = inputs.list_ballot.simulation.seat_turnout
    national = (shares * turnout[:, np.newaxis]).sum(axis=1) / turnout.sum()
    for k, band in enumerate(run.ballots.list_vote.values()):
        assert band == pytest.approx(np.quantile(national[:, k], [0.05, 0.95]))
    # The seats do vary, on both ballots.
    assert all(
        any(lo < hi for lo, _median, hi in seats.values())
        for seats in (run.ballots.constituency_seats, run.ballots.list_seats)
    )


def test_a_party_that_wins_no_list_seats_has_a_range_of_none() -> None:
    run = run_two_ballot_simulations(_landslide(65), NO_ERRORS, 1)

    for ballots in (run.ballots, run.region_ballots[1]):
        assert ballots.constituency_seats[1] == (65, 65, 65)
        assert ballots.list_seats == {1: (0, 0, 0), 2: (56, 56, 56), 3: (0, 0, 0)}


def test_a_party_left_out_of_a_regions_summary_keeps_its_list_ranges() -> None:
    inputs = replace(
        _world(variance=0.0), can_win_list_seats=np.array([True, True, False])
    )
    run = run_two_ballot_simulations(inputs, _small(NO_ERRORS), 5)

    # It has no constituency votes in region 1, and wins nothing there.
    assert 3 not in run.summary.regions[1]
    assert run.region_ballots[1].list_vote[3] == pytest.approx((20.0, 20.0))
    assert run.region_ballots[1].list_seats[3] == (0, 0, 0)


def test_only_constituencies_have_a_local_error() -> None:
    config = replace(_small(NO_ERRORS), sigma_seat=4.9)

    run = run_two_ballot_simulations(_world(variance=0.0), config, 5)

    np.testing.assert_array_equal(
        run.list_shares, np.broadcast_to(run.list_shares[0], run.list_shares.shape)
    )
    assert (run.constituency_shares.std(axis=0) > 0.5).all()


def test_a_negative_seed_is_an_error() -> None:
    with pytest.raises(UncertaintyError, match="seed must be non-negative"):
        run_two_ballot_simulations(_world(), _small(CONFIG), -1)


def test_an_average_without_a_variance_is_an_error() -> None:
    with pytest.raises(UncertaintyError, match=r"no sampling variance.*\[2\]"):
        build_ballot_inputs(
            config=CONFIG,
            votes={11: {1: 60.0, 2: 40.0}},
            region_by_seat_id={11: 1},
            party_universe=(1, 2),
            region_swings={},
            region_baseline_shares={1: {1: 60.0, 2: 40.0}},
            average_shares={1: 60.0, 2: 40.0},
            sampling_variances={1: 1.0},
            flat_party_ids=(),
        )


def test_a_party_under_the_smallest_polled_share_has_no_polling_error() -> None:
    smallest = CONFIG.min_polled_share
    average = {1: 60.0, 2: smallest, 3: smallest - 0.01}

    ballot = _world(list_average=average).list_ballot

    polled = [True, True, False]
    assert (ballot.simulation.region_polled == polled).all()
    assert (ballot.sampling_variance > 0).tolist() == polled
    scales = ballot_scales(ballot, CONFIG)
    assert (scales.sampling_sd > 0).tolist() == polled
    assert ((scales.errors.regional_systematic_sd > 0) == polled).all()
    assert ((scales.errors.national_region_weight > 0) == polled).all()


def _landslide(constituencies_won: int) -> TwoBallotInputs:
    """One region of 129 seats. Party 1 wins that many of 73, and no list seat."""
    votes = {
        seat: {1: 90.0, 2: 0.0, 3: 10.0}
        if seat <= constituencies_won
        else {1: 10.0, 2: 0.0, 3: 90.0}
        for seat in range(1, 74)
    }
    return TwoBallotInputs(
        constituency=_ballot(votes, dict.fromkeys(votes, 1), AVERAGE, 0.0, flat=False),
        list_ballot=_ballot({1: {2: 100.0}}, {1: 1}, AVERAGE, 0.0, flat=True),
        list_seats=np.array([56]),
        can_win_list_seats=np.array([True, True, True]),
        sampling_correlation=np.zeros(3),
    )


@pytest.mark.parametrize(("seats", "chance"), [(64, 0.0), (65, 1.0)])
def test_a_majority_is_65_of_all_129_seats(seats: int, chance: float) -> None:
    run = run_two_ballot_simulations(_landslide(seats), NO_ERRORS, 1)

    party = run.summary.national[1]
    assert party.seats == (seats, seats, seats)
    assert party.p_majority == chance
    assert run.summary.p_hung == 1 - chance
    # The region's own majority counts its list seats too.
    assert run.summary.regions[1][1].p_majority == chance


def test_a_threshold_under_half_the_seats_is_an_error() -> None:
    with pytest.raises(UncertaintyError, match="not a majority of 129 seats"):
        run_two_ballot_simulations(
            _landslide(65), replace(NO_ERRORS, majority_threshold=64), 1
        )


def test_a_list_seat_nobody_can_win_is_an_error() -> None:
    inputs = replace(_landslide(65), can_win_list_seats=np.array([True, False, True]))

    with pytest.raises(UncertaintyError, match="unfilled"):
        run_two_ballot_simulations(inputs, NO_ERRORS, 1)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"list_seats": np.array([4])}, "list_seats"),
        ({"can_win_list_seats": np.array([True])}, "can_win_list_seats"),
        ({"sampling_correlation": np.array([0.5, 0.5, 1.1])}, "sampling_correlation"),
        ({"list_ballot": _world().constituency}, "one row per region"),
        ({"list_ballot": _landslide(1).list_ballot}, "same parties and regions"),
    ],
)
def test_ballots_that_do_not_fit_together_are_an_error(
    change: dict[str, Any], message: str
) -> None:
    with pytest.raises(UncertaintyError, match=message):
        replace(_world(), **change)
