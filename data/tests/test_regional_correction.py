"""Tests for undoing the flattening of the English regions in poll crossbreaks."""

from __future__ import annotations

import csv
from collections.abc import Mapping

import pytest

from models.support.polling import PollAggregation
from models.westminster.backtest import POPULATIONS_PATH
from models.westminster.regional_correction import (
    ENGLISH_REGIONS,
    correct_regional_averages,
    restore_regional_spread,
    stretch_from_mean,
)
from models.westminster.westminster_uncertainty import PollKey

LAB, CON, SNP, OTHERS, NEW = 1, 4, 8, 15, 20
NORTH, SOUTH, SCOTLAND, WALES, ULSTER = 1, 2, 3, 4, 5
REGIONS = {
    NORTH: "North East England",
    SOUTH: "London",
    SCOTLAND: "Scotland",
    WALES: "Wales",
    ULSTER: "Northern Ireland",
}
TURNOUT = dict(zip(REGIONS, (100.0, 300.0, 200.0, 50.0, 50.0), strict=True))
# Labour and the Conservatives stood everywhere; the SNP in Scotland alone.
BASELINE = {region: {LAB: 40.0, CON: 50.0, OTHERS: 10.0} for region in REGIONS} | {
    SCOTLAND: {LAB: 30.0, CON: 20.0, SNP: 45.0, OTHERS: 5.0}
}
POLLED: dict[PollKey, float] = {
    (None, LAB): 44.0,
    (None, CON): 46.0,
    (NORTH, LAB): 60.0,
    (NORTH, CON): 30.0,
    (NORTH, OTHERS): 10.0,
    (SOUTH, LAB): 40.0,
    (SOUTH, CON): 50.0,
    (SOUTH, OTHERS): 10.0,
    (SCOTLAND, LAB): 35.0,
    (SCOTLAND, SNP): 65.0,
    (WALES, LAB): 70.0,
    (WALES, CON): 30.0,
    (ULSTER, LAB): 1.0,
}


def restore(
    averages: Mapping[PollKey, float], spread_kept: float = 0.5
) -> dict[PollKey, float]:
    return restore_regional_spread(
        averages,
        REGIONS,
        TURNOUT,
        BASELINE,
        unstretched_parties={OTHERS},
        spread_kept=spread_kept,
    )


def region_total(averages: Mapping[PollKey, float], region: int) -> float:
    return sum(share for (home, _party), share in averages.items() if home == region)


def england(averages: Mapping[PollKey, float], party: int) -> float:
    return (100 * averages[NORTH, party] + 300 * averages[SOUTH, party]) / 400


def test_the_english_regions_are_the_polled_regions_outside_the_other_nations() -> None:
    with POPULATIONS_PATH.open(encoding="utf-8", newline="") as handle:
        names = {row["region"] for row in csv.DictReader(handle)}
    assert names - ENGLISH_REGIONS == {"Scotland", "Wales", "Northern Ireland"}
    assert len(ENGLISH_REGIONS) == 9


def test_the_england_figure_does_not_move_before_any_clamp() -> None:
    shares = {NORTH: 2.0, SOUTH: 30.0}
    stretched = stretch_from_mean(shares, TURNOUT, 2.0)
    # The mean is 23, so distances of -21 and 7 double. The first goes below zero.
    assert stretched == pytest.approx({NORTH: -19.0, SOUTH: 37.0})
    assert (100 * stretched[NORTH] + 300 * stretched[SOUTH]) / 400 == pytest.approx(23)


def test_english_regions_move_away_from_the_england_figure() -> None:
    corrected = restore(POLLED)
    # Labour's England figure is 45, so 15 above and 5 below both double.
    assert corrected[NORTH, LAB] == pytest.approx(75.0)
    assert corrected[SOUTH, LAB] == pytest.approx(35.0)
    assert corrected[NORTH, CON] == pytest.approx(15.0)
    assert corrected[SOUTH, CON] == pytest.approx(55.0)
    for party in (LAB, CON):
        assert england(corrected, party) == pytest.approx(england(POLLED, party))


def test_a_spread_above_one_pulls_the_regions_together() -> None:
    corrected = restore(POLLED, spread_kept=2.0)
    assert corrected[NORTH, LAB] == pytest.approx(52.5)
    assert corrected[SOUTH, LAB] == pytest.approx(42.5)


