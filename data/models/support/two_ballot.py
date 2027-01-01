"""Monte Carlo simulation of an election with constituency and regional list seats.

Built on the one-ballot engine (``models.support.monte_carlo``), which draws the errors
and projects the shares of each ballot. This module links the two ballots and shares
out the list seats. Like the engine, it knows nothing about the database.

Each simulated election:

1. **Same national and regional draws.** Both ballots read the same standard normals,
   each scaled to the party's share of that ballot. Before centring (which makes the
   parties' errors sum to zero), a party with the same share on both gets the same error
   in points on both, and one with a larger list share a larger error there. Centring
   depends on every party's share, so afterwards the two can differ a little.
2. **One sampling error per ballot, shared by every region,** because the polls cover
   the whole country. (The one-ballot engine would draw it afresh in each region, and
   the draws would largely cancel out.) A party's two are correlated by
   :attr:`TwoBallotInputs.sampling_correlation`.
3. **Constituencies** are then projected as the engine does, with their own local error
   and swing type.
4. **The list ballot** is projected region by region, always flat, with no local error:
   the region is the unit.
5. **List seats** go by D'Hondt, counting the constituencies each party won in that
   same simulation (:func:`allocate_list_seats`).

With every error at zero this is the central projection: a uniform swing on both
ballots, then D'Hondt.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from numpy.typing import NDArray

from models.support.monte_carlo import (
    WESTMINSTER_KERNEL_VERSION,
    BoolArray,
    ErrorDraws,
    ErrorScales,
    ErrorStreams,
    FloatArray,
    IndexArray,
    SamplingMultinomial,
    SimulationDraws,
    SimulationInputs,
    SimulationSummary,
    SimulationTallies,
    build_simulation_inputs,
    centring_weights,
    config_hash,
    deterministic_projection,
    draw_errors,
    error_scales,
    interval_quantiles,
    project_seats_vectorised,
    regional_sampling_multinomial,
    sampling_errors,
    simulated_seat_range,
    summarise,
)
from models.support.simulation_replay import ReplaySnapshot
from models.support.uncertainty import UncertaintyConfig, UncertaintyError

# Bump the first part when the mathematics here changes, so that the poll tracker's bands
# never join runs made differently. The one-ballot engine's version is part of it.
TWO_BALLOT_KERNEL_VERSION: Final = f"pf-two-ballot-mc-v1+{WESTMINSTER_KERNEL_VERSION}"

# ErrorStreams.from_seed takes the first four streams derived from a seed.
_SAMPLING_STREAM = 4


# ── Inputs ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True, eq=False)
class BallotInputs:
    """One ballot: what the engine needs, and the sampling error of its average.

    Attributes:
        simulation: The engine's inputs. Its regional sampling variances are 0, since
            the sampling error belongs to the national average.
        sampling_variance: Sampling variance of the national average in points squared,
            shape (K,); 0 for a party that gets no polling error.
    """

    simulation: SimulationInputs
    sampling_variance: FloatArray

    def __post_init__(self) -> None:
        """Check the variances.

        Raises:
            UncertaintyError: They do not fit the parties, or one is negative.
        """
        variance = self.sampling_variance
        if variance.shape != (self.simulation.party_count,):
            raise UncertaintyError("need one sampling variance per party")
        if not (np.isfinite(variance).all() and (variance >= 0).all()):
            raise UncertaintyError("sampling_variance must be non-negative")
        if self.simulation.region_variance.any():
            raise UncertaintyError("regional sampling variances must be 0")


@dataclass(frozen=True, slots=True, eq=False)
class TwoBallotInputs:
    """Both ballots over the same K parties and R regions.

    Attributes:
        constituency: The constituency ballot.
        list_ballot: The list ballot. Its "seats" are the regions, in region order.
        list_seats: List seats in each region, shape (R,).
        can_win_list_seats: Which parties can win one, shape (K,).
        sampling_correlation: Correlation of the two ballots' sampling errors for each
            party, from 0 (independent) to 1 (shared), shape (K,).
    """

    constituency: BallotInputs
    list_ballot: BallotInputs
    list_seats: IndexArray
    can_win_list_seats: BoolArray
    sampling_correlation: FloatArray

    def __post_init__(self) -> None:
        """Check the two ballots fit together.

        Raises:
            UncertaintyError: They differ in parties or regions, the list ballot is not
                one row per region, or an array has the wrong shape or range.
        """
        first, second = self.constituency.simulation, self.list_ballot.simulation
        if first.party_ids != second.party_ids or first.region_ids != second.region_ids:
            raise UncertaintyError("the ballots need the same parties and regions")
        if second.seat_ids != second.region_ids:
            raise UncertaintyError("the list ballot needs one row per region, in order")
        k, r = first.party_count, first.region_count
        if self.list_seats.shape != (r,) or (self.list_seats < 0).any():
            raise UncertaintyError("list_seats needs a count for every region")
        if self.can_win_list_seats.shape != (k,):
            raise UncertaintyError("can_win_list_seats needs a value for every party")
        correlation = self.sampling_correlation
        if (
            correlation.shape != (k,)
            or not ((correlation >= 0) & (correlation <= 1)).all()
        ):
            raise UncertaintyError("sampling_correlation must be in [0, 1] per party")

    @property
    def region_sizes(self) -> IndexArray:
        """Constituencies and list seats in each region, shape (R,)."""
        simulation = self.constituency.simulation
        constituencies = np.bincount(
            simulation.seat_region, minlength=simulation.region_count
        )
        sizes: IndexArray = constituencies + self.list_seats
        return sizes


def build_ballot_inputs(
    *,
    config: UncertaintyConfig,
    votes: Mapping[int, Mapping[int, float]],
    region_by_seat_id: Mapping[int, int | None],
    party_universe: Iterable[int],
    region_swings: Mapping[int, Mapping[int, float]],
    region_baseline_shares: Mapping[int, Mapping[int, float]],
    average_shares: Mapping[int, float],
    sampling_variances: Mapping[int, float],
    flat_party_ids: Collection[int],
) -> BallotInputs:
    """Build one ballot's inputs from national polls and the model's dictionaries.

    A party whose average is at least ``config.min_polled_share`` gets the national and
    regional errors in every region, even where it had no votes, because it takes the
    national swing there too. (:func:`build_simulation_inputs` would give it none
    there, as suits a party that stands in one nation only.)

    Args:
        config: The settings.
        votes: Baseline votes by seat, then party.
        region_by_seat_id: Region id of each seat.
        party_universe: The parties, in the order that breaks an exact tie.
        region_swings: Swing in points by region, then party.
        region_baseline_shares: Baseline shares in percent by region, then party.
        average_shares: The national poll average in percent by party.
        sampling_variances: Its sampling variance in points squared, for the same
            parties.
        flat_party_ids: Parties whose swing is the same in every seat.

    Raises:
        UncertaintyError: A party has an average but no variance, or the baseline is
            unusable (:func:`build_simulation_inputs`).
    """
    party_ids = tuple(party_universe)
    if missing := average_shares.keys() - sampling_variances.keys():
        raise UncertaintyError(f"no sampling variance for parties {sorted(missing)}")
    base = build_simulation_inputs(
        config=config,
        seat_party_vote_totals=votes,
        region_by_seat_id=region_by_seat_id,
        party_universe=party_ids,
        region_swings=region_swings,
        region_baseline_shares=region_baseline_shares,
        region_average_shares={},
        region_variances={},
        national_average_shares=average_shares,
        national_variances=dict.fromkeys(average_shares, 0.0),
        additive_party_ids=flat_party_ids,
    )
    polled = base.national_polled & (base.national_average >= config.min_polled_share)
    everywhere = np.tile(polled, (base.region_count, 1))
    variance = np.array([sampling_variances.get(party, 0.0) for party in party_ids])
    return BallotInputs(
        simulation=replace(
            base,
            region_average=np.where(everywhere, base.national_average, 0.0),
            region_polled=everywhere,
            region_fallback=everywhere,
        ),
        sampling_variance=np.where(polled, variance, 0.0),
    )


# ── Errors ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True, eq=False)
class BallotScales:
    """The error sizes of one ballot.

    Attributes:
        errors: The engine's scales for the national, regional and seat errors.
        sampling: The fitted covariance of the national sampling error, as a single
            region.
    """

    errors: ErrorScales
    sampling: SamplingMultinomial

    @property
    def sampling_sd(self) -> FloatArray:
        """SD of each party's sampling error in points, shape (K,)."""
        t = self.sampling.shape[0]
        sd: FloatArray = np.sqrt(self.sampling.scale[0] * t * (1 - t))
        return sd


