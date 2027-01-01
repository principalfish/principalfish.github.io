"""Score the Westminster model on past general elections.

Two tests, both through the functions a live run uses:

- **Given the actual votes** (:func:`score_given_votes`): ``project_seat_votes`` is
  fed each region's true swing, so only the step from votes to seats is tested. The
  simulation then runs with its polling errors off, leaving the errors that belong
  to that step (seat and swing type), and its ranges are checked.
- **End to end** (:func:`score_end_to_end`): the site's own campaign polls for 2017,
  2019 and 2024 go through ``collect_poll_shares``, ``correct_regional_averages`` and
  ``compute_region_diffs``, the projection and the full simulation.

A miss is measured in net seats misallocated: half the sum of the absolute seat
errors by party. Everything covers Great Britain only, because Northern Ireland is
not polled and keeps its baseline.

The configured database is never opened. Elections come from JSON files, polls from CSV
files, and the averaging code reads those polls from a private in-memory SQLite
database.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from core.config import DatabaseConfig
from core.db import Database
from core.schema import Map, Party, Poll, PollRow, Pollster, Region
from models.support.monte_carlo import (
    SimulationInputs,
    build_simulation_inputs,
    run_simulations,
)
from models.support.poll_average import PollAverageConfig, averaging_for
from models.support.uncertainty import UncertaintyConfig, load_uncertainty_config
from models.westminster.poll_areas import KNOWN_AREAS, RegionBaseline
from models.westminster.regional_correction import correct_regional_averages
from models.westminster.run_uns_model import (
    PARTY_ID_ALIASES,
    SeatRef,
    build_poll_simulation_inputs,
    collect_poll_shares,
    compute_region_diffs,
    load_westminster_poll_average_config,
    project_seat_votes,
)

DATA_DIR = Path(__file__).resolve().parents[2]
FIXTURE_DIR = DATA_DIR / "tests" / "fixtures" / "westminster_backtest"
PAIRS_PATH = FIXTURE_DIR / "pairs.json"
BASELINE_PATH = FIXTURE_DIR / "baseline.json"
POPULATIONS_PATH = DATA_DIR / "inputs" / "westminster" / "region_populations.csv"
# Older elections from Electoral Calculus, which states no terms for reuse. The file
# stays outside the repository; only scores computed from it may be committed.
EXTRA_PAIRS_PATH = (
    Path.home() / "dbs" / "westminster-backtest" / "historical-pairs.json"
)

# The model's own party ids, so that its "Others" handling applies here too.
PARTY_IDS = {
    "lab": 1,
    "reform": 2,
    "plaid": 3,
    "con": 4,
    "ld": 5,
    "green": 6,
    "snp": 8,
    "ukip": 14,
    "other": 15,
}
PARTY_KEYS = {party_id: key for key, party_id in PARTY_IDS.items()}
OTHERS = PARTY_IDS["other"]

# "n" marks a notional result (the earlier election on the later one's boundaries) and
# "r" the 1987 result without the seats that were redrawn before 1992.
ALL_PAIRS = (
    "1983→1987",
    "1987r→1992",
    "1992n→1997",
    "1997→2001",
    "2001n→2005",
    "2005n→2010",
    "2010→2015",
    "2015→2017",
    "2017→2019",
    "2019n→2024",
)
# Read from EXTRA_PAIRS_PATH; the other six are committed.
EXTRA_PAIRS = ("1983→1987", "1987r→1992", "1992n→1997", "2001n→2005")
COMMITTED_PAIRS = tuple(label for label in ALL_PAIRS if label not in EXTRA_PAIRS)
LANDSLIDES = ("1992n→1997", "2019n→2024")
# Polling day and the pair of elections behind each end-to-end test.
CAMPAIGNS = {
    2017: (date(2017, 6, 8), "2015→2017"),
    2019: (date(2019, 12, 12), "2017→2019"),
    2024: (date(2024, 7, 4), "2019n→2024"),
}

# Ways of treating the English regions' differences in the polls, as values of
# ``regional_spread_kept``: 2 puts each region half-way to the England figure.
STRETCHED = "stretched"
# Stretched too, but only between the areas a poll published, not inside them.
BETWEEN_AREAS = "between areas only"
SPREAD_VERSIONS = {
    "as polled": 1.0,
    STRETCHED: 0.82,
    BETWEEN_AREAS: 0.82,
    "half-way to England": 2.0,
}
# Seats by which another version must beat the stretched one to be chosen.
SPREAD_MARGIN = 5

# Ranges are scored for the largest parties by seats won, "Others" left out.
RANGE_PARTIES = 5
SIMULATIONS = 2_000
SEED = 1

# Poll file columns and the party each one counts. The "ukip" column holds UKIP in
# 2017, the Brexit Party (stored under UKIP's id) in 2019 and Reform UK in 2024.
POLL_COLUMNS = {
    "conservative": "con",
    "labour": "lab",
    "libdems": "ld",
    "ukip": "ukip",
    "green": "green",
    "snp": "snp",
    "plaidcymru": "plaid",
    "other": "other",
}
POLL_HEADER = (
    "code",
    "company",
    "day",
    "month",
    "year",
    "region",
    "total",
    *POLL_COLUMNS,
)
# Sample size for a poll whose file rows are percentages with no respondent count.
ASSUMED_SAMPLE_SIZE = 1_000
# How far below zero rounding can push a count worked out from other areas' counts.
ROUNDING_TOLERANCE = 2

Shares = dict[int, float]


class BacktestError(ValueError):
    """A backtest input is missing or malformed."""


# ── Settings ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class BacktestSettings:
    """The model settings under test.

    Attributes:
        uncertainty: The simulation settings, including the simulation count.
        poll_average: The poll average's settings. Each campaign puts its own polling
            day in them.
        seed: Random seed, the same for every election.
    """

    uncertainty: UncertaintyConfig
    poll_average: PollAverageConfig
    seed: int = SEED

    @classmethod
    def current(cls) -> BacktestSettings:
        """Today's production settings, at the backtest's simulation count."""
        return cls(
            replace(load_uncertainty_config(), simulations=SIMULATIONS),
            replace(load_westminster_poll_average_config(), polling_day=None),
        )

    def to_json(self) -> dict[str, object]:
        """Return the settings as JSON data."""
        return asdict(self) | {"poll_average": self.poll_average.to_json()}


# ── Election pairs ────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class ElectionPair:
    """Two elections on the same seats: the baseline and the one to predict.

    Party keys are the model's party ids and region ids are arbitrary integers.

    Attributes:
        label: For example ``"2015→2017"``.
        region_names: Region name by region id.
        region_by_seat: Region id by seat id.
        base_votes: The baseline election's votes by seat id then party id.
        target_votes: The predicted election's votes, for the same seats.
        winners: The party that won each seat at the predicted election.
    """

    label: str
    region_names: dict[int, str]
    region_by_seat: dict[int, int | None]
    base_votes: dict[int, dict[int, float]]
    target_votes: dict[int, dict[int, float]]
    winners: dict[int, int]

    @property
    def party_universe(self) -> set[int]:
        """Every party with votes at either election."""
        return {
            party
            for votes in (self.base_votes, self.target_votes)
            for seat in votes.values()
            for party in seat
        }

    @property
    def actual_seats(self) -> dict[int, int]:
        """Seats each party won at the predicted election."""
        return _count(self.winners.values())


def load_pairs(path: Path = PAIRS_PATH) -> dict[str, ElectionPair]:
    """Load the election pairs in a JSON file, by label.

    The file holds ``pairs`` (``label``, ``base``, ``target``) and ``elections``, each
    with ``seats`` keyed by name or code: ``region``, ``votes`` by party key and
    ``winner``. A pair uses the seats its two elections share.

    Raises:
        BacktestError: The file is not in that form, or a pair's elections put a
            seat in different regions.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            pair["label"]: _build_pair(
                pair["label"],
                data["elections"][pair["base"]]["seats"],
                data["elections"][pair["target"]]["seats"],
            )
            for pair in data["pairs"]
        }
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError) as err:
        raise BacktestError(f"{path} is not a valid pairs file: {err!r}") from err


