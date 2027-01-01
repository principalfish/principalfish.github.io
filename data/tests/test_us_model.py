"""Tests for the US national-uniform-swing forecast pipeline (models/us/_common.py).

Covers the pure projection functions (no DB): the national-swing fallback, seat
projection, the trend-cache summary shape, and the Senate Class-2 allowlist reader;
plus the poll-scope layer (which map and matchup a run's polls come from) against a
temporary database from the ``db`` fixture. No test touches the live database or
the repository's real trend files.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import math
import shutil
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar, Literal, cast

import pytest
from sqlalchemy import event, text

from core.db import Database
from core.schema import ElectionType, Map, Party, Pollster, Seat
from importers.polls.us import us_polls_common
from importers.polls.us.us_polls_common import CandidateColumn, matchup_label
from models.support.io import OutputPublicationError
from models.us import _common
from models.us._common import (
    MATERIAL_CANDIDATE_SHARE,
    PARTY_ID_ALIASES,
    LatestPollUsage,
    SeatPollAverage,
    SeatRef,
    TrackedMatchupMissingError,
    UsModelSpec,
    UsSimulationConfig,
    aggregate_national,
    aggregate_seat_polls,
    baseline_shares_for_seat,
    blend_seat_swings,
    build_arg_parser,
    build_baseline_vote_state,
    collect_poll_readings,
    collect_poll_window,
    compute_region_diffs,
    decided_vote_shares,
    delete_model_for_as_of_date,
    existing_trend_dates,
    format_seat_poll_diagnostics,
    is_others_party,
    latest_poll_snippet,
    main_for_spec,
    persist_projection,
    poll_blend_alpha,
    project_seat_votes,
    rebuild_window,
    reset_existing_model_outputs,
    resolve_poll_scope,
    resolve_seat_baselines,
    resolve_special_baselines,
    run_simulation,
    seat_parent_ids,
    weighted_average,
    write_trend_cache_meta,
)
from tests.us_ev_fixtures import seed_canonical_allocations

DEMOCRAT = 20
REPUBLICAN = 21

HOUSE_MAP = "US House Districts 2024"
SENATE_MAP = "US Senate 2024"
PRESIDENT_MAP = "US Presidential 2024"
VANCE_NEWSOM = "Vance (R) vs Newsom (D)"


def _make_seat(seat_id: int, region_id: int) -> SeatRef:
    return SeatRef(id=seat_id, region_id=region_id, seat_name=f"seat-{seat_id}")


def _make_region(region_id: int, name: str) -> SimpleNamespace:
    return SimpleNamespace(id=region_id, name=name)


# ── weighted_average ──────────────────────────────────────────────────────────


class TestWeightedAverage:
    def test_basic(self) -> None:
        assert weighted_average(90.0, 2.0) == pytest.approx(45.0)

    def test_zero_weight_is_none(self) -> None:
        assert weighted_average(0.0, 0.0) is None


# ── PARTY_ID_ALIASES ──────────────────────────────────────────────────────────


class TestPartyIdAliases:
    def test_us_aliases_are_identity(self) -> None:
        # US polls insert Democrat/Republican directly; no party-id merge needed.
        assert PARTY_ID_ALIASES == {}


# ── latest_poll_snippet ───────────────────────────────────────────────────────


class TestLatestPollSnippet:
    def test_single_day(self) -> None:
        usage = LatestPollUsage(
            pollster="YouGov",
            fieldwork_start=date(2026, 6, 3),
            fieldwork_end=date(2026, 6, 3),
        )
        snippet = latest_poll_snippet(usage)
        assert "YouGov" in snippet and "2026-06-03" in snippet and "to" not in snippet

    def test_range(self) -> None:
        usage = LatestPollUsage(
            pollster="Marquette",
            fieldwork_start=date(2026, 5, 28),
            fieldwork_end=date(2026, 6, 3),
        )
        snippet = latest_poll_snippet(usage)
        assert "to" in snippet and "2026-05-28" in snippet and "2026-06-03" in snippet

    @pytest.mark.parametrize("generic_ballot", [False, True])
    def test_none_is_empty(self, generic_ballot: bool) -> None:
        assert latest_poll_snippet(None, generic_ballot=generic_ballot) == ""

    def test_matchup_is_appended_when_set(self) -> None:
        usage = LatestPollUsage(
            pollster="Emerson",
            fieldwork_start=date(2028, 6, 1),
            fieldwork_end=date(2028, 6, 1),
            matchup=VANCE_NEWSOM,
        )
        assert (
            latest_poll_snippet(usage)
            == f"Latest poll used: Emerson (2028-06-01) — {VANCE_NEWSOM}"
        )

    @pytest.mark.parametrize("pollster", ["YouGov", "YouGov (US House)"])
    def test_party_only_poll_snippet_is_unchanged(self, pollster: str) -> None:
        # Callers must explicitly request the generic-ballot display.
        usage = LatestPollUsage(pollster, date(2026, 6, 3), date(2026, 6, 3))
        assert (
            latest_poll_snippet(usage) == f"Latest poll used: {pollster} (2026-06-03)"
        )

    @pytest.mark.parametrize(
        "pollster, displayed",
        [
            ("Silver Bulletin (US House)", "Silver Bulletin"),
            ("YouGov", "YouGov"),
            ("YouGov (registered voters) (US House)", "YouGov (registered voters)"),
            (
                "YouGov (US House) (registered voters)",
                "YouGov (US House) (registered voters)",
            ),
            ("Emerson (US Senate)", "Emerson (US Senate)"),
        ],
    )
    @pytest.mark.parametrize("start", [date(2026, 6, 1), date(2026, 6, 3)])
    def test_generic_ballot_display(
        self,
        pollster: str,
        displayed: str,
        start: date,
    ) -> None:
        usage = LatestPollUsage(pollster, start, date(2026, 6, 3))
        dates = (
            "2026-06-03" if start == date(2026, 6, 3) else "2026-06-01 to 2026-06-03"
        )

        assert latest_poll_snippet(usage, generic_ballot=True) == (
            f"Latest generic-ballot poll used: {displayed} ({dates})"
        )
        assert usage.pollster == pollster

    def test_generic_ballot_option_preserves_candidate_race_label(self) -> None:
        usage = LatestPollUsage(
            "Emerson (US House)",
            date(2026, 6, 3),
            date(2026, 6, 3),
            VANCE_NEWSOM,
        )

        assert latest_poll_snippet(usage, generic_ballot=True) == (
            f"Latest poll used: Emerson (US House) (2026-06-03) — {VANCE_NEWSOM}"
        )


# ── compute_region_diffs — the national-swing fallback ─────────────────────────


class TestComputeRegionDiffs:
    """The national-only-poll case must produce a genuine uniform swing delta."""

    def _run(
        self,
        *,
        seats: list[SeatRef],
        region_by_id: dict[int, Any],
        weighted_sums: dict[tuple[int | None, int], float],
        total_weights: dict[tuple[int | None, int], float],
        baseline_national: dict[int, float],
        baseline_regional: dict[int, dict[int, float]],
        national_totals: dict[int, float] | None = None,
    ) -> tuple[set[int], dict[int, dict[int, float]], list[dict[str, Any]]]:
        return compute_region_diffs(
            seats=seats,
            region_by_id=region_by_id,
            party_name_by_id={DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
            national_party_totals=national_totals
            or {DEMOCRAT: 1000.0, REPUBLICAN: 1000.0},
            weighted_sums=defaultdict(float, weighted_sums),
            total_weights=defaultdict(float, total_weights),
            baseline_national_shares=baseline_national,
            baseline_region_shares=baseline_regional,
        )

    def test_national_poll_applies_same_delta_to_every_region(self) -> None:
        # Two regions with very different baselines. A single national poll (Dem 52 vs
        # a national baseline of 48 → +4) must swing BOTH regions by +4 — not collapse
        # them to the national level.
        seats = [_make_seat(1, 10), _make_seat(2, 20)]
        region_by_id = {
            10: _make_region(10, "New England"),
            20: _make_region(20, "East South Central"),
        }
        _, region_swings, _ = self._run(
            seats=seats,
            region_by_id=region_by_id,
            weighted_sums={(None, DEMOCRAT): 52.0, (None, REPUBLICAN): 46.0},
            total_weights={(None, DEMOCRAT): 1.0, (None, REPUBLICAN): 1.0},
            baseline_national={DEMOCRAT: 48.0, REPUBLICAN: 50.0},
            baseline_regional={
                10: {DEMOCRAT: 65.0, REPUBLICAN: 33.0},
                20: {DEMOCRAT: 35.0, REPUBLICAN: 63.0},
            },
        )
        # Dem national swing = 52 - 48 = +4; Rep = 46 - 50 = -4 — uniform across regions.
        assert region_swings[10][DEMOCRAT] == pytest.approx(4.0)
        assert region_swings[20][DEMOCRAT] == pytest.approx(4.0)
        assert region_swings[10][REPUBLICAN] == pytest.approx(-4.0)
        assert region_swings[20][REPUBLICAN] == pytest.approx(-4.0)

    def test_no_polls_gives_zero_swing(self) -> None:
        seats = [_make_seat(1, 10)]
        _, region_swings, _ = self._run(
            seats=seats,
            region_by_id={10: _make_region(10, "Pacific")},
            weighted_sums={},
            total_weights={},
            baseline_national={DEMOCRAT: 48.0, REPUBLICAN: 50.0},
            baseline_regional={10: {DEMOCRAT: 55.0, REPUBLICAN: 43.0}},
        )
        assert region_swings[10][DEMOCRAT] == pytest.approx(0.0)
        assert region_swings[10][REPUBLICAN] == pytest.approx(0.0)

    @pytest.mark.parametrize(
        ("national", "regional", "expected"),
        [
            ({REPUBLICAN: 50.0}, {}, 0.0),
            ({DEMOCRAT: 0.0, REPUBLICAN: 50.0}, {}, -48.0),
            ({DEMOCRAT: 52.0}, {REPUBLICAN: 35.0}, 4.0),
            ({DEMOCRAT: 52.0}, {DEMOCRAT: 0.0, REPUBLICAN: 35.0}, -55.0),
        ],
        ids=[
            "national-omission",
            "national-zero",
            "regional-omission",
            "regional-zero",
        ],
    )
    def test_omission_and_explicit_zero_have_distinct_meanings(
        self,
        national: dict[int, float],
        regional: dict[int, float],
        expected: float,
    ) -> None:
        sums: dict[tuple[int | None, int], float] = {
            (None, party): share for party, share in national.items()
        }
        sums.update({(10, party): share for party, share in regional.items()})
        _, swings, _ = self._run(
            seats=[_make_seat(1, 10)],
            region_by_id={10: _make_region(10, "Pacific")},
            weighted_sums=sums,
            total_weights=dict.fromkeys(sums, 1.0),
            baseline_national={DEMOCRAT: 48.0, REPUBLICAN: 50.0},
            baseline_regional={10: {DEMOCRAT: 55.0, REPUBLICAN: 43.0}},
        )
        assert swings[10][DEMOCRAT] == pytest.approx(expected)

    def test_regional_poll_overrides_national_fallback(self) -> None:
        # Region 10 has its own poll; region 20 falls back to the national delta.
        seats = [_make_seat(1, 10), _make_seat(2, 20)]
        region_by_id = {
            10: _make_region(10, "Pacific"),
            20: _make_region(20, "Mountain"),
        }
        _, region_swings, _ = self._run(
            seats=seats,
            region_by_id=region_by_id,
            weighted_sums={
                (None, DEMOCRAT): 52.0,
                (10, DEMOCRAT): 60.0,  # region 10 own poll
            },
            total_weights={(None, DEMOCRAT): 1.0, (10, DEMOCRAT): 1.0},
            baseline_national={DEMOCRAT: 48.0},
            baseline_regional={10: {DEMOCRAT: 55.0}, 20: {DEMOCRAT: 40.0}},
        )
        # Region 10 uses its own poll: 60 - 55 = +5.
        assert region_swings[10][DEMOCRAT] == pytest.approx(5.0)
        # Region 20 uses the national delta: 52 - 48 = +4.
        assert region_swings[20][DEMOCRAT] == pytest.approx(4.0)


# ── project_seat_votes ────────────────────────────────────────────────────────


class TestProjectSeatVotes:
    def test_fractional_counts_do_not_reselect_winner_after_rounding(self) -> None:
        projected, winners = project_seat_votes(
            {1: {DEMOCRAT: 5.4, REPUBLICAN: 5.49}},
            {1: 10},
            {DEMOCRAT, REPUBLICAN},
            {},
            {DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
        )
        assert [row["vote_total"] for row in projected] == [5, 5]
        assert (
            next(row for row in projected if row["elected"])["party_id"] == REPUBLICAN
        )
        assert winners == Counter({"Republican": 1})

    def test_swing_flips_a_marginal_seat(self) -> None:
        # Baseline: Rep 5100 / Dem 4900 (turnout 10000) in region 10.
        # A +3 Dem / -3 Rep swing on the shares (49→52, 51→48) → Dem wins.
        seat_totals: dict[int, dict[int, float]] = {
            1: {DEMOCRAT: 4900.0, REPUBLICAN: 5100.0}
        }
        region_by_seat_id: dict[int, int | None] = {1: 10}
        region_swings = {10: {DEMOCRAT: 3.0, REPUBLICAN: -3.0}}
        projected, winners = project_seat_votes(
            seat_totals,
            region_by_seat_id,
            {DEMOCRAT, REPUBLICAN},
            region_swings,
            {DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
        )
        assert winners["Democratic"] == 1
        assert winners["Republican"] == 0
        # Projected values are vote counts, not shares: the seat's total is held at
        # its baseline turnout (10000), and Democrats now lead on the projected count.
        by_party = {row["party_id"]: row["vote_total"] for row in projected}
        assert sum(by_party.values()) == pytest.approx(10000.0, abs=1)
        assert by_party[DEMOCRAT] == pytest.approx(5200.0, abs=1)
        assert by_party[DEMOCRAT] > by_party[REPUBLICAN]

    def test_zero_swing_reproduces_baseline_winner(self) -> None:
        seat_totals: dict[int, dict[int, float]] = {
            1: {DEMOCRAT: 40.0, REPUBLICAN: 60.0}
        }
        projected, winners = project_seat_votes(
            seat_totals,
            {1: 10},
            {DEMOCRAT, REPUBLICAN},
            {10: {DEMOCRAT: 0.0, REPUBLICAN: 0.0}},
            {DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
        )
        assert winners["Republican"] == 1
        winner_rows = [row for row in projected if row["elected"]]
        assert len(winner_rows) == 1 and winner_rows[0]["party_id"] == REPUBLICAN


# ── Senate class allowlist ────────────────────────────────────────────────────


class TestClassStateAllowlist:
    def test_reads_class_2_states_only(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import class_state_allowlist

        snapshot = {
            "schema": "pf-senate-current-v1",
            "seats": [
                {"n": "Georgia", "members": [{"class": 2}, {"class": 3}]},
                {
                    "n": "Arizona",
                    "members": [{"class": 1}, {"class": 3}],
                },  # no Class-2 → excluded
                {"n": "Maine", "members": [{"class": 1}, {"class": 2}]},
            ],
        }
        path = tmp_path / "senate-current.json"
        path.write_text(json.dumps(snapshot), encoding="utf-8")
        allowlist = class_state_allowlist(2, path)
        assert allowlist == frozenset({"Georgia", "Maine"})

    def test_reads_the_requested_class(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import class_state_allowlist

        snapshot = {
            "seats": [
                {"n": "Georgia", "members": [{"class": 2}, {"class": 3}]},
                {"n": "Arizona", "members": [{"class": 1}, {"class": 3}]},
                {"n": "Maine", "members": [{"class": 1}, {"class": 2}]},
            ],
        }
        path = tmp_path / "senate-current.json"
        path.write_text(json.dumps(snapshot), encoding="utf-8")

        assert class_state_allowlist(3, path) == frozenset({"Georgia", "Arizona"})

    def test_an_unknown_class_returns_none(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import class_state_allowlist

        path = tmp_path / "senate-current.json"
        path.write_text(
            json.dumps({"seats": [{"n": "Maine", "members": [{"class": 2}]}]}),
            encoding="utf-8",
        )

        assert class_state_allowlist(None, path) is None

    def test_missing_file_returns_none(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import class_state_allowlist

        assert class_state_allowlist(2, tmp_path / "does-not-exist.json") is None


# ── poll scope: helpers ───────────────────────────────────────────────────────


def _us_spec(
    tmp_path: Path,
    *,
    map_name: str,
    national_poll_map_name: str | None = None,
    tracked_matchup_required: bool = False,
    seat_matchup_policy: Literal["per_seat", "national"] = "per_seat",
) -> UsModelSpec:
    """A spec whose trend files live under ``tmp_path`` — never the repo's own."""
    return UsModelSpec(
        map_name=map_name,
        baseline_election_name=f"baseline for {map_name}",
        election_type="us_test_model",
        election_name_prefix="US Test UNS",
        trend_cache_json=tmp_path / "trends.json",
        trend_cache_meta_json=tmp_path / "trends_meta.json",
        national_poll_map_name=national_poll_map_name,
        tracked_matchup_required=tracked_matchup_required,
        seat_matchup_policy=seat_matchup_policy,
    )


def _parties(db: Database) -> tuple[Party, Party]:
    return db.add_party("Democratic", short_name="D"), db.add_party(
        "Republican", short_name="R"
    )


def _add_poll(
    db: Database,
    *,
    map_id: int,
    pollster: Pollster,
    end: date,
    rows: list[tuple[int, float]] | list[tuple[int, float, str]],
    start: date | None = None,
    seat_id: int | None = None,
    matchup: str | None = None,
    region_id: int | None = None,
) -> int:
    """Store one poll and its rows; ``rows`` may repeat a party (same-party candidates).

    A row is ``(party_id, percentage)``, or ``(party_id, percentage, candidate_name)``
    where the test cares which candidate a figure belongs to.
    """
    poll = db.add_poll(
        pollster.id,
        map_id,
        start or end,
        end,
        matchup=matchup,
        seat_id=seat_id,
    )
    for row in rows:
        candidate_name = row[2] if len(row) == 3 else None
        db.add_poll_row(
            poll.id,
            row[0],
            row[1],
            region_id=region_id,
            candidate_name=candidate_name,
        )
    return int(poll.id)


def _readings(
    db: Database,
    map_id: int,
    *,
    as_of: date,
    since: date | None = None,
    half_life_days: float = 30.0,
    pollster_weights: dict[int, float] | None = None,
    pollster_names: dict[int, str] | None = None,
) -> list[Any]:
    return cast(
        list[Any],
        collect_poll_readings(
            db,
            map_id,
            since or (as_of - timedelta(days=60)),
            as_of,
            half_life_days,
            pollster_weights or {},
            pollster_names or {},
        ),
    )


# ── collect_poll_readings ─────────────────────────────────────────────────────


class TestCollectPollReadings:
    """One reading per poll, with a party's candidate rows summed — not averaged."""

    def test_same_party_rows_are_summed(self, db: Database) -> None:
        # Alaska's top-four: three Republicans and one Democrat on one ballot. The
        # party's share is 25 + 15 + 5 = 45, not the 15-point per-row average.
        dem, rep = _parties(db)
        pollster = db.add_pollster("Alaska Survey", "alaska_survey_us_senate")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 25.0), (rep.id, 15.0), (rep.id, 5.0), (dem.id, 40.0)],
        )

        readings = _readings(db, senate_map.id, as_of=date(2026, 6, 1))

        assert len(readings) == 1
        assert readings[0].shares[rep.id] == pytest.approx(45.0)
        assert readings[0].shares[dem.id] == pytest.approx(40.0)
        # The summing hides how many candidates were polled; the count keeps it.
        assert readings[0].candidate_count == 4

    def test_candidate_shares_name_each_figure(self, db: Database) -> None:
        # Alaska again, with names: the two Republicans are indistinguishable in
        # `shares`, so a missing one can only be spotted per candidate.
        dem, rep = _parties(db)
        pollster = db.add_pollster("Alaska Survey", "alaska_survey_us_senate")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[
                (rep.id, 25.0, "Dan S. Sullivan"),
                (rep.id, 4.0, "Dan J. Sullivan"),
                (dem.id, 44.0, "Mary Peltola"),
            ],
        )

        readings = _readings(db, senate_map.id, as_of=date(2026, 6, 1))

        assert readings[0].shares[rep.id] == pytest.approx(29.0)
        assert readings[0].candidate_count == 3
        assert readings[0].candidate_shares == {
            "dan s. sullivan": pytest.approx(25.0),
            "dan j. sullivan": pytest.approx(4.0),
            "mary peltola": pytest.approx(44.0),
        }

    def test_rows_without_a_candidate_name_leave_the_shares_empty(
        self, db: Database
    ) -> None:
        # A poll stored before candidate names were kept: the count still works.
        dem, rep = _parties(db)
        pollster = db.add_pollster("Old Poll", "old_poll_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 48.0), (rep.id, 47.0)],
        )

        readings = _readings(db, house_map.id, as_of=date(2026, 6, 1))

        assert readings[0].candidate_shares == {}
        assert readings[0].candidate_count == 2

    def test_a_candidate_name_is_matched_case_and_space_insensitively(
        self, db: Database
    ) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("Spacey", "spacey_us_senate")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 45.0, "  Kurt ALME  "), (dem.id, 25.0, "Alani Bankhead")],
        )

        readings = _readings(db, senate_map.id, as_of=date(2026, 6, 1))

        assert readings[0].candidate_shares == {
            "kurt alme": pytest.approx(45.0),
            "alani bankhead": pytest.approx(25.0),
        }

    def test_one_candidates_rows_are_summed_under_their_name(
        self, db: Database
    ) -> None:
        # Defensive: a table that lists a candidate twice must not lose a figure.
        dem, rep = _parties(db)
        pollster = db.add_pollster("Doubler", "doubler_us_senate")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[
                (rep.id, 20.0, "Kurt Alme"),
                (rep.id, 5.0, "Kurt Alme"),
                (dem.id, 30.0, "Alani Bankhead"),
            ],
        )

        readings = _readings(db, senate_map.id, as_of=date(2026, 6, 1))

        assert readings[0].candidate_shares["kurt alme"] == pytest.approx(25.0)

    def test_weight_is_decay_times_pollster_weight(self, db: Database) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("Heavy", "heavy_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 5, 2),
            rows=[(dem.id, 48.0), (rep.id, 47.0)],
        )

        # 30 days old at a 30-day half-life → decay 0.5, times a pollster weight of 2.
        readings = _readings(
            db,
            house_map.id,
            as_of=date(2026, 6, 1),
            half_life_days=30.0,
            pollster_weights={pollster.id: 2.0},
        )

        assert readings[0].weight == pytest.approx(math.exp(-math.log(2.0)) * 2.0)
        assert readings[0].weight == pytest.approx(1.0)

    def test_polls_outside_the_window_are_dropped(self, db: Database) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        for end in (date(2026, 1, 1), date(2026, 6, 1), date(2026, 7, 1)):
            _add_poll(
                db,
                map_id=house_map.id,
                pollster=pollster,
                end=end,
                rows=[(dem.id, 48.0), (rep.id, 47.0)],
            )

        readings = _readings(
            db,
            house_map.id,
            as_of=date(2026, 6, 1),
            since=date(2026, 5, 1),
        )

        assert [reading.fieldwork_end for reading in readings] == [date(2026, 6, 1)]

    def test_regional_rows_stay_on_their_region(self, db: Database) -> None:
        # Region-scoped rows keep their own bucket, so compute_region_diffs still
        # sees a regional poll where one exists.
        dem, rep = _parties(db)
        pollster = db.add_pollster("Regional", "regional_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        region = db.add_region(house_map.id, "Pacific")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 60.0), (rep.id, 35.0)],
            region_id=region.id,
        )

        reading = _readings(db, house_map.id, as_of=date(2026, 6, 1))[0]

        assert reading.shares == {}
        assert reading.region_shares[region.id][dem.id] == pytest.approx(60.0)


# ── resolve_poll_scope ────────────────────────────────────────────────────────


