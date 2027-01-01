"""Tests for how a poll average weighs polls by age and by pollster."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from models.holyrood import run_holyrood_uns_model
from models.holyrood.run_holyrood_uns_model import (
    HOLYROOD_POLL_AVERAGE_CONFIG_PATH,
    load_holyrood_poll_average_config,
)
from models.support.poll_average import (
    PollAverageConfig,
    PollAverageConfigError,
    PollAveraging,
    averaging_for,
    cap_pollster_weights,
    half_life_for,
    load_poll_average_config,
    window_days_for,
)
from models.westminster import run_uns_model
from models.westminster.run_uns_model import (
    WESTMINSTER_POLL_AVERAGE_CONFIG_PATH,
    load_westminster_poll_average_config,
)

DAY = date(2029, 5, 3)
UNKNOWN = replace(load_westminster_poll_average_config(), polling_day=None)
KNOWN = replace(UNKNOWN, polling_day=DAY)


# ── Settings ──────────────────────────────────────────────────────────────────


def write(tmp_path: Path, **changes: object) -> Path:
    settings = json.loads(
        WESTMINSTER_POLL_AVERAGE_CONFIG_PATH.read_text(encoding="utf-8")
    )
    path = tmp_path / "poll_average_config.json"
    path.write_text(json.dumps(settings | changes), encoding="utf-8")
    return path


def test_a_polling_day_is_read_as_a_date(tmp_path: Path) -> None:
    config = load_poll_average_config(write(tmp_path, polling_day="2029-05-03"))
    assert config == KNOWN
    assert config.to_json()["polling_day"] == "2029-05-03"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"half_life": 15}, "missing or unknown settings: half_life"),
        ({"half_life_days": "15"}, "half_life_days must be a number"),
        ({"half_life_days": True}, "half_life_days must be a number"),
        ({"half_life_days": 0}, "half_life_days must be positive"),
        ({"half_life_days": float("nan")}, "half_life_days must be positive"),
        ({"half_life_days": 10**400}, "half_life_days is out of range"),
        ({"polling_day_half_life_days": 16}, "at most half_life_days"),
        ({"speed_up_days": 42.0}, "speed_up_days must be an integer"),
        ({"speed_up_days": 0}, "speed_up_days must be positive"),
        ({"window_half_lives": 0}, "window_half_lives must be positive"),
        ({"min_window_days": -1}, "min_window_days must be zero or greater"),
        ({"max_pollster_share": 0}, "max_pollster_share must be in"),
        ({"max_pollster_share": 25}, "max_pollster_share must be in"),
        ({"pollster_share_headroom": 1}, "pollster_share_headroom must be above 1"),
        ({"polling_day": "3 May 2029"}, "polling_day: Invalid isoformat"),
        ({"polling_day": 2029}, "polling_day must be a date or null"),
    ],
)
def test_bad_settings_are_rejected(
    tmp_path: Path, changes: dict[str, object], message: str
) -> None:
    with pytest.raises(PollAverageConfigError, match=message):
        load_poll_average_config(write(tmp_path, **changes))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[]", "must hold a JSON object"),
        ("{", "cannot read"),
        ("{}", "missing or unknown settings: half_life_days"),
    ],
)
def test_a_malformed_file_is_rejected(tmp_path: Path, text: str, message: str) -> None:
    path = tmp_path / "poll_average_config.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(PollAverageConfigError, match=message):
        load_poll_average_config(path)


def test_a_missing_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(PollAverageConfigError, match="cannot read"):
        load_poll_average_config(tmp_path / "absent.json")


def test_each_parliament_has_its_own_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module, name, half_life in (
        (run_uns_model, "WESTMINSTER_POLL_AVERAGE_CONFIG_PATH", 11),
        (run_holyrood_uns_model, "HOLYROOD_POLL_AVERAGE_CONFIG_PATH", 22),
    ):
        folder = tmp_path / name
        folder.mkdir()
        monkeypatch.setattr(module, name, write(folder, half_life_days=half_life))

    assert load_westminster_poll_average_config().half_life_days == 11
    assert load_holyrood_poll_average_config().half_life_days == 22


def test_holyroods_file_is_westminsters_with_its_own_dates_and_window() -> None:
    westminster, holyrood = (
        json.loads(path.read_text(encoding="utf-8"))
        for path in (
            WESTMINSTER_POLL_AVERAGE_CONFIG_PATH,
            HOLYROOD_POLL_AVERAGE_CONFIG_PATH,
        )
    )
    assert holyrood == westminster | {
        "half_life_days": 30.0,
        "min_window_days": 365,
        "polling_day": "2031-05-01",
    }


# ── Age ───────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("days_out", "half_life", "window"),
    [
        (60, 15.0, 60),
        (43, 15.0, 60),
        (42, 15.0, 60),
        (21, 9.5, 38),
        # 4 + 11 x 1/42 days, and four of those rounded up.
        (1, 4.2619, 21),
        (0, 4.0, 21),
        # A run after polling day ignores it.
        (-1, 15.0, 60),
    ],
)
def test_the_half_life_falls_in_a_straight_line_to_polling_day(
    days_out: int, half_life: float, window: int
) -> None:
    as_of = DAY - timedelta(days=days_out)
    assert half_life_for(as_of, KNOWN) == pytest.approx(half_life, abs=1e-4)
    assert averaging_for(as_of, KNOWN) == (half_life_for(as_of, KNOWN), window)


def test_with_no_polling_day_the_half_life_is_15_and_the_window_60() -> None:
    config = load_westminster_poll_average_config()
    assert config.polling_day is None
    for days_out in (60, 21, 0):
        as_of = DAY - timedelta(days=days_out)
        assert averaging_for(as_of, config) == (15.0, 60)


@pytest.mark.parametrize(
    ("days_out", "half_life"), [(1000, 30.0), (42, 30.0), (21, 17.0), (0, 4.0)]
)
def test_holyroods_window_is_a_year_however_near_polling_day(
    days_out: int, half_life: float
) -> None:
    as_of = date(2031, 5, 1) - timedelta(days=days_out)
    assert averaging_for(as_of, load_holyrood_poll_average_config()) == (half_life, 365)


def test_the_window_rounds_up_and_has_a_minimum() -> None:
    assert window_days_for(6.1, UNKNOWN) == 25
    assert window_days_for(5.0, UNKNOWN) == 21


@pytest.mark.parametrize("half_life", [1e6, 1e308])
def test_a_huge_half_life_takes_in_every_poll(half_life: float) -> None:
    assert window_days_for(half_life, UNKNOWN) == date.max.toordinal()


def test_explicit_values_win() -> None:
    assert averaging_for(DAY, KNOWN, half_life_days=10) == (10, 40)
    assert averaging_for(DAY, KNOWN, window_days=60) == (4.0, 60)
    assert averaging_for(DAY, KNOWN, half_life_days=30, window_days=7) == (30, 7)


def identity(
    days_out: int, *, half_life: float | None = None, window: int | None = None
) -> str:
    """The identity of a run so long before polling day, with any explicit values."""
    as_of = DAY - timedelta(days=days_out)
    used, days = averaging_for(
        as_of, KNOWN, half_life_days=half_life, window_days=window
    )
    since = as_of - timedelta(days=days)
    return PollAveraging(
        KNOWN, since, as_of, used, half_life is not None, window is not None
    ).identity


AROUND_POLLING_DAY = (60, 42, 41, 21, 0, -1)


def test_a_polling_day_counts_only_while_it_shortens_the_half_life() -> None:
    as_of = DAY - timedelta(days=60)
    since = as_of - timedelta(days=60)
    unknown = PollAveraging(UNKNOWN, since, as_of, 15.0, False, False).identity
    assert identity(60) == identity(42) == identity(-1) == unknown
    assert identity(41) == identity(21) == identity(0) != unknown


@pytest.mark.parametrize("half_life", [15.0, 9.5, 4.0, 30.0])
@pytest.mark.parametrize("window", [None, 38, 60])
def test_an_explicit_half_life_is_one_rule_on_every_date(
    half_life: float, window: int | None
) -> None:
    """Even on the day when the automatic half-life happens to equal it."""
    found = {
        identity(days, half_life=half_life, window=window)
        for days in AROUND_POLLING_DAY
    }
    assert len(found) == 1
    # Only the usual values are the same rule as automatic ones.
    is_usual = half_life == 15.0 and window in (None, 60)
    assert (found == {identity(60)}) is is_usual


@pytest.mark.parametrize("window", [21, 38, 60, 90])
def test_an_explicit_window_is_one_rule_while_the_half_life_shortens(
    window: int,
) -> None:
    speeding = {identity(days, window=window) for days in (41, 21, 0)}
    assert len(speeding) == 1
    assert speeding != {identity(21)}
    assert (identity(60, window=window) == identity(60)) is (window == 60)


def test_every_setting_in_use_changes_the_identity() -> None:
    as_of = DAY - timedelta(days=10)
    configs = [
        KNOWN,
        replace(KNOWN, half_life_days=16.0),
        replace(KNOWN, polling_day=DAY + timedelta(days=1)),
        replace(KNOWN, polling_day_half_life_days=5.0),
        replace(KNOWN, speed_up_days=30),
        replace(KNOWN, window_half_lives=5.0),
        replace(KNOWN, min_window_days=14),
        replace(KNOWN, max_pollster_share=0.3),
        replace(KNOWN, pollster_share_headroom=1.5),
    ]
    found = set()
    for config in configs:
        half_life, window = averaging_for(as_of, config)
        since = as_of - timedelta(days=window)
        found.add(PollAveraging(config, since, as_of, half_life, False, False).identity)
    assert len(found) == len(configs)


def test_the_fingerprint_of_westminsters_rule_is_the_stored_one() -> None:
    # Stored runs hold this value: another one would break the poll tracker's line.
    config = PollAverageConfig(
        half_life_days=15.0,
        polling_day_half_life_days=4.0,
        speed_up_days=42,
        window_half_lives=4.0,
        min_window_days=21,
        max_pollster_share=0.25,
        pollster_share_headroom=1.25,
        polling_day=None,
    )
    assert (
        PollAveraging.for_run(date(2026, 12, 23), config).identity == "26064d74bd62fe72"
    )


# ── Pollster ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("weights", "expected"),
    [
        # Nobody is over a quarter.
        ([1, 1, 1, 1, 1], [1, 1, 1, 1, 1]),
        # 20 of 40 is cut to 10; the other ten go to the rest in proportion.
        ([20, 8, 4, 4, 4], [10, 10, 20 / 3, 20 / 3, 20 / 3]),
        # The excess of the first pushes the second over in turn.
        ([50, 20, 10, 10, 10], [25, 25, 50 / 3, 50 / 3, 50 / 3]),
        # Fewer than five: the limit is 1.25 over their number.
        ([3], [3]),
        ([9, 1], [6.25, 3.75]),
        ([10, 1, 1], [5, 3.5, 3.5]),
        ([13, 1, 1, 1], [5, 11 / 3, 11 / 3, 11 / 3]),
    ],
)
def test_the_excess_over_the_limit_goes_to_the_others(
    weights: list[float], expected: list[float]
) -> None:
    capped = cap_pollster_weights(dict(enumerate(weights)), UNKNOWN)
    assert list(capped.values()) == pytest.approx(expected)


@pytest.mark.parametrize("count", range(1, 13))
@pytest.mark.parametrize("ratio", [1.0, 1.3, 3.0, 1000.0])
def test_no_pollster_exceeds_the_limit_and_the_total_is_kept(
    count: int, ratio: float
) -> None:
    weights = {f"p{i}": ratio**i for i in range(count)}
    total = sum(weights.values())
    capped = cap_pollster_weights(weights, UNKNOWN)
    limit = 1.25 / count if count < 5 else 0.25
    assert capped.keys() == weights.keys()
    assert max(capped.values()) <= total * limit * (1 + 1e-12)
    assert min(capped.values()) > 0
    assert sum(capped.values()) == pytest.approx(total)
    # The order of the pollsters by weight does not change.
    ranked = list(capped.values())
    assert ranked == sorted(ranked)


def test_weights_within_the_limit_are_left_exactly_as_they_are() -> None:
    weights = {i: 0.1 * (i + 3) for i in range(6)}
    assert cap_pollster_weights(weights, UNKNOWN) == weights
    assert cap_pollster_weights(defaultdict(float), UNKNOWN) == {}


def test_a_limit_of_one_switches_it_off() -> None:
    weights = {1: 99.0, 2: 1.0}
    off = replace(UNKNOWN, max_pollster_share=1.0)
    assert cap_pollster_weights(weights, off) == weights
