"""Unit tests for the Holyrood Wikipedia poll importer.

Parsing tests use synthetic HTML only. ``commit_polls``, ``_ensure_pollster``,
``_pollster_identifier``, ``main`` and ``fetch_html`` additionally use the ``db``
fixture and a monkeypatched ``fetch_html``/``urlopen`` — still no network access
or the live database.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Self
from urllib.request import Request

import pytest
from sqlalchemy import select

from core.db import Database
from core.schema import PollRow
from importers.polls import wikipedia_common
from importers.polls.holyrood import holyrood_wikipedia_import as hw_import
from importers.polls.holyrood.holyrood_wikipedia_import import (
    BALLOT_CONSTITUENCY,
    BALLOT_LIST,
    ParsedScottishPoll,
    RemovalRefusedError,
    _ensure_pollster,
    _pollster_identifier,
    commit_polls,
    fetch_html,
    identify_party_columns,
    main,
    parse_date_range,
    parse_polls as parse_constituency_polls,
)
from tests.uk_fixtures import HolyroodWorld, add_poll_with_rows, seed_holyrood_world

# ── Synthetic HTML helpers ────────────────────────────────────────────────────

_TABLE_HEADER = """
<tr>
  <th>Dates conducted</th>
  <th>Polling firm</th>
  <th>Sample size</th>
  <th>Con</th>
  <th>Lab</th>
  <th>LD</th>
  <th>SNP</th>
  <th>Green</th>
  <th>Alba</th>
  <th>Lead</th>
</tr>
"""

_TABLE_ROW_BASIC = """
<tr>
  <td>1–3 Feb 2026</td>
  <td>Savanta</td>
  <td>1,054</td>
  <td>18</td>
  <td>27</td>
  <td>8</td>
  <td>31</td>
  <td>10</td>
  <td>2</td>
  <td>SNP 4</td>
</tr>
"""

# The pollster and dates of ``_poll()``, with shares that add up to far too little.
_TABLE_ROW_ODD = """
<tr>
  <td>1–3 Mar 2026</td>
  <td>Survation</td>
  <td>1,000</td>
  <td></td>
  <td>30</td>
  <td></td>
  <td></td>
  <td></td>
  <td></td>
  <td></td>
</tr>
"""

_TABLE_ROW_ELECTION = """
<tr>
  <td>2021 Scottish Parliament election</td>
  <td>—</td>
  <td>—</td>
  <td>22</td>
  <td>22</td>
  <td>5</td>
  <td>40</td>
  <td>7</td>
  <td>2</td>
  <td>SNP 18</td>
</tr>
"""


def _make_html(rows: str) -> str:
    """Wrap rows in a full constituency-vote page structure."""
    return f"""
    <html><body>
    <div class="mw-heading mw-heading2">
      <h2 id="Constituency_vote">Constituency vote</h2>
    </div>
    <table class="wikitable">
      {rows}
    </table>
    </body></html>
    """


# ── parse_date_range ──────────────────────────────────────────────────────────


class TestParseDateRange:
    """Tests for parse_date_range — date string parsing."""

    def test_same_month_en_dash(self) -> None:
        result = parse_date_range("1–3 Feb 2026")
        assert result == (date(2026, 2, 1), date(2026, 2, 3))

    def test_same_month_hyphen(self) -> None:
        result = parse_date_range("1-3 Feb 2026")
        assert result == (date(2026, 2, 1), date(2026, 2, 3))

    def test_cross_month(self) -> None:
        result = parse_date_range("28 Jan – 3 Feb 2026")
        assert result == (date(2026, 1, 28), date(2026, 2, 3))

    def test_cross_year(self) -> None:
        result = parse_date_range("29 Dec – 2 Jan 2026")
        assert result == (date(2025, 12, 29), date(2026, 1, 2))

    def test_single_day(self) -> None:
        result = parse_date_range("3 Feb 2026")
        assert result == (date(2026, 2, 3), date(2026, 2, 3))

    def test_full_month_name(self) -> None:
        result = parse_date_range("15-18 January 2026")
        assert result == (date(2026, 1, 15), date(2026, 1, 18))

    def test_election_label_returns_none(self) -> None:
        assert parse_date_range("2021 Scottish Parliament election") is None

    def test_empty_returns_none(self) -> None:
        assert parse_date_range("") is None

    def test_hyphen_only_returns_none(self) -> None:
        assert parse_date_range("—") is None

    def test_inverted_same_month_range_returns_none(self) -> None:
        # A source typo; storing it would invert the fieldwork window.
        assert parse_date_range("5–3 Feb 2026") is None

    def test_same_start_and_end_day_is_kept(self) -> None:
        assert parse_date_range("3–3 Feb 2026") == (date(2026, 2, 3), date(2026, 2, 3))


# ── identify_party_columns ────────────────────────────────────────────────────


class TestIdentifyPartyColumns:
    """Tests for identify_party_columns — header → party mapping."""

    def test_standard_headers(self) -> None:
        headers = [
            "dates",
            "pollster",
            "n",
            "con",
            "lab",
            "ld",
            "snp",
            "green",
            "alba",
            "lead",
        ]
        result = identify_party_columns(headers)
        assert result == {
            3: "Conservative",
            4: "Labour",
            5: "Liberal Democrats",
            6: "Scottish National Party",
            7: "Scottish Greens",
            8: "Alba Party",
        }

    def test_partial_headers(self) -> None:
        headers = ["dates", "pollster", "snp", "lab", "con"]
        result = identify_party_columns(headers)
        assert result == {
            2: "Scottish National Party",
            3: "Labour",
            4: "Conservative",
        }

    def test_case_insensitive(self) -> None:
        headers = ["Dates", "Pollster", "SNP", "Lab", "Con"]
        result = identify_party_columns(headers)
        assert 2 in result
        assert result[2] == "Scottish National Party"

    def test_no_party_columns(self) -> None:
        headers = ["dates", "pollster", "sample", "lead"]
        assert identify_party_columns(headers) == {}

    def test_empty_headers(self) -> None:
        assert identify_party_columns([]) == {}

    @pytest.mark.parametrize("heading", ["Greens[a]", "Greens [ a ]", "Greens[1][b]"])
    def test_a_footnote_on_a_heading_is_ignored(self, heading: str) -> None:
        assert identify_party_columns(["SNP", heading]) == {
            0: "Scottish National Party",
            1: "Scottish Greens",
        }


# ── parse_constituency_polls ──────────────────────────────────────────────────


class TestParseConstituencyPolls:
    """Tests for parse_constituency_polls — end-to-end HTML parsing."""

    def test_basic_row(self) -> None:
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC)
        polls = parse_constituency_polls(html)
        assert len(polls) == 1
        p = polls[0]
        assert p.fieldwork_start == date(2026, 2, 1)
        assert p.fieldwork_end == date(2026, 2, 3)
        assert p.pollster_name == "Savanta"
        assert p.sample_size == 1054
        assert p.party_percentages["Scottish National Party"] == pytest.approx(31.0)
        assert p.party_percentages["Labour"] == pytest.approx(27.0)
        assert p.party_percentages["Conservative"] == pytest.approx(18.0)
        assert p.party_percentages["Scottish Greens"] == pytest.approx(10.0)
        assert p.party_percentages["Alba Party"] == pytest.approx(2.0)
        assert p.party_percentages["Liberal Democrats"] == pytest.approx(8.0)

    def test_election_row_skipped(self) -> None:
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_ELECTION + _TABLE_ROW_BASIC)
        polls = parse_constituency_polls(html)
        # Only the real poll row should be returned, not the election baseline
        assert len(polls) == 1
        assert polls[0].pollster_name == "Savanta"

    def test_inverted_date_row_is_skipped_and_the_rest_parse(self) -> None:
        inverted = _TABLE_ROW_BASIC.replace("1–3 Feb 2026", "5–3 Feb 2026").replace(
            "Savanta", "Typo Polling"
        )
        polls = parse_constituency_polls(
            _make_html(_TABLE_HEADER + inverted + _TABLE_ROW_BASIC)
        )
        assert [p.pollster_name for p in polls] == ["Savanta"]

    def test_multiple_rows(self) -> None:
        row2 = """
        <tr>
          <td>10–12 Mar 2026</td>
          <td>Survation</td>
          <td>1,200</td>
          <td>17</td>
          <td>30</td>
          <td>7</td>
          <td>32</td>
          <td>9</td>
          <td>3</td>
          <td>SNP 2</td>
        </tr>
        """
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC + row2)
        polls = parse_constituency_polls(html)
        assert len(polls) == 2
        pollster_names = {p.pollster_name for p in polls}
        assert pollster_names == {"Savanta", "Survation"}

    def test_no_constituency_heading_returns_empty(self) -> None:
        html = """
        <html><body>
        <h2>Regional vote</h2>
        <table class="wikitable">
          <tr><th>Dates</th><th>Pollster</th><th>SNP</th></tr>
          <tr><td>1–3 Feb 2026</td><td>Savanta</td><td>30</td></tr>
        </table>
        </body></html>
        """
        assert parse_constituency_polls(html) == []

    def test_no_table_returns_empty(self) -> None:
        html = """
        <html><body>
        <h2>Constituency vote</h2>
        <p>No table here.</p>
        </body></html>
        """
        assert parse_constituency_polls(html) == []

    def test_footnote_brackets_stripped_from_percentages(self) -> None:
        row = """
        <tr>
          <td>1–3 Feb 2026</td>
          <td>Savanta</td>
          <td>1,054</td>
          <td>18[a]</td>
          <td>27</td>
          <td>8</td>
          <td>31</td>
          <td>10</td>
          <td>2</td>
          <td>SNP 4</td>
        </tr>
        """
        html = _make_html(_TABLE_HEADER + row)
        polls = parse_constituency_polls(html)
        assert len(polls) == 1
        assert polls[0].party_percentages["Conservative"] == pytest.approx(18.0)

    def test_missing_sample_size(self) -> None:
        row = """
        <tr>
          <td>1–3 Feb 2026</td>
          <td>Savanta</td>
          <td>–</td>
          <td>18</td>
          <td>27</td>
          <td>8</td>
          <td>31</td>
          <td>10</td>
          <td>2</td>
          <td>SNP 4</td>
        </tr>
        """
        html = _make_html(_TABLE_HEADER + row)
        polls = parse_constituency_polls(html)
        assert len(polls) == 1
        assert polls[0].sample_size is None

    def test_row_without_party_data_skipped(self) -> None:
        row = """
        <tr>
          <td>1–3 Feb 2026</td>
          <td>Savanta</td>
          <td></td>
          <td></td>
          <td></td>
        </tr>
        """
        html = _make_html(_TABLE_HEADER + row)
        polls = parse_constituency_polls(html)
        assert polls == []


# ── Election reference rows ───────────────────────────────────────────────────


_ANALYSIS_HEADER = """
<tr>
  <th>Dates conducted</th>
  <th>Polling firm</th>
  <th>Pollsters Analysis</th>
  <th>Sample<br/>size</th>
  <th>Con</th>
  <th>Lab</th>
  <th>LD</th>
  <th>SNP</th>
  <th>Green</th>
  <th>Alba</th>
  <th>Lead</th>