class TestResolvePollScope:
    def test_senate_reads_national_polls_from_the_house_map(
        self, db: Database, tmp_path: Path
    ) -> None:
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        spec = _us_spec(tmp_path, map_name=SENATE_MAP, national_poll_map_name=HOUSE_MAP)

        scope = resolve_poll_scope(db, spec)

        # Polls come from the House map; seats and baseline stay on the Senate map.
        assert scope.national_map_id == house_map.id
        assert scope.national_map_name == HOUSE_MAP
        assert scope.seat_map_id == senate_map.id
        assert scope.seat_map_name == SENATE_MAP
        assert scope.national_matchup is None
        assert scope.seat_matchup_policy == "per_seat"

    def test_shipped_senate_spec_points_at_the_house_map(self) -> None:
        from models.us.run_us_senate_model import SPEC as SENATE_SPEC

        assert SENATE_SPEC.national_poll_map_name == HOUSE_MAP
        assert SENATE_SPEC.tracked_matchup_required is False

    def test_shipped_president_spec_requires_a_matchup(self) -> None:
        from models.us.run_us_presidential_model import SPEC as PRESIDENT_SPEC

        assert PRESIDENT_SPEC.tracked_matchup_required is True
        assert PRESIDENT_SPEC.seat_matchup_policy == "national"
        assert PRESIDENT_SPEC.national_poll_map_name is None

    def test_house_spec_defaults_to_its_own_map(
        self, db: Database, tmp_path: Path
    ) -> None:
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)

        scope = resolve_poll_scope(db, spec)

        assert (scope.national_map_id, scope.seat_map_id) == (
            house_map.id,
            house_map.id,
        )
        assert scope.national_matchup is None

    def test_missing_map_raises_value_error(self, db: Database, tmp_path: Path) -> None:
        spec = _us_spec(tmp_path, map_name=SENATE_MAP, national_poll_map_name=HOUSE_MAP)
        db.add_map(SENATE_MAP, parliament="us_senate")

        with pytest.raises(ValueError, match="National poll map not found"):
            resolve_poll_scope(db, spec)

    def test_president_without_a_tracked_row_raises(
        self, db: Database, tmp_path: Path
    ) -> None:
        db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        spec = _us_spec(tmp_path, map_name=PRESIDENT_MAP, tracked_matchup_required=True)

        with pytest.raises(
            TrackedMatchupMissingError, match="no tracked matchup has been set"
        ):
            resolve_poll_scope(db, spec)

    def test_president_with_a_null_matchup_row_counts_as_ignored(
        self, db: Database, tmp_path: Path
    ) -> None:
        # A manual row with matchup NULL means "ignore this race": distinct from
        # "never configured", but just as unrunnable for the President.
        president_map = db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        db.set_tracked_matchup(president_map.id, None, None, source="manual")
        spec = _us_spec(tmp_path, map_name=PRESIDENT_MAP, tracked_matchup_required=True)

        with pytest.raises(TrackedMatchupMissingError, match="polls are ignored"):
            resolve_poll_scope(db, spec)

    def test_president_with_a_tracked_matchup_resolves(
        self, db: Database, tmp_path: Path
    ) -> None:
        president_map = db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        db.set_tracked_matchup(president_map.id, None, VANCE_NEWSOM, source="manual")
        spec = _us_spec(
            tmp_path,
            map_name=PRESIDENT_MAP,
            tracked_matchup_required=True,
            seat_matchup_policy="national",
        )

        scope = resolve_poll_scope(db, spec)

        assert scope.national_matchup == VANCE_NEWSOM
        assert scope.seat_matchup_policy == "national"

    def test_null_matchup_row_is_tolerated_when_not_required(
        self, db: Database, tmp_path: Path
    ) -> None:
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        db.set_tracked_matchup(house_map.id, None, None, source="manual")
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)

        assert resolve_poll_scope(db, spec).national_matchup is None


# ── aggregate_national ────────────────────────────────────────────────────────


class TestAggregateNational:
    """Only national polls of the tracked matchup feed the national average."""

    @staticmethod
    def _scaffold(db: Database) -> tuple[Party, Party, Pollster, Map, Seat]:
        dem, rep = _parties(db)
        pollster = db.add_pollster("Emerson", "emerson_us_president")
        president_map = db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        nevada = db.add_seat(president_map.id, "Nevada")
        return dem, rep, pollster, president_map, nevada

    def test_seat_polls_and_other_matchups_are_excluded(self, db: Database) -> None:
        dem, rep, pollster, president_map, nevada = self._scaffold(db)
        as_of = date(2028, 6, 1)
        _add_poll(  # the tracked national matchup
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=as_of,
            rows=[(rep.id, 47.0), (dem.id, 45.0)],
            matchup=VANCE_NEWSOM,
        )
        _add_poll(  # a different national matchup from the same page
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=as_of,
            rows=[(rep.id, 10.0), (dem.id, 80.0)],
            matchup="Vance (R) vs Whitmer (D)",
        )
        _add_poll(  # a Nevada state poll of the tracked matchup
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=as_of,
            rows=[(rep.id, 90.0), (dem.id, 5.0)],
            matchup=VANCE_NEWSOM,
            seat_id=nevada.id,
        )

        readings = _readings(db, president_map.id, as_of=as_of)
        weighted_sums, total_weights, latest = aggregate_national(
            readings, VANCE_NEWSOM
        )

        assert weighted_sums[(None, rep.id)] / total_weights[
            (None, rep.id)
        ] == pytest.approx(47.0)
        assert weighted_sums[(None, dem.id)] / total_weights[
            (None, dem.id)
        ] == pytest.approx(45.0)
        assert latest is not None and latest.matchup == VANCE_NEWSOM

    def test_party_only_series_uses_the_null_matchup(self, db: Database) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 48.0), (rep.id, 46.0)],
        )

        readings = _readings(
            db,
            house_map.id,
            as_of=date(2026, 6, 1),
            pollster_names={pollster.id: "YouGov"},
        )
        weighted_sums, total_weights, latest = aggregate_national(readings, None)

        assert weighted_sums[(None, dem.id)] / total_weights[
            (None, dem.id)
        ] == pytest.approx(48.0)
        assert latest is not None and latest.matchup is None
        assert latest_poll_snippet(latest) == "Latest poll used: YouGov (2026-06-01)"

    def test_same_party_rows_reach_the_average_summed(self, db: Database) -> None:
        # The end-to-end version of the Alaska case: 45, not 15.
        dem, rep = _parties(db)
        pollster = db.add_pollster("Alaska Survey", "alaska_survey_us_senate")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 25.0), (rep.id, 15.0), (rep.id, 5.0), (dem.id, 40.0)],
        )

        readings = _readings(db, senate_map.id, as_of=date(2026, 6, 1))
        weighted_sums, total_weights, _ = aggregate_national(readings, None)

        assert weighted_sums[(None, rep.id)] / total_weights[
            (None, rep.id)
        ] == pytest.approx(45.0)

    def test_absent_party_reads_as_zero(self, db: Database) -> None:
        # compute_region_diffs indexes the maps directly, so they must be defaultdicts.
        weighted_sums, total_weights, latest = aggregate_national([], None)

        assert weighted_sums[(None, 999)] == 0.0
        assert total_weights[(None, 999)] == 0.0
        assert latest is None

    def test_regional_rows_key_by_region(self, db: Database) -> None:
        dem, _rep = _parties(db)
        pollster = db.add_pollster("Regional", "regional_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        region = db.add_region(house_map.id, "Pacific")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 60.0)],
            region_id=region.id,
        )

        readings = _readings(db, house_map.id, as_of=date(2026, 6, 1))
        weighted_sums, total_weights, _ = aggregate_national(readings, None)

        assert weighted_sums[(region.id, dem.id)] / total_weights[
            (region.id, dem.id)
        ] == pytest.approx(60.0)
        assert total_weights[(None, dem.id)] == 0.0


# ── candidate_poll_date_bounds: the as-of cap ─────────────────────────────────


def _poll_bounds(
    db: Database,
    scope: _common.PollScope,
    *,
    since_date: date = date(2026, 1, 1),
    as_of_date: date = date(2028, 12, 31),
    include_seat_polls: bool = True,
) -> tuple[date | None, date | None]:
    """First and last admitted endpoints, as ``--rebuild-history`` asks for them.

    The default window is longer than any gap between a test's polls, so every
    earlier poll is in the window each endpoint is judged in.
    """
    first, latest, _ = _common.candidate_poll_date_bounds(
        db,
        scope,
        since_date=since_date,
        as_of_date=as_of_date,
        half_life_days=30.0,
        include_seat_polls=include_seat_polls,
        include_earliest=True,
    )
    return first, latest


def _as_of_cap(
    db: Database, scope: _common.PollScope, *, include_seat_polls: bool = True
) -> date | None:
    """The date an ordinary run is capped to, over the same long window."""
    _, latest, _ = _common.candidate_poll_date_bounds(
        db,
        scope,
        since_date=date(2026, 1, 1),
        as_of_date=date(2028, 12, 31),
        half_life_days=30.0,
        include_seat_polls=include_seat_polls,
    )
    return latest


class TestAsOfCap:
    def test_respects_map_seat_and_matchup(self, db: Database, tmp_path: Path) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("Emerson", "emerson_us_president")
        president_map = db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        nevada = db.add_seat(president_map.id, "Nevada")
        db.set_tracked_matchup(president_map.id, None, VANCE_NEWSOM, source="manual")

        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2028, 5, 1),
            rows=[(rep.id, 47.0), (dem.id, 45.0)],
            matchup=VANCE_NEWSOM,
        )
        for later in (
            {"matchup": "Vance (R) vs Whitmer (D)", "seat_id": None},
            {"matchup": VANCE_NEWSOM, "seat_id": nevada.id},
        ):
            _add_poll(
                db,
                map_id=president_map.id,
                pollster=pollster,
                end=date(2028, 6, 1),
                rows=[(rep.id, 47.0), (dem.id, 45.0)],
                **cast(dict[str, Any], later),
            )

        spec = _us_spec(tmp_path, map_name=PRESIDENT_MAP, tracked_matchup_required=True)
        scope = resolve_poll_scope(db, spec)

        # The later polls are a different matchup and a state poll, so the cap
        # stays on the national tracked series.
        assert _as_of_cap(db, scope) == date(2028, 5, 1)

    def test_none_when_the_series_is_empty(self, db: Database, tmp_path: Path) -> None:
        db.add_map(HOUSE_MAP, parliament="us_house")
        scope = resolve_poll_scope(db, _us_spec(tmp_path, map_name=HOUSE_MAP))

        assert _as_of_cap(db, scope) is None

    def test_senate_cap_follows_the_house_generic_ballot(
        self, db: Database, tmp_path: Path
    ) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        db.add_map(SENATE_MAP, parliament="us_senate")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 10),
            rows=[(dem.id, 48.0), (rep.id, 46.0)],
        )

        spec = _us_spec(tmp_path, map_name=SENATE_MAP, national_poll_map_name=HOUSE_MAP)

        assert _as_of_cap(db, resolve_poll_scope(db, spec)) == date(2026, 6, 10)


# ── main_for_spec: the President with no matchup ──────────────────────────────


class TestMainForSpecWithoutMatchup:
    def test_exits_2_and_writes_nothing(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        president_map = db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        spec = _us_spec(
            tmp_path,
            map_name=PRESIDENT_MAP,
            tracked_matchup_required=True,
            seat_matchup_policy="national",
        )
        monkeypatch.setattr(sys, "argv", ["run_us_presidential_model.py", "--dry-run"])

        exit_code = main_for_spec(spec, db_factory=lambda: db)

        assert exit_code == 2
        assert "tracked matchup" in capsys.readouterr().err
        # Nothing written: no model election, no trend file, no meta file.
        assert list(db.get_elections_for_map(president_map.id)) == []
        assert not spec.trend_cache_json.exists()
        assert not spec.trend_cache_meta_json.exists()

    def test_ignored_race_also_exits_2(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        president_map = db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        db.set_tracked_matchup(president_map.id, None, None, source="manual")
        spec = _us_spec(tmp_path, map_name=PRESIDENT_MAP, tracked_matchup_required=True)
        monkeypatch.setattr(sys, "argv", ["run_us_presidential_model.py", "--dry-run"])

        assert main_for_spec(spec, db_factory=lambda: db) == 2
        assert "polls are ignored" in capsys.readouterr().err

    def test_backfill_range_also_refuses(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # The scope is resolved before the retrospective branch, so --start-date
        # cannot sneak past the missing matchup.
        db.add_map(PRESIDENT_MAP, parliament="us_presidential")
        spec = _us_spec(tmp_path, map_name=PRESIDENT_MAP, tracked_matchup_required=True)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_us_presidential_model.py",
                "--dry-run",
                "--start-date",
                "2028-01-01",
                "--end-date",
                "2028-01-03",
            ],
        )

        assert main_for_spec(spec, db_factory=lambda: db) == 2
        assert not spec.trend_cache_json.exists()


# ── trend-cache meta ──────────────────────────────────────────────────────────


class TestTrendCacheMeta:
    def test_includes_the_matchup_when_set(self, tmp_path: Path) -> None:
        spec = _us_spec(tmp_path, map_name=PRESIDENT_MAP, tracked_matchup_required=True)
        usage = LatestPollUsage(
            pollster="Emerson",
            fieldwork_start=date(2028, 5, 30),
            fieldwork_end=date(2028, 6, 1),
            matchup=VANCE_NEWSOM,
        )

        write_trend_cache_meta(
            spec, date(2028, 6, 1), date(2028, 5, 2), usage, matchup=VANCE_NEWSOM
        )
        payload = json.loads(spec.trend_cache_meta_json.read_text())

        assert payload["matchup"] == VANCE_NEWSOM
        assert VANCE_NEWSOM in payload["latest_poll_snippet"]
        assert payload["latest_poll"]["pollster"] == "Emerson"

    @pytest.mark.parametrize(
        "map_name, election_type, prefix, displayed",
        [
            (
                HOUSE_MAP,
                "us_house_model",
                "Latest generic-ballot poll used",
                "YouGov",
            ),
            (
                SENATE_MAP,
                "us_senate_model",
                "Latest generic-ballot poll used",
                "YouGov",
            ),
            (
                PRESIDENT_MAP,
                "us_presidential_model",
                "Latest poll used",
                "YouGov (US House)",
            ),
        ],
    )
    def test_party_only_label_is_scoped_to_house_and_senate(
        self,
        tmp_path: Path,
        map_name: str,
        election_type: str,
        prefix: str,
        displayed: str,
    ) -> None:
        spec = dataclasses.replace(
            _us_spec(tmp_path, map_name=map_name),
            election_type=election_type,
            target_election_year=2028
            if election_type == "us_presidential_model"
            else None,
        )
        usage = LatestPollUsage("YouGov (US House)", date(2026, 6, 1), date(2026, 6, 3))

        write_trend_cache_meta(spec, date(2026, 6, 3), date(2026, 5, 4), usage)
        payload = json.loads(spec.trend_cache_meta_json.read_text())

        if election_type == "us_presidential_model":
            assert payload.pop("target_election_year") == 2028
        assert payload == {
            "as_of_date": "2026-06-03",
            "since_date": "2026-05-04",
            "matchup": None,
            "latest_poll_snippet": f"{prefix}: {displayed} (2026-06-01 to 2026-06-03)",
            "latest_poll": {
                "pollster": "YouGov (US House)",
                "fieldwork_start": "2026-06-01",
                "fieldwork_end": "2026-06-03",
            },
        }

    def test_party_only_meta_is_otherwise_unchanged(self, tmp_path: Path) -> None:
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
        usage = LatestPollUsage(
            pollster="YouGov",
            fieldwork_start=date(2026, 6, 1),
            fieldwork_end=date(2026, 6, 3),
        )

        write_trend_cache_meta(spec, date(2026, 6, 3), date(2026, 5, 4), usage)
        payload = json.loads(spec.trend_cache_meta_json.read_text())

        assert payload["matchup"] is None
        assert payload["as_of_date"] == "2026-06-03"
        assert payload["since_date"] == "2026-05-04"
        assert (
            payload["latest_poll_snippet"]
            == "Latest poll used: YouGov (2026-06-01 to 2026-06-03)"
        )
        assert payload["latest_poll"] == {
            "pollster": "YouGov",
            "fieldwork_start": "2026-06-01",
            "fieldwork_end": "2026-06-03",
        }


# ── seat blending: shared helpers ─────────────────────────────────────────────


INDEPENDENT = 22
LIBERTARIAN = 23
OTHERS = 25

NE_SENATE = "Ricketts (R) vs Osborn (I)"
NE_HYPOTHETICAL = "Ricketts (R) vs Kleeb (D)"
NE_SENATE_THREE = "Ricketts (R) vs Osborn (I) vs Siadek (L)"


def _us_parties(db: Database) -> tuple[Party, Party, Party, Party]:
    """The four parties a blended US race can involve: D, R, I and the Others bucket."""
    return (
        db.add_party("Democratic", short_name="D"),
        db.add_party("Republican", short_name="R"),
        db.add_party("Independent", short_name="I"),
        db.add_party("Others", short_name="Oth"),
    )


def _reading(
    seat_id: int | None,
    matchup: str | None,
    weight: float,
    shares: dict[int, float],
    *,
    candidate_count: int | None = None,
    candidate_shares: dict[str, float] | None = None,
    end: date = date(2026, 6, 1),
    pollster: str = "Pollster",
) -> Any:
    """A bare :class:`PollReading` for the pure seat-averaging tests.

    ``candidate_count`` defaults to one row per party in ``shares``, and
    ``candidate_shares`` to empty — the shape of a poll stored before candidate
    names were kept, which exercises the count path.
    """
    return SimpleNamespace(
        poll_id=abs(hash((seat_id, matchup, weight, tuple(sorted(shares.items())))))
        % 10_000,
        seat_id=seat_id,
        matchup=matchup,
        weight=weight,
        shares=shares,
        region_shares={},
        pollster=pollster,
        fieldwork_start=end,
        fieldwork_end=end,
        candidate_count=len(shares) if candidate_count is None else candidate_count,
        candidate_shares={} if candidate_shares is None else candidate_shares,
    )


def _average(
    total_weight: float,
    shares: dict[int, float],
    *,
    n_polls: int = 1,
    matchup: str | None = NE_SENATE,
) -> SeatPollAverage:
    return SeatPollAverage(
        total_weight=total_weight, shares=shares, n_polls=n_polls, matchup=matchup
    )


def _seat_map_with_baseline(
    db: Database,
    map_name: str,
    parliament: str,
    seat_baselines: dict[str, dict[int, float]],
) -> tuple[Map, dict[str, Seat]]:
    """Create a map, one region, its seats, and a baseline election with votes.

    The baseline election is named exactly as :func:`_us_spec` expects, so a spec
    built for ``map_name`` resolves against it.
    """
    election_map = db.add_map(map_name, parliament=parliament)
    region = db.add_region(election_map.id, "Mountain")
    election = db.add_election(
        election_map.id, 2020, f"baseline for {map_name}", ElectionType.us_senate
    )
    seats: dict[str, Seat] = {}
    for seat_name, votes in seat_baselines.items():
        seat = db.add_seat(election_map.id, seat_name, region_id=region.id)
        seats[seat_name] = seat
        for party_id, total in votes.items():
            db.add_vote(election.id, seat.id, party_id=party_id, vote_total=total)
    return election_map, seats


def _cfg(
    spec: UsModelSpec,
    *,
    as_of: date = date(2026, 6, 1),
    seat_prior_weight: float = 1.0,
    ignore_seat_polls: bool = False,
) -> UsSimulationConfig:
    """A dry-run single-date config: nothing is written to the DB or to disk."""
    return UsSimulationConfig(
        spec=spec,
        as_of_date=as_of,
        since_date=as_of - timedelta(days=60),
        half_life_days=30.0,
        dry_run=True,
        seat_prior_weight=seat_prior_weight,
        ignore_seat_polls=ignore_seat_polls,
    )


def _shares_by_party(
    projected_votes: list[dict[str, Any]], seat_id: int
) -> dict[int, float]:
    """Projected percentage shares for one seat, recovered from its vote counts."""
    rows = [row for row in projected_votes if int(row["seat_id"]) == seat_id]
    total = sum(float(row["vote_total"]) for row in rows)
    return {
        int(row["party_id"]): float(row["vote_total"]) / total * 100.0 for row in rows
    }


def _vote_rows(
    projected_votes: list[dict[str, Any]],
) -> dict[tuple[int, int], tuple[float, bool]]:
    """Projected votes as a comparable mapping, independent of row order."""
    return {
        (int(row["seat_id"]), int(row["party_id"])): (
            float(row["vote_total"]),
            bool(row["elected"]),
        )
        for row in projected_votes
    }


# ── decided-vote rescaling ────────────────────────────────────────────────────


class TestDecidedVoteShares:
    def test_named_candidates_are_scaled_to_100(self) -> None:
        # 45 / 40 with 15 undecided: the undecideds are never imported, so the
        # poll is read as 52.9 / 47.1 of the decided vote.
        assert decided_vote_shares({21: 45.0, 22: 40.0}) == pytest.approx(
            {21: 45.0 / 85.0 * 100.0, 22: 40.0 / 85.0 * 100.0}
        )

    def test_an_already_decided_poll_is_unchanged(self) -> None:
        assert decided_vote_shares({21: 52.0, 20: 48.0}) == pytest.approx(
            {21: 52.0, 20: 48.0}
        )

    def test_empty_and_zero_readings_are_dropped(self) -> None:
        assert decided_vote_shares({}) == {}
        assert decided_vote_shares({21: 0.0}) == {}


# ── alpha ─────────────────────────────────────────────────────────────────────


class TestPollBlendAlpha:
    def test_no_weight_means_no_polls(self) -> None:
        assert poll_blend_alpha(0.0, 1.0) == 0.0

    def test_zero_prior_trusts_the_polls_outright(self) -> None:
        assert poll_blend_alpha(0.25, 0.0) == 1.0

    def test_weight_equal_to_the_prior_is_the_midpoint(self) -> None:
        assert poll_blend_alpha(2.0, 2.0) == pytest.approx(0.5)

    def test_three_fresh_polls_at_the_default_prior(self) -> None:
        assert poll_blend_alpha(3.0, 1.0) == pytest.approx(0.75)

    def test_a_negative_prior_cannot_create_a_pole(self) -> None:
        # The CLI rejects a negative k; this guards the direct-construction path,
        # where W = -k would otherwise divide by zero.
        assert poll_blend_alpha(2.0, -2.0) == 1.0

    def test_zero_weight_and_zero_prior_is_still_the_fallback(self) -> None:
        assert poll_blend_alpha(0.0, 0.0) == 0.0


# ── the "Others" bucket ───────────────────────────────────────────────────────


class TestIsOthersParty:
    @pytest.mark.parametrize("name", ["Others", "others", " OTHER ", "Other"])
    def test_catch_all_names(self, name: str) -> None:
        assert is_others_party(name) is True

    @pytest.mark.parametrize(
        "name", ["Independent", "Libertarian", "US Green", "", "Democratic"]
    )
    def test_named_parties_are_not_others(self, name: str) -> None:
        assert is_others_party(name) is False


# ── baseline_shares_for_seat ──────────────────────────────────────────────────


class TestBaselineSharesForSeat:
    def test_counts_become_percentages(self) -> None:
        assert baseline_shares_for_seat({21: 600.0, 20: 400.0}) == pytest.approx(
            {21: 60.0, 20: 40.0}
        )

    def test_empty_baseline_is_empty(self) -> None:
        assert baseline_shares_for_seat({}) == {}
        assert baseline_shares_for_seat({21: 0.0}) == {}


# ── aggregate_seat_polls ──────────────────────────────────────────────────────


class TestAggregateSeatPolls:
    def test_per_seat_matchup_filters_hypotheticals_and_national_rows(self) -> None:
        readings = [
            _reading(7, NE_SENATE, 1.0, {21: 45.0, 22: 40.0}),
            _reading(7, NE_HYPOTHETICAL, 1.0, {21: 60.0, 20: 30.0}),  # wrong matchup
            _reading(None, None, 1.0, {21: 50.0, 20: 50.0}),  # national series
        ]

        averages = aggregate_seat_polls(
            readings,
            seat_matchups={7: NE_SENATE},
            national_matchup=None,
            policy="per_seat",
        )

        assert set(averages) == {7}
        assert averages[7].n_polls == 1
        assert averages[7].matchup == NE_SENATE
        assert set(averages[7].shares) == {21, 22}

    def test_untracked_seat_contributes_nothing(self) -> None:
        readings = [_reading(7, NE_SENATE, 1.0, {21: 45.0, 22: 40.0})]

        assert (
            aggregate_seat_polls(
                readings, seat_matchups={}, national_matchup=None, policy="per_seat"
            )
            == {}
        )

    def test_null_matchup_row_ignores_the_race(self) -> None:
        # The deliberate "ignore this race" marker: the seat has polls and they
        # are dropped, rather than one of its pairings being picked at random.
        readings = [
            _reading(7, NE_SENATE, 1.0, {21: 45.0, 22: 40.0}),
            _reading(7, None, 1.0, {21: 45.0, 20: 40.0}),
        ]

        assert (
            aggregate_seat_polls(
                readings,
                seat_matchups={7: None},
                national_matchup=None,
                policy="per_seat",
            )
            == {}
        )

    def test_national_policy_follows_the_national_matchup(self) -> None:
        # The President: a statewide poll is the same head-to-head as the national
        # one, so no per-seat tracked row is needed.
        readings = [
            _reading(7, VANCE_NEWSOM, 1.0, {21: 47.0, 20: 45.0}),
            _reading(7, "Vance (R) vs Whitmer (D)", 1.0, {21: 49.0, 20: 43.0}),
        ]

        averages = aggregate_seat_polls(
            readings,
            seat_matchups={},
            national_matchup=VANCE_NEWSOM,
            policy="national",
        )

        assert averages[7].n_polls == 1
        assert averages[7].matchup == VANCE_NEWSOM

    def test_national_policy_still_honours_a_null_row(self) -> None:
        readings = [_reading(7, VANCE_NEWSOM, 1.0, {21: 47.0, 20: 45.0})]

        assert (
            aggregate_seat_polls(
                readings,
                seat_matchups={7: None},
                national_matchup=VANCE_NEWSOM,
                policy="national",
            )
            == {}
        )

    def test_weight_is_per_seat_and_shares_are_weighted_means(self) -> None:
        # Two polls of the same pairing at weights 1 and 3: W counts both, and
        # each party's share is the weight-averaged decided share.
        readings = [
            _reading(7, NE_SENATE, 1.0, {21: 50.0, 22: 50.0}),
            _reading(7, NE_SENATE, 3.0, {21: 40.0, 22: 60.0}),
        ]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={7: NE_SENATE},
            national_matchup=None,
            policy="per_seat",
        )[7]

        assert average.total_weight == pytest.approx(4.0)
        assert average.n_polls == 2
        assert average.shares[21] == pytest.approx((50.0 * 1.0 + 40.0 * 3.0) / 4.0)
        assert average.shares[22] == pytest.approx((50.0 * 1.0 + 60.0 * 3.0) / 4.0)

    def test_readings_are_rescaled_to_decided_vote_before_averaging(self) -> None:
        # One poll leaves 15 % undecided, the other 8 %. Averaging the raw numbers
        # would put the seat below 100 and read as a swing against everyone.
        readings = [
            _reading(7, NE_SENATE, 1.0, {21: 45.0, 22: 40.0}),
            _reading(7, NE_SENATE, 1.0, {21: 48.0, 22: 44.0}),
        ]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={7: NE_SENATE},
            national_matchup=None,
            policy="per_seat",
        )[7]

        assert sum(average.shares.values()) == pytest.approx(100.0)
        assert average.shares[21] == pytest.approx(
            (45.0 / 85.0 * 100.0 + 48.0 / 92.0 * 100.0) / 2.0
        )

    def test_alaska_same_party_summation_survives_the_rescale(
        self, db: Database
    ) -> None:
        # Piece 8 sums a party's candidate rows within a poll. Through blending
        # that must stay a sum: Alaska's three Republicans are 45 of 85 decided
        # (52.9 %), not the 17.6 % a per-row average would give.
        dem, rep, _independent, _others = _us_parties(db)
        pollster = db.add_pollster("Alaska Survey", "alaska_survey_us_senate")
        senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
        alaska = db.add_seat(senate_map.id, "Alaska")
        matchup = "Sullivan (R) vs Peltola (D)"
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 25.0), (rep.id, 15.0), (rep.id, 5.0), (dem.id, 40.0)],
            seat_id=alaska.id,
            matchup=matchup,
        )

        average = aggregate_seat_polls(
            _readings(db, senate_map.id, as_of=date(2026, 6, 1)),
            seat_matchups={alaska.id: matchup},
            national_matchup=None,
            policy="per_seat",
        )[alaska.id]

        assert average.shares[rep.id] == pytest.approx(45.0 / 85.0 * 100.0)
        assert average.shares[dem.id] == pytest.approx(40.0 / 85.0 * 100.0)

    def test_a_reading_with_only_region_rows_is_skipped(self) -> None:
        empty = _reading(7, NE_SENATE, 1.0, {})

        assert (
            aggregate_seat_polls(
                [empty],
                seat_matchups={7: NE_SENATE},
                national_matchup=None,
                policy="per_seat",
            )
            == {}
        )


