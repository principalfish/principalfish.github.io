"""One set of read-only results, error budget and history routes for each parliament.

A parliament describes itself with an
:class:`~console.shared.uncertainty.pages.UncertaintyPages`, and
:func:`register_run_routes` adds the routes to its blueprint.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

from flask import Blueprint, render_template, request

from console.shared.uncertainty.display import fmt
from console.shared.uncertainty.list_count import central_counts
from console.shared.uncertainty.pages import UncertaintyPages
from console.shared.uncertainty.run_data import (
    RunRecord,
    competitive_seats,
    mapping,
    names,
    ordered_parties,
    projected_seat_totals,
    stored_runs,
)
from core.db import Database
from models.support.monte_carlo import SimulationFileError
from models.support.persistence import (
    UncertaintyStatus,
    UncertaintyStoreError,
    uncertainty_status,
)
from models.support.public_uncertainty import (
    PUBLIC_REGION_BALLOT_FIELDS,
    PublicUncertaintyError,
    largest_remainder_seats,
)


def section_runs(db: Database, pages: UncertaintyPages) -> list[RunRecord]:
    """The parliament's stored runs, newest first; none without its map."""
    election_map = db.get_map_by_name(pages.map_name)
    if election_map is None:
        return []
    return stored_runs(
        db,
        pages.scope(election_map.id),
        include_without_summary=pages.keeps_runs_without_ranges,
    )


def run_context(
    pages: UncertaintyPages, election_id: int | None = None
) -> dict[str, Any]:
    """What every page about a stored run needs: the run, or why there is none.

    Args:
        pages: The parliament's pages.
        election_id: The run to show; None is the latest.
    """
    db = pages.get_db()
    labels = names(db)
    view: dict[str, Any] = {"pages": pages, "labels": labels, "fmt": fmt, "runs": []}
    try:
        runs = section_runs(db, pages)
    except UncertaintyStoreError as err:
        return view | {"error": str(err)}
    run = (
        next((r for r in runs if r.election_id == election_id), None)
        if election_id is not None
        else next(iter(runs), None)
    )
    missing = "run" if pages.keeps_runs_without_ranges else "uncertainty for this run"
    return view | {
        "run": run,
        "runs": runs,
        "mapping": mapping,
        "ordered_parties": ordered_parties,
        "error": None if run else f"No stored {pages.label} {missing}.",
    }


def status_line(status: UncertaintyStatus | None) -> str:
    """Describe what a model has stored, for the hub.

    Args:
        status: The scope's status, or None when the table is absent.

    Returns:
        One sentence, e.g. "3 runs have stored uncertainty; full detail on:
        UNS 2026-10-14", or "...; no run holds full detail" when none does
        (none stored yet, or the detailed run was deleted).
    """
    if status is None:
        return (
            "Stored uncertainty: table not migrated yet "
            "(rebuild the database; the retired migration is "
            "archive/migrate_add_model_uncertainty.py)."
        )
    count = status.stored_runs
    runs = "1 run has" if count == 1 else f"{count} runs have"
    if status.detail_run is None:
        return f"{runs} stored uncertainty; no run holds full detail"
    return f"{runs} stored uncertainty; full detail on: {status.detail_run.name}"


def stored_status(db: Database, pages: UncertaintyPages) -> str:
    """The hub's line on what the parliament's model has stored."""
    election_map = db.get_map_by_name(pages.map_name)
    if election_map is None:
        return f"No {pages.map_name} map in the database."
    return status_line(
        uncertainty_status(Path(db.config.database_path), pages.scope(election_map.id))
    )


def _with_whole_seats(
    block: dict[str, Any], totals: Mapping[str, int], party_names: Mapping[str, str]
) -> dict[str, Any]:
    """Add each party's ``whole`` seats, as published: the means rounded to add up."""
    parties = mapping(block.get("parties"))
    means = {party: item["mean"] for party, item in parties.items() if item.get("mean")}
    try:
        whole = largest_remainder_seats(means, sum(totals.values()), party_names)
    except PublicUncertaintyError:
        # Stored without mean seats, or with some that do not add up.
        return block
    return block | {
        "parties": {
            party: item | {"whole": whole.get(party, 0)}
            for party, item in parties.items()
        }
    }


