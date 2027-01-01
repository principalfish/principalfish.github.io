"""Tests for Holyrood's ranges: sampling evidence, the simulation and its report."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Collection
from dataclasses import asdict, replace
from datetime import date, timedelta
from itertools import count
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from core.config import DatabaseConfig
from core.db import Database
from core.schema import ElectionType, Seat
from models.holyrood import (
    holyrood_uncertainty as evidence,
    run_holyrood_uns_model as hmod,
)
from models.holyrood.holyrood_uncertainty import (
    HolyroodPollAggregation,
    HolyroodPollSample,
    HolyroodRanges,
    PollSamplingConfig,
    load_poll_sampling_config,
    ranges_report,
    sampling_correlations,
    sampling_variances,
    survey_overlap,
)
from models.support.history import HistoryRecomputationError
from models.support.io import OutputPublicationError
from models.support.monte_carlo import deterministic_projection
from models.support.persistence import (
    StoredUncertainty,
    UncertaintyPayload,
    load_uncertainty,
)
from models.support.poll_average import PollAveraging
from models.support.public_uncertainty import seat_bands
from models.support.two_ballot import (
    TWO_BALLOT_KERNEL_VERSION,
    BallotInputs,
    TwoBallotInputs,
    TwoBallotRun,
    ballot_scales,
    list_rounds,
    run_two_ballot_simulations,
)
from models.support.two_ballot_replay import (
    TwoBallotFile,
    load_two_ballot_draws,
    replay_election,
    save_two_ballot_draws,
    two_ballot_fingerprint,
)
from models.support.uncertainty import UncertaintyConfigError
from tests import test_holyrood_model as holy
from tests.uk_fixtures import add_poll_with_rows, seed_holyrood_world

CONFIG = replace(holy.SETTINGS, simulations=200, chunk_size=64)
NO_ERRORS = replace(
    CONFIG,
    sigma_nat=0.0,
    sigma_reg=0.0,
    sigma_seat=0.0,
    sigma_lambda_fall=0.0,
    sigma_lambda_rise=0.0,
)
SAMPLING = PollSamplingConfig(default_sample_size=1000, ballot_sampling_correlation=0.8)
AS_OF = date(2026, 5, 30)


# ── Evidence ──────────────────────────────────────────────────────────────────


_POLL_IDS = count(1)


def _sample(
    pollster: str, weight: float, size: int | None = 1500
) -> HolyroodPollSample:
    return HolyroodPollSample(
        poll_id=next(_POLL_IDS),
        survey=(pollster, AS_OF, AS_OF),
        pollster=pollster,
        share=0.0,  # Each party's average replaces it, in _polls.
        weight=weight,
        uncapped_weight=2 * weight,
        sample_size=size,
    )


def _polls(
    averages: dict[int, float], *samples: HolyroodPollSample
) -> HolyroodPollAggregation:
    total = sum(sample.weight for sample in samples)
    return HolyroodPollAggregation(
        {party: share * total for party, share in averages.items()},
        dict.fromkeys(averages, total),
        (),
        {
            party: tuple(replace(sample, share=share) for sample in samples)
            for party, share in averages.items()
        },
    )


@pytest.mark.parametrize("size", [None, 0])
def test_a_missing_sample_size_counts_as_the_setting(size: int | None) -> None:
    unknown = _polls({1: 40.0}, _sample("a", 1.0, size))

    for assumed in (1000, 500):
        settings = replace(SAMPLING, default_sample_size=assumed)
        known = _polls({1: 40.0}, _sample("a", 1.0, assumed))
        assert sampling_variances(unknown, settings, CONFIG) == sampling_variances(
            known, settings, CONFIG
        )
    # 1,000 people: 80% name a party, divided by the design effect of 1.5.
    assert sampling_variances(unknown, SAMPLING, CONFIG)[1].variance == pytest.approx(
        40 * 60 / (1000 * 0.8 / 1.5)
    )


def test_overlap_measures_the_surveys_two_averages_share() -> None:
    a, b, c = (_sample(name, 1.0) for name in "abc")

    def overlap(
        first: list[HolyroodPollSample], second: list[HolyroodPollSample]
    ) -> float:
        return survey_overlap(first, second, SAMPLING, CONFIG)

    assert overlap([a, b], [a, b]) == pytest.approx(1.0)
    assert overlap([a, b], [replace(a, weight=3.0), replace(b, weight=3.0)]) == (
        pytest.approx(1.0)
    )
    assert overlap([a, b], [a]) == pytest.approx(0.5**0.5)
    assert overlap([a], [b, c]) == 0.0
    assert overlap([a], []) == 0.0
    # Two polls on one pollster and dates are both part of the first average's error.
    assert overlap([a, _sample("a", 1.0), b], [b]) == pytest.approx(3**-0.5)


def test_the_correlation_is_the_setting_times_the_overlap() -> None:
    a, b = _sample("a", 1.0), _sample("b", 1.0)
    first = _polls({1: 40.0, 2: 30.0, 3: 20.0}, a, b)
    second = replace(
        _polls({1: 40.0, 2: 30.0}, a, b), samples={1: (a, b), 2: (a,), 3: ()}
    )

    correlations = sampling_correlations(first, second, (3, 1, 2), SAMPLING, CONFIG)

    np.testing.assert_allclose(correlations, [0.0, 0.8, 0.8 * 0.5**0.5])


def test_collected_polls_keep_their_limited_weights_and_sample_sizes(
    db: Database,
) -> None:
    world = seed_holyrood_world(db)
    snp = world.party_ids["Scottish National Party"]
    for suffix in ("_holyrood", "_holyrood_list"):
        for name, weight, size in (("big", 9.0, 2000), ("small", 1.0, None)):
            add_poll_with_rows(
                db,
                map_id=world.map_id,
                pollster_identifier=f"{name}{suffix}",
                pollster_name=name,
                pollster_weight=weight,
                fieldwork_end=AS_OF,
                national={snp: 40.0},
                sample_size=size,
            )
    baseline = hmod._baseline_election(db, world.constituency_election_name)

    ballots = hmod.collect_ballots(db, baseline, holy._simulation_config(world))

    for ballot in ballots:
        samples = {sample.pollster: sample for sample in ballot.samples[snp]}
        assert {name: s.sample_size for name, s in samples.items()} == {
            "big": 2000,
            "small": None,
        }
        # Two pollsters: neither can have more than 1.25 / 2 of the weight.
        assert samples["big"].weight / ballot.total_weights[snp] == pytest.approx(0.625)
    # The two polls of one survey are recognised across their two pollster ids.
    surveys = [{sample.survey for sample in b.samples[snp]} for b in ballots]
    assert surveys[0] == surveys[1]
    assert len(surveys[0]) == 2


# ── Settings ──────────────────────────────────────────────────────────────────


def test_the_committed_settings() -> None:
    assert load_poll_sampling_config() == SAMPLING


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"default_sample_size": 0}, "positive integer"),
        ({"default_sample_size": 1000.5}, "positive integer"),
        ({"ballot_sampling_correlation": 1.01}, r"in \[0, 1\]"),
        ({"ballot_sampling_correlation": "high"}, r"in \[0, 1\]"),
        ({"typo": 1}, "exactly these settings"),
        (None, "cannot read"),
    ],
)
def test_unusable_settings_are_an_error(
    tmp_path: Path, change: dict[str, object] | None, message: str
) -> None:
    path = tmp_path / "poll_sampling_config.json"
    if change is not None:
        values = {"default_sample_size": 1000, "ballot_sampling_correlation": 0.8}
        path.write_text(json.dumps(values | change), encoding="utf-8")

    with pytest.raises(UncertaintyConfigError, match=message):
        load_poll_sampling_config(path)


# ── The 2026 result, simulated ────────────────────────────────────────────────

CONSTITUENCY_AVERAGE = {
    "snp": 33.0,
    "labour": 21.0,
    "reform": 19.0,
    "conservative": 9.0,
    "libdems": 10.0,
    "green": 6.0,
    "others": 2.0,
}
LIST_AVERAGE = CONSTITUENCY_AVERAGE | {"snp": 26.0, "green": 13.0}


def _result_baseline() -> tuple[hmod.HolyroodBaseline, dict[str, int]]:
    """The published 2026 votes, and the party ids used for them."""
    constituencies = holy._read_json(holy.INPUTS_DIR / "holyrood-2026.json")
    regions = holy._read_json(holy.INPUTS_DIR / "holyrood-2026-list.json")
    region_of = holy._read_json(holy.INPUTS_DIR / "constituency_regions.json")["12"][
        "seats"
    ]
    keys = sorted({key for region in regions.values() for key in region["regionVotes"]})
    parties = {key: number for number, key in enumerate(keys, start=1)}
    # Not in id order, which the engine needs and so must put right.
    region_ids = {name: 20 - number for number, name in enumerate(regions)}
    seat_ids = {name: number for number, name in enumerate(constituencies, start=1)}
    list_seats = {
        region_id: [
            hmod.SeatRef(1000 * region_id + number, region_id, f"{name} List {number}")
            for number in range(1, hmod.LIST_SEATS_PER_REGION + 1)
        ]
        for name, region_id in region_ids.items()
    }
    seats = [seat for region_seats in list_seats.values() for seat in region_seats]
    for name, seat_id in seat_ids.items():
        seats.append(hmod.SeatRef(seat_id, region_ids[region_of[name]], name))
    return (
        hmod.HolyroodBaseline(
            constituency_votes={
                seat_ids[name]: {
                    parties[key]: float(party["total"])
                    for key, party in seat["partyInfo"].items()
                }
                for name, seat in constituencies.items()
            },
            list_votes={
                region_ids[name]: {
                    parties[key]: float(votes)
                    for key, votes in region["regionVotes"].items()
                }
                for name, region in regions.items()
            },
            list_seats_by_region=list_seats,
            seats=seats,
            party_names={number: key for key, number in parties.items()},
            others_party_ids={parties["others"]},
            list_winners={},
        ),
        parties,
    )


BASELINE, PARTIES = _result_baseline()


def _national_shares(votes: dict[int, dict[int, float]]) -> dict[int, float]:
    """Each party's share in percent of all the votes."""
    totals = dict.fromkeys(PARTIES.values(), 0.0)
    for row in votes.values():
        for party, value in row.items():
            totals[party] += value
    size = sum(totals.values())
    return {party: 100 * value / size for party, value in totals.items()}


