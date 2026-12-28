"""Tests for the Ipsos PDF poll importer.

``commit_import_plan`` and ``_find_existing_poll`` are already covered, across
all eleven Westminster importers, by ``test_westminster_importers_commit.py``.
This file covers everything else: the PDF-fetch step, the PDF-text parsing
helpers, ``build_import_plan``'s region handling, ``_cli_preview`` and
``main``.

The older fixtures are synthetic layouts checked against the parser, rather
than independent source evidence. The aligned-table tests add genuine excerpts
from three 2026 PDFs and a four-page rotated source PDF. Their expected shares
come from the published national and ONS region columns. The omitted
start-month cases in ``TestParseFieldwork`` come from real fieldwork lines
(poll 225's PDF reads "Thursday 30th to Wednesday 5th November 2025").
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from pathlib import Path
from urllib.request import Request

import pytest

from core.db import Database
from importers.polls.westminster import ipsos_import
from importers.polls.westminster.ipsos_import import (
    MACRO_REGION_TO_INTERNAL,
    PARTY_LINE_MAP,
    ImportPlan,
    ParsedPoll,
    PlannedPollRow,
    _cli_preview,
    _extract_lines,
    _extract_region_values,
    _has_eight_consecutive_nones,
    _line_percentage,
    _parse_fieldwork,
    _parse_party_percentages,
    _parse_party_region_percentages,
    _parse_percentage_tokens,
    _parse_sample_size,
    build_import_plan,
    extract_pdf_text,
    parse_poll,
)
from tests.uk_fixtures import FakeUrlResponse, WestminsterWorld

# ── Local fixtures and seed helpers ─────────────────────────────────────────
#
# Most build_import_plan/main tests below take the westminster_world fixture.
# Two tests genuinely can't: test_missing_parties_raises (westminster_world
# seeds every required party, so it can never exhibit "parties missing") and
# test_missing_internal_region_raises (westminster_world seeds every internal
# region). Those two seed their own minimal map with _seed_map/_seed_parties.

_TEST_MAP_NAME = "Ipsos Test Map"

# Every internal region name any macro in MACRO_REGION_TO_INTERNAL expands to.
_ALL_INTERNAL_REGIONS: tuple[str, ...] = tuple(
    region for regions in MACRO_REGION_TO_INTERNAL.values() for region in regions
)

_REQUIRED_PARTY_NAMES: tuple[str, ...] = tuple(sorted(set(PARTY_LINE_MAP.values())))

_PARSED_START = date(2026, 1, 27)
_PARSED_END = date(2026, 1, 29)
_PARSED_SAMPLE = 1084


def _seed_parties(db: Database) -> dict[str, int]:
    """Seed the eight canonical parties ``build_import_plan`` requires."""
    return {name: db.add_party(name).id for name in _REQUIRED_PARTY_NAMES}


def _seed_map(
    db: Database, name: str, region_names: Sequence[str]
) -> tuple[int, dict[str, int]]:
    """Seed a map named ``name`` with only ``region_names``, no parties."""
    poll_map = db.add_map(name, parliament="westminster")
    region_ids = {
        region: db.add_region(poll_map.id, region).id for region in region_names
    }
    return poll_map.id, region_ids


def _parsed_poll(
    *,
    party_percentages: Mapping[str, float] | None = None,
    party_region_percentages: Mapping[str, Mapping[str, float]] | None = None,
) -> ParsedPoll:
    """Build a ``ParsedPoll`` with fixed fieldwork/sample-size for plan tests."""
    return ParsedPoll(
        sample_size=_PARSED_SAMPLE,
        fieldwork_start=_PARSED_START,
        fieldwork_end=_PARSED_END,
        party_percentages=dict(party_percentages or {}),
        party_region_percentages={
            party: dict(regions)
            for party, regions in (party_region_percentages or {}).items()
        },
    )


def _parse_poll_stub(_text: str) -> ParsedPoll:
    """A ``parse_poll`` stand-in returning a single-party national-only poll."""
    return _parsed_poll(party_percentages={"Labour": 30.0})


@pytest.fixture(autouse=True)
def _no_real_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make a real network call impossible from this file, even by accident.

    Every fixture URL below is routed through a monkeypatched fetch point, so
    nothing actually reaches ``urlopen`` — but that is incidental, not
    enforced. Tests that need a specific ``urlopen`` behaviour monkeypatch it
    themselves inside the test body, which runs after this fixture and
    overrides it.
    """

    def _blocked(*_a: object, **_k: object) -> object:
        raise AssertionError("test attempted a real network call via urlopen")

    monkeypatch.setattr(ipsos_import, "urlopen", _blocked)


# ── extract_pdf_text ─────────────────────────────────────────────────────────


class _FakePdfPage:
    """A ``pypdf`` page stand-in returning fixed text (or None)."""

    def __init__(self, text: str | None) -> None:
        self._text = text
        self.rotation_transferred = False

    def transfer_rotation_to_content(self) -> None:
        self.rotation_transferred = True

    def extract_text(
        self,
        *,
        extraction_mode: str,
        layout_mode_strip_rotated: bool,
    ) -> str | None:
        """Return the fixed text this page was built with."""
        assert self.rotation_transferred
        assert extraction_mode == "layout"
        assert layout_mode_strip_rotated is False
        return self._text


class _FakePdfReader:
    """A ``pypdf.PdfReader`` stand-in exposing fixed ``pages``."""

    def __init__(self, pages_text: Sequence[str | None]) -> None:
        self.pages = [_FakePdfPage(text) for text in pages_text]


def _fake_pdf_reader_factory(
    pages_text: Sequence[str | None],
) -> Callable[..., _FakePdfReader]:
    """Return a ``PdfReader``-shaped factory ignoring its (BytesIO) argument."""

    def factory(*_a: object, **_k: object) -> _FakePdfReader:
        return _FakePdfReader(pages_text)

    return factory


class TestExtractPdfText:
    """Tests for extract_pdf_text — fetch, validate and extract PDF text."""

    @pytest.fixture(autouse=True)
    def fake_writer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            ipsos_import,
            "PdfWriter",
            lambda *, clone_from: clone_from,
        )

    def test_returns_joined_page_text(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            ipsos_import,
            "urlopen",
            lambda *_a, **_k: FakeUrlResponse(b"%PDF-1.4 bytes"),
        )
        monkeypatch.setattr(
            ipsos_import,
            "PdfReader",
            _fake_pdf_reader_factory(["Page one", "Page two"]),
        )

        result = extract_pdf_text("https://www.ipsos.com/report.pdf")

        assert result == "Page one\nPage two"

    def test_page_with_no_extracted_text_becomes_empty_string(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            ipsos_import,
            "urlopen",
            lambda *_a, **_k: FakeUrlResponse(b"%PDF-1.4 bytes"),
        )
        monkeypatch.setattr(
            ipsos_import, "PdfReader", _fake_pdf_reader_factory([None, "Page two"])
        )

        result = extract_pdf_text("https://www.ipsos.com/report.pdf")

        assert result == "\nPage two"

    def test_non_pdf_payload_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            ipsos_import,
            "urlopen",
            lambda *_a, **_k: FakeUrlResponse(b"<html>not a pdf</html>"),
        )

        with pytest.raises(ValueError, match="Could not fetch PDF payload from URL"):
            extract_pdf_text("https://www.ipsos.com/report.pdf")

    def test_sends_browser_user_agent_url_and_timeout(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, object] = {}

        def _fake_urlopen(request: Request, *, timeout: int) -> FakeUrlResponse:
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["timeout"] = timeout
            return FakeUrlResponse(b"%PDF-1.4 bytes")

        monkeypatch.setattr(ipsos_import, "urlopen", _fake_urlopen)
        monkeypatch.setattr(
            ipsos_import, "PdfReader", _fake_pdf_reader_factory(["text"])
        )

        extract_pdf_text("https://www.ipsos.com/report.pdf")

        assert captured["url"] == "https://www.ipsos.com/report.pdf"
        assert captured["timeout"] == 60
        headers = captured["headers"]
        assert isinstance(headers, dict)
        assert headers.get("User-agent", "").startswith("Mozilla/5.0")


# ── _extract_lines ───────────────────────────────────────────────────────────


class TestExtractLines:
    """Tests for _extract_lines — split, strip and drop blank lines."""

    def test_strips_and_drops_blank_lines(self) -> None:
        text = "  Line one  \n\n\t\nLine two\n   \nLine three"
        assert _extract_lines(text) == ["Line one", "Line two", "Line three"]

    def test_empty_text_returns_empty_list(self) -> None:
        assert _extract_lines("") == []


# ── _parse_fieldwork ─────────────────────────────────────────────────────────


