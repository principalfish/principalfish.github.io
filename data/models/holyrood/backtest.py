"""Score the Holyrood model on the 2016, 2021 and 2026 elections.

Each election is forecast twice through :func:`run_holyrood_simulation`, the function a
live run uses, on a private in-memory database:

- **From the campaign polls**, as on the day before polling, with the model's own poll
  rule. That day's election is the polling day, in place of the one in
  ``poll_average_config.json``.
- **From the actual votes**: Scotland's true shares on each ballot stand in for the poll
  averages, so only the step from a Scotland-wide swing to seats is tested. The
  simulation keeps its regional and local errors and swing types; the national and
  sampling errors are switched off (:func:`known_votes_config`).

Results and polls come from ``inputs/holyrood/``. The configured database is never
opened.
"""

from __future__ import annotations

import contextlib
import io
import json
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from core.config import DatabaseConfig
from core.db import Database
from core.schema import (
    Election,
    ElectionType,
    Map,
    Party,
    Poll,
    PollRow,
    Pollster,
    Region,
    Seat,
    Vote,
)
from importers.results.holyrood.import_holyrood_elections import (
    LIST_SEATS_PER_REGION,
    PARTY_KEY_TO_NAME,
    SEAT_NAME_ALIASES,
)
from models.holyrood.holyrood_uncertainty import (
    HolyroodPollAggregation,
    HolyroodPollSample,
    HolyroodRanges,
)
from models.holyrood.run_holyrood_uns_model import (
    OTHERS_PARTY_NAME,
    BallotAggregations,
    HolyroodSimulationConfig,
    load_holyrood_poll_average_config,
    load_holyrood_uncertainty_config,
    run_holyrood_simulation,
)
from models.support.poll_average import PollAverageConfig
from models.support.uncertainty import UncertaintyConfig

INPUTS_DIR = Path(__file__).resolve().parents[2] / "inputs" / "holyrood"

# Party keys used only in the poll files, for parties the results count in "others".
_SMALL_PARTY_KEYS = ("ukip", "rise", "ssp")
PARTY_NAMES = PARTY_KEY_TO_NAME | dict.fromkeys(_SMALL_PARTY_KEYS, OTHERS_PARTY_NAME)

BALLOT_SUFFIXES = {"constituency": "_holyrood", "list": "_holyrood_list"}

# People "polled" when the votes themselves are the evidence: enough that the sampling
# error vanishes.
_EVERYONE = 10**12

# How the model averaged polls before it had its own settings file: every poll of the
# last year, halving every 30 days, with no limit on one pollster.
OLD_HALF_LIFE_DAYS = 30.0
OLD_WINDOW_DAYS = 365


class BacktestError(ValueError):
    """A backtest input is malformed or inconsistent."""


# ── Inputs ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Campaign:
    """One past election to forecast.

    Attributes:
        polling_day: The election's date.
        last_election: The date of the one before.
        baseline: Stem of the earlier election's result files, on this one's boundaries.
        map_key: The boundaries' key in ``constituency_regions.json``.
        excluded_parties: Parties known before polling day not to be standing.
    """

    polling_day: date
    last_election: date
    baseline: str
    map_key: str
    excluded_parties: frozenset[str] = frozenset()

    @property
    def year(self) -> int:
        """The election's year, which names its result and poll files."""
        return self.polling_day.year

    @property
    def as_of(self) -> date:
        """The day before polling, when the forecast is made."""
        return self.polling_day - timedelta(days=1)


CAMPAIGNS = {
    campaign.year: campaign
    for campaign in (
        Campaign(date(2016, 5, 5), date(2011, 5, 5), "2011", "11"),
        Campaign(date(2021, 5, 6), date(2016, 5, 5), "2016", "11"),
        Campaign(
            date(2026, 5, 7),
            date(2021, 5, 6),
            "2021-2026boundaries",
            "12",
            frozenset({"Alba Party"}),
        ),
    )
}


