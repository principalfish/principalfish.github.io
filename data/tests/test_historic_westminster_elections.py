"""The 1997, 2001 and 2005 general elections, from the committed inputs to the export.

Runs the party, map and election importers and the export on temporary databases and
page directories. The committed inputs are only read; the importers get copies cut to a
few seats, as a whole election takes most of a minute to write.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import delete, func, select

from core.db import Database
from core.schema import Election, ElectionType, Map, Party, Region, Seat, Vote
from export import export_elections
from importers.results.westminster import import_general_elections, import_topojson
from importers.seed import import_parties

INPUTS = import_general_elections.FILES_DIR
SOURCE_NOTE = "Sources: UK Parliament, ONS, parlconst.org (edited)."
# year -> (map name, map file, polling day)
HISTORIC = {
    1997: ("UK Constituencies 1997", "constituencies-1997.json", date(1997, 5, 1)),
    2001: ("UK Constituencies 1997", "constituencies-1997.json", date(2001, 6, 7)),
    2005: ("UK Constituencies 2005", "constituencies-2005.json", date(2005, 5, 5)),
}
Snapshot = dict[str, list[tuple[Any, ...]]]


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _run(
    monkeypatch: pytest.MonkeyPatch, db: Database, script: Any, *arguments: str
) -> None:
    """Run an importer's ``main`` against ``db``."""
    monkeypatch.setenv("DATABASE_PATH", db.config.database_path)
    monkeypatch.setattr(sys, "argv", [Path(script.__file__).name, *arguments])
    script.main()


def _import_years(
    monkeypatch: pytest.MonkeyPatch, db: Database, years: Sequence[int], *flags: str
) -> None:
    only = [part for year in years for part in ("--only-year", str(year))]
    _run(monkeypatch, db, import_general_elections, *only, *flags)


def _geometries(topology: dict[str, Any]) -> list[dict[str, Any]]:
    geometries: list[dict[str, Any]] = topology["objects"]["map"]["geometries"]
    return geometries


def _write_cut_inputs(folder: Path) -> None:
    """Write the map and election inputs cut to one seat for each party key a year has."""
    folder.mkdir(parents=True)
    wanted: set[str] = set()
    for spec in import_general_elections.ELECTION_SPECS:
        seats = _read(INPUTS / spec.filename)
        first_with_key: dict[str, str] = {}
        for name, seat in seats.items():
            for key in seat["partyInfo"]:
                first_with_key.setdefault(key, name)
        few = {name: seats[name] for name in sorted(set(first_with_key.values()))}
        wanted |= few.keys()
        (folder / spec.filename).write_text(json.dumps(few), encoding="utf-8")
    for filename, _map_name in import_topojson.WESTMINSTER_MAPS:
        topology = _read(INPUTS / filename)
        _geometries(topology)[:] = [
            geometry
            for geometry in _geometries(topology)
            if geometry["properties"]["name"] in wanted
        ]
        (folder / filename).write_text(json.dumps(topology), encoding="utf-8")


def _export(
    monkeypatch: pytest.MonkeyPatch, db: Database, root: Path, *arguments: str
) -> Path:
    """Run an export of the UK page into ``root`` (full by default); return ``root``."""
    monkeypatch.setattr(export_elections, "Database", lambda: db)
    monkeypatch.setattr(export_elections, "PAGE_OUTPUT_ROOTS", {"electionmaps": root})
    monkeypatch.setattr(
        export_elections,
        "PAGE_PARLIAMENTS",
        {"electionmaps": {"westminster", "holyrood"}},
    )
    monkeypatch.setattr(sys, "argv", ["export_elections.py", *arguments])
    export_elections.main()
    return root


def _ids(db: Database) -> Snapshot:
    """The id and name of every party, map, region, seat and election."""
    with db.session() as session:
        return {
            model.__name__: [
                tuple(row) for row in session.execute(select(*columns).order_by("id"))
            ]
            for model, columns in (
                (Party, (Party.id, Party.name)),
                (Map, (Map.id, Map.name)),
                (Region, (Region.id, Region.map_id, Region.name)),
                (Seat, (Seat.id, Seat.map_id, Seat.seat_name, Seat.region_id)),
                (Election, (Election.id, Election.map_id, Election.name)),
            )
        }


