#!/usr/bin/env python3
"""Holyrood AMS Uniform National Swing projection model.

This script projects Scottish Parliament election results using a Uniform
National Swing (UNS) model applied to the Additional Member System (AMS).
It is the primary model run after importing new Scottish polls from Wikipedia,
and its output drives the "Current prediction" display on the election maps
front-end.

Typically run from the data console's Holyrood model page after a poll import, or from
the command line.


Electoral system — AMS
----------------------
The Scottish Parliament has 129 seats across 8 electoral regions.  Each voter
casts two ballots:

  Constituency ballot (FPTP) — 73 seats total
    Each constituency is a standard first-past-the-post race: the candidate
    with the most votes wins the seat outright.  The number of constituencies
    per region varies (between 8 and 10).

  Regional list ballot (D'Hondt proportional) — 56 seats total, 7 per region
    Parties submit a ranked candidate list for each region.  Seats are
    allocated using the D'Hondt divisor method: in each round every party's
    total regional list votes are divided by (seats already won + 1), and the
    party with the highest quotient wins the next seat.  Critically,
    *constituency wins count against a party* when seeding D'Hondt — so a
    party that dominates the constituency seats in a region will win fewer
    list seats there.  This compensatory mechanism means list seats tend to
    flow to parties shut out of constituency seats.

Because the two ballots interact (constituency wins reduce a party's D'Hondt
divisor), the model must run in two sequential passes.


Database model
--------------
Each Holyrood general election is stored as two linked Election rows:

  holyrood_general
    One Vote row per constituency per party, holding actual vote totals.
    This election drives Pass 1 (constituency FPTP).

  holyrood_list  (child of holyrood_general via parent_election_id)
    Vote rows are stored at *regional* granularity: all 7 list seat slots
    within a region carry *identical* vote totals equal to the full regional
    party vote.  This duplication is intentional — it lets the front-end
    render list seats in the same seat-centric format as constituency data
    without special-casing.  The model de-duplicates by reading votes only
    from the lowest-id seat per region ("List 1") and discarding the rest.

The default baseline for the projection is "2026 Scottish Parliament Election",
the 2026 result.  This is stored as the holyrood_general election of that name,
with its linked holyrood_list child.


Poll averaging
--------------
When run without --poll-shares the model fetches poll averages directly from
the database.  Constituency and list polls are handled separately:

  Constituency polls  (pollster identifier suffix: "_holyrood")
    Used to compute the swing applied in Pass 1 (FPTP).
    Swing = constituency poll average − baseline constituency national share.

  List polls  (pollster identifier suffix: "_holyrood_list")
    Used to compute the swing applied in Pass 2 (D'Hondt).
    Swing = list poll average − baseline list national share.
    Falls back to constituency swing if no list polls are found.

Each poll is weighted by its age and its pollster's weight field, with a limit on
any one pollster's share, as in the Westminster model (models.support.poll_average).
The half-life, the polling window and the limit are in poll_average_config.json
beside this script. The file is required.  A half-life or window given on the command
line replaces the file's.

Only polls whose fieldwork began after the last election count, whatever the window.
The last election is the baseline election, so its election_date must be set.  A run
with no constituency poll to average is an error.

Since Scottish polls are published at the national level (not per-region),
a single national swing is computed per party and applied uniformly to every
region.


Projection — two-pass UNS
--------------------------
Swings are in percentage points on a 0–100 scale (+2.5 = party share up 2.5 pp).

Pass 1 — Constituency seats (FPTP):
  For each of the 73 constituency seats:
  1. Compute each party's baseline vote-share from the baseline constituency result.
  2. Add the constituency swing for that party. A party that loses a large part of
     its share of the region loses more where it was strong (models.support.swing,
     with the settings in uncertainty_config.json beside this script).
  3. Clamp any negative share to zero.
  4. Renormalise all shares to sum to 100%.
  5. The party with the highest adjusted share wins the seat.

Pass 2 — List seats (D'Hondt):
  For each of the 8 regions:
  1. Take the baseline regional list vote totals (from holyrood_list).
  2. Apply the list swing per party, clamp, and renormalise.
  3. Scale the adjusted shares back to vote totals.
  4. Run D'Hondt for 7 seats, seeding each party's divisor with its
     constituency wins from Pass 1 in that region.  "Others" is several parties
     added together, so it keeps its votes but cannot win a list seat.
  5. Number the winners. Each party first keeps the "List N" seats it holds in
     the baseline result, and the other winners fill the rest in the order they
     won, so only a real gain changes a seat's party.

An empty swing dict reproduces the baseline election result exactly.


Output
------
The model stores each run in the database and writes these files:

  electionmaps/data/results/holyrood-prediction.json
    A ``pf-results-v4`` JSON payload consumed by the front-end map renderer.
    Contains one entry per seat (both constituency and list) with the winning
    party and per-party adjusted vote totals, and each constituency's chances.
    ``swings`` holds the swings the run used, by ballot, region and party.

  electionmaps/data/results/holyrood-prediction-meta.json
    The "Latest poll used" snippet shown beneath the prediction.

  electionmaps/data/results/holyrood-prediction-uncertainty.json
    The ranges (``pf-uncertainty-v1``), with the prediction's ``uncertaintyId``.  A run
    without ranges removes it.

  electionmaps/data/results/holyrood-trends.json
    The poll tracker's history: the stored runs' national results, leaving out runs
    that change nothing.

The first three describe the latest stored run on any map, so a run dated before it
leaves them alone.  A run over a range of dates writes them for the last date that
worked.

A run with ranges also writes every simulation to HOLYROOD_SIMULATIONS_PATH, outside the
repo, if it is the latest stored run on any map (:func:`save_raw_simulations`).  A run
over a range of dates writes that file only if its last date works.  The console explains
single simulations from it.

It does **not** touch ``map-modes.json``: the ``current-holyrood-prediction``
entry is registered there once and preserved by ``export_elections.py`` (which is
the single writer of the manifest).  Run the export after this script to refresh
the static data; the data console's Holyrood runs do it themselves only when "Export
when done" is ticked and the run is not a dry run.


CLI usage
---------
  # Default: fetch polls from DB, run the model, store the run and write its files
  # (see Output)
  python data/models/holyrood/run_holyrood_uns_model.py

  # Override poll shares manually (bypasses DB poll averaging)
  python data/models/holyrood/run_holyrood_uns_model.py \\
      --poll-shares '{"snp":34,"lab":29,"con":20,"ld":7,"green":8,"alba":2}'

  # Use a different baseline election
  python data/models/holyrood/run_holyrood_uns_model.py \\
      --election-name "2021 Scottish Parliament Election"

  # Print seat totals and their ranges without writing results or files
  python data/models/holyrood/run_holyrood_uns_model.py --dry-run

Every run also simulates elections (models.support.two_ballot) for its ranges and
chances, unless given --no-uncertainty or --poll-shares.
"""

from __future__ import annotations

import argparse
import math
import re
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from itertools import chain
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from sqlalchemy import select as sa_select

from core.config import DatabaseConfig
from core.db import Database
from core.schema import Election, ElectionType, Poll, Pollster, Seat
from export.forecast_swings import (
    CONSTITUENCY_BALLOT,
    LIST_BALLOT,
    SwingsBlock,
    add_swings,
    swings_block,
)
from export.uncertainty import link_uncertainty_payload, sync_uncertainty_file
from models.holyrood.holyrood_uncertainty import (
    HolyroodPollAggregation,
    HolyroodPollSample,
    HolyroodRanges,
    LastElection,
    ListCount,
    PollSamplingConfig,
    load_poll_sampling_config,
    range_blocks,
    ranges_report,
    sampling_correlations,
    sampling_variances,
    settings_hash,
    uncertainty_payload,
)
from models.support.cli import (
    has_explicit_window,
    parse_manual_shares,
    single_date_window,
    validate_date_range,
    validate_date_window,
    validate_day_count,
    validate_half_life,
    validate_manual_share,
    validate_run_arguments,
)
from models.support.history import HistoryRecomputationError
from models.support.io import (
    OutputPublicationError,
    publish_json,
    validate_output_target,
)
from models.support.monte_carlo import DrawsMeta
from models.support.persistence import (
    OutputScope,
    OutputVote,
    UncertaintyPayload,
    UncertaintyStoreError,
    delete_outputs,
    holyrood_uns_scope,
    latest_saved_run,
    output_dates,
    replace_output,
)
from models.support.poll_average import (
    PollAverageConfig,
    PollAverageConfigError,
    PollAveraging,
    automatic_window_days,
    averaging_for,
    limited_poll_weights,
    load_poll_average_config,
)
from models.support.polling import (
    PollContributor,
    PollSource,
    effective_pollster_weight,
    select_poll_endpoint,
)
from models.support.public_uncertainty import SeatBand, public_document, seat_bands
from models.support.seat_names import is_list_seat
from models.support.summaries import recorded_vote_rows
from models.support.swing import (
    fall_fraction,
    proportional_fraction,
    proportional_swing_where,
    share_after_swing,
)
from models.support.trends import (
    default_trend_path,
    publish_trends,
    trend_batch,
    validate_trend_scope,
)
from models.support.two_ballot import (
    BallotInputs,
    TwoBallotInputs,
    build_ballot_inputs,
    run_two_ballot_simulations,
)
from models.support.two_ballot_replay import save_two_ballot_draws
from models.support.uncertainty import (
    UncertaintyConfig,
    UncertaintyError,
    load_uncertainty_config,
)

BASELINE_ELECTION_NAME = "2026 Scottish Parliament Election"
LIST_SEATS_PER_REGION = 7

# Repository root, used to derive front-end output paths (prediction + trends).
_REPO_ROOT = Path(__file__).resolve().parents[3]
HOLYROOD_TREND_CACHE_JSON = default_trend_path("holyrood")
HOLYROOD_UNCERTAINTY_CONFIG_PATH = Path(__file__).with_name("uncertainty_config.json")
HOLYROOD_POLL_AVERAGE_CONFIG_PATH = Path(__file__).with_name("poll_average_config.json")


class HolyroodPollsError(ValueError):
    """The polls of this parliament cannot be averaged."""


def load_holyrood_uncertainty_config() -> UncertaintyConfig:
    """Load Holyrood's settings: the seat rule, the errors and the majority.

    Raises:
        UncertaintyConfigError: The file is missing, incomplete or malformed. The
            loader's defaults are Westminster's, so none is ever used here.
    """
    return load_uncertainty_config(HOLYROOD_UNCERTAINTY_CONFIG_PATH, required=True)


def load_holyrood_poll_average_config() -> PollAverageConfig:
    """Load Holyrood's poll average settings.

    Raises:
        PollAverageConfigError: The file is missing, incomplete or malformed.
    """
    return load_poll_average_config(HOLYROOD_POLL_AVERAGE_CONFIG_PATH)


def default_sqlite_path() -> Path:
    """The configured database file, read from the environment on every call.

    Deliberately not a module constant: a path computed at import is whatever
    ``.env`` said when the module was first loaded, so a test (or any caller)
    that points ``DATABASE_PATH`` elsewhere afterwards would still write — and
    delete — against the original database.
    """
    return Path(DatabaseConfig.from_env().database_path)


def database_file(db: Database) -> Path:
    """The SQLite file ``db`` is connected to.

    The raw-``sqlite3`` writers below take a path rather than a
    :class:`Database`; the orchestration passes this one so a run writes to the
    same database it read its polls and baseline from.
    """
    return Path(db.config.database_path)


def _election_name(as_of_date: date) -> str:
    """Return the canonical persisted election name for a Holyrood UNS run."""
    return f"Holyrood UNS {as_of_date.isoformat()}"


# Parties not standing in the 2026 election.
# Their swing is zeroed out in both the constituency and list passes.
EXCLUDED_PARTIES: set[str] = {"Alba Party"}

# The catch-all for every small party and independent. It moves by the same points
# everywhere and, being no single party, has no list to win seats from.
OTHERS_PARTY_NAME = "Others"

_LIST_SEAT_NUMBER_RE = re.compile(r"List\s+(\d+)$", re.IGNORECASE)


# The poll importer's ballot label on a pollster's name, "Ipsos (Holyrood list)".
_BALLOT_LABEL_RE = re.compile(r" \(Holyrood(?: list)?\)$")