# ── seat_parent_ids ───────────────────────────────────────────────────────────


class TestSeatParentIds:
    def test_district_seats_point_at_their_state(self) -> None:
        seats = [
            SeatRef(id=1, region_id=10, seat_name="Maine"),
            SeatRef(id=2, region_id=10, seat_name="Maine CD-1"),
            SeatRef(id=3, region_id=10, seat_name="Maine CD-2"),
            SeatRef(id=4, region_id=11, seat_name="Nevada"),
        ]

        assert seat_parent_ids(seats) == {2: 1, 3: 1}

    def test_a_district_without_its_state_has_no_parent(self) -> None:
        assert (
            seat_parent_ids([SeatRef(id=3, region_id=10, seat_name="Maine CD-2")]) == {}
        )


# ── blend_seat_swings ─────────────────────────────────────────────────────────


class TestBlendSeatSwings:
    """``swing = α·(target − base) + (1 − α)·fallback``."""

    @staticmethod
    def _blend(
        *,
        seat_averages: dict[int, SeatPollAverage],
        baselines: dict[int, dict[int, float]] | None = None,
        region_swings: dict[int, dict[int, float]] | None = None,
        parents: dict[int, int] | None = None,
        prior_weight: float = 1.0,
        party_universe: set[int] | None = None,
        party_names: dict[int, str] | None = None,
        region_by_seat_id: dict[int, int | None] | None = None,
    ) -> dict[int, dict[int, float]]:
        return blend_seat_swings(
            seat_averages=seat_averages,
            seat_party_vote_totals=baselines
            if baselines is not None
            else {1: {REPUBLICAN: 600.0, DEMOCRAT: 400.0}},
            region_by_seat_id=region_by_seat_id
            if region_by_seat_id is not None
            else {1: 10},
            region_swings=region_swings
            if region_swings is not None
            else {10: {REPUBLICAN: -10.0, DEMOCRAT: 10.0}},
            party_universe=party_universe or {DEMOCRAT, REPUBLICAN, INDEPENDENT},
            party_name_by_id=party_names
            or {
                DEMOCRAT: "Democratic",
                REPUBLICAN: "Republican",
                INDEPENDENT: "Independent",
                OTHERS: "Others",
            },
            parent_seat_by_id=parents or {},
            prior_weight=prior_weight,
        )

    def test_no_poll_weight_leaves_the_region_swing_alone(self) -> None:
        # W = 0 is also the "no polls at all" case, which must not appear in the
        # result at all: project_seat_votes then reads the region swing directly.
        assert self._blend(seat_averages={1: _average(0.0, {REPUBLICAN: 55.0})})[
            1
        ] == pytest.approx({REPUBLICAN: -10.0, DEMOCRAT: 10.0, INDEPENDENT: 0.0})

    def test_unpolled_seats_are_absent_from_the_result(self) -> None:
        assert self._blend(seat_averages={}) == {}

    def test_zero_prior_gives_pure_polls(self) -> None:
        # α = 1: the seat's swing is exactly poll − baseline, with no trace of the
        # region swing left.
        swings = self._blend(
            seat_averages={1: _average(2.0, {REPUBLICAN: 52.0, DEMOCRAT: 48.0})},
            prior_weight=0.0,
        )[1]

        assert swings[REPUBLICAN] == pytest.approx(52.0 - 60.0)
        assert swings[DEMOCRAT] == pytest.approx(48.0 - 40.0)
        assert swings[INDEPENDENT] == pytest.approx(0.0)  # absent → target 0, base 0

    def test_weight_equal_to_the_prior_is_the_exact_midpoint(self) -> None:
        # W = k = 1 → α = 0.5, so each party lands halfway between its poll-implied
        # swing and its region swing.
        swings = self._blend(
            seat_averages={1: _average(1.0, {REPUBLICAN: 52.0, DEMOCRAT: 48.0})},
            prior_weight=1.0,
        )[1]

        assert swings[REPUBLICAN] == pytest.approx(0.5 * (52.0 - 60.0) + 0.5 * -10.0)
        assert swings[DEMOCRAT] == pytest.approx(0.5 * (48.0 - 40.0) + 0.5 * 10.0)

    def test_nebraska_shape_decays_the_absent_democrat_and_raises_the_independent(
        self,
    ) -> None:
        # Two full-weight polls of Ricketts (R) vs Osborn (I) — no Democrat on the
        # ballot. W = 2, k = 1 → α = 2/3.
        swings = self._blend(
            seat_averages={
                1: _average(2.0, {REPUBLICAN: 52.5, INDEPENDENT: 47.5}, n_polls=2)
            }
        )[1]
        alpha = 2.0 / 3.0

        assert swings[REPUBLICAN] == pytest.approx(
            alpha * (52.5 - 60.0) + (1 - alpha) * -10.0
        )
        # The Democrat is absent from the polls, so the target is 0: the swing
        # eats two thirds of the 40-point baseline, rather than following the
        # national Democratic gain.
        assert swings[DEMOCRAT] == pytest.approx(
            alpha * (0.0 - 40.0) + (1 - alpha) * 10.0
        )
        assert swings[DEMOCRAT] < -20.0
        # The independent has no baseline at all and rises from nothing.
        assert swings[INDEPENDENT] == pytest.approx(alpha * 47.5)
        # The blended swings still sum to zero, so the projection renormalises to
        # the same turnout it started with.
        assert sum(swings.values()) == pytest.approx(0.0)

    def test_others_keeps_the_fallback_instead_of_decaying(self) -> None:
        # "Other" is never an imported column, so its absence from a seat's polls
        # is no evidence: it keeps the region swing while the absent Democrat does not.
        swings = self._blend(
            seat_averages={1: _average(2.0, {REPUBLICAN: 52.5, INDEPENDENT: 47.5})},
            baselines={1: {REPUBLICAN: 550.0, DEMOCRAT: 400.0, OTHERS: 50.0}},
            region_swings={10: {REPUBLICAN: -10.0, DEMOCRAT: 8.0, OTHERS: 2.0}},
            party_universe={DEMOCRAT, REPUBLICAN, INDEPENDENT, OTHERS},
        )[1]

        assert swings[OTHERS] == pytest.approx(2.0)
        assert swings[DEMOCRAT] < 0.0

    def test_others_present_in_the_polls_is_blended_like_any_party(self) -> None:
        swings = self._blend(
            seat_averages={
                1: _average(2.0, {REPUBLICAN: 50.0, DEMOCRAT: 45.0, OTHERS: 5.0})
            },
            baselines={1: {REPUBLICAN: 550.0, DEMOCRAT: 400.0, OTHERS: 50.0}},
            region_swings={10: {REPUBLICAN: -10.0, DEMOCRAT: 8.0, OTHERS: 2.0}},
            party_universe={DEMOCRAT, REPUBLICAN, OTHERS},
            prior_weight=0.0,
        )[1]

        assert swings[OTHERS] == pytest.approx(5.0 - 5.0)

    def test_a_district_inherits_its_parents_blended_swing(self) -> None:
        # Maine CD-2 has no polls of its own, so it takes Maine's *blended* swing,
        # not the region's — Maine's polls carry into its districts.
        maine, cd1, cd2 = 1, 2, 3
        swings = self._blend(
            seat_averages={maine: _average(1.0, {REPUBLICAN: 52.0, DEMOCRAT: 48.0})},
            baselines={
                maine: {REPUBLICAN: 600.0, DEMOCRAT: 400.0},
                cd1: {REPUBLICAN: 300.0, DEMOCRAT: 700.0},
                cd2: {REPUBLICAN: 700.0, DEMOCRAT: 300.0},
            },
            region_by_seat_id={maine: 10, cd1: 10, cd2: 10},
            parents={cd1: maine, cd2: maine},
        )

        assert swings[cd2] == pytest.approx(swings[maine])
        assert swings[cd1] == pytest.approx(swings[maine])
        # And it is genuinely different from the region swing it would otherwise take.
        assert swings[cd2][REPUBLICAN] != pytest.approx(-10.0)

    def test_a_districts_own_polls_override_the_inherited_swing(self) -> None:
        maine, cd2 = 1, 3
        swings = self._blend(
            seat_averages={
                maine: _average(1.0, {REPUBLICAN: 52.0, DEMOCRAT: 48.0}),
                cd2: _average(1.0, {REPUBLICAN: 60.0, DEMOCRAT: 40.0}),
            },
            baselines={
                maine: {REPUBLICAN: 600.0, DEMOCRAT: 400.0},
                cd2: {REPUBLICAN: 700.0, DEMOCRAT: 300.0},
            },
            region_by_seat_id={maine: 10, cd2: 10},
            parents={cd2: maine},
        )

        # α = 0.5 against the parent's blended swing as the fallback, not the region's.
        assert swings[cd2][REPUBLICAN] == pytest.approx(
            0.5 * (60.0 - 70.0) + 0.5 * swings[maine][REPUBLICAN]
        )
        assert swings[cd2] != pytest.approx(swings[maine])

    def test_a_district_is_blended_after_its_parent_whatever_the_seat_order(
        self,
    ) -> None:
        # The child is keyed first and has the lower id, so a naive iteration
        # would blend it before the parent existed and it would inherit nothing.
        cd2, maine = 1, 2
        swings = self._blend(
            seat_averages={maine: _average(1.0, {REPUBLICAN: 52.0, DEMOCRAT: 48.0})},
            baselines={
                cd2: {REPUBLICAN: 700.0, DEMOCRAT: 300.0},
                maine: {REPUBLICAN: 600.0, DEMOCRAT: 400.0},
            },
            region_by_seat_id={cd2: 10, maine: 10},
            parents={cd2: maine},
        )

        assert swings[cd2] == pytest.approx(swings[maine])

    def test_a_district_whose_parent_has_no_polls_keeps_the_region_swing(self) -> None:
        maine, cd2 = 1, 3
        swings = self._blend(
            seat_averages={},
            baselines={
                maine: {REPUBLICAN: 600.0, DEMOCRAT: 400.0},
                cd2: {REPUBLICAN: 700.0},
            },
            region_by_seat_id={maine: 10, cd2: 10},
            parents={cd2: maine},
        )

        assert swings == {}


# ── project_seat_votes with blended seat swings ───────────────────────────────


class TestProjectSeatVotesWithSeatSwings:
    def test_a_blended_seat_uses_its_own_swing(self) -> None:
        projected, winners = project_seat_votes(
            {
                1: {DEMOCRAT: 4900.0, REPUBLICAN: 5100.0},
                2: {DEMOCRAT: 4900.0, REPUBLICAN: 5100.0},
            },
            {1: 10, 2: 10},
            {DEMOCRAT, REPUBLICAN},
            {10: {DEMOCRAT: 0.0, REPUBLICAN: 0.0}},
            {DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
            seat_swings={1: {DEMOCRAT: 5.0, REPUBLICAN: -5.0}},
        )

        # Seat 1 follows its own polls and flips; seat 2 keeps the region swing.
        assert _shares_by_party(projected, 1)[DEMOCRAT] == pytest.approx(54.0, abs=0.1)
        assert _shares_by_party(projected, 2)[DEMOCRAT] == pytest.approx(49.0, abs=0.1)
        assert winners["Democratic"] == 1 and winners["Republican"] == 1

    def test_clamping_and_renormalisation_are_unchanged(self) -> None:
        # A swing that would take a party below zero is clamped, and the survivors
        # are renormalised to 100 — exactly as with a region swing.
        projected, _ = project_seat_votes(
            {1: {DEMOCRAT: 1000.0, REPUBLICAN: 9000.0}},
            {1: 10},
            {DEMOCRAT, REPUBLICAN},
            {10: {}},
            {DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
            seat_swings={1: {DEMOCRAT: -50.0, REPUBLICAN: 0.0}},
        )
        shares = _shares_by_party(projected, 1)

        assert shares[DEMOCRAT] == pytest.approx(0.0)
        assert shares[REPUBLICAN] == pytest.approx(100.0)

    def test_an_empty_seat_swings_map_is_the_old_behaviour(self) -> None:
        arguments: tuple[Any, Any, Any, Any, Any] = (
            {1: {DEMOCRAT: 4900.0, REPUBLICAN: 5100.0}},
            {1: 10},
            {DEMOCRAT, REPUBLICAN},
            {10: {DEMOCRAT: 3.0, REPUBLICAN: -3.0}},
            {DEMOCRAT: "Democratic", REPUBLICAN: "Republican"},
        )

        assert project_seat_votes(*arguments, seat_swings={}) == project_seat_votes(
            *arguments
        )


# ── SEAT_POLL diagnostics ─────────────────────────────────────────────────────


class TestSeatPollDiagnostics:
    def test_one_line_per_polled_seat_sorted_by_name(self) -> None:
        lines = format_seat_poll_diagnostics(
            {
                7: _average(2.0, {REPUBLICAN: 52.5}, n_polls=2),
                3: _average(1.0, {REPUBLICAN: 60.0}, matchup=None),
            },
            {7: "Nebraska", 3: "Alaska"},
            1.0,
        )

        assert lines == [
            "SEAT_POLL Alaska n=1 W=1.000 alpha=0.500 matchup=(none)",
            f"SEAT_POLL Nebraska n=2 W=2.000 alpha=0.667 matchup={NE_SENATE}",
        ]

    def test_no_polled_seats_means_no_lines(self) -> None:
        assert format_seat_poll_diagnostics({}, {}, 1.0) == []


# ── CLI flags ─────────────────────────────────────────────────────────────────


class TestSeatBlendingCliFlags:
    def _parser(self, tmp_path: Path) -> Any:
        return build_arg_parser(_us_spec(tmp_path, map_name=SENATE_MAP))

    def test_defaults(self, tmp_path: Path) -> None:
        args = self._parser(tmp_path).parse_args([])

        assert args.seat_prior_weight == pytest.approx(1.0)
        assert args.ignore_seat_polls is False

    def test_zero_prior_weight_is_accepted(self, tmp_path: Path) -> None:
        assert (
            self._parser(tmp_path)
            .parse_args(["--seat-prior-weight", "0"])
            .seat_prior_weight
            == 0.0
        )

    def test_a_negative_prior_weight_is_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit):
            self._parser(tmp_path).parse_args(["--seat-prior-weight", "-1"])

    def test_a_non_numeric_prior_weight_is_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit):
            self._parser(tmp_path).parse_args(["--seat-prior-weight", "heavy"])

    def test_ignore_seat_polls_is_a_flag(self, tmp_path: Path) -> None:
        assert (
            self._parser(tmp_path).parse_args(["--ignore-seat-polls"]).ignore_seat_polls
            is True
        )


# ── run_simulation: seat polls end to end ─────────────────────────────────────


