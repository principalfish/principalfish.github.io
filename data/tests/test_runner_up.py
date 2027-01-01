"""The majority and runner-up exported for seats where "Others" comes second."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from core.db import Database, SeatStatus
from core.schema import Election, ElectionType, Party, Vote
from export import payload as payload_module
from export.export_elections import export_pages
from export.payload import SeatRow, build_result_payload, set_others_party_id
from export.runner_up import load_source_majorities, source_results_path
from importers.results.westminster.import_general_elections import ELECTION_SPECS

INPUTS = Path(__file__).resolve().parents[1] / "inputs" / "westminster"

LABOUR, CONSERVATIVE, GREEN, LIBDEMS, UKIP, OTHERS = 1, 2, 3, 4, 5, 15

# 2024 Slough: the runner-up was one of the Others. 2024 Luton North: Conservative.
SLOUGH = [(LABOUR, 14666), (OTHERS, 13468), (CONSERVATIVE, 7457)]
LUTON_NORTH = [(LABOUR, 14677), (OTHERS, 8405), (CONSERVATIVE, 7167)]

# Others third, and a source majority that disagrees with the votes.
MIDDLESBROUGH_2010 = [
    (LABOUR, 15531),
    (LIBDEMS, 6662),
    (CONSERVATIVE, 6283),
    (OTHERS, 3923),
    (UKIP, 1236),
]
MIDDLESBROUGH_SOURCE_MAJORITY = 8689


@pytest.fixture(autouse=True)
def _others_id(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the Others id for these tests, and put the old one back after each."""
    monkeypatch.setattr(payload_module, "OTHERS_PARTY_ID", OTHERS)


def _seat(
    votes: Sequence[tuple[int | None, int]],
    majorities: Mapping[str, int] | None,
    *,
    status: SeatStatus | None = None,
    elected: int | None = None,
) -> dict[str, Any]:
    """The payload entry of one seat, "Testham", with a vote row per ``votes`` item.

    ``elected`` is the party marked as the winner; by default the most votes wins.
    """
    payload = build_result_payload(
        [SeatRow(1, "Testham", None, None, None)],
        [
            Vote(
                seat_id=1,
                vote_total=total,
                party=None if party is None else Party(id=party, name=str(party)),
                elected=elected is not None and party == elected,
            )
            for party, total in votes
        ],
        election_year=2024,
        statuses=None if status is None else {1: status},
        source_majorities=majorities,
    )
    (seat,) = payload["seats"]
    return dict(seat)


def _keys(seat: Mapping[str, Any]) -> dict[str, Any]:
    return {key: seat[key] for key in ("m", "ru") if key in seat}


# ── Others as one total, with the source's majority ───────────────────────────


def test_the_runner_up_is_the_party_whose_votes_fit_the_majority() -> None:
    seat = _seat(LUTON_NORTH, {"Testham": 7510})
    assert _keys(seat) == {"m": 7510, "ru": CONSERVATIVE}
    # The party rows themselves are untouched.
    assert seat["p"] == [[1, 14677], [15, 8405], [2, 7167]]


def test_the_runner_up_is_one_of_the_others() -> None:
    assert _keys(_seat(SLOUGH, {"Testham": 3647})) == {"m": 3647, "ru": OTHERS}


def test_others_alone_against_the_winner_can_hold_the_runner_up() -> None:
    votes = [(LABOUR, 23969), (OTHERS, 12727)]
    assert _keys(_seat(votes, {"Testham": 15423})) == {"m": 15423, "ru": OTHERS}


def test_a_single_others_candidate_adds_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert _keys(_seat(SLOUGH, {"Testham": 14666 - 13468})) == {}
    assert capsys.readouterr().out == ""