class TestParseFieldwork:
    """Tests for _parse_fieldwork — the Ipsos fieldwork-dates line."""

    def test_no_fieldwork_line_raises(self) -> None:
        with pytest.raises(ValueError, match="Fieldwork line not found"):
            _parse_fieldwork(["Unweighted total: 1084", "Other content"])

    def test_finds_the_fieldwork_line_among_others(self) -> None:
        lines = [
            "Ipsos Political Monitor",
            "Fieldwork dates: Monday 27th January to Wednesday 29th January 2026",
            "Unweighted total: 1084",
        ]
        assert _parse_fieldwork(lines) == (date(2026, 1, 27), date(2026, 1, 29))

    def test_case_insensitive_search_for_the_fieldwork_label(self) -> None:
        lines = ["fieldwork dates - monday 3rd march to wednesday 5th march 2026"]
        assert _parse_fieldwork(lines) == (date(2026, 3, 3), date(2026, 3, 5))

    def test_same_month_with_month_named_once_before_to(self) -> None:
        # No start month, and the start day is not after the end day, so the
        # start month is the end month.
        lines = ["Fieldwork dates: Monday 27th to Wednesday 29th January 2026"]
        assert _parse_fieldwork(lines) == (date(2026, 1, 27), date(2026, 1, 29))

    def test_same_month_with_month_repeated_before_to(self) -> None:
        lines = ["Fieldwork dates: Monday 27th January to Wednesday 29th January 2026"]
        assert _parse_fieldwork(lines) == (date(2026, 1, 27), date(2026, 1, 29))

    def test_cross_month_no_year_wrap(self) -> None:
        lines = ["Fieldwork dates - Monday 30th January to Wednesday 2nd February 2026"]
        assert _parse_fieldwork(lines) == (date(2026, 1, 30), date(2026, 2, 2))

    def test_cross_month_rolls_back_start_year(self) -> None:
        lines = ["Fieldwork dates: Monday 30th December to Wednesday 2nd January 2026"]
        assert _parse_fieldwork(lines) == (date(2025, 12, 30), date(2026, 1, 2))

    def test_parenthetical_week_annotation_before_year_is_tolerated(self) -> None:
        lines = [
            (
                "Fieldwork dates: Monday 27th January to Wednesday 29th "
                "January (week 4) 2026"
            )
        ]
        assert _parse_fieldwork(lines) == (date(2026, 1, 27), date(2026, 1, 29))

    def test_reversed_explicit_dates_raise(self) -> None:
        # Both months named, so nothing is inferred: a plain typo.
        lines = ["Fieldwork dates: Thursday 5th February to Tuesday 3rd February 2026"]

        with pytest.raises(ValueError, match="Reversed fieldwork dates in line"):
            _parse_fieldwork(lines)

    def test_unparseable_fieldwork_line_raises(self) -> None:
        lines = ["Fieldwork dates: sometime in January 2026"]
        with pytest.raises(ValueError, match="Could not parse fieldwork line"):
            _parse_fieldwork(lines)

    def test_unknown_month_name_raises(self) -> None:
        lines = ["Fieldwork dates: Monday 27th Fooruary to Wednesday 29th January 2026"]
        with pytest.raises(
            ValueError, match="Could not parse month names in fieldwork line"
        ):
            _parse_fieldwork(lines)

    def test_omitted_start_month_with_later_start_day_is_the_previous_month(
        self,
    ) -> None:
        """Poll 225's real fieldwork line: the start month is left implicit.

        Ipsos omits the start month when it is the month before the end
        month. Reading it as the end month stored poll 225 as
        2025-11-30..2025-11-05, an inverted window.
        """
        lines = ["Fieldwork dates - Thursday 30th to Wednesday 5th November 2025."]

        assert _parse_fieldwork(lines) == (date(2025, 10, 30), date(2025, 11, 5))

    def test_omitted_start_month_before_january_is_december_of_the_previous_year(
        self,
    ) -> None:
        lines = ["Fieldwork dates: Tuesday 30th to Monday 5th January 2026"]

        assert _parse_fieldwork(lines) == (date(2025, 12, 30), date(2026, 1, 5))

    def test_omitted_start_month_day_31_in_a_30_day_end_month(self) -> None:
        # The 31st is in October, so it no longer trips November's 30 days.
        lines = ["Fieldwork dates: Friday 31st to Tuesday 4th November 2025"]

        assert _parse_fieldwork(lines) == (date(2025, 10, 31), date(2025, 11, 4))

    def test_omitted_start_month_with_equal_days_stays_in_the_end_month(self) -> None:
        lines = ["Fieldwork dates: Wednesday 5th to Wednesday 5th November 2025"]

        assert _parse_fieldwork(lines) == (date(2025, 11, 5), date(2025, 11, 5))

    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            # 22 October to 5 November is exactly 14 days: accepted.
            (
                "Fieldwork dates: Wednesday 22nd to Wednesday 5th November 2025",
                (date(2025, 10, 22), date(2025, 11, 5)),
            ),
            # Same-month ranges are uncapped: nothing was guessed.
            (
                "Fieldwork dates: Saturday 1st to Thursday 20th November 2025",
                (date(2025, 11, 1), date(2025, 11, 20)),
            ),
        ],
    )
    def test_window_cap_boundary_accepted(
        self, line: str, expected: tuple[date, date]
    ) -> None:
        assert _parse_fieldwork([line]) == expected

    def test_fifteen_day_window_from_an_inferred_start_month_raises(self) -> None:
        # 21 October to 5 November is 15 days.
        lines = ["Fieldwork dates: Tuesday 21st to Wednesday 5th November 2025"]

        with pytest.raises(ValueError, match="Ambiguous fieldwork dates in line"):
            _parse_fieldwork(lines)

    def test_long_window_from_an_inferred_start_month_raises(self) -> None:
        # 5th October to 3rd November is 29 days: more likely a typo.
        lines = ["Fieldwork dates: Sunday 5th to Monday 3rd November 2025"]

        with pytest.raises(ValueError, match="Ambiguous fieldwork dates in line"):
            _parse_fieldwork(lines)

    def test_day_not_in_the_inferred_start_month_raises_a_parse_error(self) -> None:
        # November has no 31st.
        lines = ["Fieldwork dates: Monday 31st to Tuesday 2nd December 2025"]

        with pytest.raises(ValueError, match="Invalid fieldwork date in line"):
            _parse_fieldwork(lines)


# ── _parse_sample_size ───────────────────────────────────────────────────────


class TestParseSampleSize:
    """Tests for _parse_sample_size — digit extraction from the sample line."""

    def test_extracts_digits_from_unweighted_total_line(self) -> None:
        assert _parse_sample_size(["Unweighted total: 1084 adults"]) == 1084

    def test_extracts_digits_from_unweighted_sample_line(self) -> None:
        assert _parse_sample_size(["Unweighted sample: 2000"]) == 2000

    def test_case_insensitive_label(self) -> None:
        assert _parse_sample_size(["UNWEIGHTED TOTAL: 1500"]) == 1500

    def test_takes_first_of_several_numbers_and_ignores_short_ones(self) -> None:
        # "12" is only 2 digits, below the {3,6} minimum, so it is skipped.
        # Two other numbers follow, distinct from each other, so a mutation
        # that took the *last* match instead of the first cannot pass by
        # coincidence.
        line = "Unweighted total: 12 respondents of 1084 (weighted 1200)"
        assert _parse_sample_size([line]) == 1084

    def test_missing_label_raises(self) -> None:
        with pytest.raises(
            ValueError, match="Could not find unweighted sample line in PDF"
        ):
            _parse_sample_size(
                ["Fieldwork dates: Monday 1st to Wednesday 3rd January 2026"]
            )

    def test_no_digits_raises(self) -> None:
        with pytest.raises(ValueError, match="Could not parse sample size from line"):
            _parse_sample_size(["Unweighted total: unknown"])


_LIKELY_HEADER = "Combined voting intention - likely to vote"


# ── _line_percentage ─────────────────────────────────────────────────────────


class TestLinePercentage:
    """Tests for _line_percentage — first percentage value on a line."""

    def test_extracts_percentage_immediately_before_sign(self) -> None:
        assert _line_percentage("Conservative 20%") == 20.0

    def test_tolerates_whitespace_before_percent_sign(self) -> None:
        assert _line_percentage("Conservative 20 %") == 20.0

    def test_no_percentage_returns_none(self) -> None:
        assert _line_percentage("no percentage here") is None

    def test_first_of_several_percentages_is_used(self) -> None:
        assert _line_percentage("Conservative 20% (down 2% on last week)") == 20.0


# ── _parse_party_percentages ─────────────────────────────────────────────────


