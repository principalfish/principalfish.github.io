"""
Shared pytest fixtures for electionmaps database tests.

Each test gets a fully fresh set of tables (drop + create) so tests
are completely isolated from each other.
"""

import os
import sqlite3
from collections.abc import Generator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from sqlalchemy import event

from core.config import DatabaseConfig
from core.db import Database
from tests.uk_fixtures import WestminsterWorld, copy_database, seed_westminster_world

# The console app, seeded app and saved-run fixtures, shared by the console tests,
# and the check that a run leaves the exported data files alone.
pytest_plugins = ["tests.console_fixtures", "tests.data_guard"]


def half_the_cpus() -> int:
    """Return half the CPUs this process may run on, and at least 1.

    The affinity mask is what a container or ``taskset`` actually allows;
    ``os.cpu_count`` is the fallback where ``sched_getaffinity`` doesn't exist.
    """
    try:
        available = len(os.sched_getaffinity(0))
    except AttributeError:
        available = os.cpu_count() or 1
    return max(1, available // 2)


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers(config: pytest.Config) -> int | None:
    """Make ``-n auto`` start half the CPUs' worth of workers.

    The hook is first-result and this one runs before xdist's own, so its answer
    wins; returning None when ``PYTEST_XDIST_AUTO_NUM_WORKERS`` holds a number
    lets xdist apply that count instead. xdist ignores a value that isn't a
    number and would use every CPU, so that case stays at half. ``optionalhook``
    keeps this conftest loadable without xdist installed.
    """
    try:
        int(os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", ""))
    except ValueError:
        return half_the_cpus()
    return None


@pytest.fixture(autouse=True)
def _never_open_the_live_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[None, None, None]:
    """Point every default ``Database()`` at a throwaway file for each test.

    ``core/config.py`` loads ``.env`` with ``override=True`` at import, so the live
    ``DATABASE_PATH`` is in the environment for the whole run. Any code path
    that builds a default ``Database()`` — the console's ``get_db`` singleton,
    a script's ``main()`` — would otherwise open the live database. Setting the
    variable per test wins, because ``DatabaseConfig.from_env`` reads the
    environment at call time rather than at import.
    """
    import console.db
    from core import backup

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "default-guard.db"))
    monkeypatch.setenv("SIMULATIONS_PATH", str(tmp_path / "simulations-guard.npz"))
    monkeypatch.setenv(
        "HOLYROOD_SIMULATIONS_PATH", str(tmp_path / "holyrood-simulations-guard.npz")
    )
    # The console's after_request hook starts a background backup of the
    # default database. It must never run from a test: by the time its thread
    # wakes, this fixture has restored the live DATABASE_PATH.
    monkeypatch.setattr(backup, "request_backup", lambda: None)
    monkeypatch.setenv("ELECTIONS_ARCHIVE_DIR", str(tmp_path / "backup-guard"))
    console.db.reset_db()
    yield
    console.db.reset_db()


@pytest.fixture(autouse=True)
def _never_write_the_live_run_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Point the console's run log at a per-test folder.

    Every command the console launches is logged beside the live database, so
    without this any test that runs one (even through a real subprocess) would
    write into the live ``console-runs`` folder. Returns the folder.
    """
    from console.shared import run_log

    folder = tmp_path / "test-console-runs"
    monkeypatch.setattr(run_log, "runs_dir", lambda: folder)
    return folder


@pytest.fixture(autouse=True)
def _jobs_run_inline_and_start_empty() -> Generator[None, None, None]:
    """Run background jobs inside ``start_job`` and keep the registry per test.

    With the default thread executor a view test would return before its job
    finished. Tests of the threading itself pass ``ThreadExecutor`` explicitly.
    """
    from console.shared import jobs

    previous = jobs.set_executor(jobs.InlineExecutor())
    jobs.reset()
    yield
    jobs.set_executor(previous)
    jobs.reset()


@pytest.fixture()
def db(tmp_path: Path) -> Generator[Database, None, None]:
    """Provide a Database instance with clean tables for every test.

    Each test gets its own fresh SQLite file in a pytest temp directory, so
    tests are fully isolated and real data is never touched.
    """
    config = DatabaseConfig.model_construct(
        database_path=str(tmp_path / "test.db"),
        simulations_path=str(tmp_path / "simulations-guard.npz"),
        holyrood_simulations_path=str(tmp_path / "holyrood-simulations-guard.npz"),
    )
    database = Database(config)
    database.create_tables()
    yield database
    database.engine.dispose()


@pytest.fixture(scope="session")
def _westminster_template(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[tuple[Database, WestminsterWorld], None, None]:
    """Seed the Westminster world once per session, for ``westminster_world``.

    Session fixtures are set up before the autouse guard above, so the config
    names the temporary file explicitly (as ``db`` does) and never reads
    ``DATABASE_PATH``. Once seeded, every connection to the template is
    ``query_only``: a stray write would otherwise reach every later restore.
    """
    path = tmp_path_factory.mktemp("westminster") / "template.db"
    template = Database(DatabaseConfig.model_construct(database_path=str(path)))
    template.create_tables()
    world = seed_westminster_world(template)

    @event.listens_for(template.engine, "connect")
    def _read_only(dbapi_connection: Any, _connection_record: Any) -> None:
        dbapi_connection.execute("PRAGMA query_only = ON")

    # Drop the pooled connections opened while seeding; new ones get the pragma.
    template.engine.dispose()
    yield template, world
    template.engine.dispose()


@pytest.fixture()
def westminster_world(
    db: Database, _westminster_template: tuple[Database, WestminsterWorld]
) -> WestminsterWorld:
    """Restore the seeded Westminster world into ``db`` and return its ids.

    Equivalent to ``seed_westminster_world(db)``, but a page copy of a session
    template (well under 1ms) instead of ~50ms of ORM inserts. The copy replaces
    ``db``'s contents, so it must be the first writer to ``db``; a ``db`` that
    already holds rows fails the setup.
    """
    template, world = _westminster_template
    copy_database(template, db)
    return world


@pytest.fixture()
def only_the_test_database(db: Database, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Refuse any raw ``sqlite3.connect`` except to the ``db`` fixture's file.

    Checked before connecting, so a writer that falls back to a path fixed at
    import (whatever ``.env`` said) fails here instead of opening that database.
    SQLAlchemy connects through ``sqlite3.dbapi2`` and is unaffected.
    """
    allowed = Path(db.config.database_path).resolve()
    real_connect = sqlite3.connect

    def guarded(database: Any, *args: Any, **kwargs: Any) -> sqlite3.Connection:
        name = str(database)
        if kwargs.get("uri"):
            name = urlsplit(name).path
        if Path(name).resolve() != allowed:
            raise AssertionError(
                f"sqlite3.connect outside the test database: {database}"
            )
        connection: sqlite3.Connection = real_connect(database, *args, **kwargs)
        return connection

    monkeypatch.setattr(sqlite3, "connect", guarded)
    return allowed