def _vote_count(db: Database) -> int:
    with db.session() as session:
        return session.scalar(select(func.count(Vote.id))) or 0


@pytest.fixture(scope="module")
def _cut_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A stand-in for ``data/`` holding only the cut Westminster inputs."""
    data_dir = tmp_path_factory.mktemp("cut-inputs")
    _write_cut_inputs(data_dir / "inputs" / "westminster")
    return data_dir


@pytest.fixture(autouse=True)
def _use_cut_inputs(_cut_data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point both Westminster importers at the cut inputs."""
    monkeypatch.setattr(
        import_general_elections,
        "FILES_DIR",
        _cut_data_dir / "inputs" / "westminster",
    )
    monkeypatch.setattr(
        import_topojson,
        "__file__",
        str(_cut_data_dir / "importers/results/westminster/import_topojson.py"),
    )


@pytest.fixture()
def maps_db(db: Database, monkeypatch: pytest.MonkeyPatch) -> Database:
    """The test database with the parties and all four maps, and no elections."""
    _run(monkeypatch, db, import_parties)
    _run(monkeypatch, db, import_topojson)
    return db


@pytest.mark.parametrize("year", HISTORIC)
def test_every_seat_and_party_of_the_whole_inputs_is_known(year: int) -> None:
    source = _read(INPUTS / f"{year}election.json")
    shapes = _read(INPUTS / HISTORIC[year][1])
    assert sorted(source) == sorted(
        geometry["properties"]["name"] for geometry in _geometries(shapes)
    )
    keys = {key for seat in source.values() for key in seat["partyInfo"]}
    names = {import_general_elections.PARTY_KEY_TO_NAME[key] for key in keys}
    assert names <= {party["name"] for party in import_parties.PARTY_DEFINITIONS}


