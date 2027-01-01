"""Read-only presentation of stored model runs and their simulation summaries."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

from sqlalchemy import func, select

from core.db import Database
from core.schema import Election, ElectionType, Party, Region, Seat, Vote
from models.support.persistence import OutputScope, StoredUncertainty, load_uncertainty


def mapping(value: object) -> dict[str, Any]:
    """Treat absent optional JSON blocks as empty, including older summaries."""
    return value if isinstance(value, dict) else {}


def ordered_parties(parties: object, seats: dict[str, int]) -> list[tuple[str, Any]]:
    """Show parties with the most centrally projected seats first."""
    return sorted(
        mapping(parties).items(), key=lambda item: seats.get(item[0], 0), reverse=True
    )


def projected_seat_totals(
    db: Database, election_ids: list[int]
) -> dict[int, dict[str, int]]:
    """Count saved winners for history without loading every constituency vote."""
    if not election_ids:
        return {}
    with db.session() as session:
        rows = session.execute(
            select(Vote.election_id, Vote.party_id, func.count())
            .where(Vote.election_id.in_(election_ids), Vote.elected.is_(True))
            .group_by(Vote.election_id, Vote.party_id)
        ).all()
    totals: dict[int, dict[str, int]] = {}
    for election_id, party, count in rows:
        totals.setdefault(election_id, {})[str(party)] = count
    return totals


@dataclass(frozen=True)
class RunRecord:
    """One stored run.

    Attributes:
        election_id: The run's election.
        name: The election's name.
        as_of: The run's date.
        stored: Its simulation summary, with empty blocks if it stored none.
        has_summary: Whether it stored one.
    """

    election_id: int
    name: str
    as_of: date
    stored: StoredUncertainty
    has_summary: bool = True


def stored_runs(
    db: Database, scope: OutputScope, *, include_without_summary: bool = False
) -> list[RunRecord]:
    """Return a model's runs newest first, including pruned national-only runs.

    Args:
        db: The database.
        scope: The model and map.
        include_without_summary: Also return runs that stored no simulation summary.
    """
    with db.session() as session:
        elections = session.execute(
            select(Election.id, Election.name).where(
                Election.map_id == scope.map_id,
                Election.type == ElectionType(scope.election_type),
            )
        ).all()
    runs = []
    for election_id, name in elections:
        day = scope.date_from_name(name)
        if day is None:
            continue
        stored = load_uncertainty(Path(db.config.database_path), election_id)
        if stored is not None:
            runs.append(RunRecord(election_id, name, day, stored))
        elif include_without_summary:
            empty = StoredUncertainty(election_id, {}, None, None)
            runs.append(RunRecord(election_id, name, day, empty, has_summary=False))
    return sorted(runs, key=lambda run: (run.as_of, run.election_id), reverse=True)


def names(db: Database) -> dict[str, Any]:
    """Resolve display labels without using current data to reconstruct a run."""
    with db.session() as session:
        return {
            "parties": {
                str(i): name
                for i, name in session.execute(select(Party.id, Party.name))
            },
            "regions": {
                str(i): name
                for i, name in session.execute(select(Region.id, Region.name))
            },
            "seats": {
                str(i): {"name": name, "region": str(region)}
                for i, name, region in session.execute(
                    select(Seat.id, Seat.seat_name, Seat.region_id)
                )
            },
        }


class ProjectedVote(NamedTuple):
    """One party's stored result in one seat."""

    seat_id: int
    seat_name: str
    region_id: int | None
    party_id: int | None
    votes: float
    elected: bool


def projected_votes(db: Database, election_id: int) -> list[ProjectedVote]:
    """Read the persisted central projection, not a fresh model calculation."""
    with db.session() as session:
        rows = session.execute(
            select(
                Vote.seat_id,
                Seat.seat_name,
                Seat.region_id,
                Vote.party_id,
                Vote.vote_total,
                Vote.elected,
            )
            .join(Seat)
            .where(Vote.election_id == election_id)
        ).all()
    return [
        ProjectedVote(seat, name, region, party, count or 0, bool(elected))
        for seat, name, region, party, count, elected in rows
    ]


def _percentages(votes: dict[str, float]) -> dict[str, float]:
    total = sum(votes.values())
    return {party: 100 * v / total if total else 0 for party, v in votes.items()}