def ballot_scales(ballot: BallotInputs, config: UncertaintyConfig) -> BallotScales:
    """Work out one ballot's error sizes, scaled to its shares."""
    inputs = ballot.simulation
    projected = deterministic_projection(inputs, config).share[0]
    receives = (ballot.sampling_variance > 0)[np.newaxis]
    weights = centring_weights(inputs.national_average[np.newaxis], receives)
    return BallotScales(
        errors=error_scales(inputs, config, projected),
        sampling=regional_sampling_multinomial(
            ballot.sampling_variance[np.newaxis], receives, weights
        ),
    )


def list_ballot_config(config: UncertaintyConfig) -> UncertaintyConfig:
    """The settings of the list ballot, which has no local error."""
    return replace(config, sigma_seat=0.0)


def two_ballot_scales(
    inputs: TwoBallotInputs, config: UncertaintyConfig
) -> tuple[BallotScales, BallotScales]:
    """Work out the error sizes of the constituency and the list ballot."""
    return (
        ballot_scales(inputs.constituency, config),
        ballot_scales(inputs.list_ballot, list_ballot_config(config)),
    )


def _add_sampling(
    errors: ErrorDraws, normals: FloatArray, scales: BallotScales
) -> ErrorDraws:
    """Add the national sampling error drawn from *normals* (S, K) to every region."""
    national = sampling_errors(
        normals[:, np.newaxis], scales.sampling.shape, scales.sampling.scale
    )
    return replace(
        errors,
        regional=errors.regional + national,
        regional_sampling=errors.regional_sampling + national,
    )


