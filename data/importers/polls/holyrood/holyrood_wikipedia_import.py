#!/usr/bin/env python3
"""Import Scottish Parliament (Holyrood) constituency voting intention polls from Wikipedia.

Scrapes the Wikipedia opinion-polling page for the *next* Scottish Parliament
election, parses the constituency VI table, and inserts Poll + PollRow records
into the database linked to the Holyrood constituency map.

The page rolls over after each election: it covered the 2026 election until
May 2026 and now covers the run-up to 2031. Point ``--url`` at the archived
page to re-import an earlier cycle.

Usage:
  python data/importers/polls/holyrood/holyrood_wikipedia_import.py --dry-run
  python data/importers/polls/holyrood/holyrood_wikipedia_import.py
"""

from __future__ import annotations

import argparse
import logging
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from bs4 import BeautifulSoup, Tag
from sqlalchemy import select

from core.db import Database
from core.schema import Poll, Pollster
from importers.polls.wikipedia_common import (
    clean_text as _clean,
    fetch_html as _fetch_html,
    parse_date_range as parse_date_range,  # noqa: PLC0414 - re-exported for its tests
)
from importers.polls.wikitable import FOOTNOTE_RE, Cell, expand_table_grid

logger = logging.getLogger(__name__)

WIKI_URL = (
    "https://en.wikipedia.org/wiki/"
    "Opinion_polling_for_the_next_Scottish_Parliament_election"
)

# Polling tables carry a reference row for the last election result alongside
# the polls. Its figures parse like any other row's, giving a "poll" dated
# election day that then dominates the model's decayed average. Reject it on
# the pollster cell: a real pollster is never named "… election".
#
# Do NOT filter on cell count instead — legitimate poll rows are often short of
# the header in the markup, because a merged cell above covers part of them.
_ELECTION_ROW_RE = re.compile(r"\belection\b", re.IGNORECASE)

DEFAULT_MAP_NAME = "Scottish Parliament Constituencies 2026"

# Wikipedia column header (lowercased) → canonical party name in DB
PARTY_COLUMN_MAP: dict[str, str] = {
    "snp": "Scottish National Party",
    "lab": "Labour",
    "con": "Conservative",
    "ld": "Liberal Democrats",
    "lib dems": "Liberal Democrats",
    "lib dem": "Liberal Democrats",
    "green": "Scottish Greens",
    "greens": "Scottish Greens",
    "alba": "Alba Party",
    "ref": "Reform UK",
    "reform": "Reform UK",
    "oth": "Others",
    "others": "Others",
}

# Headings (lowercased, footnotes out) that name something other than a party,
# so are not reported as unrecognised. The date and pollster columns are taken
# by position and need no entry.
SAMPLE_HEADINGS = frozenset({"n", "sample", "sample size"})
LEAD_HEADING = "lead"
_OTHER_HEADINGS = frozenset({"client", "pollsters analysis"})

DATE_COL = 0
POLLSTER_COL = 1

# A poll whose shares add up to less or more than this has probably been read
# wrongly. Real Scottish polls, rounded and with small parties left out, run
# from 91 to 105.
MIN_POLL_TOTAL = 90.0
MAX_POLL_TOTAL = 106.0

# How far the page's Lead column may sit from the lead the parsed shares give:
# rounding alone accounts for a point.
MAX_LEAD_DIFFERENCE = 1.0


@dataclass
class ParsedScottishPoll:
    """A single poll row parsed from the Wikipedia Scottish Parliament polling table.

    Attributes:
        fieldwork_start: First day of polling fieldwork.
        fieldwork_end: Last day of polling fieldwork.
        pollster_name: Pollster label as shown in the Wikipedia table.
        sample_size: Number of respondents, or None if not shown.
        party_percentages: Mapping of canonical party name → voting intention percentage.
    """

    fieldwork_start: date
    fieldwork_end: date
    pollster_name: str
    sample_size: int | None
    party_percentages: dict[str, float] = field(default_factory=dict)


# ── HTML helpers ──────────────────────────────────────────────────────────────

HOLYROOD_USER_AGENT = "Mozilla/5.0 (compatible; holyrood-poll-importer/1.0)"