class TestParsePartyPercentages:
    """Tests for _parse_party_percentages — the national voting-intention block."""

    def test_all_eight_parties_parsed_when_pct_on_the_party_line(self) -> None:
        lines = [
            _LIKELY_HEADER,
            "Conservative 20%",
            "Labour 30%",
            "Reform UK 18%",
            "Liberal Democrats 10%",
            "Green Party 6%",
            "Scottish National Party 4%",
            "Plaid Cymru 1%",
            "Other 11%",
        ]
        assert _parse_party_percentages(lines) == {
            "Conservative": 20.0,
            "Labour": 30.0,
            "Reform UK": 18.0,
            "Liberal Democrats": 10.0,
            "Green": 6.0,
            "Scottish National Party": 4.0,
            "Plaid Cymru": 1.0,
            "Other": 11.0,
        }

    def test_pct_read_from_the_following_line_when_absent_from_the_party_line(
        self,
    ) -> None:
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            "20%",
            "Labour",
            "30%",
            "Reform UK",
            "18%",
            "Liberal Democrats",
            "10%",
            "Green Party",
            "6%",
            "Scottish National Party",
            "4%",
            "Plaid Cymru",
            "1%",
            "Other",
            "11%",
        ]
        assert _parse_party_percentages(lines) == {
            "Conservative": 20.0,
            "Labour": 30.0,
            "Reform UK": 18.0,
            "Liberal Democrats": 10.0,
            "Green": 6.0,
            "Scottish National Party": 4.0,
            "Plaid Cymru": 1.0,
            "Other": 11.0,
        }

    def test_missing_section_header_raises(self) -> None:
        with pytest.raises(ValueError, match="Could not find Ipsos combined voting"):
            _parse_party_percentages(["Conservative 20%"])

    def test_missing_party_percentage_raises_with_sorted_missing_list(self) -> None:
        lines = [_LIKELY_HEADER, "Conservative 20%"]
        expected = (
            "Missing party percentages in Ipsos PDF: "
            "['Green', 'Labour', 'Liberal Democrats', 'Other', 'Plaid Cymru', "
            "'Reform UK', 'Scottish National Party']"
        )
        with pytest.raises(ValueError, match=re.escape(expected)):
            _parse_party_percentages(lines)

    def test_stops_scanning_once_all_eight_parties_are_found(self) -> None:
        # A ninth, later "Conservative" line must never be reached, so it
        # cannot overwrite the party's first recorded value.
        lines = [
            _LIKELY_HEADER,
            "Conservative 20%",
            "Labour 30%",
            "Reform UK 18%",
            "Liberal Democrats 10%",
            "Green Party 6%",
            "Scottish National Party 4%",
            "Plaid Cymru 1%",
            "Other 11%",
            "Conservative 99%",
        ]
        assert _parse_party_percentages(lines)["Conservative"] == 20.0

    def test_party_line_at_end_of_document_with_no_following_line_is_dropped(
        self,
    ) -> None:
        lines = [
            _LIKELY_HEADER,
            "Conservative 20%",
            "Labour 30%",
            "Reform UK 18%",
            "Liberal Democrats 10%",
            "Green Party 6%",
            "Scottish National Party 4%",
            "Plaid Cymru 1%",
            "Other",  # no percentage on this line and no line after it
        ]
        with pytest.raises(ValueError, match=r"\['Other'\]"):
            _parse_party_percentages(lines)


# ── _parse_percentage_tokens ─────────────────────────────────────────────────


class TestParsePercentageTokens:
    """Tests for _parse_percentage_tokens — tokenise a compacted cross-tab row."""

    def test_percentages_and_a_bare_dash(self) -> None:
        assert _parse_percentage_tokens("20% 15% -") == [20.0, 15.0, None]

    def test_dash_with_trailing_s_is_also_missing(self) -> None:
        assert _parse_percentage_tokens("-s -s") == [None, None]

    def test_three_digit_percentage_supported(self) -> None:
        assert _parse_percentage_tokens("100%") == [100.0]

    def test_unrecognised_characters_are_skipped_not_appended(self) -> None:
        assert _parse_percentage_tokens("20%,15%") == [20.0, 15.0]

    def test_whitespace_between_tokens_is_irrelevant(self) -> None:
        assert _parse_percentage_tokens("  20%   15%  ") == [20.0, 15.0]

    def test_empty_line_returns_empty_list(self) -> None:
        assert _parse_percentage_tokens("") == []


# ── _has_eight_consecutive_nones ─────────────────────────────────────────────


class TestHasEightConsecutiveNones:
    """Tests for _has_eight_consecutive_nones — the extended-layout signature."""

    def test_exactly_eight_consecutive_nones_is_true(self) -> None:
        tokens: list[float | None] = [1.0] + [None] * 8 + [2.0]
        assert _has_eight_consecutive_nones(tokens) is True

    def test_seven_consecutive_nones_is_false(self) -> None:
        tokens: list[float | None] = [1.0] + [None] * 7 + [2.0]
        assert _has_eight_consecutive_nones(tokens) is False

    def test_eight_nones_split_by_a_value_is_false(self) -> None:
        tokens: list[float | None] = [None] * 4 + [1.0] + [None] * 4
        assert _has_eight_consecutive_nones(tokens) is False

    def test_more_than_eight_consecutive_nones_is_true(self) -> None:
        tokens: list[float | None] = [None] * 10
        assert _has_eight_consecutive_nones(tokens) is True

    def test_empty_list_is_false(self) -> None:
        assert _has_eight_consecutive_nones([]) is False


# ── _extract_region_values ───────────────────────────────────────────────────


class TestExtractRegionValues:
    """Tests for _extract_region_values — standard vs extended column layouts."""

    def test_standard_layout_returns_the_six_region_values(self) -> None:
        tokens: list[float | None] = [
            22.0,
            24.0,
            20.0,
            18.0,
            15.0,
            10.0,
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
        ]
        assert _extract_region_values(tokens) == [22.0, 24.0, 20.0, 18.0, 15.0, 10.0]

    def test_standard_layout_with_a_suppressed_cell_returns_none(self) -> None:
        # Only one None, not eight consecutive, so the extended path never
        # triggers; the standard slice then fails its "no None" check.
        tokens: list[float | None] = [22.0, None, 20.0, 18.0, 15.0, 10.0] + [1.0] * 8
        assert _extract_region_values(tokens) is None

    def test_too_short_for_the_standard_slice_returns_none(self) -> None:
        tokens: list[float | None] = [1.0, 2.0, 3.0]
        assert _extract_region_values(tokens) is None

    def test_extended_layout_skips_the_greater_england_column(self) -> None:
        tokens: list[float | None] = (
            [20.0] + [None] * 8 + [25.0, 30.0, None, 15.0, 10.0, 5.0, 2.0, 99.0, 98.0]
        )
        assert _extract_region_values(tokens) == [25.0, 30.0, 15.0, 10.0, 5.0, 2.0]

    def test_extended_layout_suppressed_region_cell_becomes_zero(self) -> None:
        tokens: list[float | None] = (
            [20.0] + [None] * 8 + [25.0, None, None, 15.0, 10.0, 5.0, 2.0, 99.0, 98.0]
        )
        assert _extract_region_values(tokens) == [25.0, 0.0, 15.0, 10.0, 5.0, 2.0]


# ── _parse_party_region_percentages ──────────────────────────────────────────


def _region_line(six: Sequence[float]) -> str:
    """Build a 16-token percentage row whose middle 6 tokens are ``six``.

    Two distinct leading tokens (40, 41) precede ``six``, and 8 trailing
    tokens follow, so ``tokens[-14:-8]`` (the standard layout's negative-index
    region slice) lands on ``six`` while ``tokens[:6]`` would not -- proving
    the code really reads the slice from the end of the row, not the start.
    """
    values = [40.0, 41.0] + list(six) + [99.0] * 8
    return " ".join(f"{int(value)}%" for value in values)


