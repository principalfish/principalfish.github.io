"""Tests for ``models.support.swing``, and that every user of the rule takes it there.

The caller tests use a proportional fraction well away from 0, where the flat, blended
and proportional rules all give different answers.
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter
from typing import Any

import numpy as np
import pytest

from console.shared.uncertainty.explorer_data import seat_decomposition
from models.holyrood.run_holyrood_uns_model import (
    SeatRef,
    collect_constituency_wins,
    load_holyrood_uncertainty_config,
    project_constituency_seats,
    project_list_seats,
)
from models.support.calibration import (
    ElectionVotes,
    PairCells,
    SwingCell,
    SwingTypeCase,
    SwingTypeSpreads,
    build_pair_cells,
    fit_pair,
    predicted_shares,
)
from models.support.monte_carlo import (
    ErrorDraws,
    project_seats_vectorised,
    run_simulations,
)
from models.support.simulation_replay import replay_simulation
from models.support.swing import (
    FloatArray,
    fall_fraction,
    proportional_fraction,
    proportional_swing,
    proportional_swing_where,
    share_after_swing,
    swing_beyond_flat,
    swing_type_spread,
    total_fraction,
)
from models.support.uncertainty import UncertaintyConfig, load_uncertainty_config
from models.westminster import run_uns_model
from models.westminster.westminster_validation import (
    HistoricalPair,
    _conditional_draws,
    historical_validation,
)
from tests.data_guard import REPO_ROOT
from tests.test_monte_carlo import WORLD, world_config

FRACTION = 0.6
START, FULL = 0.1, 0.4

# Every fall is lost evenly across a region's seats, whatever its size.
FALL_RULE_OFF = UncertaintyConfig(
    proportional_fall_start=1.0, proportional_fall_full=2.0
)

# A party on 40% in a seat and 25% in its region, falling 10 points there: flat, it
# falls 10 to 30; in proportion, 16 to 24; at 0.6, 13.6 to 26.4.
SEAT, REGION, SWING = 40.0, 25.0, -10.0


def _to_percent(raw: FloatArray) -> FloatArray:
    clamped = np.maximum(raw, 0.0)
    shares: FloatArray = clamped / clamped.sum(axis=-1, keepdims=True) * 100.0
    return shares


# ── The rule ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("fraction", "share"), [(0.0, 30.0), (1.0, 24.0), (FRACTION, 26.4)]
)
def test_fraction_runs_from_flat_to_proportional(fraction: float, share: float) -> None:
    proportional = proportional_swing(SEAT, REGION, SWING)

    assert proportional == -16.0
    assert share_after_swing(SEAT, SWING, proportional, fraction) == pytest.approx(
        share
    )
    assert swing_beyond_flat(SWING, proportional, fraction) == pytest.approx(
        share - 30.0
    )


def test_fraction_zero_is_the_flat_swing_to_the_last_bit() -> None:
    rng = np.random.default_rng(4)
    seat, region, swing = rng.uniform(1, 60, (3, 500))

    share = share_after_swing(seat, swing, proportional_swing(seat, region, swing), 0.0)

    assert (share == seat + swing).all()


def test_arrays_match_floats_with_one_fraction_per_simulation() -> None:
    seat = np.array([[40.0, 10.0], [5.0, 60.0]])
    region = np.array([[25.0, 30.0], [25.0, 30.0]])
    swing = np.array([[-10.0, 4.0], [-10.0, 4.0]])
    before = seat.copy()
    fractions = np.array([-0.2, 0.0, FRACTION])

    shares = share_after_swing(
        seat, swing, proportional_swing(seat, region, swing), fractions[:, None, None]
    )

    assert shares.shape == (3, 2, 2)
    assert (seat == before).all()
    for (s, n, k), share in np.ndenumerate(shares):
        base, move = float(seat[n, k]), float(swing[n, k])
        proportional = proportional_swing(base, float(region[n, k]), move)
        assert share == share_after_swing(base, move, proportional, float(fractions[s]))


def test_a_party_the_rule_does_not_apply_to_stays_flat() -> None:
    swing = proportional_swing_where(
        np.array([True, False, False]),
        np.array([SEAT, SEAT, SEAT]),
        np.array([REGION, REGION, 0.0]),
        np.array([SWING, SWING, SWING]),
    )

    assert swing.tolist() == [-16.0, SWING, SWING]


@pytest.mark.parametrize(
    ("fall", "fraction"), [(0.0, 0.0), (0.1, 0.0), (0.25, 0.5), (0.4, 1.0), (0.6, 1.0)]
)
def test_fraction_grows_with_the_size_of_the_fall(fall: float, fraction: float) -> None:
    baseline = np.array([REGION])
    lost = fall_fraction(np.array([True]), baseline, -fall * baseline)

    assert lost == pytest.approx(fall)
    assert proportional_fraction(lost, START, FULL) == pytest.approx(fraction)
    assert proportional_fraction(lost, 1.0, 2.0) == 0.0


def test_a_rise_is_flat_and_a_fall_cannot_pass_the_whole_share() -> None:
    # The last two cells are outside the rule; one has no regional baseline.
    applies = np.array([True, True, True, False, False])
    baseline = np.array([10.0, 10.0, 10.0, 10.0, 0.0])
    swing = np.array([20.0, 0.0, -30.0, -5.0, -5.0])

    fall = fall_fraction(applies, baseline, swing)

    assert fall.tolist() == [0.0, 0.0, 1.0, 0.0, 0.0]
    assert proportional_fraction(fall, START, FULL).tolist() == [0, 0, 1, 0, 0]


@pytest.mark.parametrize("fall", [0.0, START, FULL])
def test_the_share_has_no_jump(fall: float) -> None:
    """Either side of no swing, and of both thresholds, the shares meet."""
    step = 1e-9
    swing = -REGION * np.array([fall - step, fall + step])
    seat, region = np.full(2, SEAT), np.full(2, REGION)
    fraction = proportional_fraction(
        fall_fraction(np.array([True, True]), region, swing), START, FULL
    )

    before, after = share_after_swing(
        seat, swing, proportional_swing(seat, region, swing), fraction
    )

    assert abs(after - before) < 1e-6


# ── Every caller ──────────────────────────────────────────────────────────────


def test_central_projection() -> None:
    votes = {1: {1: 40_000_000.0, 2: 60_000_000.0}}

    projected, _ = run_uns_model.project_seat_votes(
        votes,
        {1: 9},
        {1, 2},
        {9: {1: -7.0, 2: 5.0}},
        {},
        baseline_region_shares={9: {1: REGION, 2: 75.0}},
        config=UncertaintyConfig(),
    )

    # Party 1 loses 28% of its regional share, so the fraction is 0.6 and it falls
    # 7 + 0.6 x (11.2 - 7) = 9.52 to 30.48. Party 2 rises flat to 65.
    assert {row["party_id"]: row["vote_total"] for row in projected} == {
        1: round(30.48 / 95.48 * 1e8),
        2: round(65 / 95.48 * 1e8),
    }


# The site's Westminster prediction page has its own copy of the rule in JavaScript. The
# fixture holds seats, whole-point regional swings and the vote counts they give;
# electionmapslogic/tests/predict.test.js projects the same seats.
PAGE_FIXTURE = (
    REPO_ROOT / "electionmapslogic/tests/fixtures/westminster-swing-rule.json"
)
# The same for Holyrood's page, with a second ballot of regional list seats.
HOLYROOD_PAGE_FIXTURE = (
    REPO_ROOT / "electionmapslogic/tests/fixtures/holyrood-swing-rule.json"
)
# The hand-edited source of each page's manifest, and the generated file the page reads.
MANIFEST_NAMES = ("map-modes-shell.json", "map-modes.json")


def _project_page_fixture(fixture: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Each fixture seat's projected votes by party key, parties on 0 left out."""
    seats = fixture["seats"]
    regions = {key: number for number, key in enumerate(fixture["swings"], start=1)}
    keys = sorted({key for seat in seats for key in seat["votes"]} - {"others"})
    # The catch-all party must have its real id, which the rule keeps flat.
    others = next(iter(run_uns_model.PARTY_ID_ALIASES.values()))
    party_ids = {key: others + number for number, key in enumerate(keys, start=1)}
    party_ids["others"] = others
    totals: dict[int, Counter[int]] = {region: Counter() for region in regions.values()}
    for seat in seats:
        for key, votes in seat["votes"].items():
            totals[regions[seat["region"]]][party_ids[key]] += votes

    projected, _ = run_uns_model.project_seat_votes(
        {
            number: {party_ids[key]: float(v) for key, v in seat["votes"].items()}
            for number, seat in enumerate(seats)
        },
        {number: regions[seat["region"]] for number, seat in enumerate(seats)},
        set(party_ids.values()),
        {
            # Others take what the named parties' swings leave over, as on the page.
            regions[region]: {
                **{party_ids[key]: float(swing) for key, swing in swings.items()},
                others: -float(sum(swings.values())),
            }
            for region, swings in fixture["swings"].items()
        },
        {},
        baseline_region_shares={
            region: {
                party: votes / counts.total() * 100 for party, votes in counts.items()
            }
            for region, counts in totals.items()
        },
        config=load_uncertainty_config(),
    )

    key_by_id = {number: key for key, number in party_ids.items()}
    result: dict[str, dict[str, int]] = {seat["seat"]: {} for seat in seats}
    for row in projected:
        if row["vote_total"]:
            votes_by_key = result[seats[row["seat_id"]]["seat"]]
            votes_by_key[key_by_id[row["party_id"]]] = row["vote_total"]
    return result