def _forecast(
    *,
    list_polls: bool = True,
    list_surveys: Collection[str] = ("a", "b"),
    excluded_party_ids: Collection[int] = (),
) -> tuple[hmod.HolyroodSimulationConfig, hmod.BallotAggregations, TwoBallotInputs]:
    """A forecast from made-up polls on the 2026 result, and its simulation inputs."""

    def polls(
        shares: dict[str, float], surveys: Collection[str] = ("a", "b")
    ) -> HolyroodPollAggregation:
        named = {PARTIES[key]: share for key, share in shares.items()}
        samples = (_sample("a", 2.0), _sample("b", 1.0, None))
        return _polls(named, *(s for s in samples if s.pollster in surveys))

    def swings(
        shares: dict[str, float], votes: dict[int, dict[int, float]]
    ) -> dict[int, dict[int, float]]:
        return hmod.compute_holyrood_swings(
            _national_shares(votes),
            {PARTIES[key]: share for key, share in shares.items()},
            set(BASELINE.list_votes),
        )

    cfg = holy._config(
        swing_by_region_party=swings(CONSTITUENCY_AVERAGE, BASELINE.constituency_votes),
        list_swing_by_region_party=(
            swings(LIST_AVERAGE, BASELINE.list_votes) if list_polls else {}
        ),
        uncertainty=CONFIG,
    )
    ballots = (
        polls(CONSTITUENCY_AVERAGE),
        (
            polls(LIST_AVERAGE, list_surveys)
            if list_polls
            else HolyroodPollAggregation({}, {}, ())
        ),
    )
    inputs = hmod.simulation_inputs(
        BASELINE,
        cfg,
        ballots,
        excluded_party_ids=excluded_party_ids,
        config=CONFIG,
        settings=SAMPLING,
    )
    return cfg, ballots, inputs


def _without_sampling(ballot: BallotInputs) -> BallotInputs:
    return replace(ballot, sampling_variance=np.zeros_like(ballot.sampling_variance))


@pytest.mark.parametrize("list_polls", [True, False])
def test_without_errors_every_simulation_is_the_central_forecast(
    list_polls: bool,
) -> None:
    cfg, _ballots, inputs = _forecast(list_polls=list_polls)
    inputs = replace(
        inputs,
        constituency=_without_sampling(inputs.constituency),
        list_ballot=_without_sampling(inputs.list_ballot),
    )
    constituency_rows = hmod.project_constituency_seats(
        BASELINE.constituency_votes,
        cfg.swing_by_region_party,
        BASELINE.region_by_seat_id,
        others_party_ids=BASELINE.others_party_ids,
        config=CONFIG,
    )
    list_rows = hmod.project_list_seats(
        BASELINE.list_votes,
        hmod.collect_constituency_wins(constituency_rows, BASELINE.region_by_seat_id),
        BASELINE.list_seats_by_region,
        cfg.list_swing_by_region_party or cfg.swing_by_region_party,
        others_party_ids=BASELINE.others_party_ids,
    )

    run = run_two_ballot_simulations(inputs, NO_ERRORS, 1)

    simulation = inputs.constituency.simulation
    parties, regions = simulation.party_ids, simulation.region_ids
    for rows, seats in (
        (constituency_rows, run.seats - run.list_seats),
        (list_rows, run.list_seats),
    ):
        expected = np.zeros((len(regions), len(parties)), dtype=int)
        for row in rows:
            if row["elected"]:
                region = BASELINE.region_by_seat_id[row["seat_id"]]
                assert region is not None
                expected[regions.index(region), parties.index(row["party_id"])] += 1
        assert expected.sum() in (73, 56)
        np.testing.assert_array_equal(seats, np.broadcast_to(expected, seats.shape))
    for rows, shares in (
        (constituency_rows, run.constituency_shares),
        # Each of a region's list seats repeats its votes, so all count alike.
        (list_rows, run.list_shares),
    ):
        votes = np.array(
            [
                sum(row["vote_total"] for row in rows if row["party_id"] == party)
                for party in parties
            ]
        )
        np.testing.assert_allclose(
            shares,
            np.broadcast_to(100 * votes / votes.sum(), shares.shape),
            atol=1e-9,
        )
    winners = {
        row["seat_id"]: row["party_id"] for row in constituency_rows if row["elected"]
    }
    for seat, outcomes in run.summary.seats.items():
        assert outcomes[winners[seat]].p_win == 1.0


@pytest.fixture(scope="module")
def simulated() -> tuple[TwoBallotInputs, TwoBallotRun]:
    _cfg, _ballots, inputs = _forecast()
    return inputs, run_two_ballot_simulations(
        inputs, CONFIG, AS_OF.toordinal(), keep_raw=True
    )


def test_every_simulation_fills_all_129_seats(
    simulated: tuple[TwoBallotInputs, TwoBallotRun],
) -> None:
    inputs, run = simulated

    assert inputs.region_sizes.sum() == 129
    assert (run.seats.sum(axis=(1, 2)) == 129).all()
    np.testing.assert_array_equal(
        run.seats.sum(axis=2),
        np.broadcast_to(inputs.region_sizes, run.seats.shape[:2]),
    )
    assert (run.list_seats.sum(axis=2) == 7).all()
    # The simulations do differ.
    assert len(np.unique(run.seats.sum(axis=1), axis=0)) > 100


def test_regional_seats_add_up_to_national(
    simulated: tuple[TwoBallotInputs, TwoBallotRun],
) -> None:
    _, run = simulated
    summary = run.summary

    for k, party in enumerate(run.ballots.list_vote):
        national = summary.national[party]
        assert national.mean == pytest.approx(run.seats[:, :, k].sum(axis=1).mean())
        assert national.mean == pytest.approx(
            sum(row[party].mean for row in summary.regions.values() if party in row)
        )