def tally(rows: Iterable[ProjectedVote]) -> dict[str, Any]:
    """Add up seats and votes, nationally and by region. Every row's votes count."""
    seats: dict[str, Any] = {}
    totals: dict[str, int] = {}
    regional: dict[str, dict[str, int]] = {}
    votes: dict[str, float] = {}
    regional_votes: dict[str, dict[str, float]] = {}
    for row in rows:
        party, region = str(row.party_id), str(row.region_id)
        entry = seats.setdefault(str(row.seat_id), {"votes": {}, "winner": None})
        for block in (
            entry["votes"],
            votes,
            regional_votes.setdefault(region, {}),
        ):
            block[party] = block.get(party, 0) + row.votes
        if row.elected:
            entry["winner"] = party
            for won in (totals, regional.setdefault(region, {})):
                won[party] = won.get(party, 0) + 1
    for entry in seats.values():
        entry["shares"] = _percentages(entry["votes"])
    return {
        "seats": seats,
        "totals": totals,
        "regions": regional,
        "vote": _percentages(votes),
        "region_votes": {
            region: _percentages(block) for region, block in regional_votes.items()
        },
    }


def central_results(db: Database, election_id: int) -> dict[str, Any]:
    """A run's central projection where each seat has votes of its own."""
    return tally(projected_votes(db, election_id))


def competitive_seats(
    run: RunRecord, central: dict[str, Any], labels: dict[str, Any], sort: str
) -> list[dict[str, Any]]:
    """Order seats by the leading simulated win probability, lowest first."""
    rows = []
    for seat, values in (run.stored.seats or {}).items():
        parties = mapping(values)
        ordered = sorted(
            parties, key=lambda p: mapping(parties[p]).get("w", 0), reverse=True
        )
        projected = central["seats"].get(seat, {}).get("winner")
        winner = ordered[0] if ordered else None
        runner = ordered[1] if len(ordered) > 1 else None
        rows.append(
            {
                "id": seat,
                "name": labels["seats"].get(seat, {}).get("name", seat),
                "central": projected,
                "leader": winner,
                "runner": runner,
                "probability": mapping(parties.get(winner or "")).get("w", 0),
                "runner_probability": mapping(parties.get(runner or "")).get("w", 0),
                "parties": parties,
            }
        )
    return sorted(
        rows,
        key=lambda row: (
            row["name"]
            if sort == "name"
            else (
                -row["probability"] if sort == "safe" else row["probability"],
                row["name"],
            )
        ),
    )


def budget_groups(run: RunRecord, labels: dict[str, Any]) -> list[dict[str, Any]]:
    """Keep every stored diagnostic field, with explicit absent/ineligible cells."""
    groups: list[dict[str, Any]] = [
        {
            "id": "national",
            "name": "National",
            "parties": mapping(
                mapping(run.stored.national.get("budget")).get("parties")
            ),
        }
    ]
    for region, block in (run.stored.regions or {}).items():
        groups.append(
            {
                "id": region,
                "name": labels["regions"].get(region, region),
                "parties": mapping(mapping(block).get("budget")),
            }
        )
    # A new party with no baseline anywhere remains eligible, as in the engine.
    established = {
        p
        for group in groups[1:]
        for p, cell in group["parties"].items()
        if mapping(cell).get("baseline_share", 0) > 0
    }
    for group in groups:
        group["cells"] = []
        for party, raw in group["parties"].items():
            cell = mapping(raw)
            ineligible = (
                group["id"] != "national"
                and party in established
                and cell.get("baseline_share", 0) <= 0
            )
            group["cells"].append(budget_cell(party, cell, ineligible=ineligible))
    return groups


def budget_cell(
    party: str, values: dict[str, Any], *, ineligible: bool = False
) -> dict[str, Any]:
    """One party's row of an error budget table."""
    return {
        "party": party,
        "values": values,
        "ineligible": ineligible,
        "pollsters": pollster_shares(values.get("polls")),
    }


@dataclass(frozen=True)
class PollsterShare:
    """One pollster's percentage of an average's weight, before and after the limit."""

    pollster: str
    polls: int
    before: float
    after: float


def pollster_shares(polls: object) -> list[PollsterShare]:
    """Each pollster behind an average, largest first.

    Empty for a run stored before polls recorded their pollster.
    """
    if not isinstance(polls, list) or not polls or "uncapped_weight" not in polls[0]:
        return []
    by_pollster: dict[str, list[dict[str, Any]]] = {}
    for poll in polls:
        by_pollster.setdefault(poll["pollster"], []).append(poll)
    before = sum(poll["uncapped_weight"] for poll in polls)
    after = sum(poll["weight"] for poll in polls)
    shares = [
        PollsterShare(
            name,
            len(own),
            100 * sum(poll["uncapped_weight"] for poll in own) / before,
            100 * sum(poll["weight"] for poll in own) / after,
        )
        for name, own in by_pollster.items()
    ]
    return sorted(shares, key=lambda share: (-share.before, share.pollster))