def site_pollster_name(name: str) -> str:
    """A pollster's name as the site gives it, without the ballot label."""
    return _BALLOT_LABEL_RE.sub("", name)


# The constituency ballot's polls, then the list ballot's.
type BallotAggregations = tuple[HolyroodPollAggregation, HolyroodPollAggregation]


@dataclass
class SeatRef:
    """Lightweight reference to a seat row fetched from the database."""

    id: int
    region_id: int | None
    seat_name: str


@dataclass
class HolyroodSimulationConfig:
    """Configuration for a Holyrood UNS projection run.

    Attributes:
        as_of_date: Upper bound for poll fieldwork end dates, and the date label for
            the projection (used in output names).
        since_date: Lower bound for poll fieldwork end dates. It never brings back a
            poll from before the last election.
        half_life_days: Exponential decay half-life in days for poll averaging. This
            and ``since_date`` are the values used, whatever ``poll_average`` would give.
        constituency_election_name: Display name of the holyrood_general election
            used as the baseline for constituency vote-shares. Its date is that of
            the last election.
        swing_by_region_party: Nested dict of region_id → party_id → swing in
            percentage points (0–100 scale) for constituency seats.  An empty
            dict gives zero swing.
        list_swing_by_region_party: Nested dict of region_id → party_id → swing
            for regional list seats.  Falls back to swing_by_region_party if
            empty, so passing only swing_by_region_party preserves the old
            single-swing behaviour.
        dry_run: When True, compute the projection but skip any DB writes.
        uncertainty: The settings, whose ``proportional_fall_*`` fields drive the
            constituency swing.  With ``simulate`` they also set the size of the
            errors, the number of simulations, the interval and the majority.  None
            reads Holyrood's settings file.
        poll_average: Settings of the poll average, which hold the limit on one
            pollster's weight. Holyrood's settings file by default.
        is_half_life_explicit: Whether the half-life was asked for, rather than taken
            from ``poll_average``.
        is_window_explicit: The same for the polling window. Neither of these two
            changes the projection.
        simulate: Also simulate elections around the projection and return their
            ranges, which a run that is not a dry run stores.
        keep_raw: Write a run's simulations to the raw file as well. Only runs that
            store ranges do, and only the latest-dated one.
        excluded_parties: Names of the parties whose polls are ignored because they
            are not standing. None takes :data:`EXCLUDED_PARTIES`, which is right only
            for a forecast made now.
    """

    as_of_date: date
    since_date: date
    half_life_days: float
    constituency_election_name: str = BASELINE_ELECTION_NAME
    swing_by_region_party: dict[int, dict[int, float]] = field(default_factory=dict)
    list_swing_by_region_party: dict[int, dict[int, float]] = field(
        default_factory=dict
    )
    dry_run: bool = True
    uncertainty: UncertaintyConfig | None = None
    poll_average: PollAverageConfig = field(
        default_factory=load_holyrood_poll_average_config
    )
    is_half_life_explicit: bool = True
    is_window_explicit: bool = True
    simulate: bool = False
    keep_raw: bool = True
    excluded_parties: Collection[str] | None = None

    def __post_init__(self) -> None:
        validate_half_life(self.half_life_days)
        validate_date_window(self.since_date, self.as_of_date)

    @property
    def effective_list_swing(self) -> dict[int, dict[int, float]]:
        """The list ballot's swings: the constituency ones when it has none."""
        return self.list_swing_by_region_party or self.swing_by_region_party

    @property
    def averaging(self) -> PollAveraging:
        """How the run weighs its polls."""
        return PollAveraging(
            self.poll_average,
            self.since_date,
            self.as_of_date,
            self.half_life_days,
            is_half_life_explicit=self.is_half_life_explicit,
            is_window_explicit=self.is_window_explicit,
        )

    def writes_raw(self, manual_poll_shares: Mapping[int, float] | None) -> bool:
        """Whether the run writes a raw file, if it is the latest-dated one.

        Shares given by hand get no simulations.
        """
        return (
            self.simulate
            and self.keep_raw
            and not self.dry_run
            and manual_poll_shares is None
        )

    def dated(
        self, as_of: date, half_life_days: float | None, window_days: int | None
    ) -> HolyroodSimulationConfig:
        """The same run for another date, with that date's half-life and window.

        The two values are the ones asked for; None takes the settings' own.
        """
        averaging = PollAveraging.for_run(
            as_of,
            self.poll_average,
            half_life_days=half_life_days,
            window_days=window_days,
        )
        return replace(
            self,
            as_of_date=averaging.as_of,
            since_date=averaging.since,
            half_life_days=averaging.half_life_days,
            is_half_life_explicit=averaging.is_half_life_explicit,
            is_window_explicit=averaging.is_window_explicit,
        )


@dataclass
class HolyroodRunOutput:
    """Everything a single-date Holyrood run produces, for display + front-end output."""

    const_projected: list[dict[str, Any]]
    list_projected: list[dict[str, Any]]
    seat_summary: dict[str, dict[str, int]]
    excluded_ids: set[int]
    all_seats: list[SeatRef]
    latest_poll_name: str | None
    latest_poll_date: date | None
    mode: str
    election_name: str
    as_of_date: date
    map_id: int
    has_manual_shares: bool
    swings: SwingsBlock
    ranges: HolyroodRanges | None = None


# ── Poll share helpers ────────────────────────────────────────────────────────

# Flexible name aliases for --poll-shares CLI input
_PARTY_NAME_ALIASES: dict[str, str] = {
    "snp": "Scottish National Party",
    "scottish national party": "Scottish National Party",
    "lab": "Labour",
    "labour": "Labour",
    "con": "Conservative",
    "conservative": "Conservative",
    "conservatives": "Conservative",
    "ld": "Liberal Democrats",
    "lib dem": "Liberal Democrats",
    "lib dems": "Liberal Democrats",
    "liberal democrats": "Liberal Democrats",
    "green": "Scottish Greens",
    "greens": "Scottish Greens",
    "scottish greens": "Scottish Greens",
    "alba": "Alba Party",
    "alba party": "Alba Party",
}


def resolve_poll_shares(
    raw_shares: dict[str, float],
    db: Database,
) -> dict[int, float]:
    """Map a name → percentage dict (from --poll-shares) to party_id → percentage.

    Accepts full canonical party names or common abbreviations (case-insensitive).
    Unknown names are printed as warnings and skipped.

    Args:
        raw_shares: Input dict with party name keys and percentage values.
        db: Active database connection used to look up party IDs.

    Returns:
        Mapping of party_id → percentage (0–100 scale).
    """
    result: dict[int, float] = {}
    for raw_name, pct in raw_shares.items():
        share = validate_manual_share(pct)
        canonical = _PARTY_NAME_ALIASES.get(raw_name.strip().lower(), raw_name.strip())
        party = db.get_party_by_name(canonical)
        if party is None:
            print(
                f"WARNING: party not found in DB: {raw_name!r} (resolved to {canonical!r}) — skipped"
            )
            continue
        result[party.id] = share
    return result


def compute_baseline_national_shares(
    db: Database,
    election_id: int,
) -> dict[int, float]:
    """Compute national vote-share percentages from an election's vote rows.

    Args:
        db: Active database connection.
        election_id: Primary key of the election.

    Returns:
        Mapping of party_id → national share (0–100 scale).
    """
    votes = db.get_votes_for_election(election_id)
    national_totals: dict[int, float] = defaultdict(float)
    grand_total = 0.0
    for vote in votes:
        if vote.vote_total is None or vote.party_id is None:
            continue
        v = float(vote.vote_total)
        national_totals[vote.party_id] += v
        grand_total += v
    if grand_total == 0:
        return {}
    return {
        party_id: (v / grand_total) * 100.0 for party_id, v in national_totals.items()
    }


def compute_holyrood_swings(
    baseline_national_shares: dict[int, float],
    poll_shares: dict[int, float],
    region_ids: set[int],
) -> dict[int, dict[int, float]]:
    """Derive per-region swings from national poll shares vs baseline national shares.

    Since Holyrood polls are national-level only, computes a single national swing
    per party and applies it uniformly to every region. Omitted parties retain
    zero swing; an explicit zero share is evidence of zero support.

    Args:
        baseline_national_shares: party_id → national share % from the baseline election.
        poll_shares: party_id → current poll average share % (0–100 scale).
        region_ids: Set of region IDs present on the map.

    Returns:
        Mapping of region_id → party_id → swing in percentage points.
    """
    all_party_ids = set(baseline_national_shares) | set(poll_shares)
    national_swings: dict[int, float] = {
        party_id: (
            poll_shares[party_id] - baseline_national_shares.get(party_id, 0.0)
            if party_id in poll_shares
            else 0.0
        )
        for party_id in all_party_ids
    }
    return {region_id: dict(national_swings) for region_id in region_ids}


def collect_holyrood_poll_shares(
    db: Database,
    map_id: int,
    ballot_suffix: str,
    as_of_date: date,
    since_date: date,
    half_life_days: float,
    *,
    last_election: date,
    poll_average: PollAverageConfig,
    source: PollSource | None = None,
) -> HolyroodPollAggregation:
    """Collect national observations and admitted polls for one Holyrood ballot.

    A poll belongs to the ballot when its pollster's ``identifier`` ends with
    ``ballot_suffix`` (``"_holyrood"`` for constituency polls,
    ``"_holyrood_list"`` for regional list polls). Each poll is weighted by
    ``exp(-λ × days_since_fieldwork_end)`` where ``λ = ln(2) / half_life_days``,
    multiplied by the pollster's ``weight`` (1.0 when unset). Repeated party rows
    are summed within a poll before weighting. Regional crossbreaks are excluded
    because the averages represent national support.

    A poll counts only if its fieldwork began after ``last_election``, whatever
    ``since_date`` allows: earlier answers are about another parliament.

    One pollster's share of each average's weight is limited by ``poll_average``. The
    limit is worked out for each party on its own, since not every poll has them all.
    The half-life and dates are always the ones given, not those of the settings.

    The result keeps each average's polls, with their limited weights and sample sizes.
    """
    # Build a lookup of pollster_id → identifier for fast filtering
    if source is None:
        with db.session() as s:
            pollster_rows = s.execute(sa_select(Pollster)).scalars().all()
    else:
        pollster_rows = source.pollsters
    pollster_suffix_by_id: dict[int, bool] = {
        p.id: p.identifier.endswith(ballot_suffix) for p in pollster_rows
    }
    pollster_name_by_id: dict[int, str] = {p.id: p.name for p in pollster_rows}
    stem_by_id = {p.id: p.identifier.removesuffix(ballot_suffix) for p in pollster_rows}
    pollster_weight_by_id: dict[int, float] = {
        p.id: effective_pollster_weight(p.weight) for p in pollster_rows
    }

    polls = (
        db.get_polls_for_map(map_id)
        if source is None
        else (poll for poll in source.polls if poll.map_id == map_id)
    )
    validate_half_life(half_life_days)
    validate_date_window(since_date, as_of_date)

    # party_id → each poll that has the party, with its unlimited weight and its share.
    observations: dict[int, list[tuple[Poll, float, float]]] = defaultdict(list)
    contributors: list[PollContributor] = []

    for poll in polls:
        # Only include polls from pollsters whose identifier ends with ballot_suffix
        if not pollster_suffix_by_id.get(poll.pollster_id, False):
            continue
        if poll.fieldwork_end < since_date or poll.fieldwork_end > as_of_date:
            continue
        if poll.fieldwork_start <= last_election:
            continue

        days_since = (as_of_date - poll.fieldwork_end).days
        decay_weight = math.exp(-math.log(2.0) * float(days_since) / half_life_days)
        poll_weight = decay_weight * pollster_weight_by_id.get(poll.pollster_id, 1.0)
        if poll_weight <= 0:
            continue

        rows = (
            db.get_rows_for_poll(poll.id)
            if source is None
            else source.rows.get(poll.id, ())
        )
        if not rows:
            continue

        poll_shares: dict[int, float] = defaultdict(float)
        for row in rows:
            if row.party_id is None or row.percentage is None:
                continue
            if row.region_id is not None:
                continue
            poll_shares[row.party_id] += float(row.percentage)

        if not poll_shares:
            continue
        contributors.append(
            PollContributor(
                poll_id=int(poll.id),
                pollster=pollster_name_by_id[poll.pollster_id],
                fieldwork_start=poll.fieldwork_start,
                fieldwork_end=poll.fieldwork_end,
            )
        )

        for party_id, share in poll_shares.items():
            observations[party_id].append((poll, poll_weight, share))

    weighted_sums: dict[int, float] = {}
    total_weights: dict[int, float] = {}
    samples: dict[int, tuple[HolyroodPollSample, ...]] = {}
    for party_id, observed in observations.items():
        weights = limited_poll_weights(
            [(poll.pollster_id, weight) for poll, weight, _ in observed],
            poll_average,
        )
        weighted_sums[party_id] = sum(
            share * weight
            for (_, _, share), weight in zip(observed, weights, strict=True)
        )
        total_weights[party_id] = sum(weights)
        samples[party_id] = tuple(
            HolyroodPollSample(
                poll_id=int(poll.id),
                survey=(
                    stem_by_id[poll.pollster_id],
                    poll.fieldwork_start,
                    poll.fieldwork_end,
                ),
                pollster=pollster_name_by_id[poll.pollster_id],
                share=share,
                weight=weight,
                uncapped_weight=uncapped,
                sample_size=poll.sample_size,
            )
            for (poll, uncapped, share), weight in zip(observed, weights, strict=True)
        )
    return HolyroodPollAggregation(
        weighted_sums, total_weights, tuple(contributors), samples
    )


