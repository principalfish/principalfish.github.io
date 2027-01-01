"""Tests for the backtest on past elections, and the frozen scores it is judged by."""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from models.westminster import run_backtest
from models.westminster.backtest import (
    ALL_PAIRS,
    ASSUMED_SAMPLE_SIZE,
    BASELINE_PATH,
    CAMPAIGNS,
    COMMITTED_PAIRS,
    EXTRA_PAIRS,
    EXTRA_PAIRS_PATH,
    FIXTURE_DIR,
    LANDSLIDES,
    PAIRS_PATH,
    PARTY_IDS,
    POLL_HEADER,
    SPREAD_VERSIONS,
    BacktestError,
    BacktestSettings,
    CampaignPoll,
    ElectionPair,
    Score,
    _poll_rows,
    build_report,
    campaign_projection,
    choose_spread_version,
    load_campaign_polls,
    load_pairs,
    net_misallocated,
    score_end_to_end,
    score_given_votes,
    score_spread_versions,
)

BASELINE: dict[str, Any] = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
PRODUCTION = BacktestSettings.current()
# The baseline's central projection: every party moves flat, regional poll averages
# are used as polled, and polls are weighed the same way however near the election and
# however many a pollster has. Its ranges cannot be run again, because they came from a random
# swing type shared by all parties, which the model no longer has.
FLAT = BacktestSettings(
    uncertainty=replace(
        PRODUCTION.uncertainty,
        proportional_fall_start=1.0,
        proportional_fall_full=2.0,
        regional_spread_kept=1.0,
    ),
    poll_average=replace(
        PRODUCTION.poll_average,
        half_life_days=BASELINE["settings"]["half_life_days"],
        polling_day_half_life_days=BASELINE["settings"]["half_life_days"],
        window_half_lives=BASELINE["settings"]["lookback_days"]
        / BASELINE["settings"]["half_life_days"],
        max_pollster_share=1.0,
    ),
    seed=BASELINE["settings"]["seed"],
)
# What the production model scores now. After a deliberate change to it, rewrite this
# with run_backtest.py --json.
CURRENT: dict[str, Any] = json.loads(
    (FIXTURE_DIR / "current.json").read_text(encoding="utf-8")
)


def local_pairs() -> dict[str, ElectionPair]:
    """The four pairs that are not committed; skips the test when they are absent."""
    if not EXTRA_PAIRS_PATH.exists():
        pytest.skip(
            f"{EXTRA_PAIRS_PATH} is absent: it is not committed because its source "
            "gives no terms for reuse"
        )
    return load_pairs(EXTRA_PAIRS_PATH)


@pytest.fixture(scope="module")
def pairs() -> dict[str, ElectionPair]:
    return load_pairs()


def frozen_score(test: str, label: str) -> Score:
    """A baseline score as the object it was written from."""
    saved = BASELINE[test]["elections"][label]
    ranges = {
        party: (low, median, high)
        for party, (low, median, high) in saved["ranges"].items()
    }
    return Score(label, saved["actual"], saved["projected"], ranges)


