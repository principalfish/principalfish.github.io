"""Westminster's uncertainty budgets, results and history, on the shared routes."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint

from console.db import get_db
from console.sections import WESTMINSTER_MAP_NAME
from console.shared.uncertainty.explorer_data import one_ballot_run
from console.shared.uncertainty.pages import UncertaintyPages
from console.shared.uncertainty.routes import register_run_routes
from console.shared.uncertainty.run_data import budget_groups, central_results
from models.support.persistence import westminster_uns_scope

bp = Blueprint("uncertainty_runs", __name__)

WESTMINSTER_UNCERTAINTY = UncertaintyPages(
    label="Westminster",
    url_prefix="/westminster/uncertainty",
    map_name=WESTMINSTER_MAP_NAME,
    scope=westminster_uns_scope,
    hub="uncertainty.uncertainty_hub",
    runs="uncertainty_runs",
    explorer="uncertainty_explorer",
    raw_run=lambda db, run: one_ballot_run(Path(db.config.simulations_path), run),
    calibration="uncertainty.uncertainty_calibration",
    validation="uncertainty.uncertainty_validation",
    central_results=central_results,
    budget_groups=budget_groups,
    # Looked up per request, so a patched module global is honoured.
    get_db=lambda: get_db(),
)
register_run_routes(bp, WESTMINSTER_UNCERTAINTY)