def last_election_date(baseline: Election) -> date:
    """The day of the baseline election, after which a poll must have begun.

    Raises:
        HolyroodPollsError: The election has no ``election_date``.
    """
    if baseline.election_date is None:
        raise HolyroodPollsError(
            f"Baseline election {baseline.name!r} has no election_date, so polls from "
            "before it cannot be left out"
        )
    return baseline.election_date


def collect_ballots(
    db: Database,
    baseline: Election,
    cfg: HolyroodSimulationConfig,
    *,
    source: PollSource | None = None,
) -> BallotAggregations:
    """Average the constituency polls and the list polls for one run."""

    def collect(ballot_suffix: str) -> HolyroodPollAggregation:
        return collect_holyrood_poll_shares(
            db,
            baseline.map_id,
            ballot_suffix,
            cfg.as_of_date,
            cfg.since_date,
            cfg.half_life_days,
            last_election=last_election_date(baseline),
            poll_average=cfg.poll_average,
            source=source,
        )

    return collect("_holyrood"), collect("_holyrood_list")


def require_constituency_polls(
    ballots: BallotAggregations | None,
    baseline: Election,
    cfg: HolyroodSimulationConfig,
) -> None:
    """Refuse a run whose constituency swing would rest on no poll.

    Raises:
        HolyroodPollsError: *ballots* has no constituency average.
    """
    if ballots is None or not ballots[0].averages:
        raise HolyroodPollsError(
            "No constituency polls to average: none ended between "
            f"{cfg.since_date.isoformat()} and {cfg.as_of_date.isoformat()} with "
            "fieldwork that began after the last election "
            f"({last_election_date(baseline).isoformat()})"
        )


# ── Pure projection functions ─────────────────────────────────────────────────


def dhondt_allocate_ordered(
    regional_votes: dict[int, float],
    constituency_seats_won: dict[int, int],
    total_list_seats: int,
    *,
    ineligible_party_ids: Collection[int] = (),
) -> list[int]:
    """Allocate list seats using the D'Hondt method, returning winners in order.

    Each round divides a party's total votes by the number of seats it has
    already won (constituency + list so far) plus one.  The party with the
    highest quotient wins the next seat.

    Args:
        regional_votes: Mapping of party_id → vote total for the region.
        constituency_seats_won: Mapping of party_id → number of constituency
            seats already won in this region (reduces each party's quotient).
        total_list_seats: Number of list seats to allocate.
        ineligible_party_ids: Parties that can never win a list seat, however many
            votes they have.

    Returns:
        Ordered list of winning party IDs, one per list seat allocated.
    """
    seats_won: dict[int, int] = dict(constituency_seats_won)
    winners: list[int] = []
    candidates = {
        p: v
        for p, v in regional_votes.items()
        if v > 0 and p not in ineligible_party_ids
    }

    for _ in range(total_list_seats):
        if not candidates:
            break
        best = max(candidates, key=lambda p: candidates[p] / (seats_won.get(p, 0) + 1))
        winners.append(best)
        seats_won[best] = seats_won.get(best, 0) + 1

    return winners


def _percentages(votes: Mapping[int, float]) -> dict[int, float]:
    """Each party's share of *votes* (0–100), which must not sum to zero."""
    total = sum(votes.values())
    return {party_id: (value / total) * 100.0 for party_id, value in votes.items()}


def regional_constituency_shares(
    seat_votes: Mapping[int, Mapping[int, float]],
    region_by_seat_id: Mapping[int, int | None],
) -> dict[int, dict[int, float]]:
    """Return each party's share (0–100) of the constituency votes in each region.

    Seats without a region, and regions without votes, are left out.
    """
    totals: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for seat_id, party_votes in seat_votes.items():
        region_id = region_by_seat_id.get(seat_id)
        if region_id is None:
            continue
        for party_id, votes in party_votes.items():
            totals[region_id][party_id] += votes
    return {
        region_id: _percentages(party_votes)
        for region_id, party_votes in totals.items()
        if sum(party_votes.values()) > 0
    }


def _swing_seat_shares(
    seat_shares: Mapping[int, float],
    swings: Mapping[int, float],
    regional_shares: Mapping[int, float],
    *,
    others_party_ids: Collection[int],
    config: UncertaintyConfig,
) -> dict[int, float]:
    """Return the shares of the parties in *swings* in one seat, before clamping."""
    parties = list(swings)
    seat = np.array([seat_shares.get(party, 0.0) for party in parties])
    region = np.array([regional_shares.get(party, 0.0) for party in parties])
    swing = np.array([swings[party] for party in parties])
    named = np.array([p not in others_party_ids for p in parties], dtype=np.bool_)
    applies = named & (region > 0)
    fraction = proportional_fraction(
        fall_fraction(applies, region, swing),
        config.proportional_fall_start,
        config.proportional_fall_full,
    )
    proportional = proportional_swing_where(applies, seat, region, swing)
    shares: list[float] = share_after_swing(
        seat, swing, proportional, fraction
    ).tolist()
    return dict(zip(parties, shares, strict=True))


def _clamp_and_scale(
    baseline_shares: Mapping[int, float],
    swung_shares: Mapping[int, float],
    total: float,
) -> dict[int, float]:
    """Clamp shares to zero and scale them to *total* votes.

    A party missing from *swung_shares* keeps its baseline share. If nothing is left
    above zero, every party keeps its baseline share.
    """
    shares = {
        party_id: max(0.0, share)
        for party_id, share in {**baseline_shares, **swung_shares}.items()
    }
    if sum(shares.values()) <= 0:
        shares = {party_id: baseline_shares.get(party_id, 0.0) for party_id in shares}
    share_total = sum(shares.values())
    return {
        party_id: (share / share_total) * total for party_id, share in shares.items()
    }


def project_constituency_seats(
    seat_votes: dict[int, dict[int, float]],
    swing_by_region_party: dict[int, dict[int, float]],
    region_by_seat_id: dict[int, int | None],
    *,
    others_party_ids: Collection[int],
    config: UncertaintyConfig,
) -> list[dict[str, Any]]:
    """Apply UNS swing to constituency seats and find the winner per seat.

    Computes each party's baseline vote-share within the seat, applies the
    regional swing (percentage points, 0–100 scale), clamps to zero, renormalises
    to 100%, and elects the party with the highest adjusted share.

    The swing adds the same points in every seat, except that a party losing a
    large part of its share of the region loses more where it was strong
    (``models.support.swing``). "Others" and a party with no votes in the region
    always move flat, so a party new to a region gains the full swing there.

    Args:
        seat_votes: Mapping of seat_id → party_id → raw vote total from the
            baseline election.
        swing_by_region_party: Mapping of region_id → party_id → swing in
            percentage points.  Missing entries default to zero.
        region_by_seat_id: Mapping of seat_id → region_id (None if unassigned).
        others_party_ids: The "Others" aggregate.
        config: The settings that say how large a fall must be to be shared out in
            proportion (the two ``proportional_fall_*`` fields).

    Returns:
        List of dicts with keys ``seat_id``, ``party_id``, ``vote_total``, and
        ``elected`` (bool) — one dict per seat/party combination.
    """
    projected: list[dict[str, Any]] = []
    regional_shares = regional_constituency_shares(seat_votes, region_by_seat_id)

    for seat_id, party_votes in seat_votes.items():
        total = sum(party_votes.values())
        if total == 0:
            continue

        baseline_shares = _percentages(party_votes)
        swung_shares: dict[int, float] = {}
        region_id = region_by_seat_id.get(seat_id)
        if region_id is not None:
            swung_shares = _swing_seat_shares(
                baseline_shares,
                swing_by_region_party.get(region_id, {}),
                regional_shares.get(region_id, {}),
                others_party_ids=others_party_ids,
                config=config,
            )
        votes = _clamp_and_scale(baseline_shares, swung_shares, total)
        winner_id = max(votes, key=lambda p: votes[p])

        for party_id, party_total in votes.items():
            projected.append(
                {
                    "seat_id": seat_id,
                    "party_id": party_id,
                    "vote_total": party_total,
                    "elected": party_id == winner_id,
                }
            )

    return projected


def collect_constituency_wins(
    projected: list[dict[str, Any]],
    region_by_seat_id: dict[int, int | None],
) -> dict[int, dict[int, int]]:
    """Aggregate constituency seat winners by region.

    Args:
        projected: Output of :func:`project_constituency_seats`.
        region_by_seat_id: Mapping of seat_id → region_id.

    Returns:
        Mapping of region_id → party_id → number of constituency seats won.
    """
    wins: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for row in projected:
        if not row["elected"]:
            continue
        region_id = region_by_seat_id.get(row["seat_id"])
        if region_id is not None:
            wins[region_id][row["party_id"]] += 1
    return dict(wins)


def project_list_seats(
    regional_votes: dict[int, dict[int, float]],
    constituency_wins_by_region: dict[int, dict[int, int]],
    list_seats_by_region: dict[int, list[SeatRef]],
    swing_by_region_party: dict[int, dict[int, float]],
    *,
    others_party_ids: Collection[int],
) -> list[dict[str, Any]]:
    """Allocate list seats per region using D'Hondt after applying swing.

    For each region: adjusts baseline list vote-shares by the regional swing,
    renormalises, runs D'Hondt with the region's constituency wins already
    counted, then assigns each winning party to the corresponding list seat ID.
    Each list seat gets one vote row per party (regional totals), with
    ``elected=True`` for the D'Hondt winner.

    The swing is always flat: the region is counted as a whole, so there are no
    stronger and weaker seats to share a fall between.

    Args:
        regional_votes: Mapping of region_id → party_id → regional vote total
            from the baseline list election.
        constituency_wins_by_region: Output of :func:`collect_constituency_wins`.
        list_seats_by_region: Mapping of region_id → list of :class:`SeatRef`
            ordered by list seat number (List 1 first).
        swing_by_region_party: Mapping of region_id → party_id → swing in
            percentage points.  Missing entries default to zero.
        others_party_ids: The "Others" aggregate, which keeps its votes but cannot
            win a list seat.

    Returns:
        List of dicts with keys ``seat_id``, ``party_id``, ``vote_total``, and
        ``elected`` (bool).
    """
    projected: list[dict[str, Any]] = []

    for region_id, party_votes in regional_votes.items():
        list_seats = list_seats_by_region.get(region_id, [])
        if not list_seats:
            continue

        total = sum(party_votes.values())
        if total == 0:
            continue

        baseline_shares = _percentages(party_votes)
        swung_shares = {
            party_id: baseline_shares.get(party_id, 0.0) + swing
            for party_id, swing in swing_by_region_party.get(region_id, {}).items()
        }
        projected_votes = _clamp_and_scale(baseline_shares, swung_shares, total)

        winners = dhondt_allocate_ordered(
            projected_votes,
            constituency_wins_by_region.get(region_id, {}),
            len(list_seats),
            ineligible_party_ids=others_party_ids,
        )

        for seat_ref, winning_party_id in zip(list_seats, winners):
            for party_id, votes in projected_votes.items():
                projected.append(
                    {
                        "seat_id": seat_ref.id,
                        "party_id": party_id,
                        "vote_total": votes,
                        "elected": party_id == winning_party_id,
                    }
                )

    return projected