def fetch_html(url: str) -> str:
    """Fetch HTML content from ``url`` using this importer's User-Agent.

    Args:
        url: Fully-qualified URL to fetch.

    Returns:
        UTF-8 decoded response body.

    Raises:
        urllib.error.URLError: If the request fails.
        http.client.IncompleteRead: If the connection dropped mid-body.
        wikipedia_common.PageTooLargeError: If the page exceeds
            ``wikipedia_common.MAX_PAGE_BYTES``.
    """
    return _fetch_html(url, user_agent=HOLYROOD_USER_AGENT, timeout=30)


# ── Parsing helpers ───────────────────────────────────────────────────────────


def _strip_footnotes(text: str) -> str:
    """Remove footnote markers (``[a]``, ``[1]``) and tidy the whitespace left."""
    return _clean(FOOTNOTE_RE.sub("", text))


def _heading_key(text: str) -> str:
    """Normalise a column heading for matching: footnotes out, lowercased."""
    return _strip_footnotes(text).lower()


def identify_party_columns(header_cells: list[str]) -> dict[int, str]:
    """Map column indices to canonical party names from table header cells.

    Matches each heading, lowercased and without its footnote markers
    (``"Greens[a]"``), against ``PARTY_COLUMN_MAP`` keys.  Columns that do not
    match any known party key are left out.

    Args:
        header_cells: List of header cell text strings (case-insensitive).

    Returns:
        Mapping of column_index → canonical party name.
    """
    result: dict[int, str] = {}
    for idx, cell in enumerate(header_cells):
        key = _heading_key(cell)
        if key in PARTY_COLUMN_MAP:
            result[idx] = PARTY_COLUMN_MAP[key]
    return result


def _find_table_by_heading(soup: BeautifulSoup, heading_keyword: str) -> Tag | None:
    """Find the first wikitable under a heading containing ``heading_keyword``.

    Searches all ``<h2>`` and ``<h3>`` headings for one whose text contains
    ``heading_keyword`` (case-insensitive), then returns the first
    ``wikitable``-class ``<table>`` that follows it as a sibling.

    Args:
        soup: Parsed BeautifulSoup document.
        heading_keyword: Word or phrase to search for in heading text.

    Returns:
        The matching ``<table>`` :class:`bs4.element.Tag`, or ``None`` if not found.
    """
    for heading in soup.find_all(["h2", "h3"]):
        heading_text = _clean(heading.get_text()).lower()
        if heading_keyword.lower() not in heading_text:
            continue
        container = heading.parent if heading.parent else heading
        for sibling in container.find_next_siblings():
            if isinstance(sibling, Tag) and sibling.name in ("h2", "h3"):
                break
            if (
                isinstance(sibling, Tag)
                and sibling.name == "table"
                and "wikitable" in (sibling.get("class") or [])
            ):
                return sibling
    return None


def _parse_percentage(raw: str) -> float | None:
    """Extract a vote-share percentage from a table cell string.

    Strips Wikipedia footnote brackets (``[a]``, ``[1]``), removes ``%``, and
    converts to float.

    Args:
        raw: Raw text of a table cell.

    Returns:
        Float percentage, or ``None`` if the cell is not a number from 0 to 100
        (``float`` also accepts "inf", "nan" and "1e400").
    """
    cleaned = _strip_footnotes(raw).replace("%", "").strip()
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if math.isfinite(value) and 0 <= value <= 100 else None


def _parse_sample_size(raw: str) -> int | None:
    """Parse a sample size from a table cell string.

    Strips commas, whitespace, and footnote brackets, then converts to int.

    Args:
        raw: Raw text of a table cell.

    Returns:
        Integer sample size, or ``None`` if not a number of at most 7 digits.
    """
    cleaned = _strip_footnotes(raw).replace(",", "").strip()
    # isdigit() also accepts "²", which int() rejects. No poll has a sample of
    # eight digits, and int() and SQLite both fail on a long enough number.
    if cleaned.isdecimal() and len(cleaned) <= 7:
        return int(cleaned)
    return None


