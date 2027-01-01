"""The console's date-range model run: form, preview, confirmation and job.

The preview is checked against what the real runner does to the same temporary
database. The run's subprocess is always faked.
"""

from __future__ import annotations

import html
import re
import shlex
import subprocess
import sys
import traceback
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from flask import Flask, Response
from sqlalchemy import select, text

from console.forms import DateRangeForm
from console.paths import (
    EXPORT_ELECTION_SCRIPT,
    REPO_ROOT,
    UNS_MODEL_SCRIPT,
    UNS_TREND_CACHE_JSON,
)
from console.sections import WESTMINSTER_MAP_NAME
from console.shared.model_job import MODEL_TIMEOUT_SECONDS
from console.shared.range_run import (
    RangePreview,
    TrackerBreak,
    build_preview as build_shared_preview,
    duration_text,
    failed_dates_summary,
    model_command,
)
from console.westminster import range_run
from console.westminster.range_run import FIRST_WESTMINSTER_RUN, WESTMINSTER_RANGE
from core.db import Database
from core.schema import Election, ElectionType
from models.support import trends
from models.support.history import HistoryRecomputationError
from models.support.io import OutputPublicationError
from models.support.persistence import output_dates, westminster_uns_scope
from models.support.uncertainty import load_uncertainty_config
from models.westminster import run_uns_model
from models.westminster.run_uns_model import load_westminster_poll_average_config
from tests.console_fixtures import (
    RecordingRunner,
    flashes,
    flashes_on_page,
    forbid_call,
)
from tests.job_fixtures import job_holding_the_slot
from tests.uk_fixtures import WestminsterWorld, add_poll_with_rows

FORM = "/westminster/model/range"
PREVIEW = f"{FORM}/preview"
RANGE = {"start_date": "2025-03-01", "end_date": "2025-03-04"}
CONFIRMED = {"dry_run": "false", "confirm_overwrite": "on"}
SETTINGS = replace(load_uncertainty_config(), simulations=20, chunk_size=20)