def test_others_wins_no_list_seat_but_keeps_its_votes(
    simulated: tuple[TwoBallotInputs, TwoBallotRun],
) -> None:
    inputs, run = simulated
    others = inputs.constituency.simulation.party_ids.index(PARTIES["others"])

    assert not run.list_seats[:, :, others].any()
    assert run.list_shares[:, others].max() > 0


@pytest.mark.parametrize(
    ("list_surveys", "overlap"),
    [
        (("a", "b"), 1.0),
        # The part of the constituency average's sampling variance that is survey a's.
        # Its weight is 2 and b's 1; their effective sizes are 800 and 1600 / 3.
        (("a",), ((4 / 800) / (4 / 800 + 3 / 1600)) ** 0.5),
    ],
)
def test_a_runs_sampling_correlation_is_the_setting_times_the_overlap(
    list_surveys: tuple[str, ...], overlap: float
) -> None:
    _, _, inputs = _forecast(list_surveys=list_surveys)

    party_ids = inputs.constituency.simulation.party_ids
    polled = [party_ids.index(PARTIES[key]) for key in CONSTITUENCY_AVERAGE]
    np.testing.assert_allclose(inputs.sampling_correlation[polled], 0.8 * overlap)


def test_a_list_without_polls_takes_the_constituency_errors() -> None:
    _, _, inputs = _forecast(list_polls=False)
    first, second = inputs.constituency, inputs.list_ballot

    assert (inputs.sampling_correlation == 1).all()
    np.testing.assert_array_equal(first.sampling_variance, second.sampling_variance)
    for name in ("region_swing", "region_average", "national_average", "region_polled"):
        np.testing.assert_array_equal(
            getattr(first.simulation, name), getattr(second.simulation, name)
        )


# ── The report ────────────────────────────────────────────────────────────────


def _ranges(
    cfg: hmod.HolyroodSimulationConfig,
    ballots: hmod.BallotAggregations,
    inputs: TwoBallotInputs,
    run: TwoBallotRun,
    *,
    excluded_party_ids: Collection[int] = (),
) -> HolyroodRanges:
    const_projected = hmod.project_constituency_seats(
        BASELINE.constituency_votes,
        cfg.swing_by_region_party,
        BASELINE.region_by_seat_id,
        others_party_ids=BASELINE.others_party_ids,
        config=CONFIG,
    )
    list_projected = hmod.project_list_seats(
        BASELINE.list_votes,
        hmod.collect_constituency_wins(const_projected, BASELINE.region_by_seat_id),
        BASELINE.list_seats_by_region,
        cfg.list_swing_by_region_party or cfg.swing_by_region_party,
        others_party_ids=BASELINE.others_party_ids,
    )
    return HolyroodRanges(
        as_of_date=AS_OF,
        inputs=inputs,
        run=run,
        config=CONFIG,
        settings=SAMPLING,
        constituency_polls=ballots[0],
        list_polls=ballots[1] if cfg.list_swing_by_region_party else None,
        last_election=evidence.LastElection(
            "The last election",
            date(2026, 5, 7),
            _national_shares(BASELINE.constituency_votes),
            _national_shares(BASELINE.list_votes),
        ),
        list_counts=hmod.central_list_counts(const_projected, list_projected, BASELINE),
        excluded_party_ids=excluded_party_ids,
        others_party_ids=BASELINE.others_party_ids,
        party_names=BASELINE.party_names,
        region_names={region: f"Region {region}" for region in BASELINE.list_votes},
        seat_names={seat.id: seat.seat_name for seat in BASELINE.seats},
    )


@pytest.fixture(scope="module")
def ranges(simulated: tuple[TwoBallotInputs, TwoBallotRun]) -> HolyroodRanges:
    cfg, ballots, _inputs = _forecast()
    return _ranges(cfg, ballots, *simulated)


def _centred_sd(sigma: float, averages: dict[str, float], party: str) -> float:
    """SD of the party's error once the errors are made to sum to zero.

    Each party's own error has SD *sigma* at a 30% share, and it absorbs the total of
    all the errors in proportion to its share.
    """
    shares = np.array(list(averages.values())) / 100
    raw = sigma * np.sqrt(shares * (1 - shares) / (0.3 * 0.7))
    weight = averages[party] / sum(averages.values())
    is_party = np.array([key == party for key in averages])
    return float(np.linalg.norm((is_party - weight) * raw))


def _projected_shares(ballot: BallotInputs) -> dict[str, float]:
    """The central forecast's national shares in percent, by party."""
    simulation = ballot.simulation
    shares = deterministic_projection(simulation, CONFIG).share[0]
    mean = np.average(shares, axis=0, weights=simulation.seat_turnout)
    return {
        BASELINE.party_names[party]: float(share)
        for party, share in zip(simulation.party_ids, mean, strict=True)
    }


def test_the_report_prints_the_evidence_and_errors_of_each_ballot(
    ranges: HolyroodRanges,
) -> None:
    report = ranges_report(ranges, {})
    constituency, list_ballot = report.split("\nList ballot\n")
    list_ballot, _outcomes = list_ballot.split("\nSeats, constituency and list")

    # 1,500 and 1,000 people: 80% name a party, divided by the design effect of 1.5.
    # Their weights in the average are 2 and 1.
    size = 3**2 / (2**2 / 800 + 1**2 / (1000 * 0.8 / 1.5))
    errors = ["Sampling", "National", "Regional", "Polling"]
    for text, averages, votes, ballot, scales, columns in (
        (
            constituency,
            CONSTITUENCY_AVERAGE,
            BASELINE.constituency_votes,
            ranges.inputs.constituency,
            ranges.run.scales[0],
            [*errors, "Local"],
        ),
        (
            list_ballot,
            LIST_AVERAGE,
            BASELINE.list_votes,
            ranges.inputs.list_ballot,
            ranges.run.scales[1],
            errors,
        ),
    ):
        weights = re.findall(
            r"^  (\w), .*; (\d+)% of the average's weight$", text, re.MULTILINE
        )
        assert sorted(weights) == [("a", "67"), ("b", "33")]

        (header,) = re.findall(
            r"^  Share, and SD of .* in points +(.*)$", text, re.MULTILINE
        )
        assert re.split(r" {2,}", header) == ["Eff. n", *columns]
        rows = dict(re.findall(r"^  (\w+): (.* = .*)$", text, re.MULTILINE))
        assert rows.keys() == averages.keys()
        total = sum(sum(seat.values()) for seat in votes.values())
        for name, share in averages.items():
            before, swing, equals, average, eff_n, *sds = rows[name].split()

            party = PARTIES[name]
            k = ballot.simulation.party_ids.index(party)
            won = sum(seat.get(party, 0.0) for seat in votes.values())
            baseline = 100 * won / total
            assert (before, swing) == (f"{baseline:.1f}", f"{share - baseline:+.1f}")
            assert swing == f"{ballot.simulation.region_swing[0, k]:+.1f}"
            assert (equals, average) == ("=", f"{share:.1f}")
            assert eff_n == f"{size:,.0f}"

            sampling = (share * (100 - share) / size) ** 0.5
            assert sampling == pytest.approx(scales.sampling_sd[k])
            national = _centred_sd(CONFIG.sigma_nat, averages, name)
            regional = _centred_sd(CONFIG.sigma_reg, averages, name)
            polling = (sampling**2 + national**2 + regional**2) ** 0.5
            expected = [sampling, national, regional, polling]
            if "Local" in columns:
                # Sized by the projected shares, which every party has.
                projected = _projected_shares(ballot)
                expected.append(_centred_sd(CONFIG.sigma_seat, projected, name))
            assert sds == [f"{sd:.2f}" for sd in expected]

    assert "Correlation of the two ballots' sampling errors: 0.80 (setting 0.8," in (
        list_ballot
    )