def _parse_lead(raw: str) -> float | None:
    """Read the size of the lead from a Lead cell (``"SNP 4"``, ``"4"``, ``"Tie"``).

    Args:
        raw: Raw text of a Lead cell.

    Returns:
        The lead in points, or ``None`` if the cell gives none.
    """
    text = _strip_footnotes(raw).lower()
    if text in ("tie", "tied"):
        return 0.0
    match = re.search(r"\d+(?:\.\d+)?", text)
    return float(match.group()) if match else None


# ── Checks on what was read ───────────────────────────────────────────────────


def _warn_unrecognised_headings(header: Sequence[Cell], ballot: str) -> None:
    """Warn about each column heading that is neither a party nor a known column.

    Such a column is not read, so a party under a new label would be lost.
    """
    known = {*PARTY_COLUMN_MAP, *SAMPLE_HEADINGS, *_OTHER_HEADINGS, LEAD_HEADING}
    for idx, cell in enumerate(header):
        if idx in (DATE_COL, POLLSTER_COL) or cell.tag is None:
            continue
        if _heading_key(cell.text) not in known:
            logger.warning(
                "%s table: heading %r not recognised; column %d not read",
                ballot,
                cell.text,
                idx + 1,
            )


def _poll_problems(shares: dict[str, float], page_lead: float | None) -> list[str]:
    """Describe what looks wrong with one poll's shares.

    Neither check proves a misreading: the page's own Lead column is sometimes
    wrong, so callers warn and keep the poll.

    Args:
        shares: Canonical party name → parsed percentage.
        page_lead: The lead the page gives, or ``None`` if it gives none.

    Returns:
        One description per problem; empty when the poll looks right.
    """
    problems: list[str] = []
    # Rounded so that decimal shares adding up to a limit exactly stay inside it.
    total = round(sum(shares.values()), 2)
    if not MIN_POLL_TOTAL <= total <= MAX_POLL_TOTAL:
        problems.append(
            f"shares add up to {total:g}, outside"
            f" {MIN_POLL_TOTAL:g} to {MAX_POLL_TOTAL:g}"
        )

    # "Others" is several parties, so it cannot lead or come second.
    ranked = sorted(
        (pct for party, pct in shares.items() if party != "Others"), reverse=True
    )
    if page_lead is not None and len(ranked) >= 2:
        # Rounded so that a one-point gap between decimal shares stays one point.
        lead = round(ranked[0] - ranked[1], 2)
        if round(abs(lead - page_lead), 2) > MAX_LEAD_DIFFERENCE:
            problems.append(f"page gives a lead of {page_lead:g}, shares give {lead:g}")
    return problems


# ── Main parser ───────────────────────────────────────────────────────────────


BALLOT_CONSTITUENCY = "constituency"
BALLOT_LIST = "list"

# Heading keyword used to locate each table on the Wikipedia page
_BALLOT_HEADING: dict[str, str] = {
    BALLOT_CONSTITUENCY: "constituency",
    BALLOT_LIST: "regional",
}


