"""Rerun a parliament's model over a range of dates: form -> preview -> run.

- **Preview** (GET ``<section>/model/range/preview``): counts what the run would
  overwrite and add, and warns where it would break the tracker line. It runs no
  model: the script's own ``--dry-run`` computes every date in full, so it takes as
  long as the real run. It is offered from the preview as a choice.
- **Run** (POST ``<section>/model/range/run/<token>``): runs the previewed range,
  which the token stands for, so the dates confirmed are the dates run. A run that
  writes needs the confirmation box ticked, and is asked about again if what it would
  do has changed since the preview.

Westminster and Holyrood each describe their model with a :class:`RangeRunSpec`, and
:func:`register_range_routes` adds the pages to their blueprint.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, request, url_for
from pydantic import ValidationError
from sqlalchemy import func, select
from werkzeug.wrappers import Response

from console.forms import DateRangeForm, DateRangeRunForm, FirstRunDate
from console.shared import jobs
from console.shared.model_job import (
    MODEL_TIMEOUT_SECONDS,
    CommandRunner,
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
from core.db import Database
from core.schema import Poll
from models.support.persistence import OutputScope
from models.support.poll_average import PollAverageConfig, PollAveraging
from models.support.trends import TrendIdentity, segment_id, stored_identities

# How many failed dates the result's summary names; the output lists every one.
MAX_FAILED_DATES_NAMED = 20
# How the model's error output says that the tracker's file was not rewritten.
TRENDS_NOT_WRITTEN = "Could not finalize trends"
_FAILED_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})\t", re.MULTILINE)


class RangePreviewError(Exception):
    """The range cannot be previewed: the map or the model's settings are missing."""


@dataclass(frozen=True, slots=True)
class RangePace:
    """How long a model takes, in seconds.

    Attributes:
        fastest: The least one date was measured to take.
        slowest: The most.
        limit: What the time limit allows a date: about four times as long, for a
            machine that is busy with something else.
    """

    fastest: int
    slowest: int
    limit: int

    def timeout_seconds(self, days: int) -> int:
        """The time limit of a run over ``days`` dates: the ordinary run's, and more."""
        return MODEL_TIMEOUT_SECONDS + days * self.limit


@dataclass(frozen=True, slots=True)
class RangeSettings:
    """What a run made now would be identified by on the poll tracker.

    Attributes:
        config_hash: Fingerprint of the error settings.
        kernel_version: The simulation's version.
        poll_average: The poll average settings.
    """

    config_hash: str
    kernel_version: str
    poll_average: PollAverageConfig


