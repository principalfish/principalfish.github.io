"""Tests for Holyrood's ranges: sampling evidence, the simulation and its report."""

from __future__ import annotations

import json
import re
from collections.abc import Collection
from dataclasses import replace
from datetime import date
from itertools import count
from pathlib import Path

import numpy as np
import pytest

from core.db import Database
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
from models.support.two_ballot import (
    BallotInputs,
    TwoBallotInputs,
    TwoBallotRun,
    ballot_scales,
    run_two_ballot_simulations,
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
        next(_POLL_IDS), (pollster, AS_OF, AS_OF), pollster, weight, size
    )


def _polls(
    averages: dict[int, float], *samples: HolyroodPollSample
) -> HolyroodPollAggregation:
    total = sum(sample.weight for sample in samples)
    return HolyroodPollAggregation(
        {party: share * total for party, share in averages.items()},
        dict.fromkeys(averages, total),
        (),
        dict.fromkeys(averages, samples),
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
    assert sampling_variances(unknown, SAMPLING, CONFIG)[1] == pytest.approx(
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
        ),
        parties,
    )


BASELINE, PARTIES = _result_baseline()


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
        totals = dict.fromkeys(PARTIES.values(), 0.0)
        for row in votes.values():
            for party, value in row.items():
                totals[party] += value
        size = sum(totals.values())
        return hmod.compute_holyrood_swings(
            {party: 100 * value / size for party, value in totals.items()},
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
    return inputs, run_two_ballot_simulations(inputs, CONFIG, AS_OF.toordinal())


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

    for k, party in enumerate(run.list_vote):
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


@pytest.fixture(scope="module")
def ranges(simulated: tuple[TwoBallotInputs, TwoBallotRun]) -> HolyroodRanges:
    inputs, run = simulated
    _cfg, ballots, _inputs = _forecast()
    return HolyroodRanges(
        as_of_date=AS_OF,
        inputs=inputs,
        run=run,
        config=CONFIG,
        settings=SAMPLING,
        constituency_polls=ballots[0],
        list_polls=ballots[1],
        party_names=BASELINE.party_names,
        region_names={region: f"Region {region}" for region in BASELINE.list_votes},
        seat_names={seat.id: seat.seat_name for seat in BASELINE.seats},
    )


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
                expected.append(_centred_sd(CONFIG.sigma_seat, averages, name))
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
                *(f"{share:.1f}" for share in run.list_vote[PARTIES[name]]),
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


@pytest.mark.parametrize("extra", ["no-uncertainty", "real run", "range"])
def test_other_runs_have_no_ranges(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    only_the_test_database: Path,
    extra: str,
) -> None:
    holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    argv = _seed(db)
    if extra == "no-uncertainty":
        argv += ["--dry-run", "--no-uncertainty"]
    elif extra == "range":
        day = AS_OF.isoformat()
        argv = [*argv[:2], "--start-date", day, "--end-date", day, "--dry-run"]

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("simulated")

    monkeypatch.setattr(hmod, "run_two_ballot_simulations", refuse)
    holy._run_main(monkeypatch, db, *argv)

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

    with pytest.raises(UncertaintyConfigError, match="cannot read"):
        holy._run_main(monkeypatch, db, *_seed(db), "--dry-run")
