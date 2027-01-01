"""Read-only filtering and exact explanations of the latest raw simulations."""

from __future__ import annotations

from typing import Any

import numpy as np
from flask import Blueprint, render_template, request
from numpy.typing import NDArray

from console.shared.uncertainty.explorer_data import (
    RawRun,
    central_decomposition,
    comparison,
    filter_draws,
    majority_threshold,
    normal_term,
    outcome_tail,
    seat_decomposition,
)
from console.shared.uncertainty.list_count import central_counts, simulated_count
from console.shared.uncertainty.pages import UncertaintyPages
from console.shared.uncertainty.routes import run_context
from console.shared.uncertainty.run_data import RunRecord, mapping
from models.support.monte_carlo import SimulationDraws, SimulationFileError
from models.support.simulation_replay import ReplayedSimulation


def explorer_context(pages: UncertaintyPages) -> dict[str, Any]:
    """The run the query string asks for, or the latest, with its raw simulations.

    Query parameters:
        election_id (int, optional): The run; blank is the latest.

    Returns:
        :func:`~console.shared.uncertainty.routes.run_context`, with ``raw`` and
        ``draws`` when the run's own raw file is there; otherwise ``error`` says why not.
    """
    raw_id = request.args.get("election_id")
    try:
        election_id = int(raw_id) if raw_id else None
    except ValueError:
        view = run_context(pages)
        view["error"] = "Invalid election id."
        return view
    view = run_context(pages, election_id)
    run: RunRecord | None = view.get("run")
    # A run without a summary simulated nothing, which its page already says.
    if run and run.has_summary and pages.raw_run:
        try:
            raw = pages.raw_run(pages.get_db(), run)
            view.update(raw=raw, draws=raw.draws)
        except SimulationFileError as err:
            view["error"] = str(err)
    return view


def _comparison(
    pages: UncertaintyPages, run: RunRecord, raw: RawRun, selected: NDArray[np.bool_]
) -> dict[str, Any]:
    """The matching simulations beside all of them, on both ballots if there are two."""
    result = comparison(raw.draws, selected)
    if raw.list_draws:
        result["list"] = comparison(raw.list_draws, selected)
        result["central"] = pages.central_results(pages.get_db(), run.election_id)
    return result


def _regional_errors(
    run: RunRecord, draws: SimulationDraws, result: ReplayedSimulation, ballot: str
) -> list[dict[str, Any]]:
    """Every party's swing and errors in every region, in one simulation.

    ``ballot`` is the one *draws* are of, where the stored budget has more than one.
    """
    rows = []
    for r, region in enumerate(draws.region_ids):
        budget = mapping(
            mapping((run.stored.regions or {}).get(str(region))).get("budget")
        )
        budget = mapping(budget.get(ballot, budget))
        for k, party in enumerate(draws.party_ids):
            cell = mapping(budget.get(str(party)))
            swing = float(draws.replay.inputs.region_swing[r, k]) if draws.replay else 0
            nat = float(result.errors.national_by_region[0, r, k])
            reg = float(result.errors.regional[0, r, k])
            rows.append(
                {
                    "region": str(region),
                    "party": str(party),
                    "swing": swing,
                    "effective": swing + nat + reg,
                    "national": normal_term(nat, cell.get("national_sd", 0)),
                    "regional": normal_term(reg, cell.get("regional_sd", 0)),
                    "exclusion": cell.get("polling_exclusion"),
                }
            )
    return rows


def _region_seats(
    draws: SimulationDraws, region_id: int, winners: NDArray[np.uint8]
) -> list[dict[str, Any]]:
    """A region's constituencies with their winners, for the seats its list starts from."""
    if draws.replay is None:
        return []
    regions = draws.replay.inputs.seat_region
    return [
        {"id": seat, "winner": str(draws.party_ids[int(winners[s])])}
        for s, seat in enumerate(draws.seat_ids)
        if draws.region_ids[int(regions[s])] == region_id
    ]


