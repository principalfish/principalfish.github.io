"""Sampling evidence behind the Holyrood poll averages, and what a run's simulations give:
the printed report and the summary stored with the run.

A Holyrood survey is stored as two polls, one per ballot, whose pollsters have different
ids. Both come from the same people, so their sampling errors are related:

- Someone who names a party on one ballot often, but not always, names it on the other.
  ``ballot_sampling_correlation`` in ``poll_sampling_config.json`` says how closely the
  two errors of one survey move together, from 0 (independent) to 1 (shared).
- The averages may not rest on the same surveys, or not with the same weights.
  :func:`survey_overlap` measures that, and scales the setting down.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from itertools import chain
from pathlib import Path

import numpy as np

from models.support.error_budget import SystematicSds, applied_sd, error_row
from models.support.monte_carlo import (
    ErrorDraws,
    FloatArray,
    config_hash,
    deterministic_projection,
    share_scale_array,
    swing_terms,
)
from models.support.persistence import UncertaintyPayload
from models.support.poll_average import PollAveraging
from models.support.poll_bases import PollNInputs, resolve_poll_n
from models.support.polling import PollAggregation
from models.support.two_ballot import (
    TWO_BALLOT_KERNEL_VERSION,
    BallotInputs,
    BallotRanges,
    BallotScales,
    TwoBallotInputs,
    TwoBallotRun,
    list_ballot_config,
)
from models.support.two_ballot_replay import two_ballot_fingerprint
from models.support.uncertainty import (
    AverageVariance,
    EffectiveN,
    UncertaintyConfig,
    UncertaintyConfigError,
    effective_n,
    weighted_average_variance,
)

POLL_SAMPLING_CONFIG_PATH = Path(__file__).with_name("poll_sampling_config.json")


# ── Settings ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class PollSamplingConfig:
    """How Holyrood polls' sampling errors are worked out.

    Attributes:
        default_sample_size: People a poll with no sample size counts as.
        ballot_sampling_correlation: Correlation, from 0 to 1, between the sampling
            errors of a party's two shares in one survey.
    """

    default_sample_size: int
    ballot_sampling_correlation: float

    def __post_init__(self) -> None:
        """Reject values of the wrong type or out of range.

        Raises:
            UncertaintyConfigError: A value is unusable.
        """
        size, correlation = self.default_sample_size, self.ballot_sampling_correlation
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise UncertaintyConfigError(
                f"default_sample_size must be a positive integer, got {size!r}"
            )
        if (
            isinstance(correlation, bool)
            or not isinstance(correlation, int | float)
            or not 0 <= correlation <= 1
        ):
            raise UncertaintyConfigError(
                f"ballot_sampling_correlation must be in [0, 1], got {correlation!r}"
            )


def load_poll_sampling_config(path: Path | None = None) -> PollSamplingConfig:
    """Load the settings, from :data:`POLL_SAMPLING_CONFIG_PATH` when *path* is None.

    Raises:
        UncertaintyConfigError: The file cannot be read, is not a JSON object with
            exactly the two settings, or holds an unusable value.
    """
    config_path = POLL_SAMPLING_CONFIG_PATH if path is None else path
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise UncertaintyConfigError(f"cannot read {config_path}: {err}") from err
    known = {item.name for item in fields(PollSamplingConfig)}
    if not isinstance(data, dict) or data.keys() != known:
        raise UncertaintyConfigError(
            f"{config_path} must hold exactly these settings: "
            f"{', '.join(sorted(known))}"
        )
    return PollSamplingConfig(**data)


def settings_hash(config: UncertaintyConfig, settings: PollSamplingConfig) -> str:
    """Return a short fingerprint of every setting that shapes a run's ranges.

    ``config_hash`` covers *config* alone. Westminster's saved runs are checked against
    it, so the sampling settings are added here instead.
    """
    serialised = json.dumps(
        {"config": config_hash(config), "sampling": asdict(settings)}, sort_keys=True
    )
    return hashlib.sha256(serialised.encode("utf-8")).hexdigest()[:16]


# ── Evidence ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class HolyroodPollSample:
    """One poll's part in one party's average.

    Attributes:
        poll_id: The poll's id.
        survey: What the survey's two polls have in common: the pollster identifier
            without its ballot suffix, and the fieldwork dates. Two polls of one
            ballot can share it.
        pollster: The pollster's name.
        share: The party's share in the poll, in percent.
        weight: The poll's weight in the average, after the limit on one pollster.
        uncapped_weight: Its weight before that limit.
        sample_size: Published sample size, or None.
    """

    poll_id: int
    survey: tuple[str, date, date]
    pollster: str
    share: float
    weight: float
    uncapped_weight: float
    sample_size: int | None


@dataclass(frozen=True, slots=True)
class HolyroodPollAggregation(PollAggregation[int]):
    """One ballot's averages, with the polls behind each party's."""

    samples: dict[int, tuple[HolyroodPollSample, ...]] = field(default_factory=dict)


def poll_sample_size(
    sample: HolyroodPollSample, settings: PollSamplingConfig
) -> tuple[int, bool]:
    """Return how many people the poll counts as, and whether that was assumed."""
    if sample.sample_size is None or sample.sample_size <= 0:
        return settings.default_sample_size, True
    return sample.sample_size, False


def poll_effective_n(
    sample: HolyroodPollSample, settings: PollSamplingConfig, config: UncertaintyConfig
) -> EffectiveN:
    """Work out the poll's effective sample size as Westminster's are.

    Only a total sample size is ever stored for these polls, so it counts people who
    named no party.
    """
    size, _is_assumed = poll_sample_size(sample, settings)
    resolved = effective_n(resolve_poll_n(PollNInputs(size), None, {}), config)
    assert resolved is not None  # A positive size always resolves.
    return resolved


def sampling_variances(
    ballot: HolyroodPollAggregation,
    settings: PollSamplingConfig,
    config: UncertaintyConfig,
) -> dict[int, AverageVariance]:
    """Return the sampling error of each party's average."""
    variances: dict[int, AverageVariance] = {}
    for party, average in ballot.averages.items():
        result = weighted_average_variance(
            [
                (sample.weight, poll_effective_n(sample, settings, config).n_eff)
                for sample in ballot.samples.get(party, ())
            ],
            average,
        )
        if result is not None:
            variances[party] = result
    return variances