# ── Data loading ──────────────────────────────────────────────────────────────


def _list_seat_number(seat_name: str) -> int:
    """Extract the list seat number from a name like 'Central Scotland List 3'.

    Returns 999 if no number is found, so unnumbered seats sort last.
    """
    m = _LIST_SEAT_NUMBER_RE.search(seat_name)
    return int(m.group(1)) if m else 999


def load_seat_refs(db: Database, map_id: int) -> list[SeatRef]:
    """Return all seats for ``map_id`` as lightweight :class:`SeatRef` objects."""
    with db.session() as s:
        rows = (
            s.execute(
                sa_select(Seat).where(Seat.map_id == map_id).order_by(Seat.seat_name)
            )
            .scalars()
            .all()
        )
        return [
            SeatRef(id=row.id, region_id=row.region_id, seat_name=row.seat_name)
            for row in rows
        ]


def load_constituency_vote_state(
    db: Database,
    election_id: int,
) -> dict[int, dict[int, float]]:
    """Return per-seat vote totals from a constituency election.

    Returns:
        Mapping of seat_id → party_id → vote total.
    """
    votes = db.get_votes_for_election(election_id)
    result: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for vote in votes:
        if vote.vote_total is None or vote.party_id is None:
            continue
        result[vote.seat_id][vote.party_id] += float(vote.vote_total)
    return dict(result)


def load_list_regional_votes(
    db: Database,
    list_election_id: int,
    list_seats: list[SeatRef],
) -> dict[int, dict[int, float]]:
    """Return regional vote totals from a list election.

    In the Holyrood data model all 7 list seats within a region carry identical
    vote rows (the full regional party totals).  This function reads votes only
    from the lowest-id seat per region to avoid double-counting.

    Args:
        db: Active database connection.
        list_election_id: Primary key of the holyrood_list election.
        list_seats: All list seat references for the map.

    Returns:
        Mapping of region_id → party_id → vote total.
    """
    # One seat ID per region (the lowest id → "List 1" equivalent)
    first_seat_id_by_region: dict[int, int] = {}
    for seat in sorted(list_seats, key=lambda s: s.id):
        if seat.region_id is not None and seat.region_id not in first_seat_id_by_region:
            first_seat_id_by_region[seat.region_id] = seat.id

    target_seat_ids = set(first_seat_id_by_region.values())
    votes = db.get_votes_for_election(list_election_id)

    seat_votes: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for vote in votes:
        if vote.seat_id not in target_seat_ids:
            continue
        if vote.vote_total is None or vote.party_id is None:
            continue
        seat_votes[vote.seat_id][vote.party_id] += float(vote.vote_total)

    seat_id_to_region = {v: k for k, v in first_seat_id_by_region.items()}
    return {
        seat_id_to_region[seat_id]: dict(party_votes)
        for seat_id, party_votes in seat_votes.items()
    }


def find_list_election(db: Database, constituency_election_id: int) -> Election:
    """Return the holyrood_list election linked to the given constituency election.

    Raises:
        ValueError: If no linked holyrood_list election is found.
    """
    with db.session() as s:
        result = s.execute(
            sa_select(Election).where(
                Election.parent_election_id == constituency_election_id,
                Election.type == ElectionType.holyrood_list,
            )
        ).scalar_one_or_none()
    if result is None:
        raise ValueError(
            f"No holyrood_list election linked to election id={constituency_election_id}"
        )
    return result


def group_list_seats_by_region(list_seats: list[SeatRef]) -> dict[int, list[SeatRef]]:
    """Group list seats by region, ordered by list seat number (List 1 first)."""
    by_region: dict[int, list[SeatRef]] = defaultdict(list)
    for seat in list_seats:
        if seat.region_id is not None:
            by_region[seat.region_id].append(seat)
    for seats in by_region.values():
        seats.sort(key=lambda s: _list_seat_number(s.seat_name))
    return dict(by_region)


# ── Orchestration ─────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class HolyroodBaseline:
    """The baseline election's votes and seats, as both passes need them.

    Attributes:
        constituency_votes: Votes by constituency id, then party id.
        list_votes: Regional list votes by region id, then party id.
        list_seats_by_region: Each region's list seats, List 1 first.
        seats: Every seat, constituency and list.
        party_names: Every party's name by id.
        others_party_ids: The "Others" aggregate.
        list_winners: The party holding each list seat, by seat id.
    """

    constituency_votes: dict[int, dict[int, float]]
    list_votes: dict[int, dict[int, float]]
    list_seats_by_region: dict[int, list[SeatRef]]
    seats: list[SeatRef]
    party_names: dict[int, str]
    others_party_ids: set[int]
    list_winners: dict[int, int]

    @property
    def region_by_seat_id(self) -> dict[int, int | None]:
        """Region id of every seat."""
        return {seat.id: seat.region_id for seat in self.seats}


def load_baseline(db: Database, constituency_election_name: str) -> HolyroodBaseline:
    """Load the named constituency election and its list election.

    Raises:
        ValueError: Either election is missing or has no votes.
    """
    const_election = db.get_election_by_name(constituency_election_name)
    if const_election is None:
        raise ValueError(
            f"Constituency election not found: {constituency_election_name!r}"
        )
    list_election = find_list_election(db, const_election.id)
    all_seats = load_seat_refs(db, const_election.map_id)
    list_seats = [s for s in all_seats if is_list_seat(s.seat_name)]
    const_seat_votes = load_constituency_vote_state(db, const_election.id)
    if not const_seat_votes:
        raise ValueError(
            f"No constituency votes found for election id={const_election.id}"
        )
    regional_votes = load_list_regional_votes(db, list_election.id, list_seats)
    if not regional_votes:
        raise ValueError(f"No list votes found for election id={list_election.id}")
    party_names = {p.id: p.name for p in db.get_all_parties()}
    return HolyroodBaseline(
        constituency_votes=const_seat_votes,
        list_votes=regional_votes,
        list_seats_by_region=group_list_seats_by_region(list_seats),
        seats=all_seats,
        party_names=party_names,
        others_party_ids={
            party_id
            for party_id, name in party_names.items()
            if name == OTHERS_PARTY_NAME
        },
        list_winners={
            vote.seat_id: vote.party_id
            for vote in db.get_votes_for_election(list_election.id)
            if vote.elected and vote.party_id is not None
        },
    )


def run_holyrood_projection(
    db: Database,
    cfg: HolyroodSimulationConfig,
    *,
    baseline: HolyroodBaseline | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, int]]]:
    """Run a full two-pass Holyrood UNS projection.

    Loads baseline data from the database unless given it, applies ``cfg.swing_by_region_party``,
    runs FPTP constituency projection followed by D'Hondt list projection, and
    returns the results together with a human-readable seat summary.

    Args:
        db: Active database connection (PostgreSQL or local Docker).
        cfg: Simulation configuration.
        baseline: The election *cfg* names, already loaded. None loads it.

    Returns:
        3-tuple of:
        - **const_projected**: list of constituency vote rows (seat_id, party_id,
          vote_total, elected).
        - **list_projected**: list of list seat vote rows in the same format.
        - **seat_summary**: nested dict of party_name → {constituency, list, total}
          seat counts for display.

    Raises:
        ValueError: If the constituency election or its linked list election is
            not found, or if there is no vote data for either.
        UncertaintyConfigError: ``cfg.uncertainty`` is None and Holyrood's settings
            file is missing or unusable.
    """
    config = cfg.uncertainty or load_holyrood_uncertainty_config()
    if baseline is None:
        baseline = load_baseline(db, cfg.constituency_election_name)
    region_by_seat_id = baseline.region_by_seat_id
    party_name_by_id = baseline.party_names

    # Pass 1: constituency FPTP
    const_projected = project_constituency_seats(
        baseline.constituency_votes,
        cfg.swing_by_region_party,
        region_by_seat_id,
        others_party_ids=baseline.others_party_ids,
        config=config,
    )

    # Pass 2: list D'Hondt
    const_wins_by_region = collect_constituency_wins(const_projected, region_by_seat_id)
    list_projected = project_list_seats(
        baseline.list_votes,
        const_wins_by_region,
        baseline.list_seats_by_region,
        cfg.effective_list_swing,
        others_party_ids=baseline.others_party_ids,
    )

    # Build seat summary
    const_wins: dict[int, int] = defaultdict(int)
    list_wins: dict[int, int] = defaultdict(int)
    for row in const_projected:
        if row["elected"]:
            const_wins[row["party_id"]] += 1
    for row in list_projected:
        if row["elected"]:
            list_wins[row["party_id"]] += 1

    all_party_ids = set(const_wins) | set(list_wins)
    seat_summary = {
        party_name_by_id.get(p, f"party_{p}"): {
            "constituency": const_wins.get(p, 0),
            "list": list_wins.get(p, 0),
            "total": const_wins.get(p, 0) + list_wins.get(p, 0),
        }
        for p in sorted(all_party_ids)
    }

    return const_projected, list_projected, seat_summary


def simulation_inputs(
    baseline: HolyroodBaseline,
    cfg: HolyroodSimulationConfig,
    ballots: BallotAggregations,
    *,
    excluded_party_ids: Collection[int],
    config: UncertaintyConfig,
    settings: PollSamplingConfig,
) -> TwoBallotInputs:
    """Turn a run's baseline, swings and poll averages into simulation inputs.

    With no list polls the list ballot takes the constituency swing, and the
    constituency ballot's polling errors in points with it.

    Args:
        baseline: The baseline election.
        cfg: The run, holding the swings its projection used.
        ballots: The poll averages behind those swings.
        excluded_party_ids: Parties whose polls are ignored.
        config: The error settings.
        settings: The sampling settings.
    """
    const_polls, list_polls = ballots
    has_list_polls = bool(cfg.list_swing_by_region_party)
    if not has_list_polls:
        list_polls = const_polls
    list_swing = cfg.effective_list_swing
    # The list order of the central forecast, which decides an exact tie.
    parties = tuple(
        dict.fromkeys(
            chain(
                *baseline.list_votes.values(),
                *baseline.constituency_votes.values(),
                *cfg.swing_by_region_party.values(),
                *list_swing.values(),
            )
        )
    )
    # One row per region, in the engine's region order.
    list_votes = dict(sorted(baseline.list_votes.items()))

    def ballot(
        polls: HolyroodPollAggregation,
        votes: Mapping[int, Mapping[int, float]],
        region_by_seat_id: Mapping[int, int | None],
        swings: Mapping[int, Mapping[int, float]],
        flat_party_ids: Collection[int],
    ) -> BallotInputs:
        return build_ballot_inputs(
            config=config,
            votes=votes,
            region_by_seat_id=region_by_seat_id,
            party_universe=parties,
            region_swings=swings,
            region_baseline_shares=regional_constituency_shares(
                votes, region_by_seat_id
            ),
            average_shares={
                party_id: share
                for party_id, share in polls.averages.items()
                if party_id not in excluded_party_ids
            },
            sampling_variances={
                party_id: sampling.variance
                for party_id, sampling in sampling_variances(
                    polls, settings, config
                ).items()
            },
            flat_party_ids=flat_party_ids,
        )

    return TwoBallotInputs(
        constituency=ballot(
            const_polls,
            baseline.constituency_votes,
            baseline.region_by_seat_id,
            cfg.swing_by_region_party,
            baseline.others_party_ids,
        ),
        list_ballot=ballot(
            list_polls,
            list_votes,
            {region_id: region_id for region_id in list_votes},
            list_swing,
            parties,
        ),
        list_seats=np.array(
            [len(baseline.list_seats_by_region[region_id]) for region_id in list_votes],
            dtype=np.intp,
        ),
        can_win_list_seats=np.array(
            [party_id not in baseline.others_party_ids for party_id in parties],
            dtype=np.bool_,
        ),
        sampling_correlation=(
            sampling_correlations(const_polls, list_polls, parties, settings, config)
            if has_list_polls
            else np.ones(len(parties))
        ),
    )