class TestParsePartyRegionPercentages:
    """Tests for _parse_party_region_percentages — the regional cross-tab block."""

    def test_missing_section_header_returns_empty_dict(self) -> None:
        assert _parse_party_region_percentages(["no header here"]) == {}

    def test_fewer_than_five_matches_returns_empty_dict(self) -> None:
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
        ]
        assert _parse_party_region_percentages(lines) == {}

    def test_five_matches_maps_regions_in_order_and_defaults_the_rest(self) -> None:
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Liberal Democrats",
            _region_line([10, 9, 8, 7, 6, 5]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
        ]

        result = _parse_party_region_percentages(lines)

        assert set(result.keys()) == {
            "Conservative",
            "Labour",
            "Reform UK",
            "Liberal Democrats",
            "Green",
            "Scottish National Party",
            "Plaid Cymru",
            "Other",
        }
        assert result["Conservative"] == {
            "Wales": 22.0,
            "Scotland": 24.0,
            "London": 20.0,
            "South excl London": 18.0,
            "Midlands incl East of England": 15.0,
            "North excl Scotland": 10.0,
        }
        # The three optional parties, absent from the source lines, default
        # to 0% in every region rather than being omitted.
        for optional_party in ("Scottish National Party", "Plaid Cymru", "Other"):
            assert result[optional_party] == {
                "Wales": 0.0,
                "Scotland": 0.0,
                "London": 0.0,
                "South excl London": 0.0,
                "Midlands incl East of England": 0.0,
                "North excl Scotland": 0.0,
            }

    def test_an_optional_party_that_was_actually_parsed_is_not_overwritten(
        self,
    ) -> None:
        """The 0.0-default loop uses ``setdefault``, not a plain assignment.

        If it used ``parsed[optional_party] = {...zeros...}`` instead, a real
        SNP/Plaid/Other row that WAS parsed above would be silently zeroed
        out here -- which would zero SNP's Scotland share on every real Ipsos
        import, since live polls carry all 8 parties regionally.
        """
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Liberal Democrats",
            _region_line([10, 9, 8, 7, 6, 5]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
            "Scottish National Party",
            _region_line([0, 30, 0, 0, 0, 0]),
        ]

        result = _parse_party_region_percentages(lines)

        assert result["Scottish National Party"] == {
            "Wales": 0.0,
            "Scotland": 30.0,
            "London": 0.0,
            "South excl London": 0.0,
            "Midlands incl East of England": 0.0,
            "North excl Scotland": 0.0,
        }
        # Plaid Cymru and Other were still absent, so they still default.
        assert result["Plaid Cymru"]["Wales"] == 0.0
        assert result["Other"]["London"] == 0.0

    def test_only_the_first_match_per_party_is_kept(self) -> None:
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Liberal Democrats",
            _region_line([10, 9, 8, 7, 6, 5]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
            "Conservative",  # a second cross-tab; must not overwrite the first
            _region_line([99, 99, 99, 99, 99, 99]),
        ]

        result = _parse_party_region_percentages(lines)

        assert result["Conservative"]["Wales"] == 22.0

    def test_row_without_a_percent_sign_is_skipped_not_treated_as_all_zero(
        self,
    ) -> None:
        # A row of bare dashes tokenises as 14 Nones, which would itself
        # satisfy the extended-layout signature (>=8 consecutive Nones) and
        # produce a spurious all-zero match if the "%" not in next_line guard
        # were removed. Placed *before* the real cross-tab and combined with
        # the once-only guard, a removed check would make this bad row "win"
        # and the real values below would then be skipped as a duplicate.
        dashes_no_percent = " ".join(["-"] * 14)
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            dashes_no_percent,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Liberal Democrats",
            _region_line([10, 9, 8, 7, 6, 5]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
        ]

        result = _parse_party_region_percentages(lines)

        assert result["Conservative"] == {
            "Wales": 22.0,
            "Scotland": 24.0,
            "London": 20.0,
            "South excl London": 18.0,
            "Midlands incl East of England": 15.0,
            "North excl Scotland": 10.0,
        }

    def test_row_with_too_few_tokens_is_skipped(self) -> None:
        # 8 dashes then one "5%" tokenises to 9 tokens: 8 consecutive Nones
        # followed by a value. That is short of the 14-token minimum, but if
        # the "len(tokens) < 14" guard were removed it would still slip past
        # _extract_region_values: 8 consecutive Nones satisfies the
        # extended-layout signature, and with only 9 tokens every one of its
        # six selected positions falls inside the None run, producing a
        # "successful" (if spurious) all-zero extraction. Placing this row
        # *before* the real Conservative row makes that distinction
        # observable: with the guard, this row is skipped and the real row
        # below is parsed; without it, this row would be recorded first and
        # the real row would then be dropped by the once-only duplicate
        # guard, leaving Conservative wrongly all-zero.
        short_row = " ".join(["-"] * 8) + " 5%"
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            short_row,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Liberal Democrats",
            _region_line([10, 9, 8, 7, 6, 5]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
        ]

        result = _parse_party_region_percentages(lines)

        assert result["Conservative"] == {
            "Wales": 22.0,
            "Scotland": 24.0,
            "London": 20.0,
            "South excl London": 18.0,
            "Midlands incl East of England": 15.0,
            "North excl Scotland": 10.0,
        }

    def test_unextractable_region_values_drop_the_party_below_the_threshold(
        self,
    ) -> None:
        # A single stray dash inside the standard 6-value slice (not 8
        # consecutive) makes _extract_region_values return None, so this
        # otherwise well-formed 14-token row is discarded via the
        # "region_values is None" guard. That leaves only 4 non-optional
        # parties parsed (below the 5-match threshold), so the whole section
        # is treated as absent -- distinguishing this from the "too few
        # tokens" skip above, which still reaches the 5-match threshold.
        bad_row = "22% -  20% 18% 15% 10% 30% 25% 28% 32% 22% 18% 40% 41%"
        lines = [
            _LIKELY_HEADER,
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
            "Liberal Democrats",
            bad_row,
        ]

        assert _parse_party_region_percentages(lines) == {}

    def test_unmatched_marker_line_is_skipped(self) -> None:
        lines = [
            _LIKELY_HEADER,
            "Your Party",  # matches no PARTY_LINE_MAP marker
            _region_line([1, 1, 1, 1, 1, 1]),
            "Conservative",
            _region_line([22, 24, 20, 18, 15, 10]),
            "Labour",
            _region_line([30, 25, 28, 32, 22, 18]),
            "Reform UK",
            _region_line([14, 12, 9, 8, 7, 6]),
            "Liberal Democrats",
            _region_line([10, 9, 8, 7, 6, 5]),
            "Green Party",
            _region_line([4, 3, 3, 3, 2, 2]),
        ]

        result = _parse_party_region_percentages(lines)

        # Exact key set (not just "Your Party" absent): if the "canonical_party
        # is None: continue" guard were dropped, the unmatched line would be
        # recorded under the key None instead of being skipped entirely.
        assert set(result.keys()) == {
            "Conservative",
            "Labour",
            "Reform UK",
            "Liberal Democrats",
            "Green",
            "Scottish National Party",
            "Plaid Cymru",
            "Other",
        }
        assert result["Conservative"]["Wales"] == 22.0


# ── parse_poll ───────────────────────────────────────────────────────────────

# The first table is every adult's answers, which nothing should read.
_FULL_PDF_TEXT = f"""\
Ipsos Political Monitor
Fieldwork dates: Monday 27th January to Wednesday 29th January 2026
Unweighted total: 1084 adults
Combined voting intention - all
Conservative 25%
Labour 25%
{_LIKELY_HEADER}
Conservative 20%
Labour 30%
Reform UK 18%
Liberal Democrats 10%
Green Party 6%
Scottish National Party 4%
Plaid Cymru 1%
Other 11%
{_LIKELY_HEADER}
Conservative
{_region_line([22, 24, 20, 18, 15, 10])}
Labour
{_region_line([30, 25, 28, 32, 22, 18])}
Reform UK
{_region_line([14, 12, 9, 8, 7, 6])}
Liberal Democrats
{_region_line([10, 9, 8, 7, 6, 5])}
Green Party
{_region_line([4, 3, 3, 3, 2, 2])}
Scottish National Party
{_region_line([0, 30, 0, 0, 0, 0])}
Plaid Cymru
{_region_line([19, 0, 0, 0, 0, 0])}
"""

_NATIONAL_ONLY_PDF_TEXT = f"""\
Ipsos Political Monitor
Fieldwork dates: Monday 27th January to Wednesday 29th January 2026
Unweighted total: 1084 adults
{_LIKELY_HEADER}
Conservative 20%
Labour 30%
Reform UK 18%
Liberal Democrats 10%
Green Party 6%
Scottish National Party 4%
Plaid Cymru 1%
Other 11%
"""