def _build_pair(
    label: str, base: Mapping[str, Any], target: Mapping[str, Any]
) -> ElectionPair:
    names = sorted(base.keys() & target.keys())
    regions = sorted({base[name]["region"] for name in names})
    region_ids = {region: index for index, region in enumerate(regions, start=1)}
    region_by_seat: dict[int, int | None] = {}
    base_votes: dict[int, dict[int, float]] = {}
    target_votes: dict[int, dict[int, float]] = {}
    winners: dict[int, int] = {}
    for seat_id, name in enumerate(names, start=1):
        before, after = base[name], target[name]
        if before["region"] != after["region"]:
            raise BacktestError(f"{label}: {name} changes region")
        region_by_seat[seat_id] = region_ids[before["region"]]
        base_votes[seat_id] = _party_votes(before["votes"])
        target_votes[seat_id] = _party_votes(after["votes"])
        winners[seat_id] = PARTY_IDS[after["winner"]]
    return ElectionPair(
        label,
        {region_id: region for region, region_id in region_ids.items()},
        region_by_seat,
        base_votes,
        target_votes,
        winners,
    )


def _party_votes(votes: Mapping[str, int]) -> dict[int, float]:
    return {PARTY_IDS[key]: float(count) for key, count in votes.items() if count}


def _count(winners: Iterable[int]) -> dict[int, int]:
    counts: dict[int, int] = defaultdict(int)
    for party in winners:
        counts[party] += 1
    return dict(counts)


