"""Tests for ``models/westminster/fit_swing_types.py``.

The elections here are small and built to have a known answer. The committed fit is
checked against the real ones in ``test_calibrate_uncertainty.py``.
"""

from __future__ import annotations

import dataclasses
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from models.support.calibration import CalibrationError
from models.support.monte_carlo import (
    centring_sd_ratio,
    centring_weights,
    share_scale_array,
)
from models.support.uncertainty import UncertaintyConfig
from models.westminster import fit_swing_types as script
from models.westminster.backtest import (
    PARTY_IDS,
    BacktestSettings,
    ElectionPair,
    load_pairs,
)
from tests.test_westminster_backtest import two_seat_file

LAB, CON, GREEN, OTHER = (PARTY_IDS[key] for key in ("lab", "con", "green", "other"))
CONFIG = UncertaintyConfig()


def _pair(
    before: dict[int, dict[int, float]], after: dict[int, dict[int, float]]
) -> ElectionPair:
    """An election pair in one region."""
    return ElectionPair(
        "A→B",
        {1: "Wales"},
        dict.fromkeys(before, 1),
        before,
        after,
        {
            seat: max(votes, key=lambda party: votes[party])
            for seat, votes in after.items()
        },
    )


def one_region_pair() -> ElectionPair:
    """The Conservatives halve, at a swing type of 0.5; Labour gains 10, at 0.2.

    Each starts on 40% of the region: 20% in one seat and 60% in the other. In
    proportion, the Conservatives would lose 10 and 30, so at 0.5 they lose 15 and 25;
    Labour would gain 15 and 5, so at 0.2 it gains 11 and 9.
    """
    return _pair(
        {
            1: {LAB: 60, CON: 20, GREEN: 2, OTHER: 18},
            2: {LAB: 20, CON: 60, GREEN: 2, OTHER: 18},
        },
        {
            1: {LAB: 71, CON: 5, GREEN: 6, OTHER: 18},
            2: {LAB: 29, CON: 35, GREEN: 18, OTHER: 18},
        },
    )


def test_every_named_party_that_moved_is_measured() -> None:
    lab, con = script.measure_swing_types({"A→B": one_region_pair()}, CONFIG)

    assert (lab.election, lab.party, lab.cells) == ("A→B", "lab", 2)
    assert (lab.national_swing, lab.measured, lab.rule) == pytest.approx((10, 0.2, 0))
    # Losing half its share is past the point where the rule is fully proportional.
    assert (con.party, con.is_fall) == ("con", True)
    assert (con.national_swing, con.measured, con.rule) == pytest.approx((-20, 0.5, 1))


def test_small_moves_and_small_parties_are_left_out() -> None:
    """The Greens gain 10 points but from 2%; here Labour gains only 1."""
    pair = one_region_pair()
    after: dict[int, dict[int, float]] = {
        1: {LAB: 61, CON: 5, GREEN: 16, OTHER: 18},
        2: {LAB: 21, CON: 35, GREEN: 26, OTHER: 18},
    }

    cases = script.measure_swing_types(
        {"A→B": dataclasses.replace(pair, target_votes=after)}, CONFIG
    )

    assert [case.party for case in cases] == ["con"]


def test_the_fit_needs_all_ten_pairs(tmp_path: Path) -> None:
    with pytest.raises(CalibrationError, match="needs all ten pairs"):
        script.load_fit_pairs(tmp_path / "absent.json")
    with pytest.raises(CalibrationError, match="does not complete the ten pairs"):
        script.load_fit_pairs(two_seat_file(tmp_path))


def test_the_seat_scale_is_recovered() -> None:
    """Seats drawn as the engine draws them, around a swing type of 0.5 for each party.

    The rule alone gives 1 for the Conservatives' fall and 0 for the rises, so the
    parties' own departures from it must not be counted as seat error.
    """
    rng = np.random.default_rng(3)
    parties = (LAB, CON, OTHER)
    con = rng.uniform(25, 55, 3000)
    before = np.stack([85 - con, con, np.full_like(con, 15.0)], axis=1)
    region = before.mean(axis=0)
    swing = np.array([15.0, -20.0, 5.0])
    centre = before + swing + 0.5 * (before * swing / region - swing) * [1, 1, 0]
    centre *= 100 / centre.sum(axis=1, keepdims=True)
    errors = 3.0 * share_scale_array(centre, CONFIG) * rng.standard_normal(centre.shape)
    weights = centring_weights(centre, np.ones_like(centre, dtype=np.bool_))
    after = centre + errors - weights * errors.sum(axis=1, keepdims=True)
    votes = [
        {seat: dict(zip(parties, row, strict=True)) for seat, row in enumerate(table)}
        for table in (before.tolist(), after.tolist())
    ]

    assert script.refit_seat_scale([_pair(*votes)], CONFIG) == pytest.approx(
        3, rel=0.05
    )


def test_the_regional_scale_takes_off_the_sampling_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Polls 3 points out nationally, and 5 more each way in two equal regions.

    Their sampling SD is 1. The national miss is not regional error.
    """
    pair = ElectionPair(
        "2015→2017",
        {1: "Wales", 2: "London"},
        {1: 1, 2: 2},
        {},
        {1: {LAB: 42, CON: 38, OTHER: 20}, 2: {LAB: 32, CON: 48, OTHER: 20}},
        {1: LAB, 2: CON},
    )
    average = np.array([[40.0, 40.0, 20.0]] * 2)
    inputs = SimpleNamespace(
        party_ids=(LAB, CON, OTHER),
        region_ids=(1, 2),
        region_count=2,
        region_average=average,
        region_polled=np.ones((2, 3), dtype=np.bool_),
        region_variance=np.ones((2, 3)),
        seat_region=np.array([0, 1]),
        seat_turnout=np.array([100.0, 100.0]),
    )
    monkeypatch.setattr(script, "load_campaign_polls", lambda _year: [])
    monkeypatch.setattr(
        script, "campaign_projection", lambda *_args: SimpleNamespace(inputs=inputs)
    )
    settings = replace(BacktestSettings.current(), uncertainty=CONFIG)

    sigma = script.refit_regional_scale([2017], {"2015→2017": pair}, settings)

    # Two regions leave one degree of freedom, so the squared SD is 2 x 5² - 1 = 49. An
    # SD of 7 points is put in raw units: over the share scale and the centring ratio.
    scale = share_scale_array(average, CONFIG)
    ratio = centring_sd_ratio(scale, centring_weights(average, inputs.region_polled))
    assert sigma == pytest.approx(7 / (scale * ratio)[0, 0])


def test_the_command_prints_the_cases_and_the_fits(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On the committed pairs alone, which the real command refuses."""
    monkeypatch.setattr(script, "load_fit_pairs", lambda _path: load_pairs())

    assert script.main([]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split()[:3] == ["election", "party", "GB"]
    assert any(line.startswith("2019n→2024   con       -20.4") for line in lines)
    assert any(line.startswith("sigma_lambda_fall ") for line in lines)
    assert any(line.startswith("sigma_lambda_rise ") for line in lines)
    assert "A refit of the other scales, not applied:" in lines


def test_the_command_fails_cleanly_without_the_local_pairs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert script.main(["--extra-pairs", str(tmp_path / "absent.json")]) == 1

    assert "needs all ten pairs" in capsys.readouterr().err