def test_prediction_page_fixture() -> None:
    fixture = json.loads(PAGE_FIXTURE.read_text(encoding="utf-8"))

    projected = _project_page_fixture(fixture)

    assert projected == {seat["seat"]: seat["projected"] for seat in fixture["seats"]}


def _project_holyrood_page_fixture(
    fixture: dict[str, Any],
) -> tuple[dict[str, dict[str, int]], dict[str, dict[str, int]], dict[str, list[str]]]:
    """Votes by constituency, list votes by region and list winners by region.

    Votes are whole numbers by party key, with parties on 0 left out. Winners are in
    list seat order.
    """
    seats, lists = fixture["constituencies"], fixture["lists"]
    regions = {row["region"]: number for number, row in enumerate(lists, start=1)}
    key_by_id = dict(
        enumerate(sorted({key for row in [*seats, *lists] for key in row["votes"]}))
    )
    party_ids = {key: number for number, key in key_by_id.items()}
    others = party_ids["others"]

    def by_party(votes: dict[str, int]) -> dict[int, float]:
        return {party_ids[key]: float(total) for key, total in votes.items()}

    def swings(ballot: str) -> dict[int, dict[int, float]]:
        # Others take what the named parties' swings leave over, as on the page.
        return {
            regions[region]: {**by_party(named), others: -float(sum(named.values()))}
            for region, named in fixture["swings"][ballot].items()
        }

    def whole_votes(rows: list[dict[str, Any]]) -> dict[str, int]:
        return {
            key_by_id[row["party_id"]]: round(row["vote_total"])
            for row in rows
            if round(row["vote_total"])
        }

    region_by_seat: dict[int, int | None] = {
        number: regions[seat["region"]] for number, seat in enumerate(seats)
    }
    constituency_rows = project_constituency_seats(
        {number: by_party(seat["votes"]) for number, seat in enumerate(seats)},
        swings("constituency"),
        region_by_seat,
        others_party_ids={others},
        config=load_holyrood_uncertainty_config(),
    )
    list_seats = {
        regions[row["region"]]: [
            SeatRef(
                id=regions[row["region"]] * 100 + number,
                region_id=regions[row["region"]],
                seat_name=f"{row['name']} List {number}",
            )
            for number in range(1, len(row["baselineWinners"]) + 1)
        ]
        for row in lists
    }
    list_rows = project_list_seats(
        {regions[row["region"]]: by_party(row["votes"]) for row in lists},
        collect_constituency_wins(constituency_rows, region_by_seat),
        list_seats,
        swings("list"),
        others_party_ids={others},
    )

    constituency_votes = {
        seat["seat"]: whole_votes(
            [row for row in constituency_rows if row["seat_id"] == number]
        )
        for number, seat in enumerate(seats)
    }
    list_votes = {
        region: whole_votes(
            [row for row in list_rows if row["seat_id"] == list_seats[number][0].id]
        )
        for region, number in regions.items()
    }
    winner_by_seat = {
        row["seat_id"]: key_by_id[row["party_id"]]
        for row in list_rows
        if row["elected"]
    }
    winners = {
        region: [winner_by_seat[seat.id] for seat in list_seats[number]]
        for region, number in regions.items()
    }
    return constituency_votes, list_votes, winners


