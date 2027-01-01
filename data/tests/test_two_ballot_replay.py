"""Tests for a two-ballot run's raw file, and replaying one election from it."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from console.shared.uncertainty.explorer_data import seat_decomposition
from models.support.monte_carlo import (
    DrawsMeta,
    SimulationFileError,
    load_draws,
    save_draws,
)
from models.support.two_ballot import (
    TwoBallotDraws,
    TwoBallotRun,
    run_two_ballot_simulations,
)
from models.support.two_ballot_replay import (
    TwoBallotFile,
    load_two_ballot_draws,
    replay_election,
    save_two_ballot_draws,
    two_ballot_fingerprint,
)
from tests.test_two_ballot import CONFIG, _small, _world

META = DrawsMeta(7, date(2026, 5, 30))
SEED = 5


def _run(*, keep_raw: bool = True, chunk_size: int = 100) -> TwoBallotRun:
    config = replace(_small(CONFIG), chunk_size=chunk_size)
    return run_two_ballot_simulations(_world(), config, SEED, keep_raw=keep_raw)


def _saved(run: TwoBallotRun, path: Path) -> TwoBallotFile:
    assert run.draws is not None
    save_two_ballot_draws(path, run.draws, META, config_hash="settings")
    return load_two_ballot_draws(path)


@pytest.fixture(scope="module")
def run() -> TwoBallotRun:
    return _run()


@pytest.fixture(scope="module")
def saved(run: TwoBallotRun, tmp_path_factory: pytest.TempPathFactory) -> TwoBallotFile:
    return _saved(run, tmp_path_factory.mktemp("raw") / "draws.npz")


def test_keeping_the_simulations_does_not_change_the_run(run: TwoBallotRun) -> None:
    without = _run(keep_raw=False)

    assert without.draws is None
    assert run.summary == without.summary
    np.testing.assert_array_equal(run.seats, without.seats)
    np.testing.assert_array_equal(run.list_shares, without.list_shares)


def test_the_file_holds_every_simulation(
    run: TwoBallotRun, saved: TwoBallotFile
) -> None:
    draws = saved.draws

    assert (saved.meta, saved.config_hash) == (META, "settings")
    assert saved.input_hash == two_ballot_fingerprint(_world())
    np.testing.assert_array_equal(draws.seats, run.seats.sum(axis=1))
    np.testing.assert_array_equal(draws.list_ballot.seats, run.list_seats.sum(axis=1))
    np.testing.assert_array_equal(
        draws.constituency.vote, run.constituency_shares.astype(np.float32)
    )
    np.testing.assert_array_equal(
        draws.list_ballot.vote, run.list_shares.astype(np.float32)
    )
    # Region 2 has three list seats, one fewer than region 1.
    assert (draws.list_winners[:, 0] >= 0).all()
    assert (draws.list_winners[:, 1, 3] == -1).all()


@pytest.mark.parametrize("index", [0, 99, 100, 299])
def test_a_replay_is_the_simulation_that_was_counted(
    run: TwoBallotRun, saved: TwoBallotFile, index: int
) -> None:
    election = replay_election(saved.draws, index)

    parties = election.inputs.constituency.simulation.party_ids
    for r, region in enumerate(election.inputs.constituency.simulation.region_ids):
        rounds = election.list_rounds(region)
        won = Counter(item.winner for item in rounds)
        assert [won[p] for p in parties] == run.list_seats[index, r].tolist()
        total = election.constituency_seats[r] + run.list_seats[index, r]
        assert total.tolist() == run.seats[index, r].tolist()
        # Each round counts the seats won before it, constituencies included.
        assert list(rounds[0].held.values()) == election.constituency_seats[r].tolist()
        shares = election.list_ballot.projection.share[0, r]
        last = rounds[-1]
        assert last.quotients == {
            p: share / (last.held[p] + 1)
            for p, share in zip(parties, shares.tolist(), strict=True)
        }


def test_a_replay_does_not_depend_on_the_runs_chunks(tmp_path: Path) -> None:
    small = _saved(_run(chunk_size=7), tmp_path / "draws.npz")

    assert replay_election(small.draws, 250).constituency_seats.sum() == 5


def test_a_replay_explains_constituencies_and_regions_as_westminsters_does(
    saved: TwoBallotFile,
) -> None:
    election = replay_election(saved.draws, 42)

    for draws, result, seat in (
        (saved.draws.constituency, election.constituency, 22),
        (saved.draws.list_ballot, election.list_ballot, 2),
    ):
        working = seat_decomposition(draws, result, seat)
        s = draws.seat_ids.index(seat)
        assert working["winner"] == str(draws.party_ids[draws.winner[42, s]])
        for row in working["rows"]:
            # A region has no local error; a constituency does.
            assert (row["seat"] == 0) == (draws is saved.draws.list_ballot)
            moved = row["region_swing"] + row["swing_type_term"] + row["seat"]
            assert row["x"] == pytest.approx(row["baseline"] + moved)


def test_neither_reader_opens_the_others_file(
    run: TwoBallotRun, tmp_path: Path
) -> None:
    assert run.draws is not None
    one_ballot, two_ballot = tmp_path / "one.npz", tmp_path / "two.npz"
    save_draws(one_ballot, run.draws.constituency, META)
    save_two_ballot_draws(two_ballot, run.draws, META, config_hash="settings")

    with pytest.raises(SimulationFileError, match="is not a pf-simulations"):
        load_draws(two_ballot)
    with pytest.raises(SimulationFileError, match="is not a pf-two-ballot"):
        load_two_ballot_draws(one_ballot)


def _with_other_winner(draws: TwoBallotDraws) -> TwoBallotDraws:
    winners = draws.list_winners.copy()
    winners[3, 0] = winners[3, 0][::-1]
    return replace(draws, list_winners=winners)


def test_a_replay_that_differs_from_the_file_is_refused(saved: TwoBallotFile) -> None:
    order = saved.draws.list_winners[3, 0].tolist()
    assert order != order[::-1]

    with pytest.raises(SimulationFileError, match="the list seats differ"):
        replay_election(_with_other_winner(saved.draws), 3)
    first = saved.draws.constituency
    changed = replace(first, vote=first.vote + 1)
    with pytest.raises(SimulationFileError, match="failed verification"):
        replay_election(replace(saved.draws, constituency=changed), 3)
    second = saved.draws.list_ballot
    changed = replace(second, vote=second.vote + 1)
    with pytest.raises(SimulationFileError, match="failed verification"):
        replay_election(replace(saved.draws, list_ballot=changed), 3)


@pytest.mark.parametrize("index", [-1, 300])
def test_there_is_no_simulation_outside_the_run(
    saved: TwoBallotFile, index: int
) -> None:
    with pytest.raises(SimulationFileError, match="outside this run"):
        replay_election(saved.draws, index)


@pytest.mark.parametrize(
    "version",
    [
        "models.support.two_ballot_replay.TWO_BALLOT_KERNEL_VERSION",
        "models.support.simulation_replay.REPLAY_VERSION",
    ],
)
def test_a_file_from_another_version_is_read_but_not_replayed(
    run: TwoBallotRun, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    path = tmp_path / "draws.npz"
    _saved(run, path)
    monkeypatch.setattr(version, "later")

    draws = load_two_ballot_draws(path).draws

    assert draws.inputs is None
    np.testing.assert_array_equal(draws.seats, run.seats.sum(axis=1))
    with pytest.raises(SimulationFileError, match="replay unavailable"):
        replay_election(draws, 0)


def test_inputs_that_differ_from_their_fingerprint_are_refused(
    run: TwoBallotRun, tmp_path: Path
) -> None:
    path = tmp_path / "draws.npz"
    _saved(run, path)
    with np.load(path) as archive:
        arrays = dict(archive)
    arrays["link/sampling_correlation"] = arrays["link/sampling_correlation"] + 0.125
    np.savez_compressed(path, **arrays)

    with pytest.raises(SimulationFileError, match="do not match their fingerprint"):
        load_two_ballot_draws(path)


def test_list_winners_that_do_not_add_up_are_refused(
    run: TwoBallotRun, tmp_path: Path
) -> None:
    assert run.draws is not None
    winners = run.draws.list_winners.copy()
    winners[0, 0, 0] = (winners[0, 0, 0] + 1) % 3

    with pytest.raises(SimulationFileError, match="does not add up"):
        _saved(
            replace(run, draws=replace(run.draws, list_winners=winners)),
            tmp_path / "draws.npz",
        )