def central_list_counts(
    const_projected: list[dict[str, Any]],
    list_projected: list[dict[str, Any]],
    baseline: HolyroodBaseline,
) -> dict[int, ListCount]:
    """What each region's list seats were shared out from, by region id.

    The rows must be :func:`run_holyrood_projection`'s own, whose list seats are in the
    order won, before their votes are rounded or :func:`keep_held_list_seats` renumbers
    the seats.
    """
    constituency_seats = collect_constituency_wins(
        const_projected, baseline.region_by_seat_id
    )
    rows_by_seat: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in list_projected:
        rows_by_seat[row["seat_id"]].append(row)
    return {
        region_id: ListCount(
            # Every list seat of a region repeats the region's votes.
            votes={r["party_id"]: r["vote_total"] for r in rows_by_seat[seats[0].id]},
            constituency_seats=dict(constituency_seats.get(region_id, {})),
            winners=tuple(
                row["party_id"]
                for seat in seats
                for row in rows_by_seat[seat.id]
                if row["elected"]
            ),
        )
        for region_id, seats in baseline.list_seats_by_region.items()
    }


def keep_held_list_seats(
    list_projected: list[dict[str, Any]], baseline: HolyroodBaseline
) -> list[dict[str, Any]]:
    """Renumber each region's list winners so parties keep the seats they hold.

    Each party first keeps the numbered seats it holds in the baseline result, List 1
    first; the other winners fill the remaining seats in the order they won. A party's
    seats in a region do not change. The prediction page numbers its seats the same way
    (``assignListWinners`` in electionmapslogic/features/predict.js).

    Args:
        list_projected: :func:`project_list_seats`' rows, in the order won.
        baseline: The baseline election.

    Returns:
        The same rows in the same order, with ``elected`` moved.
    """
    winner_by_seat = {
        row["seat_id"]: row["party_id"] for row in list_projected if row["elected"]
    }
    for seats in baseline.list_seats_by_region.values():
        seat_ids = [seat.id for seat in seats if seat.id in winner_by_seat]
        unplaced = [winner_by_seat[seat_id] for seat_id in seat_ids]
        open_seat_ids: list[int] = []
        for seat_id in seat_ids:
            holder = baseline.list_winners.get(seat_id)
            if holder in unplaced:
                unplaced.remove(holder)
                winner_by_seat[seat_id] = holder
            else:
                open_seat_ids.append(seat_id)
        winner_by_seat.update(zip(open_seat_ids, unplaced, strict=True))
    return [
        {**row, "elected": row["party_id"] == winner_by_seat.get(row["seat_id"])}
        for row in list_projected
    ]


def simulate_ranges(
    db: Database,
    cfg: HolyroodSimulationConfig,
    ballots: BallotAggregations,
    baseline: HolyroodBaseline,
    *,
    map_id: int,
    last_election: LastElection,
    list_counts: Mapping[int, ListCount],
    excluded_party_ids: Collection[int],
    keep_raw: bool,
) -> HolyroodRanges:
    """Simulate elections around the projection made with *cfg*'s swings.

    The seed is the run date, so a date and its data always give the same ranges.

    Args:
        db: Active database connection.
        cfg: The run, holding the swings its projection used.
        ballots: The poll averages behind those swings.
        baseline: The baseline election's votes and seats.
        map_id: The election's map.
        last_election: The baseline election's name, date and national shares.
        list_counts: The projection's list counts (:func:`central_list_counts`).
        excluded_party_ids: Parties whose polls are ignored.
        keep_raw: Also keep every simulation.
    """
    config = cfg.uncertainty or load_holyrood_uncertainty_config()
    settings = load_poll_sampling_config()
    inputs = simulation_inputs(
        baseline,
        cfg,
        ballots,
        excluded_party_ids=excluded_party_ids,
        config=config,
        settings=settings,
    )
    return HolyroodRanges(
        as_of_date=cfg.as_of_date,
        inputs=inputs,
        run=run_two_ballot_simulations(
            inputs, config, cfg.as_of_date.toordinal(), keep_raw=keep_raw
        ),
        config=config,
        settings=settings,
        constituency_polls=ballots[0],
        list_polls=ballots[1] if cfg.list_swing_by_region_party else None,
        last_election=last_election,
        list_counts=list_counts,
        excluded_party_ids=excluded_party_ids,
        others_party_ids=baseline.others_party_ids,
        party_names=baseline.party_names,
        region_names={r.id: r.name for r in db.get_regions_for_map(map_id)},
        seat_names={seat.id: seat.seat_name for seat in baseline.seats},
    )


def holyrood_raw_path(db: Database, *, protected: Iterable[Path] | None = None) -> Path:
    """The file for the latest run's simulations, checked to be safe to replace.

    The settings themselves refuse Westminster's file (:class:`DatabaseConfig`).

    Args:
        db: The run's database.
        protected: Files besides the trends that the run also writes.

    Raises:
        ValueError: It is the database or another output, or cannot be written.
    """
    path = Path(DatabaseConfig.from_env().holyrood_simulations_path)
    validate_output_target(path, database=database_file(db))
    if path.resolve() in {
        other.resolve() for other in (HOLYROOD_TREND_CACHE_JSON, *(protected or ()))
    }:
        raise ValueError("HOLYROOD_SIMULATIONS_PATH must not overwrite another output")
    return path


def save_raw_simulations(
    sqlite_path: Path,
    path: Path,
    ranges: HolyroodRanges,
    meta: DrawsMeta,
    election_name: str,
    scope: OutputScope,
) -> None:
    """Write a stored run's simulations, or say why the raw file was left alone.

    One file serves every map, like the prediction files, so it belongs to the
    latest-dated run on any of them.

    Raises:
        OutputPublicationError: The file could not be written; it is unchanged.
    """
    keeper = latest_saved_run(sqlite_path, scope, any_map=True)
    if keeper is None or keeper[0] != meta.election_id:
        latest_date = keeper[1].isoformat() if keeper is not None else "none"
        print(
            f"Raw simulations not written: {election_name} is not the latest dated "
            f"run (latest: {latest_date}); the raw file is left unchanged."
        )
        return
    assert ranges.run.draws is not None  # Kept whenever there is a path.
    try:
        save_two_ballot_draws(
            path,
            ranges.run.draws,
            meta,
            config_hash=settings_hash(ranges.config, ranges.settings),
        )
    except OSError as exc:
        raise OutputPublicationError(
            f"Election {meta.election_id} ({election_name}) and its ranges were "
            f"committed, but raw simulations could not be published to {path}. The "
            "previous raw file is unchanged, and the prediction files were not updated "
            "either. Fix the destination and rerun this date."
        ) from exc


def run_holyrood_simulation(
    db: Database,
    cfg: HolyroodSimulationConfig,
    manual_poll_shares: dict[int, float] | None = None,
    *,
    poll_aggregations: BallotAggregations | None = None,
) -> HolyroodRunOutput:
    """Run a full single-date Holyrood UNS pipeline: swings → projection → persist.

    This is the reusable per-date orchestrator shared by the single-date CLI path
    (with optional gap-fill backfill) and the retrospective backfill loop.

    Swings come from one of three sources:

    - ``manual_poll_shares`` (constituency-only override, single-run use): the
      swing is derived directly from the provided party_id → share dict; there is
      no separate list swing and no latest-poll metadata.
    - ``poll_aggregations``: averages already made for the two ballots, turned into
      swings as the database's are.
    - the database (neither is given): time-decayed poll averages are
      fetched separately for constituency (``"_holyrood"``) and list
      (``"_holyrood_list"``) ballots and turned into swings vs their respective
      national shares in the baseline election (2026 by default). With no list
      polls the list takes the constituency swing.

    Excluded-party swings are zeroed in both passes. In non-dry-run mode the
    projection is persisted to SQLite (idempotently, replacing any prior run for
    the same date) and merged into the trend cache JSON. A run with ranges also writes
    every simulation to the raw file, unless ``cfg.keep_raw`` is off or a later run is
    stored.

    With ``cfg.simulate`` the output's ``ranges`` hold elections simulated around the
    projection, and their summary is persisted with it. Shares given by hand have no
    sample size, so they get none.

    Args:
        db: Active database connection.
        cfg: Simulation configuration for a single ``as_of_date``.
        manual_poll_shares: Optional party_id → share % override that bypasses the
            DB poll fetch. Only used for single, non-backfilled runs.
        poll_aggregations: Optional constituency and list averages to use in place of
            the database's polls. Ignored when ``manual_poll_shares`` is given.

    Returns:
        A :class:`HolyroodRunOutput` bundling the projection, seat summary,
        excluded party IDs, seat references, latest-poll metadata and any ranges.
        Projection rows contain the same rounded counts written to SQLite;
        allocation uses raw precision before these recorded rows are derived.

    Raises:
        ValueError: If the constituency election or its list election is missing or
            has no votes.
        HolyroodPollsError: The baseline election has no date, or there are no
            constituency polls to average.
        OutputPublicationError: The raw simulations could not be written. The run
            is stored.
    """
    if manual_poll_shares is not None:
        for share in manual_poll_shares.values():
            validate_manual_share(share)
    const_election = _baseline_election(db, cfg.constituency_election_name)

    baseline = load_baseline(db, cfg.constituency_election_name)
    all_seats = baseline.seats
    region_ids = {s.region_id for s in all_seats if s.region_id is not None}
    baseline_shares = compute_baseline_national_shares(db, const_election.id)
    list_baseline_shares = compute_baseline_national_shares(
        db, find_list_election(db, const_election.id).id
    )
    raw_path = holyrood_raw_path(db) if cfg.writes_raw(manual_poll_shares) else None

    swing_by_region_party: dict[int, dict[int, float]] = {}
    list_swing_by_region_party: dict[int, dict[int, float]] = {}
    latest_poll_name: str | None = None
    latest_poll_date: date | None = None

    if manual_poll_shares is not None:
        swing_by_region_party = compute_holyrood_swings(
            baseline_national_shares=baseline_shares,
            poll_shares=manual_poll_shares,
            region_ids=region_ids,
        )
        mode = "manual poll shares"
    else:
        if poll_aggregations is None:
            poll_aggregations = collect_ballots(db, const_election, cfg)
        require_constituency_polls(poll_aggregations, const_election, cfg)
        const_result, list_result = poll_aggregations
        const_polls = const_result.averages
        list_polls = list_result.averages
        latest = max(
            (*const_result.contributors, *list_result.contributors),
            key=lambda poll: poll.latest_key,
            default=None,
        )
        if latest is not None:
            latest_poll_name = latest.pollster
            latest_poll_date = latest.fieldwork_end
        swing_by_region_party = compute_holyrood_swings(
            baseline_national_shares=baseline_shares,
            poll_shares=const_polls,
            region_ids=region_ids,
        )
        if list_polls:
            list_swing_by_region_party = compute_holyrood_swings(
                baseline_national_shares=list_baseline_shares,
                poll_shares=list_polls,
                region_ids=region_ids,
            )
        mode = (
            f"db poll averages (constituency=yes, list={'yes' if list_polls else 'no'})"
        )
        print(
            f"Polls ending {cfg.since_date.isoformat()} to "
            f"{cfg.as_of_date.isoformat()}, begun after "
            f"{last_election_date(const_election).isoformat()}; "
            f"half-life {round(cfg.half_life_days, 2)} days"
        )

    # Zero out swings for excluded parties in both passes, and collect their IDs
    # so they can be stripped from the output payload too.
    excluded_ids: set[int] = set()
    excluded_parties = (
        EXCLUDED_PARTIES if cfg.excluded_parties is None else cfg.excluded_parties
    )
    if excluded_parties:
        excluded_ids = {
            p.id for p in db.get_all_parties() if p.name in excluded_parties
        }
        for swing_dict in [swing_by_region_party, list_swing_by_region_party]:
            for region_swings in swing_dict.values():
                for party_id in excluded_ids:
                    region_swings.pop(party_id, None)

    cfg.swing_by_region_party = swing_by_region_party
    cfg.list_swing_by_region_party = list_swing_by_region_party

    print(
        f"Running Holyrood UNS projection — baseline: {cfg.constituency_election_name!r} ({mode})"
    )
    const_proj, list_proj, seat_summary = run_holyrood_projection(
        db, cfg, baseline=baseline
    )
    list_counts = central_list_counts(const_proj, list_proj, baseline)
    const_proj = recorded_vote_rows(const_proj)
    list_proj = recorded_vote_rows(keep_held_list_seats(list_proj, baseline))
    election_name = _election_name(cfg.as_of_date)
    ranges: HolyroodRanges | None = None
    if cfg.simulate:
        if manual_poll_shares is not None:
            print("No ranges: shares given by hand have no sample size")
        elif poll_aggregations is not None:
            ranges = simulate_ranges(
                db,
                cfg,
                poll_aggregations,
                baseline,
                map_id=const_election.map_id,
                last_election=LastElection(
                    name=const_election.name,
                    polling_day=last_election_date(const_election),
                    constituency_shares=baseline_shares,
                    list_shares=list_baseline_shares,
                ),
                list_counts=list_counts,
                excluded_party_ids=excluded_ids,
                keep_raw=raw_path is not None,
            )

    if not cfg.dry_run:
        party_name_by_id = {p.id: p.name for p in db.get_all_parties()}
        sqlite_path = database_file(db)
        validate_trend_scope(
            sqlite_path,
            holyrood_uns_scope(const_election.map_id),
        )
        _persisted_name, election_id = persist_projection(
            const_election.map_id,
            cfg.as_of_date,
            election_name,
            const_proj + list_proj,
            party_name_by_id,
            sqlite_path,
            uncertainty=None
            if ranges is None
            else uncertainty_payload(ranges, cfg.averaging),
        )
        update_trend_cache_json(
            election_id,
            election_name,
            cfg.as_of_date,
            const_proj,
            list_proj,
            sqlite_path=database_file(db),
            map_id=const_election.map_id,
        )
        print(
            f"Persisted holyrood_uns election {election_name!r} "
            f"with {len(const_proj) + len(list_proj)} vote rows"
        )
        if raw_path is not None and ranges is not None:
            save_raw_simulations(
                sqlite_path,
                raw_path,
                ranges,
                DrawsMeta(election_id, cfg.as_of_date),
                election_name,
                holyrood_uns_scope(const_election.map_id),
            )

    return HolyroodRunOutput(
        const_projected=const_proj,
        list_projected=list_proj,
        seat_summary=seat_summary,
        excluded_ids=excluded_ids,
        all_seats=all_seats,
        latest_poll_name=latest_poll_name,
        latest_poll_date=latest_poll_date,
        mode=mode,
        election_name=election_name,
        as_of_date=cfg.as_of_date,
        map_id=const_election.map_id,
        has_manual_shares=manual_poll_shares is not None,
        swings=swings_block(
            {
                CONSTITUENCY_BALLOT: cfg.swing_by_region_party,
                LIST_BALLOT: cfg.effective_list_swing,
            }
        ),
        ranges=ranges,
    )