@pytest.fixture(autouse=True)
def _temporary_database_only(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read ``db``, keep the runner's files in ``tmp_path``, and start no process."""
    monkeypatch.setattr("console.westminster.range_run.get_db", lambda: db)
    monkeypatch.setattr(run_uns_model, "TREND_CACHE_JSON", tmp_path / "trends.json")
    monkeypatch.setattr(run_uns_model, "TREND_CACHE_META_JSON", tmp_path / "meta.json")
    monkeypatch.setenv("SIMULATIONS_PATH", str(tmp_path / "draws.npz"))
    monkeypatch.setattr(run_uns_model, "load_uncertainty_config", lambda: SETTINGS)
    monkeypatch.setattr(range_run, "load_uncertainty_config", lambda: SETTINGS)
    forbid_call(
        monkeypatch, "console.westminster.range_run.run_command", "recording_runner"
    )


@pytest.fixture()
def recording_runner(monkeypatch: pytest.MonkeyPatch) -> RecordingRunner:
    runner = RecordingRunner()
    monkeypatch.setattr("console.westminster.range_run.run_command", runner)
    return runner


@pytest.fixture()
def polled(db: Database, westminster_world: WestminsterWorld) -> WestminsterWorld:
    """A world with two polls, the newest in the field until 2025-03-03."""
    add_poll_with_rows(
        db,
        map_id=westminster_world.map_id,
        pollster_identifier="test",
        fieldwork_end=date(2025, 2, 20),
        national={
            westminster_world.party_ids["Labour"]: 55.0,
            westminster_world.party_ids["Conservative"]: 45.0,
        },
    )
    add_poll_with_rows(
        db,
        map_id=westminster_world.map_id,
        pollster_identifier="test",
        fieldwork_end=date(2025, 3, 3),
        national={
            westminster_world.party_ids["Labour"]: 50.0,
            westminster_world.party_ids["Conservative"]: 50.0,
        },
    )
    return westminster_world


def _run_model(
    db: Database, monkeypatch: pytest.MonkeyPatch, start: str, end: str, *extra: str
) -> None:
    """Run the real model over a range of the temporary database, in this process."""
    argv = ["run_uns_model.py", "--start-date", start, "--end-date", end, *extra]
    monkeypatch.setattr(sys, "argv", argv)
    run_uns_model.main(db_factory=lambda: db)


def _dates(db: Database, world: WestminsterWorld) -> set[date]:
    return output_dates(
        Path(db.config.database_path), westminster_uns_scope(world.map_id)
    )


def _form(start: str, end: str, **extra: Any) -> DateRangeForm:
    return DateRangeForm.model_validate({"start_date": start, "end_date": end, **extra})


def build_preview(db: Database, form: DateRangeForm) -> RangePreview:
    return build_shared_preview(db, form, WESTMINSTER_RANGE)


def _open_preview(app: Flask, **query: str) -> tuple[str, str]:
    """The preview page of :data:`RANGE` and the URL its run forms post to."""
    body = (
        app.test_client()
        .get(PREVIEW, query_string=RANGE | query)
        .get_data(as_text=True)
    )
    targets = set(re.findall(rf'action="({FORM}/run/[0-9a-f]+)"', body))
    assert len(targets) == 1
    return body, targets.pop()


def _row(body: str, label: str) -> str:
    match = re.search(rf'<th scope="row">{label}</th><td>(.*?)</td>', body)
    assert match is not None, f"no {label} row"
    return html.unescape(match.group(1))


def _words(body: str) -> str:
    """The page's text with its tags removed and its white space joined up."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", body)).split())


def _run_in_process(
    db: Database, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> list[Sequence[str]]:
    """Stand the real runner in for the console's process; return the commands run."""
    calls: list[Sequence[str]] = []

    def run(
        command: Sequence[str], *, timeout: int
    ) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        monkeypatch.setattr(sys, "argv", list(command[1:]))
        capsys.readouterr()
        code, error = 0, ""
        try:
            run_uns_model.main(db_factory=lambda: db)
        except (HistoryRecomputationError, OutputPublicationError) as err:
            # What the interpreter does with it: a traceback and exit code 1.
            code, error = 1, "".join(traceback.format_exception(err))
        return subprocess.CompletedProcess(
            command, code, capsys.readouterr().out, error
        )

    monkeypatch.setattr(range_run, "run_command", run)
    return calls


def _change_summary(db: Database, day: str, change: str) -> None:
    """Rewrite the stored summary of a day's run with an SQL expression."""
    with db.session() as session:
        session.execute(
            text(
                f"UPDATE model_uncertainty SET national_json = {change} "
                "WHERE election_id = (SELECT id FROM elections WHERE name = :name)"
            ),
            {"name": f"UNS {day}"},
        )
        session.commit()


def _post(app: Flask, url: str, data: dict[str, str]) -> Response:
    return app.test_client().post(url, data=data)


class TestForm:
    def test_the_section_links_to_it(self, seeded_app: Flask) -> None:
        body = seeded_app.test_client().get("/westminster").get_data(as_text=True)

        assert f'href="{FORM}">Run date range</a>' in body

    def test_window_and_half_life_start_automatic(self, app: Flask) -> None:
        body = app.test_client().get(FORM).get_data(as_text=True)

        for name in ("lookback_days", "half_life_days"):
            block = body.split(f'<select name="{name}"')[1].split("</select>")[0]
            assert block.split("<option ")[1].startswith('value="" ')
            # The browser picks the first choice when none is marked.
            assert "selected" not in block.split("<option ", 2)[2]

    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            (
                {"end_date": "2025-02-28"},
                "--end-date must be on or after --start-date",
            ),
            (
                {"end_date": (date.today() + timedelta(days=2)).isoformat()},
                "The end date can't be in the future",
            ),
            ({"start_date": ""}, "Enter the start date as YYYY-MM-DD"),
            ({"start_date": "2025-02-30"}, "Enter the start date as YYYY-MM-DD"),
            ({"end_date": "1741000000"}, "Enter the end date as YYYY-MM-DD"),
            ({"end_date": "20250304"}, "Enter the end date as YYYY-MM-DD"),
            ({"end_date": "2025-W10-2"}, "Enter the end date as YYYY-MM-DD"),
            (
                {"lookback_days": "-1"},
                "Input should be greater than or equal to 0",
            ),
            ({"half_life_days": "0"}, "Input should be greater than 0"),
            (
                {"half_life_days": "inf"},
                "--half-life-days must be greater than zero and finite",
            ),
            (
                {"start_date": "2024-07-04"},
                (
                    "The start date can't be before 2024-07-05, the day after the "
                    "general election the model swings from"
                ),
            ),
        ],
    )
    def test_a_bad_range_is_refused_and_keeps_what_was_typed(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        changes: dict[str, str],
        message: str,
    ) -> None:
        query = RANGE | changes
        body = app.test_client().get(PREVIEW, query_string=query).get_data(as_text=True)

        assert flashes_on_page(body) == [f"Invalid date range: {message}"]
        assert "/range/run/" not in body
        assert f'name="start_date" value="{query["start_date"]}"' in body
        assert f'name="end_date" value="{query["end_date"]}"' in body

    def test_today_is_accepted(self) -> None:
        today = date.today().isoformat()

        assert _form(today, today).days == 1

    def test_the_day_after_the_election_is_accepted(self) -> None:
        assert _form("2024-07-05", "2024-07-05").days == 1

    def test_a_missing_map_is_reported(self, app: Flask) -> None:
        body = app.test_client().get(PREVIEW, query_string=RANGE).get_data(as_text=True)

        assert flashes_on_page(body) == [
            f"Could not preview the range: Map not found: {WESTMINSTER_MAP_NAME}"
        ]


