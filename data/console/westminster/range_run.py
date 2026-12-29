"""Rerun the Westminster model over a range of dates: form -> preview -> run.

- **Preview** (GET ``/westminster/model/range/preview``): counts what the run would
  overwrite and add, and warns where it would break the tracker line. It runs no
  model: the script's own ``--dry-run`` computes every date in full, so it takes as
  long as the real run. It is offered from the preview as a choice.
- **Run** (POST ``/westminster/model/range/run/<token>``): runs the previewed range,
  which the token stands for, so the dates confirmed are the dates run. A run that
  writes needs the confirmation box ticked, and is asked about again if what it would
  do has changed since the preview.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue
from pydantic import ValidationError
from sqlalchemy import func, select

from console.db import get_db
from console.forms import FIRST_WESTMINSTER_RUN, DateRangeForm, DateRangeRunForm
from console.paths import EXPORT_ELECTION_SCRIPT, UNS_MODEL_SCRIPT
from console.sections import WESTMINSTER_MAP_NAME
from console.shared import jobs
from console.shared.model_job import (
    MODEL_TIMEOUT_SECONDS,
    ExportStep,
    model_then_export_work,
)
from console.shared.preview import get_preview, pop_preview, store_preview
from console.shared.run_form import (
    RunFormField,
    RunFormOption,
    day_options,
    half_life_options,
)
from console.shared.runner import run_command
from console.westminster.model import DAY_WINDOWS, HALF_LIVES
from core.db import Database
from core.schema import Poll
from models.support.monte_carlo import WESTMINSTER_KERNEL_VERSION, config_hash
from models.support.persistence import westminster_uns_scope
from models.support.poll_average import PollAveraging
from models.support.trends import TrendIdentity, segment_id, stored_identities
from models.support.uncertainty import load_uncertainty_config
from models.westminster.run_uns_model import load_westminster_poll_average_config

bp = Blueprint("range_run", __name__)

PREVIEW_TYPE = "westminster_range_run"

# What one date was measured to take, and what the time limit allows it: about four
# times as long, for a machine that is busy with something else.
FASTEST_SECONDS_PER_DATE = 24
SLOWEST_SECONDS_PER_DATE = 33
LIMIT_SECONDS_PER_DATE = 120

# How many failed dates the result's summary names; the output lists every one.
MAX_FAILED_DATES_NAMED = 20
# How the model's error output says that the tracker's file was not rewritten.
TRENDS_NOT_WRITTEN = "Could not finalize trends"
_FAILED_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})\t", re.MULTILINE)


class RangePreviewError(Exception):
    """The range cannot be previewed: the map or the model's settings are missing."""


@dataclass(frozen=True, slots=True)
class TrackerBreak:
    """Stored predictions outside the range that the run's would not join up with.

    Attributes:
        count: How many there are.
        first: The earliest one's date.
        last: The latest one's date.
    """

    count: int
    first: date
    last: date


@dataclass(frozen=True, slots=True)
class RangePreview:
    """What a run over a range would do.

    Attributes:
        form: The validated range and settings.
        overwritten: Dates in the range that have a stored prediction.
        newest_poll: The last day the newest stored poll was in the field, if any.
        past_newest_poll: Dates in the range after that day.
        tracker_break: The predictions that would break the tracker line, if any.
    """

    form: DateRangeForm
    overwritten: int
    newest_poll: date | None
    past_newest_poll: int
    tracker_break: TrackerBreak | None

    @property
    def new(self) -> int:
        """Dates in the range with no stored prediction."""
        return self.form.days - self.overwritten

    @property
    def duration(self) -> str:
        """Roughly how long the run would take."""
        return duration_text(
            self.form.days * FASTEST_SECONDS_PER_DATE,
            self.form.days * SLOWEST_SECONDS_PER_DATE,
        )

    @property
    def time_limit(self) -> str:
        """How long the run may take."""
        seconds = range_timeout_seconds(self.form.days)
        return duration_text(seconds, seconds)

    @property
    def unbroken_range(self) -> tuple[date, date] | None:
        """The smallest range that would leave the tracker line whole."""
        if self.tracker_break is None:
            return None
        return (
            min(self.form.start_date, self.tracker_break.first),
            max(self.form.end_date, self.tracker_break.last),
        )


