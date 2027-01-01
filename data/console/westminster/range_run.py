"""Westminster's date-range model run, on the shared pages."""

from __future__ import annotations

import sys
from datetime import date, timedelta

from flask import Blueprint

from console.db import get_db
from console.paths import (
    EXPORT_ELECTION_SCRIPT,
    REPO_ROOT,
    UNS_MODEL_SCRIPT,
    UNS_TREND_CACHE_JSON,
)
from console.sections import WESTMINSTER_MAP_NAME
from console.shared.model_job import ExportStep
from console.shared.range_run import (
    RangePace,
    RangeRunSpec,
    RangeSettings,
    register_range_routes,
)
from console.shared.runner import run_command
from console.westminster.model import DAY_WINDOWS, HALF_LIVES
from models.support.monte_carlo import WESTMINSTER_KERNEL_VERSION, config_hash
from models.support.persistence import westminster_uns_scope
from models.support.uncertainty import load_uncertainty_config
from models.westminster.build_final_poll_errors import POLLING_DAYS
from models.westminster.run_uns_model import load_westminster_poll_average_config

bp = Blueprint("range_run", __name__)

# The first date the Westminster model can be run for: the day after the general
# election it swings from.
FIRST_WESTMINSTER_RUN: date = max(POLLING_DAYS) + timedelta(days=1)

WESTMINSTER_RANGE = RangeRunSpec(
    section="westminster",
    label="Westminster",
    map_name=WESTMINSTER_MAP_NAME,
    scope=westminster_uns_scope,
    first_date=lambda _db: FIRST_WESTMINSTER_RUN,
    election="general election",
    settings=lambda: RangeSettings(
        config_hash(load_uncertainty_config()),
        WESTMINSTER_KERNEL_VERSION,
        load_westminster_poll_average_config(),
    ),
    script=UNS_MODEL_SCRIPT,
    pace=RangePace(fastest=24, slowest=33, limit=120),
    day_windows=DAY_WINDOWS,
    half_lives=HALF_LIVES,
    # No --output-file, so that both simulation files are written together.
    export=ExportStep(
        [sys.executable, str(EXPORT_ELECTION_SCRIPT), "--current-simulation"],
        EXPORT_ELECTION_SCRIPT,
    ),
    export_heading="Simulation JSON Export",
    export_help=(
        "Refreshes the current simulation's data files, if every date worked."
    ),
    trends_file=str(UNS_TREND_CACHE_JSON.relative_to(REPO_ROOT)),
    latest_files=("model_output_trends_meta.json",),
    becomes_current="at the next export",
    # Looked up per request, so a patched module global is honoured.
    get_db=lambda: get_db(),
    run_command=lambda command, *, timeout: run_command(command, timeout=timeout),
)
register_range_routes(bp, WESTMINSTER_RANGE)