def average_effective_n(
    samples: Iterable[HolyroodPollSample],
    settings: PollSamplingConfig,
    config: UncertaintyConfig,
) -> float:
    """Return the size of the one simple random sample as precise as the average."""
    total = squares = 0.0
    for sample in samples:
        total += sample.weight
        squares += sample.weight**2 / poll_effective_n(sample, settings, config).n_eff
    return total**2 / squares


def survey_overlap(
    first: Sequence[HolyroodPollSample],
    second: Sequence[HolyroodPollSample],
    settings: PollSamplingConfig,
    config: UncertaintyConfig,
) -> float:
    """Return how far two averages rest on the same surveys, from 0 to 1.

    This is the correlation of the two sampling errors if each survey's error were the
    same on both ballots: 1 for the same surveys with the same relative weights, 0 with
    none in common. Polls of one ballot that share a pollster and dates count as one
    survey.
    """

    def error_parts(samples: Sequence[HolyroodPollSample]) -> dict[object, float]:
        # Each survey's part of the average's error, in proportion to its SD. The
        # average treats its polls as independent, so their variances add up.
        variances: dict[object, float] = defaultdict(float)
        for sample in samples:
            size = poll_effective_n(sample, settings, config).n_eff
            variances[sample.survey] += sample.weight**2 / size
        return {survey: math.sqrt(value) for survey, value in variances.items()}

    one, two = error_parts(first), error_parts(second)
    size = math.hypot(*one.values()) * math.hypot(*two.values())
    if size == 0:
        return 0.0
    shared = sum(part * two.get(survey, 0.0) for survey, part in one.items())
    return min(1.0, shared / size)


def sampling_correlations(
    constituency: HolyroodPollAggregation,
    list_ballot: HolyroodPollAggregation,
    party_ids: Iterable[int],
    settings: PollSamplingConfig,
    config: UncertaintyConfig,
) -> FloatArray:
    """Return the correlation of each party's two sampling errors, in party order."""
    return np.array(
        [
            settings.ballot_sampling_correlation
            * survey_overlap(
                constituency.samples.get(party, ()),
                list_ballot.samples.get(party, ()),
                settings,
                config,
            )
            for party in party_ids
        ]
    )