class TestPreviewCounts:
    def test_counts_match_what_the_model_then_does(
        self,
        app: Flask,
        db: Database,
        polled: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # Stored: two dates of the range (one twice over, under a suffixed name),
        # and one on each side of it.
        for day in ("2025-02-27", "2025-03-02", "2025-03-03", "2025-03-06"):
            _run_model(db, monkeypatch, day, day)
        db.add_election(
            polled.map_id,
            2025,
            "UNS 2025-03-02 rerun",
            ElectionType.model_uns,
            election_date=date(2025, 3, 2),
        )
        stored = _dates(db, polled)
        capsys.readouterr()

        body, _ = _open_preview(app)

        assert _row(body, "Dates to run") == "4"
        assert _row(body, "Stored predictions overwritten") == "2"
        assert _row(body, "New predictions") == "2"
        trends_file = UNS_TREND_CACHE_JSON.relative_to(REPO_ROOT)
        assert (
            "This overwrites 2 stored predictions and adds 2 new, and rewrites the "
            f"tracked file {trends_file}, and model_output_trends_meta.json beside it "
            "if the last date that works is the latest prediction."
        ) in _words(body)
        _run_model(
            db,
            monkeypatch,
            *RANGE.values(),
            "--continue-on-error",
            "--progress-every",
            "1",
        )

        # Every date in the range was computed, the one past the newest poll too.
        computed = {
            date.fromisoformat(day)
            for day in re.findall(
                r"^PROGRESS .* as_of=(\S+)", capsys.readouterr().out, re.MULTILINE
            )
        }
        assert computed == {date(2025, 3, day) for day in (1, 2, 3, 4)}
        assert len(computed & stored) == 2
        assert len(computed - stored) == 2
        # Both runs of 2 March went, and nothing outside the range did.
        with db.session() as session:
            names = session.scalars(
                select(Election.name).where(Election.type == ElectionType.model_uns)
            ).all()
        assert sorted(names) == [
            "UNS 2025-02-27",
            "UNS 2025-03-01",
            "UNS 2025-03-02",
            "UNS 2025-03-03",
            "UNS 2025-03-04",
            "UNS 2025-03-06",
        ]

    def test_it_runs_no_model_and_writes_nothing(
        self,
        app: Flask,
        db: Database,
        polled: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        _run_model(db, monkeypatch, "2025-03-02", "2025-03-02")
        forbid_call(
            monkeypatch, "models.westminster.run_uns_model.run_simulation", "nothing"
        )
        forbid_call(monkeypatch, "console.shared.range_run.jobs.start_job", "-")

        def files() -> dict[str, bytes]:
            return {
                str(path): path.read_bytes()
                for path in tmp_path.rglob("*")
                if path.is_file()
            }

        before = files()

        _open_preview(app)

        assert files() == before

    def test_dates_after_the_newest_poll_are_pointed_out(
        self, app: Flask, polled: WestminsterWorld
    ) -> None:
        body, _ = _open_preview(app)
        assert "1 date in this range is after the newest poll (2025-03-03)." in _words(
            body
        )

        body, _ = _open_preview(app, end_date="2025-03-03")
        assert "newest poll" not in body

    def test_a_range_wholly_after_the_newest_poll(
        self, db: Database, polled: WestminsterWorld
    ) -> None:
        preview = build_preview(db, _form("2025-04-01", "2025-04-03"))

        assert preview.past_newest_poll == 3

    def test_no_polls_at_all(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        preview = build_preview(db, _form(*RANGE.values()))

        assert (preview.newest_poll, preview.past_newest_poll) == (None, 0)


class TestTrackerBreak:
    """The warning compares identities with the ones a real run stores."""

    @pytest.fixture(autouse=True)
    def _stored(
        self, db: Database, polled: WestminsterWorld, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _run_model(db, monkeypatch, "2025-02-26", "2025-03-06")

    def test_none_when_the_settings_are_the_same(
        self, app: Flask, db: Database
    ) -> None:
        assert build_preview(db, _form(*RANGE.values())).tracker_break is None
        assert "tracker's line" not in _open_preview(app)[0]

    def test_predictions_outside_with_other_settings_are_counted(
        self, app: Flask, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        changed = replace(SETTINGS, regional_spread_kept=0.5)
        monkeypatch.setattr(range_run, "load_uncertainty_config", lambda: changed)

        preview = build_preview(db, _form(*RANGE.values()))

        assert preview.tracker_break == TrackerBreak(
            5, date(2025, 2, 26), date(2025, 3, 6)
        )
        body, _ = _open_preview(app)
        text = _words(body)
        assert "line will break where the settings change" in text
        assert "5 stored predictions outside this range" in text
        assert "run 2025-02-26 to 2025-03-06." in text

    def test_none_when_the_range_covers_all_of_them(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        changed = replace(SETTINGS, regional_spread_kept=0.5)
        monkeypatch.setattr(range_run, "load_uncertainty_config", lambda: changed)

        preview = build_preview(db, _form("2025-02-26", "2025-03-06"))

        assert preview.tracker_break is None

    def test_averaging_settings_count_too(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The same rule asked for by number is the same line; another is not.
        same = _form(*RANGE.values(), half_life_days="15.0", lookback_days="60")
        assert build_preview(db, same).tracker_break is None

        for other in ({"half_life_days": "30.0"}, {"lookback_days": "30"}):
            preview = build_preview(db, _form(*RANGE.values(), **other))
            assert preview.tracker_break is not None
            assert preview.tracker_break.count == 5
            _run_model(
                db,
                monkeypatch,
                "2025-02-26",
                "2025-03-06",
                *(
                    part
                    for name, value in other.items()
                    for part in (f"--{name.replace('_', '-')}", value)
                ),
            )
            again = build_preview(db, _form(*RANGE.values(), **other))
            assert again.tracker_break is None

    def test_a_polling_day_changes_only_the_dates_near_it(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Dates from 2025-03-05 are within 42 days of it, so get a shorter half-life.
        near = replace(
            load_westminster_poll_average_config(), polling_day=date(2025, 4, 15)
        )
        monkeypatch.setattr(
            range_run, "load_westminster_poll_average_config", lambda: near
        )

        preview = build_preview(db, _form(*RANGE.values()))

        assert preview.tracker_break == TrackerBreak(
            2, date(2025, 3, 5), date(2025, 3, 6)
        )
        # The break is on one side only, so the range grows on that side only.
        assert preview.unbroken_range == (date(2025, 3, 1), date(2025, 3, 6))

    def test_a_prediction_without_ranges_breaks_the_line(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _run_model(db, monkeypatch, "2025-03-06", "2025-03-06", "--no-uncertainty")

        preview = build_preview(db, _form(*RANGE.values()))

        assert preview.tracker_break == TrackerBreak(
            1, date(2025, 3, 6), date(2025, 3, 6)
        )

    def test_one_stored_before_identities_does_not(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        changed = replace(SETTINGS, regional_spread_kept=0.5)
        monkeypatch.setattr(range_run, "load_uncertainty_config", lambda: changed)
        _change_summary(db, "2025-03-06", "json_remove(national_json, '$.config_hash')")

        preview = build_preview(db, _form(*RANGE.values()))

        assert preview.tracker_break == TrackerBreak(
            4, date(2025, 2, 26), date(2025, 3, 5)
        )

    def test_an_unreadable_summary_is_reported_and_offers_no_run(
        self, app: Flask, db: Database
    ) -> None:
        _change_summary(db, "2025-03-06", "'not json'")

        body = app.test_client().get(PREVIEW, query_string=RANGE).get_data(as_text=True)

        [message] = flashes_on_page(body)
        assert message.startswith("Could not preview the range: ")
        assert "national_json is not valid JSON" in message
        assert "/range/run/" not in body

    def test_one_with_no_polls_behind_it_does_not(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Made with other settings, but the tracker never joins its line to it.
        _run_model(
            db, monkeypatch, "2025-01-05", "2025-01-05", "--half-life-days", "30"
        )

        assert build_preview(db, _form(*RANGE.values())).tracker_break is None


class TestRun:
    def test_the_command_is_the_documented_one(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
    ) -> None:
        _, url = _open_preview(app)

        response = _post(app, url, CONFIRMED)

        assert response.status_code == 303
        assert recording_runner.calls == [
            (
                sys.executable,
                str(UNS_MODEL_SCRIPT),
                "--start-date",
                "2025-03-01",
                "--end-date",
                "2025-03-04",
                "--continue-on-error",
                "--progress-every",
                "1",
            )
        ]
        assert recording_runner.timeouts == [MODEL_TIMEOUT_SECONDS + 4 * 120]

    def test_the_script_understands_the_command(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        form = _form(*RANGE.values(), lookback_days="30", half_life_days="7.0")
        command = model_command(UNS_MODEL_SCRIPT, form, dry_run=True)
        monkeypatch.setattr(sys, "argv", command[1:])

        args = run_uns_model.parse_args()

        assert (args.start_date, args.end_date) == ("2025-03-01", "2025-03-04")
        assert (args.lookback_days, args.half_life_days) == (30, 7.0)
        assert args.continue_on_error and args.dry_run
        # The preview counts this map's predictions, and the command names no map.
        assert args.map_name == WESTMINSTER_MAP_NAME

    def test_a_window_of_zero_days_is_passed_on(self) -> None:
        form = _form(*RANGE.values(), lookback_days="0")

        command = model_command(UNS_MODEL_SCRIPT, form, dry_run=False)

        assert command[-2:] == ["--lookback-days", "0"]

    def test_the_range_run_is_the_one_previewed(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
    ) -> None:
        body, url = _open_preview(app, half_life_days="30.0")
        assert "stored predictions from 2025-03-01 to 2025-03-04" in _words(body)

        _post(
            app,
            url,
            CONFIRMED | {"start_date": "2024-07-05", "end_date": "2025-12-01"},
        )

        [command] = recording_runner.calls
        assert command[3] == "2025-03-01"
        assert command[5] == "2025-03-04"
        assert command[-2:] == ("--half-life-days", "30.0")

    @pytest.mark.parametrize(
        "data",
        [
            {"dry_run": "false"},
            {"dry_run": "false", "confirm_overwrite": ""},
            {"dry_run": "false", "confirm_overwrite": "off"},
            {"dry_run": "maybe", "confirm_overwrite": "on"},
        ],
    )
    def test_an_unconfirmed_run_starts_nothing(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
        data: dict[str, str],
    ) -> None:
        _, url = _open_preview(app)

        response = _post(app, url, data)

        assert response.status_code == 200
        [message] = flashes_on_page(response.get_data(as_text=True))
        assert message.startswith("Nothing was run.")
        assert recording_runner.calls == []
        # The same preview is still there to confirm.
        assert url in response.get_data(as_text=True)
        assert _post(app, url, CONFIRMED).status_code == 303

    def test_a_preview_runs_once_and_an_unknown_one_not_at_all(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
    ) -> None:
        _, url = _open_preview(app)
        _post(app, url, CONFIRMED)

        for stale in (url, f"{FORM}/run/unknown"):
            client = app.test_client()
            response = client.post(stale, data=CONFIRMED)
            assert response.headers["Location"] == FORM
            [message] = flashes(client, response)
            assert message.startswith("That preview has expired")
        assert len(recording_runner.calls) == 1

    @pytest.mark.parametrize("data", [{"dry_run": "true"}, {}])
    def test_a_dry_run_needs_no_confirmation_and_never_exports(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
        data: dict[str, str],
    ) -> None:
        _, url = _open_preview(app)

        response = _post(app, url, data | {"export_when_done": "on"})

        [command] = recording_runner.calls
        assert command[-1] == "--dry-run"
        page = (
            app.test_client().get(response.headers["Location"]).get_data(as_text=True)
        )
        assert "<strong>Dry run:</strong> yes" in page
        back = re.search(r'href="([^"]*/range/preview[^"]*)">Back to the preview', page)
        assert back is not None
        again = (
            app.test_client().get(html.unescape(back.group(1))).get_data(as_text=True)
        )
        assert "Preview: 2025-03-01 to 2025-03-04" in again

    def test_the_export_is_a_separate_unticked_choice(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
    ) -> None:
        body, url = _open_preview(app)
        assert '<input type="checkbox" name="export_when_done">' in body

        _post(app, url, CONFIRMED | {"export_when_done": "on"})

        assert recording_runner.calls[1:] == [
            (sys.executable, str(EXPORT_ELECTION_SCRIPT), "--current-simulation")
        ]

    def test_a_busy_run_slot_is_reported(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        recording_runner: RecordingRunner,
    ) -> None:
        _, url = _open_preview(app)

        with job_holding_the_slot() as job:
            response = _post(app, url, CONFIRMED)

        assert response.status_code == 200
        assert "Date range not run" in response.get_data(as_text=True)
        assert f'href="/runs/{job.id}"' in response.get_data(as_text=True)
        assert recording_runner.calls == []
        assert _post(app, url, CONFIRMED).status_code == 303

    @pytest.mark.parametrize("after_a_refusal", [False, True])
    def test_a_preview_that_no_longer_holds_is_shown_afresh(
        self,
        app: Flask,
        db: Database,
        polled: WestminsterWorld,
        recording_runner: RecordingRunner,
        monkeypatch: pytest.MonkeyPatch,
        after_a_refusal: bool,
    ) -> None:
        body, url = _open_preview(app)
        assert _row(body, "Stored predictions overwritten") == "0"
        if after_a_refusal:
            with job_holding_the_slot():
                refused = _post(app, url, CONFIRMED).get_data(as_text=True)
            assert "Date range not run" in refused
        _run_model(db, monkeypatch, "2025-03-02", "2025-03-02")

        body = _post(app, url, CONFIRMED).get_data(as_text=True)

        [message] = flashes_on_page(body)
        assert message.startswith("Nothing was run. What the run would do has changed")
        assert _row(body, "Stored predictions overwritten") == "1"
        assert recording_runner.calls == []
        # The old preview is spent; the new one runs.
        assert url not in body
        assert _post(app, url, CONFIRMED).headers["Location"] == FORM
        [fresh] = set(re.findall(rf'action="({FORM}/run/[0-9a-f]+)"', body))
        assert "/runs/" in _post(app, fresh, CONFIRMED).headers["Location"]
        assert len(recording_runner.calls) == 1

    def test_a_range_that_can_no_longer_be_previewed_is_not_run(
        self,
        app: Flask,
        db: Database,
        polled: WestminsterWorld,
        recording_runner: RecordingRunner,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _run_model(db, monkeypatch, "2025-03-02", "2025-03-02")
        _, url = _open_preview(app)
        _change_summary(db, "2025-03-02", "'not json'")

        client = app.test_client()
        response = client.post(url, data=CONFIRMED)

        assert response.headers["Location"] == (
            f"{FORM}?start_date=2025-03-01&end_date=2025-03-04"
        )
        [message] = flashes(client, response)
        assert message.startswith("Nothing was run. Could not preview the range again:")
        assert recording_runner.calls == []

    def test_the_time_limit_grows_with_the_range(self) -> None:
        assert MODEL_TIMEOUT_SECONDS == 1800
        assert WESTMINSTER_RANGE.pace.timeout_seconds(1) > MODEL_TIMEOUT_SECONDS
        for days in (1, 30, 901):
            # At least three times the slowest date measured.
            assert WESTMINSTER_RANGE.pace.timeout_seconds(days) >= 3 * 33 * days
            assert WESTMINSTER_RANGE.pace.timeout_seconds(
                days + 1
            ) > WESTMINSTER_RANGE.pace.timeout_seconds(days)


class TestFailedDates:
    @pytest.mark.parametrize("dry_run", [False, True])
    def test_a_run_with_failed_dates_lists_them_and_is_not_a_success(
        self,
        app: Flask,
        db: Database,
        polled: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        dry_run: bool,
    ) -> None:
        """The real runner, with two dates made to fail, stands in for its process."""
        simulate = run_uns_model.run_simulation

        def failing(database: Database, cfg: Any, **kwargs: Any) -> Any:
            if cfg.as_of_date.day in (2, 4):
                raise ValueError(f"no luck on {cfg.as_of_date}")
            return simulate(database, cfg, **kwargs)

        monkeypatch.setattr(run_uns_model, "run_simulation", failing)
        calls = _run_in_process(db, monkeypatch, capsys)
        _, url = _open_preview(app)

        data = {"dry_run": "true"} if dry_run else CONFIRMED
        response = _post(app, url, data | {"export_when_done": "on"})

        page = (
            app.test_client().get(response.headers["Location"]).get_data(as_text=True)
        )
        assert '<span class="text-error">failed</span>' in page
        text = _words(page)
        assert "Failed dates: 2 of 4 (2025-03-02, 2025-03-04). 2 worked" in text
        assert "2025-03-02 no luck on 2025-03-02" in text
        assert "PROGRESS success=1 failed=0 as_of=2025-03-01" in text
        assert ("nothing was written" in text) is dry_run
        assert "tracker's file could not be rewritten" not in text
        assert ("Nothing was exported" in text) is not dry_run
        assert len(calls) == 1, "a failed run must not export"
        assert _dates(db, polled) == (
            set() if dry_run else {date(2025, 3, 1), date(2025, 3, 3)}
        )

    def test_a_tracker_file_that_was_not_rewritten_is_reported_too(
        self,
        app: Flask,
        db: Database,
        polled: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        simulate = run_uns_model.run_simulation

        def failing(database: Database, cfg: Any, **kwargs: Any) -> Any:
            if cfg.as_of_date.day == 2:
                raise ValueError("no luck")
            return simulate(database, cfg, **kwargs)

        def refuse(*_args: object, **_kwargs: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(run_uns_model, "run_simulation", failing)
        monkeypatch.setattr(trends, "publish_json", refuse)
        _run_in_process(db, monkeypatch, capsys)
        _, url = _open_preview(app)

        response = _post(app, url, CONFIRMED)

        page = (
            app.test_client().get(response.headers["Location"]).get_data(as_text=True)
        )
        text = _words(page)
        assert "Failed dates: 1 of 4 (2025-03-02). 3 worked and were saved." in text
        assert "tracker's file could not be rewritten either, so it is out of" in text
        # The command the summary points to is there.
        assert "rebuild_model_trends.py --model westminster" in text

    def test_a_long_list_is_cut_short(self) -> None:
        listed = "".join(
            f"{date(2025, 1, 1) + timedelta(days=n)}\tboom\n" for n in range(23)
        )
        result = subprocess.CompletedProcess(
            [], 1, stdout=f"SUMMARY\nFAILURES\n{listed}", stderr=""
        )
        summary = failed_dates_summary(result, days=30, dry_run=False)

        assert summary is not None
        assert "Failed dates: 23 of 30 (2025-01-01, " in summary
        assert "2025-01-20 and 3 more). 7 worked" in summary

    def test_a_run_that_failed_as_a_whole_keeps_the_usual_sentence(
        self,
        app: Flask,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            range_run, "run_command", RecordingRunner({UNS_MODEL_SCRIPT.name: 1})
        )
        _, url = _open_preview(app)

        response = _post(app, url, CONFIRMED)

        page = (
            app.test_client().get(response.headers["Location"]).get_data(as_text=True)
        )
        assert "The run failed with exit code 1; see the output below." in page


@pytest.mark.parametrize(
    ("days", "text"),
    [
        (1, "about a minute"),
        (31, "about 12 to 17 minutes"),
        (901, "about 6.0 to 8.3 hours"),
    ],
)
def test_the_duration_is_in_words(days: int, text: str) -> None:
    assert duration_text(days * 24, days * 33) == text


def test_the_page_says_how_to_run_a_backup_that_exists() -> None:
    template = Path(range_run.__file__).parents[1] / "templates/range_run_preview.html"
    [command] = re.findall(
        r"<code>(\./election_data\S* \S+)</code>", template.read_text()
    )

    assert (UNS_MODEL_SCRIPT.parents[2] / shlex.split(command)[1]).is_file()


def test_the_first_date_follows_the_election_the_model_swings_from() -> None:
    """The two are set in different files, so a new election must change both."""
    election_year = int(run_uns_model.BASELINE_ELECTION_NAME.split()[0])
    assert election_year == FIRST_WESTMINSTER_RUN.year
