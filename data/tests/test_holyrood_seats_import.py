"""Tests for the Holyrood constituency-seat importer using temporary data."""

from __future__ import annotations

import importlib
import json
import sqlite3
import sys
from pathlib import Path
from typing import Protocol, cast

import pytest
from sqlalchemy.exc import NoResultFound

from core.config import DatabaseConfig
from core.db import Database
from core.schema import Map
from importers.results.holyrood.import_holyrood_seats import SeatMove


class HolyroodSeatsImporter(Protocol):
    __file__: str
    SOURCE_FILE: Path

    def ensure_map(self, db: Database, map_id: int, name: str) -> Map: ...

    def import_map_seats(
        self, db: Database, map_id: int, name: str, seats: dict[str, str]
    ) -> int: ...

    def find_moves(
        self, db: Database, map_id: int, seats: dict[str, str]
    ) -> list[SeatMove]: ...

    def move_seats(self, db: Database, moves: list[SeatMove]) -> None: ...

    def main(self) -> None: ...


def _load() -> HolyroodSeatsImporter:
    module = importlib.import_module("importers.results.holyrood.import_holyrood_seats")
    return cast(HolyroodSeatsImporter, module)


importer = _load()


def _assert_map_structure(
    db: Database,
    map_id: int,
    map_name: str,
    expected_seats: dict[str, str],
) -> tuple[dict[str, int], dict[str, int]]:
    map_row = db.get_map(map_id)
    assert map_row is not None
    assert map_row.name == map_name
    assert map_row.parliament == "holyrood"

    regions = {region.name: region for region in db.get_regions_for_map(map_id)}
    seats = {seat.seat_name: seat for seat in db.get_seats_for_map(map_id)}
    assert set(seats) == set(expected_seats)
    assert set(regions) == set(expected_seats.values())
    for seat_name, region_name in expected_seats.items():
        seat = seats[seat_name]
        assert seat.map_id == map_id
        assert seat.region_id == regions[region_name].id
    return (
        {name: region.id for name, region in regions.items()},
        {name: seat.id for name, seat in seats.items()},
    )


def test_ensure_map_creates_fixed_id_holyrood_map(db: Database) -> None:
    created = importer.ensure_map(db, 11, "Synthetic Holyrood map")

    assert created.id == 11
    assert created.name == "Synthetic Holyrood map"
    assert created.parliament == "holyrood"
    assert [map_row.id for map_row in db.get_all_maps()] == [created.id]


def test_ensure_map_reuses_existing_row_without_renaming(db: Database) -> None:
    existing = db.add_map("Existing map", parliament="westminster")

    reused = importer.ensure_map(db, existing.id, "Replacement name")

    assert reused.id == existing.id
    assert reused.name == "Existing map"
    assert reused.parliament == "westminster"
    assert len(db.get_all_maps()) == 1


def test_import_map_seats_creates_shared_regions_and_seats(db: Database) -> None:
    expected = {
        "Edinburgh Central": "Lothian",
        "Edinburgh Northern": "Lothian",
        "Glasgow Central": "Glasgow",
    }

    ensured = importer.import_map_seats(db, 11, "Synthetic Holyrood map", expected)

    assert ensured == 3
    regions, seats = _assert_map_structure(db, 11, "Synthetic Holyrood map", expected)
    assert len(regions) == 2
    assert len(seats) == 3


def test_import_map_seats_reuses_existing_rows_and_adds_missing_rows(
    db: Database,
) -> None:
    map_row = db.add_map("Existing Holyrood map", parliament="holyrood")
    old_region = db.add_region(map_row.id, "Original region")
    existing_seat = db.add_seat(
        map_row.id,
        "Existing seat",
        region_id=old_region.id,
        electorate=12345,
    )
    unrelated = db.add_map("Unrelated map", parliament="westminster")
    unrelated_region = db.add_region(unrelated.id, "Unrelated region")
    unrelated_seat = db.add_seat(
        unrelated.id,
        "Existing seat",
        region_id=unrelated_region.id,
        electorate=6789,
    )

    expected = {
        "Existing seat": "New source region",
        "New seat": "New source region",
    }
    assert (
        importer.import_map_seats(db, map_row.id, "Ignored replacement name", expected)
        == 2
    )
    first_new_region = db.get_regions_for_map(map_row.id)
    new_region = next(
        region for region in first_new_region if region.name == "New source region"
    )
    current_seat = db.get_seat(existing_seat.id)
    assert current_seat is not None
    assert current_seat.region_id == old_region.id
    assert current_seat.electorate == 12345
    preserved_unrelated_seat = db.get_seat(unrelated_seat.id)
    assert preserved_unrelated_seat is not None
    assert preserved_unrelated_seat.region_id == unrelated_region.id

    first_ids = (
        {region.name: region.id for region in first_new_region},
        {seat.seat_name: seat.id for seat in db.get_seats_for_map(map_row.id)},
    )
    assert (
        importer.import_map_seats(db, map_row.id, "Ignored replacement name", expected)
        == 2
    )
    second_ids = (
        {region.name: region.id for region in db.get_regions_for_map(map_row.id)},
        {seat.seat_name: seat.id for seat in db.get_seats_for_map(map_row.id)},
    )
    assert second_ids == first_ids
    assert db.get_region(new_region.id) is not None
    preserved_map = db.get_map(map_row.id)
    assert preserved_map is not None
    assert preserved_map.name == "Existing Holyrood map"
    assert len(db.get_regions_for_map(unrelated.id)) == 1
    assert len(db.get_seats_for_map(unrelated.id)) == 1