# ── Results ───────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class ListCount:
    """What the central forecast shared out one region's list seats from.

    The stored votes are rounded, which can change a close quotient, so these are kept.

    Attributes:
        votes: Projected list votes by party, before rounding.
        constituency_seats: Constituencies won in the region by party.
        winners: The party that took each list seat, in the order won.
    """

    votes: dict[int, float]
    constituency_seats: dict[int, int]
    winners: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class LastElection:
    """The baseline election: what the swings start from.

    Attributes:
        name: The constituency election's name.
        polling_day: Its date. Only polls begun after it count.
        constituency_shares: National constituency shares in percent, by party.
        list_shares: The same for the list.
    """

    name: str
    polling_day: date
    constituency_shares: Mapping[int, float]
    list_shares: Mapping[int, float]


@dataclass(frozen=True, slots=True, eq=False)
class HolyroodRanges:
    """A run's simulations, with what is needed to explain them.

    Attributes:
        as_of_date: The date of the run.
        inputs: What was simulated.
        run: The simulations.
        config: The error settings.
        settings: The sampling settings.
        constituency_polls: The constituency average and its polls.
        list_polls: The same for the list, or None when the list takes the
            constituency swing.
        last_election: The baseline election.
        list_counts: Each region's central list count, by region id.
        excluded_party_ids: Parties not standing, whose polls are ignored.
        others_party_ids: The "Others" aggregate, which can win no list seat.
        party_names: Party names by id.
        region_names: Region names by id.
        seat_names: Seat names by id.
    """

    as_of_date: date
    inputs: TwoBallotInputs
    run: TwoBallotRun
    config: UncertaintyConfig
    settings: PollSamplingConfig
    constituency_polls: HolyroodPollAggregation
    list_polls: HolyroodPollAggregation | None
    last_election: LastElection
    list_counts: Mapping[int, ListCount]
    excluded_party_ids: Collection[int]
    others_party_ids: Collection[int]
    party_names: Mapping[int, str]
    region_names: Mapping[int, str]
    seat_names: Mapping[int, str]


@dataclass(frozen=True, slots=True, eq=False)
class _Ballot:
    """One ballot of a run, with everything its error budget is worked out from.

    ``polls`` is None for a list ballot that takes the constituency swing.
    """

    polls: HolyroodPollAggregation | None
    inputs: BallotInputs
    scales: BallotScales
    config: UncertaintyConfig
    sds: SystematicSds
    baseline_shares: Mapping[int, float]


def _ballots(ranges: HolyroodRanges) -> tuple[_Ballot, _Ballot]:
    """The constituency ballot, then the list ballot."""

    def ballot(
        polls: HolyroodPollAggregation | None,
        inputs: BallotInputs,
        scales: BallotScales,
        config: UncertaintyConfig,
        baseline_shares: Mapping[int, float],
    ) -> _Ballot:
        central = deterministic_projection(inputs.simulation, config).share[0]
        sds = SystematicSds.of(inputs.simulation, scales.errors, central)
        return _Ballot(polls, inputs, scales, config, sds, baseline_shares)

    return (
        ballot(
            ranges.constituency_polls,
            ranges.inputs.constituency,
            ranges.run.scales[0],
            ranges.config,
            ranges.last_election.constituency_shares,
        ),
        ballot(
            ranges.list_polls,
            ranges.inputs.list_ballot,
            ranges.run.scales[1],
            list_ballot_config(ranges.config),
            ranges.last_election.list_shares,
        ),
    )


# ── The stored summary ────────────────────────────────────────────────────────

NOT_STANDING = "Not standing, so its polls are ignored"