def test_holyrood_prediction_page_fixture() -> None:
    fixture = json.loads(HOLYROOD_PAGE_FIXTURE.read_text(encoding="utf-8"))

    constituency_votes, list_votes, winners = _project_holyrood_page_fixture(fixture)

    lists = {row["region"]: row for row in fixture["lists"]}
    assert constituency_votes == {
        seat["seat"]: seat["projected"] for seat in fixture["constituencies"]
    }
    assert list_votes == {region: row["projected"] for region, row in lists.items()}
    assert winners == {region: row["winners"] for region, row in lists.items()}
    # The page must be tested on a list result that changes.
    assert any(
        Counter(row["winners"]) != Counter(row["baselineWinners"])
        for row in lists.values()
    )


def _predict_settings(page: str, name: str) -> dict[str, dict[str, Any]]:
    """Each parliament's prediction-page settings in one of a page's manifest files."""
    manifest = json.loads((REPO_ROOT / page / "data" / name).read_text("utf-8"))
    return {
        parliament: features["predict"]
        for parliament, features in manifest["parliamentFeatures"].items()
        if features.get("predict")
    }


def _page_swing_rules(name: str) -> dict[str, dict[str, float]]:
    """The swing rule of every prediction page that has one, on both sites."""
    settings = {
        **_predict_settings("electionmaps", name),
        **_predict_settings("uselectionmaps", name),
    }
    return {
        parliament: predict["swingRule"]
        for parliament, predict in settings.items()
        if predict.get("swingRule")
    }