def _with_every_party(block: dict[str, Any], central: dict[str, Any]) -> dict[str, Any]:
    """Add the parties missing from a block that have central votes or a range by ballot.

    A region leaves out a party with few constituency votes and no seat, which can still
    have list votes, or a range of them though none in the central projection.
    """
    shares = central["vote"] | {
        party: max(share, central["vote"].get(party, 0))
        for party, share in central["list_vote"].items()
    }
    ranged = {
        party
        for field in PUBLIC_REGION_BALLOT_FIELDS
        for party, values in mapping(block.get(field)).items()
        if values[-1] > 0
    }
    parties = mapping(block.get("parties"))
    added = sorted(
        ({party for party, share in shares.items() if share} | ranged) - parties.keys(),
        key=lambda party: (-shares.get(party, 0), int(party)),
    )
    return block | {"parties": parties | {party: {} for party in added}}


def outcome_blocks(
    run: RunRecord, central: dict[str, Any], party_names: Mapping[str, str]
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """The national and regional blocks the results page has a table for.

    With a list ballot, *central* has a ``split`` by ballot. Every party with votes is
    then listed and every region has a table, so a run without ranges still shows its
    central projection.
    """
    national = run.stored.national
    regions = {key: mapping(block) for key, block in (run.stored.regions or {}).items()}
    if "split" not in central:
        return national, regions
    national = _with_whole_seats(national, central["totals"], party_names)
    return _with_every_party(national, central["split"]), {
        region: _with_every_party(
            _with_whole_seats(
                regions.get(region, {}), central["regions"][region], party_names
            ),
            split,
        )
        for region, split in central["region_split"].items()
    }


def register_run_routes(bp: Blueprint, pages: UncertaintyPages) -> None:
    """Add the results, error budget and history routes to a blueprint.

    Args:
        bp: The blueprint ``pages.runs`` names.
        pages: The parliament's pages.
    """

    def budget(election_id: int | None = None) -> str:
        """GET budget — how a run's averages are made up, and the size of each error.

        Query parameters:
            region, party (str, optional): A cell to explain above the tables.
            ballot (str, optional): Its ballot, where there is more than one.
        """
        view = run_context(pages, election_id)
        run: RunRecord | None = view.get("run")
        if run:
            groups = pages.budget_groups(run, view["labels"])
            region = request.args.get("region", "national")
            party = request.args.get("party", "")
            ballot = request.args.get("ballot")
            selected_group, selected = next(
                (
                    (group["name"], cell)
                    for group in groups
                    if group["id"] == region and group.get("ballot") == ballot
                    for cell in group["cells"]
                    if cell["party"] == party
                ),
                (None, None),
            )
            view.update(
                groups=groups,
                selected=selected,
                selected_group=selected_group,
                selected_region=region,
            )
        return render_template(pages.budget_template, **view)

    def results(election_id: int | None = None) -> str:
        """GET results — a run's central projection, ranges and odds.

        Query parameters:
            sort (str, optional): Order of the constituencies: ``competitive``
                (default), ``safe`` or ``name``.
        """
        view = run_context(pages, election_id)
        run: RunRecord | None = view.get("run")
        if run:
            central = pages.central_results(pages.get_db(), run.election_id)
            national, regions = outcome_blocks(run, central, view["labels"]["parties"])
            try:
                view["counts"] = central_counts(run)
            except SimulationFileError as err:
                view["error"] = str(err)
            view.update(
                central=central,
                national=national,
                regions=regions,
                competitive=competitive_seats(
                    run,
                    central,
                    view["labels"],
                    request.args.get("sort", "competitive"),
                ),
            )
        return render_template("uncertainty_results.html", **view)

    def history() -> str:
        """GET history — every stored run's national odds and ranges.

        Query parameters:
            since, until (YYYY-MM-DD, optional): Dates to keep, both ends included.
        """
        view = run_context(pages)
        runs = view["runs"]
        try:
            since = (
                date.fromisoformat(request.args["since"])
                if request.args.get("since")
                else None
            )
            until = (
                date.fromisoformat(request.args["until"])
                if request.args.get("until")
                else None
            )
            if since and until and since > until:
                raise ValueError("Start date follows end date")
            view["runs"] = [
                run
                for run in runs
                if (since is None or run.as_of >= since)
                and (until is None or run.as_of <= until)
            ]
        except ValueError:
            view["error"] = "Use valid dates with the start on or before the end."
        view["seat_totals"] = projected_seat_totals(
            pages.get_db(), [run.election_id for run in view["runs"]]
        )
        return render_template("uncertainty_history.html", **view)

    prefix = pages.url_prefix
    for endpoint, view_func in (("budget", budget), ("results", results)):
        bp.add_url_rule(f"{prefix}/{endpoint}", endpoint=endpoint, view_func=view_func)
        bp.add_url_rule(
            f"{prefix}/{endpoint}/<int:election_id>",
            endpoint=endpoint,
            view_func=view_func,
        )
    bp.add_url_rule(f"{prefix}/history", endpoint="history", view_func=history)