def test_others_third_adds_nothing_even_with_a_wrong_source_majority(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert (
        _keys(_seat(MIDDLESBROUGH_2010, {"Testham": MIDDLESBROUGH_SOURCE_MAJORITY}))
        == {}
    )
    assert capsys.readouterr().out == ""


def test_others_winning_adds_nothing() -> None:
    votes = [(OTHERS, 15000), (LABOUR, 9000), (CONSERVATIVE, 7000)]
    assert _keys(_seat(votes, {"Testham": 2000})) == {}


def test_a_winner_without_the_most_votes_adds_nothing() -> None:
    seat = _seat(LUTON_NORTH, {"Testham": 7510}, elected=CONSERVATIVE)
    assert seat["w"] == CONSERVATIVE
    assert _keys(seat) == {}


@pytest.mark.parametrize(
    "majority",
    [
        1000,  # the runner-up would have more votes than all the Others together
        8000,  # ... or fewer than the next party
        15000,  # ... or fewer than none
    ],
)
def test_an_impossible_source_majority_warns_and_adds_nothing(
    majority: int, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _keys(_seat(SLOUGH, {"Testham": majority})) == {}
    printed = capsys.readouterr().out
    assert printed.startswith("WARNING: Testham (2024): ")
    assert printed.count("\n") == 1


def test_no_source_majority_adds_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert _keys(_seat(SLOUGH, {"Elsewhere": 3647})) == {}
    assert capsys.readouterr().out == ""


def test_an_export_that_gives_no_majorities_never_adds_the_keys() -> None:
    # Holyrood, US and forecast payloads, however their Others rows look.
    votes = [(LABOUR, 9000), (OTHERS, 4000), (None, 3000), (GREEN, 1000)]
    assert _keys(_seat(votes, None)) == {}
    assert _keys(_seat(votes, {})) == {"m": 5000, "ru": OTHERS}


# ── A vote row for each of the Others ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("next_party_votes", "expected"),
    [
        (3999, {"m": 5000, "ru": OTHERS}),
        (4000, {"m": 5000, "ru": OTHERS}),
        (4001, {"m": 4999, "ru": CONSERVATIVE}),
    ],
)
def test_several_others_rows_are_ranked_as_candidates(
    next_party_votes: int, expected: dict[str, int]
) -> None:
    votes = [
        (LABOUR, 9000),
        (OTHERS, 4000),
        (None, 3000),  # an independent counts as one of the Others
        (CONSERVATIVE, next_party_votes),
    ]
    # Their own votes are used even where there is a source majority.
    assert _keys(_seat(votes, {"Testham": 2500})) == expected


def test_several_others_rows_with_all_the_votes_in_one_add_nothing() -> None:
    votes = [(LABOUR, 9000), (OTHERS, 4000), (None, 0), (CONSERVATIVE, 1000)]
    assert _keys(_seat(votes, {})) == {}


# ── Uncalled seats ────────────────────────────────────────────────────────────


def test_an_uncalled_seat_adds_nothing() -> None:
    majorities = {"Testham": 3647}
    uncalled = _seat(SLOUGH, majorities, status=SeatStatus(1, called=False))
    assert _keys(uncalled) == {}
    called = _seat(SLOUGH, majorities, status=SeatStatus(1, called=True))
    assert _keys(called) == {"m": 3647, "ru": OTHERS}


# ── The source files ──────────────────────────────────────────────────────────


def test_a_source_seat_without_a_majority_is_left_out(tmp_path: Path) -> None:
    path = tmp_path / "source.json"
    source = {
        "A": {"seatInfo": {"majority": 0}},
        "B": {"seatInfo": {"majority": None}},
        "C": {"seatInfo": {}},
    }
    path.write_text(json.dumps(source), encoding="utf-8")
    assert load_source_majorities(path) == {"A": 0}


# Year -> seat -> its majority and its runner-up's party.
RUNNERS_UP: dict[int, dict[str, tuple[int, str]]] = {
    1992: {
        "Coventry South East": (1311, "conservative"),
        "Greenwich": (1357, "others"),
        "Woolwich": (2225, "others"),
    },
    1997: {
        "West Bromwich West": (15423, "others"),
    },
    2001: {
        "Birmingham, Sparkbrook and Small Heath": (16246, "libdems"),
        "Brentwood and Ongar": (2821, "others"),
        "Ealing, Southall": (13683, "conservative"),
    },
    2005: {
        "Barking": (8883, "conservative"),
        "Burnley": (5778, "libdems"),
        "Glasgow North East": (10134, "snp"),
        "Liverpool, West Derby": (15225, "libdems"),
        "Mansfield": (11365, "conservative"),
    },
    2010: {
        "Buckingham": (12529, "others"),
        "Mid Ulster": (15363, "dup"),
    },
    2019: {
        "East Devon": (6708, "others"),
        "Belfast West": (14672, "others"),
        "Beaconsfield": (15712, "others"),
    },
    2024: {
        "Belfast West": (15961, "others"),
        "Bethnal Green and Stepney": (1689, "others"),
        "Birmingham Hall Green and Moseley": (5656, "others"),
        "Bradford East": (6189, "others"),
        "Bradford West": (707, "others"),
        "Ilford South": (6894, "others"),
        "East Ham": (12863, "others"),
        "West Ham and Beckton": (9254, "others"),
        "Preston": (5291, "others"),
        "Holborn and St Pancras": (11572, "others"),
        "Luton North": (7510, "conservative"),
        "Luton South and South Bedfordshire": (6858, "conservative"),
        "Oldham West, Chadderton and Royton": (4976, "others"),
        "Oxford East": (14465, "green"),
        "Sheffield Brightside and Hillsborough": (11600, "green"),
        "Poplar and Limehouse": (12560, "green"),
        "Slough": (3647, "others"),
    },
}


@pytest.mark.parametrize("spec", ELECTION_SPECS, ids=lambda spec: str(spec.year))
def test_the_committed_sources_give_exactly_the_known_seats(
    spec: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = source_results_path(spec.name, INPUTS)
    assert path is not None
    source: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    keys = sorted({key for seat in source.values() for key in seat["partyInfo"]})
    parties = {key: Party(id=i, name=key) for i, key in enumerate(keys, start=1)}
    monkeypatch.setattr(payload_module, "OTHERS_PARTY_ID", parties["others"].id)
    payload = build_result_payload(
        [SeatRow(i, name, None, None, None) for i, name in enumerate(source)],
        [
            Vote(
                seat_id=i,
                vote_total=row["total"],
                party=parties[key],
                elected=key == seat["seatInfo"]["current"],
            )
            for i, seat in enumerate(source.values())
            for key, row in seat["partyInfo"].items()
        ],
        election_year=spec.year,
        source_majorities=load_source_majorities(path),
    )
    assert len(payload["seats"]) == len(source)
    found = {
        seat["n"]: (seat["m"], keys[seat["ru"] - 1])
        for seat in payload["seats"]
        if "m" in seat or "ru" in seat
    }
    assert found == RUNNERS_UP.get(spec.year, {})
    assert capsys.readouterr().out == ""


def test_the_known_seats_number_34() -> None:
    assert sum(len(seats) for seats in RUNNERS_UP.values()) == 34


# ── The export, with by-elections ─────────────────────────────────────────────


class _Page:
    """A 2024 election with two Slough-like seats, ready to export with by-elections."""

    def __init__(self, db: Database, tmp_path: Path) -> None:
        self.db = db
        self.sources = tmp_path / "sources"
        self.root = tmp_path / "page"
        # The changed-boundaries entry, exported on every run, is on map 2.
        db.add_map("UK Constituencies pre 2019")
        self.map_id = db.add_map("UK Constituencies post 2022").id
        region = db.add_region(self.map_id, "London")
        self.parties = {
            name: db.add_party(name).id
            for name in ("Labour", "Conservative", "Green", "Others")
        }
        set_others_party_id(self.parties["Others"])
        self.seats = {
            name: db.add_seat(self.map_id, name, region_id=region.id).id
            for name in ("Alpha", "Bravo")
        }
        self.general_id = db.add_election(
            self.map_id, 2024, "2024 General Election", ElectionType.uk_general
        ).id
        for name in self.seats:
            self._add_votes(
                self.general_id,
                name,
                [("Labour", 14666), ("Others", 13468), ("Conservative", 7457)],
            )
        self.sources.mkdir()
        for filename in ("650map_new.json", "2019election_new.json"):
            (self.sources / filename).write_text("{}", encoding="utf-8")
        (self.sources / "2024election.json").write_text(
            json.dumps({name: {"seatInfo": {"majority": 3647}} for name in self.seats}),
            encoding="utf-8",
        )

    def _add_votes(
        self, election_id: int, seat: str, votes: list[tuple[str, int]]
    ) -> None:
        for party, total in votes:
            self.db.add_vote(
                election_id,
                self.seats[seat],
                party_id=self.parties[party],
                vote_total=total,
            )

    def add_by_election(
        self, year: int, seat: str, votes: list[tuple[str, int]]
    ) -> None:
        election = self.db.add_election(
            self.map_id,
            year,
            f"{year} {seat} by-election",
            ElectionType.by_election,
            parent_election_id=self.general_id,
        )
        self._add_votes(election.id, seat, votes)

    def add_forecast(self, votes: list[tuple[str, int]]) -> None:
        election = self.db.add_election(
            self.map_id, 2026, "UNS 2026-06-01", ElectionType.model_uns
        )
        self._add_votes(election.id, "Alpha", votes)

    def export(self, *, dry_run: bool = False, output_file: Path | None = None) -> None:
        args = argparse.Namespace(
            dry_run=dry_run, output_file=output_file, legacy_files_dir=self.sources
        )
        with self.db.session() as session:
            export_pages(
                session=session,
                elections=list(
                    session.scalars(select(Election).options(joinedload(Election.map)))
                ),
                page_roots={"electionmaps": self.root},
                args=args,
                manifest_parties=[],
                manifest_regions_by_map_id={},
                has_electorate=True,
                single_election_mode=output_file is not None,
            )

    def keys(self, filename: str) -> dict[str, dict[str, Any]]:
        """Each seat's ``m`` and ``ru`` in an exported results file."""
        path = self.root / "results" / filename
        seats = json.loads(path.read_text(encoding="utf-8"))["seats"]
        return {seat["n"]: _keys(seat) for seat in seats}


@pytest.fixture
def page(db: Database, tmp_path: Path) -> _Page:
    return _Page(db, tmp_path)


def test_a_by_election_removes_the_old_majority_and_runner_up(page: _Page) -> None:
    page.add_by_election(2025, "Alpha", [("Green", 9000), ("Labour", 8000)])
    page.export()
    published = {"m": 3647, "ru": page.parties["Others"]}
    assert page.keys("uk-general-2024.json") == {"Alpha": published, "Bravo": published}
    assert page.keys("current-parliament.json") == {"Alpha": {}, "Bravo": published}


def test_a_by_election_brings_its_own_majority_and_runner_up(page: _Page) -> None:
    page.add_by_election(
        2025,
        "Alpha",
        [("Green", 9000), ("Others", 3000), ("Others", 2500), ("Labour", 4000)],
    )
    page.add_by_election(
        2025, "Bravo", [("Green", 9000), ("Others", 3000), ("Others", 2500)]
    )
    page.export()
    assert page.keys("current-parliament.json") == {
        "Alpha": {"m": 5000, "ru": page.parties["Labour"]},
        "Bravo": {"m": 6000, "ru": page.parties["Others"]},
    }


def test_a_later_by_election_drops_an_earlier_ones_pair(page: _Page) -> None:
    page.add_by_election(
        2025, "Alpha", [("Green", 9000), ("Others", 3000), ("Others", 2500)]
    )
    page.add_by_election(2026, "Alpha", [("Labour", 9000), ("Green", 8000)])
    page.export()
    assert page.keys("current-parliament.json")["Alpha"] == {}


def test_a_forecast_never_gets_the_keys(page: _Page) -> None:
    # The rows that give a by-election its own pair.
    page.add_forecast(
        [("Green", 9000), ("Others", 3000), ("Others", 2500), ("Labour", 4000)]
    )
    page.export()
    assert page.keys("prediction-simulation.json") == {"Alpha": {}}


def test_a_missing_source_file_stops_the_export_before_any_write(
    page: _Page, capsys: pytest.CaptureFixture[str]
) -> None:
    source = page.sources / "2024election.json"
    source.unlink()
    with pytest.raises(FileNotFoundError, match="nothing was written") as raised:
        page.export()
    assert f"source results {source} (needed by '2024 General Election')" in str(
        raised.value
    )
    assert not page.root.exists()

    # A dry run says so and carries on.
    page.export(dry_run=True)
    printed = capsys.readouterr().out
    missing = (
        f"Missing (a real export would fail): source results {source} "
        "(needed by '2024 General Election')"
    )
    assert printed.count(missing) == 1
    assert "uk-general-2024.json (2 seats)" in printed


def test_a_missing_source_file_is_reported_with_output_file_too(
    page: _Page, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = page.sources / "2024election.json"
    source.unlink()
    output_file = tmp_path / "one.json"

    page.export(dry_run=True, output_file=output_file)
    printed = capsys.readouterr().out
    missing = (
        f"Missing (a real export would fail): source results {source} "
        "(needed by '2024 General Election')"
    )
    assert printed.count(missing) == 1
    assert "Would write single result payload" in printed

    with pytest.raises(FileNotFoundError, match=r"2024election\.json"):
        page.export(output_file=output_file)
    assert not output_file.exists()
