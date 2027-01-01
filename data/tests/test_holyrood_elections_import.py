"""Holyrood election imports against synthetic JSON and temporary SQLite data."""

from __future__ import annotations

import importlib
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import Protocol, cast

import pytest
from sqlalchemy import select

from core.db import Database
from core.schema import Election, ElectionType, Map, Party, Seat


class Spec(Protocol):
    year: int
    name: str
    constituency_file: str
    list_file: str
    election_date: str
    map_name: str
    source_note: str


class Stats(Protocol):
    seats_seen: int
    seats_matched: int
    seats_unmatched: int
    electorates_updated: int
    votes_inserted: int
    list_regions_seen: int
    list_seats_inserted: int


class Importer(Protocol):
    FILES_DIR: Path
    ELECTION_SPECS: tuple[Spec, ...]
    REMAPPED_ELECTION_SPECS: tuple[Spec, ...]
    MAP_NAME_CANDIDATES: tuple[str, ...]

    def normalize_name(self, value: str) -> str: ...
    def normalize_party_key(self, value: str) -> str: ...
    def humanize_party_name(self, value: str) -> str: ...
    def ensure_party(
        self,
        db: Database,
        cache: dict[str, Party],
        key: str,
    ) -> Party: ...
    def pick_winner_key(self, current: str, parties: dict[str, object]) -> str: ...
    def dhondt_allocate(
        self,
        votes: dict[str, int],
        constituency: dict[str, int],
        seats: int,
    ) -> dict[str, int]: ...
    def import_constituency_results(
        self,
        db: Database,
        spec: Spec,
        map_row: Map,
        cache: dict[str, Party],
        dry_run: bool,
        skip_existing: bool,
        refresh: bool = False,
    ) -> Stats: ...
    def import_list_results(
        self,
        db: Database,
        spec: Spec,
        map_row: Map,
        parent: int | None,
        cache: dict[str, Party],
        dry_run: bool,
        skip_existing: bool,
        refresh: bool = False,
    ) -> Stats: ...
    def main(self) -> None: ...


def _load() -> Importer:
    module = importlib.import_module(
        "importers.results.holyrood.import_holyrood_elections"
    )
    return cast(Importer, module)


importer = _load()
SPEC = importer.ELECTION_SPECS[2]


@pytest.fixture()
def files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(importer, "FILES_DIR", tmp_path)
    return tmp_path


def _write(files: Path, spec: Spec = SPEC, *, labour: int = 40) -> None:
    constituency: dict[str, object] = {
        "Alpha": {
            "seatInfo": {"current": "S.N.P.", "electorate": "1200"},
            "partyInfo": {
                "snp": {"total": 30, "name": "Alice"},
                "labour": {"total": labour, "name": "Bob"},
                "invalid": "not a candidate",
            },
        },
        "beta and gamma": {
            "partyInfo": {"labour": {"name": "Carol"}},
        },
        "Orkney": {"partyInfo": {}},
        **{f"Missing {i}": {} for i in range(11)},
    }
    (files / spec.constituency_file).write_text(json.dumps(constituency))
    (files / spec.list_file).write_text(
        json.dumps(
            {
                "central-scotland": {
                    "regionVotes": {"S.N.P.": 90, "Labour": labour},
                    "seats": {"S.N.P.": 1, "Labour": 2},
                },
                "Lothian": {
                    "regionVotes": {"snp": 90, "labour": 60},
                    "constituencySeatsWon": {"S.N.P.": 2},
                },
                "Empty": {},
                "Missing region": {"regionVotes": {"labour": 50}},
            }
        )
    )


def _world(db: Database, name: str = SPEC.map_name) -> tuple[Map, list[Seat]]:
    decoy = db.add_map(f"Unrelated map for {name}", parliament="westminster")
    decoy_region = db.add_region(decoy.id, "Central Scotland")
    db.add_seat(decoy.id, "Alpha", region_id=decoy_region.id, electorate=999)
    map_row = db.add_map(name, parliament="holyrood")
    region = db.add_region(map_row.id, "Central Scotland")
    db.add_region(map_row.id, "Lothian")
    db.add_region(map_row.id, "Empty")
    return map_row, [
        db.add_seat(map_row.id, name, region_id=region.id, electorate=700)
        for name in ("Alpha", "Beta & Gamma", "Orkney Islands")
    ]