class TestParsePoll:
    """Tests for parse_poll — the full PDF-text-to-ParsedPoll pipeline."""

    def test_sample_size_and_fieldwork(self) -> None:
        parsed = parse_poll(_FULL_PDF_TEXT)

        assert parsed.sample_size == 1084
        assert parsed.fieldwork_start == date(2026, 1, 27)
        assert parsed.fieldwork_end == date(2026, 1, 29)

    def test_a_national_total_below_90_is_refused(self) -> None:
        text = _NATIONAL_ONLY_PDF_TEXT.replace("Labour 30%", "Labour 19%")

        with pytest.raises(ValueError, match="Rejected Ipsos poll: .* sum to 89"):
            parse_poll(text)

    def test_national_percentages(self) -> None:
        parsed = parse_poll(_FULL_PDF_TEXT)

        assert parsed.party_percentages == {
            "Conservative": 20.0,
            "Labour": 30.0,
            "Reform UK": 18.0,
            "Liberal Democrats": 10.0,
            "Green": 6.0,
            "Scottish National Party": 4.0,
            "Plaid Cymru": 1.0,
            "Other": 11.0,
        }

    def test_regional_percentages(self) -> None:
        parsed = parse_poll(_FULL_PDF_TEXT)

        assert parsed.party_region_percentages["Conservative"] == {
            "Wales": 22.0,
            "Scotland": 24.0,
            "London": 20.0,
            "South excl London": 18.0,
            "Midlands incl East of England": 15.0,
            "North excl Scotland": 10.0,
        }
        # SNP was actually parsed (Scotland 30%): it must survive the
        # optional-party defaulting step, not be zeroed by it.
        assert parsed.party_region_percentages["Scottish National Party"] == {
            "Wales": 0.0,
            "Scotland": 30.0,
            "London": 0.0,
            "South excl London": 0.0,
            "Midlands incl East of England": 0.0,
            "North excl Scotland": 0.0,
        }
        # Other has no regional row in the text, so it defaults.
        assert set(parsed.party_region_percentages["Other"].values()) == {0.0}
        assert parsed.party_region_percentages["Plaid Cymru"] == {
            "Wales": 19.0,
            "Scotland": 0.0,
            "London": 0.0,
            "South excl London": 0.0,
            "Midlands incl East of England": 0.0,
            "North excl Scotland": 0.0,
        }

    def test_misaligned_regional_columns_are_rejected(self) -> None:
        # The unaligned parser counts columns from the end of the row, which
        # lands on work sector and tenure in some editions.
        text = _FULL_PDF_TEXT.replace(
            _region_line([0, 30, 0, 0, 0, 0]), _region_line([4, 3, 4, 3, 4, 3])
        )
        with pytest.raises(ValueError, match="Rejected Ipsos regional table"):
            parse_poll(text)

    def test_no_regional_section_leaves_party_region_percentages_empty(self) -> None:
        parsed = parse_poll(_NATIONAL_ONLY_PDF_TEXT)

        assert parsed.party_region_percentages == {}
        assert parsed.party_percentages["Labour"] == 30.0


# ── build_import_plan ────────────────────────────────────────────────────────