class TestRunSimulationSeatBlending:
    """The whole path: DB polls → tracked matchup → blend → projected seats."""

    @staticmethod
    def _senate_world(db: Database, tmp_path: Path) -> Any:
        """A Senate map (Nebraska + Wyoming) with a House generic-ballot series.

        Baselines are R 60 / D 40 in both seats; the generic ballot is D 50 / R 50,
        so the uniform swing is R −10 / D +10 everywhere. Returned as a namespace
        rather than a seven-tuple, so each test names only what it uses.
        """
        dem, rep, independent, _others = _us_parties(db)
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 50.0), (rep.id, 50.0)],
        )
        senate_map, seats = _seat_map_with_baseline(
            db,
            SENATE_MAP,
            "us_senate",
            {
                "Nebraska": {rep.id: 600.0, dem.id: 400.0},
                "Wyoming": {rep.id: 600.0, dem.id: 400.0},
            },
        )
        return SimpleNamespace(
            spec=_us_spec(
                tmp_path, map_name=SENATE_MAP, national_poll_map_name=HOUSE_MAP
            ),
            map_id=senate_map.id,
            seats=seats,
            nebraska=seats["Nebraska"],
            wyoming=seats["Wyoming"],
            dem=dem,
            rep=rep,
            independent=independent,
            pollster=pollster,
        )

    def test_nebraska_shape_worked_example(self, db: Database, tmp_path: Path) -> None:
        # Two full-weight polls of Ricketts (R) vs Osborn (I), 15 % and 8 %
        # undecided. Decided shares average to R 52.56 / I 47.44, W = 2, α = 2/3.
        world = self._senate_world(db, tmp_path)
        spec, nebraska, rep, dem = world.spec, world.nebraska, world.rep, world.dem
        db.set_tracked_matchup(world.map_id, nebraska.id, NE_SENATE, source="auto")
        for rows in (
            [(rep.id, 45.0), (world.independent.id, 40.0)],
            [(rep.id, 48.0), (world.independent.id, 44.0)],
        ):
            _add_poll(
                db,
                map_id=world.map_id,
                pollster=world.pollster,
                end=date(2026, 6, 1),
                rows=rows,
                seat_id=nebraska.id,
                matchup=NE_SENATE,
            )

        _, projected, _, _, _, _, diagnostics = run_simulation(db, _cfg(spec))
        shares = _shares_by_party(projected, nebraska.id)

        alpha = 2.0 / 3.0
        poll_rep = (45.0 / 85.0 * 100.0 + 48.0 / 92.0 * 100.0) / 2.0
        poll_ind = (40.0 / 85.0 * 100.0 + 44.0 / 92.0 * 100.0) / 2.0
        assert shares[rep.id] == pytest.approx(
            60.0 + alpha * (poll_rep - 60.0) + (1 - alpha) * -10.0, abs=0.1
        )
        assert shares[dem.id] == pytest.approx(
            40.0 + alpha * (0.0 - 40.0) + (1 - alpha) * 10.0, abs=0.1
        )
        assert shares[world.independent.id] == pytest.approx(alpha * poll_ind, abs=0.1)
        # Wyoming has no polls and keeps the uniform swing exactly.
        wyoming_shares = _shares_by_party(projected, world.wyoming.id)
        assert wyoming_shares[rep.id] == pytest.approx(50.0, abs=0.1)
        assert diagnostics == [
            f"SEAT_POLL Nebraska n=2 W=2.000 alpha=0.667 matchup={NE_SENATE}"
        ]

    def test_the_winner_flips_only_when_the_polls_are_strong_enough(
        self, db: Database, tmp_path: Path
    ) -> None:
        # One poll putting Osborn 65-35 among decided voters, against a 60/40
        # Republican baseline and a national swing of R −10. At k = 0.25 (α = 0.8)
        # that is enough to elect him; at k = 9 (α = 0.1) the prior holds and the
        # Republican survives on identical polling. The flip is the prior's doing,
        # not the poll's.
        world = self._senate_world(db, tmp_path)
        spec, senate_map_id, seats = world.spec, world.map_id, world.seats
        rep, independent, pollster = world.rep, world.independent, world.pollster
        nebraska = seats["Nebraska"]
        db.set_tracked_matchup(senate_map_id, nebraska.id, NE_SENATE, source="auto")
        _add_poll(
            db,
            map_id=senate_map_id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 35.0), (independent.id, 65.0)],
            seat_id=nebraska.id,
            matchup=NE_SENATE,
        )

        _, flipped, _, _, _, _, _ = run_simulation(
            db, _cfg(spec, seat_prior_weight=0.25)
        )
        _, held, _, _, _, _, _ = run_simulation(db, _cfg(spec, seat_prior_weight=9.0))

        assert _vote_rows(flipped)[(nebraska.id, independent.id)][1] is True
        assert _vote_rows(flipped)[(nebraska.id, rep.id)][1] is False
        assert _vote_rows(held)[(nebraska.id, rep.id)][1] is True
        assert _vote_rows(held)[(nebraska.id, independent.id)][1] is False

    def test_an_untracked_race_is_ignored(self, db: Database, tmp_path: Path) -> None:
        world = self._senate_world(db, tmp_path)
        spec, senate_map_id, seats = world.spec, world.map_id, world.seats
        rep, independent, pollster = world.rep, world.independent, world.pollster
        _add_poll(
            db,
            map_id=senate_map_id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 35.0), (independent.id, 65.0)],
            seat_id=seats["Nebraska"].id,
            matchup=NE_SENATE,
        )

        _, projected, _, _, _, _, diagnostics = run_simulation(db, _cfg(spec))

        assert diagnostics == []
        assert _shares_by_party(projected, seats["Nebraska"].id)[
            rep.id
        ] == pytest.approx(50.0, abs=0.1)

    def test_a_tracked_row_for_another_matchup_ignores_the_poll(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._senate_world(db, tmp_path)
        spec, senate_map_id, seats = world.spec, world.map_id, world.seats
        dem, rep, independent, pollster = (
            world.dem,
            world.rep,
            world.independent,
            world.pollster,
        )
        nebraska = seats["Nebraska"]
        db.set_tracked_matchup(
            senate_map_id, nebraska.id, NE_HYPOTHETICAL, source="manual"
        )
        _add_poll(
            db,
            map_id=senate_map_id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 35.0), (independent.id, 65.0)],
            seat_id=nebraska.id,
            matchup=NE_SENATE,
        )
        _add_poll(
            db,
            map_id=senate_map_id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 55.0), (dem.id, 45.0)],
            seat_id=nebraska.id,
            matchup=NE_HYPOTHETICAL,
        )

        _, projected, _, _, _, _, diagnostics = run_simulation(db, _cfg(spec))
        shares = _shares_by_party(projected, nebraska.id)

        assert diagnostics == [
            f"SEAT_POLL Nebraska n=1 W=1.000 alpha=0.500 matchup={NE_HYPOTHETICAL}"
        ]
        assert shares.get(independent.id, 0.0) == pytest.approx(0.0)
        assert shares[rep.id] == pytest.approx(
            60.0 + 0.5 * (55.0 - 60.0) + 0.5 * -10.0, abs=0.1
        )

    def test_a_manual_null_row_ignores_the_race(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._senate_world(db, tmp_path)
        spec, senate_map_id, seats = world.spec, world.map_id, world.seats
        rep, independent, pollster = world.rep, world.independent, world.pollster
        nebraska = seats["Nebraska"]
        db.set_tracked_matchup(senate_map_id, nebraska.id, NE_SENATE, source="auto")
        _add_poll(
            db,
            map_id=senate_map_id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 35.0), (independent.id, 65.0)],
            seat_id=nebraska.id,
            matchup=NE_SENATE,
        )
        db.set_tracked_matchup(senate_map_id, nebraska.id, None, source="manual")

        _, projected, _, _, _, _, diagnostics = run_simulation(db, _cfg(spec))

        assert diagnostics == []
        assert _shares_by_party(projected, nebraska.id)[rep.id] == pytest.approx(
            50.0, abs=0.1
        )

    def test_ignore_seat_polls_reproduces_the_uniform_swing_projection(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._senate_world(db, tmp_path)
        spec, senate_map_id, seats = world.spec, world.map_id, world.seats
        rep, independent, pollster = world.rep, world.independent, world.pollster
        nebraska = seats["Nebraska"]
        db.set_tracked_matchup(senate_map_id, nebraska.id, NE_SENATE, source="auto")
        _add_poll(
            db,
            map_id=senate_map_id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 35.0), (independent.id, 65.0)],
            seat_id=nebraska.id,
            matchup=NE_SENATE,
        )

        _, blended, _, _, _, _, _ = run_simulation(db, _cfg(spec))
        _, ignored, _, _, _, _, ignored_diagnostics = run_simulation(
            db, _cfg(spec, ignore_seat_polls=True)
        )
        # The reference: the same run with the seat polls physically removed.
        with db.session() as session:
            session.execute(
                text(
                    "DELETE FROM poll_rows WHERE poll_id IN "
                    "(SELECT id FROM polls WHERE seat_id IS NOT NULL)"
                )
            )
            session.execute(text("DELETE FROM polls WHERE seat_id IS NOT NULL"))
        _, without_seat_polls, _, _, _, _, _ = run_simulation(db, _cfg(spec))

        assert ignored_diagnostics == []
        assert _vote_rows(ignored) == _vote_rows(without_seat_polls)
        assert _vote_rows(blended) != _vote_rows(without_seat_polls)

    def test_president_seat_polls_follow_the_national_matchup(
        self, db: Database, tmp_path: Path
    ) -> None:
        # No per-seat tracked row anywhere: statewide presidential polls are the
        # national head-to-head, and a poll of a different pairing is ignored.
        dem, rep, _independent, _others = _us_parties(db)
        pollster = db.add_pollster("Emerson", "emerson_us_president")
        president_map, seats = _seat_map_with_baseline(
            db,
            PRESIDENT_MAP,
            "us_presidential",
            {
                "Nevada": {rep.id: 500.0, dem.id: 500.0},
                "Ohio": {rep.id: 550.0, dem.id: 450.0},
            },
        )
        db.set_tracked_matchup(president_map.id, None, VANCE_NEWSOM, source="manual")
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 50.0), (dem.id, 50.0)],
            matchup=VANCE_NEWSOM,
        )
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 40.0), (dem.id, 60.0)],
            seat_id=seats["Nevada"].id,
            matchup=VANCE_NEWSOM,
        )
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 70.0), (dem.id, 30.0)],
            seat_id=seats["Ohio"].id,
            matchup="Vance (R) vs Whitmer (D)",
        )
        spec = _us_spec(
            tmp_path,
            map_name=PRESIDENT_MAP,
            tracked_matchup_required=True,
            seat_matchup_policy="national",
        )

        _, projected, _, _, _, _, diagnostics = run_simulation(db, _cfg(spec))

        assert diagnostics == [
            f"SEAT_POLL Nevada n=1 W=1.000 alpha=0.500 matchup={VANCE_NEWSOM}"
        ]
        # The map baseline is R 52.5 / D 47.5 and the national poll is 50/50, so
        # the uniform swing is R −2.5. Nevada blends halfway from its 50/50
        # baseline towards its own 40/60 poll: R 50 − 0.5·10 − 0.5·2.5 = 43.75.
        assert _shares_by_party(projected, seats["Nevada"].id)[rep.id] == pytest.approx(
            43.75, abs=0.1
        )
        assert _shares_by_party(projected, seats["Nevada"].id)[dem.id] == pytest.approx(
            56.25, abs=0.1
        )
        # Ohio's poll is a different pairing and is dropped, so Ohio takes the
        # uniform swing alone on its 55/45 baseline.
        assert _shares_by_party(projected, seats["Ohio"].id)[rep.id] == pytest.approx(
            52.5, abs=0.1
        )

    def test_maine_cd2_inherits_maine_and_then_overrides_it(
        self, db: Database, tmp_path: Path
    ) -> None:
        dem, rep, _independent, _others = _us_parties(db)
        pollster = db.add_pollster("Emerson", "emerson_us_president")
        president_map, seats = _seat_map_with_baseline(
            db,
            PRESIDENT_MAP,
            "us_presidential",
            {
                "Maine": {rep.id: 450.0, dem.id: 550.0},
                "Maine CD-1": {rep.id: 350.0, dem.id: 650.0},
                "Maine CD-2": {rep.id: 550.0, dem.id: 450.0},
            },
        )
        db.set_tracked_matchup(president_map.id, None, VANCE_NEWSOM, source="manual")
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 50.0), (dem.id, 50.0)],
            matchup=VANCE_NEWSOM,
        )
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 55.0), (dem.id, 45.0)],
            seat_id=seats["Maine"].id,
            matchup=VANCE_NEWSOM,
        )
        spec = _us_spec(
            tmp_path,
            map_name=PRESIDENT_MAP,
            tracked_matchup_required=True,
            seat_matchup_policy="national",
        )

        _, inherited, _, _, _, _, _ = run_simulation(db, _cfg(spec))

        # The map baseline is R 45 / D 55 and the national poll is 50/50, so the
        # uniform swing is R +5. Maine polls 55/45, so its blended swing is
        # 0.5·(55 − 45) + 0.5·5 = +7.5. Its districts have no polls and inherit
        # that +7.5 on their own baselines — not the region's +5.
        assert _shares_by_party(inherited, seats["Maine"].id)[rep.id] == pytest.approx(
            52.5, abs=0.1
        )
        assert _shares_by_party(inherited, seats["Maine CD-1"].id)[
            rep.id
        ] == pytest.approx(42.5, abs=0.1)
        assert _shares_by_party(inherited, seats["Maine CD-2"].id)[
            rep.id
        ] == pytest.approx(62.5, abs=0.1)

        # Now give CD-2 a poll of its own: it blends against Maine's blended
        # swing, not against the region's.
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 70.0), (dem.id, 30.0)],
            seat_id=seats["Maine CD-2"].id,
            matchup=VANCE_NEWSOM,
        )

        _, overridden, _, _, _, _, diagnostics = run_simulation(db, _cfg(spec))

        assert [line.split(" n=")[0] for line in diagnostics] == [
            "SEAT_POLL Maine",
            "SEAT_POLL Maine CD-2",
        ]
        # α = 0.5 on a 55 baseline against Maine's inherited +7.5:
        # 0.5·(70 − 55) + 0.5·7.5 = +11.25.
        assert _shares_by_party(overridden, seats["Maine CD-2"].id)[
            rep.id
        ] == pytest.approx(66.25, abs=0.1)
        # CD-1 still inherits Maine, untouched by its sibling's poll.
        assert _shares_by_party(overridden, seats["Maine CD-1"].id)[
            rep.id
        ] == pytest.approx(42.5, abs=0.1)


# ── the as-of cap and seat polls ──────────────────────────────────────────────


class TestAsOfCapWithSeatPolls:
    @staticmethod
    def _senate_scope(
        db: Database, tmp_path: Path
    ) -> tuple[Any, Map, dict[str, Seat], Party, Party, Pollster]:
        dem, rep, independent, _others = _us_parties(db)
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 50.0), (rep.id, 50.0)],
        )
        senate_map, seats = _seat_map_with_baseline(
            db, SENATE_MAP, "us_senate", {"Nebraska": {rep.id: 600.0, dem.id: 400.0}}
        )
        spec = _us_spec(tmp_path, map_name=SENATE_MAP, national_poll_map_name=HOUSE_MAP)
        return (
            resolve_poll_scope(db, spec),
            senate_map,
            seats,
            independent,
            rep,
            pollster,
        )

    def test_a_tracked_seat_poll_extends_the_cap(
        self, db: Database, tmp_path: Path
    ) -> None:
        # The generic ballot last updated on 1 June; a Nebraska poll landed on the
        # 20th. Capping back to the 1st would drop it from the window entirely.
        # The poll numbers both candidates the matchup names, so the model uses it.
        scope, senate_map, seats, independent, rep, pollster = self._senate_scope(
            db, tmp_path
        )
        db.set_tracked_matchup(
            senate_map.id, seats["Nebraska"].id, NE_SENATE, source="auto"
        )
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 20),
            rows=[(rep.id, 50.0), (independent.id, 44.0)],
            seat_id=seats["Nebraska"].id,
            matchup=NE_SENATE,
        )

        assert _as_of_cap(db, scope) == date(2026, 6, 20)
        assert _as_of_cap(db, scope, include_seat_polls=False) == date(2026, 6, 1)

    def test_an_untracked_or_off_matchup_seat_poll_does_not(
        self, db: Database, tmp_path: Path
    ) -> None:
        scope, senate_map, seats, _independent, rep, pollster = self._senate_scope(
            db, tmp_path
        )
        db.set_tracked_matchup(
            senate_map.id, seats["Nebraska"].id, NE_SENATE, source="auto"
        )
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 20),
            rows=[(rep.id, 50.0)],
            seat_id=seats["Nebraska"].id,
            matchup=NE_HYPOTHETICAL,
        )

        assert _as_of_cap(db, scope) == date(2026, 6, 1)

    def test_a_null_tracked_row_keeps_its_seat_out_of_the_cap(
        self, db: Database, tmp_path: Path
    ) -> None:
        scope, senate_map, seats, _independent, rep, pollster = self._senate_scope(
            db, tmp_path
        )
        db.set_tracked_matchup(
            senate_map.id, seats["Nebraska"].id, None, source="manual"
        )
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 20),
            rows=[(rep.id, 50.0)],
            seat_id=seats["Nebraska"].id,
            matchup=NE_SENATE,
        )

        assert _as_of_cap(db, scope) == date(2026, 6, 1)

    def test_president_seat_polls_use_the_national_matchup(
        self, db: Database, tmp_path: Path
    ) -> None:
        dem, rep, _independent, _others = _us_parties(db)
        pollster = db.add_pollster("Emerson", "emerson_us_president")
        president_map, seats = _seat_map_with_baseline(
            db,
            PRESIDENT_MAP,
            "us_presidential",
            {"Nevada": {rep.id: 500.0, dem.id: 500.0}},
        )
        db.set_tracked_matchup(president_map.id, None, VANCE_NEWSOM, source="manual")
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2028, 5, 1),
            rows=[(rep.id, 47.0), (dem.id, 45.0)],
            matchup=VANCE_NEWSOM,
        )
        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2028, 6, 1),
            rows=[(rep.id, 47.0), (dem.id, 45.0)],
            seat_id=seats["Nevada"].id,
            matchup="Vance (R) vs Whitmer (D)",
        )
        spec = _us_spec(
            tmp_path,
            map_name=PRESIDENT_MAP,
            tracked_matchup_required=True,
            seat_matchup_policy="national",
        )
        scope = resolve_poll_scope(db, spec)

        # The off-matchup state poll is ignored, so the cap stays on 1 May …
        assert _as_of_cap(db, scope) == date(2028, 5, 1)

        _add_poll(
            db,
            map_id=president_map.id,
            pollster=pollster,
            end=date(2028, 6, 10),
            rows=[(rep.id, 47.0), (dem.id, 45.0)],
            seat_id=seats["Nevada"].id,
            matchup=VANCE_NEWSOM,
        )

        # … and moves only once a state poll of the tracked pairing lands.
        assert _as_of_cap(db, scope) == date(2028, 6, 10)


# The three candidates NE_SENATE_THREE names, as a poll table stores them.
RICKETTS = "Pete Ricketts"
OSBORN = "Dan Osborn"
SIADEK = "Preston Siadek"


class TestAsOfCapAppliesTheMaterialityRule:
    """The cap and the forecast judge a seat poll with one function.

    A reading the model throws away must not move ``as_of_date``. Before this the
    seat half of the cap filtered in SQL only, so the newest poll in a race could
    set the as-of date and then be discarded by the very run it dated. Each
    endpoint is judged in the window ending on it, so a complete reading taken
    later cannot disqualify the poll that starts the ``--rebuild-history`` window.
    """

    @staticmethod
    def _world(
        db: Database, tmp_path: Path, *, siadek: float, partial_end: date
    ) -> Any:
        """Nebraska polled twice: once naming all three candidates, once not.

        ``siadek`` is the Libertarian's share in the complete reading — the only
        measurement of him the race has, so it is what decides whether the poll
        that leaves his cell blank is usable. ``partial_end`` dates that poll, so
        one call can put it at the top of the window and another at the bottom.
        """
        dem, rep, independent, _others = _us_parties(db)
        libertarian = db.add_party("Libertarian", short_name="L")
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 50.0), (rep.id, 50.0)],
        )
        senate_map, seats = _seat_map_with_baseline(
            db, SENATE_MAP, "us_senate", {"Nebraska": {rep.id: 600.0, dem.id: 400.0}}
        )
        nebraska = seats["Nebraska"]
        db.set_tracked_matchup(
            senate_map.id, nebraska.id, NE_SENATE_THREE, source="auto"
        )
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=date(2026, 6, 5),
            rows=[
                (rep.id, 45.0, RICKETTS),
                (independent.id, 42.0, OSBORN),
                (libertarian.id, siadek, SIADEK),
            ],
            seat_id=nebraska.id,
            matchup=NE_SENATE_THREE,
        )
        _add_poll(
            db,
            map_id=senate_map.id,
            pollster=pollster,
            end=partial_end,
            rows=[(rep.id, 48.0, RICKETTS), (independent.id, 44.0, OSBORN)],
            seat_id=nebraska.id,
            matchup=NE_SENATE_THREE,
        )
        spec = _us_spec(tmp_path, map_name=SENATE_MAP, national_poll_map_name=HOUSE_MAP)
        return SimpleNamespace(
            spec=spec,
            scope=resolve_poll_scope(db, spec),
            map_id=senate_map.id,
            seat_id=nebraska.id,
        )

    def test_a_material_gap_keeps_the_newest_poll_out_of_the_cap(
        self, db: Database, tmp_path: Path
    ) -> None:
        # Siadek polls over the threshold, so the 20 June poll that omits him is
        # discarded — and the cap stays on the newest poll the run can use.
        world = self._world(
            db,
            tmp_path,
            siadek=MATERIAL_CANDIDATE_SHARE + 1.0,
            partial_end=date(2026, 6, 20),
        )

        assert _as_of_cap(db, world.scope) == date(2026, 6, 5)

    def test_an_immaterial_gap_still_moves_the_cap(
        self, db: Database, tmp_path: Path
    ) -> None:
        # The same poll, the same gap, a smaller candidate: the model uses it, so
        # the cap must follow it forward or the run would never see it.
        world = self._world(
            db,
            tmp_path,
            siadek=MATERIAL_CANDIDATE_SHARE - 1.0,
            partial_end=date(2026, 6, 20),
        )

        assert _as_of_cap(db, world.scope) == date(2026, 6, 20)

    @pytest.mark.parametrize(
        "siadek", [MATERIAL_CANDIDATE_SHARE + 1.0, MATERIAL_CANDIDATE_SHARE - 1.0]
    )
    def test_a_later_complete_poll_leaves_the_rebuild_window_start_alone(
        self, db: Database, tmp_path: Path, siadek: float
    ) -> None:
        # The partial poll is now the *oldest*. On 1 May nothing had measured
        # Siadek, so a run dated that day uses the poll however he polls in June.
        world = self._world(db, tmp_path, siadek=siadek, partial_end=date(2026, 5, 1))

        assert _poll_bounds(db, world.scope) == (date(2026, 5, 1), date(2026, 6, 5))

    @pytest.mark.parametrize(
        ("siadek", "expected_cap"),
        [
            (MATERIAL_CANDIDATE_SHARE + 1.0, date(2026, 6, 5)),
            (MATERIAL_CANDIDATE_SHARE - 1.0, date(2026, 6, 20)),
        ],
    )
    def test_the_capping_date_belongs_to_a_poll_the_model_used(
        self, db: Database, tmp_path: Path, siadek: float, expected_cap: date
    ) -> None:
        # The tie between the two: whatever the cap returns, the seat average the
        # forecast builds on that same day ends on that very date. Asserted for
        # both verdicts, so neither half can drift without this failing.
        world = self._world(db, tmp_path, siadek=siadek, partial_end=date(2026, 6, 20))

        cap = _as_of_cap(db, world.scope)
        assert cap == expected_cap

        readings = collect_poll_readings(
            db, world.map_id, date(2026, 1, 1), cap, 30.0, {}, {}
        )
        average = aggregate_seat_polls(
            readings,
            seat_matchups={world.seat_id: NE_SENATE_THREE},
            national_matchup=None,
            policy="per_seat",
        )[world.seat_id]

        assert average.latest_poll is not None
        assert average.latest_poll.fieldwork_end == cap

    @pytest.mark.parametrize(
        "siadek", [MATERIAL_CANDIDATE_SHARE + 1.0, MATERIAL_CANDIDATE_SHARE - 1.0]
    )
    def test_ignore_seat_polls_still_takes_the_national_only_path(
        self, db: Database, tmp_path: Path, siadek: float
    ) -> None:
        # --ignore-seat-polls promises the pre-blending window exactly, whichever
        # way the materiality rule would have gone on the seat polls.
        world = self._world(db, tmp_path, siadek=siadek, partial_end=date(2026, 5, 1))

        assert _poll_bounds(db, world.scope, include_seat_polls=False) == (
            date(2026, 6, 1),
            date(2026, 6, 1),
        )


# ── Senate specials: the shell key ────────────────────────────────────────────


REPO_SHELL_JSON = (
    Path(__file__).resolve().parents[2]
    / "uselectionmaps"
    / "data"
    / "map-modes-shell.json"
)

# The 2026 Class-2 field without the two specials: 33 states.
CLASS2_2026 = (
    "Alabama",
    "Alaska",
    "Arkansas",
    "Colorado",
    "Delaware",
    "Georgia",
    "Idaho",
    "Illinois",
    "Iowa",
    "Kansas",
    "Kentucky",
    "Louisiana",
    "Maine",
    "Massachusetts",
    "Michigan",
    "Minnesota",
    "Mississippi",
    "Montana",
    "Nebraska",
    "New Hampshire",
    "New Jersey",
    "New Mexico",
    "North Carolina",
    "Oklahoma",
    "Oregon",
    "Rhode Island",
    "South Carolina",
    "South Dakota",
    "Tennessee",
    "Texas",
    "Virginia",
    "West Virginia",
    "Wyoming",
)


def _shell_copy(tmp_path: Path) -> Path:
    """The repo's real shell, copied so a test can edit it without touching the original."""
    path = tmp_path / "map-modes-shell.json"
    shutil.copy(REPO_SHELL_JSON, path)
    return path


def _edit_shell(path: Path, edit: Any) -> Path:
    payload = json.loads(path.read_text(encoding="utf-8"))
    edit(payload)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _shell_2026_cycle(tmp_path: Path) -> Path:
    """The repo's shell wound back to the 2026 cycle: Florida and Ohio as 2026 specials.

    The shipped shell has rolled on to 2028, where those seats are per-seat baseline
    overrides instead. The specials mechanism still serves any future off-cycle vacancy,
    so its tests run against this 2026-shaped copy.
    """

    def to_2026(payload: dict[str, Any]) -> None:
        payload["parliamentFeatures"]["us_senate"]["nextElectionYear"] = 2026
        mode = payload["mapModes"]["23"]
        mode["senateSpecialElections"] = [
            {
                "seat": "Florida",
                "class": 3,
                "year": 2026,
                "baselineElectionId": "2022-us-senate",
            },
            {
                "seat": "Ohio",
                "class": 3,
                "year": 2026,
                "baselineElectionId": "2022-us-senate",
            },
        ]
        mode.pop("senateBaselineOverrides", None)

    return _edit_shell(_shell_copy(tmp_path), to_2026)