def vote_shares(
    votes: Mapping[int, Mapping[int, float]], seat_ids: Iterable[int]
) -> Shares:
    """Each party's percentage of the votes cast across *seat_ids*."""
    totals: dict[int, float] = defaultdict(float)
    for seat_id in seat_ids:
        for party, count in votes[seat_id].items():
            totals[party] += count
    turnout = sum(totals.values())
    return {party: count / turnout * 100.0 for party, count in totals.items()}


def region_shares(
    pair: ElectionPair, votes: Mapping[int, Mapping[int, float]]
) -> dict[int, Shares]:
    """Each party's percentage by region id, for either of the pair's elections."""
    return {
        region: vote_shares(
            votes,
            [seat for seat, home in pair.region_by_seat.items() if home == region],
        )
        for region in pair.region_names
    }


# ── Scores ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Score:
    """One election's predicted and actual seats, by party key.

    Attributes:
        label: The election pair, or the campaign's year.
        actual: Seats won.
        projected: Seats in the central projection.
        ranges: Simulated seats (low, median, high) for the largest parties.
    """

    label: str
    actual: dict[str, int]
    projected: dict[str, int]
    ranges: dict[str, tuple[int, int, int]]

    @property
    def misallocated(self) -> int:
        """Net seats given to the wrong party in the totals."""
        return net_misallocated(self.actual, self.projected)

    @property
    def hits(self) -> int:
        """How many of the ranges hold the actual seat total."""
        return sum(
            low <= self.actual[key] <= high
            for key, (low, _median, high) in self.ranges.items()
        )

    def to_json(self) -> dict[str, object]:
        """Return the score as JSON data."""
        return {
            "misallocated": self.misallocated,
            "actual": self.actual,
            "projected": self.projected,
            "ranges": {key: list(value) for key, value in self.ranges.items()},
            "ranges_hit": self.hits,
        }


def net_misallocated(actual: Mapping[str, int], projected: Mapping[str, int]) -> int:
    """Half the sum of the absolute seat errors by party.

    Raises:
        BacktestError: The two do not cover the same number of seats.
    """
    if sum(actual.values()) != sum(projected.values()):
        raise BacktestError("actual and projected seats differ in total")
    return (
        sum(
            abs(actual.get(key, 0) - projected.get(key, 0))
            for key in actual.keys() | projected.keys()
        )
        // 2
    )


def _score(
    label: str,
    pair: ElectionPair,
    region_swings: dict[int, dict[int, float]],
    party_universe: set[int],
    region_baseline: dict[int, Shares],
    inputs: SimulationInputs,
    config: UncertaintyConfig,
    seed: int,
) -> Score:
    """Project and simulate one election, and set both beside the result."""
    votes, _winners = project_seat_votes(
        pair.base_votes,
        pair.region_by_seat,
        party_universe,
        region_swings,
        PARTY_KEYS,
        baseline_region_shares=region_baseline,
        config=config,
    )
    projected = _count(int(row["party_id"]) for row in votes if row["elected"])
    actual = pair.actual_seats
    outcome = run_simulations(inputs, config, seed, keep_raw=False).summary.national
    largest = sorted(
        actual.keys() - {OTHERS}, key=lambda party: (-actual[party], party)
    )
    return Score(
        label,
        _by_key(actual),
        _by_key(projected),
        {PARTY_KEYS[p]: outcome[p].seats for p in largest[:RANGE_PARTIES]},
    )


