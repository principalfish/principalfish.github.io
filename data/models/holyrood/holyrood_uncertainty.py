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
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from pathlib import Path

import numpy as np

from models.support.monte_carlo import (
    FloatArray,
    centring_sd_ratio,
    centring_weights,
    config_hash,
    share_scale_array,
)
from models.support.persistence import UncertaintyPayload
from models.support.poll_average import PollAveraging
from models.support.poll_bases import PollNInputs, resolve_poll_n
from models.support.polling import PollAggregation
from models.support.two_ballot import (
    TWO_BALLOT_KERNEL_VERSION,
    BallotInputs,
    BallotScales,
    TwoBallotInputs,
    TwoBallotRun,
)
from models.support.uncertainty import (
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
        weight: The poll's weight in the average, after the limit on one pollster.
        sample_size: Published sample size, or None.
    """

    poll_id: int
    survey: tuple[str, date, date]
    pollster: str
    weight: float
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
) -> float:
    """Return the poll's effective sample size, worked out as Westminster's are.

    Only a total sample size is ever stored for these polls, so it counts people who
    named no party.
    """
    size, _is_assumed = poll_sample_size(sample, settings)
    resolved = effective_n(resolve_poll_n(PollNInputs(size), None, {}), config)
    assert resolved is not None  # A positive size always resolves.
    return resolved.n_eff


def sampling_variances(
    ballot: HolyroodPollAggregation,
    settings: PollSamplingConfig,
    config: UncertaintyConfig,
) -> dict[int, float]:
    """Return the sampling variance of each party's average, in points squared."""
    variances: dict[int, float] = {}
    for party, average in ballot.averages.items():
        result = weighted_average_variance(
            [
                (sample.weight, poll_effective_n(sample, settings, config))
                for sample in ballot.samples.get(party, ())
            ],
            average,
        )
        if result is not None:
            variances[party] = result.variance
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
        squares += sample.weight**2 / poll_effective_n(sample, settings, config)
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
            size = poll_effective_n(sample, settings, config)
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
    party_names: Mapping[int, str]
    region_names: Mapping[int, str]
    seat_names: Mapping[int, str]


def uncertainty_payload(
    ranges: HolyroodRanges, averaging: PollAveraging
) -> UncertaintyPayload:
    """Return the summary to store with the run.

    Votes are the constituency ballot's, and seats are of both kinds. The national block
    also holds ``list_vote``, each party's range on the list ballot. Only constituencies
    have a seat block: which list seat a party takes is an order, not a contest.

    The settings, the simulation's version and *averaging* decide where the poll
    tracker's line breaks.
    """
    summary = ranges.run.summary
    national = summary.national_json() | {
        "config_hash": settings_hash(ranges.config, ranges.settings),
        "kernel_version": TWO_BALLOT_KERNEL_VERSION,
        "list_vote": {
            str(party): [round(lo, 2), round(hi, 2)]
            for party, (lo, hi) in ranges.run.list_vote.items()
        },
        "budget": {"poll_average": averaging.to_json()},
    }
    return UncertaintyPayload(national, summary.regions_json(), summary.seats_json())


def ranges_report(ranges: HolyroodRanges, central_seats: Mapping[str, int]) -> str:
    """Describe the simulations and every number that went into them.

    Args:
        ranges: The simulations.
        central_seats: Each party's seats in the central forecast, by name.
    """
    summary, config = ranges.run.summary, ranges.config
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
            ranges.inputs.constituency,
            ranges.run.scales[0],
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
            ranges.inputs.list_ballot,
            ranges.run.scales[1],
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


def _applied_sd(raw: FloatArray, weights: FloatArray) -> FloatArray:
    """SD of an error once centred so that the parties' errors sum to zero."""
    return raw * np.nan_to_num(centring_sd_ratio(raw, weights), nan=0.0)


def _ballot_lines(
    ranges: HolyroodRanges,
    title: str,
    polls: HolyroodPollAggregation,
    ballot: BallotInputs,
    scales: BallotScales,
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
            f"{poll_effective_n(sample, settings, config):,.0f}; "
            f"{_span(np.array(weights), '.0f')}% of the average's weight"
        )

    inputs, errors = ballot.simulation, scales.errors
    # Every region has the same polled parties and average, so the first stands for all.
    national = _applied_sd(errors.national_sd, errors.national_region_weight[0])
    regional = _applied_sd(errors.regional_systematic_sd[0], errors.regional_weight[0])
    local = _applied_sd(
        config.sigma_seat * share_scale_array(inputs.national_average, config),
        centring_weights(inputs.national_average, inputs.national_polled),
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
        polling = math.hypot(scales.sampling_sd[k], national[k], regional[k])
        lines.append(
            f"  {label:<40} {size_behind:>7,.0f} {scales.sampling_sd[k]:>9.2f} "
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
        list_vote = ranges.run.list_vote[party]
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