@pytest.mark.parametrize("name", MANIFEST_NAMES)
def test_prediction_page_thresholds(name: str) -> None:
    configs = {
        "westminster": load_uncertainty_config(),
        "holyrood": load_holyrood_uncertainty_config(),
    }
    rules = _page_swing_rules(name)

    assert "westminster" in rules
    for parliament, rule in rules.items():
        assert rule == {
            "proportionalFallStart": configs[parliament].proportional_fall_start,
            "proportionalFallFull": configs[parliament].proportional_fall_full,
        }, parliament


def test_only_the_uk_prediction_pages_have_the_rule() -> None:
    # The US pages move every seat flat.
    assert _page_swing_rules("map-modes-shell.json").keys() == {
        "westminster",
        "holyrood",
    }
    # The generated file gains Holyrood's rule only when it is next exported.
    assert _page_swing_rules("map-modes.json").keys() <= {"westminster", "holyrood"}


def test_simulation() -> None:
    inputs = WORLD.inputs()
    config = UncertaintyConfig()
    region = inputs.seat_region
    # Errors that send every party in turn down by half its regional share.
    national = np.stack(
        [
            np.where(np.arange(inputs.party_count) == k, -0.5, 0.1)
            * inputs.region_baseline
            for k in range(inputs.party_count)
        ]
    )
    errors = dataclasses.replace(
        ErrorDraws.zeros(inputs, inputs.party_count), national_by_region=national
    )
    swing = (inputs.region_swing + national)[:, region]
    seat_region_baseline = inputs.region_baseline[region]
    raw = share_after_swing(
        inputs.seat_baseline,
        swing,
        proportional_swing_where(
            seat_region_baseline > 0, inputs.seat_baseline, seat_region_baseline, swing
        ),
        proportional_fraction(
            fall_fraction(seat_region_baseline > 0, seat_region_baseline, swing),
            START,
            FULL,
        ),
    )

    share = project_seats_vectorised(inputs, errors, config).share

    assert share == pytest.approx(_to_percent(raw), abs=1e-10)
    flat = project_seats_vectorised(inputs, errors, FALL_RULE_OFF).share
    assert abs(share - flat).max() > 0.5