@pytest.mark.parametrize("refresh", [False, True])
def test_main_imports_synthetic_maps_and_refresh_is_id_preserving(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    refresh: bool,
) -> None:
    unrelated_map = db.add_map("Unrelated map", parliament="westminster")
    unrelated_region = db.add_region(unrelated_map.id, "Unrelated region")
    unrelated_seat = db.add_seat(
        unrelated_map.id,
        "Unrelated seat",
        region_id=unrelated_region.id,
        electorate=9876,
    )
    source_file = tmp_path / "constituency_regions.json"
    source = {
        "11": {
            "name": "Synthetic Holyrood 2021",
            "seats": {
                "Edinburgh Central": "Lothian",
                "Glasgow Central": "Glasgow",
            },
        },
        "12": {
            "name": "Synthetic Holyrood 2016",
            "seats": {
                "Edinburgh Central": "Lothian",
                "Dundee City East": "Tayside",
            },
        },
    }
    source_file.write_text(json.dumps(source), encoding="utf-8")
    monkeypatch.setattr(importer, "SOURCE_FILE", source_file)
    monkeypatch.setenv("DATABASE_PATH", db.config.database_path)
    monkeypatch.setattr(
        sys,
        "argv",
        ["import_holyrood_seats.py", "--refresh"]
        if refresh
        else ["import_holyrood_seats.py"],
    )

    importer.main()

    output = capsys.readouterr().out
    assert "map 11 (Synthetic Holyrood 2021): 2 constituency seats ensured" in output
    assert "map 12 (Synthetic Holyrood 2016): 2 constituency seats ensured" in output
    map_11 = _assert_map_structure(
        db,
        11,
        "Synthetic Holyrood 2021",
        {"Edinburgh Central": "Lothian", "Glasgow Central": "Glasgow"},
    )
    map_12 = _assert_map_structure(
        db,
        12,
        "Synthetic Holyrood 2016",
        {"Edinburgh Central": "Lothian", "Dundee City East": "Tayside"},
    )
    assert map_11[0]["Lothian"] != map_12[0]["Lothian"]
    assert map_11[1]["Edinburgh Central"] != map_12[1]["Edinburgh Central"]
    preserved_map = db.get_map(unrelated_map.id)
    preserved_region = db.get_region(unrelated_region.id)
    preserved_seat = db.get_seat(unrelated_seat.id)
    assert preserved_map is not None and preserved_map.parliament == "westminster"
    assert preserved_region is not None and preserved_region.map_id == unrelated_map.id
    assert preserved_seat is not None
    assert preserved_seat.region_id == unrelated_region.id
    assert preserved_seat.electorate == 9876


# ── Moving seats to another region ────────────────────────────────────────────


def _dump(db: Database) -> list[str]:
    """Every table and row in the database file."""
    with sqlite3.connect(db.config.database_path) as connection:
        return list(connection.iterdump())


@pytest.fixture()
def misplaced(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, int]:
    """Two maps, each with one seat outside the file's region: seat ids by name."""
    source = {
        "11": {
            "name": "Older map",
            "seats": {"Paisley": "West", "Ayr": "South", "Eastwood": "West"},
        },
        "12": {"name": "Newer map", "seats": {"East Kilbride": "South"}},
    }
    source_file = tmp_path / "constituency_regions.json"
    source_file.write_text(json.dumps(source), encoding="utf-8")
    monkeypatch.setattr(importer, "SOURCE_FILE", source_file)
    monkeypatch.setenv("DATABASE_PATH", db.config.database_path)
    importer.import_map_seats(
        db, 11, "Older map", {"Paisley": "South", "Ayr": "South", "Eastwood": "West"}
    )
    importer.import_map_seats(db, 12, "Newer map", {"East Kilbride": "Central"})
    south = next(r for r in db.get_regions_for_map(11) if r.name == "South")
    # A list seat, which the file does not name.
    db.add_seat(11, "South List 1", region_id=south.id)
    return {
        seat.seat_name: seat.id
        for map_id in (11, 12)
        for seat in db.get_seats_for_map(map_id)
    }


