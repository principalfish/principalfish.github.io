"""Tests for giving each region its area's swing in polls of wide areas."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping

import pytest

from importers.polls.westminster import (
    deltapoll_import,
    focaldata_import,
    ipsos_import,
    opinium_import,
    survation_import,
    yougov_import,
)
from models.westminster.backtest import FIXTURE_DIR
from models.westminster.poll_areas import (
    KNOWN_AREAS,
    RegionBaseline,
    apply_area_swings,
    find_areas,
)
from models.westminster.regional_correction import ENGLISH_REGIONS
from models.westminster.westminster_uncertainty import PollKey

LAB, CON, SNP = 1, 4, 8
NAMES = dict(enumerate(sorted(ENGLISH_REGIONS), start=1)) | {
    10: "Scotland",
    11: "Wales",
}
IDS = {name: region for region, name in NAMES.items()}
NORTH = frozenset(
    IDS[name]
    for name in ("North East England", "North West England", "Yorkshire and The Humber")
)
MIDLANDS = frozenset(IDS[name] for name in ("East Midlands", "West Midlands"))
SOUTH_COAST = frozenset(
    IDS[name] for name in ("South East England", "South West England")
)
EAST = frozenset({IDS["East of England"]})
# Regions differ in size, and Labour runs from 24% to 64%. The SNP stood in Scotland.
BASELINE = RegionBaseline(
    NAMES,
    {region: 100.0 * region for region in NAMES},
    {region: {LAB: 20.0 + 4 * region, CON: 80.0 - 4 * region} for region in NAMES}
    | {10: {LAB: 40.0, CON: 20.0, SNP: 40.0}},
)


def poll(areas: Mapping[Iterable[int], float]) -> dict[PollKey, float]:
    """A poll as stored: each area's Labour share, copied into every region of it."""
    shares: dict[PollKey, float] = {(None, LAB): 40.0, (None, CON): 55.0}
    for regions, labour in areas.items():
        for region in regions:
            shares |= {
                (region, LAB): labour,
                (region, CON): 95.0 - labour,
                (region, SNP): 0.0,
            }
    return shares


def enter(shares: Mapping[PollKey, float]) -> dict[PollKey, float]:
    return apply_area_swings(shares, find_areas(shares, NAMES), BASELINE)


def area_share(shares: Mapping[PollKey, float], area: frozenset[int]) -> float:
    """Labour's share of the area, weighted by the votes cast in its regions."""
    votes = BASELINE.turnout
    total = sum(votes[region] for region in area)
    return sum(shares[region, LAB] * votes[region] for region in area) / total


def test_each_region_of_an_area_gets_the_same_swing() -> None:
    stored = poll({NORTH: 45.0, EAST: 30.0})
    entered = enter(stored)
    before: dict[PollKey, float] = {
        (region, LAB): BASELINE.shares[region][LAB] for region in NORTH
    }
    swing = 45.0 - area_share(before, NORTH)
    assert abs(swing) > 1
    for region in NORTH:
        assert entered[region, LAB] - before[region, LAB] == pytest.approx(swing)
    assert len({entered[region, LAB] for region in NORTH}) == 3


def test_the_areas_figure_is_kept() -> None:
    entered = enter(poll({NORTH: 45.0, MIDLANDS: 31.0}))
    assert area_share(entered, NORTH) == pytest.approx(45.0)
    assert area_share(entered, MIDLANDS) == pytest.approx(31.0)


def test_shares_are_clamped_at_zero() -> None:
    entered = enter(poll({NORTH: 1.0}))
    assert min(entered.values()) == 0.0
    assert entered[min(NORTH), LAB] == 0.0
    assert entered[max(NORTH), LAB] > 1.0


def test_the_rest_of_the_poll_is_unchanged() -> None:
    stored = poll({NORTH: 45.0, EAST: 30.0, (10,): 25.0, (11,): 35.0})
    entered = enter(stored)
    assert entered.keys() == stored.keys()
    for key in stored:
        assert (entered[key] == stored[key]) is (
            key[0] not in NORTH or key[1] == SNP
        ), key


def test_a_poll_of_nine_separate_regions_is_unchanged() -> None:
    stored = poll({(region,): 30.0 + region for region in range(1, 10)})
    assert find_areas(stored, NAMES) == []
    assert enter(stored) == stored


@pytest.mark.parametrize(
    "names",
    [
        ("London", "North West England"),
        ("North East England", "North West England"),
        ("Scotland", "Wales"),
    ],
)
def test_regions_that_match_outside_a_known_area_are_unchanged(
    names: tuple[str, ...],
) -> None:
    shares: dict[Iterable[int], float] = {
        (region,): 30.0 + region for region in range(1, 12)
    }
    stored = poll(shares) | poll({tuple(IDS[name] for name in names): 44.0})
    assert find_areas(stored, NAMES) == []
    assert enter(stored) == stored


def test_an_unpublished_area_is_not_an_area() -> None:
    zeros: dict[PollKey, float] = {
        (region, party): 0.0 for region in NORTH for party in (LAB, CON)
    }
    stored = zeros | poll({MIDLANDS: 31.0})
    assert find_areas(stored, NAMES) == [MIDLANDS]
    entered = enter(stored)
    assert {key: entered[key] for key in zeros} == zeros


def test_the_common_areas_are_found() -> None:
    areas = [NORTH, MIDLANDS, EAST | SOUTH_COAST]
    stored = poll(dict(zip(areas, (45.0, 31.0, 28.0), strict=True)))
    assert set(find_areas(stored, NAMES)) == set(areas)


def test_the_ipsos_areas_are_found() -> None:
    """Ipsos puts the East of England with the Midlands, not the South."""
    areas = [NORTH, MIDLANDS | EAST, SOUTH_COAST]
    stored = poll(dict(zip(areas, (45.0, 31.0, 28.0), strict=True)))
    assert set(find_areas(stored, NAMES)) == set(areas)
    entered = enter(stored)
    assert area_share(entered, MIDLANDS | EAST) == pytest.approx(31.0)
    assert entered[min(EAST), LAB] != 31.0


def test_an_area_without_baseline_votes_everywhere_is_left_as_stored() -> None:
    stored = poll({NORTH: 45.0})
    turnout = dict(BASELINE.turnout) | {min(NORTH): 0.0}
    baseline = RegionBaseline(NAMES, turnout, BASELINE.shares)
    assert apply_area_swings(stored, find_areas(stored, NAMES), baseline) == stored


def test_a_region_from_elsewhere_is_ignored() -> None:
    stored = poll({NORTH: 45.0, (99,): 45.0})
    assert find_areas(stored, NAMES) == [NORTH]


def test_every_area_a_pollster_publishes_is_known() -> None:
    """The live importers' groupings, and those in the backtest's campaign polls."""
    groupings: list[Iterable[str]] = [
        *deltapoll_import.MACRO_TO_INTERNAL_REGIONS.values(),
        *focaldata_import.MACRO_TO_INTERNAL_REGIONS.values(),
        *ipsos_import.MACRO_REGION_TO_INTERNAL.values(),
        *opinium_import.MACRO_TO_INTERNAL_REGIONS.values(),
        *survation_import.GROUPED_SOURCE_REGION_TO_INTERNAL.values(),
        *yougov_import.MACRO_TO_INTERNAL_REGIONS.values(),
    ]
    layouts = json.loads(
        (FIXTURE_DIR / "polling_areas.json").read_text(encoding="utf-8")
    )
    for layout in layouts.values():
        groupings += layout["areas"].values()
    published = {area for names in groupings if len(area := frozenset(names)) > 1}
    assert published == set(KNOWN_AREAS)
