"""Tests for the swings and list seat order that prediction files carry.

``forecast-swings.json`` holds made-up elections with the prediction the model functions
make of them. ``test_the_page_fixture_is_the_models_own`` recomputes every prediction
here, and electionmapslogic/tests/predict-forecast.test.js loads each one in the
prediction page and expects the same seats. Its ``oldLink`` is a link the page made
of the prediction before links held swings, with the winners it gave then.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Any

import pytest

from core.schema import Region
from export.forecast_swings import (
    CONSTITUENCY_BALLOT,
    LIST_BALLOT,
    add_swings,
    stored_swings,
    swings_block,
)
from models.holyrood import run_holyrood_uns_model as hmod
from models.support.seat_names import is_list_seat
from models.support.uncertainty import load_uncertainty_config
from models.westminster import run_uns_model
from tests.data_guard import REPO_ROOT

FIXTURE = REPO_ROOT / "electionmapslogic/tests/fixtures/forecast-swings.json"
OTHERS = 15

Rows = list[dict[str, Any]]


def _by_id(shares: dict[str, float]) -> dict[int, float]:
    return {int(party): float(share) for party, share in shares.items()}


def _shares(rows: list[dict[int, float]]) -> dict[int, float]:
    totals: dict[int, float] = defaultdict(float)
    for row in rows:
        for party, votes in row.items():
            totals[party] += votes
    size = sum(totals.values())
    return {party: votes / size * 100 for party, votes in totals.items()}


def westminster_prediction(case: dict[str, Any]) -> dict[str, Any]:
    """The prediction file of one case's baseline seats and regional poll shares."""
    seats = case["baseline"]["seats"]
    votes: dict[int, dict[int, float]] = {}
    for number, seat in enumerate(seats):
        votes[number] = defaultdict(float)
        for party, total in seat["p"]:
            votes[number][run_uns_model.PARTY_ID_ALIASES.get(party, party)] += total
    regions: dict[int, int | None] = {
        number: seat["r"] for number, seat in enumerate(seats)
    }
    region_shares = {
        region: _shares([votes[n] for n in votes if regions[n] == region])
        for region in {seat["r"] for seat in seats}
    }
    national = _shares(list(votes.values()))
    polls: dict[tuple[int | None, int], float] = defaultdict(float)
    for region, shares in case["polls"].items():
        polls |= {(int(region), party): s for party, s in _by_id(shares).items()}
    universe, swings, _rows = run_uns_model.compute_region_diffs(
        [
            run_uns_model.SeatRef(n, seat["r"], seat["n"])
            for n, seat in enumerate(seats)
        ],
        {row["id"]: Region(id=row["id"], name=row["name"]) for row in case["regions"]},
        {},
        national,
        polls,
        defaultdict(float, dict.fromkeys(polls, 1.0)),
        national,
        region_shares,
    )
    projected, _winners = run_uns_model.project_seat_votes(
        votes,
        regions,
        universe,
        swings,
        {},
        baseline_region_shares=region_shares,
        config=load_uncertainty_config(),
    )
    payload = hmod.build_result_payload(
        projected, [], {n: seat["n"] for n, seat in enumerate(seats)}, regions
    )
    add_swings(payload, swings_block({CONSTITUENCY_BALLOT: swings}))
    return payload


def _holyrood_baseline(case: dict[str, Any]) -> hmod.HolyroodBaseline:
    seats = [
        hmod.SeatRef(number, seat["r"], seat["n"])
        for number, seat in enumerate(case["baseline"]["seats"])
    ]
    votes = {
        number: {party: float(total) for party, total in seat["p"]}
        for number, seat in enumerate(case["baseline"]["seats"])
    }
    list_seats = [seat for seat in seats if is_list_seat(seat.seat_name)]
    list_ids = {seat.id for seat in list_seats}
    return hmod.HolyroodBaseline(
        constituency_votes={n: row for n, row in votes.items() if n not in list_ids},
        list_votes={
            seat.region_id: votes[seat.id]
            for seat in list_seats
            if seat.region_id is not None
        },
        list_seats_by_region=hmod.group_list_seats_by_region(list_seats),
        seats=seats,
        party_names={},
        others_party_ids={OTHERS},
        list_winners={
            seat.id: case["baseline"]["seats"][seat.id]["w"] for seat in list_seats
        },
    )


def holyrood_prediction(case: dict[str, Any]) -> dict[str, Any]:
    """The prediction file of one case's baseline seats and Scotland-wide polls."""
    baseline = _holyrood_baseline(case)
    regions = set(baseline.list_votes)
    polls = {ballot: _by_id(shares) for ballot, shares in case["polls"].items()}
    swings = hmod.compute_holyrood_swings(
        _shares(list(baseline.constituency_votes.values())),
        polls[CONSTITUENCY_BALLOT],
        regions,
    )
    list_swings = hmod.compute_holyrood_swings(
        _shares(list(baseline.list_votes.values())), polls[LIST_BALLOT], regions
    )
    constituencies = hmod.project_constituency_seats(
        baseline.constituency_votes,
        swings,
        baseline.region_by_seat_id,
        others_party_ids=baseline.others_party_ids,
        config=hmod.load_holyrood_uncertainty_config(),
    )
    lists = hmod.project_list_seats(
        baseline.list_votes,
        hmod.collect_constituency_wins(constituencies, baseline.region_by_seat_id),
        baseline.list_seats_by_region,
        list_swings,
        others_party_ids=baseline.others_party_ids,
    )
    payload = hmod.build_result_payload(
        constituencies,
        hmod.keep_held_list_seats(lists, baseline),
        {seat.id: seat.seat_name for seat in baseline.seats},
        baseline.region_by_seat_id,
    )
    add_swings(
        payload, swings_block({CONSTITUENCY_BALLOT: swings, LIST_BALLOT: list_swings})
    )
    return payload