def two_seat_file(tmp_path: Path) -> Path:
    """Labour gains five points everywhere, but one seat moves by ten and one by none."""

    def seat(con: int, lab: int, winner: str) -> dict[str, object]:
        return {
            "region": "Wales",
            "votes": {"con": con, "lab": lab, "green": 0},
            "winner": winner,
        }

    path = tmp_path / "pairs.json"
    path.write_text(
        json.dumps(
            {
                "pairs": [{"label": "A→B", "base": "A", "target": "B"}],
                "elections": {
                    "A": {
                        "seats": {
                            "North": seat(58, 42, "con"),
                            "South": seat(53, 47, "con"),
                            "Abolished": seat(1, 2, "lab"),
                        }
                    },
                    "B": {
                        "seats": {
                            "North": seat(48, 52, "lab"),
                            "South": seat(53, 47, "con"),
                        }
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    return path


# ── Net misallocation ─────────────────────────────────────────────────────────


def test_net_misallocation_is_half_the_absolute_seat_errors() -> None:
    actual = {"lab": 5, "con": 3, "ld": 2}
    projected = {"lab": 3, "con": 6, "green": 1}
    # Errors of 2, 3, 2 and 1 seats: four seats went to the wrong party.
    assert net_misallocated(actual, projected) == 4
    assert net_misallocated(actual, actual) == 0


def test_net_misallocation_needs_the_same_number_of_seats() -> None:
    with pytest.raises(BacktestError, match="differ in total"):
        net_misallocated({"lab": 2}, {"lab": 1})


def test_offsetting_seat_errors_do_not_count(tmp_path: Path) -> None:
    """The true regional swing (five points) wins South instead of North.

    Both seats are called wrongly, but the totals are right.
    """
    pair = load_pairs(two_seat_file(tmp_path))["A→B"]
    assert len(pair.base_votes) == 2
    score = score_given_votes(pair, FLAT)
    assert score.actual == {"lab": 1, "con": 1}
    assert score.projected == {"lab": 1, "con": 1}
    assert score.misallocated == 0


def test_ranges_hold_their_end_points() -> None:
    score = Score("x", {"a": 1, "b": 3, "c": 4}, {}, {})
    ranges = {"a": (1, 2, 3), "b": (1, 2, 3), "c": (1, 2, 3)}
    assert Score("x", score.actual, {}, ranges).hits == 2


def test_a_malformed_pairs_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "pairs.json"
    path.write_text('{"pairs": [{"label": "A→B"}]}', encoding="utf-8")
    with pytest.raises(BacktestError, match="not a valid pairs file"):
        load_pairs(path)


def test_a_seat_that_changes_region_is_rejected(tmp_path: Path) -> None:
    path = two_seat_file(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["elections"]["B"]["seats"]["North"]["region"] = "Scotland"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(BacktestError, match="North changes region"):
        load_pairs(path)


# ── The frozen baseline ───────────────────────────────────────────────────────


def test_committed_fixture_holds_only_the_six_publishable_pairs() -> None:
    data = json.loads(PAIRS_PATH.read_text(encoding="utf-8"))
    assert {pair["label"] for pair in data["pairs"]} == set(COMMITTED_PAIRS)
    used = {pair[side] for pair in data["pairs"] for side in ("base", "target")}
    assert data["elections"].keys() == used


def quick(settings: BacktestSettings) -> BacktestSettings:
    """The same settings with a token few simulations, to score the projection alone."""
    return replace(settings, uncertainty=replace(settings.uncertainty, simulations=2))


def assert_central_scores(score: Score, frozen: Mapping[str, Any]) -> None:
    """The seats projected and misallocated are the frozen ones; ranges are not run."""
    assert score.actual == frozen["actual"]
    assert score.projected == frozen["projected"]
    assert score.misallocated == frozen["misallocated"]


@pytest.mark.parametrize("label", COMMITTED_PAIRS)
def test_committed_pairs_reproduce_the_central_baseline(
    pairs: dict[str, ElectionPair], label: str
) -> None:
    score = score_given_votes(pairs[label], quick(FLAT))
    assert_central_scores(score, BASELINE["given_votes"]["elections"][label])


@pytest.mark.parametrize("label", EXTRA_PAIRS)
def test_local_pairs_reproduce_the_central_baseline(label: str) -> None:
    score = score_given_votes(local_pairs()[label], quick(FLAT))
    assert_central_scores(score, BASELINE["given_votes"]["elections"][label])


@pytest.mark.parametrize("year", CAMPAIGNS)
def test_campaign_polls_reproduce_the_central_baseline(
    pairs: dict[str, ElectionPair], year: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end, without reading where the configured database is."""

    def refuse() -> None:
        raise AssertionError("the backtest looked up the configured database")

    monkeypatch.setattr("core.config.DatabaseConfig.from_env", refuse)
    score = score_end_to_end(
        year, pairs[CAMPAIGNS[year][1]], load_campaign_polls(year), quick(FLAT)
    )
    assert_central_scores(score, BASELINE["end_to_end"]["elections"][str(year)])


# ── The production model ──────────────────────────────────────────────────────


def test_the_current_scores_use_the_production_settings() -> None:
    assert CURRENT["settings"] == BacktestSettings.current().to_json()
    # The baseline keeps the rule for large falls switched off.
    frozen = BASELINE["settings"]["uncertainty"]
    assert frozen["proportional_fall_start"] == 1.0
    assert CURRENT["settings"]["uncertainty"]["proportional_fall_start"] < 1.0


@pytest.mark.parametrize("label", COMMITTED_PAIRS)
def test_committed_pairs_reproduce_the_current_scores(
    pairs: dict[str, ElectionPair], label: str
) -> None:
    score = score_given_votes(pairs[label], BacktestSettings.current())
    assert score.to_json() == CURRENT["given_votes"]["elections"][label]


@pytest.mark.parametrize("label", EXTRA_PAIRS)
def test_local_pairs_reproduce_the_current_scores(label: str) -> None:
    score = score_given_votes(local_pairs()[label], BacktestSettings.current())
    assert score.to_json() == CURRENT["given_votes"]["elections"][label]


@pytest.mark.parametrize("year", CAMPAIGNS)
def test_campaign_polls_reproduce_the_current_scores(
    pairs: dict[str, ElectionPair], year: int
) -> None:
    score = score_end_to_end(
        year,
        pairs[CAMPAIGNS[year][1]],
        load_campaign_polls(year),
        BacktestSettings.current(),
    )
    assert score.to_json() == CURRENT["end_to_end"]["elections"][str(year)]


def spread_misses(
    pairs: dict[str, ElectionPair], *, copy_areas: bool
) -> dict[str, list[int]]:
    scores = score_spread_versions(pairs, quick(PRODUCTION), copy_areas=copy_areas)
    return {
        version: [score.misallocated for score in campaigns]
        for version, campaigns in scores.items()
    }


def test_the_regional_spread_versions_with_areas_copied_into_their_regions(
    pairs: dict[str, ElectionPair],
) -> None:
    assert spread_misses(pairs, copy_areas=True) == {
        "as polled": [51, 15, 91],
        "stretched": [52, 15, 78],
        "half-way to England": [50, 13, 115],
    }


def test_the_stretched_regions_score_best_on_the_campaign_polls(
    pairs: dict[str, ElectionPair],
) -> None:
    missed = spread_misses(pairs, copy_areas=False)
    assert missed == {
        "as polled": [43, 15, 82],
        "stretched": [40, 21, 72],
        "between areas only": [42, 20, 74],
        "half-way to England": [53, 7, 114],
    }
    chosen = choose_spread_version({name: sum(seats) for name, seats in missed.items()})
    assert SPREAD_VERSIONS[chosen] == PRODUCTION.uncertainty.regional_spread_kept


@pytest.mark.parametrize(
    ("as_polled", "stretched", "between", "half_way", "chosen"),
    [
        (100, 90, 99, 110, "stretched"),
        (100, 105, 101, 110, "stretched"),
        (100, 106, 101, 110, "as polled"),
        (100, 106, 101, 99, "half-way to England"),
        (100, 95, 90, 110, "stretched"),
        (100, 96, 90, 110, "between areas only"),
    ],
)
def test_the_stretched_version_wins_unless_beaten_by_more_than_five_seats(
    as_polled: int, stretched: int, between: int, half_way: int, chosen: str
) -> None:
    totals = {
        "as polled": as_polled,
        "stretched": stretched,
        "between areas only": between,
        "half-way to England": half_way,
    }
    assert choose_spread_version(totals) == chosen


def test_ranges_given_the_votes_hold_at_least_as_often_as_the_baselines() -> None:
    """The current scores are reproduced above, so their totals can be compared."""
    now, before = (report["given_votes"]["totals"] for report in (CURRENT, BASELINE))
    assert now["committed_six_ranges"] == before["committed_six_ranges"] == 30
    assert before["committed_six_ranges_hit"] == 18
    assert now["committed_six_ranges_hit"] >= before["committed_six_ranges_hit"]


def test_ranges_from_campaign_polls_hold_at_least_twelve_times_in_fifteen() -> None:
    """And at least as often as the baseline's. Both are reproduced above."""
    now, before = (report["end_to_end"]["totals"] for report in (CURRENT, BASELINE))
    assert now["ranges"] == before["ranges"] == 15
    assert before["ranges_hit"] == 11
    assert now["ranges_hit"] >= max(12, before["ranges_hit"])
    # The tests above reproduce the elections, not the totals.
    elections = CURRENT["end_to_end"]["elections"].values()
    assert now["ranges_hit"] == sum(score["ranges_hit"] for score in elections)


def misallocated(pairs: Mapping[str, ElectionPair], *, is_baseline: bool) -> int:
    """Seats misallocated over *pairs* by the frozen or the production model."""
    settings = quick(FLAT if is_baseline else PRODUCTION)
    return sum(
        score_given_votes(pair, settings).misallocated for pair in pairs.values()
    )


def assert_fewer_seats_misallocated(pairs: dict[str, ElectionPair]) -> None:
    """The model beats the baseline overall, and is no worse outside landslides."""
    ordinary = {label: pair for label, pair in pairs.items() if label not in LANDSLIDES}
    assert len(ordinary) < len(pairs)
    assert misallocated(pairs, is_baseline=False) < misallocated(
        pairs, is_baseline=True
    )
    assert misallocated(ordinary, is_baseline=False) <= misallocated(
        ordinary, is_baseline=True
    )


def test_fewer_seats_are_misallocated_over_the_committed_pairs(
    pairs: dict[str, ElectionPair],
) -> None:
    assert pairs.keys() == set(COMMITTED_PAIRS)
    assert_fewer_seats_misallocated(pairs)


def test_fewer_seats_are_misallocated_over_all_ten_pairs(
    pairs: dict[str, ElectionPair],
) -> None:
    everything = pairs | local_pairs()
    assert everything.keys() == set(ALL_PAIRS)
    assert_fewer_seats_misallocated(everything)


# ── The report ────────────────────────────────────────────────────────────────


def test_the_report_totals_match_the_baseline() -> None:
    report = build_report(
        {label: frozen_score("given_votes", label) for label in ALL_PAIRS},
        {str(year): frozen_score("end_to_end", str(year)) for year in CAMPAIGNS},
        PRODUCTION,
    )
    assert report == BASELINE | {"settings": PRODUCTION.to_json()}
    totals = report["given_votes"]["totals"]
    missed = {
        label: score["misallocated"]
        for label, score in report["given_votes"]["elections"].items()
    }
    landslides = missed["1992n→1997"] + missed["2019n→2024"]
    assert totals["all_ten"] == sum(missed.values())
    assert totals["landslides"] == landslides
    assert totals["other_eight"] == sum(missed.values()) - landslides
    assert totals["without_2024"] == sum(missed.values()) - missed["2019n→2024"]
    assert report["end_to_end"]["totals"]["ranges"] == 15


def test_a_fixed_seed_gives_identical_ranges(pairs: dict[str, ElectionPair]) -> None:
    small = replace(
        PRODUCTION, uncertainty=replace(PRODUCTION.uncertainty, simulations=200)
    )
    other_seed = replace(small, seed=small.seed + 1)
    pair = pairs[CAMPAIGNS[2024][1]]
    polls = load_campaign_polls(2024)
    first = score_end_to_end(2024, pair, polls, small)
    assert score_end_to_end(2024, pair, polls, small).ranges == first.ranges
    assert score_end_to_end(2024, pair, polls, other_seed).ranges != first.ranges


# ── Campaign polls ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("year", "count", "third_party"),
    [(2017, 64, "ukip"), (2019, 53, "ukip"), (2024, 35, "reform")],
)
def test_the_loader_reads_every_campaign(
    year: int, count: int, third_party: str
) -> None:
    polls = load_campaign_polls(year)
    polling_day = CAMPAIGNS[year][0]
    assert sum((polling_day - poll.day).days <= 60 for poll in polls) == count
    for poll in polls:
        assert poll.sample_size > 0
        covered = [region for regions, _ in poll.areas for region in regions]
        assert len(covered) == len(set(covered)) == 11
        for _regions, shares in poll.areas:
            assert third_party in shares
            assert sum(shares.values()) == pytest.approx(100)


GOOD_ROW = "1,redfield,1,6,2024,Wales,100,20,40,10,15,5,0,10,0"


def campaign_folder(tmp_path: Path, *rows: str, year: int = 2024) -> Path:
    shutil.copy(FIXTURE_DIR / "polling_areas.json", tmp_path)
    (tmp_path / f"polls_{year}.csv").write_text(
        "\n".join([",".join(POLL_HEADER), *rows]) + "\n", encoding="utf-8"
    )
    return tmp_path


def test_the_loader_turns_counts_into_percentages(tmp_path: Path) -> None:
    row = "1,redfield,1,6,2024,Wales,60,10,30,5,5,0,,10,0"
    (poll,) = load_campaign_polls(2024, campaign_folder(tmp_path, row))
    assert (poll.pollster, poll.day) == ("Redfield & Wilton", date(2024, 6, 1))
    assert poll.sample_size == 60
    ((regions, shares),) = poll.areas
    assert regions == ("Wales",)
    assert shares["lab"] == pytest.approx(50)
    assert shares["reform"] == pytest.approx(100 / 12)
    assert shares["snp"] == 0


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([GOOD_ROW.replace(",40,", ",forty,")], "polls_2024.csv:2: invalid literal"),
        ([GOOD_ROW.replace(",40,", ",-40,")], "negative count"),
        ([GOOD_ROW.replace("1,6,2024", "31,6,2024")], "polls_2024.csv:2: day"),
        ([GOOD_ROW + ",7"], "wrong number of columns"),
        ([GOOD_ROW.removesuffix(",0")], "wrong number of columns"),
        ([GOOD_ROW.replace("redfield", "nobody")], "unknown company 'nobody'"),
        ([GOOD_ROW.replace("Wales", "Narnia")], "unknown area 'Narnia'"),
        ([GOOD_ROW, GOOD_ROW], "repeats Wales"),
        (
            [GOOD_ROW, GOOD_ROW.replace("1,6,2024,Wales", "2,6,2024,London")],
            "changes company or date",
        ),
    ],
)
def test_the_loader_rejects_a_malformed_row(
    tmp_path: Path, rows: list[str], message: str
) -> None:
    with pytest.raises(BacktestError, match=message):
        load_campaign_polls(2024, campaign_folder(tmp_path, *rows))


def test_a_percentage_only_poll_is_taken_as_a_thousand_people(tmp_path: Path) -> None:
    rows = [GOOD_ROW, GOOD_ROW.replace("Wales", "London")]
    (poll,) = load_campaign_polls(2024, campaign_folder(tmp_path, *rows))
    assert poll.sample_size == ASSUMED_SAMPLE_SIZE == 1000


def test_an_area_with_no_votes_is_left_out(tmp_path: Path) -> None:
    empty = "1,redfield,1,6,2024,London,0,,,,,,,,"
    (poll,) = load_campaign_polls(2024, campaign_folder(tmp_path, GOOD_ROW, empty))
    assert [regions for regions, _shares in poll.areas] == [("Wales",)]


def area_counts(poll: CampaignPoll) -> dict[str, dict[str, float]]:
    """Each area's non-zero percentages, keyed by its first region."""
    return {
        regions[0]: {key: share for key, share in shares.items() if share}
        for regions, shares in poll.areas
    }


# Every hand-made poll below has Wales at Con 10, Lab 30, Plaid 10 of 50 people and
# London at Con 20, Lab 60 of 80, so the same untangled percentages come from each.
WALES = {"con": 20.0, "lab": 60.0, "plaid": 20.0}
LONDON = {"con": 25.0, "lab": 75.0}
NORTH, MIDLANDS, SOUTH = "North East England", "East Midlands", "South East England"


def test_icm_nations_are_taken_out_of_the_english_areas(tmp_path: Path) -> None:
    """North is printed with Scotland inside it, and Midlands with Wales."""
    rows = [
        "1,icm,1,6,2017,Scotland,40,10,10,,,,20,,",
        "1,icm,1,6,2017,Wales,50,10,30,,,,,10,",
        "1,icm,1,6,2017,North,140,30,90,,,,20,,",
        "1,icm,1,6,2017,Midlands,150,70,70,,,,,10,",
        "1,icm,1,6,2017,South,100,50,50,,,,,,",
    ]
    (poll,) = load_campaign_polls(2017, campaign_folder(tmp_path, *rows, year=2017))
    assert area_counts(poll) == {
        "Scotland": {"con": 25.0, "lab": 25.0, "snp": 50.0},
        "Wales": WALES,
        NORTH: {"con": 20.0, "lab": 80.0},
        MIDLANDS: {"con": 60.0, "lab": 40.0},
        "London": {"con": 50.0, "lab": 50.0},
    }
    assert poll.sample_size == 40 + 50 + 100 + 100 + 100


@pytest.mark.parametrize(
    ("year", "south"),
    [
        (2017, "180,80,100"),  # London's 80 people are inside South.
        (2019, "100,60,40"),
        (2024, "100,60,40"),
    ],
)
def test_ipsos_wales_is_what_england_leaves_over(
    tmp_path: Path, year: int, south: str
) -> None:
    rows = [
        f"1,mori,1,6,{year},North,100,20,80,,,,,,",
        f"1,mori,1,6,{year},Midlands,150,70,70,,,,,10,",
        f"1,mori,1,6,{year},Wales,0,,,,,,,,",
        f"1,mori,1,6,{year},South,{south},,,,,,",
        f"1,mori,1,6,{year},London,80,20,60,,,,,,",
        f"1,mori,1,6,{year},England,380,160,220,,,,,,",
        f"1,mori,1,6,{year},Scotland,40,10,10,,,,20,,",
    ]
    (poll,) = load_campaign_polls(year, campaign_folder(tmp_path, *rows, year=year))
    assert area_counts(poll) == {
        NORTH: {"con": 20.0, "lab": 80.0},
        MIDLANDS: {"con": 60.0, "lab": 40.0},
        "Wales": WALES,
        SOUTH: {"con": 60.0, "lab": 40.0},
        "London": LONDON,
        "Scotland": {"con": 25.0, "lab": 25.0, "snp": 50.0},
    }
    assert poll.sample_size == 100 + 100 + 50 + 100 + 80 + 40


@pytest.mark.parametrize(("year", "count"), [(2017, 4), (2019, 4), (2024, 2)])
def test_every_ipsos_poll_gives_a_plausible_wales(year: int, count: int) -> None:
    """A wrong layout puts Labour or the Conservatives near 0 in Wales."""
    wales = [
        shares
        for poll in load_campaign_polls(year)
        if poll.pollster == "Ipsos"
        for regions, shares in poll.areas
        if regions == ("Wales",)
    ]
    assert len(wales) == count
    for shares in wales:
        assert 15 <= shares["con"] <= 45
        assert 15 <= shares["lab"] <= 60
        assert shares["plaid"] < 40


@pytest.mark.parametrize(("excess", "is_accepted"), [(2, True), (3, False)])
def test_an_area_well_below_zero_is_rejected(
    tmp_path: Path, excess: int, is_accepted: bool
) -> None:
    """Rounding can leave a derived count at -2; anything lower is a bad table."""
    rows = [
        f"1,icm,1,6,2017,Scotland,40,20,{excess},,,,20,,",
        "1,icm,1,6,2017,Wales,50,10,30,,,,,10,",
        "1,icm,1,6,2017,North,140,120,,,,,20,,",
        "1,icm,1,6,2017,Midlands,150,70,70,,,,,10,",
        "1,icm,1,6,2017,South,100,50,50,,,,,,",
    ]
    folder = campaign_folder(tmp_path, *rows, year=2017)
    if is_accepted:
        (poll,) = load_campaign_polls(2017, folder)
        assert area_counts(poll)[NORTH] == {"con": 100.0}
    else:
        with pytest.raises(BacktestError, match="poll 1: North works out below zero"):
            load_campaign_polls(2017, folder)


EAST, WEST = "East Midlands", "West Midlands"


def three_region_pair() -> ElectionPair:
    """Regions of 100, 300 and 600 votes; Labour on 80%, 40% and 50%."""
    lab, con = PARTY_IDS["lab"], PARTY_IDS["con"]
    votes: dict[int, dict[int, float]] = {
        1: {lab: 80, con: 20},
        2: {lab: 120, con: 180},
        3: {lab: 300, con: 300},
    }
    return ElectionPair(
        "A→B",
        {1: EAST, 2: WEST, 3: "Scotland"},
        {1: 1, 2: 2, 3: 3},
        votes,
        votes,
        {1: lab, 2: con, 3: con},
    )


def midlands_poll(*midlands: str) -> CampaignPoll:
    """Labour on 40% in the area named, a 10-point fall for the two Midlands regions."""
    return CampaignPoll(
        "Example",
        date(2024, 6, 1),
        1000,
        (
            (midlands, {"lab": 40.0, "con": 60.0}),
            (("Scotland",), {"lab": 70.0, "con": 30.0}),
        ),
    )


def test_an_area_is_entered_with_its_own_figure_in_each_region() -> None:
    lab, con = PARTY_IDS["lab"], PARTY_IDS["con"]
    rows = _poll_rows(midlands_poll(EAST, WEST), three_region_pair())
    assert rows[1] == rows[2] == {lab: 40.0, con: 60.0}
    assert rows[3] == {lab: 70.0, con: 30.0}
    # Great Britain: 400 votes at 40% and 600 at 70%.
    assert rows[None] == pytest.approx({lab: 58.0, con: 42.0})


def test_the_averaging_gives_each_region_the_areas_swing() -> None:
    lab = PARTY_IDS["lab"]
    pair, poll = three_region_pair(), midlands_poll(EAST, WEST)
    settings = quick(FLAT)
    polled = replace(poll, day=date(2024, 7, 4))
    swings = campaign_projection(2024, pair, [polled], settings).swings
    assert [swings[region][lab] for region in (1, 2, 3)] == pytest.approx(
        [-10, -10, 20]
    )
    copied = campaign_projection(2024, pair, [polled], settings, copy_areas=True).swings
    assert [copied[region][lab] for region in (1, 2, 3)] == pytest.approx([-40, 0, 20])


def test_each_campaign_sets_its_own_polling_day() -> None:
    """On polling day the half-life is four days and the window 21."""
    lab, con = PARTY_IDS["lab"], PARTY_IDS["con"]
    pair = three_region_pair()
    poll = midlands_poll(EAST, WEST)
    latest = replace(poll, day=date(2024, 7, 4))
    halved = replace(
        poll,
        pollster="Other",
        day=date(2024, 6, 30),
        areas=tuple((names, {"lab": 100.0, "con": 0.0}) for names, _ in poll.areas),
    )
    too_old = replace(halved, day=date(2024, 6, 12))
    settings = replace(quick(FLAT), poll_average=PRODUCTION.poll_average)

    inputs = campaign_projection(2024, pair, [latest, halved, too_old], settings).inputs

    # Two to one, cut to 1.25 / 2: Labour's 70% and 100% in Scotland.
    scotland = dict(zip(inputs.party_ids, inputs.region_average[2], strict=True))
    assert scotland[lab] == pytest.approx(70 * 0.625 + 100 * 0.375)
    assert scotland[con] == pytest.approx(30 * 0.625)


def test_a_live_polling_day_does_not_change_the_backtest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    live = replace(PRODUCTION.poll_average, polling_day=date(2029, 5, 3))
    monkeypatch.setattr(
        "models.westminster.backtest.load_westminster_poll_average_config", lambda: live
    )
    assert BacktestSettings.current() == PRODUCTION


def test_an_area_the_averaging_would_not_recognise_is_rejected() -> None:
    pair = three_region_pair()
    unknown = replace(pair, region_names={1: EAST, 2: "London", 3: "Scotland"})
    with pytest.raises(BacktestError, match="unknown area"):
        _poll_rows(midlands_poll(EAST, "London"), unknown)


def test_a_poll_must_cover_every_region() -> None:
    pair = three_region_pair()
    poll = CampaignPoll(
        "Example", date(2024, 6, 1), 1000, (((WEST,), {"lab": 40.0, "con": 60.0}),)
    )
    with pytest.raises(BacktestError, match="does not cover every region"):
        _poll_rows(poll, pair)


def test_the_loader_rejects_unexpected_columns(tmp_path: Path) -> None:
    folder = campaign_folder(tmp_path)
    (folder / "polls_2024.csv").write_text("code\tcompany\n", encoding="utf-8")
    with pytest.raises(BacktestError, match="unexpected columns"):
        load_campaign_polls(2024, folder)


# ── The command ───────────────────────────────────────────────────────────────


@pytest.fixture()
def frozen_scoring(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the command return the frozen scores instead of simulating."""
    monkeypatch.setattr(
        run_backtest,
        "score_given_votes",
        lambda pair, _settings: frozen_score("given_votes", pair.label),
    )
    monkeypatch.setattr(
        run_backtest,
        "score_end_to_end",
        lambda year, _pair, _polls, _settings: frozen_score("end_to_end", str(year)),
    )


@pytest.mark.usefixtures("frozen_scoring")
def test_the_command_reports_missing_local_pairs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without the local file it scores six pairs, says why, and gives no ten-pair total."""
    output = tmp_path / "scores.json"
    arguments = ["--extra-pairs", str(tmp_path / "absent.json")]
    assert run_backtest.main([*arguments, "--json", str(output)]) == 0

    text = capsys.readouterr().out
    assert "Not scored: 1983→1987" in text
    assert "no terms for reuse" in text
    totals = json.loads(output.read_text(encoding="utf-8"))["given_votes"]["totals"]
    assert "all_ten" not in totals
    assert totals["committed_six"] == BASELINE["given_votes"]["totals"]["committed_six"]


@pytest.mark.usefixtures("frozen_scoring")
def test_the_command_scores_the_local_pairs_when_present(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = two_seat_file(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["pairs"] = [
        {"label": label, "base": "A", "target": "B"} for label in EXTRA_PAIRS
    ]
    path.write_text(json.dumps(data), encoding="utf-8")
    output = tmp_path / "scores.json"
    arguments = ["--extra-pairs", str(path)]
    assert run_backtest.main([*arguments, "--json", str(output)]) == 0
    assert "Not scored" not in capsys.readouterr().out
    scores = json.loads(output.read_text(encoding="utf-8"))
    assert scores == BASELINE | {"settings": PRODUCTION.to_json()}


@pytest.mark.usefixtures("frozen_scoring")
def test_the_command_rejects_other_pairs_in_the_local_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_backtest.main(["--extra-pairs", str(two_seat_file(tmp_path))]) == 1
    assert "must hold 1983→1987" in capsys.readouterr().err


@pytest.mark.usefixtures("frozen_scoring")
def test_the_command_uses_the_production_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    production = replace(
        FLAT.uncertainty,
        sigma_lambda_fall=0.7,
        sigma_lambda_rise=0.2,
        sigma_seat=5.5,
        simulations=10_000,
    )
    monkeypatch.setattr(
        "models.westminster.backtest.load_uncertainty_config", lambda: production
    )
    assert run_backtest.main(["--extra-pairs", str(tmp_path / "absent.json")]) == 0
    lines = capsys.readouterr().out.splitlines()
    start = lines.index("Settings changed from the baseline:")
    # The simulation count stays the backtest's own.
    assert lines[start + 1 : start + 14] == [
        "  lookback_days: 60 -> absent",
        "  max_pollster_share: absent -> 0.25",
        "  min_window_days: absent -> 21",
        "  polling_day_half_life_days: absent -> 4.0",
        "  pollster_share_headroom: absent -> 1.25",
        "  regional_spread_kept: absent -> 1.0",
        "  sigma_lambda: 0.38 -> absent",
        "  sigma_lambda_fall: absent -> 0.7",
        "  sigma_lambda_rise: absent -> 0.2",
        "  sigma_seat: 4.9 -> 5.5",
        "  speed_up_days: absent -> 42",
        "  window_half_lives: absent -> 4.0",
        "",
    ]
    # Now, baseline, ranges, baseline, and the other two campaigns' total.
    others = sum(
        frozen_score("end_to_end", year).misallocated for year in ("2017", "2019")
    )
    (row,) = [line for line in lines if line.startswith("2024  ")]
    assert row.split() == ["2024", "58", "58", "4/5", "4/5", str(others)]


@pytest.mark.usefixtures("frozen_scoring")
def test_the_command_puts_now_before_the_baseline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    altered = json.loads(json.dumps(BASELINE))
    altered["end_to_end"]["elections"]["2024"]["misallocated"] = 99
    path = tmp_path / "altered.json"
    path.write_text(json.dumps(altered), encoding="utf-8")
    arguments = ["--extra-pairs", str(tmp_path / "absent.json"), "--baseline"]
    assert run_backtest.main([*arguments, str(path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    (row,) = [line for line in lines if line.startswith("2024  ")]
    assert row.split()[1:3] == ["58", "99"]


def test_the_command_fails_cleanly_on_a_missing_baseline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_backtest.main(["--baseline", str(tmp_path / "none.json")]) == 1
    assert "Backtest failed" in capsys.readouterr().err


def test_the_command_compares_the_regional_spread_versions(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    campaigns = [frozen_score("end_to_end", str(year)) for year in CAMPAIGNS]
    asked: list[bool] = []

    def score(
        _pairs: object, _settings: object, *, copy_areas: bool = False
    ) -> dict[str, list[Score]]:
        asked.append(copy_areas)
        return dict.fromkeys(SPREAD_VERSIONS, campaigns)

    monkeypatch.setattr(run_backtest, "score_spread_versions", score)
    assert run_backtest.main(["--regional-spread"]) == 0
    assert asked == [False, True]
    lines = capsys.readouterr().out.splitlines()
    rows = [line.split() for line in lines if line.startswith("stretched")]
    # Each campaign, the total, the total without 2024, and the ranges held.
    assert rows == [["stretched", "54", "12", "58", "124", "66", "11/15"]] * 2
    assert "Chosen: stretched" in lines


def test_the_spread_comparison_fails_cleanly_on_a_bad_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail() -> dict[str, ElectionPair]:
        raise BacktestError("pairs.json is not a valid pairs file")

    monkeypatch.setattr(run_backtest, "load_pairs", fail)
    assert run_backtest.main(["--regional-spread"]) == 1
    error = capsys.readouterr().err
    assert error == "Backtest failed: pairs.json is not a valid pairs file\n"


def test_the_spread_comparison_does_not_write_scores(tmp_path: Path) -> None:
    output = tmp_path / "scores.json"
    with pytest.raises(SystemExit):
        run_backtest.main(["--regional-spread", "--json", str(output)])
    assert not output.exists()
