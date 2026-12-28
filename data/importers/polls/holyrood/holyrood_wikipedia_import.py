#!/usr/bin/env python3
"""Import Scottish Parliament (Holyrood) voting intention polls from Wikipedia.

Scrapes the Wikipedia opinion-polling page for the *next* Scottish Parliament
election, parses the constituency or list VI table, and compares it with the
polls already stored. New polls are inserted, linked to the Holyrood
constituency map. Stored polls are left alone unless asked otherwise:

- ``--refresh`` updates a stored poll whose figures or sample size differ from
  the page, keeping its id.
- ``--remove-unlisted`` deletes the polls stored from this page that it no
  longer lists. If that would delete so many that the page looks wrong, the run
  is refused and writes nothing.

Every run first prints the comparison; ``--dry-run`` stops there. All of a run's
writes are one transaction. Without ``--dry-run`` it writes to the live database.

The page rolls over after each election: it covered the 2026 election until
May 2026 and now covers the run-up to 2031. Point ``--url`` at the archived
page to re-import an earlier cycle.

Usage:
  python data/importers/polls/holyrood/holyrood_wikipedia_import.py --dry-run
  python data/importers/polls/holyrood/holyrood_wikipedia_import.py
  python data/importers/polls/holyrood/holyrood_wikipedia_import.py --refresh
"""

from __future__ import annotations

import argparse
import logging
import math
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction

from bs4 import BeautifulSoup, Tag
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from core.db import Database
from core.schema import Poll, PollRow, Pollster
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

# Removing unlisted polls is refused above both of these: a page that has lost
# more polls than this has probably been misread, or now covers another election.
# The share is of the polls stored from the page for one ballot.
MAX_REMOVED_POLLS = 3
MAX_REMOVED_SHARE = Fraction(1, 10)
NO_POLLS_REFUSAL = (
    "the page gave no polls. Check the page structure and URL, or run without"
    " --remove-unlisted."
)


@dataclass
class ParsedScottishPoll:
    """A single poll row parsed from the Wikipedia Scottish Parliament polling table.

    Attributes:
        fieldwork_start: First day of polling fieldwork.
        fieldwork_end: Last day of polling fieldwork.
        pollster_name: Pollster label as shown in the Wikipedia table.
        sample_size: Number of respondents, or None if not shown.
        party_percentages: Mapping of canonical party name → voting intention percentage.
        problems: What looks wrong with the figures; empty when they look right.
    """

    fieldwork_start: date
    fieldwork_end: date
    pollster_name: str
    sample_size: int | None
    party_percentages: dict[str, float] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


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

    Logs a warning, and still returns the poll with its ``problems`` filled in,
    when its shares add up to an odd total or disagree with the page's Lead
    column. A column heading that is not recognised is also logged.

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
        problems = _poll_problems(party_percentages, page_lead)
        for problem in problems:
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
                problems=problems,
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


# A poll's figures as sorted (party name, percentage) pairs. Not a mapping, so a
# stored poll holding two rows for one party still differs from the page.
Figures = tuple[tuple[str, float], ...]

# What makes two polls of one ballot the same: pollster identifier, first and
# last day of fieldwork.
PollKey = tuple[str, date, date]


class RemovalRefusedError(ValueError):
    """The page looks wrong, so stored polls it doesn't list are not removed."""


@dataclass(frozen=True, slots=True)
class PagePoll:
    """One poll on the page, with the figures that would be stored for it.

    Attributes:
        parsed: The poll as parsed.
        key: What identifies it among the stored polls.
        figures: Its figures, leaving out parties the database doesn't have.
    """

    parsed: ParsedScottishPoll
    key: PollKey
    figures: Figures


@dataclass(frozen=True, slots=True)
class StoredPoll:
    """One poll in the database.

    Attributes:
        poll_id: Primary key of the Poll.
        key: What identifies it among the page's polls.
        pollster_name: Display name of its pollster.
        sample_size: Number of respondents, or None if not stored.
        source_url: The page it was imported from, if recorded.
        figures: Its stored figures.
    """

    poll_id: int
    key: PollKey
    pollster_name: str
    sample_size: int | None
    source_url: str | None
    figures: Figures