class TestSenateSpecialElections:
    def test_the_shipped_shell_has_no_live_specials_after_the_2026_rollover(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        assert senate_special_elections(_shell_copy(tmp_path), current_year=2026) == ()

    def test_a_2026_cycle_shell_holds_florida_and_ohio_from_2022(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import (
            SenateSpecial,
            senate_special_elections,
        )

        specials = senate_special_elections(
            _shell_2026_cycle(tmp_path), current_year=2026
        )

        assert specials == (
            SenateSpecial(
                seat="Florida",
                seat_class=3,
                year=2026,
                baseline_election_id="2022-us-senate",
            ),
            SenateSpecial(
                seat="Ohio",
                seat_class=3,
                year=2026,
                baseline_election_id="2022-us-senate",
            ),
        )

    def test_a_missing_shell_means_no_specials(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        assert senate_special_elections(tmp_path / "does-not-exist.json") == ()

    def test_unreadable_json_means_no_specials(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        path = tmp_path / "map-modes-shell.json"
        path.write_text("{not json", encoding="utf-8")

        assert senate_special_elections(path) == ()

    def test_a_missing_key_means_no_specials(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        path = _edit_shell(
            _shell_2026_cycle(tmp_path),
            lambda payload: payload["mapModes"]["23"].pop("senateSpecialElections"),
        )

        assert senate_special_elections(path, current_year=2026) == ()

    def test_a_missing_next_election_year_means_no_specials(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        path = _edit_shell(
            _shell_2026_cycle(tmp_path),
            lambda payload: payload["parliamentFeatures"]["us_senate"].pop(
                "nextElectionYear"
            ),
        )

        assert senate_special_elections(path) == ()

    def test_an_entry_for_another_cycle_is_ignored(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        def move_florida_to_2028(payload: dict[str, Any]) -> None:
            payload["mapModes"]["23"]["senateSpecialElections"][0]["year"] = 2028

        path = _edit_shell(_shell_2026_cycle(tmp_path), move_florida_to_2028)

        assert [
            special.seat
            for special in senate_special_elections(path, current_year=2026)
        ] == ["Ohio"]

    def test_every_entry_drops_out_once_the_cycle_moves_on(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        def next_cycle(payload: dict[str, Any]) -> None:
            payload["parliamentFeatures"]["us_senate"]["nextElectionYear"] = 2028

        assert (
            senate_special_elections(
                _edit_shell(_shell_2026_cycle(tmp_path), next_cycle),
                current_year=2026,
            )
            == ()
        )

    def test_a_cycle_that_has_already_passed_keeps_nothing(
        self, tmp_path: Path
    ) -> None:
        # A shell nobody bumped after the cycle ended must not leave the model
        # projecting a finished race, which is the export's rule too.
        from models.us.run_us_senate_model import senate_special_elections

        def stale_cycle(payload: dict[str, Any]) -> None:
            payload["parliamentFeatures"]["us_senate"]["nextElectionYear"] = 2024
            for entry in payload["mapModes"]["23"]["senateSpecialElections"]:
                entry["year"] = 2024

        path = _edit_shell(_shell_2026_cycle(tmp_path), stale_cycle)

        assert senate_special_elections(path, current_year=2026) == ()
        assert [
            special.seat
            for special in senate_special_elections(path, current_year=2024)
        ] == ["Florida", "Ohio"]

    @pytest.mark.parametrize(
        ("year", "seats"), [(2026, ["Florida", "Ohio"]), (2027, [])]
    )
    def test_the_cycle_is_judged_against_todays_year_by_default(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        year: int,
        seats: list[str],
    ) -> None:
        # The runner passes no year, so this default decides its field.
        from models.us import run_us_senate_model

        class FakeDate:
            @staticmethod
            def today() -> date:
                return date(year, 1, 1)

        monkeypatch.setattr(run_us_senate_model, "date", FakeDate)

        specials = run_us_senate_model.senate_special_elections(
            _shell_2026_cycle(tmp_path)
        )

        assert [special.seat for special in specials] == seats

    def test_the_model_and_the_export_agree_on_one_shell(self, tmp_path: Path) -> None:
        # One rule, two readers: the runner's own filter and the export's, over
        # the same payload, must name the same seats — including when the cycle
        # has passed and neither should keep anything.
        from export.manifest import _live_senate_specials, senate_next_election_year
        from models.us.run_us_senate_model import senate_special_elections

        path = _shell_2026_cycle(tmp_path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        entries = payload["mapModes"]["23"]["senateSpecialElections"]
        next_year = senate_next_election_year(payload.get("parliamentFeatures"))

        for year in (2024, 2026, 2027):
            model = [s.seat for s in senate_special_elections(path, current_year=year)]
            exported = [
                str(entry["seat"])
                for entry in _live_senate_specials(entries, next_year, year)
            ]
            assert model == exported, f"disagreed for current_year={year}"

    def test_an_entry_without_a_seat_or_baseline_is_skipped(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_special_elections

        def half_written(payload: dict[str, Any]) -> None:
            entries = payload["mapModes"]["23"]["senateSpecialElections"]
            entries[0].pop("baselineElectionId")
            entries.append(
                {"class": 3, "year": 2026, "baselineElectionId": "2022-us-senate"}
            )

        path = _edit_shell(_shell_2026_cycle(tmp_path), half_written)

        assert [
            special.seat
            for special in senate_special_elections(path, current_year=2026)
        ] == ["Ohio"]

    def test_malformed_entries_are_skipped_as_the_export_skips_them(
        self, tmp_path: Path
    ) -> None:
        # The export's rules: an integer year and class, and a non-blank string
        # seat and baseline id. Anything else is skipped rather than raising.
        from models.us.run_us_senate_model import senate_special_elections

        def malformed(payload: dict[str, Any]) -> None:
            entries = payload["mapModes"]["23"]["senateSpecialElections"]
            entries[0]["year"] = 2026.0  # Florida: equal to 2026, but not an integer
            baseline = "2022-us-senate"
            entries.extend(
                [
                    {
                        "seat": "Texas",
                        "class": "three",
                        "year": 2026,
                        "baselineElectionId": baseline,
                    },
                    {
                        "seat": "Iowa",
                        "class": "3",
                        "year": 2026,
                        "baselineElectionId": baseline,
                    },
                    {
                        "seat": "Maine",
                        "class": True,
                        "year": 2026,
                        "baselineElectionId": baseline,
                    },
                    {"seat": "Utah", "year": 2026, "baselineElectionId": baseline},
                    {
                        "seat": "   ",
                        "class": 3,
                        "year": 2026,
                        "baselineElectionId": baseline,
                    },
                    {
                        "seat": "Idaho",
                        "class": 3,
                        "year": 2026,
                        "baselineElectionId": "  ",
                    },
                    {
                        "seat": 7,
                        "class": 3,
                        "year": 2026,
                        "baselineElectionId": baseline,
                    },
                    "not an object",
                ]
            )

        path = _edit_shell(_shell_2026_cycle(tmp_path), malformed)

        assert [
            special.seat
            for special in senate_special_elections(path, current_year=2026)
        ] == ["Ohio"]


class TestSenateFieldAllowlist:
    def test_class_2_states_plus_the_specials(self) -> None:
        from models.us.run_us_senate_model import SenateSpecial, senate_field_allowlist

        specials = [
            SenateSpecial(
                seat="Ohio",
                seat_class=3,
                year=2026,
                baseline_election_id="2022-us-senate",
            ),
        ]

        assert senate_field_allowlist(
            frozenset({"Georgia", "Maine"}), specials
        ) == frozenset({"Georgia", "Maine", "Ohio"})

    def test_an_unknown_field_stays_unknown(self) -> None:
        # No Class-2 snapshot means "project every baseline seat"; adding the
        # specials to None would shrink the Senate to two seats.
        from models.us.run_us_senate_model import SenateSpecial, senate_field_allowlist

        specials = [
            SenateSpecial(
                seat="Ohio",
                seat_class=3,
                year=2026,
                baseline_election_id="2022-us-senate",
            ),
        ]

        assert senate_field_allowlist(None, specials) is None

    def test_the_shipped_spec_swings_class_3_from_2022_with_florida_and_ohio_from_2026(
        self,
    ) -> None:
        from models.us.run_us_senate_model import SPEC

        assert SPEC.baseline_election_name == "2022 US Senate Election"
        assert dict(SPEC.seat_baseline_overrides) == {
            "Florida": "2026-us-senate",
            "Ohio": "2026-us-senate",
        }
        assert SPEC.seat_name_allowlist is not None
        # Their class-3 seats are part of the 2028 class, not extra specials.
        assert {"Florida", "Ohio"} <= SPEC.seat_name_allowlist
        assert len(SPEC.seat_name_allowlist) == 34

    def test_the_shipped_house_spec_swings_the_2026_result(self) -> None:
        from models.us.run_us_house_model import SPEC as HOUSE_SPEC

        assert HOUSE_SPEC.baseline_election_name == "2026 US House Election"
        assert HOUSE_SPEC.map_name == "US House Districts 2026"
        # The generic ballot is still polled on the 2024 House map.
        assert HOUSE_SPEC.national_poll_map_name == HOUSE_MAP


class TestSenateBaselineOverrides:
    def test_the_shipped_shell_names_florida_and_ohio_on_2026(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        assert senate_seat_baseline_overrides(_shell_copy(tmp_path)) == {
            "Florida": "2026-us-senate",
            "Ohio": "2026-us-senate",
        }

    def test_the_shipped_shell_puts_class_3_up_next(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import next_senate_class

        assert next_senate_class(_shell_copy(tmp_path)) == 3

    def test_the_class_follows_the_next_election_year(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import next_senate_class

        def set_year(year: int) -> Any:
            return lambda payload: payload["parliamentFeatures"][
                "us_senate"
            ].__setitem__("nextElectionYear", year)

        assert (
            next_senate_class(_edit_shell(_shell_copy(tmp_path), set_year(2026))) == 2
        )
        assert (
            next_senate_class(_edit_shell(_shell_copy(tmp_path), set_year(2030))) == 1
        )

    def test_an_unknowable_class_is_none(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import next_senate_class

        assert next_senate_class(tmp_path / "does-not-exist.json") is None
        no_cycle = _edit_shell(
            _shell_copy(tmp_path),
            lambda payload: payload["mapModes"]["23"].pop("senateClassCycle"),
        )
        assert next_senate_class(no_cycle) is None

    def test_an_override_applies_only_while_its_class_is_contested(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        def class_one_year(payload: dict[str, Any]) -> None:
            # 2030 contests Class 1: Ohio's and Florida's Class-3 specials no longer apply, but
            # a Class-1 override for Ohio would.
            payload["parliamentFeatures"]["us_senate"]["nextElectionYear"] = 2030
            payload["mapModes"]["23"]["senateBaselineOverrides"].append(
                {"seat": "Ohio", "class": 1, "baselineElectionId": "2030-us-senate"}
            )

        path = _edit_shell(_shell_copy(tmp_path), class_one_year)

        assert senate_seat_baseline_overrides(path) == {"Ohio": "2030-us-senate"}

    def test_no_overrides_without_a_known_contested_class(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        path = _edit_shell(
            _shell_copy(tmp_path),
            lambda payload: payload["mapModes"]["23"].pop("senateClassCycle"),
        )

        assert senate_seat_baseline_overrides(path) == {}

    def test_overrides_are_not_year_gated(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        def far_future(payload: dict[str, Any]) -> None:
            payload["parliamentFeatures"]["us_senate"]["nextElectionYear"] = 2040

        assert set(
            senate_seat_baseline_overrides(
                _edit_shell(_shell_copy(tmp_path), far_future)
            )
        ) == {
            "Florida",
            "Ohio",
        }

    def test_a_missing_shell_or_key_means_no_overrides(self, tmp_path: Path) -> None:
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        assert senate_seat_baseline_overrides(tmp_path / "does-not-exist.json") == {}
        no_key = _edit_shell(
            _shell_copy(tmp_path),
            lambda payload: payload["mapModes"]["23"].pop("senateBaselineOverrides"),
        )
        assert senate_seat_baseline_overrides(no_key) == {}

    def test_malformed_entries_are_skipped_as_the_export_skips_them(
        self, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        def malformed(payload: dict[str, Any]) -> None:
            payload["mapModes"]["23"]["senateBaselineOverrides"].extend(
                [
                    {"seat": "  ", "class": 3, "baselineElectionId": "2026-us-senate"},
                    {"seat": "Texas", "class": 3, "baselineElectionId": ""},
                    {"seat": 7, "class": 3, "baselineElectionId": "2026-us-senate"},
                    {
                        "seat": "Texas",
                        "baselineElectionId": "2026-us-senate",
                    },  # no class
                    {
                        "seat": "Ohio",
                        "class": 3,
                        "baselineElectionId": "2018-us-senate",
                    },  # duplicate
                    "not an object",
                ]
            )

        path = _edit_shell(_shell_copy(tmp_path), malformed)

        assert senate_seat_baseline_overrides(path) == {
            "Florida": "2026-us-senate",
            "Ohio": "2026-us-senate",
        }

    def test_an_override_wins_over_a_special_for_the_same_seat(self) -> None:
        from models.us.run_us_senate_model import SenateSpecial, senate_seat_baselines

        specials = [
            SenateSpecial(
                seat="Ohio",
                seat_class=3,
                year=2028,
                baseline_election_id="2022-us-senate",
            ),
            SenateSpecial(
                seat="Utah",
                seat_class=3,
                year=2028,
                baseline_election_id="2022-us-senate",
            ),
        ]

        assert senate_seat_baselines(specials, {"Ohio": "2026-us-senate"}) == {
            "Ohio": "2026-us-senate",
            "Utah": "2022-us-senate",
        }

    def test_the_model_and_the_export_agree_on_one_shell(self, tmp_path: Path) -> None:
        from export.manifest import build_map_modes_with_regions
        from models.us.run_us_senate_model import senate_seat_baseline_overrides

        path = _shell_copy(tmp_path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        exported = build_map_modes_with_regions(
            payload["mapModes"],
            {},
            2026,
            parliament_features=payload["parliamentFeatures"],
        )["23"]["senateBaselineOverrides"]

        assert senate_seat_baseline_overrides(path) == {
            entry["seat"]: entry["baselineElectionId"] for entry in exported
        }

    def test_florida_and_ohio_swing_from_2026_and_georgia_from_2022(
        self, db: Database, tmp_path: Path
    ) -> None:
        from models.us.run_us_senate_model import (
            SPEC,
            class_state_allowlist,
            next_senate_class,
            senate_field_allowlist,
            senate_seat_baseline_overrides,
            senate_seat_baselines,
            senate_special_elections,
        )

        dem, rep, _independent, _others = _us_parties(db)
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 50.0), (rep.id, 50.0)],
        )
        senate_map, _e2020, e2022 = _senate_elections(db)
        e2026 = int(
            db.add_election(
                senate_map.id, 2026, "2026 US Senate Election", ElectionType.us_senate
            ).id
        )
        region = db.add_region(senate_map.id, "Everywhere")
        names = ("Georgia", "Florida", "Ohio")
        seats = {
            name: db.add_seat(senate_map.id, name, region_id=region.id)
            for name in names
        }
        # 2022 holds every class-3 seat; Florida and Ohio were then re-contested at
        # 2026 specials, with different splits, and must swing from those.
        for name in names:
            db.add_vote(e2022, seats[name].id, party_id=rep.id, vote_total=600.0)
            db.add_vote(e2022, seats[name].id, party_id=dem.id, vote_total=400.0)
        for name in ("Florida", "Ohio"):
            db.add_vote(e2026, seats[name].id, party_id=rep.id, vote_total=550.0)
            db.add_vote(e2026, seats[name].id, party_id=dem.id, vote_total=450.0)
        snapshot = tmp_path / "senate-current.json"
        snapshot.write_text(
            json.dumps(
                {"seats": [{"n": name, "members": [{"class": 3}]} for name in names]}
            ),
            encoding="utf-8",
        )
        shell = _shell_copy(tmp_path)
        specials = senate_special_elections(shell)
        spec = dataclasses.replace(
            SPEC,
            map_name=SENATE_MAP,
            trend_cache_json=tmp_path / "trends.json",
            trend_cache_meta_json=tmp_path / "trends_meta.json",
            seat_name_allowlist=senate_field_allowlist(
                class_state_allowlist(next_senate_class(shell), snapshot), specials
            ),
            seat_baseline_overrides=senate_seat_baselines(
                specials, senate_seat_baseline_overrides(shell)
            ),
        )

        _, projected, _, _, _, _, _ = run_simulation(db, _cfg(spec))

        # Baseline national R share: Georgia 600/1000, Florida and Ohio 550/1000 →
        # 1700/3000 = 56.67. The generic ballot is 50/50, so the swing is −6.67.
        swing = 50.0 - 1700.0 / 3000.0 * 100.0
        assert _shares_by_party(projected, seats["Georgia"].id)[
            rep.id
        ] == pytest.approx(60.0 + swing, abs=0.05)
        for name in ("Florida", "Ohio"):
            assert _shares_by_party(projected, seats[name].id)[rep.id] == pytest.approx(
                55.0 + swing, abs=0.05
            )


# ── Senate specials: resolving the baseline election ──────────────────────────


def _senate_elections(db: Database) -> tuple[Map, int, int]:
    senate_map = db.add_map(SENATE_MAP, parliament="us_senate")
    e2020 = db.add_election(
        senate_map.id, 2020, "2020 US Senate Election", ElectionType.us_senate
    )
    e2022 = db.add_election(
        senate_map.id, 2022, "2022 US Senate Election", ElectionType.us_senate
    )
    return senate_map, int(e2020.id), int(e2022.id)


class TestResolveSpecialBaselines:
    def test_a_manifest_id_resolves_to_its_election(self, db: Database) -> None:
        senate_map, _e2020, e2022 = _senate_elections(db)

        assert resolve_special_baselines(
            db, senate_map.id, ["2022-us-senate", "2022-us-senate"]
        ) == {"2022-us-senate": e2022}

    def test_no_ids_resolve_to_nothing(self, db: Database) -> None:
        senate_map, _e2020, _e2022 = _senate_elections(db)

        assert resolve_special_baselines(db, senate_map.id, []) == {}

    def test_an_unknown_id_raises_naming_it_and_the_known_ones(
        self, db: Database
    ) -> None:
        senate_map, _e2020, _e2022 = _senate_elections(db)

        with pytest.raises(ValueError) as excinfo:
            resolve_special_baselines(
                db, senate_map.id, ["2022-us-senate", "2018-us-senate"]
            )

        message = str(excinfo.value)
        assert "2018-us-senate" in message
        assert "2020-us-senate, 2022-us-senate" in message

    def test_a_folded_special_is_not_a_baseline(self, db: Database) -> None:
        senate_map, e2020, _e2022 = _senate_elections(db)
        db.add_election(
            senate_map.id,
            2020,
            "2020 US Senate Special Election",
            ElectionType.us_senate,
            parent_election_id=e2020,
        )

        # The regular election still resolves; the special has no result file to load.
        assert resolve_special_baselines(db, senate_map.id, ["2020-us-senate"]) == {
            "2020-us-senate": e2020
        }
        with pytest.raises(ValueError, match="2020-us-senate-special") as excinfo:
            resolve_special_baselines(db, senate_map.id, ["2020-us-senate-special"])
        assert "Known ids: 2020-us-senate, 2022-us-senate" in str(excinfo.value)

    def test_an_election_on_another_map_does_not_resolve(self, db: Database) -> None:
        senate_map, _e2020, _e2022 = _senate_elections(db)
        other_map = db.add_map("Elsewhere", parliament="us_senate")
        db.add_election(
            other_map.id, 2018, "2018 US Senate Election", ElectionType.us_senate
        )

        with pytest.raises(ValueError, match="2018-us-senate"):
            resolve_special_baselines(db, senate_map.id, ["2018-us-senate"])

    def test_seat_names_are_joined_to_this_runs_seats(self, db: Database) -> None:
        senate_map, _e2020, e2022 = _senate_elections(db)
        seats = [
            SeatRef(id=7, region_id=1, seat_name="Ohio"),
            SeatRef(id=8, region_id=1, seat_name="Texas"),
        ]

        resolved = resolve_seat_baselines(
            db,
            senate_map.id,
            seats,
            # Florida is not projected in this run, so it is dropped, not an error.
            {"Ohio": "2022-us-senate", "Florida": "2022-us-senate"},
        )

        assert resolved == {7: e2022}

    def test_no_overrides_never_touch_the_map(self, db: Database) -> None:
        assert resolve_seat_baselines(db, 999, [], {}) == {}


# ── Senate specials: the baseline loader ──────────────────────────────────────


class TestPresidentialRecordedSummaries:
    @pytest.mark.parametrize("state", ["Maine", "Nebraska"])
    @pytest.mark.parametrize("parent_baseline", ["missing", "zero", "nonpositive"])
    def test_unusable_parent_preserves_district_swings_winners_and_trends(
        self,
        db: Database,
        tmp_path: Path,
        state: str,
        parent_baseline: str,
    ) -> None:
        dem, rep = _parties(db)
        district = f"{state} CD-1"
        seed_canonical_allocations(db)
        election_map, seats = _seat_map_with_baseline(
            db,
            PRESIDENT_MAP,
            "us_presidential",
            {
                district: {dem.id: 20.0, rep.id: 80.0},
                "District of Columbia": {dem.id: 50.0, rep.id: 50.0},
            },
        )
        spec = dataclasses.replace(
            _us_spec(tmp_path, map_name=PRESIDENT_MAP),
            election_type="us_presidential_model",
            target_election_year=2028,
        )
        pollster = db.add_pollster("National poll", "national_president")
        _add_poll(
            db,
            map_id=election_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 35.0), (rep.id, 65.0)],
        )
        cfg = dataclasses.replace(_cfg(spec), dry_run=False)
        _, expected_votes, expected_diffs, expected_winners, _, _, _ = run_simulation(
            db, cfg
        )
        expected_trends = spec.trend_cache_json.read_bytes()
        parent = db.add_seat(
            election_map.id, state, region_id=seats[district].region_id
        )
        if parent_baseline != "missing":
            baseline = db.get_election_by_name(spec.baseline_election_name)
            assert baseline is not None
            db.add_vote(baseline.id, parent.id, party_id=dem.id, vote_total=0)
            db.add_vote(
                baseline.id,
                parent.id,
                party_id=rep.id,
                vote_total=-1 if parent_baseline == "nonpositive" else 0,
            )

        name, projected, diffs, winners, _, _, _ = run_simulation(db, cfg)

        assert _shares_by_party(projected, seats[district].id) == {
            dem.id: 20.0,
            rep.id: 80.0,
        }
        assert _shares_by_party(projected, seats["District of Columbia"].id) == {
            dem.id: 50.0,
            rep.id: 50.0,
        }
        assert _vote_rows(projected) == _vote_rows(expected_votes)
        assert diffs == expected_diffs
        assert winners == expected_winners
        assert spec.trend_cache_json.read_bytes() == expected_trends
        parties = json.loads(expected_trends)[0]["parties"]
        assert parties[str(dem.id)]["v"] == 35.0
        assert parties[str(rep.id)]["v"] == 65.0
        election = db.get_election_by_name(name)
        assert election is not None
        assert {vote.seat_id for vote in db.get_votes_for_election(election.id)} == {
            seat.id for seat in seats.values()
        }

    @pytest.mark.parametrize(
        "state,other", [("Maine", "Nebraska"), ("Nebraska", "Maine")]
    )
    @pytest.mark.parametrize("district_independent_wins", [False, True])
    def test_overlap_changes_units_and_evs_but_not_popular_votes(
        self,
        db: Database,
        tmp_path: Path,
        state: str,
        other: str,
        district_independent_wins: bool,
    ) -> None:
        dem, rep, independent, _others = _us_parties(db)
        seed_canonical_allocations(db)
        district = f"{state} CD-1"
        orphan = f"{other} CD-1"
        district_votes = (
            {dem.id: 1000.0, rep.id: 2000.0, independent.id: 7000.0}
            if district_independent_wins
            else {dem.id: 1000.0, rep.id: 98000.0, independent.id: 1000.0}
        )
        election_map, seats = _seat_map_with_baseline(
            db,
            PRESIDENT_MAP,
            "us_presidential",
            {
                state: {dem.id: 60.0, rep.id: 40.0},
                "District of Columbia": {dem.id: 90.0, rep.id: 10.0},
                orphan: {dem.id: 20.0, rep.id: 80.0},
                district: district_votes,
            },
        )
        with db.session() as session:
            for name, seat_electoral_votes in [
                (state, 2),
                ("District of Columbia", 3),
                (orphan, 1),
                (district, 1),
            ]:
                session.execute(
                    text("UPDATE seats SET electoral_votes = :ev WHERE id = :id"),
                    {"ev": seat_electoral_votes, "id": seats[name].id},
                )
        spec = dataclasses.replace(
            _us_spec(tmp_path, map_name=PRESIDENT_MAP),
            election_type="us_presidential_model",
            target_election_year=2028,
        )
        baseline = db.get_election_by_name(spec.baseline_election_name)
        assert baseline is not None
        included = {seats[state].id, seats["District of Columbia"].id, seats[orphan].id}
        seat_totals, national, national_shares, regional_shares = (
            build_baseline_vote_state(
                db,
                baseline.id,
                {seat.id: seat.region_id for seat in seats.values()},
                popular_vote_seat_ids=included,
            )
        )
        assert dict(seat_totals[seats[district].id]) == district_votes
        assert dict(national) == {dem.id: 170.0, rep.id: 130.0, independent.id: 0.0}
        assert national_shares[dem.id] == pytest.approx(17000.0 / 300.0)
        state_region_id = seats[state].region_id
        assert state_region_id is not None
        assert regional_shares[state_region_id][dem.id] == pytest.approx(
            17000.0 / 300.0
        )
        cfg = dataclasses.replace(_cfg(spec), dry_run=False)

        name, projected, _, winners, _, electoral_votes, _ = run_simulation(db, cfg)

        assert {row["seat_id"] for row in projected} == {
            seat.id for seat in seats.values()
        }
        assert {row["party_id"] for row in projected} == {
            dem.id,
            rep.id,
            independent.id,
        }
        election = db.get_election_by_name(name)
        assert election is not None and election.map_id == election_map.id
        stored = db.get_votes_for_election(election.id)
        assert len(stored) == len(projected)
        assert sorted(
            (v.seat_id, v.party_id, v.vote_total, v.elected) for v in stored
        ) == sorted(
            (row["seat_id"], row["party_id"], row["vote_total"], row["elected"])
            for row in projected
        )
        parties = json.loads(spec.trend_cache_json.read_text())[0]["parties"]
        assert parties[str(dem.id)] == {"s": 2, "v": 56.7, "e": 5}
        assert parties[str(rep.id)] == {
            "s": 1 if district_independent_wins else 2,
            "v": 43.3,
            "e": 1 if district_independent_wins else 2,
        }
        assert parties[str(independent.id)] == {
            "s": 1 if district_independent_wins else 0,
            "v": 0.0,
            "e": 1 if district_independent_wins else 0,
        }
        assert sum(winners.values()) == 4
        assert sum(electoral_votes.values()) == 7


class TestBuildBaselineVoteStateOverrides:
    def test_ohio_uses_2022_votes_while_the_rest_use_2020(self, db: Database) -> None:
        dem, rep = _parties(db)
        senate_map, e2020, e2022 = _senate_elections(db)
        region = db.add_region(senate_map.id, "East North Central")
        ohio = db.add_seat(senate_map.id, "Ohio", region_id=region.id)
        georgia = db.add_seat(senate_map.id, "Georgia", region_id=region.id)
        texas = db.add_seat(senate_map.id, "Texas", region_id=region.id)
        # 2020 has a (made-up) Ohio row that must be ignored; 2022 has a Georgia
        # row that must be ignored — each seat comes from exactly one election.
        for seat, election_id, rep_votes, dem_votes in (
            (ohio, e2020, 100.0, 900.0),
            (georgia, e2020, 490.0, 510.0),
            (texas, e2020, 580.0, 420.0),
            (ohio, e2022, 530.0, 470.0),
            (georgia, e2022, 480.0, 520.0),
        ):
            db.add_vote(election_id, seat.id, party_id=rep.id, vote_total=rep_votes)
            db.add_vote(election_id, seat.id, party_id=dem.id, vote_total=dem_votes)
        region_by_seat_id: dict[int, int | None] = {
            s.id: region.id for s in (ohio, georgia, texas)
        }

        seat_totals, national_totals, national_shares, region_shares = (
            build_baseline_vote_state(
                db, e2020, region_by_seat_id, None, {ohio.id: e2022}
            )
        )

        assert dict(seat_totals[ohio.id]) == {rep.id: 530.0, dem.id: 470.0}
        assert dict(seat_totals[georgia.id]) == {rep.id: 490.0, dem.id: 510.0}
        assert dict(seat_totals[texas.id]) == {rep.id: 580.0, dem.id: 420.0}
        assert dict(national_totals) == {rep.id: 1600.0, dem.id: 1400.0}
        assert national_shares[rep.id] == pytest.approx(1600.0 / 3000.0 * 100.0)
        assert region_shares[region.id][rep.id] == pytest.approx(
            1600.0 / 3000.0 * 100.0
        )

    def test_the_seat_filter_still_applies_to_an_override(self, db: Database) -> None:
        _dem, rep = _parties(db)
        senate_map, e2020, e2022 = _senate_elections(db)
        ohio = db.add_seat(senate_map.id, "Ohio")
        texas = db.add_seat(senate_map.id, "Texas")
        db.add_vote(e2020, texas.id, party_id=rep.id, vote_total=580.0)
        db.add_vote(e2022, ohio.id, party_id=rep.id, vote_total=530.0)

        seat_totals, _, _, _ = build_baseline_vote_state(
            db, e2020, {}, {texas.id}, {ohio.id: e2022}
        )

        assert set(seat_totals) == {texas.id}

    def test_no_overrides_is_the_old_behaviour(self, db: Database) -> None:
        _dem, rep = _parties(db)
        senate_map, e2020, e2022 = _senate_elections(db)
        ohio = db.add_seat(senate_map.id, "Ohio")
        db.add_vote(e2020, ohio.id, party_id=rep.id, vote_total=100.0)
        db.add_vote(e2022, ohio.id, party_id=rep.id, vote_total=530.0)

        with_none = build_baseline_vote_state(db, e2020, {}, None)
        with_empty = build_baseline_vote_state(db, e2020, {}, None, {})

        assert dict(with_none[0][ohio.id]) == {rep.id: 100.0}
        assert dict(with_empty[0][ohio.id]) == {rep.id: 100.0}


# ── Senate specials: end to end ───────────────────────────────────────────────


class TestSenateSpecialsEndToEnd:
    """The shell → allowlist + overrides → run, as the real Senate runner wires it."""

    @staticmethod
    def _world(db: Database, tmp_path: Path, *, with_specials: bool = True) -> Any:
        """33 Class-2 states on 2020, Florida and Ohio on 2022, and Arizona as an off-class trap.

        Arizona's 2020 race was a Class-3 special, so it has 2020 votes but no
        Class-2 seat; Georgia has 2022 votes it must not take. The generic ballot
        sits on the House map, as it does live.
        """
        from models.us.run_us_senate_model import (
            class_state_allowlist,
            senate_field_allowlist,
            senate_special_elections,
        )

        assert len(CLASS2_2026) == 33
        dem, rep, _independent, _others = _us_parties(db)
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=pollster,
            end=date(2026, 6, 1),
            rows=[(dem.id, 50.0), (rep.id, 50.0)],
        )
        senate_map, e2020, e2022 = _senate_elections(db)
        region = db.add_region(senate_map.id, "Everywhere")
        seats = {
            name: db.add_seat(senate_map.id, name, region_id=region.id)
            for name in (*CLASS2_2026, "Arizona", "Florida", "Ohio")
        }
        for name in (*CLASS2_2026, "Arizona"):
            db.add_vote(e2020, seats[name].id, party_id=rep.id, vote_total=600.0)
            db.add_vote(e2020, seats[name].id, party_id=dem.id, vote_total=400.0)
        for name in ("Florida", "Ohio", "Arizona", "Georgia"):
            db.add_vote(e2022, seats[name].id, party_id=rep.id, vote_total=550.0)
            db.add_vote(e2022, seats[name].id, party_id=dem.id, vote_total=450.0)

        snapshot = tmp_path / "senate-current.json"
        snapshot.write_text(
            json.dumps(
                {
                    "seats": [
                        *(
                            {"n": name, "members": [{"class": 2}, {"class": 3}]}
                            for name in CLASS2_2026
                        ),
                        *(
                            {"n": name, "members": [{"class": 1}, {"class": 3}]}
                            for name in ("Arizona", "Florida", "Ohio")
                        ),
                    ]
                }
            ),
            encoding="utf-8",
        )
        shell = _shell_2026_cycle(tmp_path)
        if not with_specials:
            _edit_shell(
                shell,
                lambda payload: payload["mapModes"]["23"].pop("senateSpecialElections"),
            )
        # The runner judges a cycle against today's year; this world is mid-2026.
        specials = senate_special_elections(shell, current_year=2026)
        spec = UsModelSpec(
            map_name=SENATE_MAP,
            baseline_election_name="2020 US Senate Election",
            election_type="us_test_model",
            election_name_prefix="US Test UNS",
            trend_cache_json=tmp_path / "trends.json",
            trend_cache_meta_json=tmp_path / "trends_meta.json",
            seat_name_allowlist=senate_field_allowlist(
                class_state_allowlist(2, snapshot), specials
            ),
            national_poll_map_name=HOUSE_MAP,
            seat_baseline_overrides={
                special.seat: special.baseline_election_id for special in specials
            },
        )
        return SimpleNamespace(
            spec=spec,
            seats=seats,
            dem=dem,
            rep=rep,
            pollster=pollster,
            senate_map=senate_map,
        )

    def test_a_dry_run_projects_35_seats(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = self._world(db, tmp_path)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_us_senate_model.py",
                "--dry-run",
                "--as-of-date",
                "2026-06-01",
                "--since-date",
                "2026-04-01",
            ],
        )

        assert main_for_spec(world.spec, db_factory=lambda: db) == 0

        assert "projected seats: 35" in capsys.readouterr().out
        # A dry run writes nothing.
        assert not world.spec.trend_cache_json.exists()
        assert not world.spec.trend_cache_meta_json.exists()

    def test_recorded_vote_summary_counts_only_the_field_and_each_special_once(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._world(db, tmp_path)
        spec = dataclasses.replace(world.spec, election_type="us_senate_model")
        cfg = dataclasses.replace(
            _cfg(spec),
            as_of_date=date(2026, 6, 3),
            since_date=date(2026, 6, 2),
            dry_run=False,
        )

        name, projected, _, winners, _, _, _ = run_simulation(db, cfg)

        expected_ids = {
            world.seats[name].id for name in (*CLASS2_2026, "Florida", "Ohio")
        }
        assert {row["seat_id"] for row in projected} == expected_ids
        assert sum(winners.values()) == 35
        election = db.get_election_by_name(name)
        assert election is not None
        stored = db.get_votes_for_election(election.id)
        assert {vote.seat_id for vote in stored} == expected_ids
        totals = {
            party_id: sum(
                float(vote.vote_total or 0.0)
                for vote in stored
                if vote.party_id == party_id
            )
            for party_id in (world.dem.id, world.rep.id)
        }
        assert totals == {world.rep.id: 20900.0, world.dem.id: 14100.0}
        parties = json.loads(world.spec.trend_cache_json.read_text())[0]["parties"]
        assert parties[str(world.rep.id)] == {"s": 35, "v": 59.7}
        assert parties[str(world.dem.id)] == {"s": 0, "v": 40.3}

    def test_the_specials_are_the_two_extra_seats(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._world(db, tmp_path)
        _, projected, _, _, _, _, _ = run_simulation(db, _cfg(world.spec))
        projected_ids = {int(row["seat_id"]) for row in projected}
        by_id = {seat.id: name for name, seat in world.seats.items()}

        assert sorted(by_id[seat_id] for seat_id in projected_ids) == sorted(
            (*CLASS2_2026, "Florida", "Ohio")
        )

    def test_without_the_shell_key_the_field_is_the_33_class_2_seats(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._world(db, tmp_path, with_specials=False)

        _, projected, _, _, _, _, _ = run_simulation(db, _cfg(world.spec))

        assert len({int(row["seat_id"]) for row in projected}) == 33

    def test_ohio_swings_from_2022_and_georgia_from_2020(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._world(db, tmp_path)
        rep = world.rep

        _, projected, _, _, _, _, _ = run_simulation(db, _cfg(world.spec))

        # Baseline national R share: 33 seats at 600/1000 and two at 550/1000 →
        # 20900/35000 = 59.71. The generic ballot is 50/50, so the swing is −9.71.
        swing = 50.0 - 20900.0 / 35000.0 * 100.0
        assert _shares_by_party(projected, world.seats["Ohio"].id)[
            rep.id
        ] == pytest.approx(55.0 + swing, abs=0.05)
        assert _shares_by_party(projected, world.seats["Florida"].id)[
            rep.id
        ] == pytest.approx(55.0 + swing, abs=0.05)
        assert _shares_by_party(projected, world.seats["Georgia"].id)[
            rep.id
        ] == pytest.approx(60.0 + swing, abs=0.05)

    def test_a_specials_own_polls_blend_against_its_2022_baseline(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._world(db, tmp_path)
        rep, dem, ohio = world.rep, world.dem, world.seats["Ohio"]
        matchup = "Husted (R) vs Brown (D)"
        db.set_tracked_matchup(world.senate_map.id, ohio.id, matchup, source="auto")
        _add_poll(
            db,
            map_id=world.senate_map.id,
            pollster=world.pollster,
            end=date(2026, 6, 1),
            rows=[(rep.id, 40.0), (dem.id, 60.0)],
            seat_id=ohio.id,
            matchup=matchup,
        )

        _, projected, _, _, _, _, diagnostics = run_simulation(db, _cfg(world.spec))

        # α = 0.5: half the way from the 2022 baseline (55) to the poll (40), plus
        # half the uniform swing. On the 2020 baseline Ohio would have no votes and
        # would not be projected at all.
        swing = 50.0 - 20900.0 / 35000.0 * 100.0
        assert diagnostics == [
            f"SEAT_POLL Ohio n=1 W=1.000 alpha=0.500 matchup={matchup}"
        ]
        assert _shares_by_party(projected, ohio.id)[rep.id] == pytest.approx(
            55.0 + 0.5 * (40.0 - 55.0) + 0.5 * swing, abs=0.05
        )

    def test_an_unresolvable_baseline_id_fails_the_run_clearly(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = self._world(db, tmp_path)
        spec = dataclasses.replace(
            world.spec, seat_baseline_overrides={"Ohio": "2022-us-senate-special"}
        )

        with pytest.raises(ValueError, match="2022-us-senate-special"):
            run_simulation(db, _cfg(spec))


# ── --rebuild-history: the window ─────────────────────────────────────────────


class TestRebuildWindow:
    def test_no_existing_dates_means_nothing_to_rebuild(self) -> None:
        assert rebuild_window([], date(2026, 1, 1), date(2026, 6, 1)) is None

    def test_a_single_date_rebuilds_just_that_date(self) -> None:
        day = date(2026, 3, 1)

        assert rebuild_window({day}, date(2026, 1, 1), date(2026, 6, 1)) == (day, day)

    def test_a_gap_is_spanned_not_skipped(self) -> None:
        # Unsorted on purpose: the helper must not trust input order.
        existing = {date(2026, 3, 10), date(2026, 3, 1), date(2026, 3, 4)}

        assert rebuild_window(existing, date(2026, 1, 1), date(2026, 6, 1)) == (
            date(2026, 3, 1),
            date(2026, 3, 10),
        )

    def test_polls_wider_than_the_series_leave_it_alone(self) -> None:
        existing = {date(2026, 3, 1), date(2026, 3, 10)}

        assert rebuild_window(existing, date(2025, 1, 1), date(2026, 12, 31)) == (
            date(2026, 3, 1),
            date(2026, 3, 10),
        )

    def test_polls_narrower_than_the_series_trim_both_ends(self) -> None:
        existing = {date(2026, 3, 1), date(2026, 3, 10)}

        assert rebuild_window(existing, date(2026, 3, 3), date(2026, 3, 8)) == (
            date(2026, 3, 3),
            date(2026, 3, 8),
        )

    def test_a_series_entirely_outside_the_polls_is_left_alone(self) -> None:
        existing = {date(2026, 3, 1), date(2026, 3, 10)}

        assert rebuild_window(existing, date(2026, 4, 1), date(2026, 5, 1)) is None
        assert rebuild_window(existing, date(2025, 1, 1), date(2026, 2, 1)) is None

    def test_unknown_poll_bounds_rebuild_the_whole_series(self) -> None:
        existing = {date(2026, 3, 1), date(2026, 3, 10)}

        assert rebuild_window(existing, None, None) == (
            date(2026, 3, 1),
            date(2026, 3, 10),
        )


class TestCandidatePollDateBounds:
    def test_first_and_last_usable_poll(self, db: Database, tmp_path: Path) -> None:
        dem, _rep = _parties(db)
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        for end in (date(2026, 5, 1), date(2026, 6, 10), date(2026, 5, 20)):
            _add_poll(
                db,
                map_id=house_map.id,
                pollster=pollster,
                end=end,
                rows=[(dem.id, 50.0)],
            )
        scope = resolve_poll_scope(db, _us_spec(tmp_path, map_name=HOUSE_MAP))

        assert _poll_bounds(db, scope) == (date(2026, 5, 1), date(2026, 6, 10))
        assert _as_of_cap(db, scope) == date(2026, 6, 10)

    @pytest.mark.parametrize("rejection", ["zero_weight", "rowless"])
    def test_a_rejected_oldest_poll_does_not_move_the_start_back(
        self, db: Database, tmp_path: Path, rejection: str
    ) -> None:
        dem, _rep = _parties(db)
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")
        usable = db.add_pollster("YouGov", "yougov_us_house")
        excluded = db.add_pollster(
            "Excluded", "excluded", weight=0.0 if rejection == "zero_weight" else 1.0
        )
        _add_poll(
            db,
            map_id=house_map.id,
            pollster=excluded,
            end=date(2026, 5, 1),
            rows=[] if rejection == "rowless" else [(dem.id, 50.0)],
        )
        for end in (date(2026, 5, 20), date(2026, 6, 10)):
            _add_poll(
                db,
                map_id=house_map.id,
                pollster=usable,
                end=end,
                rows=[(dem.id, 50.0)],
            )
        scope = resolve_poll_scope(db, _us_spec(tmp_path, map_name=HOUSE_MAP))

        assert _poll_bounds(db, scope) == (date(2026, 5, 20), date(2026, 6, 10))

    def test_no_polls_is_none_both_ways(self, db: Database, tmp_path: Path) -> None:
        db.add_map(HOUSE_MAP, parliament="us_house")
        scope = resolve_poll_scope(db, _us_spec(tmp_path, map_name=HOUSE_MAP))

        assert _poll_bounds(db, scope) == (None, None)


# ── --rebuild-history: the CLI ────────────────────────────────────────────────


def _freeze_today(monkeypatch: pytest.MonkeyPatch, day: date) -> None:
    """Pin the run's notion of today inside ``_common``.

    ``--rebuild-history`` rejects ``--as-of-date``/``--as-of-days-back`` (they
    would delete every point above the as-of), so a rebuild test cannot state the
    as-of on the command line and fixes today instead — which is what the flags
    were standing in for. Preserve parsing and the all-history date bounds
    alongside the frozen clock.
    """
    monkeypatch.setattr(
        _common,
        "date",
        SimpleNamespace(
            today=lambda: day,
            fromisoformat=date.fromisoformat,
            min=date.min,
            max=date.max,
        ),
    )


class TestRebuildHistoryFlag:
    @pytest.mark.parametrize(
        "runner",
        ["run_us_house_model", "run_us_presidential_model", "run_us_senate_model"],
    )
    def test_every_runner_accepts_the_flag(self, runner: str) -> None:
        # The console appends exactly this spelling (console.us.models).
        module = importlib.import_module(f"models.us.{runner}")
        parser = build_arg_parser(module.SPEC)

        assert parser.parse_args(["--rebuild-history"]).rebuild_history is True
        assert parser.parse_args([]).rebuild_history is False


class TestRebuildHistoryRun:
    """``main_for_spec`` with the run and every disk/DB write swapped for recorders.

    The orchestration is tested with ``run_simulation``, the reset, the
    trend-date lookup and the meta writer all replaced, so the calls themselves
    can be asserted on; :class:`TestRebuildHistoryEndToEnd` runs the real thing
    against the ``db`` fixture.
    """

    EXISTING: ClassVar[set[date]] = {
        date(2026, 5, 25),
        date(2026, 6, 2),
        date(2026, 6, 4),
    }

    def _run(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        argv: list[str],
        existing: set[date] | None = None,
    ) -> SimpleNamespace:
        series = self.EXISTING if existing is None else existing
        dem, rep = _parties(db)
        house_map, _ = _seat_map_with_baseline(
            db, HOUSE_MAP, "us_house", {"Seat": {dem.id: 60, rep.id: 40}}
        )
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        for end in (date(2026, 6, 1), date(2026, 6, 10)):
            _add_poll(
                db,
                map_id=house_map.id,
                pollster=pollster,
                end=end,
                rows=[(dem.id, 50.0), (rep.id, 50.0)],
            )
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
        calls = SimpleNamespace(runs=[], resets=[], metas=[])

        def fake_run(
            _db: Database,
            cfg: UsSimulationConfig,
            *,
            poll_window: _common.SelectedPollWindow | None = None,
        ) -> tuple[Any, ...]:
            calls.runs.append(cfg)
            return (f"US Test UNS {cfg.as_of_date}", [], [], Counter(), None, {}, [])

        def fake_reset(
            _spec: UsModelSpec,
            start: date,
            end: date,
            *_: Any,
            map_id: int,
        ) -> tuple[int, int, int]:
            assert map_id == house_map.id
            calls.resets.append((start, end))
            return 0, 0, 0

        def fake_meta(
            _spec: UsModelSpec, as_of: date, since: date, *_: Any, **__: Any
        ) -> None:
            calls.metas.append((as_of, since))

        monkeypatch.setattr(_common, "run_simulation", fake_run)
        monkeypatch.setattr(_common, "reset_existing_model_outputs", fake_reset)
        monkeypatch.setattr(_common, "write_trend_cache_meta", fake_meta)
        monkeypatch.setattr(
            _common, "existing_trend_dates", lambda *_a, **_k: set(series)
        )
        monkeypatch.setattr(sys, "argv", ["run_us_house_model.py", *argv])
        _freeze_today(monkeypatch, self.TODAY)

        assert main_for_spec(spec, db_factory=lambda: db) == 0
        return calls

    # Today is 20 June, which caps to the last poll (10 June) and shifts the
    # window with it, so the single-date run looks back 80 days: 22 March → 10
    # June. Today rather than --as-of-date because --rebuild-history rejects it.
    TODAY = date(2026, 6, 20)
    ARGV: ClassVar[list[str]] = ["--since-date", "2026-04-01"]

    def test_existing_dates_are_recomputed_then_the_meta_is_written(
        self, db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = self._run(db, tmp_path, monkeypatch, [*self.ARGV, "--rebuild-history"])
        run_dates = [cfg.as_of_date for cfg in calls.runs]

        # 25 May predates the first poll, so it is dropped, and the rebuild starts
        # on 1 June and runs through the last existing date (4 June), gap included …
        assert calls.resets == [
            (date(2026, 5, 25), date(2026, 5, 31)),
        ]
        assert run_dates[:4] == [date(2026, 6, day) for day in (1, 2, 3, 4)]
        # … then the normal single-date path fills forward to the capped as-of …
        assert run_dates[4:] == [date(2026, 6, day) for day in range(5, 11)]
        # … and still writes the meta, once, for the capped as-of.
        assert calls.metas == [(date(2026, 6, 10), date(2026, 3, 22))]
        # The rebuild uses the single-date run's window, not --lookback-days' 365.
        assert all(
            cfg.as_of_date - cfg.since_date == timedelta(days=80) for cfg in calls.runs
        )
        assert not any(cfg.dry_run for cfg in calls.runs)

    def test_without_the_flag_history_is_left_alone(
        self, db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = self._run(db, tmp_path, monkeypatch, self.ARGV)

        assert calls.resets == []
        assert [cfg.as_of_date for cfg in calls.runs] == [
            date(2026, 6, day) for day in range(5, 11)
        ]
        assert calls.metas == [(date(2026, 6, 10), date(2026, 3, 22))]

    def test_the_rebuild_recomputes_even_with_no_reset_existing(
        self, db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = self._run(
            db,
            tmp_path,
            monkeypatch,
            [*self.ARGV, "--rebuild-history", "--no-reset-existing"],
        )

        assert calls.resets == [(date(2026, 5, 25), date(2026, 5, 31))]
        assert [cfg.as_of_date for cfg in calls.runs[:4]] == [
            date(2026, 6, day) for day in (1, 2, 3, 4)
        ]

    def test_a_dry_run_skips_the_rebuild(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        calls = self._run(
            db, tmp_path, monkeypatch, [*self.ARGV, "--rebuild-history", "--dry-run"]
        )

        assert "REBUILD-HISTORY skipped for dry-run mode" in capsys.readouterr().out
        assert calls.resets == []
        assert [cfg.as_of_date for cfg in calls.runs] == [date(2026, 6, 10)]
        assert calls.metas == []

    def test_a_series_wholly_before_the_polls_is_dropped_and_rebuilt(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # Every existing point predates the first poll (1 June), so the series
        # and the poll window do not overlap at all. The old points still go —
        # they are on the superseded basis — but the poll window is rebuilt in
        # their place rather than the series being deleted and left empty.
        calls = self._run(
            db,
            tmp_path,
            monkeypatch,
            [*self.ARGV, "--rebuild-history"],
            existing={date(2026, 5, 20), date(2026, 5, 25)},
        )
        out = capsys.readouterr().out

        assert calls.resets == [
            (date(2026, 5, 20), date(2026, 5, 31)),
        ]
        rebuilt = [cfg.as_of_date for cfg in calls.runs[:10]]
        assert rebuilt == [date(2026, 6, day) for day in range(1, 11)]
        assert "REBUILD-HISTORY from=2026-06-01 to=2026-06-10" in out
        assert "nothing to rebuild" not in out

    def test_an_empty_series_is_left_alone(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # The other reason rebuild_window returns None: there is no history to
        # recompute, so nothing is dropped and nothing is rebuilt — the ordinary
        # single-date run writes the first point.
        calls = self._run(
            db, tmp_path, monkeypatch, [*self.ARGV, "--rebuild-history"], existing=set()
        )

        assert "REBUILD-HISTORY nothing to rebuild" in capsys.readouterr().out
        assert calls.resets == []
        assert [cfg.as_of_date for cfg in calls.runs] == [date(2026, 6, 10)]


# ── partial readings (a blank candidate cell) ─────────────────────────────────


MI_SENATE = "Rogers (R) vs El-Sayed (D)"
MT_01 = "Downing (R) vs Tranel (D) vs Sheedy (L)"
ALASKA = "Dan S. Sullivan (R) vs Dan J. Sullivan (R) vs Heikes (R) vs Peltola (D)"
IA_01 = "Miller-Meeks (R) vs Bohannan (D) vs Bridgford (I)"
OH_10 = "Turner (R) vs Knickerbocker (D) vs McMasters (L)"


class TestMatchupStoredCandidateCount:
    def test_round_trips_a_built_label(self) -> None:
        columns = [
            CandidateColumn(
                index=1,
                party_name="Democratic",
                letter="D",
                surname="El-Sayed",
                full_name="Abdul El-Sayed",
            ),
            CandidateColumn(
                index=2,
                party_name="Republican",
                letter="R",
                surname="Rogers",
                full_name="Mike Rogers",
            ),
            CandidateColumn(
                index=3,
                party_name="Independent",
                letter="I",
                surname="Smith",
                full_name="Jo Smith",
            ),
        ]
        label = matchup_label(columns)
        assert label is not None

        assert us_polls_common.matchup_stored_candidate_count(label) == 3

    def test_a_candidate_with_an_unknown_suffix_is_not_counted(self) -> None:
        # The (WCP) column is never imported, so no poll of this race stores it.
        assert (
            us_polls_common.matchup_stored_candidate_count(f"{MI_SENATE} vs Doe (WCP)")
            == 2
        )

    def test_a_multi_letter_known_suffix_counts(self) -> None:
        assert (
            us_polls_common.matchup_stored_candidate_count(
                "Smith (R) vs Flanagan (DFL)"
            )
            == 2
        )


class TestMatchupCandidates:
    """Reading a label back into the candidates it names."""

    def test_alaskas_four_way_keeps_every_candidate_and_party(self) -> None:
        # Two Republicans share a surname, so the label carries their full names.
        candidates = us_polls_common.matchup_candidates(
            "Dan S. Sullivan (R) vs Dan J. Sullivan (R) vs Heikes (R) vs Peltola (D)"
        )

        assert [c.name for c in candidates] == [
            "Dan S. Sullivan",
            "Dan J. Sullivan",
            "Heikes",
            "Peltola",
        ]
        assert [c.party_name for c in candidates] == [
            "Republican",
            "Republican",
            "Republican",
            "Democratic",
        ]

    def test_an_unknown_suffix_is_dropped(self) -> None:
        candidates = us_polls_common.matchup_candidates(f"{MI_SENATE} vs Doe (WCP)")

        assert [c.name for c in candidates] == ["Rogers", "El-Sayed"]

    def test_a_multi_letter_suffix_keeps_its_own_letter(self) -> None:
        candidates = us_polls_common.matchup_candidates("Smith (R) vs Flanagan (DFL)")

        assert [(c.letter, c.party_name) for c in candidates] == [
            ("R", "Republican"),
            ("DFL", "Democratic"),
        ]

    def test_a_label_with_no_known_suffix_yields_nothing(self) -> None:
        assert (
            us_polls_common.matchup_candidates("Generic Republican vs Doe (WCP)") == ()
        )


class TestCandidateMatches:
    """Matching a label's name against a stored row's candidate name."""

    def test_a_surname_matches_the_full_stored_name(self) -> None:
        assert us_polls_common.candidate_matches("Heikes", "Gerald Heikes")

    def test_a_full_name_matches_itself(self) -> None:
        assert us_polls_common.candidate_matches("Dan S. Sullivan", "Dan S. Sullivan")

    def test_an_apostrophe_surname_matches(self) -> None:
        assert us_polls_common.candidate_matches("O'Rourke", "Beto O'Rourke")

    def test_a_different_candidate_does_not_match(self) -> None:
        assert not us_polls_common.candidate_matches("Heikes", "Mary Peltola")

    def test_matching_ignores_case_and_surrounding_space(self) -> None:
        assert us_polls_common.candidate_matches("  heikes ", "Gerald HEIKES")

    def test_a_generational_suffix_is_ignored_on_the_stored_name(self) -> None:
        assert us_polls_common.candidate_matches("Doe", "John Doe Jr.")


class TestMajorPartyNames:
    def test_the_two_major_parties_are_major(self) -> None:
        assert {"Democratic", "Republican"} == set(us_polls_common.MAJOR_PARTY_NAMES)

    def test_a_dfl_candidate_counts_as_major(self) -> None:
        (candidate,) = us_polls_common.matchup_candidates("Flanagan (DFL)")
        assert candidate.party_name in us_polls_common.MAJOR_PARTY_NAMES

    def test_an_independent_is_not_major(self) -> None:
        (candidate,) = us_polls_common.matchup_candidates("Osborn (I)")
        assert candidate.party_name not in us_polls_common.MAJOR_PARTY_NAMES


class TestPartialSeatReadings:
    """The materiality rule: a blank cell only disqualifies a poll if it is big.

    The shapes here are the live races the rule was measured against (see the
    issue plan's ground-truth table), so a change of verdict here is a change of
    verdict in production.
    """

    def test_a_material_missing_candidate_is_skipped(self) -> None:
        # The worked disaster: B polled Rogers at 48 and left El-Sayed blank.
        # Rescaled, B would read R 100 and drag the average to R 75.53. El-Sayed
        # polls 48.94 in the complete reading, so he is material and B goes.
        readings = [
            _reading(
                7,
                MI_SENATE,
                1.0,
                {REPUBLICAN: 51.06, DEMOCRAT: 48.94},
                candidate_shares={"mike rogers": 51.06, "abdul el-sayed": 48.94},
            ),
            _reading(
                7,
                MI_SENATE,
                1.0,
                {REPUBLICAN: 48.0},
                candidate_shares={"mike rogers": 48.0},
            ),
        ]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={7: MI_SENATE},
            national_matchup=None,
            policy="per_seat",
        )[7]

        assert average.shares[REPUBLICAN] == pytest.approx(51.06)
        assert average.shares[DEMOCRAT] == pytest.approx(48.94)
        assert (average.n_polls, average.n_skipped) == (1, 1)
        assert average.blocking_candidates == ("El-Sayed",)
        assert average.total_weight == pytest.approx(1.0)

    def test_an_immaterial_missing_candidate_is_admitted(self) -> None:
        # MT-01: two complete readings put Sheedy (L) on 5, so the two that leave
        # his cell blank are still worth averaging. Today's rule dropped both.
        sheedy = 5.0
        assert sheedy < MATERIAL_CANDIDATE_SHARE
        complete = [
            (44.0, 44.0, sheedy),
            (42.0, 41.0, sheedy),
        ]
        readings = [
            _reading(
                9,
                MT_01,
                1.0,
                {REPUBLICAN: rep, DEMOCRAT: dem, LIBERTARIAN: lib},
                candidate_shares={
                    "ryan downing": rep,
                    "monica tranel": dem,
                    "sid sheedy": lib,
                },
            )
            for rep, dem, lib in complete
        ] + [
            _reading(
                9,
                MT_01,
                1.0,
                {REPUBLICAN: rep, DEMOCRAT: dem},
                candidate_shares={"ryan downing": rep, "monica tranel": dem},
            )
            for rep, dem in ((48.0, 43.0), (43.0, 45.0))
        ]

        average = aggregate_seat_polls(
            readings, seat_matchups={9: MT_01}, national_matchup=None, policy="per_seat"
        )[9]

        assert (average.n_polls, average.n_skipped) == (4, 0)
        assert average.blocking_candidates == ()

    def test_a_missing_candidate_is_seen_even_when_their_party_is_present(self) -> None:
        # Alaska names three Republicans. A poll that drops the second of them
        # still stores Republican rows, so only a per-candidate test finds the
        # gap — and finding it is not the same as minding it: he polls 4.
        readings = [
            _reading(
                3,
                ALASKA,
                1.0,
                {REPUBLICAN: 29.0, DEMOCRAT: 44.0},
                candidate_count=4,
                candidate_shares={
                    "dan s. sullivan": 22.0,
                    "dan j. sullivan": 4.0,
                    "gerald heikes": 3.0,
                    "mary peltola": 44.0,
                },
            ),
            _reading(
                3,
                ALASKA,
                1.0,
                {REPUBLICAN: 28.0, DEMOCRAT: 45.0},
                candidate_count=3,
                candidate_shares={
                    "dan s. sullivan": 24.0,
                    "gerald heikes": 4.0,
                    "mary peltola": 45.0,
                },
            ),
        ]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={3: ALASKA},
            national_matchup=None,
            policy="per_seat",
        )[3]

        assert (average.n_polls, average.n_skipped) == (2, 0)

        # Proof the gap was actually seen and not simply read as complete: the
        # same pair, with the missing Republican polling over the threshold,
        # blocks — and the rule names him, not his party.
        readings[0].candidate_shares["dan j. sullivan"] = MATERIAL_CANDIDATE_SHARE
        material = aggregate_seat_polls(
            readings,
            seat_matchups={3: ALASKA},
            national_matchup=None,
            policy="per_seat",
        )[3]

        assert (material.n_polls, material.n_skipped) == (1, 1)
        assert material.blocking_candidates == ("Dan J. Sullivan",)

    def test_a_material_third_party_candidate_still_blocks(self) -> None:
        # IA-01: Bridgford (I) polls 11 where both major parties are present, so
        # the reading missing him is thrown out and says so by name.
        bridgford = MATERIAL_CANDIDATE_SHARE + 1.0
        readings = [
            _reading(
                4,
                IA_01,
                1.0,
                {REPUBLICAN: 35.0, DEMOCRAT: 40.0, INDEPENDENT: bridgford},
                candidate_shares={
                    "mariannette miller-meeks": 35.0,
                    "christina bohannan": 40.0,
                    "nicole bridgford": bridgford,
                },
            ),
            _reading(
                4,
                IA_01,
                1.0,
                {REPUBLICAN: 39.0, DEMOCRAT: 43.0},
                candidate_shares={
                    "mariannette miller-meeks": 39.0,
                    "christina bohannan": 43.0,
                },
            ),
        ]

        average = aggregate_seat_polls(
            readings, seat_matchups={4: IA_01}, national_matchup=None, policy="per_seat"
        )[4]

        assert (average.n_polls, average.n_skipped) == (1, 1)
        assert average.blocking_candidates == ("Bridgford",)

    def test_a_candidate_exactly_on_the_threshold_is_material(self) -> None:
        # The comparison is ``>=``: a candidate standing exactly on the constant
        # blocks, and the same race one hundredth below it does not.
        def readings_with(share: float) -> list[Any]:
            return [
                _reading(
                    4,
                    IA_01,
                    1.0,
                    {REPUBLICAN: 45.0, DEMOCRAT: 45.0, INDEPENDENT: share},
                    candidate_shares={
                        "mariannette miller-meeks": 45.0,
                        "christina bohannan": 45.0,
                        "nicole bridgford": share,
                    },
                ),
                _reading(
                    4,
                    IA_01,
                    1.0,
                    {REPUBLICAN: 50.0, DEMOCRAT: 50.0},
                    candidate_shares={
                        "mariannette miller-meeks": 50.0,
                        "christina bohannan": 50.0,
                    },
                ),
            ]

        def skipped(share: float) -> Any:
            return aggregate_seat_polls(
                readings_with(share),
                seat_matchups={4: IA_01},
                national_matchup=None,
                policy="per_seat",
            )[4].n_skipped

        assert skipped(MATERIAL_CANDIDATE_SHARE) == 1
        assert skipped(MATERIAL_CANDIDATE_SHARE - 0.01) == 0

    def test_with_no_complete_reading_a_minor_candidate_is_presumed_immaterial(
        self,
    ) -> None:
        # OH-10: every stored poll leaves McMasters (L) blank, so there is
        # nothing to measure him against. A Libertarian gets the benefit of the
        # doubt — today's rule left this seat with no usable readings at all.
        readings = [
            _reading(
                5,
                OH_10,
                1.0,
                {REPUBLICAN: rep, DEMOCRAT: dem},
                candidate_shares={"mike turner": rep, "amy knickerbocker": dem},
            )
            for rep, dem in ((47.0, 42.0), (45.0, 44.0))
        ]

        average = aggregate_seat_polls(
            readings, seat_matchups={5: OH_10}, national_matchup=None, policy="per_seat"
        )[5]

        assert (average.n_polls, average.n_skipped) == (2, 0)
        assert average.blocking_candidates == ()

    def test_with_no_complete_reading_a_major_candidate_is_presumed_material(
        self,
    ) -> None:
        # The same race with the Democrat blank instead: the one-side-numbered
        # disaster, which the fallback must still refuse even unmeasured. The
        # seat keeps its uniform-swing fallback.
        averages = aggregate_seat_polls(
            [
                _reading(
                    5,
                    OH_10,
                    1.0,
                    {REPUBLICAN: rep, LIBERTARIAN: lib},
                    candidate_shares={"mike turner": rep, "bob mcmasters": lib},
                )
                for rep, lib in ((47.0, 4.0), (45.0, 5.0))
            ],
            seat_matchups={5: OH_10},
            national_matchup=None,
            policy="per_seat",
        )

        assert averages[5] == SeatPollAverage(
            total_weight=0.0,
            shares={},
            n_polls=0,
            matchup=OH_10,
            n_skipped=2,
            blocking_candidates=("Knickerbocker",),
        )
        blended = blend_seat_swings(
            seat_averages=averages,
            seat_party_vote_totals={5: {REPUBLICAN: 600.0, DEMOCRAT: 400.0}},
            region_by_seat_id={5: 1},
            region_swings={1: {REPUBLICAN: -5.0, DEMOCRAT: 5.0}},
            party_universe={REPUBLICAN, DEMOCRAT},
            party_name_by_id={},
            parent_seat_by_id={},
            prior_weight=1.0,
        )
        assert blended == {}

    def test_an_unimported_candidate_is_not_expected(self) -> None:
        matchup = f"{MI_SENATE} vs Doe (WCP)"
        readings = [_reading(7, matchup, 1.0, {REPUBLICAN: 45.0, DEMOCRAT: 44.0})]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={7: matchup},
            national_matchup=None,
            policy="per_seat",
        )[7]

        assert (average.n_polls, average.n_skipped) == (1, 0)

    def test_an_unimported_candidate_is_not_expected_of_a_named_reading_either(
        self,
    ) -> None:
        # (WCP) is never imported, so a poll that names everyone else is complete.
        matchup = f"{MI_SENATE} vs Doe (WCP)"
        readings = [
            _reading(
                7,
                matchup,
                1.0,
                {REPUBLICAN: 45.0, DEMOCRAT: 44.0},
                candidate_shares={"mike rogers": 45.0, "abdul el-sayed": 44.0},
            )
        ]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={7: matchup},
            national_matchup=None,
            policy="per_seat",
        )[7]

        assert (average.n_polls, average.n_skipped) == (1, 0)

    def test_same_party_candidates_are_counted_row_by_row(self) -> None:
        # Alaska's four-way race sums to two parties, but a full poll stores four rows.
        matchup = "Sullivan (R) vs Dunleavy (R) vs Begich (R) vs Peltola (D)"
        readings = [
            _reading(
                3, matchup, 1.0, {REPUBLICAN: 45.0, DEMOCRAT: 40.0}, candidate_count=4
            ),
            _reading(
                3, matchup, 1.0, {REPUBLICAN: 30.0, DEMOCRAT: 40.0}, candidate_count=3
            ),
        ]

        average = aggregate_seat_polls(
            readings,
            seat_matchups={3: matchup},
            national_matchup=None,
            policy="per_seat",
        )[3]

        assert (average.n_polls, average.n_skipped) == (1, 1)
        assert average.shares[REPUBLICAN] == pytest.approx(45.0 / 85.0 * 100.0)

    def test_a_reading_with_no_candidate_names_falls_back_to_the_row_count(
        self,
    ) -> None:
        # A poll stored before the candidate column cannot say who is missing, so
        # it keeps the old rule — and a seat with only such readings keeps its
        # fallback, with no ``blocked_by`` to report.
        averages = aggregate_seat_polls(
            [_reading(7, MI_SENATE, 1.0, {REPUBLICAN: 48.0}, candidate_shares={})],
            seat_matchups={7: MI_SENATE},
            national_matchup=None,
            policy="per_seat",
        )

        assert averages[7] == SeatPollAverage(
            total_weight=0.0, shares={}, n_polls=0, matchup=MI_SENATE, n_skipped=1
        )
        blended = blend_seat_swings(
            seat_averages=averages,
            seat_party_vote_totals={7: {REPUBLICAN: 600.0, DEMOCRAT: 400.0}},
            region_by_seat_id={7: 1},
            region_swings={1: {REPUBLICAN: -5.0, DEMOCRAT: 5.0}},
            party_universe={REPUBLICAN, DEMOCRAT},
            party_name_by_id={},
            parent_seat_by_id={},
            prior_weight=1.0,
        )
        assert blended == {}
        assert format_seat_poll_diagnostics(averages, {7: "Michigan"}, 1.0) == [
            f"SEAT_POLL Michigan n=0 W=0.000 alpha=0.000 matchup={MI_SENATE} skipped_material=1"
        ]

    def test_run_simulation_reports_the_skipped_reading(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = TestRunSimulationSeatBlending._senate_world(db, tmp_path)
        db.set_tracked_matchup(
            world.map_id, world.nebraska.id, NE_SENATE, source="auto"
        )
        for rows in (
            [(world.rep.id, 45.0), (world.independent.id, 40.0)],
            [(world.rep.id, 48.0)],
        ):
            _add_poll(
                db,
                map_id=world.map_id,
                pollster=world.pollster,
                end=date(2026, 6, 1),
                rows=rows,
                seat_id=world.nebraska.id,
                matchup=NE_SENATE,
            )

        _, _, _, _, _, _, diagnostics = run_simulation(db, _cfg(world.spec))

        assert diagnostics == [
            f"SEAT_POLL Nebraska n=1 W=1.000 alpha=0.500 matchup={NE_SENATE} skipped_material=1"
        ]

    def test_run_simulation_uses_a_poll_missing_only_a_minor_candidate(
        self, db: Database, tmp_path: Path
    ) -> None:
        # End to end: the second poll stores two of the matchup's three
        # candidates, so the row-count rule dropped it. Siadek (L) polls 4 in the
        # complete poll, so the new rule keeps both — n=2, nothing skipped.
        world = TestRunSimulationSeatBlending._senate_world(db, tmp_path)
        libertarian = db.add_party("Libertarian", short_name="L")
        db.set_tracked_matchup(
            world.map_id, world.nebraska.id, NE_SENATE_THREE, source="auto"
        )
        for rows in (
            [
                (world.rep.id, 45.0, "Pete Ricketts"),
                (world.independent.id, 40.0, "Dan Osborn"),
                (libertarian.id, 4.0, "Gene Siadek"),
            ],
            [
                (world.rep.id, 48.0, "Pete Ricketts"),
                (world.independent.id, 44.0, "Dan Osborn"),
            ],
        ):
            _add_poll(
                db,
                map_id=world.map_id,
                pollster=world.pollster,
                end=date(2026, 6, 1),
                rows=rows,
                seat_id=world.nebraska.id,
                matchup=NE_SENATE_THREE,
            )

        _, _, _, _, _, _, diagnostics = run_simulation(db, _cfg(world.spec))

        assert diagnostics == [
            f"SEAT_POLL Nebraska n=2 W=2.000 alpha=0.667 matchup={NE_SENATE_THREE}"
        ]


# ── latest poll used: national and seat polls ─────────────────────────────────


class TestLatestPollUsedCoversSeatPolls:
    def test_the_newest_used_seat_poll_is_the_latest_poll_used(
        self, db: Database, tmp_path: Path
    ) -> None:
        # The generic ballot last moved on 1 June; Nebraska was polled on the 5th.
        world = TestRunSimulationSeatBlending._senate_world(db, tmp_path)
        db.set_tracked_matchup(
            world.map_id, world.nebraska.id, NE_SENATE, source="auto"
        )
        emerson = db.add_pollster("Emerson", "emerson_us_senate")
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=emerson,
            end=date(2026, 6, 5),
            rows=[(world.rep.id, 45.0), (world.independent.id, 40.0)],
            seat_id=world.nebraska.id,
            matchup=NE_SENATE,
        )
        # Newer, but never used: a partial Nebraska poll and an untracked Wyoming one.
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 7),
            rows=[(world.rep.id, 48.0)],
            seat_id=world.nebraska.id,
            matchup=NE_SENATE,
        )
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 8),
            rows=[(world.rep.id, 55.0), (world.dem.id, 40.0)],
            seat_id=world.wyoming.id,
            matchup="Lummis (R) vs Doe (D)",
        )

        _, _, _, _, usage, _, _ = run_simulation(
            db, _cfg(world.spec, as_of=date(2026, 6, 10))
        )

        assert usage == LatestPollUsage(
            pollster="Emerson",
            fieldwork_start=date(2026, 6, 5),
            fieldwork_end=date(2026, 6, 5),
            matchup=NE_SENATE,
        )

    def test_ignoring_seat_polls_keeps_the_national_latest(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = TestRunSimulationSeatBlending._senate_world(db, tmp_path)
        db.set_tracked_matchup(
            world.map_id, world.nebraska.id, NE_SENATE, source="auto"
        )
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 5),
            rows=[(world.rep.id, 45.0), (world.independent.id, 40.0)],
            seat_id=world.nebraska.id,
            matchup=NE_SENATE,
        )

        _, _, _, _, usage, _, _ = run_simulation(
            db, _cfg(world.spec, as_of=date(2026, 6, 10), ignore_seat_polls=True)
        )

        assert usage is not None and usage.fieldwork_end == date(2026, 6, 1)

    def test_latest_of_prefers_the_later_poll_and_the_first_on_a_tie(self) -> None:
        national = LatestPollUsage("YouGov", date(2026, 6, 1), date(2026, 6, 3))
        same_day = LatestPollUsage(
            "Emerson", date(2026, 6, 1), date(2026, 6, 3), NE_SENATE
        )
        later = LatestPollUsage("Siena", date(2026, 6, 2), date(2026, 6, 4), NE_SENATE)

        assert _common.latest_poll_usage_of([None, national, same_day]) == national
        assert _common.latest_poll_usage_of([national, later, None]) == later
        assert _common.latest_poll_usage_of([None]) is None


# ── the as-of cap follows the projected seats only ────────────────────────────


class TestAsOfCapFollowsTheAllowlist:
    def test_a_seat_the_run_does_not_project_cannot_move_the_cap(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = TestRunSimulationSeatBlending._senate_world(db, tmp_path)
        spec = dataclasses.replace(
            world.spec, seat_name_allowlist=frozenset({"Nebraska"})
        )
        wyoming_matchup = "Lummis (R) vs Doe (D)"
        db.set_tracked_matchup(
            world.map_id, world.wyoming.id, wyoming_matchup, source="auto"
        )
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=[(world.rep.id, 55.0), (world.dem.id, 40.0)],
            seat_id=world.wyoming.id,
            matchup=wyoming_matchup,
        )

        scope = resolve_poll_scope(db, spec)

        assert _poll_bounds(db, scope) == (date(2026, 6, 1), date(2026, 6, 1))
        # Without the allowlist Wyoming is projected, and its poll counts.
        assert _as_of_cap(db, resolve_poll_scope(db, world.spec)) == date(2026, 6, 20)

    def test_a_projected_seat_still_moves_it(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = TestRunSimulationSeatBlending._senate_world(db, tmp_path)
        spec = dataclasses.replace(
            world.spec, seat_name_allowlist=frozenset({"Nebraska"})
        )
        db.set_tracked_matchup(
            world.map_id, world.nebraska.id, NE_SENATE, source="auto"
        )
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 12),
            rows=[(world.rep.id, 45.0), (world.independent.id, 40.0)],
            seat_id=world.nebraska.id,
            matchup=NE_SENATE,
        )

        assert _as_of_cap(db, resolve_poll_scope(db, spec)) == date(2026, 6, 12)


# ── the US model's database path is resolved when called ──────────────────────


class TestDatabasePathAtCallTime:
    def test_the_default_follows_database_path_when_called(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        only_the_test_database: Path,
    ) -> None:
        monkeypatch.setenv("DATABASE_PATH", str(only_the_test_database))
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
        house_map = db.add_map(HOUSE_MAP, parliament="us_house")

        for day in (1, 2):
            as_of = date(2026, 6, day)
            persist_projection(
                spec, house_map.id, as_of, f"US Test UNS {as_of}", [], {}
            )

        assert existing_trend_dates(spec, map_id=house_map.id) == {
            date(2026, 6, 1),
            date(2026, 6, 2),
        }
        assert reset_existing_model_outputs(
            spec, date(2026, 6, 2), date(2026, 6, 2), map_id=house_map.id
        ) == (1, 0, 0)
        assert delete_model_for_as_of_date(
            spec, date(2026, 6, 1), map_id=house_map.id
        ) == (1, 0)
        assert existing_trend_dates(spec, map_id=house_map.id) == set()
        assert _common.default_sqlite_path() == only_the_test_database


# ── --rebuild-history: usage errors and the real thing ────────────────────────


class _StopAfterParsingError(Exception):
    """Raised by a stub ``db_factory`` to prove argument parsing let the run through."""


class TestRebuildHistoryRejectsABackfillRange:
    @pytest.mark.parametrize(
        ("extra", "named"),
        [
            (["--start-date", "2026-06-01"], "--start-date"),
            (["--end-date", "2026-06-10"], "--end-date"),
            (
                ["--start-date", "2026-06-01", "--end-date", "2026-06-10"],
                "--start-date",
            ),
            # An explicit as-of is rejected too: the cap only ever lowers the
            # as-of date, so a past one would delete every point above it and
            # rebuild only up to it.
            (["--as-of-date", "2026-06-01"], "--as-of-date"),
            (["--as-of-days-back", "30"], "--as-of-days-back"),
        ],
    )
    def test_is_a_usage_error_before_any_database_is_opened(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        extra: list[str],
        named: str,
    ) -> None:
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
        monkeypatch.setattr(
            sys,
            "argv",
            ["run_us_house_model.py", "--dry-run", "--rebuild-history", *extra],
        )

        def no_database() -> Database:
            raise AssertionError("a usage error must not open a database")

        with pytest.raises(SystemExit) as exc_info:
            main_for_spec(spec, db_factory=no_database)

        assert exc_info.value.code == 2
        assert (
            f"--rebuild-history cannot be combined with {named}"
            in capsys.readouterr().err
        )

    def test_the_flag_alone_is_accepted(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The as-of flags' defaults (None and 0) must not read as "given".
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
        monkeypatch.setattr(
            sys, "argv", ["run_us_house_model.py", "--dry-run", "--rebuild-history"]
        )

        opened = SimpleNamespace(count=0)

        def counting_database() -> Database:
            opened.count += 1
            raise _StopAfterParsingError

        with pytest.raises(_StopAfterParsingError):
            main_for_spec(spec, db_factory=counting_database)

        assert opened.count == 1


VANCE_SHAPIRO = "Vance (R) vs Shapiro (D)"


def _model_winners(db_path: Path, spec: UsModelSpec) -> dict[date, set[int]]:
    """Each persisted model election's date → the party ids it elected."""
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT e.name, v.party_id FROM elections e JOIN votes v ON v.election_id = e.id "
            "WHERE e.type = ? AND v.elected = 1",
            (spec.election_type,),
        ).fetchall()
    winners: dict[date, set[int]] = defaultdict(set)
    for name, party_id in rows:
        winners[date.fromisoformat(str(name).rsplit(" ", 1)[1])].add(int(party_id))
    return dict(winners)


def _trend_dates(spec: UsModelSpec) -> set[date]:
    entries = json.loads(spec.trend_cache_json.read_text(encoding="utf-8"))
    return {date.fromisoformat(entry["as_of_date"]) for entry in entries}


def _days(first: date, last: date) -> set[date]:
    return {first + timedelta(days=n) for n in range((last - first).days + 1)}


class TestRebuildHistoryEndToEnd:
    """``main_for_spec`` for real against the ``db`` fixture: elections, trend JSON, meta."""

    @staticmethod
    def _main(
        db: Database, spec: UsModelSpec, monkeypatch: pytest.MonkeyPatch, *argv: str
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["runner.py", *argv])
        assert main_for_spec(spec, db_factory=lambda: db) == 0

    def test_a_cap_that_moves_back_leaves_no_old_matchup_point_after_it(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        only_the_test_database: Path,
    ) -> None:
        dem, rep = _parties(db)
        pollster = db.add_pollster("Emerson", "emerson_us_president")
        president_map, _seats = _seat_map_with_baseline(
            db,
            PRESIDENT_MAP,
            "us_presidential",
            {
                "Nevada": {rep.id: 510.0, dem.id: 490.0},
                "Arizona": {rep.id: 520.0, dem.id: 480.0},
            },
        )
        # Newsom polls to 10 September and carries both states; Shapiro was last
        # polled on 20 August and loses both.
        for matchup, ends, rows in (
            (
                VANCE_NEWSOM,
                (date(2026, 8, 1), date(2026, 9, 10)),
                [(dem.id, 60.0), (rep.id, 40.0)],
            ),
            (
                VANCE_SHAPIRO,
                (date(2026, 8, 1), date(2026, 8, 20)),
                [(dem.id, 40.0), (rep.id, 60.0)],
            ),
        ):
            for end in ends:
                _add_poll(
                    db,
                    map_id=president_map.id,
                    pollster=pollster,
                    end=end,
                    rows=rows,
                    matchup=matchup,
                )
        spec = _us_spec(
            tmp_path,
            map_name=PRESIDENT_MAP,
            tracked_matchup_required=True,
            seat_matchup_policy="national",
        )
        db.set_tracked_matchup(president_map.id, None, VANCE_NEWSOM, source="manual")
        self._main(
            db,
            spec,
            monkeypatch,
            "--start-date",
            "2026-08-01",
            "--end-date",
            "2026-09-10",
        )
        before = _model_winners(only_the_test_database, spec)
        assert set(before) == _days(date(2026, 8, 1), date(2026, 9, 10))
        assert before[date(2026, 9, 10)] == {dem.id}

        db.set_tracked_matchup(president_map.id, None, VANCE_SHAPIRO, source="manual")
        _freeze_today(monkeypatch, date(2026, 9, 10))
        self._main(
            db, spec, monkeypatch, "--rebuild-history", "--since-date", "2026-07-12"
        )

        after = _model_winners(only_the_test_database, spec)
        # The cap moved back to Shapiro's last poll, and nothing survives past it …
        assert set(after) == _days(date(2026, 8, 1), date(2026, 8, 20))
        # … while every point left was recomputed on the new matchup.
        assert all(winners == {rep.id} for winners in after.values())
        assert max(_trend_dates(spec)) <= date(2026, 8, 20)
        meta = json.loads(spec.trend_cache_meta_json.read_text(encoding="utf-8"))
        assert meta["as_of_date"] == "2026-08-20"
        assert meta["matchup"] == VANCE_SHAPIRO

    def test_points_before_the_first_poll_are_dropped(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        only_the_test_database: Path,
    ) -> None:
        # Like the Senate's 33-seat points from before the specials joined: a
        # point older than every poll is a baseline-only projection on the old
        # basis, and a rebuild must not leave it behind.
        dem, rep = _parties(db)
        pollster = db.add_pollster("YouGov", "yougov_us_house")
        house_map, _seats = _seat_map_with_baseline(
            db,
            HOUSE_MAP,
            "us_house",
            {
                "CA-40": {rep.id: 550.0, dem.id: 450.0},
                "TX-02": {rep.id: 600.0, dem.id: 400.0},
            },
        )
        for end in (date(2026, 6, 1), date(2026, 6, 10)):
            _add_poll(
                db,
                map_id=house_map.id,
                pollster=pollster,
                end=end,
                rows=[(dem.id, 50.0), (rep.id, 50.0)],
            )
        spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
        self._main(
            db,
            spec,
            monkeypatch,
            "--start-date",
            "2026-05-20",
            "--end-date",
            "2026-06-10",
        )
        assert min(_model_winners(only_the_test_database, spec)) == date(2026, 5, 20)

        _freeze_today(monkeypatch, date(2026, 6, 10))
        self._main(
            db, spec, monkeypatch, "--rebuild-history", "--since-date", "2026-04-11"
        )

        assert set(_model_winners(only_the_test_database, spec)) == _days(
            date(2026, 6, 1), date(2026, 6, 10)
        )
        assert min(_trend_dates(spec)) >= date(2026, 6, 1)


CONTRIBUTOR_MATCHUP = "Red (R) vs Blue (D) vs Gold (L)"


def _contributor_world(db: Database, tmp_path: Path, contest: str) -> SimpleNamespace:
    dem, rep = _parties(db)
    libertarian = db.add_party("Libertarian", short_name="L")
    map_name = {"house": HOUSE_MAP, "senate": SENATE_MAP, "president": PRESIDENT_MAP}[
        contest
    ]
    election_map, seats = _seat_map_with_baseline(
        db,
        map_name,
        "us_presidential" if contest == "president" else f"us_{contest}",
        {
            "Maine": {dem.id: 400.0, rep.id: 600.0},
            "Maine CD-2": {dem.id: 400.0, rep.id: 600.0},
        },
    )
    national_map = (
        db.add_map(HOUSE_MAP, parliament="us_house")
        if contest == "senate"
        else election_map
    )
    national_matchup = CONTRIBUTOR_MATCHUP if contest == "president" else None
    if national_matchup:
        db.set_tracked_matchup(national_map.id, None, national_matchup, source="manual")
    db.set_tracked_matchup(
        election_map.id, seats["Maine"].id, CONTRIBUTOR_MATCHUP, source="manual"
    )
    pollster = db.add_pollster("Contributor", f"contributor_{contest}")
    spec = _us_spec(
        tmp_path,
        map_name=map_name,
        national_poll_map_name=HOUSE_MAP if contest == "senate" else None,
        tracked_matchup_required=contest == "president",
        seat_matchup_policy="national" if contest == "president" else "per_seat",
    )
    cfg = dataclasses.replace(
        _cfg(spec, as_of=date(2026, 6, 30)), since_date=date(2026, 6, 1)
    )
    national_id = _add_poll(
        db,
        map_id=national_map.id,
        pollster=pollster,
        end=date(2026, 6, 10),
        rows=[(dem.id, 40.0), (rep.id, 60.0)],
        matchup=national_matchup,
    )
    return SimpleNamespace(
        spec=spec,
        cfg=cfg,
        scope=resolve_poll_scope(db, spec),
        pollster=pollster,
        map_id=election_map.id,
        national_map_id=national_map.id,
        national_matchup=national_matchup,
        national_id=national_id,
        seat=seats["Maine"],
        district=seats["Maine CD-2"],
        dem=dem,
        rep=rep,
        libertarian=libertarian,
        complete=[
            (rep.id, 40.0, "Red"),
            (dem.id, 45.0, "Blue"),
            (libertarian.id, 15.0, "Gold"),
        ],
    )


def _selected_window(
    db: Database, world: SimpleNamespace
) -> _common.SelectedPollWindow:
    return collect_poll_window(
        db,
        world.scope,
        since_date=world.cfg.since_date,
        as_of_date=world.cfg.as_of_date,
        half_life_days=world.cfg.half_life_days,
    )


class TestSelectedUsPollContributors:
    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("seat_scoped", [False, True])
    @pytest.mark.parametrize(
        "rejection", ["rowless", "zero_weight", "negative_weight", "wrong_matchup"]
    )
    def test_rejected_latest_poll_cannot_advance_metadata_or_bounds(
        self,
        db: Database,
        tmp_path: Path,
        contest: str,
        seat_scoped: bool,
        rejection: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        pollster = world.pollster
        if rejection in {"zero_weight", "negative_weight"}:
            pollster = db.add_pollster(
                "Excluded",
                "excluded",
                weight=0.0 if rejection == "zero_weight" else -1.0,
            )
        matchup = CONTRIBUTOR_MATCHUP if seat_scoped else world.national_matchup
        if rejection == "wrong_matchup":
            matchup = "Other (R) vs Blue (D)"
        rows = [] if rejection == "rowless" else world.complete
        _add_poll(
            db,
            map_id=world.map_id if seat_scoped else world.national_map_id,
            pollster=pollster,
            end=date(2026, 6, 20),
            rows=rows,
            seat_id=world.seat.id if seat_scoped else None,
            matchup=matchup,
        )
        selected = _selected_window(db, world)
        assert {poll.poll_id for poll in selected.contributors} == {world.national_id}
        assert selected.seat_contributors == ()
        assert selected.latest_poll is not None
        assert selected.latest_poll.poll_id == world.national_id
        assert run_simulation(db, world.cfg)[4] == selected.latest_poll
        assert _poll_bounds(
            db,
            world.scope,
            since_date=world.cfg.since_date,
            as_of_date=world.cfg.as_of_date,
        ) == (date(2026, 6, 10), date(2026, 6, 10))

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("reference_in_window", [False, True])
    def test_materiality_uses_the_same_selected_window_as_projection(
        self,
        db: Database,
        tmp_path: Path,
        contest: str,
        reference_in_window: bool,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        reference_id = _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 12) if reference_in_window else date(2026, 5, 31),
            rows=world.complete,
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        partial_id = _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=[(world.rep.id, 40.0, "Red"), (world.dem.id, 45.0, "Blue")],
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        selected = _selected_window(db, world)
        expected_id = reference_id if reference_in_window else partial_id
        assert [poll.poll_id for poll in selected.seat_contributors] == [expected_id]
        assert (
            selected.latest_poll is not None
            and selected.latest_poll.poll_id == expected_id
        )
        result = run_simulation(db, world.cfg)
        assert result[4] == selected.latest_poll
        average = selected.seat_averages[world.seat.id]
        assert average.n_skipped == int(reference_in_window)
        assert average.blocking_candidates == (("Gold",) if reference_in_window else ())
        assert ("skipped_material=1" in result[6][0]) == reference_in_window
        if contest == "president":
            assert _shares_by_party(result[1], world.district.id) == pytest.approx(
                _shares_by_party(result[1], world.seat.id)
            )

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    def test_no_decided_seat_shares_do_not_supply_a_contributor(
        self,
        db: Database,
        tmp_path: Path,
        contest: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=[
                (world.rep.id, 0.0, "Red"),
                (world.dem.id, 0.0, "Blue"),
                (world.libertarian.id, 0.0, "Gold"),
            ],
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        assert _selected_window(db, world).seat_contributors == ()
        assert _as_of_cap(db, world.scope) == date(2026, 6, 10)
        latest = run_simulation(db, world.cfg)[4]
        assert latest is not None and latest.poll_id == world.national_id

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    def test_explicit_zero_national_share_is_a_contributor(
        self,
        db: Database,
        tmp_path: Path,
        contest: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        zero_id = _add_poll(
            db,
            map_id=world.national_map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=[(world.dem.id, 0.0)],
            matchup=world.national_matchup,
        )
        selected = _selected_window(db, world)
        assert {poll.poll_id for poll in selected.national_contributors} == {
            world.national_id,
            zero_id,
        }
        assert (
            selected.latest_poll is not None and selected.latest_poll.poll_id == zero_id
        )
        assert run_simulation(db, world.cfg)[4] == selected.latest_poll

    def test_rebuild_start_reaches_polls_far_older_than_the_window(
        self, db: Database, tmp_path: Path
    ) -> None:
        world = _contributor_world(db, tmp_path, "house")
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(1900, 1, 1),
            rows=[(world.dem.id, 40.0)],
        )
        assert _poll_bounds(
            db,
            world.scope,
            since_date=world.cfg.since_date,
            as_of_date=world.cfg.as_of_date,
        ) == (date(1900, 1, 1), date(2026, 6, 10))

    @pytest.mark.parametrize(
        "weight, shares", [(1.0, {}), (0.0, {DEMOCRAT: 40.0}), (-1.0, {DEMOCRAT: 40.0})]
    )
    def test_national_aggregation_has_no_metadata_without_weighted_observations(
        self,
        weight: float,
        shares: dict[int, float],
    ) -> None:
        contributors: list[LatestPollUsage] = []
        weighted_sums, total_weights, latest = aggregate_national(
            [_reading(None, None, weight, shares)],
            None,
            contributors=contributors,
        )
        assert weighted_sums == total_weights == {}
        assert latest is None and contributors == []

    def test_regional_only_national_reading_contributes_once(self) -> None:
        reading = _reading(None, None, 1.0, {})
        reading.region_shares = {1: {DEMOCRAT: 0.0}, 2: {DEMOCRAT: 40.0}}
        contributors: list[LatestPollUsage] = []
        weighted_sums, total_weights, latest = aggregate_national(
            [reading],
            None,
            contributors=contributors,
        )
        assert weighted_sums == {(1, DEMOCRAT): 0.0, (2, DEMOCRAT): 40.0}
        assert total_weights == {(1, DEMOCRAT): 1.0, (2, DEMOCRAT): 1.0}
        assert len(contributors) == 1 and latest == contributors[0]


class TestCandidateUsPollCaps:
    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("latest_seat", [False, True])
    def test_cli_and_metadata_describe_the_latest_contributing_poll(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        contest: str,
        latest_seat: bool,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        election_type = (
            "us_presidential_model" if contest == "president" else f"us_{contest}_model"
        )
        if contest == "president":
            seed_canonical_allocations(db)
        spec = dataclasses.replace(
            world.spec,
            election_type=election_type,
            target_election_year=2028 if contest == "president" else None,
        )
        pollster = db.add_pollster("Latest (US House)", "latest")
        matchup = CONTRIBUTOR_MATCHUP if latest_seat else world.national_matchup
        _add_poll(
            db,
            map_id=world.map_id if latest_seat else world.national_map_id,
            pollster=pollster,
            end=date(2026, 6, 20),
            rows=world.complete,
            seat_id=world.seat.id if latest_seat else None,
            matchup=matchup,
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["model.py", "--as-of-date", "2026-06-30", "--since-date", "2026-06-01"],
        )

        assert main_for_spec(spec, db_factory=lambda: db) == 0
        payload = json.loads(spec.trend_cache_meta_json.read_text())
        snippet = "Latest generic-ballot poll used: Latest (2026-06-20)"
        if matchup is not None:
            snippet = f"Latest poll used: Latest (US House) (2026-06-20) — {matchup}"

        assert snippet in capsys.readouterr().out.splitlines()
        assert payload["latest_poll_snippet"] == snippet
        assert payload["latest_poll"]["pollster"] == "Latest (US House)"
        assert payload["as_of_date"] == "2026-06-20"

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("rejection", ["rowless", "zero_weight", "wrong_matchup"])
    def test_cli_skips_rejected_endpoints_and_future_polls(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        contest: str,
        rejection: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        pollster = (
            world.pollster
            if rejection != "zero_weight"
            else db.add_pollster("Zero", "zero", weight=0)
        )
        _add_poll(
            db,
            map_id=world.national_map_id,
            pollster=pollster,
            end=date(2026, 6, 20),
            rows=[] if rejection == "rowless" else world.complete,
            matchup="Other (R) vs Blue (D)"
            if rejection == "wrong_matchup"
            else world.national_matchup,
        )
        _add_poll(
            db,
            map_id=world.national_map_id,
            pollster=world.pollster,
            end=date(2026, 7, 10),
            rows=world.complete,
            matchup=world.national_matchup,
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["model.py", "--as-of-date", "2026-06-30", "--since-date", "2026-06-01"],
        )
        assert main_for_spec(world.spec, db_factory=lambda: db) == 0
        meta = json.loads(world.spec.trend_cache_meta_json.read_text())
        assert meta["as_of_date"] == "2026-06-10"
        assert meta["since_date"] == "2026-05-12"
        assert "2026-06-10" in meta["latest_poll_snippet"]

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    def test_cap_rechecks_materiality_when_shifting_the_requested_window(
        self,
        db: Database,
        tmp_path: Path,
        contest: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        reference = _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 5, 31),
            rows=world.complete,
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        partial = _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=[(world.rep.id, 40.0, "Red"), (world.dem.id, 45.0, "Blue")],
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        # The requested window excludes the material reference. Moving the cap
        # back to the partial endpoint brings it in and rejects that endpoint.
        assert partial in {
            poll.poll_id for poll in _selected_window(db, world).contributors
        }
        _, latest, selected = _common.candidate_poll_date_bounds(
            db,
            world.scope,
            since_date=date(2026, 6, 1),
            as_of_date=date(2026, 6, 30),
            half_life_days=30,
        )
        assert latest == date(2026, 6, 10)
        assert selected is not None
        assert {poll.poll_id for poll in selected.contributors} == {
            world.national_id,
            reference,
        }
        cfg = dataclasses.replace(
            world.cfg, as_of_date=latest, since_date=date(2026, 5, 12)
        )
        assert run_simulation(db, cfg)[4] == selected.latest_poll

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("duration", [29, 60])
    def test_earliest_rebuild_bound_uses_its_own_window_not_the_final_window(
        self,
        db: Database,
        tmp_path: Path,
        contest: str,
        duration: int,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        partial = _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 5, 1),
            rows=[(world.rep.id, 40.0, "Red"), (world.dem.id, 45.0, "Blue")],
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        reference = _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=world.complete,
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        if duration == 60:
            requested = collect_poll_window(
                db,
                world.scope,
                since_date=date(2026, 5, 1),
                as_of_date=date(2026, 6, 30),
                half_life_days=30,
            )
            assert partial not in {poll.poll_id for poll in requested.contributors}
        first, latest, selected = _common.candidate_poll_date_bounds(
            db,
            world.scope,
            since_date=date(2026, 6, 30) - timedelta(days=duration),
            as_of_date=date(2026, 6, 30),
            half_life_days=30,
            include_earliest=True,
        )
        assert (first, latest) == (date(2026, 5, 1), date(2026, 6, 20))
        assert selected is not None
        assert reference in {poll.poll_id for poll in selected.contributors}
        assert partial not in {poll.poll_id for poll in selected.contributors}

    @pytest.mark.parametrize("n_rejected", [1, 12])
    def test_candidate_selection_reads_history_in_batches(
        self,
        db: Database,
        tmp_path: Path,
        n_rejected: int,
    ) -> None:
        world = _contributor_world(db, tmp_path, "senate")
        for offset in range(n_rejected):
            _add_poll(
                db,
                map_id=world.national_map_id,
                pollster=world.pollster,
                end=date(2026, 6, 11) + timedelta(days=offset),
                rows=[],
            )
        statements: list[str] = []

        def record(
            _connection: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _many: bool,
        ) -> None:
            statements.append(statement)

        event.listen(db.engine, "before_cursor_execute", record)
        try:
            _, latest, _ = _common.candidate_poll_date_bounds(
                db,
                world.scope,
                since_date=date(2026, 6, 1),
                as_of_date=date(2026, 6, 30),
                half_life_days=30,
            )
        finally:
            event.remove(db.engine, "before_cursor_execute", record)
        assert latest == date(2026, 6, 10)
        assert (
            sum(
                "from polls " in " ".join(sql.lower().split()) + " "
                for sql in statements
            )
            == 1
        )
        assert (
            sum(
                "from poll_rows " in " ".join(sql.lower().split()) + " "
                for sql in statements
            )
            == 1
        )

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("restriction", ["ignore_seat", "allowlist"])
    def test_cli_seat_restrictions_match_the_final_projection(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        contest: str,
        restriction: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        _add_poll(
            db,
            map_id=world.map_id,
            pollster=world.pollster,
            end=date(2026, 6, 20),
            rows=world.complete,
            seat_id=world.seat.id,
            matchup=CONTRIBUTOR_MATCHUP,
        )
        spec = world.spec
        extra: list[str] = []
        if restriction == "ignore_seat":
            extra = ["--ignore-seat-polls"]
        else:
            spec = dataclasses.replace(
                spec, seat_name_allowlist=frozenset({world.district.seat_name})
            )
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "model.py",
                "--as-of-date",
                "2026-06-30",
                "--since-date",
                "2026-06-01",
                *extra,
            ],
        )
        assert main_for_spec(spec, db_factory=lambda: db) == 0
        meta = json.loads(spec.trend_cache_meta_json.read_text())
        assert meta["as_of_date"] == "2026-06-10"
        assert meta["since_date"] == "2026-05-12"

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    @pytest.mark.parametrize("duration", [0, 7])
    def test_cli_preserves_duration_when_only_old_usable_history_exists(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        contest: str,
        duration: int,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        requested = date(2026, 9, 30)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "model.py",
                "--as-of-date",
                requested.isoformat(),
                "--since-date",
                (requested - timedelta(days=duration)).isoformat(),
            ],
        )
        assert main_for_spec(world.spec, db_factory=lambda: db) == 0
        meta = json.loads(world.spec.trend_cache_meta_json.read_text())
        assert meta["as_of_date"] == "2026-06-10"
        assert (
            meta["since_date"]
            == (date(2026, 6, 10) - timedelta(days=duration)).isoformat()
        )
        assert "2026-06-10" in meta["latest_poll_snippet"]

    @pytest.mark.parametrize("contest", ["house", "senate", "president"])
    def test_cli_retains_request_without_an_admitted_endpoint(
        self,
        db: Database,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        contest: str,
    ) -> None:
        world = _contributor_world(db, tmp_path, contest)
        with db.session() as session:
            pollster = session.get(Pollster, world.pollster.id)
            assert pollster is not None
            pollster.weight = 0
        monkeypatch.setattr(
            sys,
            "argv",
            ["model.py", "--as-of-date", "2026-06-30", "--since-date", "2026-06-01"],
        )
        assert main_for_spec(world.spec, db_factory=lambda: db) == 0
        meta = json.loads(world.spec.trend_cache_meta_json.read_text())
        assert meta["as_of_date"] == "2026-06-30"
        assert meta["since_date"] == "2026-06-01"
        assert meta["latest_poll_snippet"] == ""


def test_retrospective_publishes_committed_first_date_after_middle_failure(
    db: Database,
    only_the_test_database: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dem, rep = _parties(db)
    election_map, _ = _seat_map_with_baseline(
        db, HOUSE_MAP, "us_house", {"Seat": {dem.id: 60, rep.id: 40}}
    )
    spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
    args = _common.build_arg_parser(spec).parse_args([])
    real_run = _common.run_simulation

    def fail_middle(database: Database, cfg: UsSimulationConfig, **kwargs: Any) -> Any:
        if cfg.as_of_date == date(2026, 6, 2):
            raise RuntimeError("middle calculation failed")
        return real_run(database, cfg, **kwargs)

    monkeypatch.setattr(_common, "run_simulation", fail_middle)
    with pytest.raises(RuntimeError, match="middle calculation failed"):
        _common.run_retrospective_range(
            db,
            spec,
            args,
            start_date=date(2026, 6, 1),
            end_date=date(2026, 6, 3),
            lookback_days=365,
            reset_existing=False,
        )
    assert existing_trend_dates(
        spec, only_the_test_database, map_id=election_map.id
    ) == {date(2026, 6, 1)}
    assert [
        entry["as_of_date"] for entry in json.loads(spec.trend_cache_json.read_text())
    ] == ["2026-06-01"]


def test_poll_metadata_failure_requires_model_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = _us_spec(tmp_path, map_name=HOUSE_MAP)
    spec.trend_cache_meta_json.write_text('{"old":true}')

    def fail(source: Path, target: Path) -> None:
        raise OSError("disk failed")

    monkeypatch.setattr("models.support.io.os.replace", fail)
    with pytest.raises(OutputPublicationError, match="Rerun this model") as error:
        _common.write_trend_cache_meta(spec, date(2026, 6, 1), date(2026, 5, 1), None)
    assert "rebuild_model_trends" not in str(error.value)
    assert spec.trend_cache_meta_json.read_text() == '{"old":true}'
    assert not list(tmp_path.glob(".*.tmp"))