</tr>
"""

# A real poll on the "next election" page: 11 cells against the 11-cell header.
_ANALYSIS_POLL_ROW = """
<tr>
  <td>13–24 Aug 2026</td>
  <td>Survation</td>
  <td>Diffley</td>
  <td>2,036</td>
  <td>11</td>
  <td>17</td>
  <td>10</td>
  <td>37</td>
  <td>5</td>
  <td>1</td>
  <td>SNP 20</td>
</tr>
"""

# A last-election reference row, dated like a poll and with parseable figures.
_ANALYSIS_ELECTION_ROW = """
<tr>
  <td>7 May 2026</td>
  <td>2026 Scottish Parliament election</td>
  <td>—</td>
  <td>19.2</td>
  <td>19.0</td>
  <td>11.5</td>
  <td>38.4</td>
  <td>2.3</td>
  <td>0.8</td>
  <td>SNP 19</td>
</tr>
"""


class TestElectionReferenceRows:
    """The last-election row is not a poll and must never be imported."""

    def test_election_row_is_skipped_and_the_real_poll_is_kept(self) -> None:
        html = _make_html(
            _ANALYSIS_HEADER + _ANALYSIS_POLL_ROW + _ANALYSIS_ELECTION_ROW
        )
        polls = parse_constituency_polls(html)
        assert [p.pollster_name for p in polls] == ["Survation"]

    def test_election_row_alone_yields_nothing(self) -> None:
        html = _make_html(_ANALYSIS_HEADER + _ANALYSIS_ELECTION_ROW)
        assert parse_constituency_polls(html) == []

    def test_historic_election_label_also_skipped(self) -> None:
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC + _TABLE_ROW_ELECTION)
        polls = parse_constituency_polls(html)
        assert [p.pollster_name for p in polls] == ["Savanta"]

    def test_a_row_one_cell_short_of_the_header_is_still_imported(self) -> None:
        # A legitimate poll row can be short of the header, so the guard must
        # key off the pollster name, not cell count.
        short = """
        <tr>
          <td>1–3 Feb 2026</td>
          <td>Norstat</td>
          <td>1,020</td>
          <td>18</td>
          <td>27</td>
          <td>8</td>
          <td>31</td>
          <td>10</td>
          <td>2</td>
        </tr>
        """
        html = _make_html(_TABLE_HEADER + short)
        polls = parse_constituency_polls(html)
        assert [p.pollster_name for p in polls] == ["Norstat"]

    def test_pollsters_analysis_layout_maps_party_columns(self) -> None:
        html = _make_html(_ANALYSIS_HEADER + _ANALYSIS_POLL_ROW)
        polls = parse_constituency_polls(html)
        assert polls[0].party_percentages == {
            "Conservative": 11.0,
            "Labour": 17.0,
            "Liberal Democrats": 10.0,
            "Scottish National Party": 37.0,
            "Scottish Greens": 5.0,
            "Alba Party": 1.0,
        }

    def test_samplesize_header_is_recognised(self) -> None:
        # The header is "Sample<br/>size": the line break must read as a space.
        html = _make_html(_ANALYSIS_HEADER + _ANALYSIS_POLL_ROW)
        assert parse_constituency_polls(html)[0].sample_size == 2036


# ── Merged cells, event rows and warnings ─────────────────────────────────────


# The shape of the 2026 page: a second header row of colour cells, with
# "Others" and "Lead" merged down over it.
_MERGED_HEADER = """
<tr>
  <th rowspan="2">Dates<br/>conducted</th>
  <th rowspan="2">Pollster</th>
  <th rowspan="2">Client</th>
  <th rowspan="2">Sample<br/>size</th>
  <th>SNP</th><th>Con</th><th>Lab</th><th>Lib Dems</th>
  <th>Greens<sup>[a]</sup></th><th>Alba</th><th>Ref</th>
  <th rowspan="2">Others</th>
  <th rowspan="2">Lead</th>