def uncertainty_payload(
    ranges: HolyroodRanges, averaging: PollAveraging
) -> UncertaintyPayload:
    """Return the summary to store with the run.

    Votes are the constituency ballot's, and seats are of both kinds. The national block
    and each region's also hold every party's ranges on each ballot (:func:`range_blocks`).
    Only constituencies have a seat block: a list seat's number is a label, not a contest
    of its own.

    The settings, the simulation's version and *averaging* decide where the poll
    tracker's line breaks.

    ``budget`` holds everything behind the averages and the errors. Its ``ballots`` have,
    for the constituency ballot and the list, every poll (``polls``, by id) and every
    party (``parties``): the fields of :func:`models.support.error_budget.error_row` and
    the polls in the party's average. Each region has the same fields without the polls,
    which are Scotland-wide, in its own ``budget``, by ballot then party; and in
    ``list_count`` what the central forecast shared out its list seats from.
    """
    national, blocks = range_blocks(ranges.run)
    national |= {
        "config_hash": settings_hash(ranges.config, ranges.settings),
        "kernel_version": TWO_BALLOT_KERNEL_VERSION,
        "input_hash": two_ballot_fingerprint(ranges.inputs),
        "budget": {
            "poll_average": averaging.to_json(),
            "config": asdict(ranges.config),
            "sampling": asdict(ranges.settings),
            "last_election": {
                "name": ranges.last_election.name,
                "polling_day": ranges.last_election.polling_day.isoformat(),
            },
            "excluded_parties": sorted(ranges.excluded_party_ids),
            "list_takes_constituency_swing": ranges.list_polls is None,
            "shared_error_scope": "errors in the national share before seat projection",
            "sampling_assumption": "one national sampling error, the same in every region",
            "ballots": {
                name: {
                    "polls": _poll_details(ballot.polls, ranges),
                    "parties": _national_rows(ballot, ranges),
                }
                for name, ballot in _named_ballots(ranges)
            },
        },
    }
    budgets = {
        name: _region_rows(ballot, ranges) for name, ballot in _named_ballots(ranges)
    }
    regions: dict[str, object] = {}
    for region in ranges.inputs.constituency.simulation.region_ids:
        count = ranges.list_counts[region]
        regions[str(region)] = {
            **blocks[str(region)],
            "budget": {name: rows[region] for name, rows in budgets.items()},
            "list_count": {
                "votes": {str(p): votes for p, votes in count.votes.items()},
                "constituency_seats": {
                    str(p): seats for p, seats in count.constituency_seats.items()
                },
                "winners": list(count.winners),
                "cannot_win": sorted(ranges.others_party_ids),
            },
        }
    return UncertaintyPayload(national, regions, ranges.run.summary.seats_json())


def range_blocks(
    run: TwoBallotRun,
) -> tuple[dict[str, object], dict[str, dict[str, object]]]:
    """A run's national and regional ranges, each block with its ranges by ballot."""
    regions: dict[str, dict[str, object]] = {}
    for region, block in run.summary.regions_json().items():
        assert isinstance(block, dict)
        regions[region] = block | _ballot_json(run.region_ballots[int(region)])
    return run.summary.national_json() | _ballot_json(run.ballots), regions


def _ballot_json(ballots: BallotRanges) -> dict[str, object]:
    """Each ballot's ranges by party id: seats as [lo, median, hi], votes as [lo, hi].

    They stand beside a block's ``parties``, not in it, because that leaves out a party
    with few constituency votes and no seat in a region, which may have list votes there.
    """
    return {
        "constituency_seats": {
            str(party): list(seats)
            for party, seats in ballots.constituency_seats.items()
        },
        "list_seats": {
            str(party): list(seats) for party, seats in ballots.list_seats.items()
        },
        "list_vote": {
            str(party): [round(lo, 2), round(hi, 2)]
            for party, (lo, hi) in ballots.list_vote.items()
        },
    }


def _named_ballots(ranges: HolyroodRanges) -> tuple[tuple[str, _Ballot], ...]:
    constituency, list_ballot = _ballots(ranges)
    return ("constituency", constituency), ("list", list_ballot)


def _poll_details(
    polls: HolyroodPollAggregation | None, ranges: HolyroodRanges
) -> dict[str, object]:
    """Every poll in the ballot's averages, by id, and the sample size it counts for."""
    details: dict[str, object] = {}
    for sample in chain(*(() if polls is None else polls.samples.values())):
        _, start, end = sample.survey
        size = poll_effective_n(sample, ranges.settings, ranges.config)
        details[str(sample.poll_id)] = {
            "pollster": sample.pollster,
            "fieldwork_start": start.isoformat(),
            "fieldwork_end": end.isoformat(),
            "sample_size": sample.sample_size,
            "is_size_assumed": poll_sample_size(sample, ranges.settings)[1],
            **asdict(size),
        }
    return details