@dataclass(frozen=True, slots=True, eq=False)
class TwoBallotStreams:
    """The random streams of a run; :meth:`next` advances them together."""

    constituency: ErrorStreams
    list_ballot: ErrorStreams
    sampling: np.random.Generator

    @classmethod
    def from_seed(cls, seed: int) -> TwoBallotStreams:
        # Two copies of the same streams, so the ballots share their national and
        # regional normals, which have the same shape on both. The seat stream does
        # not matter to the list ballot, whose seat error is 0.
        constituency = ErrorStreams.from_seed(seed)
        list_ballot = ErrorStreams.from_seed(seed)
        sampling = np.random.SeedSequence(seed, spawn_key=(_SAMPLING_STREAM,))
        return cls(constituency, list_ballot, np.random.default_rng(sampling))

    def next(
        self,
        scales: tuple[BallotScales, BallotScales],
        correlation: FloatArray,
        count: int,
    ) -> tuple[ErrorDraws, ErrorDraws]:
        """Draw both ballots' errors for the next *count* simulations."""
        first, second = scales
        normals = self.sampling.standard_normal((count, 2, len(correlation)))
        shared = normals[:, 0]
        list_normals = (
            correlation * shared + np.sqrt(1 - correlation**2) * normals[:, 1]
        )
        return (
            _add_sampling(
                draw_errors(self.constituency, first.errors, count), shared, first
            ),
            _add_sampling(
                draw_errors(self.list_ballot, second.errors, count),
                list_normals,
                second,
            ),
        )


# ── List seats ────────────────────────────────────────────────────────────────