@dataclass(frozen=True, slots=True)
class Results:
    """One election's votes, by party name.

    Attributes:
        constituencies: Votes by constituency, then party.
        regions: List votes by region, then party.
        list_seats: List seats won across Scotland; empty for a result moved to new
            boundaries, which nobody won.
    """

    constituencies: Mapping[str, Mapping[str, int]]
    regions: Mapping[str, Mapping[str, int]]
    list_seats: Mapping[str, int]

    @property
    def winners(self) -> dict[str, str]:
        """The party with most votes in each constituency."""
        return {
            seat: max(votes, key=lambda party: votes[party])
            for seat, votes in self.constituencies.items()
        }

    @property
    def seats(self) -> dict[str, int]:
        """Seats of both kinds by party."""
        totals = defaultdict(int, self.list_seats)
        for party in self.winners.values():
            totals[party] += 1
        return dict(totals)


def national_shares(votes: Mapping[str, Mapping[str, int]]) -> dict[str, float]:
    """Each party's percentage of all the votes."""
    totals: dict[str, int] = defaultdict(int)
    for party_votes in votes.values():
        for party, count in party_votes.items():
            totals[party] += count
    everyone = sum(totals.values())
    return {party: 100 * count / everyone for party, count in totals.items()}


def load_results(stem: str, directory: Path = INPUTS_DIR) -> Results:
    """Load ``holyrood-<stem>.json`` and its list file."""
    constituencies = _read(directory / f"holyrood-{stem}.json")
    regions = _read(directory / f"holyrood-{stem}-list.json")
    list_seats: dict[str, int] = defaultdict(int)
    for region in regions.values():
        for key, count in region["seats"].items():
            list_seats[PARTY_NAMES[key]] += count
    return Results(
        {
            SEAT_NAME_ALIASES.get(seat, seat): {
                PARTY_NAMES[key]: candidate["total"]
                for key, candidate in result["partyInfo"].items()
            }
            for seat, result in constituencies.items()
        },
        {
            name: {
                PARTY_NAMES[key]: votes for key, votes in region["regionVotes"].items()
            }
            for name, region in regions.items()
        },
        {party: count for party, count in list_seats.items() if count},
    )


@dataclass(frozen=True, slots=True)
class CampaignPoll:
    """One ballot of one survey.

    Attributes:
        ballot: ``"constituency"`` or ``"list"``.
        pollster: The company.
        start: First day of fieldwork.
        end: Last day of fieldwork.
        sample_size: People asked, or None if not published.
        shares: Percentages by the poll file's party keys.
    """

    ballot: str
    pollster: str
    start: date
    end: date
    sample_size: int | None
    shares: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class PollFile:
    """The polls of one campaign, and where they were read.

    Attributes:
        source: Address of the page.
        read_on: When it was read.
        polls: The polls.
    """

    source: str
    read_on: date
    polls: tuple[CampaignPoll, ...]


def load_polls(campaign: Campaign, directory: Path = INPUTS_DIR) -> PollFile:
    """Load ``holyrood-<year>-polls.json``.

    Raises:
        BacktestError: A poll names an unknown ballot or party, or was not finished
            between the two elections, as an election result would not be.
    """
    data = _read(directory / f"holyrood-{campaign.year}-polls.json")
    polls = tuple(
        CampaignPoll(
            row["ballot"],
            row["pollster"],
            date.fromisoformat(row["start"]),
            date.fromisoformat(row["end"]),
            row["sample_size"],
            row["shares"],
        )
        for row in data["polls"]
    )
    for poll in polls:
        if poll.ballot not in BALLOT_SUFFIXES or poll.shares.keys() - PARTY_NAMES:
            raise BacktestError(f"unknown ballot or party in {poll}")
        if not campaign.last_election < poll.start <= poll.end < campaign.polling_day:
            raise BacktestError(f"not a poll of the {campaign.year} campaign: {poll}")
    return PollFile(data["source"], date.fromisoformat(data["read_on"]), polls)


