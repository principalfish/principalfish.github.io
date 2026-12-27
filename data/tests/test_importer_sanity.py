"""Tests for importers/polls/sanity.py."""

from __future__ import annotations

import re
from typing import ClassVar

import pytest

from importers.polls.sanity import (
    check_national_total,
    national_total_problem,
    regional_alignment_problem,
    regional_basis_problem,
)


class TestRegionalAlignmentProblem:
    def test_home_nation_shares_are_fine(self) -> None:
        shares = {
            "Scotland": {"Scottish National Party": 39.0, "Plaid Cymru": 0.0},
            "Wales": {"Plaid Cymru": 27.0, "Scottish National Party": 1.0},
            "London": {"Scottish National Party": 3.0, "Plaid Cymru": 0.0},
        }
        assert regional_alignment_problem(shares) is None

    @pytest.mark.parametrize(
        ("region", "party", "share"),
        [
            ("South East England", "Scottish National Party", 39.0),
            ("London", "Plaid Cymru", 27.0),
            ("Wales", "Scottish National Party", 3.5),
            ("Scotland", "Plaid Cymru", 4.0),
        ],
    )
    def test_misplaced_share_is_reported(
        self, region: str, party: str, share: float
    ) -> None:
        shares: dict[str, dict[str, float]] = {
            "Scotland": {"Scottish National Party": 30.0}
        }
        shares.setdefault(region, {})[party] = share

        assert regional_alignment_problem(shares) == (
            f"{party} {share:g}% in {region}: regional columns look misaligned"
        )

    def test_worst_misplacement_is_named(self) -> None:
        shares = {
            "London": {"Plaid Cymru": 27.0},
            "South East England": {"Scottish National Party": 39.0},
        }
        problem = regional_alignment_problem(shares)
        assert problem is not None
        assert problem.startswith("Scottish National Party 39% in South East England")

    @pytest.mark.parametrize(
        ("party", "home", "share"),
        [("Scottish National Party", "Scotland", 2.0), ("Plaid Cymru", "Wales", 1.0)],
    )
    def test_near_zero_share_at_home_is_reported(
        self, party: str, home: str, share: float
    ) -> None:
        shares = {home: {party: share}, "London": {party: 3.0}}

        assert regional_alignment_problem(shares) == (
            f"{party} only {share:g}% in {home}: regional columns look misaligned"
        )

    def test_home_floor_boundaries_are_accepted(self) -> None:
        shares = {
            "Scotland": {"Scottish National Party": 10.0},
            "Wales": {"Plaid Cymru": 5.0},
        }
        assert regional_alignment_problem(shares) is None

    def test_absent_home_region_or_party_is_not_judged(self) -> None:
        assert regional_alignment_problem({"Scotland": {"Labour": 30.0}}) is None
        assert regional_alignment_problem({"London": {"Labour": 30.0}}) is None


class TestRegionalBasisProblem:
    _NATIONAL: ClassVar[dict[str, float]] = {
        "Conservative": 13.0,
        "Labour": 14.0,
        "Reform UK": 17.0,
    }

    def test_regions_on_the_national_basis_are_fine(self) -> None:
        # Mean gap -1.0: regional don't-know rates vary around the national.
        regional = {
            "London": {"Conservative": 10.0, "Labour": 19.0, "Reform UK": 12.0},
            "Wales": {"Conservative": 12.0, "Labour": 11.0, "Reform UK": 18.0},
        }
        assert regional_basis_problem(regional, self._NATIONAL) is None

    def test_counts_over_an_all_adult_base_are_reported(self) -> None:
        regional = {
            "London": {"Conservative": 2.0, "Labour": 3.0, "Reform UK": 2.0},
            "Wales": {"Conservative": 3.0, "Labour": 8.0, "Reform UK": 7.0},
        }
        assert regional_basis_problem(regional, self._NATIONAL) == (
            "regional shares average -31.5 points against the national total:"
            " regional basis looks wrong"
        )

    @pytest.mark.parametrize(("gap", "expected"), [(5.0, None), (5.5, "+5.5")])
    def test_threshold_boundary(self, gap: float, expected: str | None) -> None:
        regional = {"London": {"Conservative": 13.0 + gap}}
        problem = regional_basis_problem(regional, {"Conservative": 13.0})
        if expected is None:
            assert problem is None
        else:
            assert problem is not None and problem.startswith(
                f"regional shares average {expected}"
            )

    def test_only_shared_parties_are_compared(self) -> None:
        regional = {"London": {"Conservative": 14.0, "Green": 40.0}}
        assert regional_basis_problem(regional, {"Conservative": 13.0}) is None

    def test_nothing_to_compare_is_not_a_problem(self) -> None:
        assert regional_basis_problem({}, self._NATIONAL) is None
        assert regional_basis_problem({"London": {"Green": 9.0}}, {}) is None


class TestNationalTotalProblem:
    @pytest.mark.parametrize("total", [97.0, 100.0, 103.0])
    def test_a_full_row_is_fine(self, total: float) -> None:
        assert national_total_problem({"Labour": 60.0, "Other": total - 60}) is None

    @pytest.mark.parametrize("total", [96.0, 104.0])
    def test_a_total_off_100_names_the_unmapped_labels(self, total: float) -> None:
        problem = national_total_problem({"Labour": total}, ["New Party"])
        assert problem == (
            f"national shares sum to {total:g}, outside 97 to 103"
            " (unmapped labels: 'New Party')"
        )

    def test_no_unmapped_label_is_said_outright(self) -> None:
        assert "none found" in (national_total_problem({"Labour": 50.0}) or "")

    def test_warning_is_logged_only_for_a_problem(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        check_national_total("Pollster", {"Labour": 100.0})
        assert not caplog.records
        # The lowest total still stored, for all that it is short.
        check_national_total("Pollster", {"Labour": 90.0}, ["New Party"])
        assert [record.levelname for record in caplog.records] == ["WARNING"]
        assert "Pollster: national shares sum to 90" in caplog.text

    def test_a_total_below_90_is_refused_naming_what_was_read(self) -> None:
        national = {"Labour": 60.0, "Other": 29.5}
        message = (
            "Rejected Pollster poll: national shares sum to 89.5, below 90"
            " (read: Labour 60, Other 29.5; unmapped labels: 'New Party')"
        )
        with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
            check_national_total("Pollster", national, ["New Party"])

    def test_an_empty_national_row_is_refused(self) -> None:
        with pytest.raises(ValueError, match=r"sum to 0, below 90 \(read: nothing"):
            check_national_total("Pollster", {})

    def test_an_importer_that_collects_no_labels_says_so(self) -> None:
        problem = national_total_problem({"Labour": 50.0}, None)
        assert problem is not None and "(unmapped labels: not collected)" in problem