def range_timeout_seconds(days: int) -> int:
    """The time limit of a run over ``days`` dates: the ordinary run's, and more."""
    return MODEL_TIMEOUT_SECONDS + days * LIMIT_SECONDS_PER_DATE


def duration_text(shortest: int, longest: int) -> str:
    """A span of seconds in words: ``"about 12 to 17 minutes"``."""
    unit, size, digits = (
        ("hours", 3600, 1) if longest >= 2 * 3600 else ("minutes", 60, 0)
    )
    low, high = (f"{seconds / size:.{digits}f}" for seconds in (shortest, longest))
    if unit == "minutes" and high in ("0", "1"):
        return "about a minute"
    return f"about {high} {unit}" if low == high else f"about {low} to {high} {unit}"


def _tracker_break(
    stored: tuple[TrendIdentity, ...], form: DateRangeForm
) -> TrackerBreak | None:
    """Find the stored predictions outside the range made with other settings.

    A prediction counts if a run of its date with this range's settings would get
    another tracker identity, or if it has no uncertainty summary, which breaks the
    line too. One stored before identities were continues the line, so it does not.
    """
    uncertainty = config_hash(load_uncertainty_config())
    poll_average = load_westminster_poll_average_config()

    def joins_up(run: TrendIdentity) -> bool:
        if not run.has_summary:
            return False
        averaging = PollAveraging.for_run(
            run.as_of,
            poll_average,
            half_life_days=form.half_life_days,
            window_days=form.lookback_days,
        )
        return run.segment_id in (
            None,
            segment_id(uncertainty, WESTMINSTER_KERNEL_VERSION, averaging.identity),
        )

    other = [
        run.as_of
        for run in stored
        if not form.start_date <= run.as_of <= form.end_date
        and run.is_polled
        and not joins_up(run)
    ]
    return TrackerBreak(len(other), other[0], other[-1]) if other else None


def build_preview(db: Database, form: DateRangeForm) -> RangePreview:
    """Work out what a run over the range would do, from the stored predictions.

    A range run computes every calendar date in it. Unlike the ordinary run it is
    neither held back to the newest poll nor limited to missing dates, and each date
    replaces whatever is stored for it.

    Raises:
        RangePreviewError: The map is missing, or stored predictions or the model's
            settings cannot be read.
    """
    election_map = db.get_map_by_name(WESTMINSTER_MAP_NAME)
    if election_map is None:
        raise RangePreviewError(f"Map not found: {WESTMINSTER_MAP_NAME}")
    try:
        stored = stored_identities(
            Path(db.config.database_path), westminster_uns_scope(election_map.id)
        )
        tracker_break = _tracker_break(stored, form)
    except ValueError as err:
        raise RangePreviewError(str(err)) from err
    with db.session() as session:
        newest_poll = session.scalar(
            select(func.max(Poll.fieldwork_end)).where(Poll.map_id == election_map.id)
        )
    past_newest_poll = 0
    if newest_poll is not None:
        first_past = max(form.start_date, newest_poll + timedelta(days=1))
        past_newest_poll = max(0, (form.end_date - first_past).days + 1)
    return RangePreview(
        form=form,
        overwritten=len(
            {
                run.as_of
                for run in stored
                if form.start_date <= run.as_of <= form.end_date
            }
        ),
        newest_poll=newest_poll,
        past_newest_poll=past_newest_poll,
        tracker_break=tracker_break,
    )