def test_the_spread_follows_the_direction_of_the_swing() -> None:
    swing = np.array([-4.0, 4.0, 0.0, -4.0])
    applies = np.array([True, True, True, False])

    assert swing_type_spread(applies, swing, 0.6, 0.3).tolist() == [0.6, 0.3, 0.3, 0.0]


def test_the_total_fraction_is_clamped() -> None:
    rule, random = np.array([0.5, 0.0, 1.0]), np.array([0.25, -0.75, 0.75])

    assert total_fraction(rule, random).tolist() == [0.75, -0.25, 1.5]


def test_simulation_swing_type() -> None:
    inputs = WORLD.inputs()
    # Two SDs of 0.3 for every party, whichever way it moves.
    errors = dataclasses.replace(
        ErrorDraws.zeros(inputs), swing_type=np.full((1, inputs.party_count), 2.0)
    )
    config = dataclasses.replace(
        FALL_RULE_OFF, sigma_lambda_fall=0.3, sigma_lambda_rise=0.3
    )
    region = inputs.seat_region
    raw = share_after_swing(
        inputs.seat_baseline,
        inputs.region_swing[region],
        proportional_swing_where(
            inputs.region_proportional[region],
            inputs.seat_baseline,
            inputs.region_baseline[region],
            inputs.region_swing[region],
        ),
        FRACTION,
    )

    share = project_seats_vectorised(inputs, errors, config).share[0]

    assert share == pytest.approx(_to_percent(raw), abs=1e-10)
    flat = _to_percent(inputs.seat_baseline + inputs.region_swing[region])
    assert abs(share - flat).max() > 0.5


def _pair() -> tuple[PairCells, ElectionVotes]:
    """Two seats, 70/30 and 10/90, in a region where party 1 falls from 40% to 25%."""
    regions = {1: 9, 2: 9}
    earlier = ElectionVotes(
        "E0", {1: {1: 700.0, 2: 300.0}, 2: {1: 100.0, 2: 900.0}}, regions
    )
    later = ElectionVotes(
        "E1", {1: {1: 400.0, 2: 600.0}, 2: {1: 100.0, 2: 900.0}}, regions
    )
    cells = build_pair_cells(
        earlier,
        later,
        excluded_seats=(),
        additive_party_ids=(),
        min_regional_share=1.0,
    )
    return cells, later


def _pair_shares(fraction: FloatArray | float) -> list[FloatArray]:
    """Each :func:`_pair` seat's shares from the shared rule, before clamping."""
    region, swing = np.array([40.0, 60.0]), np.array([-15.0, 15.0])
    return [
        share_after_swing(
            seat, swing, proportional_swing(seat, region, swing), fraction
        )
        for seat in (np.array([70.0, 30.0]), np.array([10.0, 90.0]))
    ]


def test_calibration_prediction() -> None:
    cells, _later = _pair()

    for seat, raw in zip(cells.seats, _pair_shares(FRACTION), strict=True):
        assert predicted_shares(seat, FRACTION) == pytest.approx(_to_percent(raw))


