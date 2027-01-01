"""The raw simulation file of a two-ballot run, and replaying one election from it.

The file has a format of its own, so neither this reader nor the one-ballot engine's
(``models.support.monte_carlo.load_draws``) opens the other's.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from models.support.monte_carlo import (
    DrawsMeta,
    ErrorDraws,
    IndexArray,
    SeatProjection,
    SimulationDraws,
    SimulationFileError,
    deterministic_projection,
    draws_members,
    header_str,
    project_seats_vectorised,
    read_archive,
    read_draws,
    write_archive,
)
from models.support.simulation_replay import (
    ReplayedSimulation,
    input_fingerprint,
    verify_replay,
)
from models.support.two_ballot import (
    TWO_BALLOT_KERNEL_VERSION,
    BallotInputs,
    BallotScales,
    ListRound,
    TwoBallotDraws,
    TwoBallotInputs,
    TwoBallotStreams,
    allocate_list_seats,
    count_list_seats,
    list_ballot_config,
    list_rounds,
    two_ballot_scales,
)
from models.support.uncertainty import UncertaintyError

TWO_BALLOT_FORMAT: Final = "pf-two-ballot-simulations-v1"

_BALLOTS = ("constituency", "list_ballot")
_REPLAY_BATCH = 128


# ── The file ──────────────────────────────────────────────────────────────────


def _link_arrays(inputs: TwoBallotInputs) -> dict[str, NDArray[Any]]:
    """What a run needs besides each ballot's own engine inputs."""
    return {
        "constituency_sampling_variance": inputs.constituency.sampling_variance,
        "list_ballot_sampling_variance": inputs.list_ballot.sampling_variance,
        "list_seats": inputs.list_seats,
        "can_win_list_seats": inputs.can_win_list_seats,
        "sampling_correlation": inputs.sampling_correlation,
    }


def two_ballot_fingerprint(inputs: TwoBallotInputs) -> str:
    """Identify everything a run simulated, whatever the arrays' memory layout."""
    digest = hashlib.sha256()
    for ballot in (inputs.constituency, inputs.list_ballot):
        digest.update(input_fingerprint(ballot.simulation).encode())
    for name, array in _link_arrays(inputs).items():
        digest.update(f"{name}{array.shape}{array.dtype}".encode())
        digest.update(array.tobytes(order="C"))
    return digest.hexdigest()


def save_two_ballot_draws(
    path: Path, draws: TwoBallotDraws, meta: DrawsMeta, *, config_hash: str
) -> None:
    """Write a run's simulations, replacing *path* atomically.

    Args:
        path: The destination (its directory is created if missing).
        draws: The simulations, with their inputs.
        meta: The run they belong to.
        config_hash: The settings hash stored with that run.

    Raises:
        OSError: The file cannot be written; *path* is left as it was.
        SimulationFileError: The draws have no inputs, so could not be replayed.
    """
    if draws.inputs is None:
        raise SimulationFileError("simulations without their inputs cannot be saved")
    header: dict[str, object] = {
        "config_hash": config_hash,
        "kernel_version": TWO_BALLOT_KERNEL_VERSION,
        "input_hash": two_ballot_fingerprint(draws.inputs),
    }
    arrays: dict[str, NDArray[Any]] = {"list_winners": draws.list_winners}
    for name in _BALLOTS:
        header[name], members = draws_members(getattr(draws, name))
        arrays |= {f"{name}/{key}": value for key, value in members.items()}
    arrays |= {
        f"link/{key}": value for key, value in _link_arrays(draws.inputs).items()
    }
    write_archive(path, TWO_BALLOT_FORMAT, header, arrays, meta)


@dataclass(frozen=True, slots=True)
class TwoBallotFile:
    """A raw file's contents.

    Attributes:
        draws: The simulations.
        meta: The run they belong to.
        config_hash: The settings hash stored with that run.
        input_hash: :func:`two_ballot_fingerprint` of its inputs, stored there too.
    """

    draws: TwoBallotDraws
    meta: DrawsMeta
    config_hash: str
    input_hash: str


