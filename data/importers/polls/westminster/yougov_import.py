#!/usr/bin/env python3
"""Import a YouGov poll directly from a PDF URL.

Default source:
https://d3nkl3psvxxpe9.cloudfront.net/documents/VotingIntention_MRP_Results_260209_w.pdf

This module can be used from CLI and from the local web server.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from tempfile import NamedTemporaryFile
from typing import Literal
from urllib.request import urlopen

from pydantic import BaseModel, Field
from pypdf import PdfReader
from sqlalchemy import select

from core.db import Database
from core.schema import Poll, PollRow, Pollster
from importers.polls.bases import (
    ParsedBase,
    PlannedPollBase,
    make_base,
    plan_poll_bases,
    region_refs,
    replace_poll_bases,
)
from importers.polls.sanity import check_national_total, regional_alignment_problem
from importers.polls.types import PollImportResult

DEFAULT_PDF_URL = (
    "https://d3nkl3psvxxpe9.cloudfront.net/documents/"
    "VotingIntention_MRP_Results_260209_w.pdf"
)
DEFAULT_MAP_NAME = "UK Constituencies post 2022"
DEFAULT_POLLSTER_IDENTIFIER = "yougov"

PARTY_NAME_MAP = {
    "Con": "Conservative",
    "Conservative": "Conservative",
    "Lab": "Labour",
    "Labour": "Labour",
    "Lib Dem": "Liberal Democrats",
    "Liberal Democrat": "Liberal Democrats",
    "Liberal Democrats": "Liberal Democrats",
    "SNP": "Scottish National Party",
    "Scottish National Party": "Scottish National Party",
    "Scottish National Party (SNP)": "Scottish National Party",
    "Plaid Cymru": "Plaid Cymru",
    "Reform UK": "Reform UK",
    "Green": "Green",
    "Your Party": "Other",
    "Restore Britain": "Other",
    "Other": "Other",
}

MACRO_TO_INTERNAL_REGIONS = {
    "North": [
        "North East England",
        "North West England",
        "Yorkshire and The Humber",
    ],
    "Midlands": ["East Midlands", "West Midlands"],
    "London": ["London"],
    "Rest of South": ["East of England", "South East England", "South West England"],
    "Wales": ["Wales"],
    "Scotland": ["Scotland"],
}


class ParsedPoll(BaseModel):
    """Parsed poll data extracted from a YouGov PDF.

    ``bases`` holds the "Weighted Sample"/"Unweighted Sample" rows for the
    Total column and each macro region. YouGov prints only these all-adult
    bases (its headline shares are MRP projections, with don't-knows
    removed), so every base is labelled ``all_adults``. ``party_percentages``
    is page 1's current total for Great Britain.
    """

    sample_size: int = Field(gt=0)
    fieldwork_start: date
    fieldwork_end: date
    party_macro_percentages: dict[str, dict[str, float]]
    party_percentages: dict[str, float] = Field(default_factory=dict)
    bases: list[ParsedBase] = Field(default_factory=list)


class PlannedPollRow(BaseModel):
    """A single poll row planned for DB insertion.

    A national row has ``region_id`` None and ``macro_region`` "National".
    """

    party_id: int
    party_name: str
    macro_region: str
    region_id: int | None
    region_name: str
    percentage: float = Field(ge=0, le=100)


class ImportPlan(BaseModel):
    """Full import plan for a YouGov poll: pollster, poll, and rows."""

    pollster_identifier: str
    pollster_name: str
    pollster_id: int | None
    pollster_exists: bool
    regions_mapping: str
    map_id: int
    map_name: str
    source_url: str
    parsed: ParsedPoll
    poll_id: int | None
    poll_exists: bool
    rows: list[PlannedPollRow]
    bases: list[PlannedPollBase] = Field(default_factory=list)


def normalize_name(value: str) -> str:
    """Normalise a region or party name for case-insensitive lookup.

    Strips leading/trailing whitespace, collapses internal whitespace to single
    spaces, and lowercases the result.

    Args:
        value: Raw name string to normalise.

    Returns:
        Lowercased, whitespace-normalised version of the input.
    """
    return " ".join(value.strip().split()).lower()


def parse_fieldwork(value: str) -> tuple[date, date]:
    """Parse a fieldwork date-range string into a start and end date.

    Handles two common YouGov formats:
    - Same-month range: ``"3-7 February 2025"``
    - Cross-month range: ``"28 January - 3 February 2025"``

    En-dashes (``–``) are normalised to hyphens before matching.  The start
    year is derived from the end year; if the start month is later than the end
    month the start year is decremented by one to handle year boundaries.

    Args:
        value: Raw fieldwork string as extracted from the PDF, e.g.
            ``"Fieldwork: 3–7 February 2025"``.

    Returns:
        A ``(fieldwork_start, fieldwork_end)`` tuple of :class:`datetime.date`
        objects.

    Raises:
        ValueError: If the string does not match either supported pattern, or
            if a month name cannot be resolved.
    """
    normalized_value = re.sub(r"\s+", " ", value.strip().replace("–", "-"))

    cross_month_pattern = re.compile(
        r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s*-\s*(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})"
    )
    single_month_pattern = re.compile(
        r"(\d{1,2})(?:st|nd|rd|th)?\s*-\s*(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})"
    )

    match = cross_month_pattern.search(normalized_value)
    if match:
        day_start = int(match.group(1))
        month_start_name = match.group(2)
        day_end = int(match.group(3))
        month_end_name = match.group(4)
        year_end = int(match.group(5))
    else:
        match = single_month_pattern.search(normalized_value)
        if not match:
            raise ValueError(f"Could not parse fieldwork string: {value!r}")
        day_start = int(match.group(1))
        day_end = int(match.group(2))
        month_start_name = match.group(3)
        month_end_name = match.group(3)
        year_end = int(match.group(4))

    month_map = {
        "january": 1,
        "february": 2,
        "march": 3,
        "april": 4,
        "may": 5,
        "june": 6,
        "july": 7,
        "august": 8,
        "september": 9,
        "october": 10,
        "november": 11,
        "december": 12,
    }
    month_end = month_map.get(month_end_name.lower())
    if month_end is None:
        raise ValueError(f"Unknown month name in fieldwork string: {month_end_name!r}")

    month_start = month_map.get(month_start_name.lower())
    if month_start is None:
        raise ValueError(
            f"Unknown month name in fieldwork string: {month_start_name!r}"
        )

    year_start = year_end
    if month_start > month_end:
        year_start = year_end - 1

    return date(year_start, month_start, day_start), date(year_end, month_end, day_end)


def extract_pdf_text(pdf_url: str) -> str:
    """Download a PDF from ``pdf_url`` and return its full extracted text.

    The PDF is written to a temporary file so that :class:`pypdf.PdfReader`
    can read it by path.  Text from all pages is joined with newlines.

    Args:
        pdf_url: Fully-qualified HTTP/HTTPS URL of the YouGov PDF document.

    Returns:
        Concatenated text content of all pages in the PDF.

    Raises:
        urllib.error.URLError: If the PDF cannot be fetched.
        pypdf.errors.PdfReadError: If the file is not a valid PDF.
    """
    with urlopen(pdf_url, timeout=60) as response:
        payload = response.read()

    with NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(payload)
        tmp.flush()
        reader = PdfReader(tmp.name)
        return "\n".join((page.extract_text() or "") for page in reader.pages)


_OLD_FORMAT_REGIONAL_INDICES = {
    "Wales": -6,
    "Scotland": -5,
    "North": -4,
    "Midlands": -3,
    "London": -2,
    "Rest of South": -1,
}

_ENGLAND_REGION_ORDER = ["North", "Midlands", "London", "Rest of South"]
_COUNTRY_COLUMNS = ["England", "Wales", "Scotland"]

# Separate regional tables may include country columns or England regions only.
_REGION_TABLE_HEADER = re.compile(
    r"(?P<routine>Routine\s+)?(?P<countries>England\s+Wales\s+Scotland\s+)?"
    r"North\s+Midlands\s+London\s+Rest of\s*South"
)
_PERCENT_ROW = re.compile(r"^[ \t]*%(?:[ \t]+%)+[ \t]*$", re.MULTILINE)
_LABELLED_ROW = re.compile(r"(\D+?)\s+(-?\d+(?:\s+-?\d+)*)")
_INTEGER_ROW = re.compile(r"-?\d+(?:\s+-?\d+)*")
_SECOND_QUESTION_PREFIX = "If there were a general election"


def _combined_headline_values(line: str, label: str) -> list[int]:
    """Read complete integer cells without discarding malformed percentages."""
    cells = line[len(label) :].strip()
    if _INTEGER_ROW.fullmatch(cells) is None:
        raise ValueError(f"Invalid percentage cells in combined headline row: {label}")
    return [int(cell) for cell in cells.split()]


def _parse_old_format_rows(
    lines: list[str],
    row_labels: list[str],
) -> dict[str, dict[str, float]]:
    """Parse regional vote shares from labelled combined cross-tab rows.

    In a combined cross-tab each party row contains integer percentages;
    the last six values correspond to the six macro regions in the order defined
    by ``_OLD_FORMAT_REGIONAL_INDICES`` (Wales, Scotland, North, Midlands,
    London, Rest of South).

    Args:
        lines: Stripped, non-empty lines from the Westminster VI section.
        row_labels: Party label strings to match against line prefixes, sorted
            longest-first to avoid partial matches.

    Returns:
        Mapping of canonical party name to a dict of macro-region name →
        vote-share percentage (as a float), summed over labels that share a
        party.  Parties whose row contains fewer than six numbers are silently
        skipped.

    Raises:
        ValueError: If a label has two rows.
    """
    result: dict[str, dict[str, float]] = {}
    seen: set[str] = set()
    for line in lines:
        matched_label = None
        for label in row_labels:
            if line.startswith(f"{label} "):
                matched_label = label
                break
        if matched_label is None:
            continue
        values = _combined_headline_values(line, matched_label)
        if len(values) < 6:
            continue
        if matched_label in seen:
            raise ValueError(f"Duplicate headline row: {matched_label}")
        seen.add(matched_label)
        _add_shares(
            result,
            PARTY_NAME_MAP[matched_label],
            {
                region: float(values[index])
                for region, index in _OLD_FORMAT_REGIONAL_INDICES.items()
            },
        )
    return result


def _add_shares(
    result: dict[str, dict[str, float]], party_name: str, shares: Mapping[str, float]
) -> None:
    """Add a row's regional shares to its party's, as several labels can share one."""
    by_region = result.setdefault(party_name, {})
    for region, share in shares.items():
        by_region[region] = by_region.get(region, 0.0) + share


def _validate_combined_headline_rows(
    lines: list[str],
    current_columns: int | None,
) -> None:
    """Check every labelled row, including unmapped parties, before parsing.

    The full regional suffix occupies seven columns. An optional percentage
    header counts current columns; headline rows may also lead with one
    previous-poll total, but must all use the same width.
    """
    row_labels = sorted(PARTY_NAME_MAP, key=len, reverse=True)
    widths: set[int] = set()
    for line in lines:
        label = next(
            (label for label in row_labels if line.startswith(f"{label} ")),
            None,
        )
        if label is None:
            match = _LABELLED_ROW.match(line)
            if match is None:
                continue
            label = match.group(1)
        widths.add(len(_combined_headline_values(line, label)))
    if not widths:
        raise ValueError("No headline rows found in combined-format PDF")
    if len(widths) != 1:
        raise ValueError(
            f"Combined headline rows have inconsistent widths: {sorted(widths)}",
        )
    width = next(iter(widths))
    regional_columns = len(_COUNTRY_COLUMNS) + len(_ENGLAND_REGION_ORDER)
    if width < regional_columns:
        raise ValueError(f"Combined headline rows have only {width} columns")
    if current_columns is not None:
        if current_columns < regional_columns:
            raise ValueError(
                f"Combined percentage header has only {current_columns} columns",
            )
        if width not in (current_columns, current_columns + 1):
            raise ValueError(
                f"Combined headline rows have {width} columns, but percentage "
                f"header has {current_columns}",
            )


def _parse_split_headline_rows(lines: list[str]) -> list[tuple[str, list[int]]]:
    """Read contiguous headline blocks, checking repeated pages keep row order.

    Sample-size metadata also matches the labelled integer-row pattern. Only
    the first block and blocks following a repeated Westminster heading count
    as party rows; a non-row line closes each block.
    """
    blocks: list[list[tuple[str, list[int]]]] = []
    block: list[tuple[str, list[int]]] = []
    awaiting_rows = True
    for line in lines:
        if line == "Westminster Voting Intention":
            if block:
                blocks.append(block)
                block = []
            awaiting_rows = True
            continue
        match = _LABELLED_ROW.fullmatch(line)
        if match is not None and (block or awaiting_rows):
            block.append((match.group(1), [int(v) for v in match.group(2).split()]))
            awaiting_rows = False
        elif block:
            blocks.append(block)
            block = []
    if block:
        blocks.append(block)
    if not blocks:
        raise ValueError("No MRP headline rows found in new-format PDF")

    labels = [label for label, _ in blocks[0]]
    for candidate in blocks:
        candidate_labels = [label for label, _ in candidate]
        if len(set(candidate_labels)) != len(candidate_labels):
            raise ValueError("Duplicate party labels in MRP headline block")
        if candidate_labels != labels:
            raise ValueError("Repeated MRP headline block has different party order")
        widths = {len(values) for _, values in candidate}
        if len(widths) != 1:
            raise ValueError("MRP headline block has inconsistent row widths")
    return blocks[0]


def _region_table_columns(header_match: re.Match[str]) -> list[str]:
    """Name the region table's columns from its ``_REGION_TABLE_HEADER`` match.

    A named ``Routine`` demographic column can lead, then optionally England,
    Wales and Scotland, then the four England regions.
    """
    return (
        (["Routine"] if header_match.group("routine") is not None else [])
        + (_COUNTRY_COLUMNS if header_match.group("countries") is not None else [])
        + _ENGLAND_REGION_ORDER
    )


def _parse_new_format(
    section: str,
    lines: list[str],
    page_one_header: str,
    *,
    is_table_after_section: bool = False,
) -> dict[str, dict[str, float]]:
    """Parse regional vote shares from a separate unlabelled regional table.

    The split layout puts the regional figures in an unlabelled table inside
    the ``"Region in England"`` block, after a ``"% % ..."`` header row. The
    table has one row per MRP headline row, in the same order, so its rows are
    paired with the headline labels by position. Every headline row counts
    towards that order, including any party outside ``PARTY_NAME_MAP``, which is
    then dropped. Labels mapped to the same party are added together.

    The table comes in two shapes:

    - **Seven columns** — England, Wales, Scotland and
      the four England regions. Every region is read from the table.
    - **Four columns** — the four England regions only. Wales and
      Scotland are then the last two values of each party's page-1 headline
      row, which is only trusted when the page-1 column header ends in the
      country columns.

    A named ``Routine`` demographic column can precede the geographic
    columns. It counts towards the expected width but is not a region.

    Args:
        section: Raw text of the Westminster VI section of the PDF.
        lines: Stripped, non-empty lines from ``section``.
        page_one_header: PDF text before the section, holding the page-1
            column header.
        is_table_after_section: The region table follows the section (passed as
            *section*: the text from the section start to the table), and the
            section's *lines* end where the second question begins.

    Returns:
        Mapping of canonical party name to a dict of macro-region name →
        vote-share percentage (as a float).

    Raises:
        ValueError: If the headline rows, the region table header or its
            ``"%"`` row cannot be located; if the ``"%"`` row's column count
            disagrees with the header; if the table does not hold one clean row
            per headline row; or if neither the table nor page 1 carries
            Wales and Scotland columns.
    """
    # Repeated pages must agree on labels; metadata cannot add party rows.
    second_question = next(
        (i for i, line in enumerate(lines) if line.startswith(_SECOND_QUESTION_PREFIX)),
        None,
    )
    if second_question is None and is_table_after_section:
        # The section stopped at the second question's "Now, thinking
        # specifically" marker, so its lines are the headline rows alone.
        second_question = len(lines)
    if second_question is None:
        raise ValueError(
            "Could not find the end of the MRP headline rows in new-format PDF"
        )
    headline_rows = _parse_split_headline_rows(lines[:second_question])

    # Step 2: region table header, and its column count from the "%" row.
    header_match = _REGION_TABLE_HEADER.search(section)
    if header_match is None:
        raise ValueError("Could not find regions table in new-format PDF")
    has_country_columns = header_match.group("countries") is not None
    columns = _region_table_columns(header_match)
    pct_match = _PERCENT_ROW.search(section, header_match.end())
    if pct_match is None:
        raise ValueError("Could not find '%' header row in regions table")
    pct_columns = len(pct_match.group().split())
    if pct_columns != len(columns):
        raise ValueError(
            f"Regions table has {pct_columns} columns but its header names "
            f"{len(columns)}: {columns}"
        )
    if (
        not has_country_columns
        and re.search(r"Wales\s+Scotland", page_one_header) is None
    ):
        raise ValueError(
            "Wales and Scotland columns found in neither the regions table nor page 1"
        )

    # Step 3: one table row per headline row, directly under the "%" row.
    table_rows: list[list[int]] = []
    for line in section[pct_match.end() :].splitlines():
        if len(table_rows) == len(headline_rows):
            break
        line = line.strip()
        if not line:
            continue
        values = line.split()
        if _INTEGER_ROW.fullmatch(line) is None or len(values) != len(columns):
            raise ValueError(f"Unexpected line in regions table: {line!r}")
        table_rows.append([int(v) for v in values])

    if len(table_rows) != len(headline_rows):
        raise ValueError(
            f"Regions table incomplete: expected {len(headline_rows)} rows, "
            f"got {len(table_rows)}"
        )

    result: dict[str, dict[str, float]] = {}
    for (label, page_one_values), table_values in zip(headline_rows, table_rows):
        party_name = PARTY_NAME_MAP.get(label)
        if party_name is None:
            continue
        by_column = dict(zip(columns, table_values))
        if has_country_columns:
            wales, scotland = by_column["Wales"], by_column["Scotland"]
        else:
            if len(page_one_values) < 2:
                raise ValueError(
                    "MRP headline row is missing Wales and Scotland values"
                )
            wales, scotland = page_one_values[-2:]
        _add_shares(
            result,
            party_name,
            {
                "Wales": float(wales),
                "Scotland": float(scotland),
                **{r: float(by_column[r]) for r in _ENGLAND_REGION_ORDER},
            },
        )
    return result


def _headline_section(full_text: str) -> tuple[str, str]:
    """Split the PDF text around the Westminster headline VI section.

    Args:
        full_text: Complete text content extracted from the YouGov PDF.

    Returns:
        ``(page_one_header, section)``: the text before the
        ``"Westminster Voting Intention"`` marker, and the text from it up to
        ``"Now, thinking specifically"``.

    Raises:
        ValueError: If the section cannot be isolated.
    """
    start_index = full_text.find("Westminster Voting Intention")
    end_index = full_text.find("Now, thinking specifically")
    if start_index == -1 or end_index == -1 or end_index <= start_index:
        raise ValueError(
            "Could not isolate Westminster headline voting intention section"
        )
    return full_text[:start_index], full_text[start_index:end_index]


def _region_table_text(full_text: str, page_one_header: str) -> str | None:
    """Return the text holding the separate "Region in England" table, if any.

    The table usually sits inside the headline section. In some 2025-26 PDFs
    (page 1 ending in the country columns) it follows the second question on
    page 2, after the section's end marker; the text then runs from the
    section start to that table's "Region in England" label. Its column
    header is the first ``_REGION_TABLE_HEADER`` match after the section
    start, since page 1 carries no region columns in that layout.

    Args:
        full_text: Complete text content extracted from the YouGov PDF.
        page_one_header: The text before the headline section.

    Returns:
        The text to read the region table from, or None when there is none.
    """
    tail = full_text[len(page_one_header) :]
    marker = tail.find("Region in England")
    if marker == -1:
        return None
    return tail[: marker + len("Region in England")]


LayoutKind = Literal["combined", "in_section", "after_section", "page_one_rows"]


@dataclass(frozen=True, slots=True)
class _Layout:
    """Where a PDF's headline regional figures are, for shares and bases alike.

    Attributes:
        kind: ``combined`` — page 1 carries the country and region columns;
            ``in_section`` — a separate "Region in England" table inside the
            headline section; ``after_section`` — that table after the second
            question (Jun 2025 - Feb 2026); ``page_one_rows`` — no region
            table found, so regions can only come from page-1 rows (which the
            sanity guard then usually rejects).
        page_one_header: The text before the headline section.
        section: The headline section's text.
        lines: The section's stripped, non-empty lines.
        combined_header: The page-1 region header match (``combined`` only).
        region_text: The text holding the region table (``in_section`` and
            ``after_section`` only).
    """

    kind: LayoutKind
    page_one_header: str
    section: str
    lines: list[str]
    combined_header: re.Match[str] | None = None
    region_text: str | None = None


def _detect_layout(full_text: str) -> _Layout:
    """Find which layout a YouGov PDF's headline figures use.

    Raises:
        ValueError: If the headline section cannot be isolated.
    """
    page_one_header, section = _headline_section(full_text)
    lines = [line.strip() for line in section.splitlines() if line.strip()]
    combined_header = _REGION_TABLE_HEADER.search(page_one_header)
    if combined_header is not None and combined_header.group("countries") is not None:
        return _Layout(
            "combined", page_one_header, section, lines, combined_header=combined_header
        )
    if "Region in England" in section:
        return _Layout(
            "in_section", page_one_header, section, lines, region_text=section
        )
    region_text = _region_table_text(full_text, page_one_header)
    if region_text is not None:
        return _Layout(
            "after_section", page_one_header, section, lines, region_text=region_text
        )
    return _Layout("page_one_rows", page_one_header, section, lines)


# "Weighetd" is a typo some 2025 PDFs print (e.g. 6-7 Jul 2025).
_SAMPLE_ROW = re.compile(
    r"^[ \t]*(Weighted|Weighetd|Unweighted) Sample((?:[ \t]+\d+)+)[ \t]*$", re.MULTILINE
)


def _sample_rows(page_one_header: str) -> tuple[list[int], list[int], bool] | None:
    """Return page 1's (weighted, unweighted) sample rows, and their order.

    Args:
        page_one_header: PDF text before the headline section.

    Returns:
        ``(weighted, unweighted, is_weighted_first)``, or None unless both rows
        are present with the same number of columns.
    """
    found: dict[str, tuple[int, list[int]]] = {}
    for match in _SAMPLE_ROW.finditer(page_one_header):
        values = [int(v) for v in match.group(2).split()]
        label = "Weighted" if match.group(1) == "Weighetd" else match.group(1)
        found.setdefault(label, (match.start(), values))
    if "Weighted" not in found or "Unweighted" not in found:
        return None
    weighted_at, weighted = found["Weighted"]
    unweighted_at, unweighted = found["Unweighted"]
    if len(weighted) != len(unweighted):
        return None
    return weighted, unweighted, weighted_at < unweighted_at


def _regional_bases(by_region: dict[str, tuple[int, int]]) -> list[ParsedBase]:
    """Build one all-adults base per macro region from (unweighted, weighted)."""
    candidates = [
        make_base(
            tuple(MACRO_TO_INTERNAL_REGIONS[region]), unweighted, weighted, "all_adults"
        )
        for region, (unweighted, weighted) in by_region.items()
        if region in MACRO_TO_INTERNAL_REGIONS
    ]
    return [candidate for candidate in candidates if candidate is not None]


def _split_table_counts(
    section: str, is_weighted_first: bool
) -> dict[str, tuple[int, int]] | None:
    """Read the split layout's regional table counts, as (unweighted, weighted).

    The "Region in England" table repeats the sample rows, unlabelled, between
    its column header and its ``%`` row, in page 1's order.

    Args:
        section: The headline VI section text.
        is_weighted_first: Whether page 1 prints the weighted row first.

    Returns:
        Column name -> (unweighted, weighted), or None when the table does not
        hold exactly two count rows of its header's width.
    """
    header_match = _REGION_TABLE_HEADER.search(section)
    if header_match is None:
        return None
    pct_match = _PERCENT_ROW.search(section, header_match.end())
    if pct_match is None:
        return None
    columns = _region_table_columns(header_match)
    rows = [
        [int(v) for v in line.split()]
        for line in section[header_match.end() : pct_match.start()].splitlines()
        if _INTEGER_ROW.fullmatch(line.strip())
    ]
    if len(rows) != 2 or any(len(row) != len(columns) for row in rows):
        return None
    weighted, unweighted = rows if is_weighted_first else rows[::-1]
    return {
        column: (u, w)
        for column, u, w in zip(columns, unweighted, weighted, strict=True)
        if column != "Routine"
    }


def parse_bases(full_text: str) -> list[ParsedBase]:
    """Read the national and macro-region bases from a YouGov PDF.

    The national base is page 1's first "Weighted Sample"/"Unweighted Sample"
    pair. Regional bases come from the same columns the regional shares come
    from: page 1's last seven columns in the combined layout, or the
    "Region in England" table in the split layout (Wales and Scotland from
    page 1 when that table has England regions only). The regional unweighted
    counts must add up — England + Wales + Scotland (or the four England
    regions + Wales + Scotland) to the total, and the four England regions to
    England — or no regional base is kept.

    Args:
        full_text: Complete text content extracted from the YouGov PDF.

    Returns:
        The national base then one per macro region; empty when page 1 has no
        sample rows.

    Raises:
        ValueError: If the headline section cannot be isolated.
    """
    layout = _detect_layout(full_text)
    page_one_header = layout.page_one_header
    sample = _sample_rows(page_one_header)
    if sample is None:
        return []
    weighted, unweighted, is_weighted_first = sample
    national = make_base((), unweighted[0], weighted[0], "all_adults")
    if national is None:
        return []
    total = unweighted[0]

    counts: dict[str, tuple[int, int]] | None = None
    if layout.kind == "combined":
        names = _COUNTRY_COLUMNS + _ENGLAND_REGION_ORDER
        if len(unweighted) > len(names):
            counts = {
                name: (u, w)
                for name, u, w in zip(
                    names,
                    unweighted[-len(names) :],
                    weighted[-len(names) :],
                    strict=True,
                )
            }
    elif layout.region_text is not None:
        counts = _split_table_counts(layout.region_text, is_weighted_first)
        if counts is not None and "England" not in counts:
            if re.search(r"Wales\s+Scotland", page_one_header) is None:
                counts = None
            else:
                counts["Wales"] = (unweighted[-2], weighted[-2])
                counts["Scotland"] = (unweighted[-1], weighted[-1])

    if counts is None:
        return [national]
    regions_sum = sum(counts[name][0] for name in _ENGLAND_REGION_ORDER)
    countries = counts["Wales"][0] + counts["Scotland"][0]
    england = counts["England"][0] if "England" in counts else regions_sum
    if england != regions_sum or england + countries != total:
        return [national]
    return [national, *_regional_bases(counts)]


def parse_headline_vi_table(full_text: str) -> dict[str, dict[str, float]]:
    """Extract per-region vote shares from the Westminster VI section of the PDF.

    Isolates the relevant section between the ``"Westminster Voting Intention"``
    and ``"Now, thinking specifically"`` markers. A complete regional suffix
    on page 1 identifies a combined cross-tab; its rows are validated and
    bounded to the first question, or the outer section boundary in older
    polls without a direct voting question. Otherwise a ``"Region in England"``
    block selects the separate-table parser. Legacy combined rows are also
    bounded when the second-question marker is present.

    Args:
        full_text: Complete text content extracted from the YouGov PDF.

    Returns:
        Mapping of canonical party name to a dict of macro-region name →
        vote-share percentage (as a float).  All parties in
        ``PARTY_NAME_MAP`` must be present.

    Raises:
        ValueError: If the Westminster VI section cannot be isolated, a
            structurally identified table is malformed, or any party defined
            in ``PARTY_NAME_MAP`` is absent from the parsed result.
    """
    layout = _detect_layout(full_text)
    page_one_header, lines = layout.page_one_header, layout.lines
    second_question = next(
        (i for i, line in enumerate(lines) if line.startswith(_SECOND_QUESTION_PREFIX)),
        None,
    )

    if layout.kind == "combined" and layout.combined_header is not None:
        headline_lines = lines[:second_question]
        percent_header = _PERCENT_ROW.search(
            page_one_header, layout.combined_header.end()
        )
        current_columns = (
            len(percent_header.group().split()) if percent_header is not None else None
        )
        _validate_combined_headline_rows(headline_lines, current_columns)
        row_labels = sorted(PARTY_NAME_MAP.keys(), key=len, reverse=True)
        result = _parse_old_format_rows(headline_lines, row_labels)
    elif layout.region_text is not None:
        result = _parse_new_format(
            layout.region_text,
            lines,
            page_one_header,
            is_table_after_section=layout.kind == "after_section",
        )
    else:
        row_labels = sorted(PARTY_NAME_MAP.keys(), key=len, reverse=True)
        result = _parse_old_format_rows(lines[:second_question], row_labels)

    missing_parties = [p for p in PARTY_NAME_MAP.values() if p not in result]
    if missing_parties:
        raise ValueError(f"Missing party rows in headline table: {missing_parties}")
    problem = regional_alignment_problem(_by_region(result))
    if problem is not None:
        raise ValueError(f"Rejected YouGov regional table: {problem}")

    return result


def parse_national_shares(full_text: str) -> dict[str, float]:
    """Read the current national shares from page 1's headline rows.

    Every page-1 layout leads with a GB total, but usually prints the previous
    poll's total before it. The ``%`` header row (or, without one, the sample
    rows) counts only the current poll's columns, so a row one value wider than
    that starts with the previous figure. A table with no previous figures has
    rows of exactly that width. One that mixes the two is rejected.

    This needs no regional table, so it also reads releases that publish none.

    Args:
        full_text: Complete text content extracted from the YouGov PDF.

    Returns:
        Canonical party name -> national share, summed over labels that share a
        party. Labels outside ``PARTY_NAME_MAP`` are left out, and named in a
        warning when the total is then short.

    Raises:
        ValueError: If the headline rows or the number of current columns cannot
            be found, a row's width fits neither case, or the shares sum to less
            than ``sanity.MIN_NATIONAL_TOTAL``.
    """
    page_one_header, section = _headline_section(full_text)
    lines = [line.strip() for line in section.splitlines() if line.strip()]
    second_question = next(
        (i for i, line in enumerate(lines) if line.startswith(_SECOND_QUESTION_PREFIX)),
        None,
    )
    headline_rows = _parse_split_headline_rows(lines[:second_question])
    percent_header = _PERCENT_ROW.search(page_one_header)
    sample = _sample_rows(page_one_header)
    if percent_header is not None:
        current_columns = len(percent_header.group().split())
    elif sample is not None:
        current_columns = len(sample[0])
    else:
        raise ValueError("Could not count the current columns on page 1")

    result: dict[str, float] = {}
    unmapped: list[str] = []
    for label, values in headline_rows:
        previous_columns = len(values) - current_columns
        if previous_columns not in (0, 1):
            raise ValueError(
                f"Headline row {label!r} has {len(values)} values, but page 1 has "
                f"{current_columns} current columns"
            )
        party_name = PARTY_NAME_MAP.get(label)
        if party_name is None:
            unmapped.append(label)
            continue
        share = float(values[previous_columns])
        result[party_name] = result.get(party_name, 0.0) + share
    check_national_total("YouGov", result, unmapped)
    return result


def _by_region(
    party_regions: Mapping[str, Mapping[str, float]],
) -> dict[str, dict[str, float]]:
    """Turn party -> region -> share into region -> party -> share."""
    regions: dict[str, dict[str, float]] = {}
    for party, values in party_regions.items():
        for region, share in values.items():
            regions.setdefault(region, {})[party] = share
    return regions


def _normalize_percentage(value: float) -> float:
    """Round a percentage to the nearest integer and return it as a float.

    Args:
        value: Raw percentage value, e.g. ``34.6``.

    Returns:
        The value rounded to the nearest whole number, returned as a
        :class:`float` to satisfy the ``PlannedPollRow.percentage`` field type.
    """
    return float(round(value))


def parse_poll(pdf_text: str, *, is_national_only: bool = False) -> ParsedPoll:
    """Parse a complete :class:`ParsedPoll` from raw YouGov PDF text.

    Extracts the sample size, fieldwork date range, and national and per-region
    party vote shares by delegating to :func:`parse_fieldwork`,
    :func:`parse_national_shares` and :func:`parse_headline_vi_table`.

    Args:
        pdf_text: Full text content of the YouGov PDF as returned by
            :func:`extract_pdf_text`.
        is_national_only: Leave out the regional shares, for a release that
            prints no regional table and would otherwise be rejected.

    Returns:
        A :class:`ParsedPoll` containing the sample size, fieldwork dates, and
        party national and macro-region percentages.

    Raises:
        ValueError: If the sample size or fieldwork window cannot be found in
            the text, or if the headline VI table cannot be parsed.
    """
    # "Sample Size: 2244 GB Adults" until August 2026, "Sample size: 2149
    # adults in GB" from September.
    sample_match = re.search(r"Sample size:\s*([0-9,]+)", pdf_text, re.IGNORECASE)
    if not sample_match:
        raise ValueError("Sample size not found in PDF")

    fieldwork_match = re.search(r"Fieldwork:\s*([^\n]+)", pdf_text)
    if not fieldwork_match:
        raise ValueError("Fieldwork window not found in PDF")

    sample_size = int(sample_match.group(1).replace(",", ""))
    fieldwork_start, fieldwork_end = parse_fieldwork(fieldwork_match.group(1).strip())

    return ParsedPoll(
        sample_size=sample_size,
        fieldwork_start=fieldwork_start,
        fieldwork_end=fieldwork_end,
        party_macro_percentages=(
            {} if is_national_only else parse_headline_vi_table(pdf_text)
        ),
        party_percentages=parse_national_shares(pdf_text),
        bases=parse_bases(pdf_text),
    )


def _find_existing_poll(
    db: Database,
    pollster_id: int,
    map_id: int,
    parsed: ParsedPoll,
) -> Poll | None:
    """Look up an existing Poll row matching the given pollster, map, and dates.

    Matches on pollster ID, map ID, fieldwork start and end dates, and sample
    size.  Returns the first match or ``None`` if no match exists.

    Args:
        db: Active :class:`Database` instance.
        pollster_id: Primary key of the pollster to match.
        map_id: Primary key of the constituency map to match.
        parsed: Parsed poll data supplying fieldwork dates and sample size.

    Returns:
        The matching :class:`Poll` ORM object, or ``None`` if not found.
    """
    with db.session() as session:
        return session.execute(
            select(Poll).where(
                Poll.pollster_id == pollster_id,
                Poll.map_id == map_id,
                Poll.fieldwork_start == parsed.fieldwork_start,
                Poll.fieldwork_end == parsed.fieldwork_end,
                Poll.sample_size == parsed.sample_size,
            )
        ).scalar_one_or_none()


def fetch_parsed_poll(source_url: str) -> ParsedPoll:
    """Download a YouGov PDF and parse it.

    Args:
        source_url: URL of the PDF.

    Returns:
        The parsed poll.

    Raises:
        ValueError: If the PDF cannot be parsed.
    """
    return parse_poll(extract_pdf_text(source_url))


def build_import_plan(
    db: Database,
    *,
    pdf_url: str = DEFAULT_PDF_URL,
    map_name: str = DEFAULT_MAP_NAME,
    pollster_identifier: str = DEFAULT_POLLSTER_IDENTIFIER,
) -> ImportPlan:
    """Build a full :class:`ImportPlan` from a YouGov PDF without writing to the DB.

    Downloads and parses the PDF, resolves all DB references (map, regions,
    pollster, parties), and assembles the complete set of :class:`PlannedPollRow`
    objects.  No data is written; call :func:`commit_import_plan` to persist.

    Args:
        db: Active :class:`Database` instance.
        pdf_url: URL of the YouGov PDF to import.  Defaults to
            ``DEFAULT_PDF_URL``.
        map_name: Name of the constituency map to associate the poll with.
            Defaults to ``DEFAULT_MAP_NAME``.
        pollster_identifier: Slug identifier for the pollster record.
            Defaults to ``DEFAULT_POLLSTER_IDENTIFIER``.

    Returns:
        A fully-populated :class:`ImportPlan` describing what will be created
        or updated when :func:`commit_import_plan` is called.

    Raises:
        ValueError: If the map is not found, any required region is missing
            from the map, any party in ``PARTY_NAME_MAP`` is absent from the
            database, or the PDF cannot be parsed.
    """
    poll_map = db.get_map_by_name(map_name)
    if poll_map is None:
        raise ValueError(f"Map not found: {map_name!r}")

    regions = db.get_regions_for_map(poll_map.id)
    regions_by_name = {normalize_name(region.name): region for region in regions}

    macro_to_region_ids: dict[str, list[int]] = {}
    for macro, region_names in MACRO_TO_INTERNAL_REGIONS.items():
        ids: list[int] = []
        for region_name in region_names:
            region = regions_by_name.get(normalize_name(region_name))
            if region is None:
                raise ValueError(
                    f"Region {region_name!r} not found in map {map_name!r}"
                )
            ids.append(region.id)
        macro_to_region_ids[macro] = ids

    regions_mapping = "\n".join(
        f"{macro}:{','.join(str(region_id) for region_id in region_ids)}"
        for macro, region_ids in macro_to_region_ids.items()
    )

    parsed = fetch_parsed_poll(pdf_url)

    pollster = db.get_pollster_by_identifier(pollster_identifier)
    pollster_exists = pollster is not None

    party_by_name = {party.name: party for party in db.get_all_parties()}
    missing_parties = [
        party_name
        for party_name in PARTY_NAME_MAP.values()
        if party_name not in party_by_name
    ]
    if missing_parties:
        raise ValueError(
            f"Missing parties in database (run party importer first): {missing_parties}"
        )

    rows = [
        PlannedPollRow(
            party_id=party_by_name[party_name].id,
            party_name=party_name,
            macro_region="National",
            region_id=None,
            region_name="National",
            percentage=_normalize_percentage(percentage),
        )
        for party_name, percentage in parsed.party_percentages.items()
    ]
    for party_name, macro_values in parsed.party_macro_percentages.items():
        party_id = party_by_name[party_name].id
        for macro_region, percentage in macro_values.items():
            normalized_percentage = _normalize_percentage(percentage)
            for region_id in macro_to_region_ids[macro_region]:
                region_name = next(
                    region.name for region in regions if region.id == region_id
                )
                rows.append(
                    PlannedPollRow(
                        party_id=party_id,
                        party_name=party_name,
                        macro_region=macro_region,
                        region_id=region_id,
                        region_name=region_name,
                        percentage=normalized_percentage,
                    )
                )

    existing_poll = (
        _find_existing_poll(db, pollster.id, poll_map.id, parsed)
        if pollster is not None
        else None
    )

    return ImportPlan(
        pollster_identifier=pollster_identifier,
        pollster_name=(pollster.name if pollster else "YouGov"),
        pollster_id=(pollster.id if pollster else None),
        pollster_exists=pollster_exists,
        regions_mapping=regions_mapping,
        map_id=poll_map.id,
        map_name=poll_map.name,
        source_url=pdf_url,
        parsed=parsed,
        poll_id=(existing_poll.id if existing_poll else None),
        poll_exists=existing_poll is not None,
        rows=rows,
        bases=plan_poll_bases(parsed.bases, region_refs(regions)),
    )


def commit_import_plan(
    db: Database,
    plan: ImportPlan,
    *,
    replace_rows: bool = False,
) -> PollImportResult:
    """Persist an :class:`ImportPlan` to the database.

    Creates the pollster and/or poll records if they do not yet exist, then
    inserts the planned poll rows.  If rows already exist for the poll:

    - By default (``replace_rows=False``) the existing rows are left untouched
      and the result reports ``skipped_existing_rows=True``.
    - When ``replace_rows=True`` the existing rows are deleted before new ones
      are inserted.

    The pollster's ``regions_mapping`` is updated in place if it has changed.
    The poll's ``source_url`` is updated in place if it has changed.

    Args:
        db: Active :class:`Database` instance.
        plan: Import plan produced by :func:`build_import_plan`.
        replace_rows: If ``True``, delete existing :class:`PollRow` records for
            the poll before inserting new ones.  Defaults to ``False``.

    Returns:
        A :class:`PollImportResult` summarising what was created, replaced, or
        skipped.

    Raises:
        ValueError: If the pollster lookup fails unexpectedly during commit.
    """
    if plan.pollster_exists:
        pollster = db.get_pollster_by_identifier(plan.pollster_identifier)
        if pollster is None:
            raise ValueError("Pollster lookup failed during commit")
        with db.session() as session:
            db_pollster = session.get(Pollster, pollster.id)
            if (
                db_pollster is not None
                and db_pollster.regions_mapping != plan.regions_mapping
            ):
                db_pollster.regions_mapping = plan.regions_mapping
        pollster_id = pollster.id
        created_pollster = False
    else:
        created = db.add_pollster(
            name=plan.pollster_name,
            identifier=plan.pollster_identifier,
            weight=1.0,
            regions_mapping=plan.regions_mapping,
        )
        pollster_id = created.id
        created_pollster = True

    existing_poll = _find_existing_poll(db, pollster_id, plan.map_id, plan.parsed)
    if existing_poll is None:
        created_poll = db.add_poll(
            pollster_id=pollster_id,
            map_id=plan.map_id,
            fieldwork_start=plan.parsed.fieldwork_start,
            fieldwork_end=plan.parsed.fieldwork_end,
            sample_size=plan.parsed.sample_size,
            source_url=plan.source_url,
        )
        poll_id = created_poll.id
        created_poll_row = True
    else:
        with db.session() as session:
            db_poll = session.get(Poll, existing_poll.id)
            if db_poll is not None and db_poll.source_url != plan.source_url:
                db_poll.source_url = plan.source_url
        poll_id = existing_poll.id
        created_poll_row = False

    with db.session() as session:
        existing_rows = (
            session.execute(select(PollRow).where(PollRow.poll_id == poll_id))
            .scalars()
            .all()
        )

        if existing_rows and not replace_rows:
            return PollImportResult(
                created_pollster=created_pollster,
                created_poll=created_poll_row,
                poll_id=poll_id,
                inserted_rows=0,
                replaced_rows=0,
                skipped_existing_rows=True,
            )

        replaced_rows = 0
        if existing_rows and replace_rows:
            for existing_row in existing_rows:
                session.delete(existing_row)
                replaced_rows += 1

        for row in plan.rows:
            session.add(
                PollRow(
                    poll_id=poll_id,
                    region_id=row.region_id,
                    party_id=row.party_id,
                    percentage=row.percentage,
                )
            )
        inserted_bases = replace_poll_bases(session, poll_id, plan.bases)

    return PollImportResult(
        created_pollster=created_pollster,
        created_poll=created_poll_row,
        poll_id=poll_id,
        inserted_rows=len(plan.rows),
        replaced_rows=replaced_rows,
        skipped_existing_rows=False,
        inserted_bases=inserted_bases,
    )


def _cli_preview(plan: ImportPlan) -> None:
    """Print a dry-run summary of an :class:`ImportPlan` to stdout.

    Displays the parsed fieldwork dates and sample size, whether the pollster
    and poll already exist, and each row that would be inserted.  Nothing is
    written to the database.

    Args:
        plan: Import plan to preview, as returned by :func:`build_import_plan`.
    """
    print(
        "Parsed poll: "
        f"fieldwork={plan.parsed.fieldwork_start} to {plan.parsed.fieldwork_end}, "
        f"sample={plan.parsed.sample_size}"
    )
    if plan.pollster_exists:
        print(f"pollster exists: {plan.pollster_identifier}")
    else:
        print(f"[dry-run] would create pollster: {plan.pollster_identifier}")

    if plan.poll_exists and plan.poll_id is not None:
        print(f"poll exists: {plan.poll_id}")
    else:
        print("[dry-run] would create poll")

    for row in plan.rows:
        print(
            "[dry-run] would insert row: "
            f"party={row.party_name}, macro={row.macro_region}, "
            f"region_id={row.region_id}, pct={row.percentage}"
        )


def main() -> None:
    """CLI entry point for the YouGov poll importer.

    Parses command-line arguments, fetches and parses the specified PDF, and
    either prints a dry-run preview or commits the import to the database.

    Command-line arguments:
        --pdf-url (str): URL of the YouGov PDF to import.
            Defaults to ``DEFAULT_PDF_URL``.
        --map-name (str): Name of the constituency map to use.
            Defaults to ``DEFAULT_MAP_NAME``.
        --pollster-identifier (str): Slug identifier for the pollster.
            Defaults to ``DEFAULT_POLLSTER_IDENTIFIER``.
        --replace-rows (flag): Delete existing poll rows before inserting new
            ones.  Off by default.
        --dry-run (flag): Print the import plan without writing to the database.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-url", default=DEFAULT_PDF_URL)
    parser.add_argument("--map-name", default=DEFAULT_MAP_NAME)
    parser.add_argument("--pollster-identifier", default=DEFAULT_POLLSTER_IDENTIFIER)
    parser.add_argument(
        "--replace-rows",
        action="store_true",
        help="Delete existing rows for the poll before inserting new ones",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    db = Database()
    print(f"Fetching PDF: {args.pdf_url}")

    plan = build_import_plan(
        db,
        pdf_url=args.pdf_url,
        map_name=args.map_name,
        pollster_identifier=args.pollster_identifier,
    )

    if args.dry_run:
        _cli_preview(plan)
        return

    result = commit_import_plan(db, plan, replace_rows=args.replace_rows)
    if result.created_pollster:
        print(f"created pollster: {args.pollster_identifier}")
    else:
        print(f"pollster exists: {args.pollster_identifier}")

    if result.created_poll:
        print(f"created poll: {result.poll_id}")
    else:
        print(f"poll exists: {result.poll_id}")

    if result.skipped_existing_rows:
        print(
            f"poll {result.poll_id} already has rows; use --replace-rows to overwrite"
        )
    else:
        if result.replaced_rows:
            print(f"deleted existing rows: {result.replaced_rows}")
        print(f"inserted poll rows: {result.inserted_rows}")
        print(f"inserted bases: {result.inserted_bases}")


if __name__ == "__main__":
    main()