def _run(monkeypatch: pytest.MonkeyPatch, *options: str) -> None:
    monkeypatch.setattr(sys, "argv", ["import_holyrood_seats.py", *options])
    importer.main()


def _seat_regions(db: Database) -> dict[str, tuple[int, str]]:
    names = {r.id: r.name for m in (11, 12) for r in db.get_regions_for_map(m)}
    return {
        seat.seat_name: (seat.id, names[seat.region_id])
        for map_id in (11, 12)
        for seat in db.get_seats_for_map(map_id)
        if seat.region_id is not None
    }


def test_refresh_moves_seats_and_keeps_their_ids(
    db: Database,
    misplaced: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _run(monkeypatch, "--refresh")

    assert _seat_regions(db) == {
        name: (misplaced[name], region)
        for name, region in {
            "Paisley": "West",
            "Ayr": "South",
            "Eastwood": "West",
            "South List 1": "South",
            "East Kilbride": "South",
        }.items()
    }
    output = capsys.readouterr().out
    assert "2 seats moved to another region" in output
    assert (
        f"seat {misplaced['Paisley']} (map 11) Paisley: South -> West\n"
        f"  seat {misplaced['East Kilbride']} (map 12) East Kilbride: Central -> South"
    ) in output

    after = _dump(db)
    _run(monkeypatch, "--refresh")
    assert "0 seats moved" in capsys.readouterr().out
    assert _dump(db) == after


def test_a_plain_run_moves_nothing_and_says_so(
    db: Database,
    misplaced: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = _seat_regions(db)

    _run(monkeypatch)

    assert _seat_regions(db) == before
    assert "2 seats are in another region; --refresh moves them" in (
        capsys.readouterr().out
    )


@pytest.mark.parametrize("options", [(), ("--refresh",)])
def test_a_dry_run_lists_the_moves_and_writes_nothing(
    db: Database,
    misplaced: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
) -> None:
    before = _dump(db)

    _run(monkeypatch, "--dry-run", *options)

    assert _dump(db) == before
    output = capsys.readouterr().out
    # Map 12 has no South region yet.
    assert "map 12 (Newer map): would create 1 regions and 0 constituency" in output
    assert "Paisley: South -> West" in output
    assert "East Kilbride: Central -> South" in output
    assert "nothing was written" in output


def test_a_dry_run_on_an_empty_database_creates_no_map(
    db: Database,
    misplaced: dict[str, int],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty = Database(
        DatabaseConfig.model_construct(database_path=str(tmp_path / "empty.db"))
    )
    empty.create_tables()
    monkeypatch.setenv("DATABASE_PATH", empty.config.database_path)

    _run(monkeypatch, "--dry-run")

    assert empty.get_all_maps() == []
    assert (
        "map 11 (Older map): would create the map, 2 regions and 3 constituency seats"
        in capsys.readouterr().out
    )


def test_a_dry_run_does_not_create_a_missing_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = tmp_path / "missing.db"
    monkeypatch.setenv("DATABASE_PATH", str(missing))

    with pytest.raises(SystemExit, match="No database at"):
        _run(monkeypatch, "--dry-run")

    assert not missing.exists()


def test_a_move_that_fails_part_way_undoes_the_ones_before_it(
    db: Database, misplaced: dict[str, int]
) -> None:
    before = _dump(db)
    moves = [
        *importer.find_moves(db, 11, {"Paisley": "West"}),
        # Map 12 has no South region, so this one fails.
        *importer.find_moves(db, 12, {"East Kilbride": "South"}),
    ]
    assert len(moves) == 2

    with pytest.raises(NoResultFound):
        importer.move_seats(db, moves)

    assert _dump(db) == before


def test_a_seat_with_no_region_is_given_one(db: Database) -> None:
    importer.import_map_seats(db, 11, "Older map", {"Ayr": "South"})
    seat = db.add_seat(11, "Paisley")

    (move,) = importer.find_moves(db, 11, {"Paisley": "South", "Ayr": "South"})
    importer.move_seats(db, [move])

    assert str(move) == f"seat {seat.id} (map 11) Paisley: no region -> South"
    assert _seat_regions(db)["Paisley"] == (seat.id, "South")