@pytest.mark.parametrize(
    "value, expected",
    [
        (" King's & Queen's! 42 ", "kingsandqueens42"),
        ("S.N.P.", "snp"),
        ("", ""),
    ],
)
def test_normalization(value: str, expected: str) -> None:
    assert importer.normalize_name(value) == expected
    assert importer.normalize_party_key(value) == expected


@pytest.mark.parametrize(
    "key, expected",
    [
        ("Scottish-Greens", "Scottish Greens"),
        ("__new-local  party__", "New Local Party"),
        ("", ""),
    ],
)
def test_humanize(key: str, expected: str) -> None:
    assert importer.humanize_party_name(key) == expected


def test_party_creation_existing_and_normalized_cache(db: Database) -> None:
    existing = db.add_party("Scottish National Party")
    cache: dict[str, Party] = {}
    assert importer.ensure_party(db, cache, "S.N.P.").id == existing.id
    assert importer.ensure_party(db, cache, "snp").id == existing.id
    created = importer.ensure_party(db, cache, "new-local_party")
    assert created.name == "New Local Party"
    assert {key: party.id for key, party in cache.items()} == {
        "snp": existing.id,
        "newlocalparty": created.id,
    }
    assert len(db.get_all_parties()) == 2


@pytest.mark.parametrize(
    "current, parties, winner",
    [
        ("S.N.P.", {"snp": {"total": 1}, "labour": {"total": 99}}, "snp"),
        (
            "unknown",
            {"bad": "invalid", "missing": {}, "labour": {"total": 2}},
            "labour",
        ),
        ("", {"second": {"total": 5}, "first": {"total": 5}}, "second"),
    ],
)
def test_winner(current: str, parties: dict[str, object], winner: str) -> None:
    assert importer.pick_winner_key(current, parties) == winner


@pytest.mark.parametrize(
    "votes, constituency, seats, expected",
    [
        ({"a": 100, "b": 60, "c": 20}, {}, 5, {"a": 3, "b": 2}),
        ({"a": 100, "b": 60}, {"a": 3}, 3, {"a": 1, "b": 2}),
        ({"z": 10, "a": 10}, {}, 1, {"z": 1}),
        ({"a": 10, "z": 10}, {}, 1, {"a": 1}),
        ({"a": 10}, {}, 0, {}),
        ({}, {}, 0, {}),
    ],
)
def test_dhondt(
    votes: dict[str, int],
    constituency: dict[str, int],
    seats: int,
    expected: dict[str, int],
) -> None:
    assert importer.dhondt_allocate(votes, constituency, seats) == expected


