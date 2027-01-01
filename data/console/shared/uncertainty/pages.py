"""What tells one parliament's uncertainty pages from another's.

The pages share their routes (:mod:`console.shared.uncertainty.routes`) and
templates. Each parliament describes itself with an :class:`UncertaintyPages`, which the
templates get as ``pages`` and build every link from.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from console.shared.uncertainty.explorer_data import RawRun
from console.shared.uncertainty.run_data import RunRecord
from core.db import Database
from models.support.persistence import OutputScope


@dataclass(frozen=True)
class UncertaintyPages:
    """One parliament's uncertainty pages.

    ``get_db`` is a callable so the owning module can look its own global up at request
    time rather than binding it at import.

    Attributes:
        label: The parliament's name in headings and messages.
        url_prefix: URL of the hub, which every page's URL starts with.
        map_name: The map its model runs on.
        scope: Gives the model's stored runs on a map, from the map's id.
        hub: Endpoint of the overview page.
        runs: Blueprint holding the ``budget``, ``results`` and ``history`` endpoints.
        central_results: Reads a stored run's central projection.
        budget_groups: Lays out a run's error budget, one group a table.
        get_db: Returns the database handle.
        explorer: Blueprint holding the ``simulations``, ``simulation``,
            ``simulation_seat`` and ``seat`` endpoints, or None without them.
        raw_run: Opens a stored run's raw simulations, raising
            :class:`~models.support.monte_carlo.SimulationFileError` if the file is
            missing or is not that run's; None without an explorer.
        calibration: Endpoint of the calibration report, or None without one.
        validation: Endpoint of the validation report, or None without one.
        budget_template: The budget page, whose explanations differ.
        has_list_ballot: Whether seats are also won on a list ballot, which has its
            own votes, polls and error budget.
        keeps_runs_without_ranges: Whether a run that stored no simulation summary is
            shown, with only its central projection, rather than left out.
    """

    label: str
    url_prefix: str
    map_name: str
    scope: Callable[[int], OutputScope]
    hub: str
    runs: str
    central_results: Callable[[Database, int], dict[str, Any]]
    budget_groups: Callable[[RunRecord, dict[str, Any]], list[dict[str, Any]]]
    get_db: Callable[[], Database]
    explorer: str | None = None
    raw_run: Callable[[Database, RunRecord], RawRun] | None = None
    calibration: str | None = None
    validation: str | None = None
    budget_template: str = "uncertainty_budget.html"
    has_list_ballot: bool = False
    keeps_runs_without_ranges: bool = False