@dataclass(frozen=True, slots=True)
class PollMatch:
    """A poll on the page and the stored poll it corresponds to."""

    page: PagePoll
    stored: StoredPoll

    @property
    def figures_differ(self) -> bool:
        """Whether the page's figures are not the stored ones."""
        return self.page.figures != self.stored.figures

    @property
    def new_sample_size(self) -> int | None:
        """The page's sample size if it should replace the stored one.

        ``None`` when the two agree or the page shows none: a stored sample size
        is never blanked.
        """
        size = self.page.parsed.sample_size
        return None if size == self.stored.sample_size else size


@dataclass(frozen=True, slots=True)
class PollComparison:
    """How one ballot's polls on the page compare with those stored.

    Attributes:
        new: Polls on the page that are not stored.
        changed_figures: Stored polls whose figures differ. Their sample size may
            differ too.
        changed_sample: Stored polls where only the sample size differs.
        unchanged: Stored polls that agree with the page.
        unlisted: Polls stored from this page that it no longer has, including a
            second stored copy of a poll it lists once.
        other_page: Polls on the page that are stored from another page. They are
            neither updated nor stored again.
        repeated: Further rows for a pollster and dates the page has already
            given. They are not stored.
        unusable: Polls on the page with no party the database has.
    """

    new: list[PagePoll] = field(default_factory=list)
    changed_figures: list[PollMatch] = field(default_factory=list)
    changed_sample: list[PollMatch] = field(default_factory=list)
    unchanged: list[PollMatch] = field(default_factory=list)
    unlisted: list[StoredPoll] = field(default_factory=list)
    other_page: list[PollMatch] = field(default_factory=list)
    repeated: list[PagePoll] = field(default_factory=list)
    unusable: list[PagePoll] = field(default_factory=list)


def _ensure_pollster(session: Session, identifier: str, name: str) -> Pollster:
    """Return an existing Pollster, or add one to ``session`` if absent."""
    pollster = session.execute(
        select(Pollster).where(Pollster.identifier == identifier)
    ).scalar_one_or_none()
    if pollster is None:
        pollster = Pollster(name=name, identifier=identifier)
        session.add(pollster)
        session.flush()
    return pollster


def _stored_polls(session: Session, map_id: int, ballot: str) -> list[StoredPoll]:
    """Read every stored poll of one ballot on a map, from any page, by id."""
    suffix = _pollster_identifier("", ballot)
    polls = session.scalars(
        select(Poll)
        .join(Poll.pollster)
        .where(
            Poll.map_id == map_id,
            Pollster.identifier.endswith(suffix, autoescape=True),
        )
        .options(
            selectinload(Poll.pollster),
            selectinload(Poll.rows).selectinload(PollRow.party),
        )
        .order_by(Poll.id)
    )
    return [
        StoredPoll(
            poll_id=poll.id,
            key=(poll.pollster.identifier, poll.fieldwork_start, poll.fieldwork_end),
            pollster_name=poll.pollster.name,
            sample_size=poll.sample_size,
            source_url=poll.source_url,
            figures=tuple(
                sorted((row.party.name, row.percentage) for row in poll.rows)
            ),
        )
        for poll in polls
    ]


def _pair_polls(
    page: list[PagePoll], stored: list[StoredPoll]
) -> tuple[list[PollMatch], list[PagePoll], list[StoredPoll]]:
    """Pair page polls with stored polls that share one pollster and dates.

    Polls that already agree are paired first, then the rest in order. So when
    several share a key, a refreshed poll keeps its partner next time, and page
    rows don't take turns overwriting one stored poll.

    Args:
        page: Page polls with the same key, in table order.
        stored: Stored polls with that key, by id.

    Returns:
        The pairs, then the page polls and the stored polls left without one.
    """
    pairs: list[PollMatch] = []
    page_left = list(page)
    stored_left = list(stored)

    def same_figures(match: PollMatch) -> bool:
        return not match.figures_differ

    def same_poll(match: PollMatch) -> bool:
        same_size = match.page.parsed.sample_size == match.stored.sample_size
        return same_size and same_figures(match)

    for agrees in (same_poll, same_figures, lambda _match: True):
        for page_poll in list(page_left):
            for stored_poll in stored_left:
                match = PollMatch(page_poll, stored_poll)
                if agrees(match):
                    pairs.append(match)
                    page_left.remove(page_poll)
                    stored_left.remove(stored_poll)
                    break
    return pairs, page_left, stored_left


