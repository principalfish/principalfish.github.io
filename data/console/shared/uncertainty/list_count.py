"""How a region's list seats were shared out, laid out for the pages."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from console.shared.uncertainty.run_data import RunRecord, mapping
from models.support.monte_carlo import SimulationFileError
from models.support.two_ballot import ListRound, list_rounds
from models.support.two_ballot_replay import ReplayedElection
from models.support.uncertainty import UncertaintyError


@dataclass(frozen=True, slots=True)
class CountRound:
    """One list seat.

    Attributes:
        held: Seats each party holds before it, constituencies included.
        quotients: Each party's votes divided by one more than that.
        winner: The party that takes the seat.
    """

    held: dict[str, int]
    quotients: dict[str, float]
    winner: str


@dataclass(frozen=True, slots=True)
class RegionCount:
    """One region's list seats, round by round.

    Attributes:
        region: The region's id.
        votes: What each party's quotients start from, most first.
        constituency_seats: Constituencies each party won in the region.
        rounds: The seats, in the order won.
        is_percent: Whether ``votes`` are shares in percent rather than votes.
    """

    region: str
    votes: dict[str, float]
    constituency_seats: dict[str, int]
    rounds: tuple[CountRound, ...]
    is_percent: bool

    @property
    def list_seats(self) -> dict[str, int]:
        """List seats won by party."""
        won: dict[str, int] = {}
        for item in self.rounds:
            won[item.winner] = won.get(item.winner, 0) + 1
        return won


def _count(
    region: str,
    votes: Mapping[str, float],
    held: Mapping[str, int],
    rounds: tuple[ListRound, ...],
    *,
    is_percent: bool,
) -> RegionCount:
    return RegionCount(
        region=region,
        votes=dict(sorted(votes.items(), key=lambda item: -item[1])),
        constituency_seats=dict(held),
        rounds=tuple(
            CountRound(
                held={str(party): seats for party, seats in item.held.items()},
                quotients={str(party): q for party, q in item.quotients.items()},
                winner=str(item.winner),
            )
            for item in rounds
        ),
        is_percent=is_percent,
    )


def simulated_count(election: ReplayedElection, region_id: int) -> RegionCount:
    """How one simulation shared out a region's list seats, from its list shares.

    Raises:
        SimulationFileError: The region is not in the run.
    """
    rounds = election.list_rounds(region_id)
    simulation = election.inputs.list_ballot.simulation
    r = simulation.region_ids.index(region_id)
    parties = [str(party) for party in simulation.party_ids]
    shares = election.list_ballot.projection.share[0, r].tolist()
    held = election.constituency_seats[r].tolist()
    return _count(
        str(region_id),
        dict(zip(parties, shares, strict=True)),
        dict(zip(parties, held, strict=True)),
        rounds,
        is_percent=True,
    )


def central_counts(run: RunRecord) -> dict[str, RegionCount]:
    """How the central forecast shared out each region's list seats, by region id.

    It comes from the votes stored for this before they were rounded, so it needs no raw
    file. Empty for a run stored without them; only the latest-dated run keeps them.

    Raises:
        SimulationFileError: A stored winner did not have its round's largest quotient.
    """
    counts: dict[str, RegionCount] = {}
    for region, block in (run.stored.regions or {}).items():
        stored: dict[str, Any] = mapping(mapping(block).get("list_count"))
        if not stored:
            continue
        votes, held = stored["votes"], stored["constituency_seats"]
        try:
            rounds = list_rounds(
                {int(party): value for party, value in votes.items()},
                {int(party): seats for party, seats in held.items()},
                stored["winners"],
                cannot_win=stored["cannot_win"],
            )
        except UncertaintyError as err:
            raise SimulationFileError(f"Stored list count: {err}") from err
        counts[region] = _count(region, votes, held, rounds, is_percent=False)
    return counts