def model_command(form: DateRangeForm, *, dry_run: bool) -> list[str]:
    """The command that runs the range. A flag left out is the model's own choice."""
    command = [
        sys.executable,
        str(UNS_MODEL_SCRIPT),
        "--start-date",
        form.start_date.isoformat(),
        "--end-date",
        form.end_date.isoformat(),
        "--continue-on-error",
        "--progress-every",
        "1",
    ]
    if form.lookback_days is not None:
        command.extend(["--lookback-days", str(form.lookback_days)])
    if form.half_life_days is not None:
        command.extend(["--half-life-days", str(form.half_life_days)])
    if dry_run:
        command.append("--dry-run")
    return command


def failed_dates_summary(
    result: subprocess.CompletedProcess[str], *, days: int, dry_run: bool
) -> str | None:
    """Say which dates failed, from the list the model prints when some did.

    A date can fail after its prediction was committed, when only the raw simulations
    could not be written, so the summary does not promise that it kept the old one.

    Returns:
        The summary, or None when the output lists no failed dates: the run then
        failed as a whole.
    """
    _, _, listed = result.stdout.rpartition("\nFAILURES\n")
    failed = _FAILED_DATE.findall(listed)
    if not failed:
        return None
    named = ", ".join(failed[:MAX_FAILED_DATES_NAMED])
    if len(failed) > MAX_FAILED_DATES_NAMED:
        named += f" and {len(failed) - MAX_FAILED_DATES_NAMED} more"
    worked = f"{days - len(failed)} worked"
    outcome = (
        f"{worked}. It was a dry run, so nothing was written."
        if dry_run
        else f"{worked} and were saved. A failed date normally keeps the prediction it "
        "had, if any, unless its reason says it was committed. Nothing was exported."
    )
    if TRENDS_NOT_WRITTEN in result.stderr:
        outcome += (
            " The poll tracker's file could not be rewritten either, so it is out of "
            "date: the end of the error output has the command that repairs it."
        )
    return (
        f"Failed dates: {len(failed)} of {days} ({named}). {outcome} "
        "The reasons are under FAILURES in the output below."
    )


def _form_values(form: DateRangeForm) -> dict[str, str]:
    """The query that previews this range again; an automatic choice is left out."""
    return {
        name: value.isoformat() if isinstance(value, date) else str(value)
        for name, value in form.model_dump(exclude_none=True).items()
    }


def _render_form() -> str:
    """The range form, holding whatever the query string gave."""
    automatic = RunFormOption("", "Automatic (from the model's settings)")
    return render_template(
        "range_run_form.html",
        form_values=request.args,
        lookback=RunFormField(
            "lookback_days",
            "--lookback-days",
            [automatic, *day_options(DAY_WINDOWS)],
            required=False,
        ),
        half_life=RunFormField(
            "half_life_days",
            "--half-life-days",
            [automatic, *half_life_options(HALF_LIVES)],
            required=False,
        ),
        earliest=FIRST_WESTMINSTER_RUN,
        today=date.today(),
    )


def _render_preview(preview: RangePreview, token: str) -> str:
    return render_template("range_run_preview.html", preview=preview, token=token)


def _render_new_preview(preview: RangePreview) -> str:
    """Store ``preview`` under a fresh token and show it."""
    return _render_preview(
        preview, store_preview({"type": PREVIEW_TYPE, "preview": preview})
    )


@bp.route("/westminster/model/range")
def form() -> str:
    """GET /westminster/model/range — The date-range form."""
    return _render_form()