def compare_polls(
    page: Sequence[PagePoll], stored: Sequence[StoredPoll], source_url: str
) -> PollComparison:
    """Compare the page's polls with the stored ones. Reads and writes nothing.

    Polls correspond when they share a pollster and fieldwork dates, so a
    correction to either on the page shows as one new and one unlisted poll.

    Args:
        page: The page's polls for one ballot, in table order.
        stored: Every stored poll of that ballot on the map, from any page.
        source_url: The page's URL. Only polls stored with exactly this URL can
            be changed or unlisted.

    Returns:
        The comparison, each list in page order and ``unlisted`` by id.
    """
    page_by_key: dict[PollKey, list[PagePoll]] = defaultdict(list)
    for poll in page:
        page_by_key[poll.key].append(poll)
    stored_here: dict[PollKey, list[StoredPoll]] = defaultdict(list)
    stored_elsewhere: dict[PollKey, list[StoredPoll]] = defaultdict(list)
    for stored_poll in stored:
        here = stored_poll.source_url == source_url
        (stored_here if here else stored_elsewhere)[stored_poll.key].append(stored_poll)

    result = PollComparison()
    for key, group in page_by_key.items():
        # Usable rows first, so that a row with no figures never takes the
        # stored poll of one that has them.
        group.sort(key=lambda poll: not poll.figures)
        here_pairs, left, unlisted = _pair_polls(group, stored_here.pop(key, []))
        other_pairs, left, _ = _pair_polls(left, stored_elsewhere[key])
        result.unlisted.extend(unlisted)

        for match in here_pairs:
            if not match.page.figures:
                result.unusable.append(match.page)
            elif match.figures_differ:
                result.changed_figures.append(match)
            elif match.new_sample_size is not None:
                result.changed_sample.append(match)
            else:
                result.unchanged.append(match)
        result.other_page.extend(other_pairs)

        already_stored = bool(here_pairs or other_pairs)
        for poll in left:
            if not poll.figures:
                result.unusable.append(poll)
            elif already_stored:
                result.repeated.append(poll)
            else:
                result.new.append(poll)
                already_stored = True

    for unlisted in stored_here.values():
        result.unlisted.extend(unlisted)
    result.unlisted.sort(key=lambda poll: poll.poll_id)
    return result


def _describe_key(key: PollKey, name: str) -> str:
    """Name a poll by its dates and pollster."""
    return f"{key[1]} to {key[2]} {name}"


def _describe_figures(figures: Figures) -> str:
    """List a poll's figures, e.g. ``"Conservative 18, Labour 27"``."""
    return ", ".join(f"{party} {pct:g}" for party, pct in figures)


def _describe_size(size: int | None) -> str:
    """Write a sample size, or ``"none"``."""
    return "none" if size is None else f"{size:,}"


def _describe_changes(match: PollMatch) -> str:
    """List what the page would change, old and new, e.g. ``"Labour 20 -> 21"``."""

    def shares(figures: Figures, party: str) -> str:
        return " and ".join(f"{pct:g}" for name, pct in figures if name == party)

    changes: list[str] = []
    old, new = match.stored.figures, match.page.figures
    for party in sorted({name for name, _ in (*old, *new)}):
        before, after = shares(old, party), shares(new, party)
        if before != after:
            changes.append(f"{party} {before or 'none'} -> {after or 'none'}")
    if match.new_sample_size is not None:
        changes.append(
            f"sample {_describe_size(match.stored.sample_size)}"
            f" -> {_describe_size(match.new_sample_size)}"
        )
    return ", ".join(changes)