def test_the_report_prints_the_runs_own_numbers(ranges: HolyroodRanges) -> None:
    inputs, run = ranges.inputs, ranges.run
    # Made up, so that they cannot be mistaken for a simulated number.
    central = {name: 100 + number for name, number in PARTIES.items()}

    lines = ranges_report(ranges, central).splitlines()

    summary = run.summary
    row = re.compile(
        r"(\w+) +(\d+) +(\d+) to (\d+) +([\d.]+)% +([\d.]+)% "
        r"+([\d.]+) to ([\d.]+) +([\d.]+) to ([\d.]+)"
    )
    rows = [match.groups() for line in lines if (match := row.fullmatch(line))]
    expected = []
    for name in sorted(PARTIES, key=lambda key: -central[key]):
        outcome = summary.national[PARTIES[name]]
        expected.append(
            (
                name,
                str(central[name]),
                str(outcome.seats[0]),
                str(outcome.seats[2]),
                f"{100 * outcome.p_majority:.1f}",
                f"{100 * outcome.p_largest:.1f}",
                *(f"{share:.1f}" for share in outcome.vote),
                *(f"{share:.1f}" for share in run.ballots.list_vote[PARTIES[name]]),
            )
        )
    assert rows == expected
    # The columns can be told apart.
    snp = summary.national[PARTIES["snp"]]
    assert 0 < snp.p_majority < snp.p_largest
    assert f"No majority (65 seats): {summary.p_hung:.1%}" in lines

    region = inputs.constituency.simulation.region_ids[0]
    (line,) = [text for text in lines if text.startswith(f"  Region {region} ")]
    match = re.fullmatch(rf"  Region {region} \((\d+)\): (.*)", line)
    assert match is not None
    size, held = match.groups()
    assert int(size) == inputs.region_sizes[0]
    assert dict(part.split(" ") for part in held.split(", ")) == {
        BASELINE.party_names[party]: "/".join(map(str, outcome.seats))
        for party, outcome in summary.regions[region].items()
        if outcome.seats[2] > 0
    }

    # The least certain constituency, so that several parties have a chance.
    seat = min(
        summary.seats, key=lambda s: max(o.p_win for o in summary.seats[s].values())
    )
    prefix = f"  {ranges.seat_names[seat]}: "
    (line,) = [text for text in lines if text.startswith(prefix)]
    chances = {
        BASELINE.party_names[party]: outcome.p_win
        for party, outcome in summary.seats[seat].items()
        if outcome.p_win >= 0.01
    }
    assert len(chances) > 1
    printed = [part.split(" ") for part in line.removeprefix(prefix).split(", ")]
    assert dict(printed) == {name: f"{p:.0%}" for name, p in chances.items()}
    order = [chances[name] for name, _ in printed]
    assert order == sorted(order, reverse=True)


# ── The stored budget ─────────────────────────────────────────────────────────


def _payload(ranges: HolyroodRanges) -> tuple[dict[str, Any], dict[str, Any]]:
    """The national and regional blocks stored for *ranges*, as read back."""
    averaging = PollAveraging.for_run(AS_OF, hmod.load_holyrood_poll_average_config())
    payload = evidence.uncertainty_payload(ranges, averaging)
    national, regions = json.loads(json.dumps([payload.national, payload.regions]))
    return national, regions


def test_every_partys_ranges_by_ballot_are_stored(ranges: HolyroodRanges) -> None:
    national, regions = _payload(ranges)

    run = ranges.run
    parties = {str(party) for party in PARTIES.values()}
    assert regions.keys() == {str(region) for region in run.region_ballots}
    for block, ballots in (
        (national, run.ballots),
        *((regions[str(region)], area) for region, area in run.region_ballots.items()),
    ):
        for field in ("constituency_seats", "list_seats", "list_vote"):
            expected = getattr(ballots, field)
            assert block[field].keys() == parties
            for party, values in expected.items():
                assert block[field][str(party)] == [round(value, 2) for value in values]
        # Others stands on the list but can win no seat there.
        others = str(PARTIES["others"])
        assert block["list_seats"][others] == [0, 0, 0]
        assert block["list_vote"][others][1] > 0


def test_each_stored_average_can_be_worked_out_from_its_polls(
    ranges: HolyroodRanges,
) -> None:
    national, _ = _payload(ranges)

    for name, averages in (
        ("constituency", CONSTITUENCY_AVERAGE),
        ("list", LIST_AVERAGE),
    ):
        ballot = national["budget"]["ballots"][name]
        for party, average in averages.items():
            row = ballot["parties"][str(PARTIES[party])]
            polls = row["polls"]
            assert row["poll_count"] == len(polls) == 2
            total = sum(poll["weight"] for poll in polls)
            worked = sum(poll["share"] * poll["weight"] for poll in polls) / total
            assert row["poll_average"] == pytest.approx(worked) == average
            assert row["swing"] == pytest.approx(average - row["baseline_share"])
            sizes = [ballot["polls"][str(poll["poll_id"])] for poll in polls]
            assert [size["pollster"] for size in sizes] == ["a", "b"]
            assert [size["is_size_assumed"] for size in sizes] == [False, True]
            assert [size["n"] for size in sizes] == [1500, 1000]
            assert [poll["uncapped_weight"] for poll in polls] == [4.0, 2.0]


def test_the_stored_errors_are_those_the_run_printed(ranges: HolyroodRanges) -> None:
    national, regions = _payload(ranges)
    report = ranges_report(ranges, {})
    texts = report.split("\nSeats, constituency and list")[0].split("\nList ballot\n")

    for name, text in zip(("constituency", "list"), texts, strict=True):
        printed = dict(re.findall(r"^  (\w+): .* = [\d.]+ +(.*)$", text, re.MULTILINE))
        assert len(printed) >= 5
        for party, columns in printed.items():
            row = national["budget"]["ballots"][name]["parties"][str(PARTIES[party])]
            shown = [
                f"{row['average_n_eff']:,.0f}",
                f"{row['sampling_sd']:.2f}",
                f"{row['region_national_sd']:.2f}",
                f"{row['region_systematic_sd']:.2f}",
                f"{row['region_combined_sd']:.2f}",
            ]
            if name == "constituency":
                shown.append(f"{row['seat_sd']:.2f}")
            assert columns.split() == shown
            for block in regions.values():
                region = block["budget"][name][str(PARTIES[party])]
                assert region["combined_sd"] == pytest.approx(row["region_combined_sd"])
                assert region["swing"] == row["swing"]


def test_the_national_share_moves_as_the_stored_errors_say(
    ranges: HolyroodRanges,
) -> None:
    national, _ = _payload(ranges)
    draws = ranges.run.draws
    assert draws is not None

    for name, ballot in (
        ("constituency", ranges.inputs.constituency),
        ("list", ranges.inputs.list_ballot),
    ):
        saved = draws.constituency if name == "constituency" else draws.list_ballot
        turnout = np.bincount(
            ballot.simulation.seat_region, weights=ballot.simulation.seat_turnout
        )
        errors = np.average(
            saved.e_nat[:, np.newaxis] + saved.e_reg, axis=1, weights=turnout
        )
        rows = national["budget"]["ballots"][name]["parties"]
        for k, party in enumerate(ballot.simulation.party_ids):
            assert errors[:, k].std() == pytest.approx(
                rows[str(party)]["combined_sd"], rel=0.2, abs=1e-6
            )


def test_the_stored_list_count_gives_the_central_list_seats(
    ranges: HolyroodRanges,
) -> None:
    _, regions = _payload(ranges)

    for region_id, seats in BASELINE.list_seats_by_region.items():
        count = regions[str(region_id)]["list_count"]
        votes = {int(party): value for party, value in count["votes"].items()}
        # The region's votes once, not once for each of its seven seats.
        assert sum(votes.values()) == pytest.approx(
            sum(BASELINE.list_votes[region_id].values())
        )
        rounds = list_rounds(
            votes,
            {int(p): held for p, held in count["constituency_seats"].items()},
            count["winners"],
            cannot_win=count["cannot_win"],
        )
        assert len(rounds) == len(seats) == 7
        assert count["cannot_win"] == [PARTIES["others"]]