def allocate_list_seats(
    votes: FloatArray,
    constituency_seats: NDArray[np.integer],
    list_seats: IndexArray,
    can_win: BoolArray,
) -> IndexArray:
    """Share out every region's list seats by D'Hondt, in every simulation.

    Each round divides a party's votes by one more than the seats it holds in the
    region, constituencies included; the largest result wins the next seat, and the
    first party in the party order wins a tie.

    Args:
        votes: List votes or shares, shape (S, R, K).
        constituency_seats: Constituencies won, shape (S, R, K).
        list_seats: Seats to share out in each region, shape (R,).
        can_win: Which parties can win one, shape (K,).

    Returns:
        The winning party's index for each seat in the order won, shape
        (S, R, max(list_seats)); -1 past a region's last seat, or if no party with
        votes can win one.
    """
    simulations, regions, _parties = votes.shape
    rounds = int(list_seats.max(initial=0))
    winners = np.full((simulations, regions, rounds), -1, dtype=np.intp)
    held = constituency_seats.astype(np.float64)
    candidates = can_win & (votes > 0)
    has_candidate = candidates.any(axis=-1)
    for number in range(rounds):
        quotient = np.where(candidates, votes / (held + 1), -np.inf)
        best = np.argmax(quotient, axis=-1)
        is_filled = has_candidate & (number < list_seats)
        winners[..., number] = np.where(is_filled, best, -1)
        sim, region = np.nonzero(is_filled)
        held[sim, region, best[sim, region]] += 1
    return winners


def count_list_seats(winners: IndexArray, parties: int) -> NDArray[np.int32]:
    """Count each party's seats in :func:`allocate_list_seats`' result, (S, R, K)."""
    simulations, regions, _rounds = winners.shape
    # A column for the -1 of an unfilled seat, dropped again below.
    width = parties + 1
    cells = np.arange(simulations * regions).reshape(simulations, regions, 1) * width
    counts = np.bincount(
        (cells + winners + 1).ravel(), minlength=simulations * regions * width
    )
    return counts.reshape(simulations, regions, width)[..., 1:].astype(np.int32)


@dataclass(frozen=True, slots=True)
class ListRound:
    """One round of D'Hondt in one region.

    Attributes:
        held: Seats each party holds before it, constituencies included.
        quotients: Each party's votes divided by one more than that.
        winner: The party that takes the seat.
    """

    held: dict[int, int]
    quotients: dict[int, float]
    winner: int


def list_rounds(
    votes: Mapping[int, float],
    constituency_seats: Mapping[int, int],
    winners: Iterable[int],
    *,
    cannot_win: Collection[int] = (),
) -> tuple[ListRound, ...]:
    """Show how a region's list seats were shared out, round by round.

    The winners are given, not worked out again, so what is shown is what was counted;
    each is checked against its round.

    Args:
        votes: List votes or shares by party.
        constituency_seats: Constituencies won in the region by party.
        winners: The party that took each seat, in the order won.
        cannot_win: Parties that can win none, which get no quotient.

    Raises:
        UncertaintyError: A winner does not have its round's largest quotient.
    """
    held = {party: constituency_seats.get(party, 0) for party in votes}
    rounds: list[ListRound] = []
    for winner in winners:
        quotients = {
            party: value / (held[party] + 1)
            for party, value in votes.items()
            if value > 0 and party not in cannot_win
        }
        if winner not in quotients or quotients[winner] < max(quotients.values()):
            raise UncertaintyError(
                f"party {winner} did not win list seat {len(rounds) + 1}"
            )
        rounds.append(ListRound(dict(held), quotients, winner))
        held[winner] += 1
    return tuple(rounds)