def preview_lines(
    comparison: PollComparison, *, refresh: bool, remove_unlisted: bool
) -> list[str]:
    """Describe a comparison for the reader, one line per poll that isn't unchanged.

    Polls whose figures differ are listed apart from those where only the sample
    size does, and headings say what the chosen options leave undone.

    Args:
        comparison: What :func:`compare_polls` found.
        refresh: Whether stored polls are to be updated.
        remove_unlisted: Whether unlisted polls are to be removed.

    Returns:
        Lines of text, without newlines.
    """
    lines: list[str] = []

    def section(title: str, count: int) -> None:
        if count:
            lines.append(f"{title}: {count}")

    def warn(poll: PagePoll) -> None:
        lines.extend(f"    WARNING: {problem}" for problem in poll.parsed.problems)

    def page_line(poll: PagePoll) -> None:
        name = _describe_key(poll.key, poll.parsed.pollster_name)
        size = _describe_size(poll.parsed.sample_size)
        lines.append(f"  {name}, sample {size}: {_describe_figures(poll.figures)}")
        warn(poll)

    def match_line(match: PollMatch, detail: str) -> None:
        name = _describe_key(match.page.key, match.page.parsed.pollster_name)
        lines.append(f"  #{match.stored.poll_id} {name}: {detail}")
        warn(match.page)

    section("New polls", len(comparison.new))
    for poll in comparison.new:
        page_line(poll)

    not_refreshed = "" if refresh else " (not updated without --refresh)"
    section(f"Changed figures{not_refreshed}", len(comparison.changed_figures))
    for match in comparison.changed_figures:
        match_line(match, _describe_changes(match))
    section(f"Changed sample size only{not_refreshed}", len(comparison.changed_sample))
    for match in comparison.changed_sample:
        match_line(match, _describe_changes(match))

    not_removed = "" if remove_unlisted else " (not removed without --remove-unlisted)"
    section(f"Stored but no longer on the page{not_removed}", len(comparison.unlisted))
    matched = (
        *comparison.changed_figures,
        *comparison.changed_sample,
        *comparison.unchanged,
    )
    kept = {match.stored.key: match.stored.poll_id for match in matched}
    for stored in comparison.unlisted:
        copy_of = (
            f" (another copy of #{kept[stored.key]})" if stored.key in kept else ""
        )
        name = _describe_key(stored.key, stored.pollster_name)
        lines.append(
            f"  #{stored.poll_id} {name}, sample {_describe_size(stored.sample_size)}:"
            f" {_describe_figures(stored.figures)}{copy_of}"
        )

    section("Stored from another page, left alone", len(comparison.other_page))
    for match in comparison.other_page:
        detail = f"stored from {match.stored.source_url or 'an unrecorded source'}"
        changes = _describe_changes(match) if match.page.figures else ""
        match_line(match, f"{detail}; {changes}" if changes else detail)
    section(
        "Same pollster and dates as another row on the page, not stored",
        len(comparison.repeated),
    )
    for poll in comparison.repeated:
        page_line(poll)
    section("No party the database has, left alone", len(comparison.unusable))
    for poll in comparison.unusable:
        page_line(poll)

    lines.append(f"Unchanged: {len(comparison.unchanged)}")
    sizes = sum(match.new_sample_size is not None for match in matched)
    section("Sample sizes to fill or change, in all", sizes)
    return lines