def parse_polls(
    html: str, ballot: str = BALLOT_CONSTITUENCY
) -> list[ParsedScottishPoll]:
    """Parse VI polls from the Wikipedia Scottish Parliament polling page.

    Finds the wikitable under the "Constituency vote" or "Regional vote" heading
    depending on ``ballot``, then extracts one :class:`ParsedScottishPoll` per
    data row with a parseable date range.

    Logs a warning, and still returns the poll, when its shares add up to an
    odd total or disagree with the page's Lead column. A column heading that is
    not recognised is also logged.

    Args:
        html: Full HTML content of the Wikipedia opinion polling page.
        ballot: ``"constituency"`` to parse the constituency VI table,
            ``"list"`` to parse the regional list VI table.

    Returns:
        List of :class:`ParsedScottishPoll` instances in table order (newest first).
    """
    heading_keyword = _BALLOT_HEADING.get(ballot, ballot)
    soup = BeautifulSoup(html, "lxml")
    table = _find_table_by_heading(soup, heading_keyword)
    if table is None:
        return []

    # Merged cells are resolved, so a column index means the same in every row.
    grid = expand_table_grid(table)

    # --- Identify party columns from the header ---
    party_cols: dict[int, str] = {}
    header_row = 0
    for header_row, row in enumerate(grid[:3]):  # The header is in the first three
        party_cols = identify_party_columns([cell.text for cell in row])
        if party_cols:
            break

    if not party_cols:
        return []

    header = grid[header_row]
    _warn_unrecognised_headings(header, ballot)
    sample_col: int | None = None
    lead_col: int | None = None
    for idx, cell in enumerate(header):
        key = _heading_key(cell.text)
        if sample_col is None and key in SAMPLE_HEADINGS:
            sample_col = idx
        elif lead_col is None and key == LEAD_HEADING:
            lead_col = idx

    # --- Parse data rows ---
    results: list[ParsedScottishPoll] = []
    for row in grid[header_row + 1 :]:
        if len(row) <= POLLSTER_COL:
            continue

        # Skip repeated header rows and anything else that is not dated
        date_range = parse_date_range(row[DATE_COL].text)
        if date_range is None:
            continue

        fieldwork_start, fieldwork_end = date_range

        pollster_name = _strip_footnotes(row[POLLSTER_COL].text)
        if not pollster_name:
            continue

        # The last-election reference row is not a poll; see _ELECTION_ROW_RE.
        if _ELECTION_ROW_RE.search(pollster_name):
            continue

        sample_size = (
            _parse_sample_size(row[sample_col].text) if sample_col is not None else None
        )

        # An event row ("X becomes leader") is one cell merged across the table,
        # so its text fills every party column and no share is read from it.
        party_percentages: dict[str, float] = {}
        for col_idx, party_name in party_cols.items():
            pct = _parse_percentage(row[col_idx].text)
            if pct is not None:
                party_percentages[party_name] = pct

        if not party_percentages:
            continue

        page_lead = _parse_lead(row[lead_col].text) if lead_col is not None else None
        for problem in _poll_problems(party_percentages, page_lead):
            logger.warning(
                "%s table: %s, %s to %s: %s",
                ballot,
                pollster_name,
                fieldwork_start,
                fieldwork_end,
                problem,
            )

        results.append(
            ParsedScottishPoll(
                fieldwork_start=fieldwork_start,
                fieldwork_end=fieldwork_end,
                pollster_name=pollster_name,
                sample_size=sample_size,
                party_percentages=party_percentages,
            )
        )

    return results


# ── DB import ─────────────────────────────────────────────────────────────────


def _pollster_identifier(pollster_name: str, ballot: str = BALLOT_CONSTITUENCY) -> str:
    """Derive a ``<slug>_holyrood`` or ``<slug>_holyrood_list`` identifier.

    Args:
        pollster_name: Raw pollster label as shown in the Wikipedia table.
        ballot: ``"constituency"`` → suffix ``_holyrood``;
                ``"list"`` → suffix ``_holyrood_list``.

    Returns:
        Identifier string, e.g. ``"survation_holyrood"`` or
        ``"survation_holyrood_list"``.
    """
    slug = re.sub(r"[^a-z0-9]+", "_", pollster_name.lower()).strip("_")
    suffix = "_holyrood_list" if ballot == BALLOT_LIST else "_holyrood"
    return f"{slug}{suffix}"


def _ensure_pollster(db: Database, identifier: str, name: str) -> Pollster:
    """Return an existing Pollster or create one if absent."""
    existing = db.get_pollster_by_identifier(identifier)
    if existing is not None:
        return existing
    return db.add_pollster(name=name, identifier=identifier)


