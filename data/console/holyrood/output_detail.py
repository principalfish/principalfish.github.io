"""One Holyrood model output: seats by kind, and each ballot's votes on their own."""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import func, select

from console.holyrood.uncertainty import ballot_results
from console.shared.uncertainty.run_data import ProjectedVote, names, projected_votes
from core.db import Database
from core.schema import Election, ElectionType, Map, Vote
from models.holyrood.run_holyrood_uns_model import is_list_seat


def _baseline(
    db: Database, map_id: int, baseline_types: list[ElectionType]
) -> tuple[Election | None, list[ProjectedVote]]:
    """The map's latest real election, with the votes of both its ballots."""
    with db.session() as session:
        baseline = session.scalars(
            select(Election)
            .where(Election.type.in_(baseline_types), Election.map_id == map_id)
            .order_by(Election.year.desc(), Election.id.desc())
        ).first()
        if baseline is None:
            return None, []
        # The list ballot is an election of its own, the constituency one's child.
        list_ids = session.scalars(
            select(Election.id).where(
                Election.parent_election_id == baseline.id,
                Election.type == ElectionType.holyrood_list,
            )
        ).all()
    rows = [
        row
        for election_id in (baseline.id, *list_ids)
        for row in projected_votes(db, election_id)
    ]
    return baseline, rows


def build_holyrood_detail_context(
    db: Database,
    *,
    election_id: int,
    election_type: ElectionType,
    baseline_types: list[ElectionType],
    page: int,
    page_size: int = 50,
) -> dict[str, Any] | None:
    """Build the render context for a Holyrood output's detail page.

    Args:
        db: The database.
        election_id: The output's election.
        election_type: The type it must have (else None is returned).
        baseline_types: Types of the real election to compare with.
        page: Page of the seat list.
        page_size: Seats on a page.

    Returns:
        The context, or None if there is no such output.
    """
    with db.session() as session:
        found = session.execute(
            select(Election, Map.name)
            .join(Map, Election.map_id == Map.id)
            .where(Election.id == election_id, Election.type == election_type)
        ).first()
        if found is None:
            return None
        election, map_name = found
        vote_rows = session.execute(
            select(func.count(Vote.id)).where(Vote.election_id == election_id)
        ).scalar_one()

    baseline, baseline_rows = _baseline(db, election.map_id, baseline_types)
    rows = projected_votes(db, election_id)
    current, before = ballot_results(rows), ballot_results(baseline_rows)
    labels = names(db)
    split, split_before = current["split"], before["split"]
    parties = sorted(
        {
            party
            for ballot in (split, split_before)
            for block in ballot.values()
            for party in block
        },
        key=lambda party: (
            -current["totals"].get(party, 0),
            -split["vote"].get(party, 0),
            labels["parties"].get(party, party),
        ),
    )

    seat_names = {str(row.seat_id): row.seat_name for row in rows}
    ordered = sorted(current["seats"], key=lambda seat: seat_names[seat])
    pages = max(1, math.ceil(len(ordered) / page_size))
    page = min(max(page, 1), pages)
    first = (page - 1) * page_size

    def seat_row(seat: str) -> dict[str, Any]:
        result = current["seats"][seat]
        was = before["seats"].get(seat, {}).get("winner")
        now = result["winner"]
        is_list = is_list_seat(seat_names[seat])
        return {
            "seat_name": seat_names[seat],
            "is_list": is_list,
            "winner": now,
            "votes": sorted(result["votes"].items(), key=lambda item: -item[1]),
            "was": None if is_list else was,
            "is_change": not is_list and was is not None and was != now,
        }

    return {
        "election": {
            "id": election.id,
            "name": election.name,
            "year": election.year,
            "map_name": map_name,
            "vote_rows": vote_rows,
        },
        "baseline_election": baseline,
        "labels": labels,
        "parties": parties,
        "totals": current["totals"],
        "totals_before": before["totals"],
        "split": split,
        "split_before": split_before,
        "regions": current["region_split"],
        "regions_before": before["region_split"],
        "seats": [seat_row(seat) for seat in ordered[first : first + page_size]],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_seats": len(ordered),
            "total_pages": pages,
        },
    }