def test_calibration_cell() -> None:
    cell = SwingCell(
        seat_id=1,
        party_id=1,
        region_id=1,
        p0=SEAT,
        p1=0.0,
        region0=REGION,
        region1=REGION + SWING,
    )

    assert cell.proportional == proportional_swing(SEAT, REGION, SWING)
    assert cell.swing_beyond_flat(FRACTION) == swing_beyond_flat(
        SWING, cell.proportional, FRACTION
    )


def test_historical_validation() -> None:
    cells, later = _pair()
    config = FALL_RULE_OFF
    pair = HistoricalPair(fit_pair("x", "E0", "E1", cells, config), cells, later, "")
    count = 200

    # With no seat noise the winners depend on the drawn fractions alone.
    totals, probabilities, _actual, _central = _conditional_draws(
        pair,
        config,
        0.0,
        SwingTypeSpreads(fall=3.0, rise=1.0),
        count,
        np.random.default_rng(5),
        shared_draw=True,
    )

    # Party 1 falls and party 2 rises.
    draws = np.random.default_rng(5).standard_normal((count, 2))
    fractions = np.clip(draws * [3.0, 1.0], -0.25, 1.5)
    winners = [np.maximum(raw, 0.0).argmax(axis=1) for raw in _pair_shares(fractions)]
    wins = np.sum([winner == 0 for winner in winners], axis=0)
    assert totals[:, 0].tolist() == wins.tolist()
    assert probabilities[:, 0].tolist() == [(w == 0).mean() for w in winners]
    # Flat, party 1 keeps the first seat 55 to 45. A fraction F for party 1 and G for
    # party 2 make it 55 - 11.25F to 45 - 7.5G.
    assert 0 < probabilities[0, 0] < 1


def test_historical_residual_coverage() -> None:
    cells, later = _pair()
    config = FALL_RULE_OFF
    fit = fit_pair("held", "E0", "E1", cells, config)
    # A training scale of exactly σ_seat = 4 (1.4826 x the median deviation).
    deviation = 4.0 / 1.4826
    training = dataclasses.replace(
        fit,
        label="training",
        residuals=dataclasses.replace(fit.residuals, raw=(-deviation, 0.0, deviation)),
    )
    pairs = [HistoricalPair(f, cells, later, "") for f in (fit, training)]

    # The held-out election's own cases must not count towards its spreads.
    cases = [
        SwingTypeCase(election, "lab", swing, 2, measured, 0.0)
        for election, swing, measured in (
            ("held", -15.0, 9.0),
            ("held", 15.0, 9.0),
            ("training", -15.0, 1.0),
            ("training", 15.0, 0.5),
        )
    ]

    held = historical_validation(pairs, config, {}, cases, count=2)["pairs"][0]

    assert (held["sigma_lambda_fall"], held["sigma_lambda_rise"]) == (1.0, 0.5)
    assert held["sigma_seat"] == pytest.approx(4.0)
    # Flat, the first seat goes to 55/45 and the second to 0/100, which has no seat
    # noise and is left out. Both cells of the first seat miss the flat swing by 15.
    # Seat noise has SD 4 x 1.086 x 0.711 = 3.09 for each. The swing type adds
    # 26.25 - 15 = 11.25 for party 1 and half of 15 - 7.5 = 7.5 for party 2, so 1.645
    # SDs are 19.2 (covered) and 8.0 (not). The spreads the other way round would reach
    # only 10.6 and 13.3.
    coverage = held["residual_coverage"]
    assert (coverage["covered"], coverage["count"]) == (1, 2)