def load_two_ballot_draws(path: Path) -> TwoBallotFile:
    """Read a file written by :func:`save_two_ballot_draws`.

    A file from another version of the simulation is still read, without its inputs.

    Raises:
        SimulationFileError: The file is missing, is not such a file, or is malformed.
    """
    header, arrays, meta = read_archive(path, TWO_BALLOT_FORMAT)
    try:
        constituency, list_ballot = (
            _read_ballot(name, header, arrays) for name in _BALLOTS
        )
        input_hash = header_str(header, "input_hash")
        inputs = None
        if header_str(header, "kernel_version") == TWO_BALLOT_KERNEL_VERSION:
            inputs = _read_inputs(constituency, list_ballot, arrays, input_hash)
        winners = arrays.get("list_winners")
        _check_winners(winners, constituency, list_ballot)
        assert winners is not None  # Checked above.
        return TwoBallotFile(
            TwoBallotDraws(constituency, list_ballot, winners, inputs),
            meta,
            header_str(header, "config_hash"),
            input_hash,
        )
    except (UncertaintyError, KeyError) as err:
        raise SimulationFileError(f"{path}: {err}") from err


def _read_ballot(
    name: str, header: Mapping[str, object], arrays: Mapping[str, NDArray[Any]]
) -> SimulationDraws:
    fields = header.get(name)
    if not isinstance(fields, dict):
        raise SimulationFileError(f"header {name} must be an object")
    prefix = f"{name}/"
    return read_draws(
        fields,
        {
            key.removeprefix(prefix): value
            for key, value in arrays.items()
            if key.startswith(prefix)
        },
    )


def _check_winners(
    winners: NDArray[Any] | None,
    constituency: SimulationDraws,
    list_ballot: SimulationDraws,
) -> None:
    """Check the ballots cover the same run and the list winners add up."""
    if (
        constituency.party_ids != list_ballot.party_ids
        or constituency.region_ids != list_ballot.region_ids
        or constituency.count != list_ballot.count
        or constituency.seed != list_ballot.seed
    ):
        raise SimulationFileError("the two ballots are not of one run")
    parties, regions = len(constituency.party_ids), len(constituency.region_ids)
    if (
        winners is None
        or winners.dtype != np.int16
        or winners.ndim != 3
        or winners.shape[:2] != (constituency.count, regions)
        or (winners < -1).any()
        or (winners >= parties).any()
    ):
        raise SimulationFileError("list_winners is missing or malformed")
    counted = count_list_seats(winners.astype(np.intp), parties).sum(axis=1)
    if not np.array_equal(counted, list_ballot.seats):
        raise SimulationFileError("list_winners does not add up to the list seats")


def _read_inputs(
    constituency: SimulationDraws,
    list_ballot: SimulationDraws,
    arrays: Mapping[str, NDArray[Any]],
    input_hash: str,
) -> TwoBallotInputs | None:
    if constituency.replay is None or list_ballot.replay is None:
        return None
    if list_ballot.replay.config != list_ballot_config(constituency.replay.config):
        raise SimulationFileError("the two ballots have different settings")
    inputs = TwoBallotInputs(
        constituency=BallotInputs(
            constituency.replay.inputs, arrays["link/constituency_sampling_variance"]
        ),
        list_ballot=BallotInputs(
            list_ballot.replay.inputs, arrays["link/list_ballot_sampling_variance"]
        ),
        list_seats=arrays["link/list_seats"],
        can_win_list_seats=arrays["link/can_win_list_seats"],
        sampling_correlation=arrays["link/sampling_correlation"],
    )
    if two_ballot_fingerprint(inputs) != input_hash:
        raise SimulationFileError("replay inputs do not match their fingerprint")
    return inputs