# ── Backfill helpers ──────────────────────────────────────────────────────────


def _baseline_election(db: Database, election_name: str) -> Election:
    election = db.get_election_by_name(election_name)
    if election is None:
        raise ValueError(f"Baseline election not found: {election_name!r}")
    return election


def _output_map_id(db: Database, election_name: str) -> int:
    return _baseline_election(db, election_name).map_id


def dates_to_run_for_cfg(
    cfg: HolyroodSimulationConfig,
    sqlite_path: Path | None = None,
    *,
    map_id: int,
) -> list[date]:
    """Determine which simulation dates must be run for the given configuration.

    In dry-run mode only ``cfg.as_of_date`` is returned.

    Otherwise the function compares the existing trend cache dates against
    ``cfg.as_of_date`` and returns any calendar-day gaps between the most-recent
    cached date and ``cfg.as_of_date``. If there are no gaps the list contains
    only ``cfg.as_of_date``.

    Args:
        cfg: The simulation configuration, used for ``as_of_date`` and ``dry_run``.
        sqlite_path: Path to the SQLite archive file, passed to
            :func:`existing_trend_dates`. ``None`` resolves the configured
            database when called.

    Returns:
        An ordered list of dates to simulate, oldest first.
    """
    if cfg.dry_run:
        return [cfg.as_of_date]

    existing = existing_trend_dates(sqlite_path=sqlite_path, map_id=map_id)
    previous_dates = [value for value in existing if value < cfg.as_of_date]
    if not previous_dates:
        return [cfg.as_of_date]

    previous = max(previous_dates)
    missing: list[date] = []
    current = previous + timedelta(days=1)
    while current <= cfg.as_of_date:
        if current not in existing:
            missing.append(current)
        current += timedelta(days=1)

    if missing:
        return missing
    return [cfg.as_of_date]


def reset_existing_model_outputs(
    start_date: date,
    end_date: date,
    sqlite_path: Path | None = None,
    trend_cache_json: Path | None = None,
    *,
    map_id: int,
) -> tuple[int, int, int]:
    """Delete holyrood_uns elections in [start_date, end_date] and reconstruct its trend cache.

    Only the specified map, model type and supported dated names are selected.
    The cache is reconstructed from remaining scoped database rows and published atomically.

    Args:
        start_date: Inclusive lower bound of the date range to clear.
        end_date: Inclusive upper bound of the date range to clear.
        map_id: The resolved map whose model outputs belong to this operation.
        sqlite_path: Path to the SQLite archive file. ``None`` resolves the
            configured database when called.
        trend_cache_json: Path to the trend cache JSON. ``None`` reads the
            module's ``HOLYROOD_TREND_CACHE_JSON`` when called.

    Returns:
        A 3-tuple ``(deleted_elections, deleted_votes, stripped_json_entries)``; the compatibility third field is always zero.
    """
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    trend_cache_json = (
        trend_cache_json if trend_cache_json is not None else HOLYROOD_TREND_CACHE_JSON
    )
    if not sqlite_path.exists():
        return 0, 0, 0
    validate_trend_scope(sqlite_path, holyrood_uns_scope(map_id))
    deleted_elections, deleted_votes = delete_outputs(
        sqlite_path,
        holyrood_uns_scope(map_id),
        start_date,
        end_date,
    )

    stripped_json_entries = 0
    publish_trends(
        sqlite_path,
        holyrood_uns_scope(map_id),
        trend_cache_json,
    )

    return deleted_elections, deleted_votes, stripped_json_entries


def run_retrospective(
    db: Database, args: argparse.Namespace, output_paths: OutputPaths | None = None
) -> None:
    """Run daily Holyrood UNS simulations across a date range for retrospective backfill.

    A run that gets through its dates prints the ranges of the last date that worked and
    writes the prediction files for it (:func:`publish_prediction`).

    Args:
        db: Open Database instance.
        args: Parsed CLI arguments containing start_date, end_date, lookback_days,
            half_life_days, reset_existing, continue_on_error, progress_every,
            dry_run, election_name, simulations, no_uncertainty, and no_raw_sims.
        output_paths: Where to write the prediction files. None writes none.

    Raises:
        ValueError: If ``end_date`` is before ``start_date``, ``lookback_days``
            is negative, or ``half_life_days`` or ``simulations`` is not positive.
        UncertaintyConfigError: Holyrood's uncertainty settings are missing or
            unusable; no date is run.
        PollAverageConfigError: The same for its poll average settings.
        HolyroodPollsError: The baseline election has no date; no date is run.
        Exception: Re-raises any exception thrown by ``run_holyrood_simulation``
            for a given date when ``args.continue_on_error`` is ``False``.
    """
    start_date = date.fromisoformat(args.start_date)
    end_date = date.fromisoformat(args.end_date)

    validate_date_range(start_date, end_date)
    if args.lookback_days is not None:
        validate_day_count(args.lookback_days, "--lookback-days")
    poll_average = load_holyrood_poll_average_config()
    if not args.no_uncertainty:
        load_poll_sampling_config()  # Fails here, not once for every date.
    first = HolyroodSimulationConfig(
        constituency_election_name=args.election_name,
        as_of_date=start_date,
        since_date=start_date,
        half_life_days=poll_average.half_life_days,
        dry_run=args.dry_run,
        uncertainty=_uncertainty_from_args(args),
        poll_average=poll_average,
        simulate=not args.no_uncertainty,
        keep_raw=not args.no_raw_sims,
    ).dated(start_date, args.half_life_days, args.lookback_days)

    baseline = _baseline_election(db, args.election_name)
    last_election_date(baseline)
    list_baseline = find_list_election(db, baseline.id)
    if list_baseline.map_id != baseline.map_id:
        raise ValueError("Constituency and list baseline maps do not match")
    if not load_constituency_vote_state(db, baseline.id):
        raise ValueError(f"No constituency votes found for election id={baseline.id}")
    list_seats = [
        seat
        for seat in load_seat_refs(db, baseline.map_id)
        if is_list_seat(seat.seat_name)
    ]
    if not load_list_regional_votes(db, list_baseline.id, list_seats):
        raise ValueError(f"No list votes found for election id={list_baseline.id}")

    with trend_batch(
        database_file(db),
        holyrood_uns_scope(_output_map_id(db, args.election_name)),
        HOLYROOD_TREND_CACHE_JSON,
        enabled=not args.dry_run,
    ):
        if args.reset_existing:
            print(
                "RESET skipped for dry-run mode"
                if args.dry_run
                else "RESET recomputing dates; previous results retained until replacement succeeds"
            )

        current = start_date
        success_count = 0
        failed_count = 0
        failures: list[tuple[str, str]] = []
        last_success: HolyroodRunOutput | None = None

        while current <= end_date:
            try:
                cfg = replace(
                    first.dated(current, args.half_life_days, args.lookback_days),
                    keep_raw=first.keep_raw and current == end_date,
                )
                output = run_holyrood_simulation(db, cfg)
                success_count += 1
                last_success = output

                if args.progress_every > 0 and success_count % args.progress_every == 0:
                    print(
                        f"PROGRESS success={success_count} failed={failed_count} "
                        f"as_of={current.isoformat()} election={output.election_name} "
                        f"rows={len(output.const_projected) + len(output.list_projected)}"
                    )
            except Exception as exc:
                failed_count += 1
                failures.append((current.isoformat(), str(exc)))
                print(f"ERROR as_of={current.isoformat()} err={exc}")
                if not args.continue_on_error:
                    raise

            current += timedelta(days=1)

        print("SUMMARY")
        print(f"START={start_date.isoformat()} END={end_date.isoformat()}")
        lookback = "auto" if args.lookback_days is None else args.lookback_days
        half_life = "auto" if args.half_life_days is None else args.half_life_days
        print(f"LOOKBACK_DAYS={lookback} HALF_LIFE_DAYS={half_life}")
        print(f"DRY_RUN={args.dry_run}")
        print(f"SUCCESS={success_count} FAILED={failed_count}")

        if failures:
            print("FAILURES")
            for when, message in failures:
                print(f"{when}\t{message}")

        if last_success is not None:
            _print_ranges(last_success)
            if output_paths is not None:
                publish_prediction(db, last_success, output_paths)

        if failures:
            raise HistoryRecomputationError(failures)


# ── SQLite persistence ────────────────────────────────────────────────────────


def persist_projection(
    map_id: int,
    as_of_date: date,
    election_name: str,
    projected_votes: list[dict[str, Any]],
    party_name_by_id: dict[int, str],
    sqlite_path: Path | None = None,
    *,
    uncertainty: UncertaintyPayload | None = None,
) -> tuple[str, int]:
    """Replace this model/map/date and all its vote rows in one transaction.

    An insertion failure restores the previous complete result.

    All 129 elected rows (73 constituency + 56 list) are persisted as-is,
    including the intentional duplication of identical vote rows across the 7
    list seats per region.  Vote totals are rounded to integer counts to match
    the count-semantics of the persisted Westminster and US model outputs.

    Args:
        map_id: Primary key of the electoral map the election belongs to.
        as_of_date: The simulation date; used as the election year source.
        election_name: Display name for the new election row.
        projected_votes: Seat/party projection records as produced by
            ``run_holyrood_projection`` (``const_projected + list_projected``).
        party_name_by_id: Party display names keyed by party ID; used to
            populate ``candidate_name`` on each vote row.
        sqlite_path: Path to the SQLite file to write into. ``None`` resolves the
            configured database when called.
        uncertainty: The run's simulation summary, stored with the votes.

    Returns:
        A ``(election_name, election_id)`` tuple with the persisted election's
        display name and primary key.
    """
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    return replace_output(
        sqlite_path,
        holyrood_uns_scope(map_id),
        as_of_date,
        election_name,
        (
            OutputVote(
                seat_id=int(row["seat_id"]),
                party_id=int(row["party_id"]),
                candidate_name=party_name_by_id.get(int(row["party_id"]), ""),
                vote_total=float(row["vote_total"]),
                elected=bool(row["elected"]),
            )
            for row in recorded_vote_rows(projected_votes)
        ),
        uncertainty=uncertainty,
    )


