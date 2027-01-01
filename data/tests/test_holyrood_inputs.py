"""Checks on the committed Holyrood results, regions and map files."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from importers.results.holyrood.import_holyrood_elections import (
    LIST_SEATS_PER_REGION,
    SEAT_NAME_ALIASES,
    dhondt_allocate,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUTS_DIR = REPO_ROOT / "data" / "inputs" / "holyrood"
MAPS_DATA_DIR = REPO_ROOT / "electionmaps" / "data"

# Each committed result and the map its constituencies are on.
RESULTS = {
    "2011": "11",
    "2016": "11",
    "2021": "11",
    "2021-2026boundaries": "12",
    "2026": "12",
}


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _regions(map_id: str) -> dict[str, str]:
    seats: dict[str, str] = _read(INPUTS_DIR / "constituency_regions.json")[map_id][
        "seats"
    ]
    return seats


def _winners_by_region(stem: str) -> dict[str, Counter[str]]:
    region_of = _regions(RESULTS[stem])
    winners: dict[str, Counter[str]] = {name: Counter() for name in region_of.values()}
    for seat, result in _read(INPUTS_DIR / f"holyrood-{stem}.json").items():
        winners[region_of[SEAT_NAME_ALIASES.get(seat, seat)]][
            result["seatInfo"]["current"]
        ] += 1
    return winners


@pytest.mark.parametrize(
    ("map_id", "sizes"),
    [
        (
            "11",
            {
                "Central Scotland": 9,
                "Glasgow": 9,
                "Highlands and Islands": 8,
                "Lothian": 9,
                "Mid Scotland and Fife": 9,
                "North East Scotland": 10,
                "South Scotland": 9,
                "West Scotland": 10,
            },
        ),
        (
            "12",
            {
                "Central Scotland and Lothians West": 9,
                "Edinburgh and Lothians East": 9,
                "Glasgow": 8,
                "Highlands and Islands": 8,
                "Mid Scotland and Fife": 9,
                "North East Scotland": 10,
                "South Scotland": 10,
                "West Scotland": 10,
            },
        ),
    ],
)
def test_each_region_has_its_constituencies(map_id: str, sizes: dict[str, int]) -> None:
    assert Counter(_regions(map_id).values()) == sizes


@pytest.mark.parametrize("stem", RESULTS)
def test_each_constituency_is_held_by_the_party_with_most_votes(stem: str) -> None:
    results = _read(INPUTS_DIR / f"holyrood-{stem}.json")
    most_votes = {
        seat: max(
            result["partyInfo"], key=lambda party: result["partyInfo"][party]["total"]
        )
        for seat, result in results.items()
    }

    assert {
        seat: result["seatInfo"]["current"] for seat, result in results.items()
    } == most_votes


@pytest.mark.parametrize("stem", RESULTS)
def test_a_regions_two_ballots_have_about_as_many_votes(stem: str) -> None:
    """The same people cast both, so a constituency in the wrong region shows up."""
    region_of = _regions(RESULTS[stem])
    constituency_votes: Counter[str] = Counter()
    for seat, result in _read(INPUTS_DIR / f"holyrood-{stem}.json").items():
        constituency_votes[region_of[SEAT_NAME_ALIASES.get(seat, seat)]] += sum(
            party["total"] for party in result["partyInfo"].values()
        )
    regions = _read(INPUTS_DIR / f"holyrood-{stem}-list.json")

    assert constituency_votes.keys() == regions.keys()
    for name, region in regions.items():
        list_votes = sum(region["regionVotes"].values())
        assert constituency_votes[name] == pytest.approx(list_votes, rel=0.06), name


@pytest.mark.parametrize("map_id", ["11", "12"])
def test_the_map_files_have_the_same_regions(map_id: str) -> None:
    shell = _read(MAPS_DATA_DIR / "map-modes-shell.json")
    overrides = shell["mapModes"][map_id].get("regionNameOverride", {})
    topology = _read(MAPS_DATA_DIR / "maps" / f"map-{map_id}.topo.json")
    (layer,) = topology["objects"].values()

    assert {
        shape["properties"]["name"]: shape["properties"]["region"]
        for shape in layer["geometries"]
    } == {
        seat: overrides.get(region, region) for seat, region in _regions(map_id).items()
    }


@pytest.mark.parametrize("stem", ["2021-2026boundaries", "2026"])
def test_constituency_winners_by_region_match_the_constituency_file(stem: str) -> None:
    regions = _read(INPUTS_DIR / f"holyrood-{stem}-list.json")

    assert {
        name: region["constituencySeatsWon"] for name, region in regions.items()
    } == _winners_by_region(stem)


def test_the_recast_2021_result_elects_the_published_total() -> None:
    winners = _winners_by_region("2021-2026boundaries")
    seats: Counter[str] = Counter()
    for name, region in _read(
        INPUTS_DIR / "holyrood-2021-2026boundaries-list.json"
    ).items():
        seats += winners[name]
        seats += Counter(
            dhondt_allocate(region["regionVotes"], winners[name], LIST_SEATS_PER_REGION)
        )

    assert seats == {
        "snp": 64,
        "conservative": 31,
        "labour": 21,
        "green": 9,
        "libdems": 4,
    }
