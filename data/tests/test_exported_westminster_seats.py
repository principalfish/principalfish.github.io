"""Checks over the committed Westminster export: seats, regions and the election list."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

DATA_DIR = Path(__file__).resolve().parents[2] / "electionmaps" / "data"
INPUTS = Path(__file__).resolve().parents[1] / "inputs" / "westminster"


def _read(relative: str) -> Any:
    return json.loads((DATA_DIR / relative).read_text(encoding="utf-8"))


MANIFEST = _read("map-modes.json")
WESTMINSTER = [
    entry for entry in MANIFEST["elections"] if entry["parliament"] == "westminster"
]
REFERENDUM = "eu_referendum"


def _seats(entry: dict[str, Any]) -> tuple[list[str], dict[str, str]]:
    """The seat names of an entry's results, in order, and its map's seats by region."""
    files = MANIFEST["files"]["elections"]
    results = _read(files["electionsById"][entry["id"]])
    topology = _read(files["mapsById"][str(entry["mapId"])])
    shapes = [
        geometry["properties"] for geometry in topology["objects"]["map"]["geometries"]
    ]
    on_map = {shape["name"]: shape["region"] for shape in shapes}
    assert len(on_map) == len(shapes), "a seat is on the map twice"
    return sorted(seat["n"] for seat in results["seats"]), on_map


@pytest.mark.parametrize(
    "entry",
    [entry for entry in WESTMINSTER if entry["type"] != REFERENDUM],
    ids=lambda entry: str(entry["id"]),
)
def test_an_elections_seats_are_its_maps_seats(entry: dict[str, Any]) -> None:
    in_results, on_map = _seats(entry)
    assert in_results == sorted(on_map)


def test_the_referendum_covers_every_seat_outside_northern_ireland() -> None:
    (entry,) = (entry for entry in WESTMINSTER if entry["type"] == REFERENDUM)
    in_results, on_map = _seats(entry)
    assert in_results == sorted(
        name for name, region in on_map.items() if region != "northernireland"
    )


def _letters(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


@pytest.mark.parametrize("entry", WESTMINSTER, ids=lambda entry: str(entry["id"]))
def test_each_seats_region_is_its_maps_region(entry: dict[str, Any]) -> None:
    results = _read(MANIFEST["files"]["elections"]["electionsById"][entry["id"]])
    regions = {
        region["id"]: _letters(region["name"])
        for region in MANIFEST["mapModes"][str(entry["mapId"])]["regions"]
    }
    _, on_map = _seats(entry)
    wrong = [
        seat["n"]
        for seat in results["seats"]
        if regions.get(seat["r"]) != on_map[seat["n"]]
    ]
    assert wrong == []


def test_the_list_runs_newest_first_and_2017_compares_with_2015() -> None:
    expected = [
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
    assert [e["id"] for e in WESTMINSTER if e["id"] in expected] == expected
    (entry_2017,) = (e for e in WESTMINSTER if e["id"] == "2017-general")
    assert entry_2017["comparisonElectionId"] == "2015-general"
    assert "comparisonTotalsOnly" not in entry_2017


def test_1997_compares_with_1992_by_party_totals_only() -> None:
    entries = {entry["id"]: entry for entry in WESTMINSTER}
    assert entries["1997-general"]["comparisonElectionId"] == "1992-general"
    assert entries["1997-general"]["comparisonTotalsOnly"] is True
    assert entries["1997-general"]["mapId"] != entries["1992-general"]["mapId"]
    assert "comparisonElectionId" not in entries["1992-general"]


def test_every_past_entry_has_its_credit_line() -> None:
    wikipedia = "Sources: Wikipedia, Ordnance Survey (edited)."
    parliament = "Sources: UK Parliament, ONS, parlconst.org (edited)."
    assert {
        entry["id"]: entry.get("sourceNote")
        for entry in WESTMINSTER
        if not entry.get("model")
    } == {
        "current-parliament": wikipedia,
        "2024-general": wikipedia,
        "2019-general-changed-boundaries": wikipedia,
        "2019-general": wikipedia,
        "2017-general": wikipedia,
        "eu-referendum-2016": "Sources: Chris Hanretty, Ordnance Survey (edited).",
        "2015-general": wikipedia,
        "2010-general": wikipedia,
        "2005-general": parliament,
        "2001-general": parliament,
        "1997-general": parliament,
        "1992-general": (
            "Sources: UK Parliament, ONS, parlconst.org, "
            "Scottish Boundary Commission (edited)."
        ),
    }


# A seat's winner, then its votes by party.
SeatResult = tuple[str, dict[str, float]]


def _exported_results(results: dict[str, Any]) -> dict[str, SeatResult]:
    keys = {party["id"]: party["key"] for party in MANIFEST["parties"]}
    return {
        seat["n"]: (keys[seat["w"]], {keys[row[0]]: row[1] for row in seat["p"]})
        for seat in results["seats"]
    }


def _input_results(year: int) -> dict[str, SeatResult]:
    source = json.loads((INPUTS / f"{year}election.json").read_text(encoding="utf-8"))
    return {
        name: (
            seat["seatInfo"]["current"],
            {key: party["total"] for key, party in seat["partyInfo"].items()},
        )
        for name, seat in source.items()
    }


@pytest.mark.parametrize("year", [1992, 1997, 2001, 2005])
def test_the_votes_and_winners_are_the_inputs(year: int) -> None:
    path = MANIFEST["files"]["elections"]["electionsById"][f"{year}-general"]
    results = _read(path)
    expected = _input_results(year)
    assert _exported_results(results) == expected

    # One vote out in one seat is enough to fail.
    results["seats"][0]["p"][-1][1] += 1
    assert _exported_results(results) != expected
