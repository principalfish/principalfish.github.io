"""The committed 2026 Holyrood files against the official figures, and their import."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from core.db import Database
from importers.results.holyrood import import_holyrood_elections as importer

INPUTS_DIR = Path(__file__).resolve().parents[1] / "inputs" / "holyrood"
MAP_ID = "12"
ELECTION = "2026 Scottish Parliament Election"


def _read(name: str) -> Any:
    return json.loads((INPUTS_DIR / name).read_text(encoding="utf-8"))


SEATS: dict[str, Any] = _read("holyrood-2026.json")
REGIONS: dict[str, Any] = _read("holyrood-2026-list.json")
SOURCES: dict[str, Any] = _read("holyrood-2026-sources.json")

# Written out here, so that a change to both the results and their record still fails.
CORRECTED_SEATS = {
    ("Moray", "snp"): 12636,
    ("Moray", "labour"): 2395,
    ("Moray", "reform"): 5440,
    ("Moray", "others"): 316,
    ("Uddingston and Bellshill", "labour"): 8382,
    ("Glasgow Anniesland", "snp"): 13821,
    ("Renfrewshire North and Cardonald", "others"): 610,
    ("Na h-Eileanan an Iar", "others"): 159,
}
CORRECTED_REGIONS = {
    ("North East Scotland", "libdems"): 25380,
    ("South Scotland", "others"): 12544,
}
CHOSEN_REGIONS = {
    ("North East Scotland", "snp"): 88084,
    ("South Scotland", "others"): 12544,
    ("West Scotland", "labour"): 68045,
    ("West Scotland", "others"): 18418,
    ("Mid Scotland and Fife", "reform"): 45632,
    ("Mid Scotland and Fife", "others"): 10508,
}
# The 56 list seats won, which none of the corrections moves.
EXPECTED_LIST_SEATS = {
    "Reform UK": 17,
    "Labour": 14,
    "Scottish Greens": 13,
    "Conservative": 8,
    "Liberal Democrats": 3,
    "Scottish National Party": 1,
}


def _corrections(section: str, place: str) -> dict[tuple[str, str], int]:
    return {
        (row[place], row["party"]): row["votes"]
        for row in SOURCES[section]["corrections"]
    }


def test_every_constituency_adds_up_to_its_official_total() -> None:
    assert len(SEATS) == 73
    assert {
        seat: sum(party["total"] for party in result["partyInfo"].values())
        for seat, result in SEATS.items()
    } == SOURCES["constituencies"]["validVotes"]


def test_every_region_adds_up_to_its_recorded_total() -> None:
    assert len(REGIONS) == 8
    assert {
        name: sum(region["regionVotes"].values()) for name, region in REGIONS.items()
    } == SOURCES["regions"]["validVotes"]
    assert SOURCES["regions"]["declarations"].keys() == REGIONS.keys()


def test_the_corrected_constituency_figures() -> None:
    assert {
        (seat, party): SEATS[seat]["partyInfo"][party]["total"]
        for seat, party in CORRECTED_SEATS
    } == CORRECTED_SEATS
    assert _corrections("constituencies", "seat") == CORRECTED_SEATS


def test_the_corrected_region_figures() -> None:
    assert {
        (name, party): REGIONS[name]["regionVotes"][party]
        for name, party in CORRECTED_REGIONS
    } == CORRECTED_REGIONS
    assert _corrections("regions", "region") == CORRECTED_REGIONS


def test_the_figures_chosen_where_sources_disagree() -> None:
    """Some move votes between parties, which leaves a region's total unchanged."""
    assert {
        (name, party): REGIONS[name]["regionVotes"][party]
        for name, party in CHOSEN_REGIONS
    } == CHOSEN_REGIONS
    assert {
        (row["region"], row["party"]): int(row["used"].replace(",", ""))
        for row in SOURCES["regions"]["disagreements"]
    } == CHOSEN_REGIONS


def test_east_kilbrides_reform_candidate_is_not_an_independent() -> None:
    """The Scottish Parliament's page calls him one; the declaration does not."""
    parties = SEATS["East Kilbride"]["partyInfo"]

    assert parties["reform"] == {"total": 5683, "name": "Tim Kelly"}
    assert parties["others"]["total"] == 716


def test_each_constituency_is_held_by_its_top_named_party() -> None:
    top = {
        seat: max(
            (party for party in result["partyInfo"] if party != "others"),
            key=lambda party: result["partyInfo"][party]["total"],
        )
        for seat, result in SEATS.items()
    }

    assert {seat: result["seatInfo"]["current"] for seat, result in SEATS.items()} == (
        top
    )


@pytest.mark.parametrize("name", REGIONS)
def test_each_regions_list_seats_follow_from_its_votes(name: str) -> None:
    region = REGIONS[name]
    # "others" is several parties, so it can't win a seat as one.
    votes = {
        party: total
        for party, total in region["regionVotes"].items()
        if party != "others"
    }

    assert region["seats"] == importer.dhondt_allocate(
        votes, region["constituencySeatsWon"], importer.LIST_SEATS_PER_REGION
    )


def test_importing_the_files_stores_the_corrected_votes(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    region_of: dict[str, str] = _read("constituency_regions.json")[MAP_ID]["seats"]
    map_row = db.add_map(
        "Scottish Parliament Constituencies 2026", parliament="holyrood"
    )
    region_ids = {
        name: db.add_region(map_row.id, name).id
        for name in sorted(set(region_of.values()))
    }
    for seat, region in region_of.items():
        db.add_seat(map_row.id, seat, region_id=region_ids[region])
    monkeypatch.setenv("DATABASE_PATH", db.config.database_path)
    monkeypatch.setattr(sys, "argv", ["holyrood", "--only-year", "2026"])

    importer.main()

    seats = {seat.id: seat for seat in db.get_seats_for_map(map_row.id)}
    region_names = {row_id: name for name, row_id in region_ids.items()}
    parties = {party.id: party.name for party in db.get_all_parties()}
    constituency = db.get_election_by_name(ELECTION)
    regional = db.get_election_by_name(f"{ELECTION} (List)")
    assert constituency is not None and regional is not None

    stored = {
        (seats[vote.seat_id].seat_name, parties[vote.party_id]): vote.vote_total
        for vote in db.get_votes_for_election(constituency.id)
        if vote.party_id is not None
    }
    assert stored == {
        (seat, importer.PARTY_KEY_TO_NAME[party]): candidate["total"]
        for seat, result in SEATS.items()
        for party, candidate in result["partyInfo"].items()
    }
    assert {
        (seat, party): stored[seat, importer.PARTY_KEY_TO_NAME[party]]
        for seat, party in CORRECTED_SEATS
    } == CORRECTED_SEATS

    list_votes: dict[tuple[str, str], set[float | None]] = {}
    list_seats: Counter[str] = Counter()
    for vote in db.get_votes_for_election(regional.id):
        region_id = seats[vote.seat_id].region_id
        assert region_id is not None and vote.party_id is not None
        party = parties[vote.party_id]
        list_votes.setdefault((region_names[region_id], party), set()).add(
            vote.vote_total
        )
        list_seats[party] += vote.elected
    for (name, party), total in CORRECTED_REGIONS.items():
        assert list_votes[name, importer.PARTY_KEY_TO_NAME[party]] == {total}
    assert +list_seats == EXPECTED_LIST_SEATS