def _by_key(seats: Mapping[int, int]) -> dict[str, int]:
    """Seats by party key, most seats first."""
    ranked = sorted(seats.items(), key=lambda item: (-item[1], item[0]))
    return {PARTY_KEYS[party]: count for party, count in ranked}


# ── Given the actual votes ────────────────────────────────────────────────────


def score_given_votes(pair: ElectionPair, settings: BacktestSettings) -> Score:
    """Score the votes-to-seats step, using the election's true regional swings.

    The simulation keeps its seat and swing-type errors and has every polling error
    switched off, since the regional shares are known.
    """
    before = region_shares(pair, pair.base_votes)
    after = region_shares(pair, pair.target_votes)
    parties = pair.party_universe
    swings = {
        region: {
            party: after[region].get(party, 0.0) - before[region].get(party, 0.0)
            for party in parties
        }
        for region in pair.region_names
    }
    national = vote_shares(pair.target_votes, pair.target_votes)
    config = replace(settings.uncertainty, sigma_nat=0.0, sigma_reg=0.0)
    inputs = build_simulation_inputs(
        config=config,
        seat_party_vote_totals=pair.base_votes,
        region_by_seat_id=pair.region_by_seat,
        party_universe=parties,
        region_swings=swings,
        region_baseline_shares=before,
        region_average_shares=after,
        region_variances={
            region: dict.fromkeys(shares, 0.0) for region, shares in after.items()
        },
        national_average_shares=national,
        national_variances=dict.fromkeys(national, 0.0),
        additive_party_ids=set(PARTY_ID_ALIASES.values()),
    )
    return _score(
        pair.label, pair, swings, parties, before, inputs, config, settings.seed
    )


# ── Campaign polls ────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class CampaignPoll:
    """One GB-wide poll's regional breakdown.

    Attributes:
        pollster: The pollster's name, the same across its different table layouts.
        day: The day the poll file gives it.
        sample_size: Respondents behind it.
        areas: For each area it reports, the regions the area covers and each
            party's percentage there, by party key.
    """

    pollster: str
    day: date
    sample_size: int
    areas: tuple[tuple[tuple[str, ...], dict[str, float]], ...]


def load_campaign_polls(year: int, directory: Path = FIXTURE_DIR) -> list[CampaignPoll]:
    """Load the polls of one campaign from ``polls_<year>.csv``.

    The files leave out one GB-wide poll, Ipsos of 1 June 2017: its area rows are
    misplaced in every version of the site's history, and give Wales negative counts.

    Raises:
        BacktestError: A row is malformed, repeats an area, or names a company or
            area missing from ``polling_areas.json``; or a poll's areas contradict
            each other.
    """
    path = directory / f"polls_{year}.csv"
    layouts = json.loads((directory / "polling_areas.json").read_text(encoding="utf-8"))
    companies: dict[str, str] = {}
    days: dict[str, date] = {}
    tables: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if tuple(reader.fieldnames or ()) != POLL_HEADER:
            raise BacktestError(f"{path}: unexpected columns {reader.fieldnames}")
        for row in reader:
            where = f"{path}:{reader.line_num}"
            # DictReader files extra cells under None and fills missing ones with it.
            if None in row or None in row.values():
                raise BacktestError(f"{where}: wrong number of columns")
            code, company, area = row["code"], row["company"], row["region"]
            try:
                day = date(int(row["year"]), int(row["month"]), int(row["day"]))
                counts = {
                    column: int(row[column] or 0) for column in ("total", *POLL_COLUMNS)
                }
            except ValueError as err:
                raise BacktestError(f"{where}: {err}") from err
            if min(counts.values()) < 0:
                raise BacktestError(f"{where}: negative count")
            if company not in layouts:
                raise BacktestError(f"{where}: unknown company {company!r}")
            if (companies.setdefault(code, company), days.setdefault(code, day)) != (
                company,
                day,
            ):
                raise BacktestError(f"{where}: poll {code} changes company or date")
            if area in tables[code]:
                raise BacktestError(f"{where}: poll {code} repeats {area}")
            tables[code][area] = counts
    return [
        _campaign_poll(
            f"{path}: poll {code}",
            companies[code],
            days[code],
            areas,
            layouts[companies[code]],
        )
        for code, areas in tables.items()
    ]


