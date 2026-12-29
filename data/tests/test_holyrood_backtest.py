"""Tests for scoring the Holyrood model on past elections."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from models.holyrood.backtest import (
    CAMPAIGNS,
    FLAT,
    INPUTS_DIR,
    MODEL,
    OLD_AVERAGE,
    REGION_CORRECTIONS,
    Backtest,
    BacktestError,
    CampaignPoll,
    Evidence,
    Results,
    Score,
    Scores,
    campaign_poll_average,
    constituencies_wrong,
    flat_swing_config,
    load_evidence,
    load_polls,
    load_results,
    national_shares,
    range_hits,
    score_forecast,
    seats_wrong,
    with_2011_green_votes,
    with_correct_regions,
    with_others_as_greens,
    without_polled_others,
)
from models.holyrood.run_backtest import (
    REPORT_PATH,
    chance_of_at_least,
    limits,
    main,
    reading,
    sample_size_note,
    what_moves,
)
from models.holyrood.run_holyrood_uns_model import (
    HolyroodSimulationConfig,
    load_holyrood_poll_average_config,
    load_holyrood_uncertainty_config,
    project_constituency_seats,
)

SNP = "Scottish National Party"
GREENS = "Scottish Greens"
CONFIG = load_holyrood_uncertainty_config()


@pytest.fixture(scope="module")
def evidence() -> dict[int, Evidence]:
    return {year: load_evidence(campaign) for year, campaign in CAMPAIGNS.items()}


# ── Scores worked out by hand ─────────────────────────────────────────────────


def test_seats_wrong_is_half_the_sum_of_the_differences() -> None:
    # Differences: A 3, B 1, C 2 (forecast none), D 4 (won none). Half of 10 is 5.
    actual = {"A": 10, "B": 5, "C": 2}
    forecast = {"A": 7, "B": 6, "D": 4}

    assert seats_wrong(actual, forecast) == 5
    assert seats_wrong(forecast, actual) == 5
    assert seats_wrong(actual, actual) == 0


def test_seats_wrong_refuses_totals_that_differ() -> None:
    with pytest.raises(BacktestError, match="different seat totals"):
        seats_wrong({"A": 10}, {"A": 9})


def test_constituencies_wrong_counts_the_wrong_winners() -> None:
    actual = {"North": "A", "South": "B", "East": "A"}

    # Two swapped seats leave the totals right but are both wrong.
    assert constituencies_wrong(actual, {"North": "B", "South": "A", "East": "A"}) == 2
    with pytest.raises(BacktestError, match="different seats"):
        constituencies_wrong(actual, {"North": "A"})


def test_ranges_hold_at_their_ends_and_only_count_named_winners() -> None:
    actual = {"Low": 3, "High": 9, "Under": 2, "Over": 8, "Others": 1}
    ranges = {
        "Low": (3, 5),
        "High": (7, 9),
        "Under": (3, 5),
        "Over": (5, 7),
        "Others": (0, 2),
        "No seats": (0, 0),
    }

    assert range_hits(actual, ranges) == {
        "Low": True,
        "High": True,
        "Under": False,
        "Over": False,
    }


def test_national_shares_add_up_votes_before_dividing() -> None:
    votes = {"Big": {"A": 60, "B": 20}, "Small": {"A": 5, "C": 15}}

    assert national_shares(votes) == {"A": 65.0, "B": 20.0, "C": 15.0}


def test_a_results_seats_join_constituencies_and_list_seats() -> None:
    results = Results(
        {"North": {"A": 5, "B": 4}, "South": {"A": 1, "B": 2}}, {}, {"B": 2, "C": 1}
    )

    assert results.winners == {"North": "A", "South": "B"}
    assert results.seats == {"A": 1, "B": 3, "C": 1}


# ── Committed inputs ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("year", "seats"),
    [
        (2016, {SNP: 63, "Conservative": 31, "Labour": 24, GREENS: 6}),
        (2021, {SNP: 64, "Conservative": 31, "Labour": 22, GREENS: 8}),
        (2026, {SNP: 58, "Labour": 17, "Reform UK": 17, GREENS: 15}),
    ],
)
def test_the_results_are_the_declared_ones(year: int, seats: dict[str, int]) -> None:
    result = load_results(str(year)).seats

    assert sum(result.values()) == 129
    assert seats.items() <= result.items()


@pytest.mark.parametrize(
    ("year", "surveys", "without_size"), [(2016, 34, 0), (2021, 50, 1), (2026, 41, 1)]
)
def test_the_poll_files_hold_whole_surveys_the_model_can_use(
    year: int, surveys: int, without_size: int
) -> None:
    campaign = CAMPAIGNS[year]
    file = load_polls(campaign)
    ballots = {
        ballot: {
            (poll.pollster, poll.start, poll.end): poll
            for poll in file.polls
            if poll.ballot == ballot
        }
        for ballot in ("constituency", "list")
    }

    assert len(file.polls) == 2 * surveys
    assert ballots["constituency"].keys() == ballots["list"].keys()
    for polls in ballots.values():
        assert sum(poll.sample_size is None for poll in polls.values()) == without_size
    for poll in file.polls:
        assert campaign.as_of - timedelta(days=365) <= poll.end <= campaign.as_of
        # An election result's row has millions of voters.
        assert poll.sample_size is None or 500 < poll.sample_size < 10_000
        assert 90 <= sum(poll.shares.values()) <= 106
        assert poll.shares.keys() >= {"snp", "labour", "conservative", "libdems"}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"end": "2016-05-05"}, "not a poll of the 2016 campaign"),
        ({"start": "2011-05-05"}, "not a poll of the 2016 campaign"),
        ({"ballot": "mayor"}, "unknown ballot or party"),
        ({"shares": {"nobody": 50}}, "unknown ballot or party"),
    ],
)
def test_a_row_that_is_no_campaign_poll_is_refused(
    tmp_path: Path, changes: dict[str, object], message: str
) -> None:
    name = "holyrood-2016-polls.json"
    shutil.copy(INPUTS_DIR / name, tmp_path)
    data = json.loads((tmp_path / name).read_text(encoding="utf-8"))
    data["polls"][0] |= changes
    (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(BacktestError, match=message):
        load_polls(CAMPAIGNS[2016], tmp_path)


def _drop_a_seat(data: dict[str, object]) -> None:
    del data["Paisley"]


def _rename_a_region(data: dict[str, object]) -> None:
    data["Nowhere"] = data.pop("Glasgow")


@pytest.mark.parametrize(
    ("name", "edit"),
    [
        ("holyrood-2016.json", _drop_a_seat),
        ("holyrood-2011-list.json", _rename_a_region),
    ],
)
def test_results_that_do_not_match_the_seats_and_regions_are_refused(
    tmp_path: Path, name: str, edit: Callable[[dict[str, object]], None]
) -> None:
    for path in INPUTS_DIR.glob("*.json"):
        shutil.copy(path, tmp_path)
    load_evidence(CAMPAIGNS[2016], tmp_path)
    data = json.loads((tmp_path / name).read_text(encoding="utf-8"))
    edit(data)
    (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(BacktestError, match="2016: seats or regions do not match"):
        load_evidence(CAMPAIGNS[2016], tmp_path)


# ── What a past forecast is made from ─────────────────────────────────────────


@pytest.mark.parametrize("year", list(CAMPAIGNS))
def test_a_campaign_changes_only_the_polling_day(year: int) -> None:
    live = load_holyrood_poll_average_config()
    campaign = CAMPAIGNS[year]

    settings = campaign_poll_average(campaign)

    assert settings.polling_day == campaign.polling_day != live.polling_day
    assert replace(settings, polling_day=live.polling_day) == live


def test_the_old_average_has_its_own_half_life_window_and_no_pollster_limit(
    evidence: dict[int, Evidence], monkeypatch: pytest.MonkeyPatch
) -> None:
    class CapturedError(Exception):
        pass

    configs: list[HolyroodSimulationConfig] = []

    def capture(_db: object, cfg: HolyroodSimulationConfig, **_: object) -> None:
        configs.append(cfg)
        raise CapturedError

    monkeypatch.setattr("models.holyrood.backtest.run_holyrood_simulation", capture)
    with pytest.raises(CapturedError):
        score_forecast(evidence[2021], CONFIG, old_average=True)

    (cfg,) = configs
    assert cfg.half_life_days == 30
    assert cfg.as_of_date == date(2021, 5, 5)
    assert cfg.since_date == date(2020, 5, 5)  # 365 days earlier.
    assert cfg.poll_average is not None
    assert cfg.poll_average.max_pollster_share == 1.0


def test_flat_swing_moves_every_seat_by_the_same_points() -> None:
    # Party 1 has 60% of the region and loses 36 points, over half its vote. In
    # proportion that would be 80 to 32 and 40 to 16.
    votes = {1: {1: 80.0, 2: 20.0}, 2: {1: 40.0, 2: 60.0}}

    rows = project_constituency_seats(
        votes,
        {1: {1: -36.0, 2: 36.0}},
        {1: 1, 2: 1},
        others_party_ids=(),
        config=flat_swing_config(CONFIG),
    )

    shares = {(row["seat_id"], row["party_id"]): row["vote_total"] for row in rows}
    assert shares == pytest.approx({(1, 1): 44, (1, 2): 56, (2, 1): 4, (2, 2): 96})


def test_ukip_rise_and_ssp_join_the_others(evidence: dict[int, Evidence]) -> None:
    item = evidence[2016]
    day = item.campaign.as_of
    shares: dict[str, float] = {
        "snp": 60, "labour": 28, "others": 2, "ukip": 5, "rise": 1, "ssp": 4,
    }  # fmt: skip
    polls = tuple(_survey(day, day, shares))

    ranges = score_forecast(
        replace(item, polls=polls), replace(CONFIG, simulations=200), simulate=True
    ).ranges

    assert ranges is not None
    assert ranges.list_polls is not None
    for ballot in (ranges.constituency_polls, ranges.list_polls):
        assert {
            ranges.party_names[party]: share for party, share in ballot.averages.items()
        } == pytest.approx({SNP: 60, "Labour": 28, "Others": 12})


def _survey(start: date, end: date, shares: dict[str, float]) -> list[CampaignPoll]:
    return [
        CampaignPoll(ballot, "Late", start, end, 1000, shares)
        for ballot in ("constituency", "list")
    ]


def test_a_forecast_ignores_polls_outside_the_campaign(
    evidence: dict[int, Evidence],
) -> None:
    item = evidence[2021]
    campaign = item.campaign
    landslide: dict[str, float] = {"labour": 90, "snp": 10}
    outside = [
        # Finished on polling day; begun on the day of the last election.
        *_survey(campaign.as_of, campaign.polling_day, landslide),
        *_survey(campaign.last_election, campaign.as_of, landslide),
    ]
    inside = _survey(campaign.as_of, campaign.as_of, landslide)

    before = score_forecast(item, CONFIG)
    unmoved = score_forecast(replace(item, polls=(*item.polls, *outside)), CONFIG)
    moved = score_forecast(replace(item, polls=(*item.polls, *inside)), CONFIG)

    assert unmoved == before
    assert moved.forecast["Labour"] > before.forecast["Labour"]


@pytest.mark.parametrize(("year", "counts"), [(2021, True), (2026, False)])
def test_alba_counts_until_it_stood_down(
    evidence: dict[int, Evidence], year: int, counts: bool
) -> None:
    item = evidence[year]
    day = item.campaign.as_of
    polls = tuple(_survey(day, day, {"alba": 60, "snp": 40}))

    forecast = score_forecast(replace(item, polls=polls), CONFIG).forecast

    assert ("Alba Party" in forecast) is counts


def test_actual_votes_leave_only_the_errors_inside_scotland(
    evidence: dict[int, Evidence],
) -> None:
    settings = replace(CONFIG, simulations=200)

    ranges = score_forecast(
        evidence[2021], settings, given_votes=True, simulate=True
    ).ranges

    assert ranges is not None
    assert ranges.config.sigma_seat == CONFIG.sigma_seat
    assert ranges.config.sigma_lambda_fall == CONFIG.sigma_lambda_fall
    for ballot in ranges.run.scales:
        assert np.allclose(ballot.sampling_sd, 0, atol=1e-3)
        assert not ballot.errors.national_sd.any()
        assert ballot.errors.regional_systematic_sd.any()
    assert ranges.list_polls is not None
    result = evidence[2021].result
    for polls, votes in (
        (ranges.constituency_polls, result.constituencies),
        (ranges.list_polls, result.regions),
    ):
        averages = {
            ranges.party_names[party]: share for party, share in polls.averages.items()
        }
        assert averages == pytest.approx(national_shares(votes))


# ── Changes to the inputs ─────────────────────────────────────────────────────


def test_the_2016_others_can_be_ignored_or_counted_as_greens(
    evidence: dict[int, Evidence],
) -> None:
    item = evidence[2016]
    ignored, greens = without_polled_others(item), with_others_as_greens(item)

    for old, without, renamed in zip(
        item.polls, ignored.polls, greens.polls, strict=True
    ):
        if old.ballot == "list":
            assert old == without == renamed
        else:
            assert "green" not in old.shares
            assert without.shares.keys() == old.shares.keys() - {"others"}
            assert renamed.shares["green"] == old.shares["others"]
            assert "others" not in renamed.shares


def test_filling_in_the_2011_greens_keeps_every_regions_votes(
    evidence: dict[int, Evidence],
) -> None:
    before = evidence[2016].baseline.regions
    after = with_2011_green_votes(evidence[2016]).baseline.regions

    assert sum(GREENS in votes for votes in before.values()) == 2
    for region, votes in after.items():
        assert sum(votes.values()) == sum(before[region].values())
        assert min(votes.values()) >= 0
    assert national_shares(after)[GREENS] == pytest.approx(4.4, abs=0.001)


@pytest.mark.parametrize("year", list(CAMPAIGNS))
def test_corrected_regions_match_their_list_votes(
    evidence: dict[int, Evidence], year: int
) -> None:
    item = evidence[year]
    corrected = with_correct_regions(item)

    def largest_gap(region_by_seat: dict[str, str]) -> float:
        gaps = []
        for election in (item.baseline, item.result):
            for region, votes in election.regions.items():
                constituency_votes = sum(
                    sum(election.constituencies[seat].values())
                    for seat, home in region_by_seat.items()
                    if home == region
                )
                gaps.append(abs(constituency_votes / sum(votes.values()) - 1))
        return max(gaps)

    assert largest_gap(dict(item.region_by_seat)) > 0.09
    assert largest_gap(dict(corrected.region_by_seat)) < 0.06
    moved = {
        seat
        for seat, region in corrected.region_by_seat.items()
        if item.region_by_seat[seat] != region
    }
    assert moved == REGION_CORRECTIONS[item.campaign.map_key].keys()


# ── The report ────────────────────────────────────────────────────────────────


def test_the_committed_report_reproduces(tmp_path: Path) -> None:
    """Rerun every forecast. After a deliberate change, rerun the script itself."""
    output = tmp_path / "report.md"

    assert main(["--output", str(output)]) == 0

    assert output.read_text(encoding="utf-8") == REPORT_PATH.read_text(encoding="utf-8")
    # The default database, which conftest points here, was never opened.
    assert not (tmp_path / "default-guard.db").exists()


def _scores(wrong: dict[int, int]) -> Scores:
    """Scores with *wrong* seats wrong in each year, all won by B and given to A."""
    return {
        year: Score({"A": 60, "B": 69}, {"A": 60 + n, "B": 69 - n}, 0, {"A": (60, 60)})
        for year, n in wrong.items()
    }


def _reading(
    model: dict[int, int],
    *,
    flat: dict[int, int] | None = None,
    old: dict[int, int] | None = None,
    votes: dict[int, int] | None = None,
    flat_votes: dict[int, int] | None = None,
) -> str:
    return "\n".join(
        reading(
            Backtest(
                evidence={},
                from_polls={
                    MODEL: _scores(model),
                    FLAT: _scores(flat or model),
                    OLD_AVERAGE: _scores(old or model),
                },
                from_votes={
                    MODEL: _scores(votes or model),
                    FLAT: _scores(flat_votes or votes or model),
                },
                changed={},
            )
        )
    )


def test_the_flat_swing_verdict_follows_the_largest_gap() -> None:
    model = {2016: 5, 2021: 5}

    # Both totals equal the model's; only the gaps within an election differ.
    assert "too little to tell" in _reading(model, flat={2016: 4, 2021: 6})
    apart = _reading(model, flat={2016: 3, 2021: 7})
    assert "too little to tell" not in apart
    assert "In one election they are 2 seats apart." in apart
    # From the polls the two agree; only the forecasts from the votes differ.
    votes_apart = _reading(model, flat_votes={2016: 3, 2021: 7})
    assert "In one election they are 2 seats apart." in votes_apart


def test_the_reading_says_when_no_range_was_missed() -> None:
    assert "None was missed." in _reading({2016: 0, 2021: 0})


def test_the_worst_years_follow_the_scores() -> None:
    same = _reading({2016: 3, 2021: 7}, votes={2016: 1, 2021: 2})
    differ = _reading({2016: 3, 2021: 7}, votes={2016: 2, 2021: 2})

    assert (
        "**Most seats wrong both ways: 2021,** with 7 from the polls and 2 from the "
        "actual votes. Furthest out from the polls: A in 2021 (7 too many), B in 2021 "
        "(7 too few)."
    ) in same
    assert (
        "**Most seats wrong from the polls: 2021,** with 7. From the actual votes it is "
        "2016 and 2021, with 2."
    ) in differ
    assert "Furthest" not in _reading({2016: 0, 2021: 0})


def test_the_old_average_verdict_names_the_better_and_worse_years() -> None:
    text = _reading({2016: 9, 2021: 4, 2026: 5}, old={2016: 12, 2021: 4, 2026: 4})

    assert (
        "18 seats wrong against 20 for the old one:** better in 2016 (9 against 12); "
        "worse in 2026 (5 against 4); the same in 2021 (4 each)."
    ) in text
    assert "better" not in _reading({2016: 9}, old={2016: 8})


def test_the_chance_of_a_good_score_is_worked_out() -> None:
    # Two or three heads in three tosses: 4 of the 8 outcomes.
    assert chance_of_at_least(2, 3, 0.5) == pytest.approx(0.5)
    # 0.8^16 + 16 x 0.2 x 0.8^15.
    assert chance_of_at_least(15, 16, 0.8) == pytest.approx(0.1407, abs=1e-4)


def _held(held: int, scored: int) -> Scores:
    actual = dict.fromkeys(map(str, range(scored)), 1)
    ranges = {party: (1, 1) if int(party) < held else (2, 2) for party in actual}
    return {2016: Score(actual, actual, 0, ranges)}


def test_the_limits_use_the_count_that_held() -> None:
    text = "\n".join(limits(_held(15, 16)))

    assert "at least 15 times in 16 with a chance of about 14%" in text


@pytest.mark.parametrize("held", [11, 16])
def test_the_limits_are_refused_once_the_score_says_something(held: int) -> None:
    # Ranges that hold 80% of the time all hold 2.8% of the time; ones that hold 90%
    # of the time hold 11 or fewer 1.7% of the time.
    with pytest.raises(BacktestError, match=f"{held} of 16 ranges held"):
        limits(_held(held, 16))


@pytest.mark.parametrize(
    ("unsized", "note"),
    [
        (0, "All gave a sample size."),
        (1, "1 gave no sample size and counts as 1,000 people."),
        (2, "2 gave no sample size and count as 1,000 people each."),
    ],
)
def test_the_sample_size_note_counts_the_surveys(unsized: int, note: str) -> None:
    assert sample_size_note(unsized, 1000) == note


def test_what_moves_names_seats_totals_and_range_ends() -> None:
    before = Score(
        {},
        {"A": 2, "B": 2},
        0,
        {"A": (1, 3), "B": (1, 3)},
        winners={"North": "A", "South": "B"},
        list_seats={"East": {"A": 1}, "West": {"B": 1}},
    )
    swapped = replace(before, list_seats={"East": {"B": 1}, "West": {"A": 1}})
    won = replace(
        before,
        forecast={"A": 3, "B": 1},
        winners={"North": "A", "South": "A"},
        seat_ranges={"A": (1, 4), "B": (1, 3)},
    )
    wider = replace(before, seat_ranges={"A": (0, 3), "B": (1, 3)})

    assert what_moves(before, before) == (
        "No forecast seat and no national range moves."
    )
    assert what_moves(before, swapped) == (
        "Seats: East list seats, A -1, B +1; West list seats, A +1, B -1. "
        "National totals stay the same. No national range moves."
    )
    assert what_moves(before, won) == (
        "Seats: South goes from B to A. National totals: A +1, B -1. "
        "Ranges: A 1 to 3 becomes 1 to 4."
    )
    assert what_moves(before, wider) == (
        "No forecast seat moves. Ranges: A 1 to 3 becomes 0 to 3."
    )


def test_an_output_path_that_cannot_be_written_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("models.holyrood.run_backtest.run_backtest", lambda: None)
    monkeypatch.setattr("models.holyrood.run_backtest.render", lambda _: "report")

    assert main(["--output", str(tmp_path / "missing" / "report.md")]) == 1
    assert "Backtest failed" in capsys.readouterr().err


def test_bad_input_is_an_error_and_writes_no_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail() -> None:
        raise BacktestError("bad input")

    monkeypatch.setattr("models.holyrood.run_backtest.run_backtest", fail)

    assert main(["--output", str(tmp_path / "report.md")]) == 1
    assert "bad input" in capsys.readouterr().err
    assert not (tmp_path / "report.md").exists()