def delete_holyrood_uns_for_as_of_date(
    as_of_date: date,
    sqlite_path: Path | None = None,
    *,
    map_id: int,
) -> tuple[int, int]:
    """Delete only this model/map/date and its supported legacy run names."""
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    return delete_outputs(
        sqlite_path,
        holyrood_uns_scope(map_id),
        as_of_date,
        as_of_date,
    )


# ── Trend cache ───────────────────────────────────────────────────────────────


def constituency_national_vote_shares(
    const_projected: list[dict[str, Any]],
) -> dict[int, float]:
    """Compute constituency-ballot national vote shares per party.

    Sums ``vote_total`` per ``party_id`` across the constituency projection only
    (never the list rows) and divides by the grand total. Using const rows alone
    means the intentional per-region duplication of list vote rows — where all 7
    list seats carry identical totals — cannot inflate the national share.

    Args:
        const_projected: Constituency vote rows from :func:`project_constituency_seats`.

    Returns:
        Mapping of party_id → national vote share (0–100 scale). Empty if the
        grand total is not positive.
    """
    totals_by_party: dict[int, float] = defaultdict(float)
    grand_total = 0.0
    for row in const_projected:
        v = float(row["vote_total"])
        totals_by_party[int(row["party_id"])] += v
        grand_total += v
    if grand_total <= 0:
        return {}
    return {
        party_id: (v / grand_total) * 100.0 for party_id, v in totals_by_party.items()
    }


def existing_trend_dates(
    trend_cache_json: Path | None = None,
    sqlite_path: Path | None = None,
    *,
    map_id: int,
) -> set[date]:
    """Return successful dates from the scoped SQLite archive.

    Cache dates lack model/map ownership and cannot establish a completed run.
    The cache path argument remains for compatibility.
    """
    sqlite_path = sqlite_path if sqlite_path is not None else default_sqlite_path()
    return output_dates(sqlite_path, holyrood_uns_scope(map_id))


def update_trend_cache_json(
    election_id: int,
    election_name: str,
    as_of_date: date,
    const_projected: list[dict[str, Any]],
    list_projected: list[dict[str, Any]],
    trend_cache_json: Path | None = None,
    *,
    sqlite_path: Path | None = None,
    map_id: int,
) -> None:
    """Reconstruct the scoped recorded series; projected arguments are compatibility-only."""
    publish_trends(
        sqlite_path if sqlite_path is not None else default_sqlite_path(),
        holyrood_uns_scope(map_id),
        trend_cache_json if trend_cache_json is not None else HOLYROOD_TREND_CACHE_JSON,
    )


RESULT_FILE_NAME = "holyrood-prediction.json"
META_FILE_NAME = "holyrood-prediction-meta.json"


def build_result_payload(
    const_projected: list[dict[str, Any]],
    list_projected: list[dict[str, Any]],
    seat_name_by_id: dict[int, str],
    region_by_seat_id: dict[int, int | None],
    excluded_party_ids: set[int] | None = None,
    *,
    seat_uncertainty: Mapping[int, Mapping[int, SeatBand]] | None = None,
) -> dict[str, Any]:
    """Build a ``pf-results-v4`` payload from projection output.

    Merges constituency and list seat rows into a single array sorted by seat
    name.  Each seat dict has keys ``n`` (name), ``r`` (region_id), ``w``
    (winner party_id), and ``p`` ([[party_id, vote_total], ...] sorted by votes
    descending).
    Vote totals use the persisted nearest-integer counts, and winner flags are
    preserved from allocation even when rounding produces a vote-count tie.

    Args:
        const_projected: Constituency vote rows from :func:`project_constituency_seats`.
        list_projected: List seat vote rows from :func:`project_list_seats`.
        seat_name_by_id: Mapping of seat_id → seat display name.
        region_by_seat_id: Mapping of seat_id → region_id.
        excluded_party_ids: Party IDs to omit from the ``p`` array in every
            seat.  Matches ``EXCLUDED_PARTIES`` so defunct parties don't appear
            in the front-end breakdown.
        seat_uncertainty: Bands by seat, then party. A seat listed there gains ``u``:
            ``[party_id, lo, hi, win]`` for each ``p`` party that has a band, as in
            Westminster's file (:func:`export.payload.build_result_payload`).

    Returns:
        Dict with ``schema`` and ``seats`` keys ready for JSON serialisation.
    """
    _excluded = excluded_party_ids or set()
    # Group all rows by seat_id
    seats_by_id: dict[int, dict[str, Any]] = {}
    for row in recorded_vote_rows([*const_projected, *list_projected]):
        if row["party_id"] in _excluded:
            continue
        seat_id = row["seat_id"]
        if seat_id not in seats_by_id:
            seats_by_id[seat_id] = {
                "n": seat_name_by_id.get(seat_id, f"seat_{seat_id}"),
                "r": region_by_seat_id.get(seat_id),
                "w": None,
                "p": [],
            }
        entry = seats_by_id[seat_id]
        entry["p"].append([row["party_id"], row["vote_total"]])
        if row["elected"]:
            entry["w"] = row["party_id"]

    # Sort parties by vote_total descending within each seat
    for seat_id, entry in seats_by_id.items():
        entry["p"].sort(key=lambda pv: pv[1], reverse=True)
        bands = (seat_uncertainty or {}).get(seat_id, {})
        if rows := [
            [party_id, band.lo, band.hi, band.win]
            for party_id, _votes in entry["p"]
            if (band := bands.get(party_id)) is not None
        ]:
            entry["u"] = rows

    seats = sorted(seats_by_id.values(), key=lambda s: s["n"])
    return {"schema": "pf-results-v4", "seats": seats}


def write_result_json(payload: dict[str, Any], output_path: Path) -> None:
    """Write a ``pf-results-v4`` payload to a JSON file.

    Creates parent directories if needed.
    """
    publish_json(
        payload,
        output_path,
        repair="Rerun the Holyrood model/output command to regenerate prediction or poll metadata.",
    )


# ── CLI ───────────────────────────────────────────────────────────────────────


_DEFAULT_OUTPUT = _REPO_ROOT / "electionmaps" / "data" / "results" / RESULT_FILE_NAME
_DEFAULT_META_OUTPUT = _REPO_ROOT / "electionmaps" / "data" / "results" / META_FILE_NAME


class OutputPaths(NamedTuple):
    """The files that together describe one prediction."""

    prediction: Path
    meta: Path
    uncertainty: Path


def resolve_output_paths(
    *, output: str | None, no_output: bool, dry_run: bool
) -> OutputPaths | None:
    """Resolve the requested prediction files, including dry previews."""
    if no_output or (dry_run and output is None):
        return None
    prediction = _DEFAULT_OUTPUT if output is None else Path(output)
    return OutputPaths(
        prediction=prediction,
        meta=_DEFAULT_META_OUTPUT
        if output is None
        else prediction.with_name(f"{prediction.stem}-meta.json"),
        uncertainty=prediction.with_name(f"{prediction.stem}-uncertainty.json"),
    )