def _campaign_poll(
    where: str,
    company: str,
    day: date,
    tables: dict[str, dict[str, int]],
    layout: Mapping[str, Mapping[str, Collection[str]]],
) -> CampaignPoll:
    """Untangle a poll's overlapping areas and turn its counts into percentages."""
    try:
        if company == "icm":
            # ICM printed Scotland inside North and Wales inside Midlands.
            _subtract(tables["North"], tables["Scotland"])
            _subtract(tables["Midlands"], tables["Wales"])
        elif company == "mori":
            # Ipsos printed no Wales column: it is what the English and Welsh areas
            # hold beyond England, and Midlands includes it. London is part of South in
            # 2017 and a separate area from 2019.
            wales = tables["Wales"]
            england_and_wales = ["North", "Midlands", "South"]
            if day.year >= 2019:
                england_and_wales.append("London")
            for column in wales:
                wales[column] = (
                    sum(tables[area][column] for area in england_and_wales)
                    - tables["England"][column]
                )
            _subtract(tables["Midlands"], wales)
            if day.year < 2019:
                _subtract(tables["South"], tables["London"])
            del tables["England"]
        columns = dict(POLL_COLUMNS)
        if day.year >= 2024:
            columns["ukip"] = "reform"
        areas = []
        for area, counts in tables.items():
            if min(counts.values()) < -ROUNDING_TOLERANCE:
                raise BacktestError(f"{where}: {area} works out below zero: {counts}")
            votes = {key: max(counts[column], 0) for column, key in columns.items()}
            named = sum(votes.values())
            if named > 0:
                areas.append(
                    (
                        tuple(layout["areas"][area]),
                        {key: 100.0 * count / named for key, count in votes.items()},
                    )
                )
    except KeyError as err:
        raise BacktestError(f"{where}: missing or unknown area {err}") from err
    totals = [counts["total"] for counts in tables.values()]
    percentages_only = all(total == 100 for total in totals)
    return CampaignPoll(
        str(layout["pollster"]),
        day,
        ASSUMED_SAMPLE_SIZE if percentages_only else sum(totals),
        tuple(areas),
    )


def _subtract(whole: dict[str, int], part: Mapping[str, int]) -> None:
    for column, count in part.items():
        whole[column] -= count


def _poll_rows(poll: CampaignPoll, pair: ElectionPair) -> dict[int | None, Shares]:
    """A poll's percentages by region id, with its Great Britain figure under None.

    An area covering several regions is entered as the live importers store it, with
    its own percentages in each of them. The averaging code then finds the area and
    gives each region the area's swing.

    The files hold no national figure, so one is made from the areas, weighted by
    their votes at the baseline election.

    Raises:
        BacktestError: The poll misses a region, or has an area the averaging code
            would not recognise.
    """
    region_ids = {name: region for region, name in pair.region_names.items()}
    rows: dict[int | None, Shares] = {}
    national: dict[int, float] = defaultdict(float)
    turnout = 0.0
    for names, percentages in poll.areas:
        if len(names) > 1 and frozenset(names) not in KNOWN_AREAS:
            raise BacktestError(f"{poll.pollster} {poll.day}: unknown area {names}")
        regions = {region_ids[name] for name in names}
        area_turnout = sum(
            sum(pair.base_votes[seat].values())
            for seat, home in pair.region_by_seat.items()
            if home in regions
        )
        turnout += area_turnout
        shares = {PARTY_IDS[key]: value for key, value in percentages.items()}
        for party, share in shares.items():
            national[party] += share * area_turnout
        for region in regions:
            rows[region] = dict(shares)
    if rows.keys() != pair.region_names.keys():
        raise BacktestError(f"{poll.pollster} {poll.day} does not cover every region")
    rows[None] = {party: total / turnout for party, total in national.items()}
    return rows