def test_a_borrowed_list_swing_is_stored_as_borrowed() -> None:
    cfg, ballots, inputs = _forecast(list_polls=False)
    run = run_two_ballot_simulations(inputs, CONFIG, 1)

    national, _ = _payload(_ranges(cfg, ballots, inputs, run))

    budget = national["budget"]
    assert budget["list_takes_constituency_swing"] is True
    assert budget["ballots"]["list"]["polls"] == {}
    for party in CONSTITUENCY_AVERAGE:
        row = budget["ballots"]["list"]["parties"][str(PARTIES[party])]
        source = budget["ballots"]["constituency"]["parties"][str(PARTIES[party])]
        assert row["sampling_source"] == "constituency_ballot"
        assert row["poll_average"] is None
        assert "polls" not in row
        for name in ("swing", "sampling_sd", "national_sd"):
            assert row[name] == pytest.approx(source[name])


def test_an_excluded_partys_polls_are_stored_but_not_its_average() -> None:
    green = PARTIES["green"]
    cfg, ballots, inputs = _forecast(excluded_party_ids=[green])
    run = run_two_ballot_simulations(inputs, CONFIG, 1)

    national, _ = _payload(
        _ranges(cfg, ballots, inputs, run, excluded_party_ids=[green])
    )

    row = national["budget"]["ballots"]["constituency"]["parties"][str(green)]
    assert national["budget"]["excluded_parties"] == [green]
    assert row["polling_exclusion"] == evidence.NOT_STANDING
    assert row["poll_average"] is None
    assert row["poll_count"] == 2
    assert row["combined_sd"] == 0


@pytest.mark.parametrize("ballot", ["constituency", "list"])
def test_an_excluded_partys_regions_say_why_its_polls_are_ignored(ballot: str) -> None:
    green, labour = PARTIES["green"], PARTIES["labour"]
    cfg, ballots, inputs = _forecast(excluded_party_ids=[green])
    run = run_two_ballot_simulations(inputs, CONFIG, 1)

    _, regions = _payload(
        _ranges(cfg, ballots, inputs, run, excluded_party_ids=[green])
    )

    assert regions
    for region in regions.values():
        rows = region["budget"][ballot]
        assert rows[str(green)]["polling_exclusion"] == evidence.NOT_STANDING
        assert rows[str(green)]["poll_average"] is None
        assert "polling_exclusion" not in rows[str(labour)]
        assert rows[str(labour)]["poll_average"] is not None


# ── Excluded parties ──────────────────────────────────────────────────────────


def test_an_excluded_party_with_votes_has_no_polling_error() -> None:
    green = PARTIES["green"]

    for excluded, polled in (((), True), ((green,), False)):
        _, _, inputs = _forecast(excluded_party_ids=excluded)
        for ballot in (inputs.constituency, inputs.list_ballot):
            k = ballot.simulation.party_ids.index(green)
            scales = ballot_scales(ballot, CONFIG)
            assert (ballot.sampling_variance[k] > 0) == polled
            assert (scales.sampling_sd[k] > 0) == polled
            assert (scales.errors.national_sd[k] > 0) == polled
            assert (scales.errors.regional_systematic_sd[:, k] > 0).all() == polled