def removal_refusal(
    comparison: PollComparison, stored: Sequence[StoredPoll], source_url: str
) -> str | None:
    """Say why the unlisted polls should not be removed, if they shouldn't.

    Args:
        comparison: What :func:`compare_polls` found.
        stored: The stored polls it was given.
        source_url: The page URL it was given.

    Returns:
        The reason and what to do about it, or ``None`` if removal is safe or
        there is nothing to remove.
    """
    from_page = sum(poll.source_url == source_url for poll in stored)
    unlisted = len(comparison.unlisted)
    if not unlisted:
        return None
    if unlisted == from_page:
        reason = f"the page lists none of the polls stored from it ({from_page})"
    elif unlisted > MAX_REMOVED_POLLS and unlisted > MAX_REMOVED_SHARE * from_page:
        reason = (
            f"it would delete {unlisted} of the {from_page} polls stored from the"
            f" page, more than {MAX_REMOVED_POLLS} and more than"
            f" {float(MAX_REMOVED_SHARE):.0%}"
        )
    else:
        return None
    return (
        f"{reason}. Check that {source_url} still covers the same election and that"
        " its table was read correctly, or run without --remove-unlisted."
    )


def _report_refusal(reason: str, *, dry_run: bool) -> None:
    """Print that removal would be refused, or refuse it outside a dry run.

    Raises:
        RemovalRefusedError: If this is not a dry run.
    """
    if not dry_run:
        raise RemovalRefusedError(f"Refused, nothing written: {reason}")
    print(f"REMOVAL WOULD BE REFUSED, and nothing written: {reason}")


def _apply_comparison(
    session: Session,
    comparison: PollComparison,
    *,
    map_id: int,
    party_ids: Mapping[str, int],
    ballot: str,
    source_url: str,
    refresh: bool,
    remove_unlisted: bool,
) -> None:
    """Add a comparison's writes to ``session``, whose owner commits them."""

    def rows(poll: PagePoll) -> list[PollRow]:
        return [
            PollRow(party_id=party_ids[party], percentage=pct)
            for party, pct in poll.figures
        ]

    if refresh:
        for match in (*comparison.changed_figures, *comparison.changed_sample):
            poll = session.get_one(Poll, match.stored.poll_id)
            if match.figures_differ:
                poll.rows = rows(match.page)
            if match.new_sample_size is not None:
                poll.sample_size = match.new_sample_size

    if remove_unlisted:
        for stored in comparison.unlisted:
            session.delete(session.get_one(Poll, stored.poll_id))

    label = "Holyrood list" if ballot == BALLOT_LIST else "Holyrood"
    for page_poll in comparison.new:
        parsed = page_poll.parsed
        pollster = _ensure_pollster(
            session, page_poll.key[0], f"{parsed.pollster_name} ({label})"
        )
        session.add(
            Poll(
                pollster_id=pollster.id,
                map_id=map_id,
                fieldwork_start=parsed.fieldwork_start,
                fieldwork_end=parsed.fieldwork_end,
                sample_size=parsed.sample_size,
                source_url=source_url,
                rows=rows(page_poll),
            )
        )


