"""The swings a forecast used, as its published prediction file carries them.

A forecast's final shares do not give its swings back: clamping at 0 and scaling to
100% have moved them. The prediction page needs the swings to give the forecast's own
seats, so ``results/prediction-simulation.json`` and ``results/holyrood-prediction.json``
hold them, unrounded, under ``swings``.
"""

from __future__ import annotations

from collections.abc import Mapping

# Ballot -> region id -> party id -> swing in points. JSON keys are strings.
SwingsBlock = dict[str, dict[str, dict[str, float]]]

CONSTITUENCY_BALLOT = "constituency"
LIST_BALLOT = "list"


def swings_block(
    ballots: Mapping[str, Mapping[int, Mapping[int, float]]],
) -> SwingsBlock:
    """Return the ``swings`` block for each ballot's swings by region, then party."""
    return {
        ballot: {
            str(region_id): {
                str(party_id): float(swing) for party_id, swing in sorted(row.items())
            }
            for region_id, row in sorted(regions.items())
        }
        for ballot, regions in ballots.items()
    }


def stored_swings(regions: Mapping[str, object] | None) -> SwingsBlock | None:
    """Return the ``swings`` block of a run from its stored region detail.

    Each region's error budget holds every projected party's central swing, "Others"
    included.

    Args:
        regions: The run's decoded ``regions_json``, or None without one.

    Returns:
        The block, or None when any region's swings are not stored: the page then
        works the swings back from the shares.
    """
    if not regions:
        return None
    swings: dict[int, dict[int, float]] = {}
    for region_id, region in regions.items():
        budget = region.get("budget") if isinstance(region, Mapping) else None
        if not isinstance(budget, Mapping) or not budget:
            return None
        row: dict[int, float] = {}
        for party_id, entry in budget.items():
            swing = entry.get("swing") if isinstance(entry, Mapping) else None
            if not isinstance(swing, (int, float)):
                return None
            row[int(party_id)] = swing
        swings[int(region_id)] = row
    return swings_block({CONSTITUENCY_BALLOT: swings})


def add_swings(result_payload: dict[str, object], swings: SwingsBlock | None) -> None:
    """Put the swings in a prediction's result payload, which is unchanged without any.

    Call it before ``link_uncertainty_payload``, whose fingerprint covers them.
    """
    if swings is not None:
        result_payload["swings"] = swings