def publish_prediction(
    db: Database, output: HolyroodRunOutput, paths: OutputPaths
) -> None:
    """Write a run's prediction, metadata and ranges, or say why they were left alone.

    The site's own files describe the current prediction, so a run dated before the
    latest stored one, on any map, does not touch them. Any other file, named with
    ``--output``, is always written. A run without ranges removes the ranges file.

    Raises:
        OutputPublicationError: A file could not be written.
        PublicUncertaintyError: The ranges do not add up. Nothing is written.
    """
    sqlite_path, scope = database_file(db), holyrood_uns_scope(output.map_id)
    latest = latest_saved_run(sqlite_path, scope, any_map=True)
    if (
        latest is not None
        and output.as_of_date < latest[1]
        and paths.prediction.resolve() == _DEFAULT_OUTPUT.resolve()
    ):
        # Run names are unique across maps, so another map's date cannot be used here.
        is_own = latest == latest_saved_run(sqlite_path, scope)
        rerun = (latest[1] if is_own else latest[1] + timedelta(days=1)).isoformat()
        # --poll-shares takes no range, and an ordinary --as-of-date moves back to the
        # latest poll.
        options = (
            f"--as-of-date {rerun}"
            if output.has_manual_shares
            else f"--start-date {rerun} --end-date {rerun}"
        )
        print(
            f"Prediction files not written: {output.as_of_date.isoformat()} is before "
            f"the latest stored run ({latest[1].isoformat()}); they are left unchanged. "
            f"To refresh them, run again with {options}."
        )
        return

    bands: dict[int, dict[int, SeatBand]] | None = None
    document: dict[str, object] | None = None
    if output.ranges is not None:
        run = output.ranges.run
        bands = seat_bands(run.summary.seats_json())
        document = public_document(
            *range_blocks(run),
            election_name=output.election_name,
            as_of_date=output.as_of_date.isoformat(),
            party_names=output.ranges.party_names,
        )
    payload = build_result_payload(
        output.const_projected,
        output.list_projected,
        {seat.id: seat.seat_name for seat in output.all_seats},
        {seat.id: seat.region_id for seat in output.all_seats},
        output.excluded_ids,
        seat_uncertainty=bands,
    )
    add_swings(payload, output.swings)
    document = link_uncertainty_payload(payload, document)
    write_result_json(payload, paths.prediction)
    print(f"Wrote {len(payload['seats'])} seats → {paths.prediction}")

    # Empty for shares given by hand, which use no poll.
    snippet = ""
    if output.latest_poll_name and output.latest_poll_date:
        snippet = (
            f"Latest poll used: {site_pollster_name(output.latest_poll_name)} "
            f"({output.latest_poll_date.isoformat()})"
        )
    write_result_json({"latest_poll_snippet": snippet}, paths.meta)
    print(f"Wrote meta → {paths.meta}")

    try:
        sync_uncertainty_file(
            paths.uncertainty.parent,
            document,
            dry_run=False,
            filename=paths.uncertainty.name,
        )
    except OSError as exc:
        raise OutputPublicationError(
            f"Could not publish {paths.uncertainty}. Database commits are retained. "
            "Rerun the Holyrood model to regenerate the ranges."
        ) from exc


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for single-date or retrospective Holyrood simulation.

    Single-date flags (default mode):

    - ``--election-name`` (str): baseline holyrood_general election name.
    - ``--output FILE`` (str, optional): prediction path with sibling metadata and
      ranges; an explicit path permits preview writes in dry-run mode.
    - ``--no-output`` (flag): suppress the prediction, metadata and ranges files, even
      with an explicit output path.
    - ``--poll-shares JSON`` (str, optional): party name → VI share % override that
      bypasses the DB poll fetch (also disables gap-fill and the as-of cap).
    - ``--as-of-date`` (ISO date, optional): upper-bound date for poll inclusion.
    - ``--as-of-days-back`` (int ≥ 0, default 0): fallback when ``--as-of-date`` absent.
    - ``--since-date`` (ISO date, optional): lower-bound date for poll inclusion.
    - ``--since-days-back`` (int ≥ 0, optional): fallback when ``--since-date`` absent. With
      neither, the window comes from ``poll_average_config.json``.

    Retrospective mode (triggered by ``--start-date`` + ``--end-date``):

    - ``--start-date`` (ISO date): first date to simulate.
    - ``--end-date`` (ISO date): last date to simulate.
    - ``--lookback-days`` (int ≥ 0, optional): poll history window per date. Without it each
      date gets the window ``poll_average_config.json`` gives it.
    - ``--reset-existing`` / ``--no-reset-existing``: recompute dates while retaining previous results until replacement succeeds (default: enabled).
    - ``--continue-on-error`` (flag): finish other dates, then report failures with a non-success outcome.
    - ``--progress-every`` (int, default 25): print progress every N successes.

    Shared flags:

    - ``--half-life-days`` (float, optional): the half-life for every date, instead of the one
      ``poll_average_config.json`` gives each date.
    - ``--dry-run`` (flag).
    - ``--output`` and ``--no-output``: a range writes the files for its last date.
    - ``--simulations`` (int, optional): elections to simulate for each date; the default
      comes from ``uncertainty_config.json``.
    - ``--no-uncertainty`` (flag): run only the central projection, without ranges.
    - ``--no-raw-sims`` (flag): store the ranges without writing the raw simulations.
      A range writes them for its last date.

    No window brings back a poll whose fieldwork began on or before the last election.
    """
    parser = argparse.ArgumentParser(description="Run Holyrood UNS projection")
    parser.add_argument(
        "--election-name",
        default=BASELINE_ELECTION_NAME,
        help=f"Baseline constituency election name (default: {BASELINE_ELECTION_NAME!r})",
    )
    parser.add_argument(
        "--output",
        metavar="FILE",
        default=None,
        help=(
            "Write prediction JSON to FILE, with metadata and ranges in the siblings "
            "<stem>-meta.json and <stem>-uncertainty.json; "
            f"allows an explicit dry-run preview (non-dry default: {_DEFAULT_OUTPUT})"
        ),
    )
    parser.add_argument(
        "--no-output",
        action="store_true",
        help="Skip the prediction, metadata and ranges files, even with --output",
    )
    parser.add_argument(
        "--poll-shares",
        metavar="JSON",
        default=None,
        help=(
            "JSON dict of party name → VI share %% to apply as swing vs baseline. "
            "Accepts full names or aliases (snp, lab, con, ld, green, alba). "
            'Example: \'{"snp": 34, "lab": 29, "con": 20, "ld": 7, "green": 8, "alba": 2}\''
        ),
    )
    parser.add_argument(
        "--half-life-days",
        type=float,
        default=None,
        help="Days over which a poll's weight halves (default: poll_average_config.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute without writes, except explicitly requested --output previews",
    )
    parser.add_argument(
        "--simulations",
        type=int,
        default=None,
        help="Elections to simulate for each date (default: uncertainty_config.json)",
    )
    parser.add_argument(
        "--no-uncertainty",
        action="store_true",
        help="Run only the central projection, without ranges",
    )
    parser.add_argument(
        "--no-raw-sims",
        action="store_true",
        help="Store the ranges without writing the raw simulations file",
    )
    # Single-date flags
    parser.add_argument("--as-of-days-back", type=int, default=0)
    parser.add_argument(
        "--since-days-back",
        type=int,
        default=None,
        help="Start of the polling window (default: poll_average_config.json)",
    )
    parser.add_argument("--as-of-date", default=None)
    parser.add_argument("--since-date", default=None)
    # Retrospective mode flags
    parser.add_argument(
        "--start-date",
        default=None,
        help="First date for retrospective backfill (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end-date",
        default=None,
        help="Last date for retrospective backfill (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=None,
        help="Polling window per retrospective date (default: poll_average_config.json)",
    )
    parser.add_argument(
        "--reset-existing",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Recompute dates, retaining previous results until each replacement succeeds (default: enabled)",
    )
    parser.add_argument("--continue-on-error", action="store_true")
    parser.add_argument("--progress-every", type=int, default=25)
    return parser.parse_args()


def _uncertainty_from_args(args: argparse.Namespace) -> UncertaintyConfig:
    """Holyrood's settings, with any ``--simulations`` in place of their number.

    Raises:
        ValueError: ``--simulations`` is not positive.
    """
    config = load_holyrood_uncertainty_config()
    if args.simulations is None:
        return config
    if args.simulations <= 0:
        raise ValueError("--simulations must be positive")
    return replace(config, simulations=args.simulations)


def _build_config_from_args(args: argparse.Namespace) -> HolyroodSimulationConfig:
    """Construct a HolyroodSimulationConfig from parsed single-date CLI arguments.

    Parses ``--as-of-date``/``--as-of-days-back`` and ``--since-date``/``--since-days-back``
    into concrete dates, validates ordering, and populates the config. A half-life or
    window not given comes from the poll average settings.

    Args:
        args: Parsed argument namespace from :func:`parse_args`.

    Returns:
        A ``HolyroodSimulationConfig`` with ``as_of_date``, ``since_date``, and
        other simulation parameters populated from the CLI arguments.

    Raises:
        ValueError: If ``since_date`` is later than ``as_of_date``, or
            ``--simulations`` is not positive.
    """
    uncertainty = _uncertainty_from_args(args)
    poll_average = load_holyrood_poll_average_config()
    since_date, as_of_date = single_date_window(
        args,
        date.today(),
        automatic_window_days(poll_average, args.half_life_days),
    )
    half_life_days, _window = averaging_for(
        as_of_date, poll_average, half_life_days=args.half_life_days
    )
    return HolyroodSimulationConfig(
        constituency_election_name=args.election_name,
        as_of_date=as_of_date,
        since_date=since_date,
        half_life_days=half_life_days,
        dry_run=args.dry_run,
        uncertainty=uncertainty,
        poll_average=poll_average,
        simulate=not args.no_uncertainty,
        keep_raw=not args.no_raw_sims,
        is_half_life_explicit=args.half_life_days is not None,
        is_window_explicit=has_explicit_window(args),
    )


def _print_seat_table(seat_summary: dict[str, dict[str, int]]) -> None:
    """Print the Party/Const/List/Total seat-count table for a run's seat summary."""
    print(f"\n{'Party':<30} {'Const':>6} {'List':>6} {'Total':>6}")
    print("-" * 52)
    total_const = total_list = 0
    for party_name, counts in sorted(
        seat_summary.items(), key=lambda kv: -kv[1]["total"]
    ):
        print(
            f"{party_name:<30} {counts['constituency']:>6} {counts['list']:>6} {counts['total']:>6}"
        )
        total_const += counts["constituency"]
        total_list += counts["list"]
    print("-" * 52)
    print(
        f"{'TOTAL':<30} {total_const:>6} {total_list:>6} {total_const + total_list:>6}"
    )


def _print_ranges(output: HolyroodRunOutput) -> None:
    """Print the simulations' report, if the run made any."""
    if output.ranges is None:
        return
    central = {name: counts["total"] for name, counts in output.seat_summary.items()}
    print(ranges_report(output.ranges, central))


def main(db_factory: Callable[[], Database] | None = None) -> None:
    """CLI entry point: parse arguments and run single-date or retrospective simulation.

    Pass ``--start-date`` and ``--end-date`` for retrospective backfill mode.
    Without those flags, runs a single-date simulation for the resolved
    ``as_of_date`` — automatically gap-filling any missing dates between the most
    recent cached date and ``as_of_date`` — then writes the prediction files for the
    current date (:func:`publish_prediction`). Default dry runs write none; an explicit
    ``--output`` permits a preview, unless ``--no-output`` suppresses them.

    ``--poll-shares`` forces a single-snapshot run: it bypasses the DB poll fetch
    and disables both gap-fill and the as-of cap, yielding empty poll meta.

    The ``current-holyrood-prediction`` manifest entry is owned by
    export_elections.py (run it afterwards); this script never touches
    map-modes.json.

    Args:
        db_factory: Builds the database to read from and write to. ``None``
            opens the configured database.
    """
    args = parse_args()
    output_paths = resolve_output_paths(
        output=args.output, no_output=args.no_output, dry_run=args.dry_run
    )

    # --poll-shares is a single-snapshot override and cannot be combined with the
    # retrospective date range (which fetches DB poll averages per date).
    if args.poll_shares and (args.start_date or args.end_date):
        raise ValueError(
            "--poll-shares cannot be combined with --start-date/--end-date"
        )
    validate_run_arguments(
        args,
        date.today(),
        automatic_window_days(load_holyrood_poll_average_config(), args.half_life_days),
    )
    raw_manual_shares = (
        parse_manual_shares(args.poll_shares) if args.poll_shares else None
    )
    db = db_factory() if db_factory is not None else Database(DatabaseConfig.from_env())
    if output_paths is not None:
        for destination in output_paths:
            validate_output_target(destination, database=database_file(db))
    if not (
        args.dry_run or args.no_uncertainty or args.no_raw_sims or args.poll_shares
    ):
        # Fails here, not after the other dates have been run.
        holyrood_raw_path(db, protected=output_paths)

    # Retrospective backfill mode.
    if args.start_date and args.end_date:
        run_retrospective(db, args, output_paths)
        return

    cfg = _build_config_from_args(args)

    # An explicit window keeps its length when the date moves; an automatic one is
    # worked out again for each date, as is the half-life.
    window_days = (
        (cfg.as_of_date - cfg.since_date).days if has_explicit_window(args) else None
    )

    # Manual poll-shares override is single-run only (no gap-fill / cap).
    manual_poll_shares: dict[int, float] | None = None
    if raw_manual_shares is not None:
        manual_poll_shares = resolve_poll_shares(raw_manual_shares, db)

    selected_polls: BallotAggregations | None = None
    # Manual snapshots remain uncapped; database runs use either ballot's
    # newest contributing endpoint, each in its own window.
    if manual_poll_shares is None:
        baseline_election = _baseline_election(db, cfg.constituency_election_name)
        source = PollSource.load(db, [baseline_election.map_id], cfg.as_of_date)
        requested = cfg
        _, latest_poll_date, selected_polls = select_poll_endpoint(
            (poll.fieldwork_end for poll in source.polls),
            cfg.as_of_date,
            cfg.since_date,
            lambda _since, end: collect_ballots(
                db,
                baseline_election,
                requested.dated(end, args.half_life_days, window_days),
                source=source,
            ),
            lambda results, end: (
                results is not None
                and any(
                    poll.fieldwork_end == end
                    for result in results
                    for poll in result.contributors
                )
            ),
        )
        if latest_poll_date is not None and cfg.as_of_date > latest_poll_date:
            print(
                f"CAPPING as_of_date from {cfg.as_of_date.isoformat()} "
                f"to latest poll date {latest_poll_date.isoformat()}"
            )
            cfg = cfg.dated(latest_poll_date, args.half_life_days, window_days)
        # Checked before any missing date is run and written.
        require_constituency_polls(selected_polls, baseline_election, cfg)

    # Gap-fill: run every missing date, but skip gap-fill entirely in manual mode.
    run_dates = (
        [cfg.as_of_date]
        if manual_poll_shares is not None
        else dates_to_run_for_cfg(
            cfg,
            database_file(db),
            map_id=_output_map_id(db, cfg.constituency_election_name),
        )
    )
    if cfg.as_of_date not in run_dates:
        # Always run the current date last so the front-end write uses it.
        run_dates = [*run_dates, cfg.as_of_date]
    if len(run_dates) > 1:
        print(
            "AUTO-BACKFILL "
            f"missing_dates={len(run_dates)} "
            f"from={run_dates[0].isoformat()} "
            f"to={run_dates[-1].isoformat()}"
        )

    final_output: HolyroodRunOutput | None = None
    with trend_batch(
        database_file(db),
        holyrood_uns_scope(_output_map_id(db, cfg.constituency_election_name)),
        HOLYROOD_TREND_CACHE_JSON,
        enabled=not cfg.dry_run,
    ):
        for run_date in run_dates:
            run_cfg = replace(
                cfg.dated(run_date, args.half_life_days, window_days),
                keep_raw=cfg.keep_raw and run_date == cfg.as_of_date,
            )
            try:
                output = run_holyrood_simulation(
                    db,
                    run_cfg,
                    manual_poll_shares if run_date == cfg.as_of_date else None,
                    poll_aggregations=selected_polls
                    if run_date == cfg.as_of_date
                    else None,
                )
            except HolyroodPollsError as exc:
                if run_date == cfg.as_of_date:
                    raise
                # Nobody asked for this date. Stopping here would block every later
                # run too, because each would try to fill the same gap first.
                print(f"SKIPPED as_of={run_date.isoformat()}: {exc}")
                continue
            _print_seat_table(output.seat_summary)
            if run_date == cfg.as_of_date:
                _print_ranges(output)
                final_output = output

    if final_output is not None and output_paths is not None:
        publish_prediction(db, final_output, output_paths)


if __name__ == "__main__":
    try:
        main()
    except (
        HolyroodPollsError,
        PollAverageConfigError,
        UncertaintyError,
        UncertaintyStoreError,
        OutputPublicationError,
    ) as exc:
        raise SystemExit(f"error: {exc}") from exc