</tr>
<tr><th></th><th></th><th></th><th></th><th></th><th></th><th></th></tr>
"""


def _merged_row(day: int, pollster: str, *cells: str, alba: str = "") -> str:
    """One poll row: SNP, Con, Lab, Lib Dems, Greens, then Reform, Others, Lead.

    ``alba`` is the Alba cell's own markup; left out, the row has no Alba cell
    because one merged down from an earlier row covers it.
    """
    before = "".join(f"<td>{cell}</td>" for cell in cells[:5])
    after = "".join(f"<td>{cell}</td>" for cell in cells[5:])
    return (
        f"<tr><td>{day} Apr 2026</td><td>{pollster}</td><td>N/A</td>"
        f"<td>1,000</td>{before}{alba}{after}</tr>"
    )


_FULL_ROW = ("39%", "12%", "19%", "10%", "2%", "17%", "1%", "20")


def _one_poll_page(*cells: str) -> str:
    """A page holding a single poll with these shares and Lead cell."""
    return _make_html(
        _MERGED_HEADER + _merged_row(5, "Survation", *cells, alba="<td>–</td>")
    )


class TestMergedCells:
    """Cells merged over several rows or columns keep each figure in its column."""

    def test_a_merged_na_cell_over_several_rows_leaves_reform_under_reform(
        self,
    ) -> None:
        na_cell = '<td rowspan="3">N/A</td>'
        rows = (
            _merged_row(5, "Survation", *_FULL_ROW, alba=na_cell)
            + _merged_row(
                4, "Ipsos", "39%", "10%", "17%", "9%", "3%", "18%", "4%", "21"
            )
            + _merged_row(
                3, "YouGov", "37%", "9%", "18%", "10%", "5%", "20%", "–", "17"
            )
            + _merged_row(
                2,
                "Norstat",
                *("36%", "11%", "18%", "9%", "4%", "19%", "1%", "17"),
                alba="<td>2%</td>",
            )
        )
        polls = parse_constituency_polls(_make_html(_MERGED_HEADER + rows))

        def _column(party: str) -> list[float | None]:
            return [poll.party_percentages.get(party) for poll in polls]

        assert [p.pollster_name for p in polls] == [
            "Survation",
            "Ipsos",
            "YouGov",
            "Norstat",
        ]
        assert _column("Reform UK") == [17.0, 18.0, 20.0, 19.0]
        assert _column("Alba Party") == [None, None, None, 2.0]
        assert _column("Others") == [1.0, 4.0, None, 1.0]
        assert _column("Scottish Greens") == [2.0, 3.0, 5.0, 4.0]

    def test_a_footnoted_greens_heading_is_read_as_the_greens(self) -> None:
        (poll,) = parse_constituency_polls(_one_poll_page(*_FULL_ROW))
        assert poll.party_percentages["Scottish Greens"] == 2.0
        assert poll.sample_size == 1000

    def test_party_names_below_a_group_row_are_the_header(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        header = """
        <tr>
          <th rowspan="2">Dates</th><th rowspan="2">Pollster</th>
          <th rowspan="2">Sample size</th>
          <th colspan="4">Parties</th>
          <th rowspan="2">Lead</th>
        </tr>
        <tr><th>SNP</th><th>Lab</th><th>Ref</th><th>Others</th></tr>
        """
        row = """
        <tr><td>5 Apr 2026</td><td>Survation</td><td>1,000</td>
        <td>40%</td><td>25%</td><td>20%</td><td>15%</td><td>18</td></tr>
        """
        (poll,) = parse_constituency_polls(_make_html(header + row))
        assert poll.party_percentages == {
            "Scottish National Party": 40.0,
            "Labour": 25.0,
            "Reform UK": 20.0,
            "Others": 15.0,
        }
        assert poll.sample_size == 1000
        # The Lead column is found, and no heading is reported.
        assert caplog.messages == [
            (
                "constituency table: Survation, 2026-04-05 to 2026-04-05: "
                "page gives a lead of 18, shares give 15"
            )
        ]

    def test_a_footnote_on_the_pollster_name_is_removed(self) -> None:
        row = _merged_row(5, "Survation<sup>[1]</sup>", *_FULL_ROW, alba="<td>–</td>")
        (poll,) = parse_constituency_polls(_make_html(_MERGED_HEADER + row))
        assert poll.pollster_name == "Survation"

    @pytest.mark.parametrize("cell", ["inf", "nan", "1e400", "150", "-3"])
    def test_a_share_that_is_not_0_to_100_is_not_read(self, cell: str) -> None:
        page = _one_poll_page(*_FULL_ROW[:6], cell, _FULL_ROW[7])
        (poll,) = parse_constituency_polls(page)
        assert "Others" not in poll.party_percentages
        assert poll.party_percentages["Reform UK"] == 17.0

    def test_a_sample_size_with_a_superscript_digit_is_not_read(self) -> None:
        page = _one_poll_page(*_FULL_ROW).replace("1,000", "1000²")
        (poll,) = parse_constituency_polls(page)
        assert poll.sample_size is None

    @pytest.mark.parametrize(
        ("digits", "expected"), [(7, 9_999_999), (8, None), (30, None), (5000, None)]
    )
    def test_an_over_long_sample_size_is_not_read(
        self, digits: int, expected: int | None
    ) -> None:
        page = _one_poll_page(*_FULL_ROW).replace("1,000", "9" * digits)
        (poll,) = parse_constituency_polls(page)
        assert poll.sample_size == expected

    def test_a_share_of_zero_is_kept(self) -> None:
        page = _one_poll_page(*_FULL_ROW[:6], "0%", _FULL_ROW[7])
        (poll,) = parse_constituency_polls(page)
        assert poll.party_percentages["Others"] == 0.0

    def test_event_and_last_election_rows_are_skipped(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        event = """
        <tr><td>1 Apr 2026</td>
        <td colspan="12">Close of nominations: 73 seats, 5 parties</td></tr>
        """
        election = """
        <tr><td>7 May 2026</td>
        <td colspan="3">2026 Scottish Parliament election<sup>[1]</sup></td>
        <td>38.2%</td><td>11.8%</td><td>19.2%</td><td>11.4%</td><td>2.3%</td>
        <td>N/A</td><td>15.8%</td><td>1.4%</td><td>19</td></tr>
        """
        poll_row = _merged_row(5, "Survation", *_FULL_ROW, alba="<td>–</td>")
        polls = parse_constituency_polls(
            _make_html(_MERGED_HEADER + election + poll_row + event)
        )
        assert [p.pollster_name for p in polls] == ["Survation"]
        assert caplog.messages == []


class TestWarnings:
    """A suspicious poll or heading is logged, and the poll is still returned."""

    def test_an_ordinary_poll_logs_nothing(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        assert len(parse_constituency_polls(_one_poll_page(*_FULL_ROW))) == 1
        assert caplog.messages == []

    @pytest.mark.parametrize(
        ("others", "total"), [("0%", 89), ("1%", 90), ("17%", 106), ("18%", 107)]
    )
    def test_a_total_outside_90_to_106_warns(
        self, caplog: pytest.LogCaptureFixture, others: str, total: int
    ) -> None:
        shares = ("36%", "10%", "16%", "9%", "2%", "16%")
        polls = parse_constituency_polls(_one_poll_page(*shares, others, "20"))
        assert len(polls) == 1
        assert sum(polls[0].party_percentages.values()) == total
        expected = (
            []
            if 90 <= total <= 106
            else [
                (
                    "constituency table: Survation, 2026-04-05 to 2026-04-05: "
                    f"shares add up to {total}, outside 90 to 106"
                )
            ]
        )
        assert caplog.messages == expected

    def test_decimal_shares_adding_up_to_exactly_106_are_quiet(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        # In floating point these add up to 106.00000000000001.
        shares = ("34.2%", "0.9%", "23.1%", "23.6%", "8.3%", "15.8%", "0.1%")
        (poll,) = parse_constituency_polls(_one_poll_page(*shares, "10.6"))
        assert sum(poll.party_percentages.values()) > 106
        assert caplog.messages == []

    @pytest.mark.parametrize("lead", ["22", "SNP 18"])
    def test_a_lead_more_than_a_point_out_warns(
        self, caplog: pytest.LogCaptureFixture, lead: str
    ) -> None:
        page = _one_poll_page(*_FULL_ROW[:-1], lead)
        assert len(parse_constituency_polls(page)) == 1
        assert caplog.messages == [
            (
                "constituency table: Survation, 2026-04-05 to 2026-04-05: "
                f"page gives a lead of {lead.removeprefix('SNP ')}, shares give 20"
            )
        ]

    @pytest.mark.parametrize("lead", ["19", "20", "SNP 21", "21[b]", "–", ""])
    def test_a_lead_within_a_point_or_not_given_is_quiet(
        self, caplog: pytest.LogCaptureFixture, lead: str
    ) -> None:
        parse_constituency_polls(_one_poll_page(*_FULL_ROW[:-1], lead))
        assert caplog.messages == []

    def test_a_decimal_lead_exactly_a_point_out_is_quiet(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        # 38.3 - 19.2 is 19.099999999999998 in floating point.
        shares = ("38.3%", "12%", "19.2%", "10%", "2%", "17%", "1%")
        parse_constituency_polls(_one_poll_page(*shares, "20.1"))
        assert caplog.messages == []

    @pytest.mark.parametrize(("lead", "warnings"), [("Tie", 0), ("3", 1)])
    def test_a_tie_is_a_lead_of_nothing(
        self, caplog: pytest.LogCaptureFixture, lead: str, warnings: int
    ) -> None:
        shares = ("28%", "12%", "28%", "10%", "4%", "17%", "1%")
        parse_constituency_polls(_one_poll_page(*shares, lead))
        assert len(caplog.messages) == warnings

    def test_others_does_not_count_towards_the_lead(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        shares = ("30%", "10%", "18%", "8%", "4%", "8%", "22%")
        parse_constituency_polls(_one_poll_page(*shares, "12"))
        assert caplog.messages == []

    def test_an_unknown_heading_warns(self, caplog: pytest.LogCaptureFixture) -> None:
        header = _TABLE_HEADER.replace("<th>Alba</th>", "<th>Your Party</th>")
        (poll,) = parse_constituency_polls(_make_html(header + _TABLE_ROW_BASIC))
        assert caplog.messages == [
            "constituency table: heading 'Your Party' not recognised; column 9 not read"
        ]
        assert "Alba Party" not in poll.party_percentages

    def test_a_row_longer_than_the_header_does_not_warn_of_a_heading(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        row = _TABLE_ROW_BASIC.replace("</tr>", "<td>stray</td></tr>")
        polls = parse_constituency_polls(_make_html(_TABLE_HEADER + row))
        assert len(polls) == 1
        assert caplog.messages == []

    def test_the_pages_other_headings_are_known(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        parse_constituency_polls(_make_html(_ANALYSIS_HEADER))
        parse_constituency_polls(_make_html(_MERGED_HEADER))
        assert caplog.messages == []


# ── fetch_html ─────────────────────────────────────────────────────────────────


class _FakeWikiResponse:
    """A minimal ``urlopen`` stand-in for ``wikipedia_common.fetch_html``.

    Unlike :class:`tests.uk_fixtures.FakeUrlResponse`, ``read`` accepts the
    bounded ``max_bytes + 1`` argument ``wikipedia_common.fetch_html`` passes.
    """

    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None

    def read(self, _n: int = -1) -> bytes:
        return self._body


class TestFetchHtml:
    """Tests for fetch_html — the Holyrood importer's User-Agent wrapper."""

    def test_decodes_the_body_from_a_monkeypatched_urlopen(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[tuple[str, int]] = []

        def fake_urlopen(req: Request, timeout: int) -> _FakeWikiResponse:
            seen.append((req.get_header("User-agent") or "", timeout))
            return _FakeWikiResponse(b"<html>hello</html>")

        monkeypatch.setattr(wikipedia_common, "urlopen", fake_urlopen)

        result = fetch_html("https://en.wikipedia.org/wiki/Example")

        assert result == "<html>hello</html>"
        # Spelled out as a literal (not compared against the module's own
        # HOLYROOD_USER_AGENT constant) so a change to that constant itself
        # — including a wrong one — cannot pass silently.
        assert seen == [("Mozilla/5.0 (compatible; holyrood-poll-importer/1.0)", 30)]
        # And not wikipedia_common's own default User-Agent.
        assert seen[0][0] != wikipedia_common.DEFAULT_USER_AGENT


# ── _pollster_identifier ──────────────────────────────────────────────────────


class TestPollsterIdentifier:
    """Tests for _pollster_identifier — slug plus ballot-specific suffix."""

    @pytest.mark.parametrize(
        ("name", "ballot", "expected"),
        [
            ("Survation", BALLOT_CONSTITUENCY, "survation_holyrood"),
            ("Survation", BALLOT_LIST, "survation_holyrood_list"),
            ("Ipsos MORI", BALLOT_CONSTITUENCY, "ipsos_mori_holyrood"),
            ("  Yonder!  ", BALLOT_CONSTITUENCY, "yonder_holyrood"),
            (
                "Panelbase / Sunday Times",
                BALLOT_CONSTITUENCY,
                "panelbase_sunday_times_holyrood",
            ),
        ],
    )
    def test_slug_and_suffix(self, name: str, ballot: str, expected: str) -> None:
        assert _pollster_identifier(name, ballot) == expected

    def test_default_ballot_is_constituency(self) -> None:
        assert _pollster_identifier("Survation") == "survation_holyrood"


# ── _ensure_pollster ──────────────────────────────────────────────────────────


class TestEnsurePollster:
    """Tests for _ensure_pollster — create-or-reuse a Pollster by identifier."""

    def test_creates_a_pollster_when_absent(self, db: Database) -> None:
        seed_holyrood_world(db)

        with db.session() as session:
            pollster = _ensure_pollster(
                session, "survation_holyrood", "Survation (Holyrood)"
            )

        assert pollster.identifier == "survation_holyrood"
        assert pollster.name == "Survation (Holyrood)"
        assert len(db.get_all_pollsters()) == 1

    def test_reuses_an_existing_pollster_by_identifier(self, db: Database) -> None:
        seed_holyrood_world(db)
        first = db.add_pollster("Survation (Holyrood)", "survation_holyrood")

        # A different display name is passed; reuse must keep
        # the original row rather than creating (or renaming into) a new one.
        with db.session() as session:
            second = _ensure_pollster(session, "survation_holyrood", "A Different Name")

        assert second.id == first.id
        assert second.name == "Survation (Holyrood)"
        assert len(db.get_all_pollsters()) == 1


# ── commit_polls ─────────────────────────────────────────────────────────────


def _poll(
    *,
    pollster_name: str = "Survation",
    fieldwork_start: date = date(2026, 3, 1),
    fieldwork_end: date = date(2026, 3, 3),
    sample_size: int | None = 1000,
    party_percentages: dict[str, float] | None = None,
) -> ParsedScottishPoll:
    """Build a ParsedScottishPoll for commit_polls tests, bypassing HTML parsing."""
    return ParsedScottishPoll(
        fieldwork_start=fieldwork_start,
        fieldwork_end=fieldwork_end,
        pollster_name=pollster_name,
        sample_size=sample_size,
        party_percentages=dict(
            party_percentages if party_percentages is not None else {"Labour": 30.0}
        ),
    )


class TestCommitPolls:
    """Tests for commit_polls — inserting parsed polls into the database."""

    def test_map_missing_raises(self, db: Database) -> None:
        seed_holyrood_world(db)

        with pytest.raises(ValueError, match=re.escape("Map not found: 'No Such Map'")):
            commit_polls(db, [_poll()], map_name="No Such Map")

    @pytest.mark.parametrize(
        ("ballot", "identifier_suffix", "label"),
        [
            (BALLOT_CONSTITUENCY, "_holyrood", "Holyrood"),
            (BALLOT_LIST, "_holyrood_list", "Holyrood list"),
        ],
    )
    def test_pollster_created_once_per_identifier(
        self, db: Database, ballot: str, identifier_suffix: str, label: str
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        polls = [
            _poll(
                fieldwork_start=date(2026, 3, 1),
                fieldwork_end=date(2026, 3, 3),
                party_percentages={"Labour": 30.0},
            ),
            _poll(
                fieldwork_start=date(2026, 3, 8),
                fieldwork_end=date(2026, 3, 10),
                party_percentages={"Labour": 31.0},
            ),
        ]

        counts = commit_polls(db, polls, map_name=world.map_name, ballot=ballot)

        assert counts == _counts(created=2)
        pollsters = db.get_all_pollsters()
        assert len(pollsters) == 1
        assert pollsters[0].identifier == f"survation{identifier_suffix}"
        assert pollsters[0].name == f"Survation ({label})"

    def test_existing_poll_same_pollster_map_and_dates_is_skipped(
        self, db: Database
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        seeded = add_poll_with_rows(
            db,
            map_id=world.map_id,
            pollster_identifier="survation_holyrood",
            pollster_name="Survation (Holyrood)",
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            national={world.party_ids["Labour"]: 29.0},
        )
        poll = _poll(
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            party_percentages={"Labour": 30.0},
        )

        counts = commit_polls(db, [poll], map_name=world.map_name)

        assert counts == _counts(skipped=1)
        polls_for_map = db.get_polls_for_map(world.map_id)
        assert len(polls_for_map) == 1
        assert polls_for_map[0].id == seeded.id

    @pytest.mark.parametrize(
        ("fieldwork_start", "fieldwork_end"),
        [
            (date(2026, 3, 2), date(2026, 3, 3)),  # start shifted, end matches
            (date(2026, 3, 1), date(2026, 3, 4)),  # start matches, end shifted
        ],
        ids=["shifted_start", "shifted_end"],
    )
    def test_different_fieldwork_dates_are_not_treated_as_existing(
        self, db: Database, fieldwork_start: date, fieldwork_end: date
    ) -> None:
        # The existing-poll match requires all four keys (pollster, map, start,
        # end); moving only one date by one day must still create a new poll,
        # proving both the start- and end-date columns are part of the filter
        # (not just one of them).
        world: HolyroodWorld = seed_holyrood_world(db)
        add_poll_with_rows(
            db,
            map_id=world.map_id,
            pollster_identifier="survation_holyrood",
            pollster_name="Survation (Holyrood)",
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            national={world.party_ids["Labour"]: 29.0},
        )
        poll = _poll(
            fieldwork_start=fieldwork_start,
            fieldwork_end=fieldwork_end,
            party_percentages={"Labour": 30.0},
        )

        counts = commit_polls(db, [poll], map_name=world.map_name)

        assert counts == _counts(created=1)
        assert len(db.get_polls_for_map(world.map_id)) == 2

    def test_matching_poll_on_a_different_map_is_not_treated_as_existing(
        self, db: Database
    ) -> None:
        # The existing-poll match also filters on map_id; a matching pollster
        # with matching dates but seeded on a *different* map must not be
        # treated as existing when committing into world.map_name.
        world: HolyroodWorld = seed_holyrood_world(db)
        other_map = db.add_map(
            "Scottish Parliament Constituencies 2021", parliament="holyrood"
        )
        add_poll_with_rows(
            db,
            map_id=other_map.id,
            pollster_identifier="survation_holyrood",
            pollster_name="Survation (Holyrood)",
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            national={world.party_ids["Labour"]: 29.0},
        )
        poll = _poll(
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            party_percentages={"Labour": 30.0},
        )

        counts = commit_polls(db, [poll], map_name=world.map_name)

        assert counts == _counts(created=1)
        assert len(db.get_polls_for_map(world.map_id)) == 1
        assert len(db.get_polls_for_map(other_map.id)) == 1

    def test_same_dates_but_a_different_pollster_is_not_treated_as_existing(
        self, db: Database
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        add_poll_with_rows(
            db,
            map_id=world.map_id,
            pollster_identifier="survation_holyrood",
            pollster_name="Survation (Holyrood)",
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            national={world.party_ids["Labour"]: 29.0},
        )
        poll = _poll(
            pollster_name="Panelbase",
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            party_percentages={"Labour": 30.0},
        )

        counts = commit_polls(db, [poll], map_name=world.map_name)

        assert counts == _counts(created=1)
        assert len(db.get_polls_for_map(world.map_id)) == 2
        assert db.get_pollster_by_identifier("panelbase_holyrood") is not None

    def test_unknown_party_is_counted_and_warned(
        self, db: Database, capsys: pytest.CaptureFixture[str]
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        poll = _poll(party_percentages={"Labour": 30.0, "Workers Party": 4.0})

        counts = commit_polls(db, [poll], map_name=world.map_name)

        assert counts == _counts(created=1, unknown_parties=1)
        out = capsys.readouterr().out.splitlines()
        assert "  WARNING: party not found in DB: 'Workers Party'" in out
        rows = db.get_rows_for_poll(db.get_polls_for_map(world.map_id)[0].id)
        assert len(rows) == 1
        assert rows[0].party_id == world.party_ids["Labour"]

    def test_poll_with_only_unknown_parties_is_not_inserted(self, db: Database) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        poll = _poll(party_percentages={"Workers Party": 4.0, "TUSC": 1.0})

        counts = commit_polls(db, [poll], map_name=world.map_name)

        assert counts == _counts(unknown_parties=2)
        assert db.get_polls_for_map(world.map_id) == []
        # A pollster is only created along with its first poll.
        assert db.get_all_pollsters() == []

    def test_dry_run_counts_created_without_writing(
        self, db: Database, capsys: pytest.CaptureFixture[str]
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        poll = _poll(
            fieldwork_start=date(2026, 3, 1),
            fieldwork_end=date(2026, 3, 3),
            sample_size=1500,
            party_percentages={"Labour": 30.0},
        )

        counts = commit_polls(db, [poll], map_name=world.map_name, dry_run=True)

        assert counts == _counts(created=1)
        assert db.get_all_pollsters() == []
        assert db.get_polls_for_map(world.map_id) == []
        out = capsys.readouterr().out.splitlines()
        assert "  2026-03-01 to 2026-03-03 Survation, sample 1,500: Labour 30" in out

    def test_dry_run_compares_against_the_stored_polls(self, db: Database) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        _store(db, world, {"Labour": 29.0})

        counts = commit_polls(db, [_poll()], map_name=world.map_name, dry_run=True)

        assert counts == _counts(skipped=1)


# ── refreshing stored polls ──────────────────────────────────────────────────

PAGE_URL = "https://en.wikipedia.org/wiki/This_Page"
OTHER_URL = "https://en.wikipedia.org/wiki/Another_Page"


def _counts(**changed: int) -> dict[str, int]:
    """The counts commit_polls returns: zero except those given."""
    names = ("created", "updated", "removed", "skipped", "unknown_parties")
    return dict.fromkeys(names, 0) | changed


def _store(
    db: Database,
    world: HolyroodWorld,
    figures: dict[str, float],
    *,
    sample_size: int | None = 1000,
    source_url: str | None = PAGE_URL,
    pollster_identifier: str = "survation_holyrood",
    fieldwork_end: date = date(2026, 3, 3),
) -> int:
    """Store a poll with the pollster and dates of ``_poll()``; return its id."""
    return add_poll_with_rows(
        db,
        map_id=world.map_id,
        pollster_identifier=pollster_identifier,
        fieldwork_end=fieldwork_end,
        national={world.party_ids[party]: pct for party, pct in figures.items()},
        sample_size=sample_size,
        source_url=source_url,
    ).id


def _dump(db: Database) -> list[str]:
    """Every row in the database, as SQL."""
    with sqlite3.connect(db.config.database_path) as conn:
        return list(conn.iterdump())


def _stored_figures(db: Database, world: HolyroodWorld, poll_id: int) -> list[object]:
    """A stored poll's sample size, then its (party, percentage) rows, sorted."""
    poll = db.get_poll(poll_id)
    assert poll is not None
    names = {party_id: name for name, party_id in world.party_ids.items()}
    rows = db.get_rows_for_poll(poll_id)
    return [
        poll.sample_size,
        *sorted((names[row.party_id], row.percentage) for row in rows),
    ]


class TestRefreshPolls:
    """commit_polls with ``refresh`` and ``remove_unlisted``."""

    @pytest.fixture()
    def world(self, db: Database) -> HolyroodWorld:
        return seed_holyrood_world(db)

    @staticmethod
    def _commit(
        db: Database,
        world: HolyroodWorld,
        polls: list[ParsedScottishPoll],
        *,
        ballot: str = BALLOT_CONSTITUENCY,
        dry_run: bool = False,
        refresh: bool = False,
        remove_unlisted: bool = False,
    ) -> dict[str, int]:
        return commit_polls(
            db,
            polls,
            map_name=world.map_name,
            source_url=PAGE_URL,
            ballot=ballot,
            dry_run=dry_run,
            refresh=refresh,
            remove_unlisted=remove_unlisted,
        )

    def test_changed_figures_replace_every_row_and_keep_the_id(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        poll_id = _store(db, world, {"Labour": 20.0, "Conservative": 11.0})
        page = _poll(party_percentages={"Labour": 21.0, "Reform UK": 15.0})

        counts = self._commit(db, world, [page], refresh=True)

        assert counts == _counts(updated=1)
        assert [poll.id for poll in db.get_polls_for_map(world.map_id)] == [poll_id]
        assert _stored_figures(db, world, poll_id) == [
            1000,
            ("Labour", 21.0),
            ("Reform UK", 15.0),
        ]
        with db.session() as session:
            assert len(session.scalars(select(PollRow)).all()) == 2

    def test_a_party_stored_twice_counts_as_changed(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        poll_id = _store(db, world, {"Labour": 30.0})
        db.add_poll_row(poll_id, world.party_ids["Labour"], 30.0)

        assert self._commit(db, world, [_poll()], refresh=True) == _counts(updated=1)
        assert "Labour 30 and 30 -> 30" in capsys.readouterr().out
        assert _stored_figures(db, world, poll_id) == [1000, ("Labour", 30.0)]

    def test_without_refresh_a_differing_poll_is_listed_but_left_alone(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _store(db, world, {"Labour": 20.0}, sample_size=None)
        _store(
            db,
            world,
            {"Labour": 30.0},
            sample_size=None,
            fieldwork_end=date(2026, 2, 3),
        )
        before = _dump(db)
        sample_only = _poll(
            fieldwork_start=date(2026, 2, 1), fieldwork_end=date(2026, 2, 3)
        )

        counts = self._commit(db, world, [_poll(), sample_only])

        assert counts == _counts(skipped=2)
        assert _dump(db) == before
        out = capsys.readouterr().out.splitlines()
        assert "Changed figures (not updated without --refresh): 1" in out
        assert "Changed sample size only (not updated without --refresh): 1" in out

    @pytest.mark.parametrize(
        ("stored", "page", "expected"),
        [(None, 1000, 1000), (900, 1000, 1000), (900, None, 900)],
        ids=["filled", "corrected", "kept_when_the_page_has_none"],
    )
    def test_sample_size(
        self,
        db: Database,
        world: HolyroodWorld,
        stored: int | None,
        page: int | None,
        expected: int,
    ) -> None:
        poll_id = _store(db, world, {"Labour": 30.0}, sample_size=stored)
        rows_before = [row.id for row in db.get_rows_for_poll(poll_id)]

        counts = self._commit(db, world, [_poll(sample_size=page)], refresh=True)

        changed = stored != expected
        assert counts == _counts(updated=int(changed), skipped=int(not changed))
        assert _stored_figures(db, world, poll_id) == [expected, ("Labour", 30.0)]
        assert [row.id for row in db.get_rows_for_poll(poll_id)] == rows_before

    def test_a_sample_size_is_kept_when_only_the_figures_change(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        poll_id = _store(db, world, {"Labour": 20.0}, sample_size=900)

        self._commit(db, world, [_poll(sample_size=None)], refresh=True)

        assert _stored_figures(db, world, poll_id) == [900, ("Labour", 30.0)]

    def test_an_unlisted_poll_is_only_listed_by_default(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _store(db, world, {"Labour": 30.0})
        gone = _store(db, world, {"Labour": 25.0}, fieldwork_end=date(2026, 2, 3))

        counts = self._commit(db, world, [_poll()], refresh=True)

        assert counts == _counts(skipped=1)
        assert db.get_poll(gone) is not None
        out = capsys.readouterr().out
        assert (
            "Stored but no longer on the page (not removed without"
            " --remove-unlisted): 1\n"
            f"  #{gone} 2026-02-01 to 2026-02-03 survation_holyrood" in out
        )

    def test_an_unlisted_poll_is_removed_with_its_rows_when_asked(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        kept = _store(db, world, {"Labour": 29.0})
        gone = _store(db, world, {"Labour": 25.0}, fieldwork_end=date(2026, 2, 3))

        counts = self._commit(db, world, [_poll()], remove_unlisted=True)

        # Removing does not imply refreshing.
        assert counts == _counts(removed=1, skipped=1)
        assert _stored_figures(db, world, kept) == [1000, ("Labour", 29.0)]
        assert db.get_poll(gone) is None
        assert not db.get_rows_for_poll(gone)
        assert f"  #{gone} " in capsys.readouterr().out

    def test_removal_is_refused_when_the_page_gives_no_polls(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _store(db, world, {"Labour": 30.0})
        before = _dump(db)

        with pytest.raises(RemovalRefusedError, match="the page gave no polls"):
            self._commit(db, world, [], remove_unlisted=True)
        assert _dump(db) == before

        capsys.readouterr()
        counts = self._commit(db, world, [], dry_run=True, remove_unlisted=True)

        assert counts == _counts()
        assert _dump(db) == before
        assert (
            "REMOVAL WOULD BE REFUSED, and nothing written: the page gave no polls"
            in capsys.readouterr().out
        )

    @staticmethod
    def _store_series(
        db: Database, world: HolyroodWorld, *, listed: int, unlisted: int
    ) -> list[ParsedScottishPoll]:
        """Store polls a day apart; return the page rows for the ``listed`` ones."""
        page = []
        for number in range(listed + unlisted):
            end = date(2025, 1, 3) + timedelta(days=number)
            _store(db, world, {"Labour": 30.0}, fieldwork_end=end)
            if number < listed:
                start = end - timedelta(days=2)
                page.append(_poll(fieldwork_start=start, fieldwork_end=end))
        return page

    @pytest.mark.parametrize(
        ("listed", "unlisted"),
        [(1, 3), (36, 4), (45, 5)],
        ids=["three_of_four", "four_of_forty", "five_of_fifty"],
    )
    def test_removal_up_to_either_limit_goes_ahead(
        self, db: Database, world: HolyroodWorld, listed: int, unlisted: int
    ) -> None:
        page = self._store_series(db, world, listed=listed, unlisted=unlisted)

        counts = self._commit(db, world, page, remove_unlisted=True)

        assert counts == _counts(removed=unlisted, skipped=listed)
        assert len(db.get_polls_for_map(world.map_id)) == listed

    @pytest.mark.parametrize(
        ("listed", "unlisted", "reason"),
        [
            (0, 1, "the page lists none of the polls stored from it (1)"),
            (1, 4, "it would delete 4 of the 5 polls stored from the page"),
            (35, 4, "it would delete 4 of the 39 polls stored from the page"),
        ],
        ids=["none_listed", "four_of_five", "four_of_thirty_nine"],
    )
    def test_removal_past_the_limits_is_refused_and_nothing_is_written(
        self,
        db: Database,
        world: HolyroodWorld,
        capsys: pytest.CaptureFixture[str],
        listed: int,
        unlisted: int,
        reason: str,
    ) -> None:
        page = self._store_series(db, world, listed=listed, unlisted=unlisted)
        # The same run would also store a new poll and refresh the listed ones.
        for poll in page:
            poll.party_percentages["Labour"] = 31.0
        page.append(_poll(pollster_name="Panelbase"))
        # Polls of the other ballot, another page or another map don't dilute the
        # share, nor count as listed.
        labour = {"Labour": 30.0}
        other_map = db.add_map("Another Map", parliament="holyrood")
        for day in range(1, 4):
            end = date(2024, 2, day)
            _store(db, world, labour, source_url=OTHER_URL, fieldwork_end=end)
            _store(
                db,
                world,
                labour,
                pollster_identifier="survation_holyrood_list",
                fieldwork_end=end,
            )
            add_poll_with_rows(
                db,
                map_id=other_map.id,
                pollster_identifier="survation_holyrood",
                fieldwork_end=end,
                national={world.party_ids["Labour"]: 30.0},
                source_url=PAGE_URL,
            )
        before = _dump(db)

        with pytest.raises(RemovalRefusedError, match=re.escape(reason)) as caught:
            self._commit(db, world, page, refresh=True, remove_unlisted=True)

        assert _dump(db) == before
        assert str(caught.value).startswith("Refused, nothing written: ")
        assert f"Check that {PAGE_URL} still covers the same election" in str(
            caught.value
        )

        capsys.readouterr()
        counts = self._commit(
            db, world, page, dry_run=True, refresh=True, remove_unlisted=True
        )

        assert counts == _counts(skipped=listed)
        assert _dump(db) == before
        out = capsys.readouterr().out
        assert f"Stored but no longer on the page: {unlisted}\n" in out
        assert f"REMOVAL WOULD BE REFUSED, and nothing written: {reason}" in out

    def test_without_the_removal_option_nothing_is_refused(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._store_series(db, world, listed=0, unlisted=5)

        assert self._commit(db, world, [_poll()], refresh=True) == _counts(created=1)
        assert "REFUSED" not in capsys.readouterr().out

    def test_removal_with_nothing_stored_from_the_page_is_not_refused(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        _store(
            db,
            world,
            {"Labour": 30.0},
            source_url=OTHER_URL,
            fieldwork_end=date(2026, 2, 3),
        )

        counts = self._commit(db, world, [_poll()], remove_unlisted=True)

        assert counts == _counts(created=1)

    @pytest.mark.parametrize(
        "figures",
        [{"Labour": 20.0}, {"Workers Party": 4.0}],
        ids=["same_figures", "only_an_unknown_party"],
    )
    def test_a_poll_from_another_page_with_nothing_to_change_shows_only_its_source(
        self,
        db: Database,
        world: HolyroodWorld,
        capsys: pytest.CaptureFixture[str],
        figures: dict[str, float],
    ) -> None:
        poll_id = _store(db, world, {"Labour": 20.0}, source_url=OTHER_URL)

        self._commit(db, world, [_poll(party_percentages=figures)])

        assert (
            f"  #{poll_id} 2026-03-01 to 2026-03-03 Survation: stored from {OTHER_URL}"
        ) in capsys.readouterr().out.splitlines()

    @pytest.mark.parametrize("source_url", [OTHER_URL, None])
    def test_polls_from_another_page_are_never_touched(
        self,
        db: Database,
        world: HolyroodWorld,
        capsys: pytest.CaptureFixture[str],
        source_url: str | None,
    ) -> None:
        matching = _store(db, world, {"Labour": 20.0}, source_url=source_url)
        _store(
            db,
            world,
            {"Labour": 25.0},
            source_url=source_url,
            fieldwork_end=date(2026, 2, 3),
        )
        before = _dump(db)

        counts = self._commit(db, world, [_poll()], refresh=True, remove_unlisted=True)

        # The page's copy is not stored a second time either.
        assert counts == _counts(skipped=1)
        assert _dump(db) == before
        out = capsys.readouterr().out
        assert "Stored from another page, left alone: 1" in out
        source = source_url or "an unrecorded source"
        assert (
            f"  #{matching} 2026-03-01 to 2026-03-03 Survation:"
            f" stored from {source}; Labour 20 -> 30"
        ) in out.splitlines()
        assert "no longer on the page" not in out

    @pytest.mark.parametrize(
        ("ballot", "other_identifier"),
        [
            (BALLOT_CONSTITUENCY, "survation_holyrood_list"),
            (BALLOT_LIST, "survation_holyrood"),
        ],
    )
    def test_the_other_ballot_and_other_maps_are_never_touched(
        self, db: Database, world: HolyroodWorld, ballot: str, other_identifier: str
    ) -> None:
        other_ballot = _store(
            db, world, {"Labour": 20.0}, pollster_identifier=other_identifier
        )
        other_map = add_poll_with_rows(
            db,
            map_id=db.add_map("Another Map", parliament="holyrood").id,
            pollster_identifier=_pollster_identifier("Survation", ballot),
            fieldwork_end=date(2026, 3, 3),
            national={world.party_ids["Labour"]: 20.0},
            source_url=PAGE_URL,
        ).id

        counts = self._commit(
            db, world, [_poll()], ballot=ballot, refresh=True, remove_unlisted=True
        )

        assert counts == _counts(created=1)
        for poll_id in (other_ballot, other_map):
            assert _stored_figures(db, world, poll_id) == [1000, ("Labour", 20.0)]

    def test_a_failure_part_way_changes_nothing(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        _store(db, world, {"Labour": 20.0})
        _store(db, world, {"Labour": 25.0}, fieldwork_end=date(2026, 2, 3))
        before = _dump(db)
        # The update, the removal, a new pollster and its poll are all written
        # before the last poll fails on its reversed fieldwork dates.
        polls = [
            _poll(),
            _poll(pollster_name="Panelbase"),
            _poll(pollster_name="YouGov", fieldwork_start=date(2026, 3, 9)),
        ]

        with pytest.raises(ValueError, match="fieldwork"):
            self._commit(db, world, polls, refresh=True, remove_unlisted=True)

        assert _dump(db) == before

    def test_a_dry_run_shows_each_kind_and_writes_nothing(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def day(number: int) -> date:
            return date(2026, 3, number)

        figures = _store(
            db,
            world,
            {"Labour": 20.0, "Conservative": 11.0},
            sample_size=None,
            fieldwork_end=day(10),
        )
        sample = _store(
            db, world, {"Labour": 30.0}, sample_size=None, fieldwork_end=day(11)
        )
        _store(db, world, {"Labour": 30.0}, fieldwork_end=day(12))
        gone = _store(db, world, {"Labour": 25.0}, fieldwork_end=day(13))
        before = _dump(db)

        def on_page(end: int, pollster_name: str = "Survation") -> ParsedScottishPoll:
            return _poll(
                pollster_name=pollster_name,
                fieldwork_start=day(end - 2),
                fieldwork_end=day(end),
            )

        odd = on_page(10)
        odd.problems.append("shares add up to 30, outside 90 to 106")
        new = on_page(20, "Panelbase")
        new.problems.append("page gives a lead of 9, shares give 5")
        polls = [new, odd, on_page(11), on_page(12)]
        counts = self._commit(
            db, world, polls, dry_run=True, refresh=True, remove_unlisted=True
        )

        assert _dump(db) == before
        assert counts == _counts(created=1, updated=2, removed=1, skipped=1)
        assert capsys.readouterr().out.splitlines() == [
            "New polls: 1",
            "  2026-03-18 to 2026-03-20 Panelbase, sample 1,000: Labour 30",
            "    WARNING: page gives a lead of 9, shares give 5",
            "Changed figures: 1",
            (
                f"  #{figures} 2026-03-08 to 2026-03-10 Survation:"
                " Conservative 11 -> none, Labour 20 -> 30, sample none -> 1,000"
            ),
            "    WARNING: shares add up to 30, outside 90 to 106",
            "Changed sample size only: 1",
            f"  #{sample} 2026-03-09 to 2026-03-11 Survation: sample none -> 1,000",
            "Stored but no longer on the page: 1",
            (
                f"  #{gone} 2026-03-11 to 2026-03-13 survation_holyrood,"
                " sample 1,000: Labour 25"
            ),
            "Unchanged: 1",
            "Sample sizes to fill or change, in all: 2",
        ]

    def test_a_poll_with_a_parse_warning_is_still_updated(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        poll_id = _store(db, world, {"Labour": 20.0})
        [page] = parse_constituency_polls(_make_html(_TABLE_HEADER + _TABLE_ROW_ODD))
        assert page.problems == ["shares add up to 30, outside 90 to 106"]

        assert self._commit(db, world, [page], refresh=True) == _counts(updated=1)
        assert _stored_figures(db, world, poll_id) == [1000, ("Labour", 30.0)]

    def test_page_rows_sharing_a_key_do_not_overwrite_each_other(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        polls = [
            _poll(party_percentages={"Labour": 30.0}),
            _poll(party_percentages={"Labour": 33.0}),
        ]

        assert self._commit(db, world, polls) == _counts(created=1, skipped=1)
        out = capsys.readouterr().out
        assert (
            "Same pollster and dates as another row on the page, not stored: 1" in out
        )

        before = _dump(db)
        for page in (polls, polls[::-1]):
            counts = self._commit(db, world, page, refresh=True, remove_unlisted=True)
            assert counts == _counts(skipped=2)
            assert _dump(db) == before

    def test_two_stored_polls_sharing_a_key_each_follow_their_own_page_row(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        first = _store(db, world, {"Labour": 30.0})
        second = _store(db, world, {"Labour": 32.0})
        # Listed so that pairing by position alone would swap the two polls.
        polls = [
            _poll(party_percentages={"Labour": 33.0}),
            _poll(party_percentages={"Labour": 30.0}),
        ]

        assert self._commit(db, world, polls, refresh=True) == _counts(
            updated=1, skipped=1
        )
        assert _stored_figures(db, world, first) == [1000, ("Labour", 30.0)]
        assert _stored_figures(db, world, second) == [1000, ("Labour", 33.0)]

    def test_a_second_stored_copy_is_unlisted(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        wrong = _store(db, world, {"Labour": 29.0})
        right = _store(db, world, {"Labour": 30.0})

        counts = self._commit(db, world, [_poll()], refresh=True, remove_unlisted=True)

        assert counts == _counts(removed=1, skipped=1)
        assert db.get_poll(wrong) is None
        assert db.get_poll(right) is not None
        assert f"(another copy of #{right})" in capsys.readouterr().out

    def test_of_two_copies_the_one_that_agrees_entirely_is_kept(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        other = _store(db, world, {"Labour": 30.0}, sample_size=900)
        agrees = _store(db, world, {"Labour": 30.0}, sample_size=1000)
        before = _dump(db)

        assert self._commit(db, world, [_poll()], refresh=True) == _counts(skipped=1)

        assert _dump(db) == before
        out = capsys.readouterr().out
        assert f"  #{other} 2026-03-01 to 2026-03-03 survation_holyrood" in out
        assert f"(another copy of #{agrees})" in out

    def test_of_two_copies_the_one_with_the_same_figures_is_kept(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        other = _store(db, world, {"Labour": 32.0}, sample_size=1000)
        same_figures = _store(db, world, {"Labour": 30.0}, sample_size=900)

        assert self._commit(db, world, [_poll()], refresh=True) == _counts(updated=1)

        assert _stored_figures(db, world, other) == [1000, ("Labour", 32.0)]
        assert _stored_figures(db, world, same_figures) == [1000, ("Labour", 30.0)]
        out = capsys.readouterr().out
        assert f"  #{other} 2026-03-01 to 2026-03-03 survation_holyrood" in out
        assert f"(another copy of #{same_figures})" in out

    def test_repeated_page_rows_of_a_poll_from_another_page_are_not_stored(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        _store(db, world, {"Labour": 20.0}, source_url=OTHER_URL)
        before = _dump(db)
        polls = [_poll(), _poll(party_percentages={"Labour": 33.0})]

        counts = self._commit(db, world, polls, refresh=True, remove_unlisted=True)

        assert counts == _counts(skipped=2)
        assert _dump(db) == before

    def test_a_page_poll_with_no_known_party_leaves_its_stored_poll_alone(
        self, db: Database, world: HolyroodWorld, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _store(db, world, {"Labour": 20.0})
        before = _dump(db)
        page = _poll(party_percentages={"Workers Party": 4.0})

        counts = self._commit(db, world, [page], refresh=True, remove_unlisted=True)

        assert counts == _counts(unknown_parties=1)
        assert _dump(db) == before
        assert (
            "No party the database has, left alone: 1\n"
            "  2026-03-01 to 2026-03-03 Survation, sample 1,000: \n"
        ) in capsys.readouterr().out

    def test_a_page_row_with_no_known_party_does_not_block_a_usable_one(
        self, db: Database, world: HolyroodWorld
    ) -> None:
        poll_id = _store(db, world, {"Labour": 20.0})
        polls = [_poll(party_percentages={"Workers Party": 4.0}), _poll()]

        counts = self._commit(db, world, polls, refresh=True)

        assert counts == _counts(updated=1, unknown_parties=1)
        assert _stored_figures(db, world, poll_id) == [1000, ("Labour", 30.0)]


# ── main ─────────────────────────────────────────────────────────────────────


_LIST_TABLE_ROW = """
<tr>
  <td>1–3 Feb 2026</td>
  <td>Panelbase</td>
  <td>1,050</td>
  <td>19</td>
  <td>26</td>
  <td>7</td>
  <td>32</td>
  <td>11</td>
  <td>2</td>
  <td>SNP 6</td>
</tr>
"""


def _make_list_html(rows: str) -> str:
    """Wrap rows in a full regional (list) vote page structure."""
    return f"""
    <html><body>
    <div class="mw-heading mw-heading2">
      <h2 id="Regional_vote">Regional vote</h2>
    </div>
    <table class="wikitable">
      {rows}
    </table>
    </body></html>
    """


class TestMain:
    """Tests for main — the CLI entry point."""

    def test_no_polls_found_returns_early(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        html = """
        <html><body><h2>Some other section</h2><p>no table here</p></body></html>
        """
        monkeypatch.setattr(hw_import, "fetch_html", lambda url: html)

        def _no_database(*args: object, **kwargs: object) -> Database:
            raise AssertionError("Database should not be constructed")

        monkeypatch.setattr(hw_import, "Database", _no_database)
        monkeypatch.setattr(sys, "argv", ["holyrood_wikipedia_import.py"])

        main()

        out = capsys.readouterr().out.splitlines()
        assert "No polls found — check the page structure or URL" in out

    def test_list_ballot_commits_with_the_list_suffix_and_forwards_the_url(
        self,
        db: Database,
        only_the_test_database: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        requested: list[str] = []
        list_html = _make_list_html(_TABLE_HEADER + _LIST_TABLE_ROW)

        def fake_fetch_html(url: str) -> str:
            requested.append(url)
            return list_html

        monkeypatch.setattr(hw_import, "fetch_html", fake_fetch_html)
        monkeypatch.setenv("DATABASE_PATH", str(only_the_test_database))
        custom_url = "https://en.wikipedia.org/wiki/Custom_Holyrood_Page"
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "holyrood_wikipedia_import.py",
                "--ballot",
                "list",
                "--map-name",
                world.map_name,
                "--url",
                custom_url,
            ],
        )

        main()

        # --url reached fetch_html rather than main() silently falling back to
        # the module's own WIKI_URL default.
        assert requested == [custom_url]
        out = capsys.readouterr().out.splitlines()
        assert "Parsed 1 list VI polls from Wikipedia table" in out
        assert "Done: created=1 updated=0 removed=0 skipped=0 unknown_parties=0" in out
        # A non-dry-run commit must not print the dry-run-only message.
        assert "Dry-run: no data written" not in out
        pollster = db.get_pollster_by_identifier("panelbase_holyrood_list")
        assert pollster is not None
        assert pollster.name == "Panelbase (Holyrood list)"
        polls = db.get_polls_by_pollster(pollster.id)
        assert len(polls) == 1
        # --url also reaches commit_polls' source_url, not just fetch_html.
        assert polls[0].source_url == custom_url

    def test_dry_run_message(
        self,
        db: Database,
        only_the_test_database: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC)
        monkeypatch.setattr(hw_import, "fetch_html", lambda url: html)
        monkeypatch.setenv("DATABASE_PATH", str(only_the_test_database))
        monkeypatch.setattr(
            sys,
            "argv",
            ["holyrood_wikipedia_import.py", "--dry-run", "--map-name", world.map_name],
        )

        main()

        out = capsys.readouterr().out.splitlines()
        assert "Dry-run: no data written" in out
        assert db.get_all_pollsters() == []

    def test_map_name_flag_reaches_commit_polls(
        self,
        db: Database,
        only_the_test_database: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        seed_holyrood_world(db)
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC)
        monkeypatch.setattr(hw_import, "fetch_html", lambda url: html)
        monkeypatch.setenv("DATABASE_PATH", str(only_the_test_database))
        monkeypatch.setattr(
            sys,
            "argv",
            ["holyrood_wikipedia_import.py", "--map-name", "Not The Seeded Map"],
        )

        with pytest.raises(
            ValueError, match=re.escape("Map not found: 'Not The Seeded Map'")
        ):
            main()

    def test_refresh_and_removal_flags_reach_commit_polls(
        self,
        db: Database,
        only_the_test_database: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        changed = _store(
            db,
            world,
            {"Labour": 20.0},
            source_url=hw_import.WIKI_URL,
            pollster_identifier="savanta_holyrood",
            fieldwork_end=date(2026, 2, 3),
        )
        gone = _store(db, world, {"Labour": 20.0}, source_url=hw_import.WIKI_URL)
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC)
        monkeypatch.setattr(hw_import, "fetch_html", lambda url: html)
        monkeypatch.setenv("DATABASE_PATH", str(only_the_test_database))
        args = ["x.py", "--map-name", world.map_name, "--refresh", "--remove-unlisted"]

        before = _dump(db)
        monkeypatch.setattr(sys, "argv", [*args, "--dry-run"])
        main()
        out = capsys.readouterr().out
        assert "Would be: created=0 updated=1 removed=1 skipped=0" in out
        assert _dump(db) == before

        monkeypatch.setattr(sys, "argv", args)
        main()
        out = capsys.readouterr().out
        assert "Done: created=0 updated=1 removed=1 skipped=0" in out
        poll = db.get_poll(changed)
        assert poll is not None
        assert poll.sample_size == 1054
        assert db.get_poll(gone) is None

    def test_a_refused_removal_exits_with_the_reason_but_a_dry_run_succeeds(
        self,
        db: Database,
        only_the_test_database: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        world: HolyroodWorld = seed_holyrood_world(db)
        _store(db, world, {"Labour": 20.0}, source_url=hw_import.WIKI_URL)
        html = _make_html(_TABLE_HEADER + _TABLE_ROW_BASIC)
        monkeypatch.setattr(hw_import, "fetch_html", lambda url: html)
        monkeypatch.setenv("DATABASE_PATH", str(only_the_test_database))
        args = ["x.py", "--map-name", world.map_name, "--remove-unlisted"]
        before = _dump(db)

        monkeypatch.setattr(sys, "argv", args)
        with pytest.raises(SystemExit, match="Refused, nothing written: the page"):
            main()
        assert "Done:" not in capsys.readouterr().out

        monkeypatch.setattr(sys, "argv", [*args, "--dry-run"])
        main()
        out = capsys.readouterr().out
        assert "REMOVAL WOULD BE REFUSED" in out
        assert "Would be: created=0 updated=0 removed=0 skipped=0" in out
        assert _dump(db) == before

    def test_removal_fails_when_the_page_gives_no_polls(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        reason = "nothing written: the page gave no polls"
        monkeypatch.setattr(hw_import, "fetch_html", lambda url: "<html></html>")
        monkeypatch.setattr(sys, "argv", ["x.py", "--remove-unlisted"])

        with pytest.raises(SystemExit, match=f"Refused, {reason}"):
            main()

        # A dry run succeeds, so the console's preview goes on to the list table.
        capsys.readouterr()
        monkeypatch.setattr(sys, "argv", ["x.py", "--remove-unlisted", "--dry-run"])
        main()
        assert f"REMOVAL WOULD BE REFUSED, and {reason}" in capsys.readouterr().out
