"""Westminster routes: Wikipedia poll sync and the UNS model run."""

from __future__ import annotations

import sys
from datetime import date
from typing import cast

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.typing import ResponseReturnValue
from pydantic import ValidationError
from sqlalchemy import select

from console.db import get_db
from console.forms import ModelRunForm
from console.paths import (
    EXPORT_ELECTION_SCRIPT,
    UNS_MODEL_SCRIPT,
)
from console.sections import WESTMINSTER_MAP_NAME
from console.shared import jobs
from console.shared.model_job import ExportStep, model_then_export_work
from console.shared.run_form import (
    EXPORT_CHECKBOX_NAME,
    RunForm,
    RunFormField,
    RunFormOption,
    day_options,
    days_field,
    dry_run_field,
    election_options,
    export_checkbox,
    half_life_options,
    name_options,
    output_csv_options,
    ticked,
)
from console.shared.runner import run_command
from console.westminster.outputs import register_outputs
from core.db import Database
from core.schema import Election, Map
from models.westminster.poll_average import averaging_for, load_poll_average_config

# The choices the run pages offer for a number of days and for the half-life.
DAY_WINDOWS = (0, 1, 3, 7, 14, 21, 30, 45, 60, 90, 120, 180, 365)
HALF_LIVES = (7.0, 14.0, 15.0, 21.0, 30.0, 45.0, 60.0, 90.0)

bp = Blueprint("westminster", __name__)
register_outputs(bp)


def _choices_for_model_form(db: Database) -> dict[str, object]:
    """Build the dropdown choices dict used to populate the model run form.

    Args:
        db: Active Database instance.

    Returns:
        Dict with keys: `map_names`, `election_options`, `as_of_days_back`,
        `since_days_back`, `half_life_days`, `output_csv_options`, `dry_run_options`.
    """
    maps = db.get_all_maps()

    with db.session() as session:
        election_rows = session.execute(
            select(Election, Map)
            .join(Map, Election.map_id == Map.id)
            .order_by(Election.year.desc(), Election.name.asc())
        ).all()

    today = date.today().isoformat()

    return {
        "map_names": [item.name for item in maps],
        "election_options": [
            {
                "name": election.name,
                "map_name": map_row.name,
                "label": f"{election.name} ({map_row.name}, {election.year})",
            }
            for election, map_row in election_rows
        ],
        "as_of_days_back": list(DAY_WINDOWS),
        "since_days_back": list(DAY_WINDOWS),
        "half_life_days": list(HALF_LIVES),
        "output_csv_options": [
            "",
            f"models/westminster/output/uns_{today}.csv",
            "models/westminster/output/uns_latest.csv",
        ],
        "dry_run_options": [
            {"value": "true", "label": "Yes (preview only)"},
            {"value": "false", "label": "No (write election + votes to DB)"},
        ],
    }


def _model_arg_explanations() -> list[dict[str, str]]:
    """Return human-readable explanations for each UNS model CLI argument.

    Returns:
        List of dicts with `flag` and `description` keys, one per model argument.
    """
    return [
        {
            "flag": "--map-name",
            "description": "Constituency map used for both polls and the projected election.",
        },
        {
            "flag": "--baseline-election-name",
            "description": "Election that provides the seat-level baseline vote totals before applying swing.",
        },
        {
            "flag": "--as-of-days-back",
            "description": "Cut-off offset from today in days (0 = today).",
        },
        {
            "flag": "--since-days-back",
            "description": "How many days back from today to include polls from (window start). Automatic is four times the half-life used, and at least 21 days, worked out for each date from poll_average_config.json.",
        },
        {
            "flag": "--half-life-days",
            "description": "Time-decay half-life for poll weighting. Lower values favor more recent polls. Automatic takes it from poll_average_config.json, which shortens it as a known polling day approaches; a value here is used for every date, and an automatic window follows it.",
        },
        {
            "flag": "--output-csv",
            "description": "Optional file path to write seat projections and regional swing CSV outputs.",
        },
        {
            "flag": "--dry-run",
            "description": "When enabled, runs the model without inserting a new election or votes.",
        },
    ]


def _automatic_options() -> tuple[RunFormOption, RunFormOption]:
    """The window and half-life choices that leave the value to the model's settings.

    Their labels give the values for a run dated today.
    """
    half_life, window = averaging_for(date.today(), load_poll_average_config())
    return (
        RunFormOption("", f"Automatic ({window} days today)"),
        RunFormOption("", f"Automatic ({half_life:.1f} days today)"),
    )


def _model_run_form(choices: dict[str, object]) -> RunForm:
    """Describe the UNS model run form's fields from the dropdown choices."""
    automatic_window, automatic_half_life = _automatic_options()
    windows = day_options(cast("list[int]", choices["since_days_back"]))
    half_lives = half_life_options(cast("list[float]", choices["half_life_days"]))
    return RunForm(
        title="Run UNS Model",
        action_endpoint="westminster.model_run_execute",
        export_heading="Simulation JSON Export",
        fields=[
            RunFormField(
                "map_name",
                "--map-name",
                name_options(cast("list[str]", choices["map_names"])),
            ),
            RunFormField(
                "baseline_election_name",
                "--baseline-election-name",
                election_options(choices),
            ),
            days_field("as_of_days_back", "--as-of-days-back", choices),
            RunFormField(
                "since_days_back",
                "--since-days-back",
                [automatic_window, *windows],
                required=False,
            ),
            RunFormField(
                "half_life_days",
                "--half-life-days",
                [automatic_half_life, *half_lives],
                required=False,
            ),
            RunFormField(
                "output_csv",
                "--output-csv",
                output_csv_options(cast("list[str]", choices["output_csv_options"])),
                required=False,
            ),
            dry_run_field(choices),
        ],
        checkboxes=[export_checkbox()],
    )


