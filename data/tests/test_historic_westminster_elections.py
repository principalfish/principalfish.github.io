"""The general elections of 1992 to 2005, from the committed inputs to the export.

Runs the party, map and election importers and the export on temporary databases and
page directories. The committed inputs are only read; the importers get copies cut to a
few seats, as a whole election takes most of a minute to write.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import delete, func, select, text

from core.db import Database
from core.schema import Election, ElectionType, Map, Party, Region, Seat, Vote
from export import export_elections
from importers.results.westminster import import_general_elections, import_topojson
from importers.seed import import_parties

INPUTS = import_general_elections.FILES_DIR
SOURCE_NOTE = "Sources: UK Parliament, ONS, parlconst.org (edited)."
SOURCE_NOTES = {
    1992: (
        "Sources: UK Parliament, ONS, parlconst.org, "
        "Scottish Boundary Commission (edited)."
    ),
    1997: SOURCE_NOTE,
    2001: SOURCE_NOTE,
    2005: SOURCE_NOTE,
}
WIKIPEDIA_NOTE = "Sources: Wikipedia, Ordnance Survey (edited)."
REFERENDUM_NOTE = "Sources: Chris Hanretty, Ordnance Survey (edited)."
CHANGED_BOUNDARIES = "2019 Election (changed boundaries)"
# year -> (map name, map file, polling day)
HISTORIC = {
    1992: ("UK Constituencies 1992", "constituencies-1992.json", date(1992, 4, 9)),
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
    """The test database with the parties and all five maps, and no elections."""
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
        assert entry["sourceNote"] == SOURCE_NOTES[year]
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
    assert len(map_ids) == 3
    # 1997 is on another map, so it compares with 1992 by party totals only.
    assert entries["1997-general"]["comparisonElectionId"] == "1992-general"
    assert entries["1997-general"]["comparisonTotalsOnly"] is True
    assert "comparisonElectionId" not in entries["1992-general"]


def test_1992_alone_goes_on_its_own_map(
    maps_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    _import_years(monkeypatch, maps_db, [1992])

    own = maps_db.get_map_by_name("UK Constituencies 1992")
    assert own is not None
    with maps_db.session() as session:
        (election,) = session.scalars(select(Election))
    assert (election.name, election.map_id) == ("1992 General Election", own.id)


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
            election.source_note = None
        session.flush()
        by_hand = session.scalars(select(Election).where(Election.year == 2010)).one()
        by_hand.election_date = date(2010, 5, 6)

    _import_years(monkeypatch, maps_db, [2005, 2010], "--refresh")

    new = maps_db.get_election_by_name("2005 General Election")
    old = maps_db.get_election_by_name("2010 General Election")
    assert new is not None and old is not None
    assert (new.election_date, new.source_note) == (date(2005, 5, 5), SOURCE_NOTE)
    # 2010 has no date in its spec, so the one the row holds is left alone.
    assert (old.election_date, old.source_note) == (date(2010, 5, 6), WIKIPEDIA_NOTE)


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
        "sourceNote": REFERENDUM_NOTE,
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
        "1992-general",
    ]
    # 2010, the oldest until now, gains a comparison; nothing else about it changes, and
    # 2017 still compares with 2015.
    entries = {entry["id"]: entry for entry in after["elections"]}
    old_entries = {entry["id"]: entry for entry in manifest["elections"]}
    # The referendum's credit is kept by hand, so no export may drop it.
    assert entries["eu-referendum-2016"]["sourceNote"] == REFERENDUM_NOTE
    # The changed boundaries take their note from a database row, which isn't here.
    assert {
        entry_id: entry.get("sourceNote")
        for entry_id, entry in entries.items()
        if entry["type"] == "uk_general"
        and entry_id != "2019-general-changed-boundaries"
    } == {
        **{f"{year}-general": note for year, note in SOURCE_NOTES.items()},
        **{
            f"{year}-general": WIKIPEDIA_NOTE for year in (2010, 2015, 2017, 2019, 2024)
        },
    }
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
        ("1997-general", "1992-general", True),
        ("1992-general", None, None),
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


def _add_by_election(db: Database) -> None:
    """Add a by-election since 2024, which makes the export list Current Parliament."""
    general = db.get_election_by_name("2024 General Election")
    assert general is not None
    first_vote = db.get_votes_for_election(general.id)[0]
    by_election = db.add_election(
        general.map_id,
        2025,
        "2025 by-election",
        ElectionType.by_election,
        parent_election_id=general.id,
    )
    db.add_vote(
        by_election.id,
        first_vote.seat_id,
        party_id=first_vote.party_id,
        vote_total=1,
        elected=True,
    )


def _set_notes(db: Database, note: str | None) -> None:
    with db.session() as session:
        for election in session.scalars(select(Election)):
            if election.type == ElectionType.uk_general:
                election.source_note = note


@pytest.mark.parametrize(
    "arguments", [(), ("--sections", "westminster")], ids=["full", "westminster-only"]
)
def test_entries_without_results_in_the_database_get_their_credit(
    maps_db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arguments: tuple[str, ...],
) -> None:
    """Current Parliament takes 2024's note, and the changed boundaries their row's."""
    _import_years(monkeypatch, maps_db, [2024])
    _add_by_election(maps_db)
    general = maps_db.get_election_by_name("2024 General Election")
    assert general is not None
    maps_db.add_election(
        general.map_id, 2019, CHANGED_BOUNDARIES, ElectionType.uk_general
    )

    def exported() -> dict[str, str | None]:
        root = _export(monkeypatch, maps_db, tmp_path / "page", *arguments)
        return {
            entry["id"]: entry.get("sourceNote")
            for entry in _read(root / "map-modes.json")["elections"]
        }

    ids = ("current-parliament", "2024-general", "2019-general-changed-boundaries")
    for note in ("A credit.", None, "Another credit."):
        _set_notes(maps_db, note)
        assert exported() == dict.fromkeys(ids, note)

    # Each follows its own source.
    with maps_db.session() as session:
        session.get_one(Election, general.id).source_note = None
    assert exported() == {
        "current-parliament": None,
        "2024-general": None,
        "2019-general-changed-boundaries": "Another credit.",
    }


def _dump(db: Database) -> list[str]:
    """The whole database, schema and rows, as SQL."""
    with closing(sqlite3.connect(db.config.database_path)) as connection:
        return list(connection.iterdump())


def _notes(db: Database) -> dict[str, str | None]:
    with db.session() as session:
        return {row.name: row.source_note for row in session.scalars(select(Election))}


WIKIPEDIA_YEARS = (2010, 2015, 2017, 2019, 2024)
WIKIPEDIA_NAMES = {
    *(f"{year} General Election" for year in WIKIPEDIA_YEARS),
    CHANGED_BOUNDARIES,
}


@pytest.fixture()
def noteless_db(maps_db: Database, monkeypatch: pytest.MonkeyPatch) -> Database:
    """2005, 2010 to 2024 and the changed boundaries, with votes but no notes or dates."""
    _import_years(monkeypatch, maps_db, [2005, 2024])
    pre = maps_db.get_map_by_name("UK Constituencies pre 2019")
    post = maps_db.get_map_by_name("UK Constituencies post 2022")
    assert pre is not None and post is not None
    for year in (2010, 2015, 2017, 2019):
        name = f"{year} General Election"
        maps_db.add_election(pre.id, year, name, ElectionType.uk_general)
    maps_db.add_election(post.id, 2019, CHANGED_BOUNDARIES, ElectionType.uk_general)
    _set_notes(maps_db, None)
    # A table --notes-only doesn't need: it must not create it either.
    with maps_db.engine.begin() as connection:
        connection.execute(text("DROP TABLE poll_rows"))
    return maps_db


def _write_notes(
    monkeypatch: pytest.MonkeyPatch, db: Database, years: Sequence[int], *flags: str
) -> None:
    only = ["--only-year", *map(str, years)] if years else []
    _run(monkeypatch, db, import_general_elections, "--notes-only", *only, *flags)


def test_notes_only_writes_the_six_notes_and_nothing_else(
    noteless_db: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with noteless_db.session() as session:
        row = session.scalars(select(Election).where(Election.year == 2010)).one()
        row.source_note = "An old credit."
    before = _dump(noteless_db)
    capsys.readouterr()

    _write_notes(monkeypatch, noteless_db, WIKIPEDIA_YEARS)

    assert _notes(noteless_db) == {
        "2005 General Election": None,
        **dict.fromkeys(WIKIPEDIA_NAMES, WIKIPEDIA_NOTE),
    }
    output = capsys.readouterr().out
    assert output.count(f"  new: {WIKIPEDIA_NOTE}\n") == 6
    assert "2010 General Election\n  old: An old credit.\n" in output
    assert f"{CHANGED_BOUNDARIES}\n  old: None\n" in output

    # With the notes put back, the whole database is as it was.
    with noteless_db.session() as session:
        for election in session.scalars(select(Election)):
            election.source_note = "An old credit." if election.year == 2010 else None
    assert _dump(noteless_db) == before


def test_notes_only_covers_the_changed_boundaries_with_2019_alone(
    noteless_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_notes(monkeypatch, noteless_db, [2017])
    _write_notes(monkeypatch, noteless_db, [2005])
    written = {name: note for name, note in _notes(noteless_db).items() if note}
    assert written == {
        "2017 General Election": WIKIPEDIA_NOTE,
        "2005 General Election": SOURCE_NOTE,
    }

    _write_notes(monkeypatch, noteless_db, [2019])
    written = {name: note for name, note in _notes(noteless_db).items() if note}
    assert written.keys() == {
        "2017 General Election",
        "2005 General Election",
        "2019 General Election",
        CHANGED_BOUNDARIES,
    }


def test_notes_only_dry_run_writes_nothing(
    noteless_db: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = _dump(noteless_db)
    capsys.readouterr()

    _write_notes(monkeypatch, noteless_db, WIKIPEDIA_YEARS, "--dry-run")

    assert _dump(noteless_db) == before
    output = capsys.readouterr().out
    assert output.count(f"  new: {WIKIPEDIA_NOTE}\n") == 6
    assert "Dry-run mode: no database writes" in output


@pytest.mark.parametrize("missing", ["2024 General Election", CHANGED_BOUNDARIES])
@pytest.mark.parametrize("flags", [(), ("--dry-run",)])
def test_notes_only_writes_nothing_if_a_row_is_missing(
    noteless_db: Database,
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
    flags: tuple[str, ...],
) -> None:
    with noteless_db.session() as session:
        row = session.scalars(select(Election).where(Election.name == missing)).one()
        row.name = "Another election"
    before = _dump(noteless_db)

    with pytest.raises(ValueError, match=re.escape(f"Not in the database: {missing}.")):
        _write_notes(monkeypatch, noteless_db, WIKIPEDIA_YEARS, *flags)

    assert _dump(noteless_db) == before


def test_notes_only_without_years_needs_every_election(
    noteless_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = _dump(noteless_db)
    with pytest.raises(ValueError, match="1992 General Election, 1997 General"):
        _write_notes(monkeypatch, noteless_db, [])
    assert _dump(noteless_db) == before


@pytest.mark.parametrize("flag", ["--refresh", "--skip-existing"])
def test_notes_only_refuses_the_import_flags(
    noteless_db: Database, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    before = _dump(noteless_db)
    with pytest.raises(SystemExit) as stopped:
        _write_notes(monkeypatch, noteless_db, WIKIPEDIA_YEARS, flag)
    assert stopped.value.code == 2
    assert _dump(noteless_db) == before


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
