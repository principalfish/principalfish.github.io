"""Holyrood's date-range model run, on the shared pages."""

from __future__ import annotations

import sys
from datetime import date, timedelta

from flask import Blueprint

from console.db import get_db
from console.holyrood.model import DAY_WINDOWS, HALF_LIVES
from console.paths import (
    EXPORT_ELECTION_SCRIPT,
    HOLYROOD_MODEL_SCRIPT,
    HOLYROOD_TREND_CACHE_JSON,
    REPO_ROOT,
)
from console.sections import HOLYROOD_MAP_NAME
from console.shared.model_job import ExportStep
from console.shared.range_run import (
    RangePace,
    RangeRunSpec,
    RangeSettings,
    register_range_routes,
)
from console.shared.runner import run_command
from core.db import Database
from models.holyrood.holyrood_uncertainty import (
    load_poll_sampling_config,
    settings_hash,
)
from models.holyrood.run_holyrood_uns_model import (
    BASELINE_ELECTION_NAME,
    load_holyrood_poll_average_config,
    load_holyrood_uncertainty_config,
)
from models.support.persistence import holyrood_uns_scope
from models.support.two_ballot import TWO_BALLOT_KERNEL_VERSION

bp = Blueprint("holyrood_range_run", __name__)


def first_holyrood_run(db: Database) -> date | None:
    """The day after the election the model swings from; None if that has no date."""
    baseline = db.get_election_by_name(BASELINE_ELECTION_NAME)
    if baseline is None or baseline.election_date is None:
        return None
    return baseline.election_date + timedelta(days=1)


HOLYROOD_RANGE = RangeRunSpec(
    section="holyrood",
    label="Holyrood",
    map_name=HOLYROOD_MAP_NAME,
    scope=holyrood_uns_scope,
    first_date=first_holyrood_run,
    election="Scottish Parliament election",
    settings=lambda: RangeSettings(
        settings_hash(load_holyrood_uncertainty_config(), load_poll_sampling_config()),
        TWO_BALLOT_KERNEL_VERSION,
        load_holyrood_poll_average_config(),
    ),
    script=HOLYROOD_MODEL_SCRIPT,
    pace=RangePace(fastest=1, slowest=3, limit=15),
    day_windows=DAY_WINDOWS,
    half_lives=HALF_LIVES,
    export=ExportStep(
        [sys.executable, str(EXPORT_ELECTION_SCRIPT)], EXPORT_ELECTION_SCRIPT
    ),
    export_heading="Static Data Export",
    export_help=(
        "Runs the full export, if every date worked. The model writes the Holyrood "
        "prediction files itself, even with this unticked."
    ),
    trends_file=str(HOLYROOD_TREND_CACHE_JSON.relative_to(REPO_ROOT)),
    latest_files=(
        "holyrood-prediction.json",
        "holyrood-prediction-meta.json",
        "holyrood-prediction-uncertainty.json",
    ),
    becomes_current="when the run ends",
    # Looked up per request, so a patched module global is honoured.
    get_db=lambda: get_db(),
    run_command=lambda command, *, timeout: run_command(command, timeout=timeout),
    form_note=(
        "A date fails if no constituency poll begun since the last election had ended "
        "by then."
    ),
    failure_note=(
        "The Holyrood prediction files are for the last date that worked, unless a "
        "later prediction is stored."
    ),
)
register_range_routes(bp, HOLYROOD_RANGE)
