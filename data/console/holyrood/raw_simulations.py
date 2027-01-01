"""Opens a Holyrood run's raw simulations for the shared explorer pages."""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from console.shared.uncertainty.explorer_data import (
    RawRun,
    ReplayedRun,
    check_finite,
    check_run,
    file_identity,
    outcome_tail,
    votes_agree,
)
from console.shared.uncertainty.run_data import RunRecord, mapping
from models.support.monte_carlo import SimulationFileError
from models.support.two_ballot_replay import (
    ReplayedElection,
    TwoBallotFile,
    load_two_ballot_draws,
    replay_election,
)


@lru_cache(maxsize=2)
def _load(path: str, mtime: int, ctime: int, size: int) -> TwoBallotFile:
    return load_two_ballot_draws(Path(path))


@lru_cache(maxsize=4)
def _replay(
    path: str, mtime: int, ctime: int, size: int, index: int
) -> ReplayedElection:
    return replay_election(_load(path, mtime, ctime, size).draws, index)


def two_ballot_raw_run(path: Path, run: RunRecord) -> RawRun:
    """Read a run's file and check it is the stored run's, on both ballots.

    Raises:
        SimulationFileError: The file is missing or malformed, is of another run, or its
            figures are not the stored ones.
    """
    file = _load(*file_identity(path))
    draws, list_draws = file.draws, file.draws.list_ballot
    constituency = draws.constituency
    # Without its inputs nothing can be replayed, whatever each ballot kept.
    can_replay = draws.inputs is not None
    combined = replace(
        constituency,
        seats=draws.seats,
        replay=constituency.replay if can_replay else None,
    )
    # Every simulation fills the same seats, which check_run makes sure of.
    list_seats = int((draws.list_winners[:1] >= 0).sum())
    seat_count = len(constituency.seat_ids) + list_seats
    check_run(
        combined,
        file.meta,
        run,
        config_hash=file.config_hash,
        input_hash=file.input_hash if can_replay else None,
        seat_count=seat_count,
    )
    check_finite(list_draws)
    national = run.stored.national
    tail, saved = outcome_tail(national), mapping(national.get("list_vote"))
    if not all(
        votes_agree(list_draws.vote[:, k], saved.get(str(party)), tail)
        for k, party in enumerate(list_draws.party_ids)
    ):
        raise SimulationFileError(
            "Raw list votes do not match this stored run; the raw file may predate a rerun."
        )
    if not can_replay:
        list_draws = replace(list_draws, replay=None)

    def replay(index: int) -> ReplayedRun:
        election = _replay(*file_identity(path), index)
        return ReplayedRun(election.constituency, election)

    return RawRun(combined, seat_count, replay, list_draws)