def commit_polls(
    db: Database,
    polls: list[ParsedScottishPoll],
    *,
    map_name: str = DEFAULT_MAP_NAME,
    ballot: str = BALLOT_CONSTITUENCY,
    source_url: str = WIKI_URL,
    dry_run: bool = False,
) -> dict[str, int]:
    """Insert Poll and PollRow records for each parsed poll.

    Each poll is linked to a per-pollster record derived from the pollster name
    in the Wikipedia table.  Constituency polls use identifier
    ``<slug>_holyrood``; list polls use ``<slug>_holyrood_list``.
    Polls that already exist (matched by pollster, map, and fieldwork dates)
    are skipped.

    Args:
        db: Active database connection.
        polls: Parsed polls to import.
        map_name: Name of the Holyrood constituency map to link polls to.
        source_url: URL of the data source (stored on each Poll row).
        dry_run: If ``True``, log planned actions without writing to the DB.

    Returns:
        Dict with keys ``"created"``, ``"skipped"``, ``"unknown_parties"`` counts.
    """
    poll_map = db.get_map_by_name(map_name)
    if poll_map is None:
        raise ValueError(f"Map not found: {map_name!r}")

    party_by_name = {p.name: p for p in db.get_all_parties()}
    pollster_cache: dict[str, Pollster] = {}

    created = skipped = unknown_parties = 0

    for parsed in polls:
        identifier = _pollster_identifier(parsed.pollster_name, ballot)

        if not dry_run:
            if identifier not in pollster_cache:
                label = "Holyrood list" if ballot == BALLOT_LIST else "Holyrood"
                pollster_cache[identifier] = _ensure_pollster(
                    db, identifier, f"{parsed.pollster_name} ({label})"
                )
            pollster = pollster_cache[identifier]

            with db.session() as session:
                existing = session.execute(
                    select(Poll).where(
                        Poll.pollster_id == pollster.id,
                        Poll.map_id == poll_map.id,
                        Poll.fieldwork_start == parsed.fieldwork_start,
                        Poll.fieldwork_end == parsed.fieldwork_end,
                    )
                ).scalar_one_or_none()
            if existing is not None:
                skipped += 1
                continue

        rows_to_insert: list[tuple[int, float]] = []
        for party_name, pct in parsed.party_percentages.items():
            party = party_by_name.get(party_name)
            if party is None:
                unknown_parties += 1
                print(f"  WARNING: party not found in DB: {party_name!r}")
                continue
            rows_to_insert.append((party.id, pct))

        if not rows_to_insert:
            continue

        if dry_run:
            print(
                f"  [dry-run] {parsed.fieldwork_start}–{parsed.fieldwork_end} "
                f"{parsed.pollster_name!r} ({identifier}) "
                f"n={parsed.sample_size} "
                f"parties={list(parsed.party_percentages.keys())}"
            )
            created += 1
            continue

        poll = db.add_poll(
            pollster_id=pollster.id,
            map_id=poll_map.id,
            fieldwork_start=parsed.fieldwork_start,
            fieldwork_end=parsed.fieldwork_end,
            sample_size=parsed.sample_size,
            source_url=source_url,
        )
        for party_id, pct in rows_to_insert:
            db.add_poll_row(poll.id, party_id, pct)
        created += 1

    return {"created": created, "skipped": skipped, "unknown_parties": unknown_parties}


# ── CLI ───────────────────────────────────────────────────────────────────────


def main() -> None:
    """CLI entry point: fetch Wikipedia page and import Scottish Parliament polls."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url",
        default=WIKI_URL,
        help=f"Wikipedia opinion polling page URL (default: {WIKI_URL})",
    )
    parser.add_argument(
        "--map-name",
        default=DEFAULT_MAP_NAME,
        help=f"Holyrood constituency map name (default: {DEFAULT_MAP_NAME!r})",
    )
    parser.add_argument(
        "--ballot",
        choices=[BALLOT_CONSTITUENCY, BALLOT_LIST],
        default=BALLOT_CONSTITUENCY,
        help="Which polling table to import: 'constituency' (default) or 'list'",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be imported without writing to the database",
    )
    args = parser.parse_args()

    print(f"Fetching: {args.url}")
    html = fetch_html(args.url)

    polls = parse_polls(html, ballot=args.ballot)
    print(f"Parsed {len(polls)} {args.ballot} VI polls from Wikipedia table")

    if not polls:
        print("No polls found — check the page structure or URL")
        return

    db = Database()
    counts = commit_polls(
        db,
        polls,
        map_name=args.map_name,
        ballot=args.ballot,
        source_url=args.url,
        dry_run=args.dry_run,
    )

    print(
        f"Done: created={counts['created']} skipped={counts['skipped']} "
        f"unknown_parties={counts['unknown_parties']}"
    )
    if args.dry_run:
        print("Dry-run: no data written")


if __name__ == "__main__":
    main()