def _read(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise BacktestError(f"{path} must hold a JSON object")
    return data


@dataclass(frozen=True, slots=True)
class Evidence:
    """What one past forecast is made from, and the result it is scored against.

    Attributes:
        campaign: The election.
        baseline: The election before it.
        region_by_seat: Each constituency's region.
        polls: The campaign polls.
        polls_source: Address of the page they come from.
        polls_read_on: When it was read.
        result: What happened.
    """

    campaign: Campaign
    baseline: Results
    region_by_seat: Mapping[str, str]
    polls: tuple[CampaignPoll, ...]
    polls_source: str
    polls_read_on: date
    result: Results


def load_evidence(campaign: Campaign, directory: Path = INPUTS_DIR) -> Evidence:
    """Load everything one campaign needs.

    Raises:
        BacktestError: The files do not cover the same constituencies and regions.
    """
    regions = _read(directory / "constituency_regions.json")
    region_by_seat = regions[campaign.map_key]["seats"]
    baseline = load_results(campaign.baseline, directory)
    result = load_results(str(campaign.year), directory)
    for election in (baseline, result):
        if (
            election.constituencies.keys() != region_by_seat.keys()
            or election.regions.keys() != set(region_by_seat.values())
        ):
            raise BacktestError(f"{campaign.year}: seats or regions do not match")
    file = load_polls(campaign, directory)
    return Evidence(
        campaign,
        baseline,
        region_by_seat,
        file.polls,
        file.source,
        file.read_on,
        result,
    )


# ── Running the model ─────────────────────────────────────────────────────────


def _build_database(evidence: Evidence) -> Database:
    """Put the baseline and polls in a new in-memory database, for the model to read."""
    # model_construct skips the environment, where the live database's path is set.
    db = Database(DatabaseConfig.model_construct(database_path=":memory:"))
    db.create_tables()
    campaign, baseline = evidence.campaign, evidence.baseline
    party_ids = {
        name: number
        for number, name in enumerate(dict.fromkeys(PARTY_NAMES.values()), start=1)
    }
    region_ids = {name: number for number, name in enumerate(baseline.regions, start=1)}
    # Every seat's votes: a list seat carries the whole region's.
    votes = list(baseline.constituencies.values())
    seats = [
        Seat(id=number, map_id=1, seat_name=name, region_id=region_ids[region])
        for number, (name, region) in enumerate(
            ((name, evidence.region_by_seat[name]) for name in baseline.constituencies),
            start=1,
        )
    ]
    constituency_count = len(seats)
    for region, region_votes in baseline.regions.items():
        for slot in range(1, LIST_SEATS_PER_REGION + 1):
            seats.append(
                Seat(
                    id=len(seats) + 1,
                    map_id=1,
                    seat_name=f"{region} List {slot}",
                    region_id=region_ids[region],
                )
            )
            votes.append(region_votes)
    pollster_ids: dict[str, int] = {}
    for poll in evidence.polls:
        identifier = poll.pollster + BALLOT_SUFFIXES[poll.ballot]
        pollster_ids.setdefault(identifier, len(pollster_ids) + 1)
    with db.session() as session:
        session.add(Map(id=1, name=str(campaign.year)))
        session.add_all(Party(id=i, name=name) for name, i in party_ids.items())
        session.add_all(
            Pollster(id=i, name=identifier.partition("_")[0], identifier=identifier)
            for identifier, i in pollster_ids.items()
        )
        session.flush()
        session.add_all(
            Region(id=i, map_id=1, name=name) for name, i in region_ids.items()
        )
        session.flush()
        session.add_all(seats)
        for election_id, kind in enumerate(
            (ElectionType.holyrood_general, ElectionType.holyrood_list), start=1
        ):
            session.add(
                Election(
                    id=election_id,
                    map_id=1,
                    year=campaign.last_election.year,
                    name=kind.value,
                    type=kind,
                    election_date=campaign.last_election,
                    parent_election_id=None if election_id == 1 else 1,
                )
            )
            session.flush()
        session.add_all(
            Vote(
                election_id=1 if number <= constituency_count else 2,
                seat_id=number,
                party_id=party_ids[party],
                vote_total=float(count),
            )
            for number, party_votes in enumerate(votes, start=1)
            for party, count in party_votes.items()
        )
        session.add_all(
            Poll(
                id=poll_id,
                map_id=1,
                pollster_id=pollster_ids[poll.pollster + BALLOT_SUFFIXES[poll.ballot]],
                fieldwork_start=poll.start,
                fieldwork_end=poll.end,
                sample_size=poll.sample_size,
            )
            for poll_id, poll in enumerate(evidence.polls, start=1)
        )
        session.flush()
        # The model adds up a party's rows, so UKIP and the like join "Others".
        session.add_all(
            PollRow(
                poll_id=poll_id,
                party_id=party_ids[PARTY_NAMES[key]],
                percentage=share,
            )
            for poll_id, poll in enumerate(evidence.polls, start=1)
            for key, share in poll.shares.items()
        )
    return db


def flat_swing_config(config: UncertaintyConfig) -> UncertaintyConfig:
    """The settings with the seat rule off, so every swing is the same in each seat."""
    return replace(config, proportional_fall_start=1.0, proportional_fall_full=2.0)


def known_votes_config(config: UncertaintyConfig) -> UncertaintyConfig:
    """The settings for a forecast given Scotland's true shares.

    The national error is off and the cap on a poll's effective size is lifted, which
    makes the sampling error vanish. The regional error stays, because only the
    Scotland-wide swing is given, as with polls, and regions depart from it. So do the
    local error and the swing types.
    """
    return replace(config, sigma_nat=0.0, n_eff_cap=float(_EVERYONE))


def _votes_as_averages(evidence: Evidence, db: Database) -> BallotAggregations:
    """The election's true shares on each ballot, as poll averages."""
    party_ids = {party.name: party.id for party in db.get_all_parties()}
    day = evidence.campaign.polling_day
    everyone = HolyroodPollSample(0, ("votes", day, day), "votes", 1.0, _EVERYONE)

    def ballot(votes: Mapping[str, Mapping[str, int]]) -> HolyroodPollAggregation:
        shares = {
            party_ids[party]: share for party, share in national_shares(votes).items()
        }
        return HolyroodPollAggregation(
            weighted_sums=shares,
            total_weights=dict.fromkeys(shares, 1.0),
            contributors=(),
            samples=dict.fromkeys(shares, (everyone,)),
        )

    return ballot(evidence.result.constituencies), ballot(evidence.result.regions)


@dataclass(frozen=True, slots=True)
class Score:
    """One forecast beside the result.

    Attributes:
        actual: Seats won, by party.
        forecast: Seats in the central forecast, by party.
        constituencies_wrong: Constituencies given to the wrong party.
        seat_ranges: Each party's range of seats; empty if none was simulated.
        ranges: The simulations behind them, or None.
        winners: The party forecast to win each constituency.
        list_seats: List seats in the central forecast, by region, then party.
    """

    actual: Mapping[str, int]
    forecast: Mapping[str, int]
    constituencies_wrong: int
    seat_ranges: Mapping[str, tuple[int, int]]
    ranges: HolyroodRanges | None = None
    winners: Mapping[str, str] = field(default_factory=dict)
    list_seats: Mapping[str, Mapping[str, int]] = field(default_factory=dict)

    @property
    def seats_wrong(self) -> int:
        """Net seats given to the wrong party."""
        return seats_wrong(self.actual, self.forecast)

    @property
    def range_hits(self) -> dict[str, bool]:
        """Whether each named party's range held its seats; see :func:`range_hits`."""
        return range_hits(self.actual, self.seat_ranges)


def seats_wrong(actual: Mapping[str, int], forecast: Mapping[str, int]) -> int:
    """Half the sum of the differences in the parties' totals.

    Raises:
        BacktestError: The two do not add up to the same number of seats.
    """
    if sum(actual.values()) != sum(forecast.values()):
        raise BacktestError("the result and the forecast have different seat totals")
    parties = actual.keys() | forecast.keys()
    return sum(abs(actual.get(p, 0) - forecast.get(p, 0)) for p in parties) // 2


def constituencies_wrong(actual: Mapping[str, str], forecast: Mapping[str, str]) -> int:
    """Count the constituencies whose winner is wrong.

    Raises:
        BacktestError: The two cover different constituencies.
    """
    if actual.keys() != forecast.keys():
        raise BacktestError("the result and the forecast cover different seats")
    return sum(forecast[seat] != winner for seat, winner in actual.items())


def range_hits(
    actual: Mapping[str, int], seat_ranges: Mapping[str, tuple[int, int]]
) -> dict[str, bool]:
    """Whether each range holds the result, ends included.

    Only parties that won a seat count: a range from 0 to 0 for a party with no chance
    would always hold. "Others" is several parties, so it never counts.
    """
    return {
        party: low <= actual[party] <= high
        for party, (low, high) in seat_ranges.items()
        if actual.get(party, 0) > 0 and party != OTHERS_PARTY_NAME
    }


def score_forecast(
    evidence: Evidence,
    uncertainty: UncertaintyConfig,
    *,
    given_votes: bool = False,
    old_average: bool = False,
    simulate: bool = False,
) -> Score:
    """Forecast one past election with the live model and score it.

    Args:
        evidence: The election and what its forecast is made from.
        uncertainty: The seat rule and errors. With *given_votes* and *simulate*, the
            errors that no longer apply are switched off.
        given_votes: Use the actual votes in place of the polls.
        old_average: Weigh the polls as the model once did.
        simulate: Also simulate the ranges.
    """
    campaign = evidence.campaign
    db = _build_database(evidence)
    cfg = HolyroodSimulationConfig(
        as_of_date=campaign.as_of,
        since_date=campaign.as_of,
        half_life_days=1,  # Replaced, like since_date, by dated() below.
        constituency_election_name=ElectionType.holyrood_general.value,
        uncertainty=known_votes_config(uncertainty) if given_votes else uncertainty,
        poll_average=campaign_poll_average(campaign, old_average=old_average),
        simulate=simulate,
        excluded_parties=campaign.excluded_parties,
    ).dated(
        campaign.as_of,
        OLD_HALF_LIFE_DAYS if old_average else None,
        OLD_WINDOW_DAYS if old_average else None,
    )
    averages = _votes_as_averages(evidence, db) if given_votes else None
    # The model prints its progress, which would repeat for every run.
    with contextlib.redirect_stdout(io.StringIO()):
        output = run_holyrood_simulation(db, cfg, poll_aggregations=averages)
    names = {party.id: party.name for party in db.get_all_parties()}
    seat_names = {seat.id: seat.seat_name for seat in output.all_seats}
    winners = {
        seat_names[row["seat_id"]]: names[row["party_id"]]
        for row in output.const_projected
        if row["elected"]
    }
    region_names = {region.id: region.name for region in db.get_regions_for_map(1)}
    region_by_seat_id = {seat.id: seat.region_id for seat in output.all_seats}
    list_seats: dict[str, dict[str, int]] = {}
    for row in output.list_projected:
        if row["elected"]:
            region_id = region_by_seat_id[row["seat_id"]]
            assert region_id is not None  # _build_database gives every seat one.
            region = list_seats.setdefault(region_names[region_id], defaultdict(int))
            region[names[row["party_id"]]] += 1
    ranges = output.ranges
    return Score(
        actual=evidence.result.seats,
        forecast={p: seats["total"] for p, seats in output.seat_summary.items()},
        constituencies_wrong=constituencies_wrong(evidence.result.winners, winners),
        seat_ranges={}
        if ranges is None
        else {
            names[party]: (outcome.seats[0], outcome.seats[2])
            for party, outcome in ranges.run.summary.national.items()
        },
        ranges=ranges,
        winners=winners,
        list_seats=list_seats,
    )


def campaign_poll_average(
    campaign: Campaign, *, old_average: bool = False
) -> PollAverageConfig:
    """The live poll average settings, with the campaign's own polling day.

    *old_average* also lifts the limit on one pollster.
    """
    config = replace(
        load_holyrood_poll_average_config(), polling_day=campaign.polling_day
    )
    return replace(config, max_pollster_share=1.0) if old_average else config


# ── What the faults in the inputs do ──────────────────────────────────────────


def _edit_constituency_shares(
    evidence: Evidence, edit: Callable[[dict[str, float]], dict[str, float]]
) -> Evidence:
    return replace(
        evidence,
        polls=tuple(
            replace(poll, shares=edit(dict(poll.shares)))
            if poll.ballot == "constituency"
            else poll
            for poll in evidence.polls
        ),
    )


def without_polled_others(evidence: Evidence) -> Evidence:
    """Ignore the constituency polls' "Others", which then keeps its last share."""
    return _edit_constituency_shares(
        evidence, lambda shares: {k: v for k, v in shares.items() if k != "others"}
    )


def with_others_as_greens(evidence: Evidence) -> Evidence:
    """Count all of the constituency polls' "Others" as Greens, the most it could be."""
    return _edit_constituency_shares(
        evidence,
        lambda shares: {
            "green" if key == "others" else key: share for key, share in shares.items()
        },
    )


# The Greens' share of the 2011 list vote, from the 2016 polling page.
GREENS_2011_LIST_SHARE = 4.4


def with_2011_green_votes(evidence: Evidence) -> Evidence:
    """Move list votes from "Others" to the Greens in the regions that omit them.

    The 2011 file gives the Greens only in Glasgow and Lothian. This gives them one
    share in the other six regions, so that they reach their known Scotland-wide share.
    Theirs was not really even, so it is an estimate.
    """
    greens = "Scottish Greens"
    regions = evidence.baseline.regions
    total = sum(sum(votes.values()) for votes in regions.values())
    known = sum(votes.get(greens, 0) for votes in regions.values())
    gaps = {
        name: sum(votes.values())
        for name, votes in regions.items()
        if greens not in votes
    }
    share = (GREENS_2011_LIST_SHARE / 100 * total - known) / sum(gaps.values())
    filled = {name: dict(votes) for name, votes in regions.items()}
    for name, size in gaps.items():
        moved = round(share * size)
        filled[name][greens] = moved
        filled[name][OTHERS_PARTY_NAME] -= moved
    return replace(evidence, baseline=replace(evidence.baseline, regions=filled))


# Constituencies that constituency_regions.json puts in the wrong region, with the right
# one. The votes show it: with these moves every region's constituency votes come within
# 6% of its list votes in all five results, against up to 45% out as the file stands.
REGION_CORRECTIONS = {
    "11": {
        "Midlothian South, Tweeddale and Lauderdale": "South Scotland",
        "Paisley": "West Scotland",
    },
    "12": {
        "East Kilbride": "South Scotland",
        "Hamilton, Larkhall and Stonehouse": "South Scotland",
        "Midlothian North": "Edinburgh and Lothians East",
        "Midlothian South, Tweeddale and Lauderdale": "South Scotland",
    },
}


def with_correct_regions(evidence: Evidence) -> Evidence:
    """Put every constituency in its own region (:data:`REGION_CORRECTIONS`)."""
    corrections = REGION_CORRECTIONS[evidence.campaign.map_key]
    return replace(evidence, region_by_seat={**evidence.region_by_seat, **corrections})


# ── The whole backtest ────────────────────────────────────────────────────────

type Change = Callable[[Evidence], Evidence]

# Each change to the inputs, and the elections it applies to.
CHANGES: dict[str, tuple[Change, tuple[int, ...]]] = {
    "2016: constituency polls' Others ignored": (without_polled_others, (2016,)),
    "2016: constituency polls' Others all Green": (with_others_as_greens, (2016,)),
    "2016: 2011 Green list votes filled in": (with_2011_green_votes, (2016,)),
    "All: constituencies in their right regions": (
        with_correct_regions,
        tuple(CAMPAIGNS),
    ),
}

type Scores = dict[int, Score]


@dataclass(frozen=True, slots=True)
class Backtest:
    """Every score, by election year.

    Attributes:
        evidence: What the forecasts were made from.
        from_polls: Forecasts from the polls by version, the model's own first.
        from_votes: The same from the actual votes.
        changed: The model's own forecasts from the polls with the inputs changed. An
            election the change does not touch keeps its score.
    """

    evidence: dict[int, Evidence]
    from_polls: dict[str, Scores]
    from_votes: dict[str, Scores]
    changed: dict[str, Scores]


MODEL = "The model"
FLAT = "Flat swing"
OLD_AVERAGE = "Old poll average"


def run_backtest(directory: Path = INPUTS_DIR) -> Backtest:
    """Score every forecast with the live settings."""
    config = load_holyrood_uncertainty_config()
    flat = flat_swing_config(config)
    evidence = {
        year: load_evidence(campaign, directory) for year, campaign in CAMPAIGNS.items()
    }

    def scores(settings: UncertaintyConfig, **options: bool) -> Scores:
        return {
            year: score_forecast(item, settings, **options)
            for year, item in evidence.items()
        }

    model = scores(config, simulate=True)
    return Backtest(
        evidence,
        from_polls={
            MODEL: model,
            FLAT: scores(flat),
            OLD_AVERAGE: scores(config, old_average=True),
            f"{OLD_AVERAGE}, flat swing": scores(flat, old_average=True),
        },
        from_votes={
            MODEL: scores(config, given_votes=True, simulate=True),
            FLAT: scores(flat, given_votes=True),
        },
        changed={
            name: model
            | {
                year: score_forecast(change(evidence[year]), config, simulate=True)
                for year in years
            }
            for name, (change, years) in CHANGES.items()
        },
    )
