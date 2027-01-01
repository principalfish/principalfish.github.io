"""Holyrood's uncertainty pages: overview, results, error budget, history, simulations.

They are Westminster's, with a second ballot. A run stored without simulations, or with
ranges but no error budget, still loads and says what it lacks.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from flask import Blueprint, render_template

from console.db import get_db
from console.holyrood.raw_simulations import two_ballot_raw_run
from console.sections import HOLYROOD_MAP_NAME
from console.shared.uncertainty.explorer import register_explorer_routes
from console.shared.uncertainty.pages import UncertaintyPages
from console.shared.uncertainty.routes import (
    register_run_routes,
    section_runs,
    stored_status,
)
from console.shared.uncertainty.run_data import (
    ProjectedVote,
    RunRecord,
    budget_cell,
    mapping,
    projected_votes,
    tally,
)
from core.db import Database
from models.holyrood.run_holyrood_uns_model import site_pollster_name
from models.support.persistence import UncertaintyStoreError, holyrood_uns_scope
from models.support.seat_names import is_list_seat

bp = Blueprint("holyrood_uncertainty", __name__)

# A run's ballots, as its error budget names them.
BALLOTS = {"constituency": "Constituency ballot", "list": "List ballot"}


def _added(first: Mapping[str, int], second: Mapping[str, int]) -> dict[str, int]:
    return dict(Counter(first) + Counter(second))


def central_results(db: Database, election_id: int) -> dict[str, Any]:
    """A run's central projection, by :func:`ballot_results`."""
    return ballot_results(projected_votes(db, election_id))


def ballot_results(rows: list[ProjectedVote]) -> dict[str, Any]:
    """Add up an election's results, with each ballot's seats and votes apart.

    Every list seat of a region stores the region's list votes again, so the list vote
    is counted from one seat in each region.

    Returns:
        The keys of :func:`console.shared.uncertainty.run_data.tally`, with seats of
        both kinds and the constituency ballot's votes. ``split`` adds the seats of
        each kind and each ballot's vote shares, and ``region_split`` the same for
        each region.
    """
    list_rows = [row for row in rows if is_list_seat(row.seat_name)]
    constituencies = tally(row for row in rows if not is_list_seat(row.seat_name))
    lists = tally(list_rows)
    counted = {row.region_id: row.seat_id for row in list_rows}
    list_votes = tally(
        row for row in list_rows if counted[row.region_id] == row.seat_id
    )
    region_ids = dict.fromkeys(
        (*constituencies["region_votes"], *lists["region_votes"])
    )
    region_split = {
        region: {
            "constituency": constituencies["regions"].get(region, {}),
            "list": lists["regions"].get(region, {}),
            "vote": constituencies["region_votes"].get(region, {}),
            "list_vote": list_votes["region_votes"].get(region, {}),
        }
        for region in region_ids
    }
    return constituencies | {
        "seats": constituencies["seats"] | lists["seats"],
        "totals": _added(constituencies["totals"], lists["totals"]),
        "regions": {
            region: _added(split["constituency"], split["list"])
            for region, split in region_split.items()
        },
        "split": {
            "constituency": constituencies["totals"],
            "list": lists["totals"],
            "vote": constituencies["vote"],
            "list_vote": list_votes["vote"],
        },
        "region_split": region_split,
    }


def ballot_groups(run: RunRecord, labels: dict[str, Any]) -> list[dict[str, Any]]:
    """Lay out the error budget: for each ballot, Scotland and then every region.

    A region's rows take their poll average, or the reason for having none, from
    Scotland's, because every region shares it.

    Returns:
        The groups, or an empty list for a run stored without its error budget.
    """
    ballots = mapping(mapping(run.stored.national.get("budget")).get("ballots"))
    groups: list[dict[str, Any]] = []
    for ballot, title in BALLOTS.items():
        if ballot not in ballots:
            continue
        block = mapping(ballots[ballot])
        polls = mapping(block.get("polls"))
        scotland = {
            party: mapping(row) for party, row in mapping(block.get("parties")).items()
        }

        tables = [
            (
                "national",
                "Scotland",
                {
                    party: row | _with_poll_details(row, polls)
                    for party, row in scotland.items()
                },
            )
        ]
        for region, stored in (run.stored.regions or {}).items():
            rows = mapping(mapping(mapping(stored).get("budget")).get(ballot))
            tables.append(
                (
                    region,
                    labels["regions"].get(region, region),
                    {
                        party: mapping(row) | _shared_average(scotland.get(party, {}))
                        for party, row in rows.items()
                    },
                )
            )
        groups.extend(
            {
                "id": key,
                "ballot": ballot,
                "newest_poll": newest_poll(ballots),
                "name": f"{title}: {name}",
                "cells": [budget_cell(party, row) for party, row in rows.items()],
            }
            for key, name, rows in tables
        )
    return groups


def newest_poll(ballots: Mapping[str, Any]) -> dict[str, Any] | None:
    """The latest poll in either ballot's averages, which the site names as the latest."""
    polls = [
        (poll["fieldwork_end"], poll["fieldwork_start"], int(poll_id), poll)
        for ballot in ballots.values()
        for poll_id, poll in mapping(mapping(ballot).get("polls")).items()
    ]
    if not polls:
        return None
    latest: Mapping[str, Any] = max(polls, key=lambda item: item[:3])[3]
    return dict(latest) | {"pollster": site_pollster_name(latest["pollster"])}


def _shared_average(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: row[key] for key in ("poll_average", "polling_exclusion") if key in row
    }


def _with_poll_details(
    row: Mapping[str, Any], polls: Mapping[str, Any]
) -> dict[str, Any]:
    """The polls in a party's average, each with its pollster, dates and size."""
    if "polls" not in row:
        return {}
    return {
        "polls": [
            mapping(polls.get(str(poll["poll_id"]))) | poll for poll in row["polls"]
        ]
    }


HOLYROOD_UNCERTAINTY = UncertaintyPages(
    label="Holyrood",
    url_prefix="/holyrood/uncertainty",
    map_name=HOLYROOD_MAP_NAME,
    scope=holyrood_uns_scope,
    hub="holyrood_uncertainty.hub",
    runs="holyrood_uncertainty",
    explorer="holyrood_uncertainty",
    raw_run=lambda db, run: two_ballot_raw_run(
        Path(db.config.holyrood_simulations_path), run
    ),
    central_results=central_results,
    budget_groups=ballot_groups,
    budget_template="holyrood_budget.html",
    has_list_ballot=True,
    keeps_runs_without_ranges=True,
    # Looked up per request, so a patched module global is honoured.
    get_db=lambda: get_db(),
)
register_run_routes(bp, HOLYROOD_UNCERTAINTY)
register_explorer_routes(bp, HOLYROOD_UNCERTAINTY)


@bp.route("/holyrood/uncertainty")
def hub() -> str:
    """GET /holyrood/uncertainty — Stored-run status and each view's link."""
    db = get_db()
    try:
        runs = section_runs(db, HOLYROOD_UNCERTAINTY)
    except UncertaintyStoreError as err:
        stored, without_ranges = str(err), 0
    else:
        stored = stored_status(db, HOLYROOD_UNCERTAINTY)
        without_ranges = sum(not run.has_summary for run in runs)
    return render_template(
        "uncertainty_hub.html",
        pages=HOLYROOD_UNCERTAINTY,
        stored=stored,
        without_ranges=without_ranges,
    )