# ── Every simulation ──────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True, eq=False)
class TwoBallotDraws:
    """Every simulated election of a run.

    Each ballot is held as the one-ballot engine holds a whole election, so what reads
    those reads these too.

    Attributes:
        constituency: The constituency ballot; its ``seats`` are constituencies.
        list_ballot: The list ballot, with the regions as its "seats". Its ``seats``
            are the list seats won, but its ``winner`` only the party with the most list
            votes in the region and ``margin`` that party's lead.
        list_winners: Party index of each list seat's winner in the order won, shape
            (S, R, most list seats in a region), int16; -1 past a region's last seat.
        inputs: What was simulated, or None if the file is from another version of the
            simulation, which cannot be replayed.
    """

    constituency: SimulationDraws
    list_ballot: SimulationDraws
    list_winners: NDArray[np.int16]
    inputs: TwoBallotInputs | None

    @classmethod
    def empty(
        cls, inputs: TwoBallotInputs, config: UncertaintyConfig, seed: int
    ) -> TwoBallotDraws:
        """Preallocate the arrays of a run."""

        def ballot(
            simulation: SimulationInputs, settings: UncertaintyConfig
        ) -> SimulationDraws:
            central = deterministic_projection(simulation, settings)
            draws = SimulationDraws.empty(
                simulation,
                settings.simulations,
                seed=seed,
                config_hash=config_hash(settings),
                projected_winner=central.winner[0],
            )
            return replace(draws, replay=ReplaySnapshot(simulation, settings))

        regions, rounds = len(inputs.list_seats), int(inputs.list_seats.max(initial=0))
        return cls(
            constituency=ballot(inputs.constituency.simulation, config),
            list_ballot=ballot(
                inputs.list_ballot.simulation, list_ballot_config(config)
            ),
            list_winners=np.full(
                (config.simulations, regions, rounds), -1, dtype=np.int16
            ),
            inputs=inputs,
        )

    @property
    def seats(self) -> NDArray[np.int16]:
        """Seats of both kinds per simulation and party, shape (S, K)."""
        total: NDArray[np.int16] = self.constituency.seats + self.list_ballot.seats
        return total


# ── Running ───────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class BallotRanges:
    """What each party wins on each ballot, for the country or one region.

    Every party is here, however small: unlike the regions of a
    :class:`~models.support.monte_carlo.SimulationSummary`, none is left out. The two
    ballots' seat ranges do not add up to the range of the total, because a party short
    of constituencies in a simulation tends to win more list seats there.

    Attributes:
        constituency_seats: Party id -> constituencies, (lo, median, hi).
        list_seats: Party id -> list seats, (lo, median, hi).
        list_vote: Party id -> interval of its list share, (lo, hi).
    """

    constituency_seats: dict[int, tuple[int, int, int]]
    list_seats: dict[int, tuple[int, int, int]]
    list_vote: dict[int, tuple[float, float]]


def _ballot_ranges(
    party_ids: Sequence[int],
    config: UncertaintyConfig,
    *,
    constituency_seats: NDArray[np.int32],
    list_seats: NDArray[np.int32],
    list_shares: FloatArray,
) -> BallotRanges:
    """Work out one area's ranges from its simulated results, each of shape (S, K)."""

    def seat_ranges(seats: NDArray[np.int32]) -> dict[int, tuple[int, int, int]]:
        lows, medians, highs = simulated_seat_range(seats, config).tolist()
        return dict(zip(party_ids, zip(lows, medians, highs, strict=True), strict=True))

    lows, highs = np.quantile(list_shares, interval_quantiles(config), axis=0).tolist()
    return BallotRanges(
        constituency_seats=seat_ranges(constituency_seats),
        list_seats=seat_ranges(list_seats),
        list_vote=dict(zip(party_ids, zip(lows, highs, strict=True), strict=True)),
    )


@dataclass(frozen=True, slots=True, eq=False)
class TwoBallotRun:
    """The result of :func:`run_two_ballot_simulations`.

    Attributes:
        summary: Votes on the constituency ballot; seats, majorities and the largest
            party over constituency and list seats together, nationally and by region;
            and each party's chance in each constituency. Parties level on the most
            seats share a simulation's "largest" equally.
        ballots: The national ranges of each ballot.
        region_ballots: Region id -> the same for the region.
        scales: The error sizes of the constituency and the list ballot.
        seats: Seats of both kinds per simulation, region and party, shape (S, R, K).
        list_seats: The list seats among them, same shape.
        constituency_shares: National constituency share per simulation and party in
            percent, shape (S, K).
        list_shares: National list share, same shape.
        draws: Every simulation, or None unless asked for.
    """

    summary: SimulationSummary
    ballots: BallotRanges
    region_ballots: dict[int, BallotRanges]
    scales: tuple[BallotScales, BallotScales]
    seats: NDArray[np.int32]
    list_seats: NDArray[np.int32]
    constituency_shares: FloatArray
    list_shares: FloatArray
    draws: TwoBallotDraws | None = None