def test_a_run_gives_its_excluded_parties_no_sampling_error(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = seed_holyrood_world(db)
    labour = world.party_ids["Labour"]
    snp = world.party_ids["Scottish National Party"]
    for suffix in ("_holyrood", "_holyrood_list"):
        add_poll_with_rows(
            db,
            map_id=world.map_id,
            pollster_identifier=f"a{suffix}",
            fieldwork_end=AS_OF,
            national={snp: 60.0, labour: 40.0},
        )
    monkeypatch.setattr(hmod, "EXCLUDED_PARTIES", {"Labour"})
    cfg = replace(holy._simulation_config(world), simulate=True, uncertainty=CONFIG)

    ranges = hmod.run_holyrood_simulation(db, cfg).ranges

    assert ranges is not None
    assert ranges.list_polls is not None
    for ballot in (ranges.inputs.constituency, ranges.inputs.list_ballot):
        # Labour has votes at the last election, so it is still simulated.
        variances = dict(
            zip(ballot.simulation.party_ids, ballot.sampling_variance, strict=True)
        )
        assert variances[labour] == 0
        assert variances[snp] > 0


@pytest.mark.parametrize("is_excluded", [True, False])
def test_a_polled_but_excluded_party_wins_nothing(
    db: Database, monkeypatch: pytest.MonkeyPatch, is_excluded: bool
) -> None:
    world = seed_holyrood_world(db)
    for suffix in ("_holyrood", "_holyrood_list"):
        add_poll_with_rows(
            db,
            map_id=world.map_id,
            pollster_identifier=f"a{suffix}",
            fieldwork_end=AS_OF,
            national={
                world.party_ids[name]: share
                for name, share in (("Labour", 60.0), ("Alba Party", 40.0))
            },
        )
    if not is_excluded:
        monkeypatch.setattr(hmod, "EXCLUDED_PARTIES", set())
    cfg = replace(holy._simulation_config(world), simulate=True, uncertainty=CONFIG)

    ranges = hmod.run_holyrood_simulation(db, cfg).ranges

    assert ranges is not None
    outcome = ranges.run.summary.national.get(world.party_ids["Alba Party"])
    if is_excluded:
        # With no votes at the last election either, it is not simulated at all.
        assert outcome is None
        assert "Alba Party" not in ranges_report(ranges, {})
    else:
        assert outcome is not None
        assert outcome.vote[0] > 0
        assert outcome.mean > 0


# ── The command line ──────────────────────────────────────────────────────────


def _seed(db: Database, *, list_ballot: bool = True) -> list[str]:
    """Seed the scenario polls; return the arguments of a dry run over them."""
    world = seed_holyrood_world(db)
    holy._seed_scenario_polls(db, world, constituency=True, list_ballot=list_ballot)
    add_poll_with_rows(
        db,
        map_id=world.map_id,
        pollster_identifier="unsized_holyrood",
        pollster_name="Unsized Pollster",
        fieldwork_end=AS_OF,
        national={world.party_ids["Labour"]: 40.0},
        sample_size=None,
    )
    return [
        *holy._baseline_argv(world),
        "--as-of-date",
        AS_OF.isoformat(),
        "--since-date",
        "2026-05-01",
        "--simulations",
        "50",
    ]


def test_a_dry_run_prints_the_ranges_and_their_evidence(
    db: Database, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _seed(db)

    holy._run_main(monkeypatch, db, *argv, "--dry-run")
    out = capsys.readouterr().out
    holy._run_main(monkeypatch, db, *argv, "--dry-run")

    assert capsys.readouterr().out == out
    assert f"Ranges from 50 simulations (seed {AS_OF.toordinal()})" in out
    assert re.search(r"Unsized Pollster, .*: 1,000 people ASSUMED", out)
    assert re.search(r"Constituency Pollster, .*: 1,000 people, effective 533", out)
    assert "Correlation of the two ballots' sampling errors" in out
    assert "No majority (65 seats)" in out
    assert "Glasgow Southside: " in out


def test_two_polls_on_one_pollster_and_dates_are_both_printed(
    db: Database, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _seed(db)
    poll_map = db.get_election_by_name(argv[1])
    labour = db.get_party_by_name("Labour")
    assert poll_map is not None
    assert labour is not None
    add_poll_with_rows(
        db,
        map_id=poll_map.map_id,
        pollster_identifier="unsized_holyrood",
        fieldwork_end=AS_OF,
        national={labour.id: 40.0},
        sample_size=700,
    )

    holy._run_main(monkeypatch, db, *argv, "--dry-run")

    sizes = re.findall(
        r"Unsized Pollster, .*: ([\d,]+) people", capsys.readouterr().out
    )
    assert sorted(sizes) == ["1,000", "700"]


def test_a_dry_run_says_when_the_list_has_no_polls(
    db: Database, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    holy._run_main(monkeypatch, db, *_seed(db, list_ballot=False), "--dry-run")

    assert "List ballot: no polls, so it takes the constituency swing" in (
        capsys.readouterr().out
    )


@pytest.mark.parametrize("kind", ["dry", "real", "range"])
def test_no_uncertainty_skips_the_simulation(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
    kind: str,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    if kind == "dry":
        argv.append("--dry-run")
    elif kind == "range":
        argv = _range_argv(argv, AS_OF, AS_OF)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("simulated")

    monkeypatch.setattr(hmod, "run_two_ballot_simulations", refuse)
    holy._run_main(monkeypatch, db, *argv, "--no-uncertainty")

    assert "Ranges" not in capsys.readouterr().out


def test_shares_given_by_hand_have_no_ranges(
    db: Database, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = [*_seed(db), "--poll-shares", '{"snp": 40}', "--dry-run"]

    holy._run_main(monkeypatch, db, *argv)

    out = capsys.readouterr().out
    assert "No ranges: shares given by hand have no sample size" in out
    assert "Ranges from" not in out


def test_the_number_of_simulations_must_be_positive(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError, match="--simulations must be positive"):
        holy._run_main(monkeypatch, db, *_seed(db), "--dry-run", "--simulations", "0")


def test_missing_sampling_settings_stop_a_simulated_run(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        evidence, "POLL_SAMPLING_CONFIG_PATH", tmp_path / "missing.json"
    )

    argv = _seed(db)

    with pytest.raises(UncertaintyConfigError, match="cannot read"):
        holy._run_main(monkeypatch, db, *argv, "--dry-run")
    # Once for the range, not one failure a day.
    with pytest.raises(UncertaintyConfigError, match="cannot read"):
        holy._run_main(
            monkeypatch,
            db,
            *_range_argv(argv, AS_OF, AS_OF + timedelta(days=1)),
            "--dry-run",
            "--continue-on-error",
        )


# ── Storing and publishing ────────────────────────────────────────────────────


def _range_argv(argv: list[str], start: date, end: date) -> list[str]:
    """The arguments of :func:`_seed` for a range of dates instead of one."""
    return [
        *argv[:2],
        "--start-date",
        start.isoformat(),
        "--end-date",
        end.isoformat(),
        "--simulations",
        "50",
    ]


NOT_WRITTEN = (
    "Prediction files not written: 2026-05-30 is before the latest stored run "
    "(2026-06-01); they are left unchanged. To refresh them, run again with "
    "--start-date 2026-06-01 --end-date 2026-06-01.\n"
)


def _ranges_path(prediction: Path) -> Path:
    return prediction.with_name(f"{prediction.stem}-uncertainty.json")


def _contents(outputs: holy._Outputs) -> dict[str, bytes]:
    """The three files that describe the current prediction, those that exist."""
    files = (outputs.prediction, outputs.meta, _ranges_path(outputs.prediction))
    return {path.name: path.read_bytes() for path in files if path.exists()}


def _stored(database: Path, as_of: date) -> StoredUncertainty | None:
    name = f"Holyrood UNS {as_of.isoformat()}"
    return load_uncertainty(database, holy._holyrood_uns_election_id(database, name))


def _assert_matching(prediction: Path, as_of: date) -> None:
    """The prediction and ranges files carry the id worked out from their contents."""
    result = json.loads(prediction.read_text(encoding="utf-8"))
    document = json.loads(_ranges_path(prediction).read_text(encoding="utf-8"))
    identity = result.pop("uncertaintyId")
    assert document.pop("uncertaintyId") == identity
    contents = json.dumps(
        [result, document], sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    assert hashlib.sha256(contents.encode()).hexdigest() == identity
    assert document["election_name"] == f"Holyrood UNS {as_of.isoformat()}"
    assert document["as_of_date"] == as_of.isoformat()
    assert document["simulations"] == 50


@pytest.mark.parametrize("kind", ["single", "range", "preview"])
def test_a_run_publishes_ranges_matching_its_prediction(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
    kind: str,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv, as_of, prediction = _seed(db), AS_OF, outputs.prediction
    if kind == "range":
        as_of += timedelta(days=2)
        argv = _range_argv(argv, AS_OF, as_of)
    elif kind == "preview":
        prediction = tmp_path / "preview.json"
        argv += ["--dry-run", "--output", str(prediction)]

    holy._run_main(monkeypatch, db, *argv)

    _assert_matching(prediction, as_of)
    assert prediction.with_name(f"{prediction.stem}-meta.json").exists()
    if kind == "preview":
        assert _contents(outputs) == {}
        return
    # Only the latest run keeps the regional and constituency detail.
    stored = _stored(only_the_test_database, as_of)
    assert stored is not None
    assert stored.regions is not None
    assert stored.seats is not None
    if kind == "range":
        earlier = _stored(only_the_test_database, AS_OF)
        assert earlier is not None
        assert (earlier.regions, earlier.seats) == (None, None)


def test_constituencies_have_chances_and_list_seats_have_none(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)

    holy._run_main(monkeypatch, db, *_seed(db))

    seats = json.loads(outputs.prediction.read_text())["seats"]
    list_seats = [seat for seat in seats if " List " in seat["n"]]
    constituencies = [seat for seat in seats if " List " not in seat["n"]]
    assert (len(list_seats), len(constituencies)) == (6, 4)
    assert all("u" not in seat for seat in list_seats)
    for seat in constituencies:
        order = [party for party, _votes in seat["p"]]
        parties = [row[0] for row in seat["u"]]
        assert parties == [party for party in order if party in parties]
        assert sum(row[3] for row in seat["u"]) == pytest.approx(1.0)
        assert all(0 <= lo <= hi <= 100 for _party, lo, hi, _win in seat["u"])
    stored = _stored(only_the_test_database, AS_OF)
    assert stored is not None
    assert stored.seats is not None
    bands = seat_bands(stored.seats)
    with db.session() as session:
        ids = {seat.seat_name: seat.id for seat in session.query(Seat)}
    assert {
        ids[seat["n"]]: {party: (lo, hi, win) for party, lo, hi, win in seat["u"]}
        for seat in constituencies
    } == {
        seat_id: {party: (band.lo, band.hi, band.win) for party, band in seat.items()}
        for seat_id, seat in bands.items()
    }
    # The seats differ, so ranges put on the wrong one would show.
    assert len({json.dumps(seat["u"]) for seat in constituencies}) == 4


def test_published_seat_totals_include_the_list(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)

    holy._run_main(monkeypatch, db, *_seed(db))

    seats = json.loads(outputs.prediction.read_text())["seats"]
    document = json.loads(_ranges_path(outputs.prediction).read_text())
    by_region = Counter(str(seat["r"]) for seat in seats)
    assert {
        region: sum(party["m"] for party in block["parties"].values())
        for region, block in document["regions"].items()
    } == by_region
    national = document["national"]["parties"].values()
    assert sum(party["m"] for party in national) == len(seats)


@pytest.mark.parametrize("extra", [[], ["--no-uncertainty"]], ids=["ranges", "none"])
@pytest.mark.parametrize("is_range", [False, True], ids=["single", "range"])
def test_an_older_date_leaves_the_current_files_alone(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
    is_range: bool,
    extra: list[str],
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    latest = AS_OF + timedelta(days=2)
    holy._run_main(monkeypatch, db, *_range_argv(argv, latest, latest))
    before = _contents(outputs)
    detail = _stored(only_the_test_database, latest)
    capsys.readouterr()

    older = _range_argv(argv, AS_OF, AS_OF) if is_range else argv
    holy._run_main(monkeypatch, db, *older, *extra)

    assert len(before) == 3
    assert _contents(outputs) == before
    assert _stored(only_the_test_database, latest) == detail
    assert NOT_WRITTEN in capsys.readouterr().out
    # The older run is still stored, and joins the trends.
    trend = json.loads(outputs.trend.read_text())
    assert [entry["as_of_date"] for entry in trend] == ["2026-05-30", "2026-06-01"]


@pytest.mark.parametrize("blocker", ["range", "poll shares", "another map"])
def test_rerunning_the_blocking_date_refreshes_the_files(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
    blocker: str,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    latest = AS_OF + timedelta(days=2)
    rerun = latest
    if blocker == "range":
        holy._run_main(monkeypatch, db, *_range_argv(argv, latest, latest))
    elif blocker == "poll shares":
        dated = ["--as-of-date", latest.isoformat(), "--poll-shares", '{"snp": 40}']
        holy._run_main(monkeypatch, db, *argv[:2], *dated)
    else:
        other = db.add_map("Another Holyrood map", parliament="holyrood")
        name = f"Holyrood UNS {latest.isoformat()}"
        db.add_election(other.id, 2026, name, ElectionType.holyrood_uns)
        outputs.prediction.parent.mkdir(exist_ok=True)
        outputs.prediction.write_text("the other map's")
        rerun += timedelta(days=1)  # Two maps cannot store one date.
    before = _contents(outputs)
    capsys.readouterr()

    holy._run_main(monkeypatch, db, *argv)
    assert before
    assert _contents(outputs) == before
    advice = f"with --start-date {rerun.isoformat()} --end-date {rerun.isoformat()}.\n"
    assert advice in capsys.readouterr().out

    holy._run_main(monkeypatch, db, *_range_argv(argv, rerun, rerun))
    _assert_matching(outputs.prediction, rerun)


@pytest.mark.parametrize("is_other_map", [False, True], ids=["same map", "other map"])
def test_a_manual_run_is_told_a_date_it_can_use(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
    is_other_map: bool,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    latest = AS_OF + timedelta(days=2)
    manual = [*argv[:2], "--poll-shares", '{"snp": 40}']
    if is_other_map:
        other = db.add_map("Another Holyrood map", parliament="holyrood")
        name = f"Holyrood UNS {latest.isoformat()}"
        db.add_election(other.id, 2026, name, ElectionType.holyrood_uns)
    else:
        holy._run_main(monkeypatch, db, *_range_argv(argv, latest, latest))
    before = _contents(outputs)
    capsys.readouterr()

    holy._run_main(monkeypatch, db, *manual, "--as-of-date", AS_OF.isoformat())
    assert _contents(outputs) == before
    advice = re.search(
        r"To refresh them, run again with (.*)\.\n", capsys.readouterr().out
    )
    assert advice is not None
    rerun = latest + timedelta(days=is_other_map)
    assert advice[1] == f"--as-of-date {rerun.isoformat()}"

    holy._run_main(monkeypatch, db, *manual, *advice[1].split())
    # The files are the manual run's: a new prediction, no poll and no ranges.
    assert outputs.prediction.read_bytes() != before.get(outputs.prediction.name)
    assert json.loads(outputs.meta.read_text()) == {"latest_poll_snippet": ""}
    assert not _ranges_path(outputs.prediction).exists()


def test_a_named_file_is_written_for_an_older_date(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    latest = AS_OF + timedelta(days=2)
    holy._run_main(monkeypatch, db, *_range_argv(argv, latest, latest))
    before = _contents(outputs)
    named = tmp_path / "older.json"

    holy._run_main(monkeypatch, db, *argv, "--output", str(named))
    # The site's own file is protected however it is reached.
    holy._run_main(monkeypatch, db, *argv, "--output", str(outputs.prediction))

    _assert_matching(named, AS_OF)
    assert _contents(outputs) == before


@pytest.mark.parametrize(
    "extra", [["--no-uncertainty"], ["--poll-shares", '{"snp": 40}']]
)
def test_a_run_without_ranges_removes_the_ranges_file(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
    extra: list[str],
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    holy._run_main(monkeypatch, db, *argv)
    assert _ranges_path(outputs.prediction).exists()

    holy._run_main(monkeypatch, db, *argv, *extra)

    assert not _ranges_path(outputs.prediction).exists()
    result = json.loads(outputs.prediction.read_text())
    assert "uncertaintyId" not in result
    assert all("u" not in seat for seat in result["seats"])
    assert _stored(only_the_test_database, AS_OF) is None


def test_a_range_publishes_the_last_date_that_worked(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    last = AS_OF + timedelta(days=2)
    argv = _range_argv(_seed(db), AS_OF, last)
    real = hmod.run_holyrood_simulation

    def fail_on_the_last(
        db: Database, cfg: hmod.HolyroodSimulationConfig
    ) -> hmod.HolyroodRunOutput:
        if cfg.as_of_date == last:
            raise RuntimeError("boom")
        return real(db, cfg)

    monkeypatch.setattr(hmod, "run_holyrood_simulation", fail_on_the_last)
    with pytest.raises(HistoryRecomputationError, match="boom"):
        holy._run_main(monkeypatch, db, *argv, "--continue-on-error")

    _assert_matching(outputs.prediction, AS_OF + timedelta(days=1))


def test_a_range_that_stops_early_leaves_the_current_files_alone(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    holy._run_main(monkeypatch, db, *argv)
    before = _contents(outputs)
    first, second = AS_OF + timedelta(days=1), AS_OF + timedelta(days=2)
    real = hmod.run_holyrood_simulation

    def fail_on_the_second(
        db: Database, cfg: hmod.HolyroodSimulationConfig
    ) -> hmod.HolyroodRunOutput:
        if cfg.as_of_date == second:
            raise RuntimeError("boom")
        return real(db, cfg)

    monkeypatch.setattr(hmod, "run_holyrood_simulation", fail_on_the_second)
    with pytest.raises(RuntimeError, match="boom"):
        holy._run_main(
            monkeypatch, db, *_range_argv(argv, first, second + timedelta(days=1))
        )

    assert _stored(only_the_test_database, first) is not None
    assert len(before) == 3
    assert _contents(outputs) == before


def test_a_range_prints_its_last_dates_ranges_once(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    last = AS_OF + timedelta(days=2)

    holy._run_main(monkeypatch, db, *_range_argv(_seed(db), AS_OF, last))

    out = capsys.readouterr().out
    assert out.count("Ranges from") == 1
    assert f"Ranges from 50 simulations (seed {last.toordinal()})" in out


def test_ranges_are_published_when_the_list_has_no_polls(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)

    holy._run_main(monkeypatch, db, *_seed(db, list_ballot=False))

    _assert_matching(outputs.prediction, AS_OF)


def test_a_failure_to_write_the_ranges_says_what_to_do(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk failed")

    monkeypatch.setattr(hmod, "sync_uncertainty_file", fail)
    with pytest.raises(OutputPublicationError, match="Rerun the Holyrood model"):
        holy._run_main(monkeypatch, db, *_seed(db))


def test_the_settings_hash_covers_the_sampling_settings() -> None:
    hashes = {
        evidence.settings_hash(config, settings)
        for config, settings in (
            (CONFIG, SAMPLING),
            (replace(CONFIG, sigma_nat=1.0), SAMPLING),
            (CONFIG, replace(SAMPLING, default_sample_size=999)),
            (CONFIG, replace(SAMPLING, ballot_sampling_correlation=0.5)),
        )
    }
    assert len(hashes) == 4
    assert evidence.settings_hash(CONFIG, SAMPLING) == evidence.settings_hash(
        replace(CONFIG, chunk_size=1), SAMPLING
    )


def test_the_stored_summary_says_how_the_run_was_made(
    db: Database,
    only_the_test_database: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    runs: list[tuple[hmod.HolyroodSimulationConfig, hmod.HolyroodRunOutput]] = []
    real = hmod.run_holyrood_simulation

    def capture(
        db: Database, cfg: hmod.HolyroodSimulationConfig, *args: Any, **kwargs: Any
    ) -> hmod.HolyroodRunOutput:
        output = real(db, cfg, *args, **kwargs)
        runs.append((cfg, output))
        return output

    monkeypatch.setattr(hmod, "run_holyrood_simulation", capture)
    holy._run_main(monkeypatch, db, *_seed(db))

    [(cfg, output)] = runs
    assert cfg.uncertainty is not None
    assert output.ranges is not None
    stored = _stored(only_the_test_database, AS_OF)
    assert stored is not None
    national = stored.national
    assert national["config_hash"] == evidence.settings_hash(
        cfg.uncertainty, load_poll_sampling_config()
    )
    assert national["kernel_version"] == TWO_BALLOT_KERNEL_VERSION
    budget = national["budget"]
    assert isinstance(budget, dict)
    assert budget["poll_average"] == cfg.averaging.to_json()
    assert budget["config"] == asdict(cfg.uncertainty)
    assert budget["sampling"] == asdict(load_poll_sampling_config())
    assert national["input_hash"] == two_ballot_fingerprint(output.ranges.inputs)
    assert isinstance(national["parties"], dict)
    assert national["list_vote"] == {
        str(party): [round(lo, 2), round(hi, 2)]
        for party, (lo, hi) in output.ranges.run.ballots.list_vote.items()
    }
    assert national["list_vote"].keys() == national["parties"].keys()


@pytest.mark.parametrize("change", [None, "sampling settings", "half-life"])
def test_the_trend_line_breaks_when_the_ranges_are_made_differently(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
    change: str | None,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    latest = AS_OF + timedelta(days=1)
    holy._run_main(monkeypatch, db, *_range_argv(argv, AS_OF, AS_OF))
    second = _range_argv(argv, latest, latest)
    if change == "sampling settings":
        path = tmp_path / "sampling.json"
        path.write_text(
            json.dumps({"default_sample_size": 1000, "ballot_sampling_correlation": 0})
        )
        monkeypatch.setattr(evidence, "POLL_SAMPLING_CONFIG_PATH", path)
    elif change == "half-life":
        second += ["--half-life-days", "20"]

    holy._run_main(monkeypatch, db, *second)

    # The two dates have the same polls, so the same seats and votes; the latest is kept.
    first, last = json.loads(outputs.trend.read_text())
    assert last["as_of_date"] == latest.isoformat()
    assert (first["segment_id"] == last["segment_id"]) == (change is None)
    for entry in (first, last):
        assert entry["hung"] == 1.0
        for party in entry["parties"].values():
            assert party.keys() >= {"s", "v", "sl", "sh", "sm", "vl", "vh"}


def test_a_run_stored_before_the_budget_was_still_loads(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    real = evidence.uncertainty_payload

    def older(ranges: HolyroodRanges, averaging: PollAveraging) -> UncertaintyPayload:
        payload = real(ranges, averaging)
        national = dict(payload.national)
        del national["input_hash"]
        national["budget"] = {"poll_average": averaging.to_json()}
        return replace(
            payload,
            national=national,
            regions=ranges.run.summary.regions_json(),
        )

    monkeypatch.setattr(hmod, "uncertainty_payload", older)
    argv = _seed(db)
    holy._run_main(monkeypatch, db, *_range_argv(argv, AS_OF, AS_OF))
    monkeypatch.setattr(hmod, "uncertainty_payload", real)
    latest = AS_OF + timedelta(days=1)
    holy._run_main(monkeypatch, db, *_range_argv(argv, latest, latest))

    first, second = (_stored(only_the_test_database, day) for day in (AS_OF, latest))
    assert first is not None
    assert second is not None
    assert isinstance(first.national["budget"], dict)
    assert first.national["budget"].keys() == {"poll_average"}
    # The settings are the same, so the tracker's line runs on through both.
    one, two = json.loads(outputs.trend.read_text())
    assert one["segment_id"] == two["segment_id"]


def test_an_earlier_date_keeps_its_national_budget(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)

    holy._run_main(
        monkeypatch, db, *_range_argv(_seed(db), AS_OF, AS_OF + timedelta(days=1))
    )

    stored = _stored(only_the_test_database, AS_OF)
    assert stored is not None
    assert stored.regions is None
    budget = stored.national["budget"]
    assert isinstance(budget, dict)
    for ballot in budget["ballots"].values():
        assert ballot["polls"]
        assert ballot["parties"]


# ── The raw simulation file ───────────────────────────────────────────────────


def _raw_path() -> Path:
    return Path(DatabaseConfig.from_env().holyrood_simulations_path)


def _raw(database: Path, as_of: date) -> TwoBallotFile:
    """The raw file, checked to be that of the run stored for *as_of*."""
    raw = load_two_ballot_draws(_raw_path())
    stored = _stored(database, as_of)
    assert stored is not None
    assert (raw.meta.election_id, raw.meta.as_of_date) == (stored.election_id, as_of)
    assert raw.config_hash == stored.national["config_hash"]
    assert raw.input_hash == stored.national["input_hash"]
    assert raw.draws.constituency.count == stored.national["simulations"]
    return raw


@pytest.mark.parametrize("is_range", [False, True], ids=["single", "range"])
def test_a_run_writes_its_last_dates_simulations_to_holyroods_own_file(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
    is_range: bool,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    westminster = Path(DatabaseConfig.from_env().simulations_path)
    westminster.write_bytes(b"Westminster's")
    argv, last = _seed(db), AS_OF
    if is_range:
        last += timedelta(days=2)
        argv = _range_argv(argv, AS_OF, last)
    saves: list[Path] = []
    real = save_two_ballot_draws

    def record(path: Path, *args: Any, **kwargs: Any) -> None:
        saves.append(path)
        real(path, *args, **kwargs)

    monkeypatch.setattr(hmod, "save_two_ballot_draws", record)
    holy._run_main(monkeypatch, db, *argv)

    raw = _raw(only_the_test_database, last)
    assert saves == [_raw_path()]
    assert tmp_path in _raw_path().parents
    assert westminster.read_bytes() == b"Westminster's"
    election = replay_election(raw.draws, 49)
    regions = election.inputs.list_ballot.simulation.region_ids
    list_seats = sum(len(election.list_rounds(region)) for region in regions)
    assert list_seats + election.constituency_seats.sum() == raw.draws.seats[49].sum()


@pytest.mark.parametrize(
    "extra",
    [
        ["--dry-run"],
        ["--no-uncertainty"],
        ["--no-raw-sims"],
        ["--poll-shares", '{"snp": 60, "lab": 40}'],
    ],
    ids=lambda extra: extra[0],
)
def test_other_runs_leave_the_raw_file_alone(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
    extra: list[str],
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    _raw_path().write_bytes(b"previous")

    holy._run_main(monkeypatch, db, *_seed(db), *extra)

    assert _raw_path().read_bytes() == b"previous"


def test_an_older_date_leaves_the_latest_runs_simulations(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    latest = AS_OF + timedelta(days=2)
    holy._run_main(monkeypatch, db, *_range_argv(argv, latest, latest))
    before = _raw_path().read_bytes()

    holy._run_main(monkeypatch, db, *_range_argv(argv, AS_OF, AS_OF))

    assert _raw_path().read_bytes() == before
    assert "Raw simulations not written" in capsys.readouterr().out
    _raw(only_the_test_database, latest)


def test_a_failure_to_write_the_simulations_says_the_run_is_stored(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk failed")

    monkeypatch.setattr(hmod, "save_two_ballot_draws", fail)
    with pytest.raises(
        OutputPublicationError,
        match="committed, but raw simulations.*prediction files were not updated",
    ):
        holy._run_main(monkeypatch, db, *_seed(db))

    assert not outputs.prediction.exists()

    assert _stored(only_the_test_database, AS_OF) is not None


@pytest.mark.parametrize("target", ["database", "trend", "prediction"])
def test_the_raw_file_cannot_be_another_output(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
    target: str,
) -> None:
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    path = only_the_test_database if target == "database" else getattr(outputs, target)
    monkeypatch.setenv("HOLYROOD_SIMULATIONS_PATH", str(path))

    with pytest.raises(ValueError, match="is the database|must not overwrite"):
        holy._run_main(monkeypatch, db, *_seed(db))

    assert db.get_election_by_name("Holyrood UNS 2026-05-30") is None


@pytest.mark.parametrize("is_link", [False, True], ids=["same path", "link"])
def test_the_two_parliaments_cannot_share_a_raw_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, is_link: bool
) -> None:
    westminster = tmp_path / "westminster.npz"
    westminster.write_bytes(b"")
    holyrood = westminster
    if is_link:
        holyrood = tmp_path / "holyrood.npz"
        holyrood.symlink_to(westminster)
    monkeypatch.setenv("SIMULATIONS_PATH", str(westminster))
    monkeypatch.setenv("HOLYROOD_SIMULATIONS_PATH", str(holyrood))

    with pytest.raises(ValidationError, match="must be different files"):
        DatabaseConfig.from_env()


def test_the_raw_files_live_side_by_side_by_default() -> None:
    fields = DatabaseConfig.model_fields
    westminster = Path(fields["simulations_path"].default)
    holyrood = Path(fields["holyrood_simulations_path"].default)

    assert holyrood == westminster.with_name("holyrood-latest.npz")