def register_explorer_routes(bp: Blueprint, pages: UncertaintyPages) -> None:
    """Add the simulation list, one simulation, and the two constituency routes.

    Args:
        bp: The blueprint ``pages.explorer`` names.
        pages: The parliament's pages.
    """

    def simulations() -> str:
        """GET sims — filter the simulations and compare those left with all of them.

        Query parameters:
            majority, largest (party id, optional): A party with a majority, or the most
                seats.
            hung (``yes`` or ``no``, optional): Whether no party has a majority.
            min_<party id>, max_<party id> (int, optional): Bounds on a party's seats.
        """
        view = explorer_context(pages)
        raw: RawRun | None = view.get("raw")
        if raw:
            draws = raw.draws
            try:
                selected = filter_draws(
                    draws,
                    request.args,
                    majority_threshold(view["run"], draws),
                    raw.seat_count,
                )
                view["comparison"] = _comparison(pages, view["run"], raw, selected)
            except SimulationFileError as err:
                view["error"] = str(err)
        return render_template("uncertainty_simulations.html", **view)

    def simulation(index: int) -> str:
        """GET sims/<n> — one simulated election."""
        view = explorer_context(pages)
        raw: RawRun | None = view.get("raw")
        if raw:
            draws = raw.draws
            if not 0 <= index < draws.count:
                view["error"] = "Simulation number is outside this run."
            else:
                central = pages.central_results(pages.get_db(), view["run"].election_id)
                flipped = np.flatnonzero(draws.winner[index] != draws.projected_winner)
                view.update(
                    index=index,
                    central=central,
                    flips=flipped.tolist(),
                    settings=draws.replay.config if draws.replay else None,
                    # Parties whose draw is used in at least one region.
                    has_swing_type=draws.replay.inputs.region_proportional.any(
                        axis=0
                    ).tolist()
                    if draws.replay
                    else None,
                )
                try:
                    result = raw.replay(index)
                    view.update(
                        regional_errors=_regional_errors(
                            view["run"], draws, result.constituency, "constituency"
                        ),
                        verified=True,
                    )
                    if raw.list_draws and result.election:
                        view.update(
                            list_errors=_regional_errors(
                                view["run"],
                                raw.list_draws,
                                result.election.list_ballot,
                                "list",
                            ),
                            counts=[
                                simulated_count(result.election, region)
                                for region in draws.region_ids
                            ],
                        )
                except (SimulationFileError, OSError) as err:
                    view["replay_error"] = str(err)
        return render_template("uncertainty_simulation.html", **view)

    def simulation_seat(index: int, seat_id: int) -> str:
        """GET sims/<n>/seat/<id> — how a constituency's result is reached in one."""
        view = explorer_context(pages)
        raw: RawRun | None = view.get("raw")
        if raw:
            draws = raw.draws
            try:
                result = raw.replay(index)
                working = seat_decomposition(draws, result.constituency, seat_id)
                view.update(index=index, seat_id=str(seat_id), decomposition=working)
                if raw.list_draws and result.election:
                    region = int(working["region"])
                    view.update(
                        region_seats=_region_seats(draws, region, draws.winner[index]),
                        list_decomposition=seat_decomposition(
                            raw.list_draws, result.election.list_ballot, region
                        ),
                        count=simulated_count(result.election, region),
                    )
            except (SimulationFileError, OSError) as err:
                view["error"] = str(err)
        return render_template("uncertainty_simulation_seat.html", **view)

    def seat(seat_id: int) -> str:
        """GET sims/seat/<id> — one constituency across the simulations."""
        view = explorer_context(pages)
        raw: RawRun | None = view.get("raw")
        if raw:
            draws = raw.draws
            try:
                s = draws.seat_ids.index(seat_id)
                tail = outcome_tail(view["run"].stored.national)
            # SimulationFileError subclasses ValueError, so it is caught first.
            except SimulationFileError as err:
                view["error"] = str(err)
            except ValueError:
                view["error"] = "Seat is not in this simulation run."
            else:
                flip = draws.winner[:, s] != draws.projected_winner[s]
                central = pages.central_results(pages.get_db(), view["run"].election_id)
                central_seat = central["seats"].get(str(seat_id), {})
                central_shares = sorted(
                    central_seat.get("shares", {}).values(), reverse=True
                )
                central_margin = (
                    central_shares[0] - central_shares[1]
                    if len(central_shares) > 1
                    else None
                )
                counts = np.bincount(draws.winner[:, s], minlength=len(draws.party_ids))
                view.update(
                    seat_id=str(seat_id),
                    seat_index=s,
                    party_order=sorted(
                        range(len(draws.party_ids)),
                        key=lambda k: central_seat.get("shares", {}).get(
                            str(draws.party_ids[k]), 0
                        ),
                        reverse=True,
                    ),
                    comparison=_comparison(pages, view["run"], raw, flip),
                    central=central_seat,
                    central_margin=central_margin,
                    outcomes=mapping(
                        (view["run"].stored.seats or {}).get(str(seat_id))
                    ),
                    wins=counts.tolist(),
                    margins=np.quantile(
                        draws.margin[:, s].astype(float), [tail, 0.5, 1 - tail]
                    ).tolist(),
                )
                if draws.replay:
                    try:
                        first = raw.replay(0)
                        view["reference"] = seat_decomposition(
                            draws, first.constituency, seat_id
                        )
                        if raw.list_draws and first.election:
                            region = int(view["reference"]["region"])
                            view.update(
                                decomposition=central_decomposition(
                                    draws, first.constituency, seat_id
                                ),
                                region_seats=_region_seats(
                                    draws, region, draws.projected_winner
                                ),
                                list_decomposition=central_decomposition(
                                    raw.list_draws, first.election.list_ballot, region
                                ),
                                count=central_counts(view["run"]).get(str(region)),
                            )
                    except (SimulationFileError, OSError) as err:
                        view["replay_error"] = str(err)
                else:
                    view["replay_error"] = (
                        "Seat error SDs unavailable: no supported input snapshot."
                    )
        return render_template("uncertainty_seat.html", **view)

    prefix = f"{pages.url_prefix}/sims"
    for rule, view_func in (
        ("", simulations),
        ("/<int:index>", simulation),
        ("/<int:index>/seat/<int:seat_id>", simulation_seat),
        ("/seat/<int:seat_id>", seat),
    ):
        bp.add_url_rule(prefix + rule, view_func=view_func)