def _poll_database(
    polls: Iterable[CampaignPoll], pair: ElectionPair
) -> tuple[Database, int]:
    """Put the polls in a new in-memory database, for the averaging code to read."""
    # model_construct skips the environment, where the live database's path is set.
    db = Database(DatabaseConfig.model_construct(database_path=":memory:"))
    db.create_tables()
    with POPULATIONS_PATH.open(encoding="utf-8", newline="") as handle:
        populations = {
            row["region"]: int(row["population"]) for row in csv.DictReader(handle)
        }
    map_id = 1
    pollsters: dict[str, int] = {}
    with db.session() as session:
        session.add(Map(id=map_id, name=pair.label))
        session.add_all(Party(id=i, name=key) for key, i in PARTY_IDS.items())
        session.flush()
        session.add_all(
            Region(id=i, map_id=map_id, name=name, population=populations[name])
            for i, name in pair.region_names.items()
        )
        for poll_id, poll in enumerate(polls, start=1):
            if poll.pollster not in pollsters:
                pollsters[poll.pollster] = len(pollsters) + 1
                session.add(
                    Pollster(
                        id=pollsters[poll.pollster],
                        name=poll.pollster,
                        identifier=poll.pollster,
                    )
                )
            session.flush()
            session.add(
                Poll(
                    id=poll_id,
                    map_id=map_id,
                    pollster_id=pollsters[poll.pollster],
                    fieldwork_start=poll.day,
                    fieldwork_end=poll.day,
                    sample_size=poll.sample_size,
                )
            )
            session.flush()
            session.add_all(
                PollRow(
                    poll_id=poll_id, region_id=region, party_id=party, percentage=share
                )
                for region, shares in _poll_rows(poll, pair).items()
                for party, share in shares.items()
            )
    return db, map_id


# ── End to end ────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class CampaignProjection:
    """What the model makes of one campaign's polls, before projecting any seat.

    Attributes:
        parties: The parties projected.
        swings: Swing in points by region id then party id.
        baseline: The previous election's shares by region id.
        inputs: The simulation's inputs, which hold the poll averages.
    """

    parties: set[int]
    swings: dict[int, dict[int, float]]
    baseline: dict[int, Shares]
    inputs: SimulationInputs


def campaign_projection(
    year: int,
    pair: ElectionPair,
    polls: Iterable[CampaignPoll],
    settings: BacktestSettings,
    *,
    copy_areas: bool = False,
    between_areas: bool = False,
) -> CampaignProjection:
    """Average one campaign's polls into regional swings, as run on polling day.

    *copy_areas* gives every region of a poll's area the area's own percentages, to
    measure what giving it the area's swing is worth. *between_areas* restores the
    regional spread between the areas polls published, not inside them.
    """
    polling_day, _label = CAMPAIGNS[year]
    poll_average = replace(settings.poll_average, polling_day=polling_day)
    half_life_days, window_days = averaging_for(polling_day, poll_average)
    since = polling_day - timedelta(days=window_days)
    baseline = region_shares(pair, pair.base_votes)
    db, map_id = _poll_database(polls, pair)
    try:
        aggregation = collect_poll_shares(
            db,
            map_id,
            since,
            polling_day,
            half_life_days,
            {},
            {},
            baseline=None
            if copy_areas
            else RegionBaseline.from_votes(
                pair.region_names, pair.base_votes, pair.region_by_seat, baseline
            ),
            poll_average=poll_average,
            uncertainty=settings.uncertainty,
        )
        regions = {region.id: region for region in db.get_regions_for_map(map_id)}
    finally:
        db.engine.dispose()
    corrected = correct_regional_averages(
        aggregation,
        pair.region_names,
        pair.base_votes,
        pair.region_by_seat,
        baseline,
        unstretched_parties=set(PARTY_ID_ALIASES.values()),
        spread_kept=settings.uncertainty.regional_spread_kept,
        distances_in=aggregation.published_averages if between_areas else None,
    )
    national_votes: dict[int, float] = defaultdict(float)
    for votes in pair.base_votes.values():
        for party, count in votes.items():
            national_votes[party] += count
    parties, swings, _rows = compute_region_diffs(
        [SeatRef(seat, region) for seat, region in pair.region_by_seat.items()],
        regions,
        PARTY_KEYS,
        national_votes,
        corrected.weighted_sums,
        corrected.total_weights,
        vote_shares(pair.base_votes, pair.base_votes),
        baseline,
    )
    inputs = build_poll_simulation_inputs(
        settings.uncertainty,
        corrected,
        aggregation.sampling(),
        pair.base_votes,
        pair.region_by_seat,
        parties,
        swings,
        baseline,
        aggregation.averages,
    )
    return CampaignProjection(parties, swings, baseline, inputs)