@bp.route("/westminster/model/range/preview")
def preview() -> str:
    """GET /westminster/model/range/preview — What a run would do, without a model.

    Query parameters:
        start_date, end_date (YYYY-MM-DD): The range, both ends included.
        lookback_days (int, optional): Polling window for every date.
        half_life_days (float, optional): Half-life for every date. A blank window or
            half-life is left to the model's settings.

    Returns:
        The preview with the run buttons, or the form again with a flash when the
        range is refused or cannot be previewed.
    """
    fields = ("start_date", "end_date", "lookback_days", "half_life_days")
    try:
        range_form = DateRangeForm.model_validate(
            {name: request.args.get(name, "").strip() for name in fields}
        )
        result = build_preview(get_db(), range_form)
    except ValidationError as exc:
        message = exc.errors()[0]["msg"].removeprefix("Value error, ")
        flash(f"Invalid date range: {message}")
        return _render_form()
    except RangePreviewError as err:
        flash(f"Could not preview the range: {err}")
        return _render_form()
    return _render_new_preview(result)


@bp.route("/westminster/model/range/run/<token>", methods=["POST"])
def run(token: str) -> ResponseReturnValue:
    """POST /westminster/model/range/run/<token> — Run the previewed range.

    Form parameters:
        dry_run (str): ``false`` writes; anything missing is a dry run.
        confirm_overwrite (checkbox): Required for a run that writes.
        export_when_done (checkbox): Export after a run in which every date worked.

    Returns:
        A 303 redirect to the run's job page; the preview again, with a flash, when
        the run is not confirmed or another run holds the console's run slot; a new
        preview to confirm when a run that writes would no longer do what was shown;
        or a redirect to the form when the token is unknown or the range can no longer
        be previewed.
    """
    cached = get_preview(token)
    if cached is None or cached.get("type") != PREVIEW_TYPE:
        flash("That preview has expired, so nothing was run. Preview the dates again.")
        return redirect(url_for("range_run.form"), 303)
    shown: RangePreview = cached["preview"]
    try:
        choices = DateRangeRunForm.model_validate(request.form.to_dict())
    except ValidationError as exc:
        flash(f"Nothing was run. Invalid choice: {exc.errors()[0]['msg']}")
        return _render_preview(shown, token)
    if not choices.dry_run and not choices.confirm_overwrite:
        flash("Nothing was run. Tick the box to confirm the overwrite first.")
        return _render_preview(shown, token)
    if not choices.dry_run:
        # The page may have been open for hours, or another run refused this one a
        # moment ago and has since stored predictions of its own.
        try:
            current = build_preview(get_db(), shown.form)
        except RangePreviewError as err:
            flash(f"Nothing was run. Could not preview the range again: {err}")
            return redirect(url_for("range_run.form", **_form_values(shown.form)), 303)
        if current != shown:
            pop_preview(token)
            flash(
                "Nothing was run. What the run would do has changed since the preview. "
                "Check the new figures below and confirm again."
            )
            return _render_new_preview(current)

    range_form = shown.form
    dry_run = choices.dry_run
    work = model_then_export_work(
        section="westminster",
        command=model_command(range_form, dry_run=dry_run),
        run=run_command,
        # No --output-file, so that both simulation files are written together.
        export=ExportStep(
            [sys.executable, str(EXPORT_ELECTION_SCRIPT), "--current-simulation"],
            EXPORT_ELECTION_SCRIPT,
        ),
        export_when_done=choices.export_when_done,
        dry_run=dry_run,
        export_heading="Simulation JSON Export",
        timeout=range_timeout_seconds(range_form.days),
        describe_failure=lambda result: failed_dates_summary(
            result, days=range_form.days, dry_run=dry_run
        ),
    )
    try:
        job = jobs.start_job(
            label=f"Westminster model, {range_form.start_date} to {range_form.end_date}",
            section="westminster",
            dry_run=dry_run,
            work=work,
            result_kind=jobs.KIND_MODEL,
            back_endpoint="range_run.preview",
            back_label="Back to the preview",
            back_values=_form_values(range_form),
        )
    except jobs.JobBusyError as busy:
        jobs.flash_busy("Date range not run", busy)
        return _render_preview(shown, token)
    pop_preview(token)
    return redirect(url_for("runs.run_detail", run_id=job.id), 303)