def _evidence(
    party: int, polls: HolyroodPollAggregation, ranges: HolyroodRanges
) -> dict[str, object]:
    """The polls in one party's average, and how precise they make it."""
    samples = polls.samples.get(party, ())
    if not samples:
        return {"poll_count": 0, "polls": []}
    # An average of 0 has a variance of 0, so there is always one.
    variance = sampling_variances(polls, ranges.settings, ranges.config)[party]
    return {
        "poll_count": len(samples),
        "kish_count": variance.kish_count,
        "total_n_eff": variance.total_n_eff,
        "average_n_eff": average_effective_n(samples, ranges.settings, ranges.config),
        "poll_sampling_variance": variance.variance,
        "poll_sampling_sd": variance.sd,
        "polls": [
            {
                "poll_id": sample.poll_id,
                "share": sample.share,
                "weight": sample.weight,
                "uncapped_weight": sample.uncapped_weight,
            }
            for sample in samples
        ],
    }


def _national_rows(ballot: _Ballot, ranges: HolyroodRanges) -> dict[str, object]:
    """Each party's average, swing and errors nationally.

    The regional error largely cancels out over the country, so each row also has the
    errors as they are within any one region (``region_*_sd``). The regions share one
    average, so they are the same in all of them.
    """
    inputs, errors, sds = ballot.inputs.simulation, ballot.scales.errors, ballot.sds
    sampling_sd = ballot.scales.sampling_sd
    rows: dict[str, object] = {}
    for k, party in enumerate(inputs.party_ids):
        polls = ballot.polls
        row = {} if polls is None else _evidence(party, polls, ranges)
        row |= error_row(
            k,
            config=ballot.config,
            national_average=inputs.national_average,
            reference=sds.mean,
            average=float(inputs.national_average[k]),
            baseline=ballot.baseline_shares.get(party, 0.0),
            swing=float(inputs.region_swing[0, k]),
            sampling_source="constituency_ballot" if polls is None else "national",
            sampling_sd=float(sampling_sd[k]),
            sampling_exact=bool(ballot.scales.sampling.exact[0]),
            national_raw_sd=float(errors.national_reach[0, k] * errors.national_sd[k]),
            national_sd=float(sds.national[k]),
            systematic_raw_sd=float(errors.regional_systematic_sd[0, k]),
            systematic_sd=float(sds.regional[k]),
            centring_weight=float(errors.national_region_weight[0, k]),
            polled=bool(inputs.region_polled[0, k]),
            fallback=False,
            eligible=bool(inputs.region_proportional[:, k].any()),
        )
        row["region_national_sd"] = float(sds.national_by_region[0, k])
        row["region_systematic_sd"] = float(sds.regional_by_region[0, k])
        row["region_combined_sd"] = _region_polling_sd(ballot, k)
        row["sampling_correlation"] = float(ranges.inputs.sampling_correlation[k])
        if party in ranges.excluded_party_ids:
            row |= {"poll_average": None, "polling_exclusion": NOT_STANDING}
        elif polls is None or party not in polls.averages:
            # The constituency ballot's average, or no average at all.
            row["poll_average"] = None
        rows[str(party)] = row
    return rows


def _region_polling_sd(ballot: _Ballot, k: int) -> float:
    """SD of all of a party's polling errors within any one region."""
    return math.hypot(
        ballot.scales.sampling_sd[k],
        ballot.sds.national_by_region[0, k],
        ballot.sds.regional_by_region[0, k],
    )