@dataclass(frozen=True)
class RangeRunSpec:
    """How one parliament's date-range pages are wired.

    ``get_db``, ``settings`` and ``run_command`` are callables so the owning module can
    look its own globals up at request time rather than binding them at import.

    Attributes:
        section: The section's slug, which its URLs start with.
        label: Its name.
        map_name: The map the model runs on.
        scope: Gives the model's stored runs on a map, from the map's id.
        first_date: The first date the model can be run for, or None if the database
            lacks the election it swings from.
        election: That kind of election, in words.
        settings: Reads the settings a run would use.
        script: The model's script.
        pace: How long a date takes.
        day_windows: The polling windows the form offers, in days.
        half_lives: The half-lives it offers, in days.
        export: The export a successful run can be followed by.
        export_heading: Heading of that export's output.
        export_help: What the export does.
        trends_file: The tracker's file, which every run rewrites.
        latest_files: The files beside it that a run also writes if its last date is
            the latest prediction.
        becomes_current: When such a run becomes the site's current prediction.
        get_db: Returns the database handle.
        run_command: Runs a command.
        form_note: Anything more to say on the form.
        failure_note: Anything more to say when some dates failed and others worked.
    """

    section: str
    label: str
    map_name: str
    scope: Callable[[int], OutputScope]
    first_date: Callable[[Database], date | None]
    election: str
    settings: Callable[[], RangeSettings]
    script: Path
    pace: RangePace
    day_windows: tuple[int, ...]
    half_lives: tuple[float, ...]
    export: ExportStep
    export_heading: str
    export_help: str
    trends_file: str
    latest_files: tuple[str, ...]
    becomes_current: str
    get_db: Callable[[], Database]
    run_command: CommandRunner
    form_note: str = ""
    failure_note: str = ""

    @property
    def preview_type(self) -> str:
        """The kind of cached preview these pages accept."""
        return f"{self.section}_range_run"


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
        pace: How long the model takes.
        overwritten: Dates in the range that have a stored prediction.
        newest_poll: The last day the newest stored poll was in the field, if any.
        past_newest_poll: Dates in the range after that day.
        tracker_break: The predictions that would break the tracker line, if any.
    """

    form: DateRangeForm
    pace: RangePace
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
            self.form.days * self.pace.fastest,
            self.form.days * self.pace.slowest,
        )

    @property
    def time_limit(self) -> str:
        """How long the run may take."""
        seconds = self.pace.timeout_seconds(self.form.days)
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
    stored: tuple[TrendIdentity, ...], form: DateRangeForm, settings: RangeSettings
) -> TrackerBreak | None:
    """Find the stored predictions outside the range made with other settings.

    A prediction counts if a run of its date with this range's settings would get
    another tracker identity, or if it has no uncertainty summary, which breaks the
    line too. One stored before identities were continues the line, so it does not.
    """

    def joins_up(run: TrendIdentity) -> bool:
        if not run.has_summary:
            return False
        averaging = PollAveraging.for_run(
            run.as_of,
            settings.poll_average,
            half_life_days=form.half_life_days,
            window_days=form.lookback_days,
        )
        return run.segment_id in (
            None,
            segment_id(
                settings.config_hash, settings.kernel_version, averaging.identity
            ),
        )

    other = [
        run.as_of
        for run in stored
        if not form.start_date <= run.as_of <= form.end_date
        and run.is_polled
        and not joins_up(run)
    ]
    return TrackerBreak(len(other), other[0], other[-1]) if other else None


def build_preview(
    db: Database, form: DateRangeForm, spec: RangeRunSpec
) -> RangePreview:
    """Work out what a run over the range would do, from the stored predictions.

    A range run computes every calendar date in it. Unlike the ordinary run it is
    neither held back to the newest poll nor limited to missing dates, and each date
    replaces whatever is stored for it.

    Raises:
        RangePreviewError: The map or the election the model swings from is missing,
            or stored predictions or the model's settings cannot be read.
    """
    election_map = db.get_map_by_name(spec.map_name)
    if election_map is None:
        raise RangePreviewError(f"Map not found: {spec.map_name}")
    if spec.first_date(db) is None:
        raise RangePreviewError(
            f"The {spec.election} the model swings from is not stored, or has no date"
        )
    try:
        stored = stored_identities(
            Path(db.config.database_path), spec.scope(election_map.id)
        )
        tracker_break = _tracker_break(stored, form, spec.settings())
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
        pace=spec.pace,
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


def model_command(script: Path, form: DateRangeForm, *, dry_run: bool) -> list[str]:
    """The command that runs the range. A flag left out is the model's own choice."""
    command = [
        sys.executable,
        str(script),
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
    result: subprocess.CompletedProcess[str],
    *,
    days: int,
    dry_run: bool,
    note: str = "",
) -> str | None:
    """Say which dates failed, from the list the model prints when some did.

    A date can fail after its prediction was committed, when only the raw simulations
    could not be written, so the summary does not promise that it kept the old one.

    Args:
        result: The model's run.
        days: How many dates it was given.
        dry_run: Whether it was a dry run.
        note: Anything more to say of a run that saved the dates that worked. Left
            out if none did.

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
    worked = days - len(failed)
    saved = f"{worked} worked and were saved" if worked else "None worked"
    outcome = (
        f"{worked} worked. It was a dry run, so nothing was written."
        if dry_run
        else f"{saved}. A failed date normally keeps the prediction it had, if any, "
        "unless its reason says it was committed. Nothing was exported."
    )
    if note and not dry_run and worked:
        outcome += f" {note}"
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


def register_range_routes(bp: Blueprint, spec: RangeRunSpec) -> None:
    """Add the form, preview and run routes to a blueprint.

    Args:
        bp: Blueprint to register on, whose name prefixes the endpoints.
        spec: The parliament's wiring.
    """

    def render_form() -> str:
        """The range form, holding whatever the query string gave."""
        automatic = RunFormOption("", "Automatic (from the model's settings)")
        return render_template(
            "range_run_form.html",
            spec=spec,
            blueprint=bp.name,
            form_values=request.args,
            lookback=RunFormField(
                "lookback_days",
                "--lookback-days",
                [automatic, *day_options(spec.day_windows)],
                required=False,
            ),
            half_life=RunFormField(
                "half_life_days",
                "--half-life-days",
                [automatic, *half_life_options(spec.half_lives)],
                required=False,
            ),
            earliest=spec.first_date(spec.get_db()),
            today=date.today(),
        )

    def render_preview(preview: RangePreview, token: str) -> str:
        return render_template(
            "range_run_preview.html",
            spec=spec,
            blueprint=bp.name,
            preview=preview,
            token=token,
        )

    def render_new_preview(preview: RangePreview) -> str:
        """Store ``preview`` under a fresh token and show it."""
        return render_preview(
            preview, store_preview({"type": spec.preview_type, "preview": preview})
        )

    def form() -> str:
        """GET form — The date-range form."""
        return render_form()

    def preview() -> str:
        """GET preview — What a run would do, without a model.

        Query parameters:
            start_date, end_date (YYYY-MM-DD): The range, both ends included.
            lookback_days (int, optional): Polling window for every date.
            half_life_days (float, optional): Half-life for every date. A blank window
                or half-life is left to the model's settings.

        Returns:
            The preview with the run buttons, or the form again with a flash when the
            range is refused or cannot be previewed.
        """
        fields = ("start_date", "end_date", "lookback_days", "half_life_days")
        db = spec.get_db()
        first_date = spec.first_date(db)
        try:
            range_form = DateRangeForm.model_validate(
                {name: request.args.get(name, "").strip() for name in fields},
                context=first_date and FirstRunDate(first_date, spec.election),
            )
            result = build_preview(db, range_form, spec)
        except ValidationError as exc:
            message = exc.errors()[0]["msg"].removeprefix("Value error, ")
            flash(f"Invalid date range: {message}")
            return render_form()
        except RangePreviewError as err:
            flash(f"Could not preview the range: {err}")
            return render_form()
        return render_new_preview(result)

    def run(token: str) -> str | Response:
        """POST run — Run the previewed range.

        Form parameters:
            dry_run (str): ``false`` writes; anything missing is a dry run.
            confirm_overwrite (checkbox): Required for a run that writes.
            export_when_done (checkbox): Export after a run in which every date worked.

        Returns:
            A 303 redirect to the run's job page; the preview again, with a flash, when
            the run is not confirmed or another run holds the console's run slot; a new
            preview to confirm when a run that writes would no longer do what was shown;
            or a redirect to the form when the token is unknown or the range can no
            longer be previewed.
        """
        form_endpoint = f"{bp.name}.form"
        cached = get_preview(token)
        if cached is None or cached.get("type") != spec.preview_type:
            flash(
                "That preview has expired, so nothing was run. Preview the dates again."
            )
            return redirect(url_for(form_endpoint), 303)
        shown: RangePreview = cached["preview"]
        try:
            choices = DateRangeRunForm.model_validate(request.form.to_dict())
        except ValidationError as exc:
            flash(f"Nothing was run. Invalid choice: {exc.errors()[0]['msg']}")
            return render_preview(shown, token)
        if not choices.dry_run and not choices.confirm_overwrite:
            flash("Nothing was run. Tick the box to confirm the overwrite first.")
            return render_preview(shown, token)
        if not choices.dry_run:
            # The page may have been open for hours, or another run refused this one a
            # moment ago and has since stored predictions of its own.
            try:
                current = build_preview(spec.get_db(), shown.form, spec)
            except RangePreviewError as err:
                flash(f"Nothing was run. Could not preview the range again: {err}")
                return redirect(url_for(form_endpoint, **_form_values(shown.form)), 303)
            if current != shown:
                pop_preview(token)
                flash(
                    "Nothing was run. What the run would do has changed since the "
                    "preview. Check the new figures below and confirm again."
                )
                return render_new_preview(current)

        range_form = shown.form
        dry_run = choices.dry_run
        work = model_then_export_work(
            section=spec.section,
            command=model_command(spec.script, range_form, dry_run=dry_run),
            run=spec.run_command,
            export=spec.export,
            export_when_done=choices.export_when_done,
            dry_run=dry_run,
            export_heading=spec.export_heading,
            timeout=spec.pace.timeout_seconds(range_form.days),
            describe_failure=lambda result: failed_dates_summary(
                result, days=range_form.days, dry_run=dry_run, note=spec.failure_note
            ),
        )
        try:
            job = jobs.start_job(
                label=(
                    f"{spec.label} model, {range_form.start_date} to "
                    f"{range_form.end_date}"
                ),
                section=spec.section,
                dry_run=dry_run,
                work=work,
                result_kind=jobs.KIND_MODEL,
                back_endpoint=f"{bp.name}.preview",
                back_label="Back to the preview",
                back_values=_form_values(range_form),
            )
        except jobs.JobBusyError as busy:
            jobs.flash_busy("Date range not run", busy)
            return render_preview(shown, token)
        pop_preview(token)
        return redirect(url_for("runs.run_detail", run_id=job.id), 303)

    prefix = f"/{spec.section}/model/range"
    bp.add_url_rule(prefix, endpoint="form", view_func=form)
    bp.add_url_rule(f"{prefix}/preview", endpoint="preview", view_func=preview)
    bp.add_url_rule(
        f"{prefix}/run/<token>", endpoint="run", view_func=run, methods=["POST"]
    )