def test_constituencies_persist_matching_votes_and_electorates(
    db: Database,
    files: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    map_row, seats = _world(db)
    _write(files)
    stats = importer.import_constituency_results(db, SPEC, map_row, {}, False, False)
    assert (stats.seats_seen, stats.seats_matched, stats.seats_unmatched) == (14, 3, 11)
    assert (stats.electorates_updated, stats.votes_inserted) == (1, 3)
    election = db.get_election_by_name(SPEC.name)
    assert election is not None
    assert (election.map_id, election.type, election.election_date) == (
        map_row.id,
        ElectionType.holyrood_general,
        date(2021, 5, 6),
    )
    parties = {party.id: party.name for party in db.get_all_parties()}
    votes = db.get_votes_for_election(election.id)
    assert {
        (v.seat_id, parties[v.party_id], v.vote_total, v.candidate_name, v.elected)
        for v in votes
        if v.party_id is not None
    } == {
        (seats[0].id, "Scottish National Party", 30.0, "Alice", True),
        (seats[0].id, "Labour", 40.0, "Bob", False),
        (seats[1].id, "Labour", None, "Carol", True),
    }
    for seat, expected in zip(seats, [1200, 700, 700], strict=True):
        current = db.get_seat(seat.id)
        assert current is not None and current.electorate == expected
    decoy = db.get_seats_for_map(map_row.id - 1)
    assert decoy[0].electorate == 999
    output = capsys.readouterr().out
    assert "11 unmatched seats" in output and "... and 1 more" in output


@pytest.mark.parametrize("kind", ["constituency", "list"])
def test_existing_skip_refresh_and_empty_reuse(
    db: Database,
    files: Path,
    kind: str,
) -> None:
    map_row, seats = _world(db)
    _write(files)
    parent = db.add_election(map_row.id, 2020, "Parent", ElectionType.holyrood_general)
    name = SPEC.name if kind == "constituency" else f"{SPEC.name} (List)"
    election = db.add_election(
        map_row.id,
        SPEC.year,
        name,
        (
            ElectionType.holyrood_general
            if kind == "constituency"
            else ElectionType.holyrood_list
        ),
        parent_election_id=parent.id,
    )
    unrelated = db.add_election(
        map_row.id,
        2016,
        "Unrelated",
        ElectionType.holyrood_general,
    )
    unrelated_vote = db.add_vote(
        unrelated.id,
        seats[0].id,
        vote_total=123,
        elected=True,
    )

    def run(*, skip: bool = False, refresh: bool = False) -> Stats:
        if kind == "constituency":
            return importer.import_constituency_results(
                db,
                SPEC,
                map_row,
                {},
                False,
                skip,
                refresh,
            )
        return importer.import_list_results(
            db,
            SPEC,
            map_row,
            parent.id,
            {},
            False,
            skip,
            refresh,
        )

    run()
    before = [(v.id, v.vote_total) for v in db.get_votes_for_election(election.id)]
    seat_ids = {seat.seat_name: seat.id for seat in db.get_seats_for_map(map_row.id)}
    with pytest.raises(RuntimeError, match="already has"):
        run()
    skipped = run(skip=True)
    assert skipped.votes_inserted == skipped.list_seats_inserted == 0
    assert [
        (v.id, v.vote_total) for v in db.get_votes_for_election(election.id)
    ] == before
    _write(files, labour=75)
    run(skip=True, refresh=True)
    refreshed = db.get_election_by_name(name)
    assert refreshed is not None and refreshed.id == election.id
    assert refreshed.parent_election_id == parent.id
    assert {
        seat.seat_name: seat.id for seat in db.get_seats_for_map(map_row.id)
    } == seat_ids
    assert any(v.vote_total == 75 for v in db.get_votes_for_election(election.id))
    assert len(db.get_votes_for_election(election.id)) == len(before)
    assert [
        (v.id, v.vote_total, v.elected) for v in db.get_votes_for_election(unrelated.id)
    ] == [
        (unrelated_vote.id, 123.0, True),
    ]


def test_lists_persist_allocations_all_party_totals_and_parent(
    db: Database,
    files: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    map_row, _ = _world(db)
    _write(files)
    parent = db.add_election(map_row.id, 2021, "Parent", ElectionType.holyrood_general)
    stats = importer.import_list_results(db, SPEC, map_row, parent.id, {}, False, False)
    assert (stats.list_regions_seen, stats.list_seats_inserted) == (4, 10)
    election = db.get_election_by_name(f"{SPEC.name} (List)")
    assert election is not None
    assert (
        election.map_id,
        election.parent_election_id,
        election.type,
        election.election_date,
    ) == (
        map_row.id,
        parent.id,
        ElectionType.holyrood_list,
        date(2021, 5, 6),
    )
    snp = db.get_party_by_name("Scottish National Party")
    labour = db.get_party_by_name("Labour")
    assert snp is not None and labour is not None
    regions = {r.id: r.name for r in db.get_regions_for_map(map_row.id)}
    list_seats = [
        s for s in db.get_seats_for_map(map_row.id) if " List " in s.seat_name
    ]
    assert len(db.get_votes_for_election(election.id)) == 20
    for seat in list_seats:
        votes = db.get_votes_for_seat_election(election.id, seat.id)
        central = seat.seat_name.startswith("central-scotland")
        assert seat.map_id == map_row.id
        assert seat.region_id is not None
        assert regions[seat.region_id] == ("Central Scotland" if central else "Lothian")
        assert {(v.party_id, v.vote_total, v.candidate_name) for v in votes} == {
            (snp.id, 90.0, None),
            (labour.id, 40.0 if central else 60.0, None),
        }
        elected = [v.party_id for v in votes if v.elected]
        slot = int(seat.seat_name.rsplit(" ", 1)[1])
        # Lothian round winners are Labour, SNP, Labour, SNP, Labour, SNP, SNP.
        # The final 15/15 quotient tie goes to SNP, the first source key.
        snp_wins = slot == 1 if central else slot <= 4
        assert elected == [snp.id if snp_wins else labour.id]
    assert "Missing region' not found" in capsys.readouterr().out


def test_constituency_dry_run_writes_no_rows(
    db: Database,
    files: Path,
) -> None:
    map_row, seats = _world(db)
    _write(files)
    existing = db.add_party("Labour")
    stats = importer.import_constituency_results(db, SPEC, map_row, {}, True, False)
    assert (
        stats.seats_matched,
        stats.votes_inserted,
        stats.electorates_updated,
    ) == (3, 0, 0)
    assert db.get_elections_for_map(map_row.id) == []
    assert [p.id for p in db.get_all_parties()] == [existing.id]
    for seat in seats:
        current = db.get_seat(seat.id)
        assert current is not None and current.electorate == 700


def test_list_dry_run_writes_no_rows(db: Database, files: Path) -> None:
    map_row, seats = _world(db)
    _write(files)
    stats = importer.import_list_results(db, SPEC, map_row, None, {}, True, False)
    assert (stats.list_regions_seen, stats.list_seats_inserted) == (4, 0)
    assert db.get_all_parties() == []
    assert db.get_elections_for_map(map_row.id) == []
    assert [s.id for s in db.get_seats_for_map(map_row.id)] == [s.id for s in seats]


@pytest.mark.parametrize(
    "spec",
    [importer.ELECTION_SPECS[0], importer.ELECTION_SPECS[3]],
)
def test_missing_constituency_file_hints(db: Database, files: Path, spec: Spec) -> None:
    map_row, _ = _world(db)
    with pytest.raises(FileNotFoundError, match="check it out"):
        importer.import_constituency_results(db, spec, map_row, {}, False, False)


def test_missing_list_file_returns_empty_stats(
    db: Database,
    files: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    map_row, _ = _world(db)
    stats = importer.import_list_results(db, SPEC, map_row, None, {}, False, False)
    assert stats.list_regions_seen == stats.list_seats_inserted == 0
    assert db.get_elections_for_map(map_row.id) == []
    assert "skipping list seat import" in capsys.readouterr().out


@pytest.mark.parametrize(
    "include_remapped, dry_run, legacy",
    [
        (False, False, False),
        (True, False, False),
        (True, True, False),
        (False, False, True),
    ],
)
def test_main_filters_year_links_lists_and_resolves_legacy_map(
    db: Database,
    files: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    include_remapped: bool,
    dry_run: bool,
    legacy: bool,
) -> None:
    name = "Legacy Holyrood" if legacy else SPEC.map_name
    map_row, _ = _world(db, name)
    if legacy:
        monkeypatch.setattr(importer, "MAP_NAME_CANDIDATES", ("Absent candidate", name))
    remapped = importer.REMAPPED_ELECTION_SPECS[0]
    second, _ = _world(db, remapped.map_name)
    _write(files)
    _write(files, remapped)
    monkeypatch.setenv("DATABASE_PATH", str(db.engine.url.database))
    args = ["holyrood", "--only-year", "2021"]
    if include_remapped:
        args.append("--include-remapped")
    if dry_run:
        args.append("--dry-run")
    monkeypatch.setattr(sys, "argv", args)
    importer.main()
    expected_specs = [SPEC, remapped] if include_remapped else [SPEC]
    expected_maps = [map_row, second] if include_remapped else [map_row]
    if dry_run:
        assert db.get_elections_for_map(map_row.id) == []
        assert db.get_elections_for_map(second.id) == []
        assert "Dry-run mode" in capsys.readouterr().out
    else:
        for spec, target in zip(expected_specs, expected_maps, strict=True):
            constituency = db.get_election_by_name(spec.name)
            listed = db.get_election_by_name(f"{spec.name} (List)")
            assert constituency is not None and listed is not None
            assert constituency.map_id == listed.map_id == target.id
            assert listed.parent_election_id == constituency.id
            assert len(db.get_votes_for_election(constituency.id)) == 3
            assert len(db.get_votes_for_election(listed.id)) == 20
        for spec in importer.ELECTION_SPECS:
            if spec.year != 2021:
                assert db.get_election_by_name(spec.name) is None
        if not include_remapped:
            assert db.get_election_by_name(remapped.name) is None


@pytest.mark.parametrize("missing_map", [False, True])
def test_main_rejects_empty_selection_or_missing_map(
    db: Database,
    files: Path,
    monkeypatch: pytest.MonkeyPatch,
    missing_map: bool,
) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(db.engine.url.database))
    monkeypatch.setattr(sys, "argv", ["holyrood"])
    if not missing_map:
        monkeypatch.setattr(importer, "ELECTION_SPECS", ())
    message = "not found" if missing_map else "No elections selected"
    with pytest.raises(ValueError, match=message):
        importer.main()


@pytest.mark.parametrize("repeat_flag", ["--skip-existing", "--refresh"])
def test_main_shared_map_multiple_years_and_repeat_flags(
    db: Database,
    files: Path,
    monkeypatch: pytest.MonkeyPatch,
    repeat_flag: str,
) -> None:
    map_row, _ = _world(db)
    previous = importer.ELECTION_SPECS[1]
    monkeypatch.setattr(importer, "ELECTION_SPECS", (previous, SPEC))
    for spec in (previous, SPEC):
        _write(files, spec)
    monkeypatch.setenv("DATABASE_PATH", str(db.engine.url.database))
    monkeypatch.setattr(sys, "argv", ["holyrood"])
    importer.main()
    elections = {e.name: e.id for e in db.get_elections_for_map(map_row.id)}
    assert len(elections) == 4
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "holyrood",
            "--only-year",
            "2016",
            "--only-year",
            "2021",
            repeat_flag,
        ],
    )
    importer.main()
    assert {e.name: e.id for e in db.get_elections_for_map(map_row.id)} == elections
    for name, election_id in elections.items():
        assert len(db.get_votes_for_election(election_id)) == (
            20 if name.endswith("(List)") else 3
        )