@bp.route("/westminster/model", methods=["GET"])
def model_run_form() -> str:
    """GET /westminster/model — Render the UNS model run form with default values."""
    db = get_db()
    choices = _choices_for_model_form(db)
    return render_template(
        "model_run.html",
        run_form=_model_run_form(choices),
        choices=choices,
        explanations=_model_arg_explanations(),
        form_values={
            "map_name": WESTMINSTER_MAP_NAME,
            "baseline_election_name": "2024 General Election",
            "as_of_days_back": "0",
            "since_days_back": "",
            "half_life_days": "",
            "output_csv": "",
            "dry_run": "true",
            EXPORT_CHECKBOX_NAME: "on",
        },
        run_result=None,
    )


@bp.route("/westminster/model", methods=["POST"])
def model_run_execute() -> ResponseReturnValue:
    """POST /westminster/model — Run the UNS model, then export if asked.

    Validates the form first, then runs run_uns_model.py as a background job.

    Form parameters (required unless marked optional):
        map_name (str): Name of the constituency map.
        baseline_election_name (str): Name of the election providing seat-level baseline votes.
        as_of_days_back (int, >=0): Poll cut-off offset from today in days.
        since_days_back (int, >=as_of_days_back, optional): How far back in days to
            include polls from. Blank leaves the window to the model's settings.
        half_life_days (float, >0, optional): Time-decay half-life for poll weighting.
            Blank leaves it to the model's settings.
        output_csv (str, optional): File path for seat-projection CSV output.
        dry_run (str): 'true' to preview without writing to DB; 'false' to commit.
        export_when_done (checkbox): With 'on', a successful non-dry run is followed
            by the simulation export; unticked, the model runs alone. A dry run
            never exports.

    Returns:
        A 303 redirect to the run's job page (``/runs/<job id>``), which shows the
        run output; the form again, with a flash, on a validation error or when
        another run holds the console's run slot.
    """
    raw_form = {key: (val or "").strip() for key, val in request.form.items()}
    form_values = {
        "map_name": raw_form.get("map_name", ""),
        "baseline_election_name": raw_form.get("baseline_election_name", ""),
        "as_of_days_back": raw_form.get("as_of_days_back", ""),
        "since_days_back": raw_form.get("since_days_back", ""),
        "half_life_days": raw_form.get("half_life_days", ""),
        "output_csv": raw_form.get("output_csv", ""),
        "dry_run": raw_form.get("dry_run", "true"),
        **ticked(raw_form, EXPORT_CHECKBOX_NAME),
    }

    db = get_db()
    choices = _choices_for_model_form(db)

    try:
        form = ModelRunForm.model_validate(raw_form)
    except ValidationError as exc:
        flash(f"Invalid model argument value: {exc.errors()[0]['msg']}")
        return render_template(
            "model_run.html",
            run_form=_model_run_form(choices),
            choices=choices,
            explanations=_model_arg_explanations(),
            form_values=form_values,
            run_result=None,
        )

    command = [
        sys.executable,
        str(UNS_MODEL_SCRIPT),
        "--map-name",
        form.map_name,
        "--baseline-election-name",
        form.baseline_election_name,
        "--as-of-days-back",
        str(form.as_of_days_back),
    ]
    # A flag is a fixed value for every date, so a blank choice must leave it out.
    if form.since_days_back is not None:
        command.extend(["--since-days-back", str(form.since_days_back)])
    if form.half_life_days is not None:
        command.extend(["--half-life-days", str(form.half_life_days)])
    if form.output_csv:
        command.extend(["--output-csv", form.output_csv])
    if form.dry_run:
        command.append("--dry-run")

    export_when_done = form.export_when_done
    dry_run = form.dry_run
    export_heading = _model_run_form(choices).export_heading

    export_command = [
        sys.executable,
        str(EXPORT_ELECTION_SCRIPT),
        # No --output-file: that writes only the simulation file, leaving
        # prediction-uncertainty.json with another run's uncertaintyId, and the map
        # page then hides the uncertainty view. The default path writes both.
        "--current-simulation",
    ]
    work = model_then_export_work(
        section="westminster",
        command=command,
        run=run_command,
        export=ExportStep(export_command, EXPORT_ELECTION_SCRIPT),
        export_when_done=export_when_done,
        dry_run=dry_run,
        export_heading=export_heading,
    )

    try:
        job = jobs.start_job(
            label="Westminster model run",
            section="westminster",
            dry_run=dry_run,
            work=work,
            result_kind=jobs.KIND_MODEL,
            back_endpoint="westminster.model_run_form",
            back_label="Back to the model form",
        )
    except jobs.JobBusyError as busy:
        jobs.flash_busy("Westminster model not run", busy)
        return render_template(
            "model_run.html",
            run_form=_model_run_form(choices),
            choices=choices,
            explanations=_model_arg_explanations(),
            form_values=form_values,
            run_result=None,
        )
    return redirect(url_for("runs.run_detail", run_id=job.id), 303)