def run_two_ballot_simulations(
    inputs: TwoBallotInputs,
    config: UncertaintyConfig,
    seed: int,
    *,
    keep_raw: bool = False,
) -> TwoBallotRun:
    """Simulate ``config.simulations`` elections on both ballots.

    The result depends only on the inputs, the settings other than ``chunk_size``, and
    *seed*.

    Args:
        inputs: Both ballots.
        config: The settings; ``majority_threshold`` counts seats of both kinds.
        seed: Non-negative random seed, such as the run date's ordinal.
        keep_raw: Also return every simulation.

    Raises:
        UncertaintyError: *seed* is negative, ``majority_threshold`` is not more than
            half the seats, or a simulation leaves a seat unfilled.
    """
    first, second = inputs.constituency.simulation, inputs.list_ballot.simulation
    sizes = inputs.region_sizes
    if 2 * config.majority_threshold <= sizes.sum():
        raise UncertaintyError(
            f"majority_threshold {config.majority_threshold} is not a majority "
            f"of {sizes.sum()} seats"
        )
    streams = TwoBallotStreams.from_seed(seed)
    list_config = list_ballot_config(config)
    scales = two_ballot_scales(inputs, config)
    tallies = SimulationTallies.empty(first, config.simulations)
    list_seats = np.zeros_like(tallies.region_seats)
    list_shares = np.zeros_like(tallies.national_vote)
    region_list_shares = np.zeros_like(tallies.region_vote)
    draws = TwoBallotDraws.empty(inputs, config, seed) if keep_raw else None
    for start in range(0, config.simulations, config.chunk_size):
        count = min(config.chunk_size, config.simulations - start)
        chunk = slice(start, start + count)
        errors, list_errors = streams.next(scales, inputs.sampling_correlation, count)
        projection = project_seats_vectorised(first, errors, config)
        tallies.record(first, start, projection)
        list_projection = project_seats_vectorised(second, list_errors, list_config)
        shares = list_projection.share
        winners = allocate_list_seats(
            shares,
            tallies.region_seats[chunk],
            inputs.list_seats,
            inputs.can_win_list_seats,
        )
        list_seats[chunk] = count_list_seats(winners, first.party_count)
        region_list_shares[chunk] = shares
        list_shares[chunk] = np.average(shares, axis=1, weights=second.seat_turnout)
        if draws is not None:
            draws.constituency.record(
                start,
                errors,
                projection,
                seats=tallies.national_seats[chunk],
                vote=tallies.national_vote[chunk],
            )
            draws.list_ballot.record(
                start,
                list_errors,
                list_projection,
                seats=list_seats[chunk].sum(axis=1),
                vote=list_shares[chunk],
            )
            draws.list_winners[chunk] = winners
    # Before the list seats are added to the tallies, which until here hold only
    # constituencies.
    ballots = _ballot_ranges(
        first.party_ids,
        config,
        constituency_seats=tallies.national_seats,
        list_seats=list_seats.sum(axis=1, dtype=np.int32),
        list_shares=list_shares,
    )
    region_ballots = {
        region: _ballot_ranges(
            first.party_ids,
            config,
            constituency_seats=tallies.region_seats[:, r],
            list_seats=list_seats[:, r],
            list_shares=region_list_shares[:, r],
        )
        for r, region in enumerate(first.region_ids)
    }
    tallies.region_seats += list_seats
    tallies.national_seats += list_seats.sum(axis=1, dtype=np.int32)
    if (tallies.region_seats.sum(axis=2) != sizes).any():
        raise UncertaintyError("a simulation left a list seat unfilled")
    return TwoBallotRun(
        summary=summarise(first, tallies, config, seed=seed, region_sizes=sizes),
        ballots=ballots,
        region_ballots=region_ballots,
        scales=scales,
        seats=tallies.region_seats,
        list_seats=list_seats,
        constituency_shares=tallies.national_vote,
        list_shares=list_shares,
        draws=draws,
    )