def _region_rows(
    ballot: _Ballot, ranges: HolyroodRanges
) -> dict[int, dict[str, object]]:
    """Each party's swing and errors in each region."""
    inputs, errors, sds = ballot.inputs.simulation, ballot.scales.errors, ballot.sds
    sampling_sd = ballot.scales.sampling_sd
    central = swing_terms(inputs, ErrorDraws.zeros(inputs), ballot.config)
    return {
        region: {
            str(party): error_row(
                k,
                config=ballot.config,
                national_average=inputs.national_average,
                reference=sds.region_mean[r],
                average=float(inputs.region_average[r, k]),
                baseline=float(inputs.region_baseline[r, k]),
                swing=float(inputs.region_swing[r, k]),
                sampling_source="constituency_ballot"
                if ballot.polls is None
                else "national",
                sampling_sd=float(sampling_sd[k]),
                sampling_exact=bool(ballot.scales.sampling.exact[0]),
                national_raw_sd=float(
                    errors.national_reach[r, k] * errors.national_sd[k]
                ),
                national_sd=float(sds.national_by_region[r, k]),
                systematic_raw_sd=float(errors.regional_systematic_sd[r, k]),
                systematic_sd=float(sds.regional_by_region[r, k]),
                centring_weight=float(errors.regional_weight[r, k]),
                polled=bool(inputs.region_polled[r, k]),
                fallback=bool(inputs.region_fallback[r, k]),
                eligible=bool(inputs.region_proportional[r, k]),
            )
            | {
                "fall_fraction": float(central.fall[0, r, k]),
                "proportional_fraction": float(central.fraction[0, r, k]),
                "swing_type_sd": float(central.spread[0, r, k]),
                "region_turnout_weight": float(sds.region_weights[r]),
            }
            | (
                {"poll_average": None, "polling_exclusion": NOT_STANDING}
                if party in ranges.excluded_party_ids
                else {}
            )
            for k, party in enumerate(inputs.party_ids)
        }
        for r, region in enumerate(inputs.region_ids)
    }


# ── The report ────────────────────────────────────────────────────────────────


def ranges_report(ranges: HolyroodRanges, central_seats: Mapping[str, int]) -> str:
    """Describe the simulations and every number that went into them.

    Args:
        ranges: The simulations.
        central_seats: Each party's seats in the central forecast, by name.
    """
    summary, config = ranges.run.summary, ranges.config
    constituency, list_ballot = _ballots(ranges)
    heading = (
        f"\nRanges from {summary.simulations:,} simulations "
        f"(seed {summary.seed}), if an election were held on "
        f"{ranges.as_of_date.isoformat()}"
    )
    sizes = (
        f"Error settings, SD in points at a {config.p_ref:.0%} share: national "
        f"{config.sigma_nat}, regional {config.sigma_reg}, constituency "
        f"{config.sigma_seat}; the national and regional errors use the same draws on "
        "both ballots, each scaled to that ballot's shares"
    )
    lines = [
        heading,
        sizes,
        *_ballot_lines(
            ranges,
            "Constituency ballot",
            ranges.constituency_polls,
            constituency,
            has_local_error=True,
        ),
    ]
    if ranges.list_polls is None:
        lines.append(
            "\nList ballot: no polls, so it takes the constituency swing and the "
            "constituency ballot's polling errors, with no error of its own"
        )
    else:
        lines += _ballot_lines(
            ranges,
            "List ballot",
            ranges.list_polls,
            list_ballot,
            has_local_error=False,
        )
        correlation = ranges.inputs.sampling_correlation
        moved = correlation[ranges.inputs.list_ballot.sampling_variance > 0]
        if moved.size:
            lines.append(
                "Correlation of the two ballots' sampling errors: "
                f"{_span(moved, '.2f')} (setting "
                f"{ranges.settings.ballot_sampling_correlation}, less where the "
                "averages rest on different surveys)"
            )
    lines += _outcome_lines(ranges, central_seats)
    return "\n".join(lines)


def _span(values: FloatArray, spec: str) -> str:
    """The lowest and highest value, or one figure if they read the same."""
    lo, hi = format(float(values.min()), spec), format(float(values.max()), spec)
    return lo if lo == hi else f"{lo} to {hi}"


