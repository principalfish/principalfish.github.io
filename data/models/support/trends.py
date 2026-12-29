"""Chronological model trends reconstructed from authoritative recorded votes.

Each entry is one run's national seats ``s`` and vote share ``v`` per party.
A run with a stored Monte Carlo summary also carries, per party, its vote band
``vl``/``vh`` (the summary's vote interval, 90%; 1 dp), ``sl``/``sh``
(integer seat bounds), ``sm`` (the mean seats over the simulations, from the
stored national histogram; 1 dp), and P(majority) ``pm`` /
P(largest) ``pl`` (fractions, 3 dp; left out when zero), plus an entry-level
``hung``. A run without one gets none of these keys, so its entry is exactly
as before. In an entry with ``hung``, a party lacking ``pm``/``pl`` has
probability 0, and a party lacking ``vl``/``vh`` was not in the summary.

Consecutive runs with the same seats and shares collapse to the first, as
before; uncertainty does not keep a duplicate (the simulation seed changes
daily, so its odds always differ slightly). The rest of this paragraph is about
the models that simulate, Westminster and Holyrood. They keep a duplicate for
the latest run that can be kept (the last polled run once any is polled; in an
all-unpolled history, the last leading run), so the tracker ends on the run the
site's headline and table show. A trailing unpolled run is not shown: the
unpolled-run rule below leaves it out, though the export's
``latest_model_run`` may still publish it. They also keep a duplicate where
summary availability changes, or where a run's known identity (its config,
kernel and poll averaging) differs from the last known identity among the runs
kept so far (including the first known one after unknown ones). The poll tracker
(electionmapslogic/features/polltracker.js) reads only the kept runs and breaks
its lines where availability changes or a known identity differs from the last
known one; a run with no identity (stored before identities existed) continues
the segment before it, so unknown to unknown and known to/from unknown are
continuous unless availability also changes.

A run whose stored error budget shows no national polls for any party is
left out: with nothing polled it projects the baseline with no error, which
would plot as a spike. The previous entry carries across the gap. The
exception is the unpolled runs before the scope's first polled run (the
election result, before any poll exists): each is kept as a run without a
summary, central values only, so identical ones collapse to the first and the
first uncertain run after them is an availability change. A run with no stored
block, or one whose budget is not Westminster's, counts as polled here. (Holyrood has no
unpolled runs: without a constituency poll its model stops.)

For Holyrood ``s``, ``sl``, ``sh``, ``sm`` and the chances count constituency and list
seats together, and ``v``, ``vl`` and ``vh`` are the constituency vote. The list vote is
``lv`` (1 dp), counted once a region, with its band ``lvl``/``lvh`` where the run stored
one. Every party of a run with list votes has ``lv``. No other model has these keys.
"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sqlite3
from collections.abc import Collection, Iterator, Mapping
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import NotRequired, TypedDict

from core.electoral_votes import (
    ElectoralVoteError,
    allocation_year,
    get_electoral_votes_sqlite,
)
from core.us_geography import parent_seat_name
from models.support.io import (
    OutputPublicationError,
    publish_json,
    validate_output_target,
)
from models.support.persistence import (
    OutputScope,
    UncertaintyStoreError,
    committed_dates,
    iter_national_blocks,
    scoped_elections,
)
from models.support.public_uncertainty import (
    PublicUncertaintyError,
    TrendUncertainty,
    trend_uncertainty,
)


class TrendEntry(TypedDict):
    election_id: int
    election_name: str
    as_of_date: str
    parties: dict[str, dict[str, int | float]]
    hung: NotRequired[float]
    segment_id: NotRequired[str | None]


@dataclass(frozen=True, slots=True)
class TrendModel:
    election_type: str
    name_prefix: str
    parliament: str
    relative_path: str


TREND_MODELS = {
    "westminster": TrendModel(
        "model_uns",
        "UNS",
        "westminster",
        "electionmaps/data/results/model_output_trends.json",
    ),
    "holyrood": TrendModel(
        "holyrood_uns",
        "Holyrood UNS",
        "holyrood",
        "electionmaps/data/results/holyrood-trends.json",
    ),
    "us-house": TrendModel(
        "us_house_model",
        "US House UNS",
        "us_house",
        "uselectionmaps/data/results/us-house-trends.json",
    ),
    "us-senate": TrendModel(
        "us_senate_model",
        "US Senate UNS",
        "us_senate",
        "uselectionmaps/data/results/us-senate-trends.json",
    ),
    "us-president": TrendModel(
        "us_presidential_model",
        "US President UNS",
        "us_presidential",
        "uselectionmaps/data/results/us-president-trends.json",
    ),
}


# The models that store simulations, whose tracker line ends on the latest run and breaks
# where summaries start, stop or were made differently.
_SIMULATED_TYPES = frozenset({"model_uns", "holyrood_uns"})

# Holyrood's regional list seats, by name.
_LIST_SEAT = re.compile(r"\bList\s+\d+$", re.IGNORECASE)


def default_trend_path(model: str) -> Path:
    return Path(__file__).resolve().parents[3] / TREND_MODELS[model].relative_path


def _validate_scope(conn: sqlite3.Connection, scope: OutputScope) -> None:
    expected = next(
        (
            model.parliament
            for model in TREND_MODELS.values()
            if model.election_type == scope.election_type
        ),
        None,
    )
    row = conn.execute(
        "SELECT parliament FROM maps WHERE id = ?", (scope.map_id,)
    ).fetchone()
    if row is None or (expected is not None and row[0] != expected):
        raise ValueError(f"Map {scope.map_id} does not belong to {scope.election_type}")
    for name, seat_map_id in conn.execute(
        "SELECT DISTINCT e.name, s.map_id FROM elections e "
        "JOIN votes v ON v.election_id=e.id "
        "LEFT JOIN seats s ON s.id=v.seat_id WHERE e.type=? AND e.map_id=?",
        (scope.election_type, scope.map_id),
    ):
        if scope.date_from_name(name) is not None and seat_map_id != scope.map_id:
            raise ValueError("Model output contains votes outside its map scope")


def validate_trend_scope(sqlite_path: Path, scope: OutputScope) -> None:
    if any(
        source == sqlite_path.resolve() and requested == scope
        for source, requested, _ in _DEFERRED.get()
    ):
        return
    if not sqlite_path.is_file():
        raise ValueError(f"Database does not exist: {sqlite_path}")
    with closing(sqlite3.connect(sqlite_path)) as conn:
        _validate_scope(conn, scope)


def reconstruct_trends(sqlite_path: Path, scope: OutputScope) -> list[TrendEntry]:
    if not sqlite_path.is_file():
        raise ValueError(f"Database does not exist: {sqlite_path}")
    entries: list[TrendEntry] = []
    with closing(sqlite3.connect(sqlite_path)) as conn:
        conn.execute("BEGIN")
        _validate_scope(conn, scope)
        is_presidential = scope.election_type == "us_presidential_model"
        elections = {
            int(election_id): (name, as_of)
            for election_id, name in conn.execute(
                "SELECT id,name FROM elections WHERE type=? AND map_id=?",
                (scope.election_type, scope.map_id),
            )
            if (as_of := scope.date_from_name(name)) is not None
        }
        # Group popular votes by election/party in SQLite. A child is excluded only
        # when that same election contains its parent, so orphan districts count.
        seats = list(
            conn.execute(
                "SELECT id,seat_name,region_id FROM seats WHERE map_id=? ORDER BY id",
                (scope.map_id,),
            )
        )
        id_by_name = {name: seat_id for seat_id, name, _ in seats}
        # Every list seat of a region stores the region's whole list vote, so one
        # seat a region is counted.
        list_seat_by_region: dict[int, int] = {}
        if scope.election_type == "holyrood_uns":
            for seat_id, name, region_id in seats:
                if region_id is not None and _LIST_SEAT.search(name):
                    list_seat_by_region.setdefault(region_id, seat_id)
        list_ballot = set(list_seat_by_region.values())
        ev_by_election: dict[int, dict[str, int]] = {}
        if is_presidential:
            election_columns = {
                row[1] for row in conn.execute("PRAGMA table_info(elections)")
            }
            if "target_election_year" not in election_columns:
                raise ElectoralVoteError(
                    "Presidential target metadata is missing; run "
                    "importers/seed/migrate_us_electoral_votes.py "
                    "with an explicit legacy target."
                )
            year_by_election = {
                int(eid): allocation_year(scope.election_type, year, target)
                for eid, year, target in conn.execute(
                    "SELECT id,year,target_election_year FROM elections "
                    "WHERE type=? AND map_id=?",
                    (scope.election_type, scope.map_id),
                )
                if eid in elections
            }
            units_by_year: dict[int, set[str]] = {}
            for eid, unit_name in conn.execute(
                "SELECT DISTINCT e.id,s.seat_name FROM elections e "
                "JOIN votes v ON v.election_id=e.id JOIN seats s ON s.id=v.seat_id "
                "WHERE e.type=? AND e.map_id=?",
                (scope.election_type, scope.map_id),
            ):
                if eid in year_by_election:
                    units_by_year.setdefault(year_by_election[eid], set()).add(
                        unit_name,
                    )
            weights_by_year = {
                year: get_electoral_votes_sqlite(
                    conn,
                    year,
                    units_by_year.get(year, set()),
                )
                for year in set(year_by_election.values())
            }
            ev_by_election = {
                eid: weights_by_year[year] for eid, year in year_by_election.items()
            }
        conn.execute(
            "CREATE TEMP TABLE trend_seats "
            "(id INTEGER PRIMARY KEY, popular INTEGER, parent_id INTEGER, "
            "list_ballot INTEGER)"
        )
        conn.executemany(
            "INSERT INTO trend_seats VALUES (?,?,?,?)",
            (
                (
                    seat_id,
                    int(
                        not (
                            scope.election_type == "holyrood_uns"
                            and _LIST_SEAT.search(name)
                        )
                    ),
                    id_by_name.get(parent_seat_name(name))
                    if scope.election_type == "us_presidential_model"
                    else None,
                    int(seat_id in list_ballot),
                )
                for seat_id, name, _ in seats
            ),
        )
        metrics: dict[int, dict[str, dict[str, int | float]]] = {
            eid: {} for eid in elections
        }
        list_votes: dict[int, dict[str, float]] = {eid: {} for eid in elections}
        for eid, pid, votes, elected, has_popular, party_list_votes in conn.execute(
            "SELECT e.id,v.party_id,SUM(CASE WHEN t.popular=1 "
            "AND (t.parent_id IS NULL OR NOT EXISTS "
            "(SELECT 1 FROM votes p WHERE p.election_id=e.id "
            "AND p.seat_id=t.parent_id)) THEN v.vote_total ELSE 0 END),"
            "SUM(CASE WHEN v.elected THEN 1 ELSE 0 END),"
            "MAX(t.popular),"
            "SUM(CASE WHEN t.list_ballot=1 THEN v.vote_total ELSE 0 END) "
            "FROM elections e JOIN votes v ON v.election_id=e.id "
            "JOIN seats s ON s.id=v.seat_id JOIN trend_seats t ON t.id=s.id "
            "WHERE e.type=? AND e.map_id=? GROUP BY e.id,v.party_id",
            (scope.election_type, scope.map_id),
        ):
            if eid in metrics and (
                scope.election_type != "holyrood_uns"
                or has_popular
                or elected
                or party_list_votes
            ):
                list_votes[eid][str(pid)] = float(party_list_votes or 0)
                metrics[eid][str(pid)] = {"s": int(elected), "v": float(votes)}
                if scope.election_type == "us_presidential_model":
                    metrics[eid][str(pid)]["e"] = 0
        if is_presidential:
            for eid, pid, unit_name in conn.execute(
                "SELECT e.id,v.party_id,s.seat_name FROM elections e "
                "JOIN votes v ON v.election_id=e.id JOIN seats s ON s.id=v.seat_id "
                "WHERE e.type=? AND e.map_id=? AND v.elected",
                (scope.election_type, scope.map_id),
            ):
                if eid in metrics:
                    metrics[eid][str(pid)]["e"] += ev_by_election[eid][unit_name]
        uncertainty, unpolled, segments = _trend_uncertainty(conn, scope, elections)
        dates: set[str] = set()
        previous: tuple[dict[str, dict[str, int | float]], bool] | None = None
        # The last known identity among the runs kept so far. The tracker sees
        # only kept runs, so this must not advance on a collapsed one.
        last_segment: str | None = None
        # Unpolled runs before this are the leading baseline, kept central-only.
        seen_polled = False
        ordered = sorted(elections.items(), key=lambda item: (item[1][1], item[0]))
        # The last run that can be kept: unpolled runs after the first polled
        # one are left out, so once any run is polled it is the last polled run.
        polled = [eid for eid, _ in ordered if eid not in unpolled]
        latest = polled[-1] if polled else (ordered[-1][0] if ordered else None)
        for eid, (name, as_of) in ordered:
            if as_of.isoformat() in dates:
                raise ValueError(
                    f"Multiple scoped model results for {as_of}; rerun this model date"
                )
            dates.add(as_of.isoformat())
            parties = metrics[eid]
            total = sum(party["v"] for party in parties.values())
            for party in parties.values():
                party["v"] = round(party["v"] / total * 100.0, 1) if total > 0 else 0.0
            list_total = sum(list_votes[eid].values())
            if list_total > 0:
                for party_id, votes in list_votes[eid].items():
                    parties[party_id]["lv"] = round(votes / list_total * 100.0, 1)
            summary: TrendUncertainty | None
            if eid not in unpolled:
                seen_polled = True
                summary = uncertainty.get(eid)
                segment = segments.get(eid)
            elif seen_polled:
                continue
            else:
                summary, segment = None, None
            has_summary = summary is not None
            # Kept even with equal central values: an availability change (a
            # tracker break), or a known identity new to the kept runs. The
            # first known identity after unknown ones draws no break, but is kept
            # so that a later change away from it is visible to the tracker.
            # The latest run that can be kept (the last polled run once any is
            # polled; else the last leading unpolled run) is kept too, so the
            # tracker's last point is the run the headline and table show. A
            # trailing unpolled run is left out above and never shown.
            must_keep = previous is not None and (
                previous[1] != has_summary
                or (has_summary and segment is not None and segment != last_segment)
                or eid == latest
            )
            if (
                previous is not None
                and previous[0] == parties
                and (summary is None or previous[1])
                and not (scope.election_type in _SIMULATED_TYPES and must_keep)
            ):
                continue
            previous = (parties, has_summary)
            if has_summary and segment is not None:
                last_segment = segment
            entry: TrendEntry = {
                "election_id": eid,
                "election_name": name,
                "as_of_date": as_of.isoformat(),
                "parties": {
                    party_id: (
                        {**fields, **summary.parties.get(party_id, {})}
                        if summary is not None
                        else fields
                    )
                    for party_id, fields in sorted(
                        parties.items(), key=lambda item: int(item[0])
                    )
                },
            }
            if summary is not None:
                entry["hung"] = summary.hung
                if scope.election_type in _SIMULATED_TYPES:
                    entry["segment_id"] = segment
            entries.append(entry)
    return entries


def _trend_uncertainty(
    conn: sqlite3.Connection, scope: OutputScope, election_ids: Collection[int]
) -> tuple[dict[int, TrendUncertainty], set[int], dict[int, str | None]]:
    """Read each scoped run's trend additions from its stored national block.

    Args:
        conn: The reconstruction's connection, inside its transaction.
        scope: The model scope.
        election_ids: The scope's dated runs.

    Returns:
        Election id -> its additions, for the runs with a summary (an
        unpolled run's included, though the caller drops it or publishes it
        without them); and the runs whose budget shows no national polls
        (:func:`_unpolled`); and
        segment identities, from the config, kernel and poll averaging (unknown for
        older stored summaries).

    Raises:
        ValueError: A stored block is unreadable or lacks a published field
            (callers report trend failures as ``ValueError``).
    """
    result: dict[int, TrendUncertainty] = {}
    unpolled: set[int] = set()
    segments: dict[int, str | None] = {}
    try:
        for election_id, national in iter_national_blocks(conn, scope):
            if election_id not in election_ids:
                continue
            if _unpolled(national):
                unpolled.add(election_id)
            try:
                result[election_id] = trend_uncertainty(national)
                config = national.get("config_hash")
                kernel = national.get("kernel_version")
                segments[election_id] = (
                    segment_id(config, kernel, _averaging_identity(national))
                    if (
                        isinstance(config, str)
                        and config.strip()
                        and isinstance(kernel, str)
                        and kernel.strip()
                    )
                    else None
                )
            except PublicUncertaintyError as err:
                raise ValueError(
                    f"Stored uncertainty for election {election_id}: {err}"
                ) from err
    except UncertaintyStoreError as err:
        raise ValueError(f"Stored uncertainty is unreadable: {err}") from err
    return result, unpolled, segments


@dataclass(frozen=True, slots=True)
class TrendIdentity:
    """What decides whether the poll tracker's line runs on through a stored run.

    Attributes:
        as_of: The run's date.
        is_polled: False for a run with no polls behind it, which never breaks the
            line: it is left out, or belongs to the stretch before the first poll.
        has_summary: Whether it has a stored uncertainty summary.
        segment_id: The identity the tracker compares, or None for a run stored
            before identities were, which continues the line.
    """

    as_of: date
    is_polled: bool
    has_summary: bool
    segment_id: str | None


def stored_identities(
    sqlite_path: Path, scope: OutputScope
) -> tuple[TrendIdentity, ...]:
    """Every dated run of ``scope`` with its tracker identity, oldest first.

    Opens the database read-only.

    Raises:
        ValueError: A stored summary is unreadable.
    """
    uri = f"{sqlite_path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        runs = dict(scoped_elections(conn, scope))
        summaries, unpolled, segments = _trend_uncertainty(conn, scope, runs)
    return tuple(
        TrendIdentity(
            as_of=as_of,
            is_polled=election_id not in unpolled,
            has_summary=election_id in summaries,
            segment_id=segments.get(election_id),
        )
        for election_id, as_of in sorted(runs.items(), key=lambda run: (run[1], run[0]))
    )


def segment_id(
    config_hash: str, kernel_version: str, averaging: str | None = None
) -> str:
    """A run's identity: SHA-256 of ``[config, kernel]`` as canonical JSON.

    The poll averaging's identity is a third item, where the run stored one.
    """
    parts = [config_hash, kernel_version]
    if averaging is not None:
        parts.append(averaging)
    encoded = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def _averaging_identity(national: Mapping[str, object]) -> str | None:
    """How a run weighed its polls, or None if its budget does not say.

    Westminster's older runs did not record it.
    """
    budget = national.get("budget")
    averaging = budget.get("poll_average") if isinstance(budget, Mapping) else None
    identity = averaging.get("identity") if isinstance(averaging, Mapping) else None
    return identity if isinstance(identity, str) else None


def _unpolled(national: Mapping[str, object]) -> bool:
    """Whether a stored block's error budget shows no national polls at all.

    Only the Westminster budget has ``parties`` with a ``poll_count`` here. Any
    other or malformed budget is private and unvalidated, so it counts as polled
    and its run is kept.
    """
    budget = national.get("budget")
    parties = budget.get("parties") if isinstance(budget, Mapping) else None
    if not isinstance(parties, Mapping) or not parties:
        return False
    counts = [
        party.get("poll_count") if isinstance(party, Mapping) else None
        for party in parties.values()
    ]
    return all(type(count) is int and count == 0 for count in counts)


_DEFERRED: ContextVar[frozenset[tuple[Path, OutputScope, Path]]] = ContextVar(
    "deferred_model_trends", default=frozenset()
)


def publish_trends(sqlite_path: Path, scope: OutputScope, destination: Path) -> None:
    key = (sqlite_path.resolve(), scope, destination.resolve())
    if key in _DEFERRED.get():
        return
    model = next(
        (
            slug
            for slug, definition in TREND_MODELS.items()
            if definition.election_type == scope.election_type
        ),
        None,
    )
    repair = (
        f"Repair trends with rebuild_model_trends.py --model {model} "
        f"--map-id {scope.map_id} "
        f"--database {shlex.quote(str(sqlite_path))} "
        f"--output {shlex.quote(str(destination))}."
        if model
        else (
            "Regenerate this custom model trend cache from its scoped database outputs."
        )
    )
    publish_json(reconstruct_trends(sqlite_path, scope), destination, repair=repair)


@contextmanager
def trend_batch(
    sqlite_path: Path, scope: OutputScope, destination: Path, *, enabled: bool = True
) -> Iterator[None]:
    if not enabled:
        yield
        return
    validate_trend_scope(sqlite_path, scope)
    validate_output_target(destination, database=sqlite_path)
    key = (sqlite_path.resolve(), scope, destination.resolve())
    if key in _DEFERRED.get():
        yield
        return
    token = _DEFERRED.set(_DEFERRED.get() | {key})
    failure: BaseException | None = None
    with committed_dates(sqlite_path, scope) as saved_dates:
        try:
            yield
        except BaseException as exc:
            failure = exc
            raise
        finally:
            _DEFERRED.reset(token)
            try:
                publish_trends(sqlite_path, scope, destination)
            except (OutputPublicationError, OSError, sqlite3.Error, ValueError) as exc:
                dates = ", ".join(day.isoformat() for day in sorted(set(saved_dates)))
                saved = (
                    f"Database dates committed in this batch: {dates}."
                    if dates
                    else "No database dates committed in this batch."
                )
                model = next(
                    (
                        slug
                        for slug, definition in TREND_MODELS.items()
                        if definition.election_type == scope.election_type
                    ),
                    None,
                )
                repair = (
                    f"Regenerate trends with rebuild_model_trends.py --model {model} "
                    f"--map-id {scope.map_id} "
                    f"--database {shlex.quote(str(sqlite_path))} "
                    f"--output {shlex.quote(str(destination))}."
                    if model
                    else (
                        "Regenerate this custom model trend cache "
                        "from its scoped database outputs."
                    )
                )
                original = f" Original model failure: {failure}" if failure else ""
                raise OutputPublicationError(
                    f"Could not finalize trends: {exc}. {saved} {repair}{original}"
                ) from (failure if failure is not None else exc)
