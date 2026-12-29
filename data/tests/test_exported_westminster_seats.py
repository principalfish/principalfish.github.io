"""Checks over the committed Westminster export: seats, regions and the election list."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

DATA_DIR = Path(__file__).resolve().parents[2] / "electionmaps" / "data"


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
    ]
    assert [e["id"] for e in WESTMINSTER if e["id"] in expected] == expected
    (entry_2017,) = (e for e in WESTMINSTER if e["id"] == "2017-general")
    assert entry_2017["comparisonElectionId"] == "2015-general"
    assert "comparisonTotalsOnly" not in entry_2017