def test_import_then_export(
    maps_db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parties_before = _ids(maps_db)["Party"]
    _import_years(monkeypatch, maps_db, list(HISTORIC))
    # Every party key names a seeded party, so no row was added without a colour.
    assert _ids(maps_db)["Party"] == parties_before

    root = _export(monkeypatch, maps_db, tmp_path / "page")

    manifest = _read(root / "map-modes.json")
    key_by_id = {party["id"]: party["key"] for party in manifest["parties"]}
    entries = {entry["id"]: entry for entry in manifest["elections"]}
    files = manifest["files"]["elections"]
    map_ids = set()
    for year, (map_name, map_file, polling_day) in HISTORIC.items():
        entry = entries[f"{year}-general"]
        map_row = maps_db.get_map_by_name(map_name)
        assert map_row is not None
        map_ids.add(map_row.id)
        assert entry["mapId"] == map_row.id
        assert entry["name"] == f"{year} Election"
        assert entry["type"] == "uk_general"
        assert entry["sourceNote"] == SOURCE_NOTE
        # The manifest gives the year only; the full date is on the election's row.
        election = maps_db.get_election_by_name(f"{year} General Election")
        assert election is not None and election.election_date == polling_day
        assert _read(root / files["mapsById"][str(map_row.id)]) == _read(
            INPUTS / map_file
        )

        # Every seat, party key, vote total and winner comes back as it went in.
        source = _read(import_general_elections.FILES_DIR / f"{year}election.json")
        seats = _read(root / files["electionsById"][entry["id"]])["seats"]
        assert {seat["n"] for seat in seats} == set(source)
        for seat in seats:
            info = source[seat["n"]]
            assert key_by_id[seat["w"]] == info["seatInfo"]["current"]
            assert {key_by_id[row[0]]: row[1] for row in seat["p"]} == {
                key: party["total"] for key, party in info["partyInfo"].items()
            }
    assert len(map_ids) == 2


def test_refresh_keeps_ids_and_adds_no_rows(
    maps_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    _import_years(monkeypatch, maps_db, list(HISTORIC))
    before = _ids(maps_db)
    votes = _vote_count(maps_db)
    assert votes > 0

    _run(monkeypatch, maps_db, import_parties)
    _run(monkeypatch, maps_db, import_topojson, "--refresh")
    _import_years(monkeypatch, maps_db, list(HISTORIC), "--refresh")

    assert _ids(maps_db) == before
    assert _vote_count(maps_db) == votes


def test_refresh_fills_in_the_date_and_note_of_an_existing_row(
    maps_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    _import_years(monkeypatch, maps_db, [2005, 2010])
    with maps_db.session() as session:
        for election in session.scalars(select(Election)):
            election.election_date = None
            election.source_note = "Edited by hand" if election.year == 2010 else None

    _import_years(monkeypatch, maps_db, [2005, 2010], "--refresh")

    new = maps_db.get_election_by_name("2005 General Election")
    old = maps_db.get_election_by_name("2010 General Election")
    assert new is not None and old is not None
    assert (new.election_date, new.source_note) == (date(2005, 5, 5), SOURCE_NOTE)
    # 2010 has neither in its spec, so what the row holds is left alone.
    assert (old.election_date, old.source_note) == (None, "Edited by hand")


def test_2005_alone_needs_no_other_map(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    map_file = import_general_elections.FILES_DIR / "constituencies-2005.json"
    import_topojson.import_file(db, str(map_file), "UK Constituencies 2005", False)

    _import_years(monkeypatch, db, [2005])

    election = db.get_election_by_name("2005 General Election")
    assert election is not None
    votes = len(db.get_votes_for_election(election.id))
    assert votes > 0

    # A year whose map is missing stops before anything is written.
    with pytest.raises(ValueError, match="No suitable 1997 map found"):
        _import_years(monkeypatch, db, [2001, 2005], "--refresh")
    assert [row.name for row in db.get_elections_for_map(election.map_id)] == [
        "2005 General Election"
    ]
    assert len(db.get_votes_for_election(election.id)) == votes


@pytest.mark.parametrize(
    ("year", "flag", "map_file"),
    [
        (2010, "--map-name-pre", "650map.json"),
        (2024, "--map-name-post", "650map_new.json"),
        (2005, "--map-name", "constituencies-2005.json"),
    ],
)
def test_a_named_map_overrides_the_usual_one(
    maps_db: Database,
    monkeypatch: pytest.MonkeyPatch,
    year: int,
    flag: str,
    map_file: str,
) -> None:
    path = import_general_elections.FILES_DIR / map_file
    import_topojson.import_file(maps_db, str(path), "Another map", False)

    _import_years(monkeypatch, maps_db, [year], flag, "Another map")

    election = maps_db.get_election_by_name(f"{year} General Election")
    chosen = maps_db.get_map_by_name("Another map")
    assert election is not None and chosen is not None
    assert election.map_id == chosen.id


@pytest.mark.parametrize("flag", ["--map-name-pre", "--map-name-post"])
def test_a_named_pre_or_post_map_leaves_2005_on_its_own(
    maps_db: Database, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    _import_years(monkeypatch, maps_db, [2005], flag, "UK Constituencies pre 2019")

    election = maps_db.get_election_by_name("2005 General Election")
    own = maps_db.get_map_by_name("UK Constituencies 2005")
    assert election is not None and own is not None
    assert election.map_id == own.id


@pytest.mark.parametrize(
    "first_export",
    [(), ("--sections", "westminster", "--content", "results,metadata")],
    ids=["full", "westminster-only"],
)
def test_new_years_and_the_referendum_are_listed_in_year_order(
    maps_db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    first_export: tuple[str, ...],
) -> None:
    _import_years(monkeypatch, maps_db, [2010, 2015, 2017, 2019, 2024])
    root = _export(monkeypatch, maps_db, tmp_path / "page")
    # The referendum is kept from one manifest to the next. It starts out last, as in a
    # manifest that no export has put in year order.
    manifest = _read(root / "map-modes.json")
    referendum = {
        "id": "eu-referendum-2016",
        "name": "2016 EU Referendum",
        "type": "eu_referendum",
        "mapId": 1,
        "parliament": "westminster",
    }
    manifest["elections"].append(referendum)
    referendum_file = "results/eu-referendum-2016.json"
    manifest["files"]["elections"]["electionsById"][referendum["id"]] = referendum_file
    (root / referendum_file).write_text("{}", encoding="utf-8")
    (root / "map-modes.json").write_text(json.dumps(manifest), encoding="utf-8")
    before = {
        path: path.read_bytes()
        for path in root.rglob("*.json")
        if path.name != "map-modes.json"
    }

    _import_years(monkeypatch, maps_db, list(HISTORIC))
    _export(monkeypatch, maps_db, root, *first_export)

    after = _read(root / "map-modes.json")
    assert [entry["id"] for entry in after["elections"]] == [
        "2024-general",
        "2019-general-changed-boundaries",
        "2019-general",
        "2017-general",
        "eu-referendum-2016",
        "2015-general",
        "2010-general",
        "2005-general",
        "2001-general",
        "1997-general",
    ]
    # 2010, the oldest until now, gains a comparison; nothing else about it changes, and
    # 2017 still compares with 2015.
    entries = {entry["id"]: entry for entry in after["elections"]}
    old_entries = {entry["id"]: entry for entry in manifest["elections"]}
    assert old_entries["2017-general"]["comparisonElectionId"] == "2015-general"
    old_entries["2010-general"] |= {
        "comparisonElectionId": "2005-general",
        "comparisonTotalsOnly": True,
    }
    assert {entry_id: entries[entry_id] for entry_id in old_entries} == old_entries
    new_entries = [
        entry for entry in after["elections"] if entry["id"] not in old_entries
    ]
    assert [
        (
            entry["id"],
            entry.get("comparisonElectionId"),
            entry.get("comparisonTotalsOnly"),
        )
        for entry in new_entries
    ] == [
        ("2005-general", "2001-general", True),
        ("2001-general", "1997-general", None),
        ("1997-general", None, None),
    ]
    assert after["defaultElection"] == manifest["defaultElection"]
    assert after["parties"] == manifest["parties"]
    for index in ("electionsById", "mapsById"):
        old_files = manifest["files"]["elections"][index]
        assert old_files.items() <= after["files"]["elections"][index].items()
    assert {path: path.read_bytes() for path in before} == before

    # A repeat export, and one filtered to Westminster or away from it, change nothing.
    for arguments in (
        (),
        ("--sections", "westminster", "--content", "results"),
        ("--sections", "westminster", "--content", "results,metadata"),
        ("--sections", "holyrood", "--content", "results"),
    ):
        _export(monkeypatch, maps_db, root, *arguments)
        assert _read(root / "map-modes.json")["elections"] == after["elections"]


def test_a_comparison_mark_goes_with_the_election_it_was_made_for(
    maps_db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _import_years(monkeypatch, maps_db, [2001, 2005, 2010])
    root = _export(monkeypatch, maps_db, tmp_path / "page")

    def comparisons() -> dict[str, tuple[Any, Any]]:
        return {
            entry["id"]: (
                entry.get("comparisonElectionId"),
                entry.get("comparisonTotalsOnly"),
            )
            for entry in _read(root / "map-modes.json")["elections"]
            if entry["id"] in ("2010-general", "2005-general", "2001-general")
        }

    assert comparisons() == {
        "2010-general": ("2005-general", True),
        "2005-general": ("2001-general", True),
        "2001-general": (None, None),
    }

    # Without 2005, 2010 moves to 2001; a filtered export must not keep the old pair.
    with maps_db.session() as session:
        election = session.scalars(select(Election).where(Election.year == 2005)).one()
        session.execute(delete(Vote).where(Vote.election_id == election.id))
        session.delete(election)
    _export(
        monkeypatch, maps_db, root, "--sections", "westminster", "--content", "results"
    )
    assert comparisons() == {
        "2010-general": ("2001-general", True),
        "2001-general": (None, None),
    }


def test_election_on_an_unknown_westminster_map_exports_nothing(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db.add_party("Others", colour="#808080")
    unknown = db.add_map("UK Constituencies 1974")
    db.add_election(unknown.id, 1979, "1979 General Election", ElectionType.uk_general)
    root = tmp_path / "page"

    with pytest.raises(ValueError, match="'UK Constituencies 1974'"):
        _export(monkeypatch, db, root)

    assert not root.exists()