def test_historical_validation_follows_the_rule_for_large_falls() -> None:
    """With next to no random error, the rule alone decides every held-out result."""
    regions = {1: 9, 2: 9}
    # Party 1 halves, from 45% to 22.5% of the region, and each seat loses half.
    earlier = ElectionVotes(
        "E0", {1: {1: 800.0, 2: 200.0}, 2: {1: 100.0, 2: 900.0}}, regions
    )
    later = ElectionVotes(
        "E1", {1: {1: 400.0, 2: 600.0}, 2: {1: 50.0, 2: 950.0}}, regions
    )
    cells = build_pair_cells(
        earlier,
        later,
        excluded_seats=(),
        additive_party_ids=(),
        min_regional_share=1.0,
    )
    config = UncertaintyConfig(
        proportional_fall_start=START, proportional_fall_full=FULL
    )
    fit = fit_pair("held", "E0", "E1", cells, config)
    training = dataclasses.replace(
        fit,
        label="training",
        residuals=dataclasses.replace(fit.residuals, raw=(-0.01, 0.0, 0.01)),
    )
    pairs = [HistoricalPair(f, cells, later, "") for f in (fit, training)]
    cases = [
        SwingTypeCase("other", "lab", swing, 2, 0.001, 0.0) for swing in (-20.0, 20.0)
    ]

    def held(settings: UncertaintyConfig) -> tuple[list[float], float, tuple[int, int]]:
        report = historical_validation(pairs, settings, {}, cases, count=10)
        row = report["pairs"][0]
        party = next(p for p in row["seat_totals"] if p["party_id"] == 1)
        coverage = row["residual_coverage"]
        return (
            [party["central"], party["low"], party["high"]],
            row["reliability"][0]["brier"],
            (coverage["covered"], coverage["count"]),
        )

    # By the rule the first seat goes 40 to 42.5 and party 1 loses it, as it did. Both
    # of its falls are matched; party 2's rises, taken as flat, are not.
    assert held(config) == ([0, 0, 0], 0.0, (2, 4))
    # Flat, party 1 keeps the first seat 57.5 to 42.5 in every simulation and nothing is
    # matched. The second seat is left out: party 1 falls below zero there.
    totals, brier, (covered, _count) = held(FALL_RULE_OFF)
    assert (totals, brier, covered) == ([1, 1, 1], 1.0, 0)


def test_console_seat_breakdown() -> None:
    inputs = WORLD.inputs()
    config = world_config()
    draws = run_simulations(inputs, config, 11, keep_raw=True).draws
    assert draws is not None
    index = int(np.argmax(np.abs(draws.swing_type).min(axis=1)))
    result = replay_simulation(draws, index)
    party_draws = result.errors.swing_type[0]
    assert party_draws == pytest.approx(draws.swing_type[index])
    assert abs(party_draws).min() > 0.5
    fractions: list[float] = []

    for n, seat_id in enumerate(inputs.seat_ids):
        r = int(inputs.seat_region[n])
        seat, baseline = inputs.seat_baseline[n], inputs.region_baseline[r]
        central = inputs.region_swing[r]
        swing = (
            central
            + result.errors.national_by_region[0, r]
            + result.errors.regional[0, r]
        )
        fall = fall_fraction(baseline > 0, baseline, swing)
        fraction = proportional_fraction(fall, START, FULL)
        fractions += fraction.tolist()
        proportional = proportional_swing_where(baseline > 0, seat, baseline, swing)
        spread = swing_type_spread(
            inputs.region_proportional[r],
            swing,
            config.sigma_lambda_fall,
            config.sigma_lambda_rise,
        )
        total = total_fraction(fraction, party_draws * spread)
        x = share_after_swing(seat, swing, proportional, total)
        x += result.errors.seat[0, n]

        rows = seat_decomposition(draws, result, seat_id)["rows"]

        expected = {
            "uniform": central,
            "region_swing": swing,
            "fall_fraction": fall,
            "rule_fraction": fraction,
            "swing_type_draw": party_draws,
            "swing_type_sd": spread,
            "swing_type_error": party_draws * spread,
            "proportional_fraction": total,
            "proportional": proportional,
            "swing_type_term": swing_beyond_flat(swing, proportional, total),
            "x": x,
        }
        for name, values in expected.items():
            assert [row[name] for row in rows] == pytest.approx(values.tolist()), name
    assert any(0 < fraction < 1 for fraction in fractions)