def _ballot_lines(
    ranges: HolyroodRanges,
    title: str,
    polls: HolyroodPollAggregation,
    ballot: _Ballot,
    *,
    has_local_error: bool,
) -> list[str]:
    settings, config = ranges.settings, ranges.config
    lines = [f"\n{title}"]
    parts: dict[int, tuple[HolyroodPollSample, list[float]]] = {}
    for samples in polls.samples.values():
        total = sum(sample.weight for sample in samples)
        for sample in samples:
            _, weights = parts.setdefault(sample.poll_id, (sample, []))
            weights.append(100 * sample.weight / total)
    for sample, weights in sorted(
        parts.values(), key=lambda part: part[0].survey[2], reverse=True
    ):
        _, start, end = sample.survey
        size, is_assumed = poll_sample_size(sample, settings)
        assumed = " ASSUMED (default_sample_size: none published)" if is_assumed else ""
        lines.append(
            f"  {sample.pollster}, {start.isoformat()} to {end.isoformat()}: "
            f"{size:,} people{assumed}, effective "
            f"{poll_effective_n(sample, settings, config).n_eff:,.0f}; "
            f"{_span(np.array(weights), '.0f')}% of the average's weight"
        )

    inputs, sds = ballot.inputs.simulation, ballot.sds
    sampling_sd = ballot.scales.sampling_sd
    # Every region has the same polled parties and average, so the first stands for all.
    national, regional = sds.national_by_region[0], sds.regional_by_region[0]
    local = applied_sd(
        config.sigma_seat * share_scale_array(sds.mean, config),
        sds.mean / sds.mean.sum(),
    )
    lines.append(
        f"  {'Share, and SD of each error, in points':<40} {'Eff. n':>7} "
        f"{'Sampling':>9} {'National':>9} {'Regional':>9} {'Polling':>8}"
        + (f" {'Local':>6}" if has_local_error else "")
    )
    for k, party in enumerate(inputs.party_ids):
        if not inputs.region_polled[0, k]:
            continue
        average, swing = inputs.national_average[k], inputs.region_swing[0, k]
        label = (
            f"{ranges.party_names[party]}: "
            f"{average - swing:.1f} {swing:+.1f} = {average:.1f}"
        )
        size_behind = average_effective_n(polls.samples[party], settings, config)
        polling = _region_polling_sd(ballot, k)
        lines.append(
            f"  {label:<40} {size_behind:>7,.0f} {sampling_sd[k]:>9.2f} "
            f"{national[k]:>9.2f} {regional[k]:>9.2f} {polling:>8.2f}"
            + (f" {local[k]:>6.2f}" if has_local_error else "")
        )
    return lines


def _outcome_lines(
    ranges: HolyroodRanges, central_seats: Mapping[str, int]
) -> list[str]:
    summary, names = ranges.run.summary, ranges.party_names
    header = (
        f"\n{'Seats, constituency and list':<30} {'Central':>7} "
        f"{f'{summary.interval:.0%} range':>10} {'Majority':>9} {'Largest':>8} "
        f"{'Const. vote':>12} {'List vote':>12}"
    )
    lines = [header, "-" * 94]
    ordered = sorted(
        summary.national.items(),
        key=lambda item: (
            -central_seats.get(names[item[0]], 0),
            -item[1].mean,
            names[item[0]],
        ),
    )
    for party, outcome in ordered:
        list_vote = ranges.run.ballots.list_vote[party]
        if outcome.seats[2] == 0 and max(outcome.vote[1], list_vote[1]) == 0:
            continue
        lo, _median, hi = outcome.seats
        lines.append(
            f"{names[party]:<30} {central_seats.get(names[party], 0):>7} "
            f"{f'{lo} to {hi}':>10} {outcome.p_majority:>9.1%} "
            f"{outcome.p_largest:>8.1%} {_vote(outcome.vote):>12} "
            f"{_vote(list_vote):>12}"
        )
    lines.append(
        f"No majority ({ranges.config.majority_threshold} seats): {summary.p_hung:.1%}"
    )

    lines.append("\nSeats by region, lowest / median / highest of the range")
    for region, size in zip(
        summary.regions, ranges.inputs.region_sizes.tolist(), strict=True
    ):
        outcomes = summary.regions[region]
        lines.append(
            f"  {ranges.region_names[region]} ({size}): "
            + ", ".join(
                f"{names[party]} {'/'.join(map(str, outcomes[party].seats))}"
                for party, _outcome in ordered
                if party in outcomes and outcomes[party].seats[2] > 0
            )
        )
    lines.append("\nChance of winning each constituency (under 1% not shown)")
    for seat in sorted(summary.seats, key=lambda seat_id: ranges.seat_names[seat_id]):
        chances = sorted(
            (
                (outcome.p_win, names[party])
                for party, outcome in summary.seats[seat].items()
            ),
            reverse=True,
        )
        lines.append(
            f"  {ranges.seat_names[seat]}: "
            + ", ".join(f"{name} {p:.0%}" for p, name in chances if p >= 0.01)
        )
    return lines


def _vote(interval: tuple[float, float]) -> str:
    return f"{interval[0]:.1f} to {interval[1]:.1f}"
