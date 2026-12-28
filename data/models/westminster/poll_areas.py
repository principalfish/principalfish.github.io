"""Give each region its area's swing when a poll publishes only wide areas.

Some pollsters print one figure for several regions, such as "North". Their importers
store it in every region of the area, so the stored rows are identical. Read as they
stand, those copies turn the regions' known differences into swings: a party on 30%
across an area seems to surge where it was weak and collapse where it was strong.

Here each region gets its own baseline share plus the area's swing: the area's figure
less the area's own baseline share, weighted by votes cast at the baseline election.
Shares are clamped at zero.

Areas are found by their identical rows, not by ``poll_bases.split_from_macro``: polls
stored without regional respondent counts lack that flag.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import dataclass

from models.westminster.regional_correction import turnout_by_region
from models.westminster.westminster_uncertainty import PollKey

_NORTH = frozenset(
    {"North East England", "North West England", "Yorkshire and The Humber"}
)
_MIDLANDS = frozenset({"East Midlands", "West Midlands"})
_SOUTH_COAST = frozenset({"South East England", "South West England"})
_EAST = frozenset({"East of England"})
_LONDON = frozenset({"London"})

# Every area of several regions that a pollster has published. Largest first, so that a
# whole area is matched before a smaller one inside it.
KNOWN_AREAS = tuple(
    sorted(
        (
            _NORTH,
            _MIDLANDS,
            _EAST | _SOUTH_COAST,
            # Ipsos, and ICM in 2017, put the East of England with the Midlands.
            _MIDLANDS | _EAST,
            _SOUTH_COAST,
            # Only in the 2017 to 2024 campaign polls that the backtest reads.
            _SOUTH_COAST | _LONDON,
            _EAST | _LONDON | {"South East England"},
            _MIDLANDS | {"Wales"},
            _NORTH | _MIDLANDS | _EAST | _LONDON | _SOUTH_COAST,
        ),
        key=len,
        reverse=True,
    )
)


@dataclass(frozen=True, slots=True)
class RegionBaseline:
    """The baseline election by region id.

    Attributes:
        names: Region name.
        turnout: Votes cast.
        shares: Shares in percent by party id.
    """

    names: Mapping[int, str]
    turnout: Mapping[int, float]
    shares: Mapping[int, Mapping[int, float]]

    @classmethod
    def from_votes(
        cls,
        names: Mapping[int, str],
        seat_party_vote_totals: Mapping[int, Mapping[int, float]],
        region_by_seat_id: Mapping[int, int | None],
        shares: Mapping[int, Mapping[int, float]],
    ) -> RegionBaseline:
        """Count each region's turnout from votes by seat id then party id."""
        turnout = turnout_by_region(seat_party_vote_totals, region_by_seat_id)
        return cls(names, turnout, shares)


def find_areas(
    shares: Mapping[PollKey, float], region_names: Mapping[int, str]
) -> list[frozenset[int]]:
    """Find the areas a poll published as one figure, as sets of region ids.

    An area is one of :data:`KNOWN_AREAS` whose regions all have the same shares.
    Identical regions that form no known area are taken as a coincidence, and regions
    with no share above zero as unpublished.
    """
    rows: dict[int, dict[int, float]] = defaultdict(dict)
    for (region, party), share in shares.items():
        if region is not None and share > 0:
            rows[region][party] = share
    region_by_name = {region_names.get(region): region for region in rows}
    areas: list[frozenset[int]] = []
    for names in KNOWN_AREAS:
        if not names <= region_by_name.keys():
            continue
        regions = frozenset(region_by_name[name] for name in names)
        first, *others = regions
        if all(rows[region] == rows[first] for region in others) and not any(
            regions & area for area in areas
        ):
            areas.append(regions)
    return areas


def apply_area_swings(
    shares: Mapping[PollKey, float],
    areas: Collection[Collection[int]],
    baseline: RegionBaseline,
) -> dict[PollKey, float]:
    """Return a poll's shares with each area's swing added to its regions' baselines.

    Args:
        shares: Shares in percent by region id (``None`` nationally) then party id,
            holding the area's figure in each of its regions.
        areas: From :func:`find_areas`.
        baseline: The baseline election. An area with a region where no votes were
            cast is left as it is.

    Returns:
        A new mapping with the same keys.
    """
    result = dict(shares)
    for area in areas:
        votes = {region: baseline.turnout.get(region, 0.0) for region in area}
        if min(votes.values()) <= 0:
            continue
        total = sum(votes.values())
        for key, share in shares.items():
            region, party = key
            if region not in votes:
                continue
            before = {
                home: baseline.shares.get(home, {}).get(party, 0.0) for home in votes
            }
            area_before = sum(before[home] * votes[home] for home in votes) / total
            result[key] = max(0.0, before[region] + share - area_before)
    return result