PREDICTIONS = {"westminster": westminster_prediction, "holyrood": holyrood_prediction}


@pytest.mark.parametrize("parliament", PREDICTIONS)
def test_the_page_fixture_is_the_models_own(parliament: str) -> None:
    case = json.loads(FIXTURE.read_text(encoding="utf-8"))[parliament]
    committed = case["prediction"]

    prediction = PREDICTIONS[parliament](case)

    assert prediction["seats"] == committed["seats"]
    assert prediction["swings"].keys() == committed["swings"].keys()
    for ballot, regions in prediction["swings"].items():
        assert regions.keys() == committed["swings"][ballot].keys()
        for region, row in regions.items():
            assert row == pytest.approx(committed["swings"][ballot][region], abs=1e-9)


def test_the_page_fixture_has_the_hard_cases() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))

    for parliament in PREDICTIONS:
        case = fixture[parliament]
        for ballot, regions in case["prediction"]["swings"].items():
            # From a fall of 40% every seat loses the same fraction of its share.
            assert any(
                swings.get(str(party), 0.0) < -0.4 * share < -2
                for region, swings in regions.items()
                for party, share in _shares(
                    [
                        dict(seat["p"])
                        for seat in case["baseline"]["seats"]
                        if str(seat["r"]) == region
                        and is_list_seat(seat["n"]) == (ballot == LIST_BALLOT)
                    ]
                ).items()
            ), (parliament, ballot)
            # The polls do not add up to 100, so neither do the swings to 0.
            assert any(abs(sum(row.values())) > 1 for row in regions.values())
        # A party was clamped: it has votes in a seat's baseline and none in its forecast.
        forecast = {s["n"]: dict(s["p"]) for s in case["prediction"]["seats"]}
        assert any(
            votes > 100 and forecast[seat["n"]].get(party, 0) == 0
            for seat in case["baseline"]["seats"]
            for party, votes in seat["p"]
        )


# ── The stored error budget ───────────────────────────────────────────────────


def test_swings_come_from_every_region_of_a_stored_run() -> None:
    regions: dict[str, object] = {
        "2": {"budget": {"15": {"swing": -0.123456789012}, "1": {"swing": 3}}},
        "11": {"budget": {"1": {"swing": 0.0}}},
    }

    assert stored_swings(regions) == {
        "constituency": {"2": {"1": 3.0, "15": -0.123456789012}, "11": {"1": 0.0}}
    }


@pytest.mark.parametrize(
    "missing", [{"parties": {}}, {"budget": {}}, {"budget": {"1": {}}}, None]
)
def test_a_region_without_swings_publishes_none(missing: object) -> None:
    assert stored_swings({"1": {"budget": {"1": {"swing": 1.0}}}, "2": missing}) is None


def test_a_run_without_region_detail_has_no_swings_and_an_unchanged_payload() -> None:
    payload: dict[str, object] = {"schema": "pf-results-v4", "seats": []}

    add_swings(payload, stored_swings(None))

    assert payload == {"schema": "pf-results-v4", "seats": []}


# ── The order of list seats ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("held", "won", "expected"),
    [
        pytest.param([1, 2, 3, 1], [1, 1, 2, 3], [1, 2, 3, 1], id="no change"),
        pytest.param([1, 2, 3, 1], [4, 1, 2, 4], [1, 2, 4, 4], id="gains"),
        pytest.param([1, 1, 1, 2], [2, 3, 1, 4], [1, 3, 4, 2], id="losses"),
        pytest.param([1, 1, 1, 1], [2, 3, 2, 4], [2, 3, 2, 4], id="all new"),
        pytest.param([None] * 4, [2, 3, 1, 4], [2, 3, 1, 4], id="no holders known"),
    ],
)
def test_parties_keep_the_list_seats_they_hold(
    held: list[int | None], won: list[int], expected: list[int]
) -> None:
    # A second region, whose holders must not be mixed up with the first's.
    winners = {10: won, 20: [5, 6, 5, 6]}
    holders: dict[int, Sequence[int | None]] = {10: held, 20: [6, 6, 6, 1]}
    list_seats = {
        region: [
            hmod.SeatRef(region + n, region, f"R{region} List {n + 1}")
            for n in range(4)
        ]
        for region in winners
    }
    baseline = hmod.HolyroodBaseline(
        constituency_votes={},
        list_votes={},
        list_seats_by_region=list_seats,
        seats=[seat for seats in list_seats.values() for seat in seats],
        party_names={},
        others_party_ids=set(),
        list_winners={
            region + n: party
            for region, parties in holders.items()
            for n, party in enumerate(parties)
            if party is not None
        },
    )
    rows: Rows = [
        {"seat_id": region + n, "party_id": p, "vote_total": p, "elected": p == winner}
        for region, parties in winners.items()
        for n, winner in enumerate(parties)
        for p in range(1, 7)
    ]

    placed = hmod.keep_held_list_seats(rows, baseline)

    by_seat = {row["seat_id"]: row["party_id"] for row in placed if row["elected"]}
    assert [by_seat[10 + n] for n in range(4)] == expected
    assert [by_seat[20 + n] for n in range(4)] == [6, 6, 5, 5]
    assert Counter(expected) == Counter(won)
    # Only the winners move.
    assert [row | {"elected": None} for row in placed] == [
        row | {"elected": None} for row in rows
    ]
