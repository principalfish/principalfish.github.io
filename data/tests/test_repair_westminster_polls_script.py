"""Tests for scripts/repair_westminster_polls.py.

Each test stores faulty polls in the temporary database and hands the script a
fake source, so no pollster's site is contacted; the readers that join it to the
real importers are covered with those importers' own fetches replaced.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest

from core.db import Database
from importers.polls.bases import ParsedBase
from importers.polls.westminster import (
    bmg_research_import,
    find_out_now_import,
    ipsos_import,
    more_in_common_import,
    opinium_import,
    survation_import,
    yougov_import,
)
from models.westminster.run_uns_model import collect_poll_shares
from scripts import repair_westminster_polls as repair
from scripts.repair_westminster_polls import SourcePoll, StoredPoll
from tests.uk_fixtures import WESTMINSTER_REGION_NAMES, WestminsterWorld

_START, _END, _SAMPLE = date(2026, 2, 3), date(2026, 2, 5), 2015
# A full set of plausible shares; Scotland and Wales have their own parties.
_NATIONAL = {
    "Conservative": 20.0,
    "Labour": 22.0,
    "Reform UK": 26.0,
    "Liberal Democrats": 13.0,
    "Green": 12.0,
    "Scottish National Party": 3.0,
    "Plaid Cymru": 1.0,
    "Other": 3.0,
}
_SCOTLAND = {**_NATIONAL, "Conservative": 10.0, "Labour": 2.0, "Green": 5.0} | {
    "Scottish National Party": 40.0,
    "Plaid Cymru": 0.0,
}
_WALES = {**_NATIONAL, "Labour": 5.0, "Scottish National Party": 0.0} | {
    "Plaid Cymru": 21.0
}
_LONDON = {**_NATIONAL, "Scottish National Party": 0.0, "Plaid Cymru": 0.0}
_SOURCE = SourcePoll(
    fieldwork_start=_START,
    fieldwork_end=_END,
    sample_size=_SAMPLE,
    national=_NATIONAL,
    regional={"Scotland": _SCOTLAND, "Wales": _WALES, "London": _LONDON},
    bases=[
        ParsedBase(regions=(), unweighted_n=2000, weighted_n=1990, kind="decided"),
        ParsedBase(regions=("London",), unweighted_n=250, kind="decided"),
    ],
)
_GOOD_ROWS: Mapping[str | None, Mapping[str, float]] = {
    None: _NATIONAL,
    "Scotland": _SCOTLAND,
    "Wales": _WALES,
    "London": _LONDON,
}

type _Dump = list[tuple[object, ...]]


def _read_source(_poll: StoredPoll) -> SourcePoll:
    return _SOURCE


def _add_poll(
    db: Database,
    world: WestminsterWorld,
    rows: Mapping[str | None, Mapping[str, float]],
    *,
    pollster: str = "opinium",
    url: str = "https://example.test/2026/tables",
) -> int:
    """Store a poll with these shares by region name (None = national)."""
    known = db.get_pollster_by_identifier(pollster)
    pollster_id = (known or db.add_pollster(pollster, pollster)).id
    poll = db.add_poll(
        pollster_id=pollster_id,
        map_id=world.map_id,
        fieldwork_start=_START,
        fieldwork_end=_END,
        sample_size=_SAMPLE,
        source_url=url,
    )
    for region, shares in rows.items():
        for party, share in shares.items():
            db.add_poll_row(
                poll.id,
                world.party_ids[party],
                share,
                region_id=world.region_ids[region] if region else None,
            )
    return poll.id


def _path(db: Database) -> Path:
    assert db.engine.url.database is not None
    return Path(db.engine.url.database)


def _dump(db: Database, table: str) -> _Dump:
    with closing(repair.connect(_path(db), is_writable=False)) as connection:
        return connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()


def _faults(db: Database) -> dict[int, list[str]]:
    with closing(repair.connect(_path(db), is_writable=False)) as connection:
        return {p.id: repair.find_faults(p) for p in repair.stored_polls(connection)}


class TestFindFaults:
    """Which stored polls count as faulty."""

    def test_a_good_poll_and_other_pollsters_are_left_out(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        good = _add_poll(db, westminster_world, _GOOD_ROWS)
        _add_poll(db, westminster_world, {}, pollster="techne")

        assert _faults(db) == {good: []}

    @pytest.mark.parametrize(
        ("changes", "fault"),
        [
            ({None: {}}, "no national row"),
            ({None: {**_NATIONAL, "Labour": 10.0}}, "national row sums to 88"),
            (
                {"Scotland": {**_SCOTLAND, "Plaid Cymru": 10.0}},
                "Plaid Cymru 10% in Scotland",
            ),
            (
                {"Scotland": {**_SCOTLAND, "Scottish National Party": 0.0}},
                "Scottish National Party only 0% in Scotland",
            ),
        ],
    )
    def test_faulty_rows_are_described(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        changes: Mapping[str | None, Mapping[str, float]],
        fault: str,
    ) -> None:
        poll_id = _add_poll(db, westminster_world, {**_GOOD_ROWS, **changes})

        (described,) = _faults(db)[poll_id]
        assert fault in described

    @pytest.mark.parametrize("pollster", ["find_out_now", "more_in_common"])
    def test_a_stray_share_is_real_where_columns_are_found_by_name(
        self, db: Database, westminster_world: WestminsterWorld, pollster: str
    ) -> None:
        stray = {
            **_GOOD_ROWS,
            None: {**_NATIONAL, "Other": 0.0, "Labour": 21.0},
            "London": {**_LONDON, "Plaid Cymru": 5.0},
        }
        poll_id = _add_poll(db, westminster_world, stray, pollster=pollster)
        assert _faults(db)[poll_id] == ["national row sums to 96"]

        source = replace(
            _SOURCE,
            regional={**_SOURCE.regional, "London": {**_LONDON, "Plaid Cymru": 5.0}},
        )
        assert repair.run(_path(db), is_apply=True, read=lambda _poll: source) == 1
        assert _faults(db)[poll_id] == []

    def test_a_region_with_a_base_but_no_shares_is_a_fault(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        zeros = dict.fromkeys(_NATIONAL, 0.0)
        poll_id = _add_poll(
            db,
            westminster_world,
            {**_GOOD_ROWS, "London": zeros, "Northern Ireland": zeros},
        )
        regions = westminster_world.region_ids
        with closing(repair.connect(_path(db), is_writable=True)) as connection:
            connection.executemany(
                "INSERT INTO poll_bases (poll_id, region_id, unweighted_n, kind)"
                " VALUES (?, ?, 90, 'decided')",
                [
                    (poll_id, regions[name])
                    for name in ("London", "Wales", "Northern Ireland")
                ],
            )

        assert _faults(db)[poll_id] == ["no shares in London"]


class TestRun:
    """The whole script: dry run, apply, and what it refuses."""

    def test_dry_run_prints_the_rows_and_writes_nothing(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        poll_id = _add_poll(db, westminster_world, {"London": _LONDON})
        before = _dump(db, "poll_rows")

        assert repair.run(_path(db), read=_read_source) == 0

        out = capsys.readouterr().out
        assert out.startswith(f"Database: {_path(db)} (opened read-only)")
        assert f"poll {poll_id} opinium 2026-02-03 to 2026-02-05" in out
        assert "fault: no national row" in out
        assert "    National: Conservative no row -> 20" in out
        assert "(sum 100)" in out
        assert "bases: 0 rows -> 2" in out
        assert f"opinium: 1 to repair: [{poll_id}]" in out
        assert out.endswith("Dry run: nothing written\n")
        assert _dump(db, "poll_rows") == before
        assert _dump(db, "poll_bases") == []

    def test_a_dry_run_connection_cannot_write(self, db: Database) -> None:
        with (
            closing(repair.connect(_path(db), is_writable=False)) as connection,
            pytest.raises(sqlite3.OperationalError, match="readonly"),
        ):
            connection.execute("DELETE FROM poll_rows")

    def test_apply_repairs_under_the_same_poll_id_and_is_idempotent(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = westminster_world
        good_id = _add_poll(db, world, _GOOD_ROWS)
        swapped = {
            **_GOOD_ROWS,
            None: {**_NATIONAL, "Labour": 10.0},
            "Scotland": _WALES,
            "Wales": _SCOTLAND,
            # The source has nothing for Northern Ireland, so this row stays.
            "Northern Ireland": {"Other": 0.0},
        }
        poll_id = _add_poll(db, world, swapped)
        polls = _dump(db, "polls")
        good_rows = [row for row in _dump(db, "poll_rows") if row[1] == good_id]

        assert repair.run(_path(db), is_apply=True, read=_read_source) == 1

        assert "read-only" not in capsys.readouterr().out
        assert _dump(db, "polls") == polls
        rows = _dump(db, "poll_rows")
        assert [row for row in rows if row[1] == good_id] == good_rows
        names = {i: name for name, i in world.party_ids.items()}
        regions = {i: name for name, i in world.region_ids.items()}
        stored: dict[str | None, dict[str, float]] = {}
        for row in db.get_rows_for_poll(poll_id):
            region = regions[row.region_id] if row.region_id is not None else None
            stored.setdefault(region, {})[names[row.party_id]] = row.percentage
        assert stored == {**_GOOD_ROWS, "Northern Ireland": {"Other": 0.0}}
        bases = _dump(db, "poll_bases")
        assert len(bases) == 2
        assert _faults(db)[poll_id] == []

        assert repair.run(_path(db), is_apply=True, read=_read_source) == 0
        assert _dump(db, "poll_rows") == rows
        assert _dump(db, "poll_bases") == bases

    def test_a_false_zero_goes_when_the_source_has_no_row_for_the_party(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = westminster_world
        zeroed = {
            region: {**shares, "Scottish National Party": 0.0}
            for region, shares in _GOOD_ROWS.items()
        }
        poll_id = _add_poll(db, world, zeroed)

        def without_snp(shares: Mapping[str, float]) -> dict[str, float]:
            return {
                party: share
                for party, share in shares.items()
                if party != "Scottish National Party"
            }

        # A total of 96: short, but only by a share the source doesn't give.
        source = replace(
            _SOURCE,
            national={**without_snp(_NATIONAL), "Labour": 21.0},
            regional={
                region: without_snp(shares)
                for region, shares in {
                    **_SOURCE.regional,
                    **dict.fromkeys(WESTMINSTER_REGION_NAMES[:5], _LONDON),
                }.items()
            },
        )
        repair.run(_path(db), is_apply=True, read=lambda _poll: source)

        rows = db.get_rows_for_poll(poll_id)
        assert world.party_ids["Scottish National Party"] not in {
            row.party_id for row in rows
        }
        # Still short, so still listed, but there is nothing left to change.
        capsys.readouterr()
        assert repair.run(_path(db), is_apply=True, read=lambda _poll: source) == 0
        out = capsys.readouterr().out
        assert "nothing left to do: the source gives the stored rows" in out
        assert f"opinium: 1 unchanged: [{poll_id}]" in out
        assert "NOT REPAIRED" not in out

    def test_shares_change_without_touching_equal_bases(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        poll_id = _add_poll(db, westminster_world, {"London": _LONDON})
        repair.run(_path(db), is_apply=True, read=_read_source)
        bases = _dump(db, "poll_bases")
        source = replace(_SOURCE, national={**_NATIONAL, "Labour": 21.0})

        written = repair.run(
            _path(db), is_apply=True, poll_ids=[poll_id], read=lambda _poll: source
        )

        assert written == 1
        assert _dump(db, "poll_bases") == bases  # the same ids, so not rewritten
        labour = westminster_world.party_ids["Labour"]
        assert [
            row.percentage
            for row in db.get_rows_for_poll(poll_id)
            if row.region_id is None and row.party_id == labour
        ] == [21.0]

    def test_a_known_poll_is_listed_though_its_rows_look_right(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # A total of 97: too close to 100 to show that a party is missing.
        stored = {**_GOOD_ROWS, None: {**_NATIONAL, "Other": 0.0}}
        poll_id = _add_poll(db, westminster_world, stored, pollster="survation")
        assert repair.run(_path(db), is_apply=True, read=_read_source) == 0

        monkeypatch.setattr(repair, "KNOWN_FAULTY_POLLS", frozenset({poll_id}))
        assert _faults(db)[poll_id] == ["known to leave Restore Britain out of Other"]
        assert repair.run(_path(db), is_apply=True, read=_read_source) == 1

    def test_a_region_the_source_leaves_out_stays_unpublished_in_the_model(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        world = westminster_world
        yorkshire = "Yorkshire and The Humber"
        stored = {
            **_GOOD_ROWS,
            None: {**_NATIONAL, "Other": 0.0},
            yorkshire: dict.fromkeys(_NATIONAL, 0.0),
        }
        poll_id = _add_poll(db, world, stored, pollster="survation")
        # The importer fills in only these three where there is no column.
        filled = dict.fromkeys(["Scottish National Party", "Plaid Cymru", "Other"], 0.0)
        source = replace(_SOURCE, regional={**_SOURCE.regional, yorkshire: filled})

        def regions_in_the_model() -> set[int | None]:
            result = collect_poll_shares(
                db,
                world.map_id,
                _START,
                _END,
                7.0,
                {},
                {},
                baseline=None,
                poll_average=None,
            )
            return {region for region, _party in result.weighted_sums}

        published = {world.region_ids[name] for name in _SOURCE.regional} | {None}
        assert regions_in_the_model() == published
        assert _faults(db)[poll_id] == [f"no shares in {yorkshire}"]
        assert repair.run(_path(db), is_apply=True, read=lambda _poll: source) == 1

        rows = db.get_rows_for_poll(poll_id)
        left = [r for r in rows if r.region_id == world.region_ids[yorkshire]]
        assert len(left) == len(filled)
        assert regions_in_the_model() == published

    @pytest.mark.parametrize(
        ("source", "reason"),
        [
            (replace(_SOURCE, sample_size=999), "the file is for another poll"),
            (replace(_SOURCE, regional={}), "no regional table read"),
            (
                replace(_SOURCE, national={**_NATIONAL, "Labour": 1.0}),
                "national shares sum to 79",
            ),
            (
                replace(_SOURCE, regional={"London": _SCOTLAND}),
                "Scottish National Party 40% in London",
            ),
            (
                replace(
                    _SOURCE,
                    regional={"London": {p: s / 2 for p, s in _LONDON.items()}},
                ),
                "regional basis looks wrong",
            ),
        ],
    )
    def test_an_unreliable_source_leaves_the_poll_alone(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        capsys: pytest.CaptureFixture[str],
        source: SourcePoll,
        reason: str,
    ) -> None:
        _add_poll(db, westminster_world, {"London": _LONDON})
        before = _dump(db, "poll_rows")

        assert repair.run(_path(db), is_apply=True, read=lambda _poll: source) == 0

        out = capsys.readouterr().out
        assert "NOT REPAIRED: " in out
        assert reason in out
        assert _dump(db, "poll_rows") == before

    def test_one_missing_file_does_not_stop_the_others(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        lost = _add_poll(db, westminster_world, {"London": _LONDON})
        found = _add_poll(db, westminster_world, {"London": _LONDON})

        def read(poll: StoredPoll) -> SourcePoll:
            if poll.id == lost:
                raise OSError("HTTP Error 404: Not Found")
            return _SOURCE

        assert repair.run(_path(db), is_apply=True, read=read) == 1

        out = capsys.readouterr().out
        assert "NOT REPAIRED: OSError: HTTP Error 404" in out
        assert f"opinium: 1 to repair: [{found}]" in out
        assert f"opinium: 1 not repaired: [{lost}]" in out

    def test_rows_changed_since_the_plan_stop_the_whole_write(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        first = _add_poll(db, westminster_world, {"London": _LONDON})
        second = _add_poll(db, westminster_world, {"London": _LONDON})

        def read(poll: StoredPoll) -> SourcePoll:
            if poll.id == second:
                db.add_poll_row(second, westminster_world.party_ids["Labour"], 22.0)
            return _SOURCE

        with pytest.raises(RuntimeError, match=f"poll {second} changed"):
            repair.run(_path(db), is_apply=True, read=read)

        assert len(db.get_rows_for_poll(first)) == len(_LONDON)

    def test_poll_option_limits_the_run(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        _add_poll(db, westminster_world, {"London": _LONDON})
        second = _add_poll(db, westminster_world, {"London": _LONDON})
        seen: list[int] = []

        def read(poll: StoredPoll) -> SourcePoll:
            seen.append(poll.id)
            return _SOURCE

        repair.run(_path(db), poll_ids=[second], read=read)

        assert seen == [second]

    def test_a_low_northern_ireland_total_does_not_block_a_repair(
        self, db: Database, westminster_world: WestminsterWorld
    ) -> None:
        # Real: its column holds 7 or 8% for "Other" and nothing for the GB parties.
        ireland = {**dict.fromkeys(_NATIONAL, 0.0), "Other": 7.0}
        source = replace(
            _SOURCE, regional={"London": _LONDON, "Northern Ireland": ireland}
        )
        _add_poll(db, westminster_world, {"London": _LONDON})

        assert repair.run(_path(db), is_apply=True, read=lambda _poll: source) == 1

    def test_a_named_poll_is_read_even_with_no_fault(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        poll_id = _add_poll(db, westminster_world, _GOOD_ROWS)
        assert repair.run(_path(db), read=_read_source) == 0
        assert f"poll {poll_id}" not in capsys.readouterr().out

        source = replace(_SOURCE, national={**_NATIONAL, "Labour": 21.0})
        repair.run(_path(db), poll_ids=[poll_id], read=lambda _poll: source)

        out = capsys.readouterr().out
        assert "fault: none found" in out
        assert "National: Labour 22 -> 21 (sum 99)" in out


_POLL_TABLES = ("polls", "poll_rows", "poll_bases")


class TestRemovals:
    """The stored polls that don't belong in the average."""

    @pytest.fixture
    def listed(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> dict[int, tuple[str, str]]:
        """Four listed polls with rows and bases, stored after two ordinary polls.

        The first ordinary poll is sound, the second needs a repair.
        """
        world = westminster_world
        _add_poll(db, world, _GOOD_ROWS)
        _add_poll(db, world, {"London": _LONDON})
        short: dict[str | None, dict[str, float]] = {
            None: {"Labour": 8.0, "Reform UK": 14.0},
            "London": dict.fromkeys(_NATIONAL, 0.0),
        }
        polls: dict[int, tuple[str, str]] = {}
        for number, pollster in enumerate(["find_out_now"] * 3 + ["more_in_common"]):
            url = f"https://example.test/unwanted-{number}.xlsx"
            poll_id = _add_poll(db, world, short, pollster=pollster, url=url)
            polls[poll_id] = (url, "asks about something else")
        with closing(repair.connect(_path(db), is_writable=True)) as connection:
            connection.executemany(
                "INSERT INTO poll_bases (poll_id, unweighted_n, kind)"
                " VALUES (?, 1000, 'decided')",
                [(poll_id,) for poll_id in [1, *polls]],
            )
        monkeypatch.setattr(repair, "POLLS_TO_REMOVE", polls)
        return polls

    def _read(self, poll: StoredPoll) -> SourcePoll:
        assert poll.id == 2, "a poll to be removed must not be read for repair"
        return _SOURCE

    def test_dry_run_lists_each_poll_with_its_rows_and_writes_nothing(
        self,
        db: Database,
        listed: dict[int, tuple[str, str]],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        before = [_dump(db, table) for table in _POLL_TABLES]

        assert repair.run(_path(db), read=self._read) == 0

        out = capsys.readouterr().out
        for poll_id, (url, reason) in listed.items():
            assert f"poll {poll_id} " in out
            assert f"    REMOVE: {reason} ({url})" in out
        assert out.count("    National: Labour 8; Reform UK 14 (sum 22)\n") == 4
        assert out.count("    only zeros in London\n") == 4
        assert out.count("    deletes 10 rows and 1 bases\n") == 4
        assert f"    4 to remove: {list(listed)}\n" in out
        assert "opinium: 1 to repair: [2]" in out
        assert "find_out_now:" not in out
        assert [_dump(db, table) for table in _POLL_TABLES] == before

    def test_apply_deletes_the_polls_with_their_rows_and_bases_only_once(
        self, db: Database, listed: dict[int, tuple[str, str]]
    ) -> None:
        sound = [
            [row for row in _dump(db, table) if row[column] == 1]
            for table, column in (("polls", 0), ("poll_rows", 1), ("poll_bases", 1))
        ]

        assert repair.run(_path(db), is_apply=True, read=self._read) == 1 + len(listed)

        after = [_dump(db, table) for table in _POLL_TABLES]
        assert {row[0] for row in after[0]} == {1, 2}
        assert {row[1] for row in after[1]} == {row[1] for row in after[2]} == {1, 2}
        assert [
            [row for row in after[0] if row[0] == 1],
            [row for row in after[1] if row[1] == 1],
            [row for row in after[2] if row[1] == 1],
        ] == sound
        assert _faults(db)[2] == []

        assert repair.run(_path(db), is_apply=True, read=self._read) == 0
        assert [_dump(db, table) for table in _POLL_TABLES] == after

    @pytest.mark.parametrize("url", ["https://example.test/another.xlsx", None])
    def test_an_id_whose_url_does_not_match_stops_the_whole_write(
        self,
        db: Database,
        listed: dict[int, tuple[str, str]],
        capsys: pytest.CaptureFixture[str],
        url: str | None,
    ) -> None:
        other = max(listed)
        with closing(repair.connect(_path(db), is_writable=True)) as connection:
            connection.execute(
                "UPDATE polls SET source_url = ? WHERE id = ?", (url, other)
            )
        before = [_dump(db, table) for table in _POLL_TABLES]

        def read(poll: StoredPoll) -> SourcePoll:
            assert poll.id in {2, other}
            return _SOURCE

        assert repair.run(_path(db), read=read) == 0
        out = capsys.readouterr().out
        assert f"NOT REMOVED: poll {other} is from {url}, not {listed[other][0]}" in out
        assert "    3 to remove: " in out

        def must_not_read(poll: StoredPoll) -> SourcePoll:
            # Not an AssertionError: the script reports an Exception from a reader
            # against its poll and carries on.
            pytest.fail(f"poll {poll.id} was downloaded before the refusal")

        with pytest.raises(RuntimeError, match=f"nothing written: poll {other} is"):
            repair.run(_path(db), is_apply=True, read=must_not_read)
        assert [_dump(db, table) for table in _POLL_TABLES] == before

    def test_a_poll_changed_since_the_plan_rolls_everything_back(
        self, db: Database, listed: dict[int, tuple[str, str]]
    ) -> None:
        before = _dump(db, "polls"), _dump(db, "poll_bases")

        def read(poll: StoredPoll) -> SourcePoll:
            db.add_poll_row(max(listed), 1, 5.0)
            return _SOURCE

        with pytest.raises(RuntimeError, match=f"poll {max(listed)} changed"):
            repair.run(_path(db), is_apply=True, read=read)

        assert (_dump(db, "polls"), _dump(db, "poll_bases")) == before
        assert len(db.get_rows_for_poll(2)) == len(_LONDON)

    def test_a_url_changed_since_the_plan_rolls_everything_back(
        self, db: Database, listed: dict[int, tuple[str, str]]
    ) -> None:
        # The last to be deleted, so the repair and the other removals come before it.
        last = max(listed)
        before = [_dump(db, table) for table in _POLL_TABLES[1:]]

        def read(poll: StoredPoll) -> SourcePoll:
            with closing(repair.connect(_path(db), is_writable=True)) as connection:
                connection.execute(
                    "UPDATE polls SET source_url = 'https://example.test/new'"
                    " WHERE id = ?",
                    (last,),
                )
            return _SOURCE

        with pytest.raises(RuntimeError, match=f"poll {last} changed"):
            repair.run(_path(db), is_apply=True, read=read)

        assert {row[0] for row in _dump(db, "polls")} == {1, 2, *listed}
        assert [_dump(db, table) for table in _POLL_TABLES[1:]] == before

    def test_poll_option_limits_the_removals(
        self, db: Database, listed: dict[int, tuple[str, str]]
    ) -> None:
        first, *others = listed

        assert repair.run(_path(db), is_apply=True, poll_ids=[first]) == 1

        assert {row[0] for row in _dump(db, "polls")} == {1, 2, *others}

    def test_a_poll_something_else_refers_to_is_kept_and_nothing_is_written(
        self, db: Database, listed: dict[int, tuple[str, str]]
    ) -> None:
        with closing(repair.connect(_path(db), is_writable=True)) as connection:
            connection.execute(
                "CREATE TABLE notes (poll_id INTEGER REFERENCES polls(id))"
            )
            connection.execute("INSERT INTO notes VALUES (?)", (max(listed),))
        before = [_dump(db, table) for table in _POLL_TABLES]

        with pytest.raises(sqlite3.IntegrityError):
            repair.run(_path(db), is_apply=True, read=self._read)

        assert [_dump(db, table) for table in _POLL_TABLES] == before


class TestMain:
    """The command line."""

    def test_the_database_has_to_be_named(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit):
            repair.main([])
        assert "--database" in capsys.readouterr().err

    def test_a_missing_file_is_an_error_and_is_not_created(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "nope.db"
        assert repair.main(["--database", str(path), "--apply"]) == 1
        assert "Error: " in capsys.readouterr().err
        assert not path.exists()

    def test_apply_flag_writes(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        poll_id = _add_poll(db, westminster_world, {"London": _LONDON})
        monkeypatch.setitem(repair.READERS, "opinium", lambda _poll, _url: _SOURCE)

        assert repair.main(["--database", str(_path(db))]) == 0
        assert len(db.get_rows_for_poll(poll_id)) == len(_LONDON)
        assert repair.main(["--database", str(_path(db)), "--apply"]) == 0
        assert len(db.get_rows_for_poll(poll_id)) == 4 * len(_NATIONAL)


class TestReaders:
    """Each reader gives the national row and every internal region's shares."""

    def _poll(self, pollster: str, *, has_regions: bool = True) -> StoredPoll:
        return StoredPoll(
            id=1,
            pollster=pollster,
            fieldwork_start=_START,
            fieldwork_end=_END,
            sample_size=_SAMPLE,
            source_url="https://example.test/file",
            shares={(1, 1): 20.0} if has_regions else {},
            bases=frozenset(),
            region_names={1: "London"},
            party_names={1: "Labour"},
            regions={},
        )

    def test_opinium_macro_regions_are_spelled_out(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        parsed = opinium_import.ParsedPoll(
            sample_size=_SAMPLE,
            fieldwork_start=_START,
            fieldwork_end=_END,
            party_macro_percentages={
                "Labour": {opinium_import.NATIONAL_KEY: 22.0, "Mids": 25.0}
            },
        )
        monkeypatch.setattr(
            opinium_import, "fetch_parsed_poll", lambda _url, *, year_hint: parsed
        )

        source = repair.read_source(self._poll("opinium"))

        assert source.national == {"Labour": 22.0}
        assert source.regional == {
            "East Midlands": {"Labour": 25.0},
            "West Midlands": {"Labour": 25.0},
        }

    @pytest.mark.parametrize(
        ("pollster", "module"),
        [
            ("bmg_research", bmg_research_import),
            ("find_out_now", find_out_now_import),
            ("more_in_common", more_in_common_import),
            ("survation", survation_import),
        ],
    )
    def test_internal_regions_are_taken_as_they_are(
        self, monkeypatch: pytest.MonkeyPatch, pollster: str, module: ModuleType
    ) -> None:
        parsed = module.ParsedPoll(
            sample_size=_SAMPLE,
            fieldwork_start=_START,
            fieldwork_end=_END,
            party_region_percentages={
                "Labour": {module.NATIONAL_KEY: 22.0, "Wales": 25.0}
            },
        )
        monkeypatch.setattr(
            module, "fetch_parsed_poll", lambda _url, *, year_hint: parsed
        )

        source = repair.read_source(self._poll(pollster))

        assert source.national == {"Labour": 22.0}
        assert source.regional == {"Wales": {"Labour": 25.0}}

    @pytest.mark.parametrize("has_regions", [True, False])
    def test_yougov_reads_regions_only_for_a_poll_stored_with_them(
        self, monkeypatch: pytest.MonkeyPatch, has_regions: bool
    ) -> None:
        text = (
            Path(__file__).parent / "fixtures/yougov/headline-20260921.txt"
        ).read_text()
        monkeypatch.setattr(yougov_import, "extract_pdf_text", lambda _url: text)

        source = repair.read_source(self._poll("yougov", has_regions=has_regions))

        assert source.national["Labour"] == 23.0
        assert bool(source.regional) is has_regions
        if has_regions:
            assert len(source.regional) == 11
            assert source.regional["South West England"]["Labour"] == 16.0

    def test_ipsos_gives_likely_voters_and_spells_out_its_areas(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = (
            Path(__file__).parent / "fixtures/ipsos/tables-2026-09-15.txt"
        ).read_text()
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: text)

        source = repair.read_source(self._poll("ipsos"))

        assert source.national["Labour"] == 27.0
        assert len(source.regional) == 11
        assert source.regional["Scotland"]["Scottish National Party"] == 38.0
        assert source.regional["East of England"] == source.regional["West Midlands"]
        assert source.bases[0].unweighted_n == 691

    def test_no_source_url_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="no source URL"):
            repair.read_source(replace(self._poll("opinium"), source_url=None))