# ── Replay ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True, eq=False)
class ReplayedElection:
    """One simulated election, worked out again from the seed.

    Attributes:
        inputs: What was simulated.
        constituency: The constituency ballot's errors, shares and scales. With the
            file's draws for that ballot it explains any constituency.
        list_ballot: The same for the list ballot, whose "seats" are the regions.
        scales: Each ballot's error sizes, with the sampling error.
        constituency_seats: Constituencies won by region and party, shape (R, K).
        list_winners: Party index of each list seat's winner in the order won, shape
            (R, most list seats in a region); -1 past a region's last seat.
    """

    inputs: TwoBallotInputs
    constituency: ReplayedSimulation
    list_ballot: ReplayedSimulation
    scales: tuple[BallotScales, BallotScales]
    constituency_seats: NDArray[np.int64]
    list_winners: IndexArray

    def list_rounds(self, region_id: int) -> tuple[ListRound, ...]:
        """How this election shared out one region's list seats.

        The quotients are of list shares, in percent.

        Raises:
            SimulationFileError: The region is not in this run.
        """
        simulation = self.inputs.list_ballot.simulation
        parties = simulation.party_ids
        if region_id not in simulation.region_ids:
            raise SimulationFileError("Region is not in this simulation run")
        r = simulation.region_ids.index(region_id)
        shares = self.list_ballot.projection.share[0, r].tolist()
        held = self.constituency_seats[r].tolist()
        can_win = self.inputs.can_win_list_seats
        return list_rounds(
            dict(zip(parties, shares, strict=True)),
            dict(zip(parties, held, strict=True)),
            [parties[k] for k in self.list_winners[r].tolist() if k >= 0],
            cannot_win=[p for k, p in enumerate(parties) if not can_win[k]],
        )


def replay_election(draws: TwoBallotDraws, index: int) -> ReplayedElection:
    """Replay one simulated election, checking it against what was saved.

    The streams are advanced through every earlier simulation, in small batches,
    because the generators have no fixed number of bits per normal to skip by.

    Raises:
        SimulationFileError: There is no such simulation, the file has no usable
            inputs, or the replay differs from the saved results.
    """
    inputs, snapshot = draws.inputs, draws.constituency.replay
    if inputs is None or snapshot is None:
        raise SimulationFileError(
            "Exact replay unavailable: this file has no supported input snapshot."
        )
    if not 0 <= index < draws.constituency.count:
        raise SimulationFileError("Simulation number is outside this run")
    config = snapshot.config
    list_config = list_ballot_config(config)
    first, second = inputs.constituency.simulation, inputs.list_ballot.simulation
    scales = two_ballot_scales(inputs, config)
    streams = TwoBallotStreams.from_seed(draws.constituency.seed)
    for start in range(0, index, _REPLAY_BATCH):
        streams.next(
            scales, inputs.sampling_correlation, min(_REPLAY_BATCH, index - start)
        )
    errors, list_errors = streams.next(scales, inputs.sampling_correlation, 1)
    projection = project_seats_vectorised(first, errors, config)
    list_projection = project_seats_vectorised(second, list_errors, list_config)

    regions, parties = first.region_count, first.party_count
    held = np.bincount(
        first.seat_region * parties + projection.winner[0],
        minlength=regions * parties,
    ).reshape(regions, parties)
    winners = allocate_list_seats(
        list_projection.share,
        held[np.newaxis],
        inputs.list_seats,
        inputs.can_win_list_seats,
    )
    if not np.array_equal(winners[0], draws.list_winners[index]):
        raise SimulationFileError(
            "Exact replay failed verification: the list seats differ from those saved."
        )

    def verified(
        saved: SimulationDraws,
        ballot: BallotInputs,
        ballot_errors: ErrorDraws,
        result: SeatProjection,
        ballot_scales: BallotScales,
        seats: NDArray[np.integer],
    ) -> ReplayedSimulation:
        assert saved.replay is not None  # Its inputs were built from it.
        verify_replay(
            saved,
            index,
            ballot.simulation,
            deterministic_projection(ballot.simulation, saved.replay.config),
            ballot_errors,
            result,
            seats,
        )
        return ReplayedSimulation(ballot_errors, result, ballot_scales.errors)

    return ReplayedElection(
        inputs=inputs,
        constituency=verified(
            draws.constituency,
            inputs.constituency,
            errors,
            projection,
            scales[0],
            held.sum(axis=0),
        ),
        list_ballot=verified(
            draws.list_ballot,
            inputs.list_ballot,
            list_errors,
            list_projection,
            scales[1],
            count_list_seats(winners, parties)[0].sum(axis=0),
        ),
        scales=scales,
        constituency_seats=held,
        list_winners=winners[0],
    )