def score_end_to_end(
    year: int,
    pair: ElectionPair,
    polls: Iterable[CampaignPoll],
    settings: BacktestSettings,
    *,
    copy_areas: bool = False,
    between_areas: bool = False,
) -> Score:
    """Score the whole model on one campaign's polls, as run on polling day.

    The two options are those of :func:`campaign_projection`.
    """
    campaign = campaign_projection(
        year,
        pair,
        polls,
        settings,
        copy_areas=copy_areas,
        between_areas=between_areas,
    )
    return _score(
        str(year),
        pair,
        campaign.swings,
        campaign.parties,
        campaign.baseline,
        campaign.inputs,
        settings.uncertainty,
        settings.seed,
    )


def score_spread_versions(
    pairs: Mapping[str, ElectionPair],
    settings: BacktestSettings,
    *,
    copy_areas: bool = False,
) -> dict[str, list[Score]]:
    """Score every campaign under each of :data:`SPREAD_VERSIONS`.

    With *copy_areas* the regions of an area do not differ, so the version that
    stretches between areas only is the stretched one, and is left out.
    """
    return {
        version: [
            score_end_to_end(
                year,
                pairs[label],
                load_campaign_polls(year),
                replace(
                    settings,
                    uncertainty=replace(
                        settings.uncertainty, regional_spread_kept=spread_kept
                    ),
                ),
                copy_areas=copy_areas,
                between_areas=version == BETWEEN_AREAS,
            )
            for year, (_day, label) in CAMPAIGNS.items()
        ]
        for version, spread_kept in SPREAD_VERSIONS.items()
        if not (copy_areas and version == BETWEEN_AREAS)
    }


def choose_spread_version(misallocated: Mapping[str, int]) -> str:
    """Pick the version with fewest seats misallocated; stretched wins near-ties."""
    best = min(misallocated, key=lambda version: misallocated[version])
    if misallocated[STRETCHED] <= misallocated[best] + SPREAD_MARGIN:
        return STRETCHED
    return best


# ── Report ────────────────────────────────────────────────────────────────────


def build_report(
    given: Mapping[str, Score],
    end_to_end: Mapping[str, Score],
    settings: BacktestSettings,
) -> dict[str, Any]:
    """Collect the scores, their totals and the settings as JSON data.

    The ten-pair totals are left out unless all ten pairs were scored.
    """
    missed = {label: score.misallocated for label, score in given.items()}
    committed = [given[label] for label in COMMITTED_PAIRS]
    given_totals = {
        "committed_six": sum(score.misallocated for score in committed),
        "committed_six_ranges_hit": sum(score.hits for score in committed),
        "committed_six_ranges": sum(len(score.ranges) for score in committed),
    }
    if missed.keys() == set(ALL_PAIRS):
        landslides = sum(missed[label] for label in LANDSLIDES)
        total = sum(missed.values())
        given_totals |= {
            "all_ten": total,
            "landslides": landslides,
            "other_eight": total - landslides,
            "without_2024": total - missed["2019n→2024"],
        }
    campaigns = list(end_to_end.values())
    return {
        "settings": settings.to_json(),
        "given_votes": {
            "elections": {label: score.to_json() for label, score in given.items()},
            "totals": given_totals,
        },
        "end_to_end": {
            "elections": {
                label: score.to_json() for label, score in end_to_end.items()
            },
            "totals": {
                "misallocated": sum(score.misallocated for score in campaigns),
                "misallocated_without_2024": sum(
                    score.misallocated for score in campaigns if score.label != "2024"
                ),
                "ranges_hit": sum(score.hits for score in campaigns),
                "ranges_hit_without_2024": sum(
                    score.hits for score in campaigns if score.label != "2024"
                ),
                "ranges": sum(len(score.ranges) for score in campaigns),
            },
        },
    }