class TestBuildImportPlan:
    """Tests for build_import_plan's own logic (commit is tested elsewhere)."""

    def test_map_missing_raises(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)

        with pytest.raises(ValueError, match="Map not found"):
            build_import_plan(
                db, map_name="No Such Map", pdf_url="https://x.test/a.pdf"
            )

    def test_missing_parties_raises(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Can't use westminster_world: it seeds every required party, so this
        # case is unreachable through it. Seeding all-but-one (rather than
        # none) proves the missing-parties list names the actual gap, not
        # just that the party table happens to be empty.
        _seed_map(db, _TEST_MAP_NAME, _ALL_INTERNAL_REGIONS)
        for name in _REQUIRED_PARTY_NAMES:
            if name != "Plaid Cymru":
                db.add_party(name)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)

        with pytest.raises(
            ValueError,
            match=r"Missing parties in database \(run party importer first\): "
            r"\['Plaid Cymru'\]",
        ):
            build_import_plan(
                db, map_name=_TEST_MAP_NAME, pdf_url="https://x.test/a.pdf"
            )

    def test_missing_internal_region_raises(
        self, db: Database, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Can't use westminster_world: it seeds every internal region, so a
        # missing one is unreachable through it. Wales maps to itself
        # (one internal region), which keeps the failure attributable to a
        # single, unambiguous region name.
        regions_without_wales = tuple(
            region for region in _ALL_INTERNAL_REGIONS if region != "Wales"
        )
        _seed_map(db, _TEST_MAP_NAME, regions_without_wales)
        _seed_parties(db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(
            ipsos_import,
            "parse_poll",
            lambda _text: _parsed_poll(
                party_region_percentages={"Labour": {"Wales": 30.0}}
            ),
        )

        with pytest.raises(ValueError, match="Missing region in database: 'Wales'"):
            build_import_plan(
                db, map_name=_TEST_MAP_NAME, pdf_url="https://x.test/a.pdf"
            )

    def test_national_only_rows_when_regional_dict_is_empty(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        world = westminster_world
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(
            ipsos_import,
            "parse_poll",
            lambda _text: _parsed_poll(
                party_percentages={"Labour": 30.0, "Conservative": 20.0}
            ),
        )

        plan = build_import_plan(
            db, map_name=world.map_name, pdf_url="https://x.test/a.pdf"
        )

        assert len(plan.rows) == 2
        assert all(row.region_id is None for row in plan.rows)
        assert all(row.region_name == "National" for row in plan.rows)
        assert {row.party_name: row.percentage for row in plan.rows} == {
            "Labour": 30.0,
            "Conservative": 20.0,
        }

    def test_regional_row_added_for_a_one_to_one_macro(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        world = westminster_world
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(
            ipsos_import,
            "parse_poll",
            lambda _text: _parsed_poll(
                party_region_percentages={"Labour": {"Wales": 30.0}}
            ),
        )

        plan = build_import_plan(
            db, map_name=world.map_name, pdf_url="https://x.test/a.pdf"
        )

        assert len(plan.rows) == 1
        row = plan.rows[0]
        assert row.party_name == "Labour"
        assert row.region_name == "Wales"
        assert row.region_id == world.region_ids["Wales"]
        assert row.percentage == 30.0

    def test_regional_macro_expands_to_every_internal_region(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        world = westminster_world
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(
            ipsos_import,
            "parse_poll",
            lambda _text: _parsed_poll(
                party_region_percentages={"Green": {"South excl London": 12.0}}
            ),
        )

        plan = build_import_plan(
            db, map_name=world.map_name, pdf_url="https://x.test/a.pdf"
        )

        assert len(plan.rows) == 2
        assert {row.region_name for row in plan.rows} == {
            "South East England",
            "South West England",
        }
        assert all(row.percentage == 12.0 for row in plan.rows)
        assert all(row.party_name == "Green" for row in plan.rows)

    def test_national_and_regional_rows_coexist(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        world = westminster_world
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(
            ipsos_import,
            "parse_poll",
            lambda _text: _parsed_poll(
                party_percentages={"Labour": 30.0},
                party_region_percentages={"Labour": {"Wales": 40.0}},
            ),
        )

        plan = build_import_plan(
            db, map_name=world.map_name, pdf_url="https://x.test/a.pdf"
        )

        assert len(plan.rows) == 2
        national_row = next(row for row in plan.rows if row.region_id is None)
        regional_row = next(row for row in plan.rows if row.region_id is not None)
        assert national_row.region_name == "National"
        assert national_row.percentage == 30.0
        assert regional_row.region_name == "Wales"
        assert regional_row.region_id == world.region_ids["Wales"]
        assert regional_row.percentage == 40.0

    def test_source_url_and_regions_mapping_on_a_fresh_plan(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        world = westminster_world
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)

        plan = build_import_plan(
            db, map_name=world.map_name, pdf_url="https://x.test/specific.pdf"
        )

        assert plan.source_url == "https://x.test/specific.pdf"
        assert plan.regions_mapping == ""
        assert plan.pollster_name == "Ipsos"
        assert plan.pollster_exists is False
        assert plan.pollster_id is None
        assert plan.poll_exists is False
        assert plan.poll_id is None

    def test_existing_pollster_without_a_matching_poll_is_flagged(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Named unlike the "Ipsos" fallback default, so a mutation that
        # always returns the default name cannot pass this by coincidence.
        world = westminster_world
        pollster = db.add_pollster("Ipsos MORI", "ipsos_test", weight=1.0)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)

        plan = build_import_plan(
            db,
            map_name=world.map_name,
            pdf_url="https://x.test/a.pdf",
            pollster_identifier="ipsos_test",
        )

        assert plan.pollster_exists is True
        assert plan.pollster_id == pollster.id
        assert plan.pollster_name == "Ipsos MORI"
        assert plan.poll_exists is False
        assert plan.poll_id is None

    def test_existing_poll_matching_parsed_metadata_is_flagged(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        world = westminster_world
        pollster = db.add_pollster("Ipsos MORI", "ipsos_test", weight=1.0)
        existing = db.add_poll(
            pollster.id,
            world.map_id,
            _PARSED_START,
            _PARSED_END,
            sample_size=_PARSED_SAMPLE,
        )
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)

        plan = build_import_plan(
            db,
            map_name=world.map_name,
            pdf_url="https://x.test/a.pdf",
            pollster_identifier="ipsos_test",
        )

        assert plan.poll_exists is True
        assert plan.poll_id == existing.id

    def test_full_pdf_text_through_the_real_parser_hits_every_region(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """End-to-end with the real parse_poll, not a stub ParsedPoll.

        Every other test in this class stubs out parse_poll entirely, so
        parse_poll(pdf_text) collapsing to parse_poll("") would pass them
        all, and only 2 of the 11 internal regions ever get looked up against
        a real map. Running the real parser against _FULL_PDF_TEXT (8
        national parties, 5 explicitly parsed regionally, 3 defaulted) closes
        both gaps: 8 national rows plus 8 parties x 11 internal regions each
        = 96 rows in total, spanning every internal region the six macros
        expand to (Northern Ireland is not one of them -- Ipsos has no macro
        for it).
        """
        world = westminster_world
        monkeypatch.setattr(
            ipsos_import, "extract_pdf_text", lambda _url: _FULL_PDF_TEXT
        )

        plan = build_import_plan(
            db, map_name=world.map_name, pdf_url="https://x.test/a.pdf"
        )

        assert len(plan.rows) == 96
        national_rows = [row for row in plan.rows if row.region_id is None]
        regional_rows = [row for row in plan.rows if row.region_id is not None]
        assert len(national_rows) == 8
        assert len(regional_rows) == 88
        assert {row.region_name for row in regional_rows} == {
            "Wales",
            "Scotland",
            "London",
            "South East England",
            "South West England",
            "East Midlands",
            "West Midlands",
            "East of England",
            "North East England",
            "North West England",
            "Yorkshire and The Humber",
        }
        assert {row.party_name for row in plan.rows} == {
            "Conservative",
            "Labour",
            "Reform UK",
            "Liberal Democrats",
            "Green",
            "Scottish National Party",
            "Plaid Cymru",
            "Other",
        }


# ── _cli_preview ─────────────────────────────────────────────────────────────


def _plan_for_preview(
    *, pollster_exists: bool, poll_id: int | None, rows: Sequence[PlannedPollRow]
) -> ImportPlan:
    return ImportPlan(
        pollster_identifier="ipsos",
        pollster_name="Ipsos",
        pollster_id=(7 if pollster_exists else None),
        pollster_exists=pollster_exists,
        regions_mapping="",
        map_id=1,
        map_name="UK Constituencies post 2022",
        source_url="https://x.test/a.pdf",
        parsed=_parsed_poll(party_percentages={"Labour": 30.0}),
        poll_id=poll_id,
        poll_exists=poll_id is not None,
        rows=list(rows),
    )


class TestCliPreview:
    """Tests for _cli_preview — the dry-run summary printed to stdout."""

    def test_prints_fieldwork_sample_and_dry_run_markers_when_new(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        plan = _plan_for_preview(
            pollster_exists=False,
            poll_id=None,
            rows=[
                PlannedPollRow(
                    party_id=2,
                    party_name="Labour",
                    region_id=None,
                    region_name="National",
                    percentage=30.0,
                )
            ],
        )

        _cli_preview(plan)

        out = capsys.readouterr().out.splitlines()
        assert "Parsed poll: fieldwork=2026-01-27 to 2026-01-29, sample=1084" in out
        assert "[dry-run] would create pollster: ipsos" in out
        assert "[dry-run] would create poll" in out
        assert (
            "[dry-run] would insert row: party=Labour, region=National, "
            "region_id=None, pct=30.00" in out
        )

    def test_prints_exists_markers_when_pollster_and_poll_already_present(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        plan = _plan_for_preview(pollster_exists=True, poll_id=42, rows=[])

        _cli_preview(plan)

        out = capsys.readouterr().out.splitlines()
        assert "pollster exists: ipsos" in out
        assert "poll exists: 42" in out
        assert not any("would create pollster" in line for line in out)
        assert not any("would create poll" in line for line in out)

    def test_every_row_is_printed_with_no_truncation(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        rows = [
            PlannedPollRow(
                party_id=1,
                party_name="Labour",
                region_id=n,
                region_name=f"Region {n}",
                percentage=1.0,
            )
            for n in range(40)
        ]
        plan = _plan_for_preview(pollster_exists=False, poll_id=None, rows=rows)

        _cli_preview(plan)

        out = capsys.readouterr().out
        assert out.count("[dry-run] would insert row:") == 40
        assert "Region 39" in out


# ── main ─────────────────────────────────────────────────────────────────────


class TestMain:
    """Tests for main — argument parsing, dry-run preview and commit."""

    def test_dry_run_prints_preview_and_writes_nothing(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = westminster_world
        monkeypatch.setattr(ipsos_import, "Database", lambda: db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)
        monkeypatch.setattr(
            "sys.argv",
            [
                "ipsos_import.py",
                "--pdf-url",
                "https://x.test/a.pdf",
                "--map-name",
                world.map_name,
                "--pollster-identifier",
                "ipsos_test",
                "--dry-run",
            ],
        )

        ipsos_import.main()

        out = capsys.readouterr().out.splitlines()
        assert "Fetching PDF: https://x.test/a.pdf" in out
        assert "[dry-run] would create pollster: ipsos_test" in out
        assert db.get_pollster_by_identifier("ipsos_test") is None

    def test_map_name_is_forwarded_to_build_import_plan(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Proves --map-name is actually used, not silently dropped.

        Every other main() test passes westminster_world.map_name, which
        happens to equal DEFAULT_MAP_NAME -- so main() ignoring --map-name
        entirely would pass all of them. A wrong, non-default name that
        build_import_plan is guaranteed to reject closes that gap.
        """
        monkeypatch.setattr(ipsos_import, "Database", lambda: db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)
        monkeypatch.setattr(
            "sys.argv",
            [
                "ipsos_import.py",
                "--pdf-url",
                "https://x.test/a.pdf",
                "--map-name",
                "No Such Map",
                "--dry-run",
            ],
        )

        with pytest.raises(ValueError, match="Map not found"):
            ipsos_import.main()

    def test_commit_creates_pollster_and_poll_and_forwards_the_pdf_url(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = westminster_world
        fetched_urls: list[str] = []

        def fake_extract_pdf_text(url: str) -> str:
            fetched_urls.append(url)
            return "text"

        monkeypatch.setattr(ipsos_import, "Database", lambda: db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", fake_extract_pdf_text)
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)
        monkeypatch.setattr(
            "sys.argv",
            [
                "ipsos_import.py",
                "--pdf-url",
                "https://x.test/specific.pdf",
                "--map-name",
                world.map_name,
                "--pollster-identifier",
                "ipsos_test",
            ],
        )

        ipsos_import.main()

        out = capsys.readouterr().out.splitlines()
        assert "created pollster: ipsos_test" in out
        assert any(line.startswith("created poll:") for line in out)
        assert "inserted poll rows: 1" in out
        assert db.get_pollster_by_identifier("ipsos_test") is not None
        polls = db.get_polls_for_map(world.map_id)
        assert len(polls) == 1
        # --pdf-url is a non-default URL, so this proves main() actually
        # forwards the flag rather than falling back to DEFAULT_PDF_URL.
        assert fetched_urls == ["https://x.test/specific.pdf"]
        assert polls[0].source_url == "https://x.test/specific.pdf"

    def test_commit_skips_existing_rows_without_replace_rows(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = westminster_world
        pollster = db.add_pollster("Ipsos MORI", "ipsos_test", weight=1.0)
        poll = db.add_poll(
            pollster.id,
            world.map_id,
            _PARSED_START,
            _PARSED_END,
            sample_size=_PARSED_SAMPLE,
        )
        db.add_poll_row(poll.id, world.party_ids["Labour"], 25.0)
        monkeypatch.setattr(ipsos_import, "Database", lambda: db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)
        monkeypatch.setattr(
            "sys.argv",
            [
                "ipsos_import.py",
                "--pdf-url",
                "https://x.test/a.pdf",
                "--map-name",
                world.map_name,
                "--pollster-identifier",
                "ipsos_test",
            ],
        )

        ipsos_import.main()

        out = capsys.readouterr().out.splitlines()
        assert "pollster exists: ipsos_test" in out
        assert f"poll exists: {poll.id}" in out
        assert (
            f"poll {poll.id} already has rows; use --replace-rows to overwrite" in out
        )
        rows = db.get_rows_for_poll(poll.id)
        assert len(rows) == 1
        # The original row's value survives untouched, not just its count.
        assert rows[0].percentage == 25.0

    def test_replace_rows_deletes_then_inserts(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world = westminster_world
        pollster = db.add_pollster("Ipsos MORI", "ipsos_test", weight=1.0)
        poll = db.add_poll(
            pollster.id,
            world.map_id,
            _PARSED_START,
            _PARSED_END,
            sample_size=_PARSED_SAMPLE,
        )
        db.add_poll_row(poll.id, world.party_ids["Labour"], 25.0)
        monkeypatch.setattr(ipsos_import, "Database", lambda: db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)
        monkeypatch.setattr(
            "sys.argv",
            [
                "ipsos_import.py",
                "--pdf-url",
                "https://x.test/a.pdf",
                "--map-name",
                world.map_name,
                "--pollster-identifier",
                "ipsos_test",
                "--replace-rows",
            ],
        )

        ipsos_import.main()

        out = capsys.readouterr().out.splitlines()
        assert "deleted existing rows: 1" in out
        assert "inserted poll rows: 1" in out
        rows = db.get_rows_for_poll(poll.id)
        assert len(rows) == 1
        assert rows[0].percentage == 30.0

    def test_defaults_pin_pdf_url_map_name_and_pollster_identifier(
        self,
        db: Database,
        westminster_world: WestminsterWorld,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """No CLI args resolve against the module's real DEFAULT_* literals.

        The map-name default is checked against westminster_world.map_name,
        an independent fixture constant (uk_fixtures.WESTMINSTER_MAP_NAME),
        not against ipsos_import.DEFAULT_MAP_NAME itself, so a mutation to
        either side would be caught. The PDF URL and pollster identifier are
        asserted against literals for the same reason: comparing against
        ipsos_import.DEFAULT_PDF_URL/DEFAULT_POLLSTER_IDENTIFIER would just
        compare the code under test with itself.
        """
        assert westminster_world.map_name == "UK Constituencies post 2022"
        monkeypatch.setattr(ipsos_import, "Database", lambda: db)
        monkeypatch.setattr(ipsos_import, "extract_pdf_text", lambda _url: "text")
        monkeypatch.setattr(ipsos_import, "parse_poll", _parse_poll_stub)
        monkeypatch.setattr("sys.argv", ["ipsos_import.py", "--dry-run"])

        ipsos_import.main()

        out = capsys.readouterr().out.splitlines()
        assert (
            "Fetching PDF: https://www.ipsos.com/sites/default/files/ct/news/"
            "documents/2026-01/politmkp_w1jan2026web1.pdf" in out
        )
        assert "[dry-run] would create pollster: ipsos" in out


_IPSOS_FIXTURES = Path(__file__).parent / "fixtures/ipsos"


class TestAnnotatedFieldwork:
    @pytest.mark.parametrize("annotation", ["am", "pm", "AM", "PM"])
    def test_time_before_month(self, annotation: str) -> None:
        line = (
            f"Fieldwork dates - Thursday 10th to Wednesday 15th ({annotation}) "
            "September 2026 (Base total= 1,031)."
        )
        assert _parse_fieldwork([line]) == (date(2026, 9, 10), date(2026, 9, 15))

    def test_annotation_preserves_cross_month_and_year(self) -> None:
        line = (
            "Fieldwork dates: Monday 30th December to Wednesday 2nd (pm) January 2026"
        )
        assert _parse_fieldwork([line]) == (date(2025, 12, 30), date(2026, 1, 2))

    @pytest.mark.parametrize("annotation", ["(night)", "(am", "(am) (pm)"])
    def test_unknown_or_malformed_annotation_is_rejected(self, annotation: str) -> None:
        line = f"Fieldwork dates: Thursday 10th to Wednesday 15th {annotation} September 2026"
        with pytest.raises(ValueError, match="Could not parse fieldwork line"):
            _parse_fieldwork([line])

    def test_invalid_calendar_date_still_fails(self) -> None:
        line = "Fieldwork dates: Thursday 10th to Wednesday 31st (am) September 2026"
        with pytest.raises(ValueError):
            _parse_fieldwork([line])


class TestAlignedSourceTables:
    @pytest.mark.parametrize("end", ["2026-09-15", "2026-08-04", "2026-06-30"])
    def test_actual_source_tables_and_all_mapped_values(self, end: str) -> None:
        text = (_IPSOS_FIXTURES / f"tables-{end}.txt").read_text()
        expected = json.loads((_IPSOS_FIXTURES / f"expected-{end}.json").read_text())
        assert parse_poll(text).model_dump(mode="json", exclude={"bases"}) == expected

    def test_actual_rotated_pdf_extraction(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        payload = (_IPSOS_FIXTURES / "tables-2026-09-15.pdf").read_bytes()
        monkeypatch.setattr(
            ipsos_import,
            "urlopen",
            lambda *_a, **_k: FakeUrlResponse(payload),
        )
        text = extract_pdf_text("https://www.ipsos.com/source.pdf")
        expected = json.loads(
            (_IPSOS_FIXTURES / "expected-2026-09-15.json").read_text()
        )
        assert parse_poll(text).model_dump(mode="json", exclude={"bases"}) == expected

    def test_next_unrelated_table_cannot_overwrite_values(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        text += "\nTable 5\nOther question\nConservative 99\n99%\n"
        parsed = parse_poll(text)
        assert parsed.party_percentages["Conservative"] == 21
        assert parsed.party_region_percentages["Conservative"]["Wales"] == 11

    def test_national_shares_and_base_are_those_of_likely_voters(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        # Ipsos published 27, 23 and 21; its table of all adults has 29, 23 and 19.
        without_all = re.sub("VOTING INTENTION - ALL", "SOMETHING ELSE", text)

        parsed = parse_poll(text)

        assert without_all != text
        assert parse_poll(without_all) == parsed
        assert parsed.party_percentages["Labour"] == 27
        assert parsed.party_percentages["Conservative"] == 21

    def test_missing_named_region_header_fails(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        text = text.replace("of England)", "Somewhere)")
        with pytest.raises(ValueError, match="region headers"):
            parse_poll(text)

    def test_identical_repeated_regional_table_preserves_all_values(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        regional_table = re.split(r"(?m)^Table\s+\d+\s*$", text)[4]
        repeated = f"{text}\nTable 5\n{regional_table}"

        assert parse_poll(repeated) == parse_poll(text)

    def test_conflicting_repeated_regional_table_fails(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        regional_table = re.split(r"(?m)^Table\s+\d+\s*$", text)[4]
        rows = regional_table.splitlines()
        index = next(
            i for i, line in enumerate(rows) if line.startswith("Conservative")
        )
        rows[index + 1] = re.sub(
            r"(\d+)%",
            lambda match: f"{min(int(match[1]) + 1, 100)}%",
            rows[index + 1],
        )
        regional_text = "\n".join(rows)
        repeated = f"{text}\nTable 5\n{regional_text}"

        with pytest.raises(
            ValueError,
            match="Conflicting aligned Ipsos regional tables",
        ):
            parse_poll(repeated)

    def test_missing_regional_count_anchor_fails(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        parts = re.split(r"(?m)^Table\s+\d+\s*$", text)
        rows = parts[4].splitlines()
        index = next(i for i, line in enumerate(rows) if "Unweighted Total" in line)
        rows[index] = rows[index].replace("727", "---", 1)
        parts[4] = "\n".join(rows)
        text = parts[0] + "".join(
            f"\nTable {number}\n{part}" for number, part in enumerate(parts[1:], 1)
        )
        with pytest.raises(ValueError, match="Incomplete aligned"):
            parse_poll(text)

    def test_duplicate_party_row_fails(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        rows = text.splitlines()
        likely = next(i for i, line in enumerate(rows) if "LIKELY TO VOTE" in line)
        index = next(
            i
            for i, line in enumerate(rows)
            if i > likely and line.startswith("Conservative")
        )
        rows[index:index] = rows[index : index + 2]
        with pytest.raises(ValueError, match="Duplicate aligned"):
            parse_poll("\n".join(rows))

    def test_suppressed_cells_keep_region_positions(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        parsed = parse_poll(text)
        snp = parsed.party_region_percentages["Scottish National Party"]
        assert snp["Scotland"] == 38
        assert snp["Wales"] == 0
        assert parsed.party_region_percentages["Plaid Cymru"]["Wales"] == 17
        # "*" for Other itself, 3 for Restore Britain.
        assert parsed.party_percentages["Other"] == 3


# Column text for the editions whose region header differs: the header's last
# line, the space each column takes, and whether "Table N" is indented.
_EDITIONS = {
    "wrapped": ("Scot  of England)  London  London  land  Scot  Wales", 14, ""),
    "cut_short": ("Scot  England)  London  London  land  Scot  Wales", 14, ""),
    "one_piece": (
        "Scot  of England)  London  Greater London  England  Scot  Wales",
        25,
        "        ",
    ),
    "full_names": (
        "Scot  England)  London  London  England  Scotland  Wales",
        17,
        "",
    ),
}
# Total, North, Midlands, South, London, England, Scotland, Wales, and one more
# column, as the likely-to-vote table orders them.
_EDITION_ROWS = {
    "Conservative": (17, 16, 15, 25, 16, 18, 12, 5, 13),
    "Labour": (21, 28, 15, 17, 32, 22, 14, 15, 18),
    "Reform UK": (28, 30, 39, 26, 9, 28, 19, 49, 36),
    "Liberal Democrats (Lib Dem)": (9, 7, 5, 17, 10, 10, 3, 0, 9),
    "Scottish National Party": (4, 0, 0, 0, 0, 0, 47, 0, 8),
    "Plaid Cymru": (1, 0, 0, 0, 0, 0, 0, 10, 0),
    "Green Party": (17, 16, 20, 12, 30, 18, 1, 18, 10),
    "Restore Britain": (2, 2, 4, 1, 3, 2, 1, 0, 2),
    "Other": (1, 1, 3, 2, 0, 2, 3, 2, 5),
}
_EDITION_COUNTS = (750, 170, 200, 187, 72, 629, 81, 40, 131)


_NATIONAL_TABLE = ("LIKELY TO VOTE", "Base: All 9/10 at likely to vote")
_REGIONAL_TABLE = ("LIKELY TO VOTE", "ONS Regions")


def _edition_text(
    edition: str,
    suffixes: Sequence[str] = ("",),
    party_rows: Mapping[str, Sequence[int]] = _EDITION_ROWS,
    tables: Sequence[tuple[str, str]] = (("ALL", "Base: All"), _REGIONAL_TABLE),
) -> str:
    """A synthetic Ipsos PDF's text in one edition's column layout.

    Args:
        edition: A key of ``_EDITIONS``.
        suffixes: Significance marks put after the percentages, in turn.
        party_rows: Label -> share per column.
        tables: Each table's voters and the note under its title.
    """
    header_line, width, indent = _EDITIONS[edition]

    def row(label: str, cells: Sequence[str]) -> str:
        return label.ljust(40) + "".join(cell.center(width) for cell in cells)

    names = re.split(r"\s{2,}", header_line)
    header = row("", ["", *names, ""])
    lines = ["Fieldwork dates: Thursday 5th to Wednesday 11th March 2026"]
    for number, (title, note) in enumerate(tables, 1):
        lines += [
            f"{indent}Table {number}",
            f"COMBINED VOTING INTENTION - {title}",
            note,
            header,
            row("Unweighted Total", [str(count) for count in _EDITION_COUNTS]),
            row("Weighted Total", [f"{count}*" for count in _EDITION_COUNTS]),
        ]
        for label, shares in party_rows.items():
            cells = [
                (f"{share}%" if share else "-") + suffixes[i % len(suffixes)]
                for i, share in enumerate(shares)
            ]
            lines += [row(label, [str(share) for share in shares]), "", row("", cells)]
        lines += [
            row("Undecided", ["9"] * 9),
            row("", ["4%"] * 9),
        ]
    return "\n".join(lines)


class TestAlignedEditions:
    """The region columns are found by header in every edition's layout."""

    @pytest.mark.parametrize("edition", list(_EDITIONS))
    @pytest.mark.parametrize("suffixes", [("",), ("s", "Zabc", "**", "")])
    def test_every_edition_gives_the_region_columns(
        self, edition: str, suffixes: tuple[str, ...]
    ) -> None:
        parsed = parse_poll(_edition_text(edition, suffixes))

        regions = parsed.party_region_percentages
        assert regions["Conservative"] == {
            "North excl Scotland": 16.0,
            "Midlands incl East of England": 15.0,
            "South excl London": 25.0,
            "London": 16.0,
            "Scotland": 12.0,
            "Wales": 5.0,
        }
        assert regions["Scottish National Party"]["Scotland"] == 47.0
        assert regions["Plaid Cymru"]["Wales"] == 10.0
        assert regions["Plaid Cymru"]["Scotland"] == 0.0
        assert regions["Other"]["Midlands incl East of England"] == 4 + 3
        assert parsed.party_percentages["Other"] == 2 + 1
        assert sum(parsed.party_percentages.values()) == 100
        assert {base.regions: base.unweighted_n for base in parsed.bases}[
            ("Scotland",)
        ] == 81

    def test_a_regional_table_without_counts_is_rejected(self) -> None:
        before, _, regional = _edition_text("wrapped").rpartition("Unweighted Total")
        text = before + regional.partition("\n")[2]
        with pytest.raises(ValueError, match="Missing aligned Ipsos column anchors"):
            parse_poll(text)

    def test_an_impossible_percentage_is_rejected(self) -> None:
        rows = {**_EDITION_ROWS, "Labour": (101, *_EDITION_ROWS["Labour"][1:])}
        with pytest.raises(ValueError, match="Invalid aligned Ipsos percentage"):
            parse_poll(_edition_text("wrapped", party_rows=rows))

    def test_a_run_together_cell_does_not_lose_the_national_figure(self) -> None:
        # Real: "-" and "-s" printed as "--s" on the row above.
        text = _edition_text("wrapped", tables=(_NATIONAL_TABLE, _REGIONAL_TABLE))
        rows = text.splitlines()
        index = next(i for i, line in enumerate(rows) if line.startswith("Green"))
        rows[index + 2] = rows[index + 2].replace("10%", "", 1)

        assert parse_poll("\n".join(rows)).party_percentages["Green"] == 17.0

    def test_regional_counts_that_do_not_add_up_are_rejected(self) -> None:
        text = _edition_text("wrapped").replace("170", "171")
        with pytest.raises(ValueError, match="counts don't add up"):
            parse_poll(text)

    def test_a_short_national_row_warns_with_the_unmapped_label(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        rows = dict(_EDITION_ROWS)
        rows["New Party"] = rows.pop("Restore Britain")
        rows["Labour"] = (18, *rows["Labour"][1:])

        parse_poll(_edition_text("wrapped", party_rows=rows))

        assert "Ipsos: national shares sum to 95" in caplog.text
        assert "(unmapped labels: 'New Party')" in caplog.text

        rows["Labour"] = (12, *rows["Labour"][1:])
        with pytest.raises(ValueError, match=r"sum to 89, below 90 .*'New Party'"):
            parse_poll(_edition_text("wrapped", party_rows=rows))


class TestAlignedSourceBases:
    """The aligned layout's column bases: decided nationally, LTV by region."""

    _NORTH = ("North East England", "North West England", "Yorkshire and The Humber")
    _MIDLANDS = ("East Midlands", "West Midlands", "East of England")
    _SOUTH = ("South East England", "South West England")

    def _bases(
        self, text: str
    ) -> dict[tuple[str, ...], tuple[int | None, int | None, str]]:
        return {
            base.regions: (base.unweighted_n, base.weighted_n, base.kind)
            for base in parse_poll(text).bases
        }

    def test_fixture_bases_come_from_the_tables_the_shares_use(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()

        parsed = parse_poll(text)

        # sample_size stays the first "Unweighted Total" (all adults), which
        # duplicate detection keys on; the national base is the decided
        # sub-base of likely voters behind the national shares.
        assert parsed.sample_size == 1031
        assert self._bases(text) == {
            (): (691, 652, "decided"),
            self._NORTH: (177, 151, "likely_voters"),
            self._MIDLANDS: (172, 174, "likely_voters"),
            self._SOUTH: (169, 167, "likely_voters"),
            ("London",): (91, 95, "likely_voters"),
            ("Scotland",): (78, 68, "likely_voters"),
            ("Wales",): (40, 36, "likely_voters"),
        }

    def test_older_fixture_bases(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-06-30.txt").read_text()

        bases = self._bases(text)

        assert bases[()] == (694, 668, "decided")
        assert bases[self._NORTH] == (148, 177, "likely_voters")
        assert bases[("Wales",)] == (40, 41, "likely_voters")

    def test_national_base_needs_the_unweighted_total_column(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        text = text.replace("UnWgt", "Other")

        bases = self._bases(text)

        assert () not in bases
        assert bases[("London",)] == (91, 95, "likely_voters")

    def test_misaligned_weighted_row_keeps_the_unweighted_regional_base(self) -> None:
        text = (_IPSOS_FIXTURES / "tables-2026-09-15.txt").read_text()
        parts = re.split(r"(?m)^Table\s+\d+\s*$", text)
        rows = parts[4].splitlines()
        index = next(i for i, line in enumerate(rows) if "Weighted Total" in line)
        rows[index] = rows[index].replace(" 692 ", " ", 1)
        parts[4] = "\n".join(rows)
        text = parts[0] + "".join(
            f"\nTable {number}\n{part}" for number, part in enumerate(parts[1:], 1)
        )

        bases = self._bases(text)

        assert bases[("London",)] == (91, None, "likely_voters")
        assert bases[()] == (691, 652, "decided")