def test_only_the_distances_measured_are_stretched() -> None:
    """Regions the polls published as one area keep their own difference."""
    published = POLLED | {(NORTH, LAB): 45.0, (SOUTH, LAB): 45.0}
    published |= {(NORTH, CON): 45.0, (SOUTH, CON): 45.0}
    corrected = restore_regional_spread(
        POLLED,
        REGIONS,
        TURNOUT,
        BASELINE,
        unstretched_parties={OTHERS},
        spread_kept=0.5,
        distances_in=published,
    )
    assert corrected == pytest.approx(POLLED)
    assert restore(POLLED)[NORTH, LAB] != pytest.approx(POLLED[NORTH, LAB])


def test_a_factor_of_one_changes_nothing() -> None:
    assert restore(POLLED, spread_kept=1.0) == POLLED


def test_the_rest_of_the_united_kingdom_and_the_national_average_are_untouched() -> (
    None
):
    corrected = restore(POLLED)
    outside = [key for key in POLLED if key[0] not in (NORTH, SOUTH)]
    assert len(outside) == 7
    assert {key: corrected[key] for key in outside} == {
        key: POLLED[key] for key in outside
    }


def test_others_and_a_party_that_stood_only_outside_england_are_untouched() -> None:
    averages = POLLED | {
        (NORTH, OTHERS): 6.0,
        (NORTH, SNP): 1.0,
        (SOUTH, SNP): 0.0,
    }
    corrected = restore(averages)
    for key in ((NORTH, OTHERS), (SOUTH, OTHERS), (NORTH, SNP), (SOUTH, SNP)):
        assert corrected[key] == averages[key]
    assert corrected[NORTH, LAB] != averages[NORTH, LAB]


def test_a_party_new_since_the_baseline_is_stretched() -> None:
    averages = POLLED | {(NORTH, NEW): 20.0, (SOUTH, NEW): 12.0}
    corrected = restore(averages)
    assert corrected[NORTH, NEW] / corrected[SOUTH, NEW] > 20 / 12


def test_shares_stay_above_zero_and_regions_keep_their_totals() -> None:
    averages = POLLED | {
        (NORTH, LAB): 85.0,
        (NORTH, CON): 4.0,
        (NORTH, OTHERS): 7.0,
        (SOUTH, OTHERS): 13.0,
    }
    corrected = restore(averages)
    # 38.5 is the Conservatives' England figure, so doubling the distance goes negative.
    assert corrected[NORTH, CON] == 0.0
    assert min(corrected.values()) >= 0.0
    assert region_total(averages, NORTH) == 96.0
    for region in REGIONS:
        assert region_total(corrected, region) == pytest.approx(
            region_total(averages, region)
        )


def test_a_region_whose_every_share_would_clamp_is_left_as_polled() -> None:
    averages: dict[PollKey, float] = {(NORTH, LAB): 1.0, (SOUTH, LAB): 50.0}
    corrected = restore(averages)
    assert corrected[NORTH, LAB] == 1.0


def test_an_aggregation_is_corrected_through_its_averages() -> None:
    """The England figure is weighted by the baseline election's votes by region."""
    aggregation = PollAggregation(
        {key: share * 2.5 for key, share in POLLED.items()},
        dict.fromkeys(POLLED, 2.5),
        (),
    )
    seats: dict[int, dict[int, float]] = {
        10: {LAB: 60.0, CON: 40.0},
        20: {LAB: 100.0, CON: 50.0},
        21: {LAB: 50.0, CON: 100.0},
        30: {LAB: 999.0},
    }
    region_by_seat = {10: NORTH, 20: SOUTH, 21: SOUTH, 30: None}

    def correct(spread_kept: float) -> PollAggregation[PollKey]:
        return correct_regional_averages(
            aggregation,
            REGIONS,
            seats,
            region_by_seat,
            BASELINE,
            unstretched_parties={OTHERS},
            spread_kept=spread_kept,
        )

    corrected = correct(0.5)
    assert corrected.averages == pytest.approx(restore(POLLED))
    assert corrected.total_weights == aggregation.total_weights
    assert aggregation.averages == pytest.approx(POLLED)
    # Exactly the same sums, so that a model with the correction off is unchanged.
    assert correct(1.0).weighted_sums == aggregation.weighted_sums
    # The swing step looks up averages that no poll reported.
    assert corrected.weighted_sums[SOUTH, NEW] == 0.0