def commit_polls(
    db: Database,
    polls: list[ParsedScottishPoll],
    *,
    map_name: str = DEFAULT_MAP_NAME,
    ballot: str = BALLOT_CONSTITUENCY,
    source_url: str = WIKI_URL,
    dry_run: bool = False,
    refresh: bool = False,
    remove_unlisted: bool = False,
) -> dict[str, int]:
    """Compare the parsed polls with the stored ones, print that, then write.

    Each poll is linked to a per-pollster record derived from the pollster name
    in the Wikipedia table.  Constituency polls use identifier
    ``<slug>_holyrood``; list polls use ``<slug>_holyrood_list``.
    A poll that is already stored (matched by pollster, map, and fieldwork dates)
    is skipped unless ``refresh`` is set. Everything is written in one
    transaction, so a failure changes nothing.

    Args:
        db: Active database connection.
        polls: Parsed polls to import: all of the page's polls for ``ballot``.
        map_name: Name of the Holyrood constituency map to link polls to.
        ballot: Which ballot the polls are for.
        source_url: URL of the data source (stored on each new Poll row). Only
            polls stored from this URL are updated or removed.
        dry_run: If ``True``, print the comparison without writing to the DB.
        refresh: Give stored polls the page's figures and sample size, keeping
            their ids. A sample size the page doesn't show is kept.
        remove_unlisted: Delete polls stored from this page that it no longer has.

    Returns:
        Counts of polls ``"created"``, ``"updated"``, ``"removed"`` and
        ``"skipped"`` (stored already, or repeated on the page), and of
        ``"unknown_parties"`` figures ignored. For a dry run, what a real run
        with the same options would do: write nothing, if removal is refused.

    Raises:
        ValueError: If the map doesn't exist.
        RemovalRefusedError: If ``remove_unlisted`` is set and ``polls`` is
            empty, or :func:`removal_refusal` gives a reason. Nothing is
            written. A dry run prints that reason instead of raising.
    """
    poll_map = db.get_map_by_name(map_name)
    if poll_map is None:
        raise ValueError(f"Map not found: {map_name!r}")

    party_ids = {party.name: party.id for party in db.get_all_parties()}
    unknown_parties = 0
    page: list[PagePoll] = []
    for parsed in polls:
        figures: list[tuple[str, float]] = []
        for party_name, pct in parsed.party_percentages.items():
            if party_name in party_ids:
                figures.append((party_name, pct))
            else:
                unknown_parties += 1
                print(f"  WARNING: party not found in DB: {party_name!r}")
        identifier = _pollster_identifier(parsed.pollster_name, ballot)
        key = (identifier, parsed.fieldwork_start, parsed.fieldwork_end)
        page.append(PagePoll(parsed, key, tuple(sorted(figures))))

    with db.session() as session:
        stored = _stored_polls(session, poll_map.id, ballot)
        comparison = compare_polls(page, stored, source_url)
        for line in preview_lines(
            comparison, refresh=refresh, remove_unlisted=remove_unlisted
        ):
            print(line)
        refusal: str | None = None
        if remove_unlisted:
            refusal = (
                removal_refusal(comparison, stored, source_url)
                if polls
                else NO_POLLS_REFUSAL
            )
        if refusal:
            _report_refusal(refusal, dry_run=dry_run)
        if not dry_run:
            _apply_comparison(
                session,
                comparison,
                map_id=poll_map.id,
                party_ids=party_ids,
                ballot=ballot,
                source_url=source_url,
                refresh=refresh,
                remove_unlisted=remove_unlisted,
            )

    changed = len(comparison.changed_figures) + len(comparison.changed_sample)
    updated = changed if refresh and not refusal else 0
    return {
        "created": 0 if refusal else len(comparison.new),
        "updated": updated,
        "removed": len(comparison.unlisted) if remove_unlisted and not refusal else 0,
        "skipped": changed
        - updated
        + len(comparison.unchanged)
        + len(comparison.other_page)
        + len(comparison.repeated),
        "unknown_parties": unknown_parties,
    }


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
        help="Print the comparison with the stored polls without writing anything",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Update stored polls whose figures or sample size differ from the page",
    )
    parser.add_argument(
        "--remove-unlisted",
        action="store_true",
        help=(
            "Delete polls stored from this page that it no longer lists; refused if"
            " that is too many of them"
        ),
    )
    args = parser.parse_args()

    print(f"Fetching: {args.url}")
    html = fetch_html(args.url)

    polls = parse_polls(html, ballot=args.ballot)
    print(f"Parsed {len(polls)} {args.ballot} VI polls from Wikipedia table")

    if not polls:
        print("No polls found — check the page structure or URL")
        if args.remove_unlisted:
            try:
                _report_refusal(NO_POLLS_REFUSAL, dry_run=args.dry_run)
            except RemovalRefusedError as err:
                raise SystemExit(str(err)) from err
        return

    db = Database()
    try:
        counts = commit_polls(
            db,
            polls,
            map_name=args.map_name,
            ballot=args.ballot,
            source_url=args.url,
            dry_run=args.dry_run,
            refresh=args.refresh,
            remove_unlisted=args.remove_unlisted,
        )
    except RemovalRefusedError as err:
        raise SystemExit(str(err)) from err

    summary = " ".join(f"{name}={count}" for name, count in counts.items())
    print(f"{'Would be' if args.dry_run else 'Done'}: {summary}")
    if args.dry_run:
        print("Dry-run: no data written")


if __name__ == "__main__":
    main()
