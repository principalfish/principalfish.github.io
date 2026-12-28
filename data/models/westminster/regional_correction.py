"""Undo the flattening of the English regions in poll crossbreaks.

Polls are weighted to national targets, so their breakdowns show the English regions
closer to each other than elections find them. Left alone, the model reads that as a
party falling where it is strong and rising where it is weak.

The correction applies to the averaged poll shares, before any swing is taken from them.
Each party's share in a region is moved away from its England figure, the mean of the
regions weighted by votes cast at the baseline election, by ``1 ÷ regional_spread_kept``.
It is then clamped at zero, and the region's corrected shares are scaled back to the sum
they had. Scotland, Wales and the national average are left unchanged.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import replace

from models.support.polling import PollAggregation
from models.westminster.westminster_uncertainty import PollKey

ENGLISH_REGIONS = frozenset(
    {
        "East Midlands",
        "East of England",
        "London",
        "North East England",
        "North West England",
        "South East England",
        "South West England",
        "West Midlands",
        "Yorkshire and The Humber",
    }
)


def stretch_from_mean(
    shares: Mapping[int, float], weights: Mapping[int, float], factor: float
) -> dict[int, float]:
    """Multiply each region's distance from the weighted mean by *factor*.

    The weighted mean itself does not move. A result can be negative.
    """
    total = sum(weights[region] for region in shares)
    mean = sum(share * weights[region] for region, share in shares.items()) / total
    return {region: mean + (share - mean) * factor for region, share in shares.items()}


def turnout_by_region(
    seat_party_vote_totals: Mapping[int, Mapping[int, float]],
    region_by_seat_id: Mapping[int, int | None],
) -> dict[int, float]:
    """Votes cast in each region, from votes by seat id then party id."""
    turnout: dict[int, float] = defaultdict(float)
    for seat, votes in seat_party_vote_totals.items():
        region = region_by_seat_id.get(seat)
        if region is not None:
            turnout[region] += sum(votes.values())
    return dict(turnout)


def restore_regional_spread(
    averages: Mapping[PollKey, float],
    region_names: Mapping[int, str],
    region_turnout: Mapping[int, float],
    baseline_region_shares: Mapping[int, Mapping[int, float]],
    *,
    unstretched_parties: Collection[int],
    spread_kept: float,
    distances_in: Mapping[PollKey, float] | None = None,
) -> dict[PollKey, float]:
    """Return the poll averages with the English regions' differences restored.

    A cell is left unchanged when its party has a baseline share somewhere but none in
    that region, as pollsters print stray SNP and Plaid figures in England. The England
    figure is taken over the regions that have a poll average for the party.

    Args:
        averages: Poll averages in percent by region id (``None`` nationally) then
            party id.
        region_names: Region name by id. Only :data:`ENGLISH_REGIONS` are corrected.
        region_turnout: Votes cast in each region at the baseline election.
        baseline_region_shares: Baseline shares in percent by region id then party id.
        unstretched_parties: Parties left unchanged everywhere ("Others").
        spread_kept: How much of the regions' true distance from the England figure
            the crossbreaks show. 1 changes nothing; above 1 pulls them together.
        distances_in: The averages, with the same keys, whose distances from the
            England figure are stretched. The default is *averages*. The backtest
            passes the averages as published, where the regions of one area do not
            differ, to stretch between areas and not inside them.

    Returns:
        A new mapping with the same keys.
    """
    corrected = dict(averages)
    if spread_kept == 1:
        return corrected
    has_baseline = {
        party
        for shares in baseline_region_shares.values()
        for party, share in shares.items()
        if share > 0
    }
    measured = averages if distances_in is None else distances_in
    by_party: dict[int, dict[int, float]] = defaultdict(dict)
    for (region, party), share in averages.items():
        if (
            region is None
            or region_names.get(region) not in ENGLISH_REGIONS
            or region_turnout.get(region, 0.0) <= 0
            or party in unstretched_parties
        ):
            continue
        stands = (
            party not in has_baseline
            or baseline_region_shares.get(region, {}).get(party, 0.0) > 0
        )
        if stands:
            by_party[party][region] = measured[region, party]

    by_region: dict[int, dict[int, float]] = defaultdict(dict)
    for party, shares in by_party.items():
        stretched = stretch_from_mean(shares, region_turnout, 1 / spread_kept)
        for region, share in stretched.items():
            inside_area = averages[region, party] - shares[region]
            by_region[region][party] = max(0.0, share + inside_area)
    for region, clamped in by_region.items():
        total = sum(clamped.values())
        if total <= 0:
            continue
        scale = sum(averages[region, party] for party in clamped) / total
        for party, share in clamped.items():
            corrected[region, party] = share * scale
    return corrected


def correct_regional_averages[Aggregation: PollAggregation[PollKey]](
    aggregation: Aggregation,
    region_names: Mapping[int, str],
    seat_party_vote_totals: Mapping[int, Mapping[int, float]],
    region_by_seat_id: Mapping[int, int | None],
    baseline_region_shares: Mapping[int, Mapping[int, float]],
    *,
    unstretched_parties: Collection[int],
    spread_kept: float,
    distances_in: Mapping[PollKey, float] | None = None,
) -> Aggregation:
    """Apply :func:`restore_regional_spread` to a poll aggregation.

    The swings, the central projection and the simulation all follow from the corrected
    averages. Sampling variances, and which parties count as polled in a region, come
    from the aggregation before this correction, so keep it.

    Args:
        aggregation: The averages before this correction, with area swings applied;
            it is not changed.
        region_names: Region name by id.
        seat_party_vote_totals: Baseline votes by seat id then party id.
        region_by_seat_id: Region id of each seat.
        baseline_region_shares: Baseline shares in percent by region id then party id.
        unstretched_parties: Parties left unchanged everywhere ("Others").
        spread_kept: See :func:`restore_regional_spread`.
        distances_in: See :func:`restore_regional_spread`.
    """
    before = aggregation.averages
    after = restore_regional_spread(
        before,
        region_names,
        turnout_by_region(seat_party_vote_totals, region_by_seat_id),
        baseline_region_shares,
        unstretched_parties=unstretched_parties,
        spread_kept=spread_kept,
        distances_in=distances_in,
    )
    # Unchanged cells keep their exact sums; the swing step reads absent cells as zero.
    sums = defaultdict(float, aggregation.weighted_sums)
    for key, average in after.items():
        if average != before[key]:
            sums[key] = average * aggregation.total_weights[key]
    return replace(aggregation, weighted_sums=sums)