@pytest.mark.parametrize("unknown_count", [0, 1])
def test_short_or_absent_unmatched_seat_warning(
    db: Database,
    files: Path,
    capsys: pytest.CaptureFixture[str],
    unknown_count: int,
) -> None:
    map_row, _ = _world(db)
    source: dict[str, object] = {
        "Alpha": {},
        **{f"Unknown {i}": {} for i in range(unknown_count)},
    }
    (files / SPEC.constituency_file).write_text(json.dumps(source))
    stats = importer.import_constituency_results(db, SPEC, map_row, {}, False, False)
    assert stats.seats_unmatched == unknown_count
    output = capsys.readouterr().out
    assert ("unmatched seats" in output) == bool(unknown_count)
    assert "... and" not in output


def test_main_missing_new_boundary_map_has_no_legacy_fallback(
    db: Database,
    files: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _world(db)
    monkeypatch.setenv("DATABASE_PATH", str(db.engine.url.database))
    monkeypatch.setattr(sys, "argv", ["holyrood", "--only-year", "2026"])
    with pytest.raises(
        ValueError,
        match="Scottish Parliament Constituencies 2026.*not found",
    ):
        importer.main()


# ── The recast result by itself, and the preview ──────────────────────────────


def _dump(db: Database) -> list[str]:
    """Every table and row in the database file."""
    with sqlite3.connect(db.config.database_path) as connection:
        return list(connection.iterdump())


@pytest.fixture()
def both_2021_results(
    db: Database, files: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Spec, dict[str, int]]:
    """The 2021 result on both maps, imported: the recast's spec, and election ids."""
    recast = importer.REMAPPED_ELECTION_SPECS[0]
    maps = [_world(db, spec.map_name)[0] for spec in (SPEC, recast)]
    _write(files)
    _write(files, recast)
    monkeypatch.setenv("DATABASE_PATH", db.config.database_path)
    _run(monkeypatch, "--only-year", "2021", "--include-remapped")
    return recast, {
        election.name: election.id
        for map_row in maps
        for election in db.get_elections_for_map(map_row.id)
    }


def _run(monkeypatch: pytest.MonkeyPatch, *options: str) -> None:
    monkeypatch.setattr(sys, "argv", ["holyrood", *options])
    importer.main()


def _votes(db: Database, election_id: int) -> list[tuple[object, ...]]:
    return [
        (v.id, v.seat_id, v.party_id, v.vote_total, v.elected)
        for v in db.get_votes_for_election(election_id)
    ]


def test_only_remapped_replaces_that_result_alone(
    db: Database,
    files: Path,
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recast, ids = both_2021_results
    old = [ids[SPEC.name], ids[f"{SPEC.name} (List)"]]
    new = [ids[recast.name], ids[f"{recast.name} (List)"]]
    before = {election_id: _votes(db, election_id) for election_id in ids.values()}
    for spec in (SPEC, recast):
        _write(files, spec, labour=75)

    _run(monkeypatch, "--only-remapped", "--refresh")

    for election_id in old:
        assert _votes(db, election_id) == before[election_id]
    for election_id in new:
        votes = _votes(db, election_id)
        assert len(votes) == len(before[election_id])
        assert 75.0 in {vote[3] for vote in votes}
    for name, election_id in ids.items():
        election = db.get_election_by_name(name)
        assert election is not None and election.id == election_id


def test_a_preview_shows_the_changes_and_writes_nothing(
    db: Database,
    files: Path,
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recast, ids = both_2021_results
    _write(files, recast, labour=75)
    data = json.loads((files / recast.constituency_file).read_text())
    data["Alpha"]["seatInfo"] = {"current": "labour", "electorate": 1300}
    data["Alpha"]["partyInfo"]["new-local"] = {"total": 1}
    (files / recast.constituency_file).write_text(json.dumps(data))
    before = _dump(db)
    capsys.readouterr()

    _run(monkeypatch, "--only-remapped", "--refresh", "--dry-run")

    assert _dump(db) == before
    output = capsys.readouterr().out
    assert f"=== {SPEC.name} (2021) ===" not in output
    assert "Would create party: New Local" in output
    assert "Would change the electorate of 1 seats" in output
    assert "In the files: 4 votes; seats Labour 2" in output
    # Both of Alpha's rows differ, by the winner; the new party adds a third.
    assert (
        f"Stored as election {ids[recast.name]}: 3 votes; "
        "seats Scottish National Party 1, Labour 1"
    ) in output
    assert (
        "Votes stored but not in the files: 2; in the files but not stored: 3. "
        "Seats with a new winner: 1"
    ) in output
    assert f"Stored as election {ids[f'{recast.name} (List)']}: 20 votes" in output
    # Labour's votes on each of the three Central Scotland list seats.
    assert (
        "Votes stored but not in the files: 3; in the files but not stored: 3. "
        "Seats with a new winner: 0"
    ) in output
    assert output.count("Would replace the stored votes") == 2


@pytest.mark.parametrize(
    ("options", "message"),
    [((), "it needs --refresh"), (("--skip-existing",), "Would skip it")],
)
def test_a_preview_says_what_happens_to_a_result_with_votes(
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
    message: str,
) -> None:
    capsys.readouterr()

    _run(monkeypatch, "--only-remapped", "--dry-run", *options)

    assert capsys.readouterr().out.count(message) == 2


def test_a_preview_of_a_result_with_no_votes_or_no_election(
    db: Database,
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recast, ids = both_2021_results
    db.clear_votes_for_election(ids[recast.name])
    with db.session() as session:
        election = session.get(Election, ids[f"{recast.name} (List)"])
        assert election is not None
        session.delete(election)
        for seat in db.get_seats_for_map(election.map_id):
            if " List " in seat.seat_name:
                session.delete(session.get_one(Seat, seat.id))
    capsys.readouterr()

    _run(monkeypatch, "--only-remapped", "--dry-run")

    output = capsys.readouterr().out
    assert "Would add the votes, keeping the election's id" in output
    assert f"Would create election: {recast.name} (List)" in output
    assert "Would create 10 seats" in output


# ── The results' credits ────────────────────────────────────────────────


def _notes(db: Database, ids: dict[str, int]) -> dict[str, str | None]:
    with db.session() as session:
        return {
            name: session.get_one(Election, election_id).source_note
            for name, election_id in ids.items()
        }


def _set_note(db: Database, election_id: int, note: str | None) -> None:
    with db.session() as session:
        session.get_one(Election, election_id).source_note = note


def test_every_spec_has_its_source_note() -> None:
    wikipedia = "Sources: Wikipedia, ONS (edited)."
    specs = (*importer.ELECTION_SPECS, *importer.REMAPPED_ELECTION_SPECS)
    assert {spec.name: spec.source_note for spec in specs} == {
        "2011 Scottish Parliament Election": wikipedia,
        "2016 Scottish Parliament Election": wikipedia,
        "2021 Scottish Parliament Election": wikipedia,
        "2026 Scottish Parliament Election": (
            "Sources: Scottish Parliament, returning officers, "
            "Boundaries Scotland (edited)."
        ),
        "2021 Scottish Parliament Election (2026 Boundaries)": (
            "2021 votes on the 2026 boundaries: estimate by Chris Hanretty. "
            "Map: Boundaries Scotland (edited)."
        ),
    }


def test_new_constituency_elections_get_their_notes_and_list_elections_none(
    db: Database, both_2021_results: tuple[Spec, dict[str, int]]
) -> None:
    recast, ids = both_2021_results
    assert len(ids) == 4
    assert _notes(db, ids) == {
        **dict.fromkeys(ids),
        SPEC.name: SPEC.source_note,
        recast.name: recast.source_note,
    }


def test_refresh_stores_the_note_and_leaves_other_notes_alone(
    db: Database,
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recast, ids = both_2021_results
    _set_note(db, ids[recast.name], None)
    _set_note(db, ids[SPEC.name], "kept")
    options = ("--only-remapped", "--refresh")
    before = _dump(db)
    capsys.readouterr()

    _run(monkeypatch, *options, "--dry-run")
    assert _dump(db) == before
    preview = capsys.readouterr().out
    assert preview.count(f"Would set the source note: {recast.source_note}") == 1
    assert "Source note: no change" not in preview

    _run(monkeypatch, *options)
    expected = {
        **dict.fromkeys(ids),
        SPEC.name: "kept",
        recast.name: recast.source_note,
    }
    assert _notes(db, ids) == expected
    assert "Set the source note" in capsys.readouterr().out

    _run(monkeypatch, *options, "--dry-run")
    preview = capsys.readouterr().out
    assert preview.count("Source note: no change") == 1
    assert "Would set the source note" not in preview

    _run(monkeypatch, *options)
    assert _notes(db, ids) == expected
    assert "Set the source note" not in capsys.readouterr().out


def test_without_refresh_a_stored_result_keeps_its_note(
    db: Database,
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recast, ids = both_2021_results
    _set_note(db, ids[recast.name], "old")

    _run(monkeypatch, "--only-remapped", "--skip-existing", "--dry-run")
    assert "only --refresh would change it" in capsys.readouterr().out

    _run(monkeypatch, "--only-remapped", "--skip-existing")
    assert _notes(db, ids)[recast.name] == "old"


@pytest.mark.parametrize("old", [None, "old"])
def test_a_result_stored_with_no_votes_gets_the_note_without_refresh(
    db: Database,
    both_2021_results: tuple[Spec, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    old: str | None,
) -> None:
    recast, ids = both_2021_results
    for name in (recast.name, f"{recast.name} (List)"):
        db.clear_votes_for_election(ids[name])
    _set_note(db, ids[recast.name], old)
    before = _dump(db)
    capsys.readouterr()

    _run(monkeypatch, "--only-remapped", "--dry-run")
    assert _dump(db) == before
    preview = capsys.readouterr().out
    assert preview.count(f"Would set the source note: {recast.source_note}") == 1

    _run(monkeypatch, "--only-remapped")
    assert _notes(db, ids)[recast.name] == recast.source_note
    assert len(_votes(db, ids[recast.name])) == 3


@pytest.mark.parametrize("option", ["--dry-run", "--notes-only"])
def test_a_run_that_imports_nothing_does_not_create_a_missing_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, option: str
) -> None:
    missing = tmp_path / "missing.db"
    monkeypatch.setenv("DATABASE_PATH", str(missing))

    with pytest.raises(SystemExit, match="No database at"):
        _run(monkeypatch, "--only-remapped", option)

    assert not missing.exists()


# ── Writing the credits alone ─────────────────────────────────────────────────

ALL_SPECS = (*importer.ELECTION_SPECS, *importer.REMAPPED_ELECTION_SPECS)


@pytest.fixture()
def noteless_db(db: Database, monkeypatch: pytest.MonkeyPatch) -> Database:
    """Every Holyrood election with a vote and a list election, but no notes."""
    monkeypatch.setenv("DATABASE_PATH", db.config.database_path)
    party = db.add_party("Labour")
    maps = {name: _world(db, name) for name in {spec.map_name for spec in ALL_SPECS}}
    for spec in ALL_SPECS:
        map_row, seats = maps[spec.map_name]
        election = db.add_election(
            map_row.id, spec.year, spec.name, ElectionType.holyrood_general
        )
        db.add_vote(election.id, seats[0].id, party_id=party.id, vote_total=5)
        db.add_election(
            map_row.id,
            spec.year,
            f"{spec.name} (List)",
            ElectionType.holyrood_list,
            parent_election_id=election.id,
        )
    # A table --notes-only doesn't need: it must not create it either.
    with sqlite3.connect(db.config.database_path) as connection:
        connection.execute("DROP TABLE poll_rows")
    return db


def _stored_notes(db: Database) -> dict[str, str]:
    """The notes of the elections that have one."""
    with db.session() as session:
        return {
            row.name: row.source_note
            for row in session.scalars(select(Election))
            if row.source_note is not None
        }


@pytest.mark.parametrize(
    ("options", "written"),
    [
        ((), importer.ELECTION_SPECS),
        (("--include-remapped",), ALL_SPECS),
        (("--only-remapped",), importer.REMAPPED_ELECTION_SPECS),
        (("--only-year", "2026"), importer.ELECTION_SPECS[3:]),
        (
            ("--only-year", "2021", "--include-remapped"),
            (SPEC, *importer.REMAPPED_ELECTION_SPECS),
        ),
    ],
)
def test_notes_only_writes_the_selected_notes_and_nothing_else(
    noteless_db: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
    written: tuple[Spec, ...],
) -> None:
    before = _dump(noteless_db)

    _run(monkeypatch, "--notes-only", *options, "--dry-run")
    assert _dump(noteless_db) == before
    preview = capsys.readouterr().out
    for spec in written:
        assert f"{spec.name}\n  old: None\n  new: {spec.source_note}\n" in preview
    assert preview.count("  new: ") == len(written)
    assert "Dry-run mode: no database writes" in preview

    _run(monkeypatch, "--notes-only", *options)
    assert _stored_notes(noteless_db) == {
        spec.name: spec.source_note for spec in written
    }

    # With the notes cleared, every table is as it was.
    with noteless_db.session() as session:
        for election in session.scalars(select(Election)):
            election.source_note = None
    assert _dump(noteless_db) == before


def test_notes_only_replaces_an_old_note_and_leaves_a_current_one(
    noteless_db: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ids = {spec.name: 0 for spec in ALL_SPECS}
    for name in ids:
        election = noteless_db.get_election_by_name(name)
        assert election is not None
        ids[name] = election.id
    _set_note(noteless_db, ids[SPEC.name], "An old credit.")
    options = ("--notes-only", "--only-year", "2021")

    _run(monkeypatch, *options)
    assert f"  old: An old credit.\n  new: {SPEC.source_note}" in (
        capsys.readouterr().out
    )
    assert _stored_notes(noteless_db) == {SPEC.name: SPEC.source_note}

    _run(monkeypatch, *options)
    assert capsys.readouterr().out == f"{SPEC.name}: no change\n"


@pytest.mark.parametrize("flags", [(), ("--dry-run",)])
def test_notes_only_writes_nothing_if_an_election_is_missing(
    noteless_db: Database, monkeypatch: pytest.MonkeyPatch, flags: tuple[str, ...]
) -> None:
    missing = ALL_SPECS[-1].name
    with noteless_db.session() as session:
        row = session.scalars(select(Election).where(Election.name == missing)).one()
        row.name = "Another election"
    before = _dump(noteless_db)

    with pytest.raises(ValueError, match=re.escape(f"Not in the database: {missing}.")):
        _run(monkeypatch, "--notes-only", "--include-remapped", *flags)

    assert _dump(noteless_db) == before


@pytest.mark.parametrize("flag", ["--refresh", "--skip-existing"])
def test_notes_only_refuses_the_import_flags(
    noteless_db: Database, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    before = _dump(noteless_db)
    with pytest.raises(SystemExit) as stopped:
        _run(monkeypatch, "--notes-only", flag)
    assert stopped.value.code == 2
    assert _dump(noteless_db) == before
