#!/usr/bin/env python3
"""Repair stored Westminster polls that an importer once read wrongly.

It also removes the few stored polls that don't belong in the average, each with its
reason (``POLLS_TO_REMOVE``).

Finds stored polls whose national row is missing or doesn't add up, or whose
regional rows can't be right: SNP or Plaid Cymru shares in the wrong nation, or a
region with rows or respondents but no shares. A few polls whose fault doesn't show in their
own rows are listed by id (``KNOWN_FAULTY_POLLS``). Each one's own source file is
downloaded and parsed again with today's importer, and the differences are printed by
poll id. ``--poll`` reads the named polls again whether or not a fault shows.

Only polls from the pollsters in ``READERS`` are checked. Any other pollster's
(Focaldata, Deltapoll, Techne and Lord Ashcroft) are skipped without a message, even
when ``--poll`` names one.

A poll is left alone, with the reason, when its file can't be read, belongs to
another poll, or still gives figures that fail the same tests. Rows are only ever
changed under the existing poll id, and no poll is added.

A poll is removed only when its id and its source URL are both the listed ones. If a
listed id holds a poll with another URL, the database isn't the one the list was written
for: a dry run says so, and ``--apply`` stops before downloading or writing anything.

Nothing is written without ``--apply``: the database is opened read-only. The
database is always named on the command line and never taken from ``.env``. Back it
up first (``scripts/backup_db.py``), and rerun the model and export afterwards.

Usage:
    python data/scripts/repair_westminster_polls.py --database PATH
    python data/scripts/repair_westminster_polls.py --database PATH --poll 205
    python data/scripts/repair_westminster_polls.py --database PATH --apply
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import defaultdict
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from importers.polls.bases import (
    ParsedBase,
    PlannedPollBase,
    RegionRef,
    plan_poll_bases,
)
from importers.polls.sanity import (
    national_total_problem,
    regional_alignment_problem,
    regional_basis_problem,
)
from importers.polls.westminster import (
    bmg_research_import,
    find_out_now_import,
    ipsos_import,
    more_in_common_import,
    opinium_import,
    survation_import,
    yougov_import,
)

# Survation polls of September to December 2026 stored without Restore Britain in
# Other. Their totals are still 97 to 99, so nothing in the rows gives them away. The
# ids are the live database's, so they count only for a Survation poll.
KNOWN_FAULTY_POLLS = frozenset({1797, 1798, 1800, 2263, 2267, 2273, 2278, 2284})

_LED_BY_LOWE = (
    "client poll for Restore Britain, asking how people would vote if there was a party"
    " led by Rupert Lowe MP. The pollster says not to compare it directly with its"
    " standard tracker. The stored figures include don't-knows and leave out that"
    " party's share"
)
_DAY_AFTER_LAUNCH = (
    "client poll for Restore Britain, asking how people would vote the day after"
    " that party's launch. The stored figures include don't-knows and leave out that"
    " party's share. The file's adjusted sheet is usable, and the file has no"
    " warning about comparing it with the standard tracker"
)

# Stored polls that don't belong in the average: id -> (source URL, why). The ids are
# the live database's, so each counts only together with its URL.
POLLS_TO_REMOVE: Mapping[int, tuple[str, str]] = {
    246: (
        "https://cms.findoutnow.co.uk/app/uploads/2025/11/Lowe-party-polling.xlsx",
        _LED_BY_LOWE,
    ),
    248: (
        "https://cms.findoutnow.co.uk/app/uploads/2026/02/Restore-Britain-Feb-2026.xlsx",
        _DAY_AFTER_LAUNCH,
    ),
    252: (
        "https://www.moreincommon.org.uk/media/liypeb5n/sunday-times-polling-of-16-17.xlsx",
        "poll of 16 and 17-year-olds only",
    ),
    259: (
        "https://cms.findoutnow.co.uk/app/uploads/2026/01/Lowe-party-polling-Jan-2026.xlsx",
        _LED_BY_LOWE,
    ),
}

# Every party a complete national row holds.
_GB_PARTIES = frozenset(opinium_import.PARTY_NAME_MAP.values())

# (region id, or None for the national row; party id) -> share
type Shares = dict[tuple[int | None, int], float]
type BaseRow = tuple[int | None, int | None, int | None, str, bool]


@dataclass(frozen=True, slots=True)
class SourcePoll:
    """A pollster's file as its importer reads it, with regions spelled out.

    Attributes:
        fieldwork_start: First day of fieldwork.
        fieldwork_end: Last day of fieldwork.
        sample_size: The sample size stored on the poll.
        national: Party name -> national share.
        regional: Internal region name -> party name -> share.
        bases: The parsed column bases.
    """

    fieldwork_start: date
    fieldwork_end: date
    sample_size: int
    national: Mapping[str, float]
    regional: Mapping[str, Mapping[str, float]]
    bases: Sequence[ParsedBase]


@dataclass(frozen=True, slots=True)
class StoredPoll:
    """A poll as the database holds it.

    Attributes:
        id: ``polls.id``.
        pollster: The pollster's identifier.
        fieldwork_start: First day of fieldwork.
        fieldwork_end: Last day of fieldwork.
        sample_size: ``polls.sample_size``.
        source_url: Where its figures were imported from.
        shares: Its ``poll_rows``.
        bases: Its ``poll_bases``.
        region_names: Its map's region names by id.
        party_names: Every party's name by id.
        regions: Its map's regions by name.
    """

    id: int
    pollster: str
    fieldwork_start: date
    fieldwork_end: date
    sample_size: int
    source_url: str | None
    shares: Shares
    bases: frozenset[BaseRow]
    region_names: Mapping[int, str]
    party_names: Mapping[int, str]
    regions: Mapping[str, RegionRef]

    @property
    def has_regional_rows(self) -> bool:
        return any(region is not None for region, _party in self.shares)

    def national(self) -> dict[str, float]:
        """Return the national shares by party name."""
        return {
            self.party_names[party]: share
            for (region, party), share in self.shares.items()
            if region is None
        }

    def regional(self) -> dict[str, dict[str, float]]:
        """Return the regional shares by region name then party name."""
        result: dict[str, dict[str, float]] = defaultdict(dict)
        for (region, party), share in self.shares.items():
            if region is not None:
                result[self.region_names[region]][self.party_names[party]] = share
        return dict(result)


@dataclass(frozen=True, slots=True)
class Repair:
    """What to do about one faulty poll.

    Attributes:
        poll: The poll as stored.
        faults: What is wrong with it.
        shares: Its rows once repaired, or None when it can't be.
        bases: Its bases once repaired, or None when it can't be.
        problem: Why it can't be repaired.
    """

    poll: StoredPoll
    faults: Sequence[str]
    shares: Shares | None = None
    bases: Sequence[PlannedPollBase] | None = None
    problem: str | None = None

    @property
    def is_changed(self) -> bool:
        if self.shares is None or self.bases is None:
            return False
        return (
            self.shares != self.poll.shares or _base_rows(self.bases) != self.poll.bases
        )


@dataclass(frozen=True, slots=True)
class Removal:
    """A stored poll to delete.

    Attributes:
        poll: The poll as stored.
        reason: Why it doesn't belong in the database.
    """

    poll: StoredPoll
    reason: str


type SourceReader = Callable[[StoredPoll], SourcePoll]


# ── Reading the pollsters' files ─────────────────────────────────────────────


def _split_national(
    party_shares: Mapping[str, Mapping[str, float]], national_key: str
) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    """Split party -> region -> share into the national and regional shares."""
    national: dict[str, float] = {}
    regional: dict[str, dict[str, float]] = {}
    for party, shares in party_shares.items():
        for region, share in shares.items():
            if region == national_key:
                national[party] = share
            else:
                regional.setdefault(region, {})[party] = share
    return national, regional


def _spell_out(
    regional: Mapping[str, Mapping[str, float]],
    macro_regions: Mapping[str, Collection[str]],
) -> dict[str, Mapping[str, float]]:
    """Give each internal region its macro region's shares."""
    return {
        region: shares
        for macro, shares in regional.items()
        for region in macro_regions[macro]
    }


def _read_yougov(poll: StoredPoll, url: str) -> SourcePoll:
    # Two merged MRP releases print no regional table and are stored without
    # regional rows; only their national row can be read.
    parsed = yougov_import.parse_poll(
        yougov_import.extract_pdf_text(url), is_national_only=not poll.has_regional_rows
    )
    _none, regional = _split_national(parsed.party_macro_percentages, "")
    return SourcePoll(
        parsed.fieldwork_start,
        parsed.fieldwork_end,
        parsed.sample_size,
        parsed.party_percentages,
        _spell_out(regional, yougov_import.MACRO_TO_INTERNAL_REGIONS),
        parsed.bases,
    )


def _read_ipsos(poll: StoredPoll, url: str) -> SourcePoll:
    parsed = ipsos_import.fetch_parsed_poll(url)
    _none, regional = _split_national(parsed.party_region_percentages, "")
    return SourcePoll(
        parsed.fieldwork_start,
        parsed.fieldwork_end,
        parsed.sample_size,
        parsed.party_percentages,
        _spell_out(regional, ipsos_import.MACRO_REGION_TO_INTERNAL),
        parsed.bases,
    )


def _read_opinium(poll: StoredPoll, url: str) -> SourcePoll:
    parsed = opinium_import.fetch_parsed_poll(url, year_hint=poll.fieldwork_end.year)
    national, regional = _split_national(
        parsed.party_macro_percentages, opinium_import.NATIONAL_KEY
    )
    return SourcePoll(
        parsed.fieldwork_start,
        parsed.fieldwork_end,
        parsed.sample_size,
        national,
        _spell_out(regional, opinium_import.MACRO_TO_INTERNAL_REGIONS),
        parsed.bases,
    )


def _read_by_region(poll: StoredPoll, url: str) -> SourcePoll:
    """Read a pollster whose importer gives internal regions directly."""
    parsed: (
        bmg_research_import.ParsedPoll
        | find_out_now_import.ParsedPoll
        | more_in_common_import.ParsedPoll
        | survation_import.ParsedPoll
    )
    year = poll.fieldwork_end.year
    if poll.pollster == "bmg_research":
        parsed = bmg_research_import.fetch_parsed_poll(url, year_hint=year)
        national_key = bmg_research_import.NATIONAL_KEY
    elif poll.pollster == "find_out_now":
        parsed = find_out_now_import.fetch_parsed_poll(url, year_hint=year)
        national_key = find_out_now_import.NATIONAL_KEY
    elif poll.pollster == "more_in_common":
        parsed = more_in_common_import.fetch_parsed_poll(url, year_hint=year)
        national_key = more_in_common_import.NATIONAL_KEY
    else:
        parsed = survation_import.fetch_parsed_poll(url, year_hint=year)
        national_key = survation_import.NATIONAL_KEY
    national, regional = _split_national(parsed.party_region_percentages, national_key)
    return SourcePoll(
        parsed.fieldwork_start,
        parsed.fieldwork_end,
        parsed.sample_size,
        national,
        regional,
        parsed.bases,
    )


READERS: Mapping[str, Callable[[StoredPoll, str], SourcePoll]] = {
    "bmg_research": _read_by_region,
    "find_out_now": _read_by_region,
    "ipsos": _read_ipsos,
    "more_in_common": _read_by_region,
    "opinium": _read_opinium,
    "survation": _read_by_region,
    "yougov": _read_yougov,
}


def read_source(poll: StoredPoll) -> SourcePoll:
    """Download and parse a stored poll's source file.

    Raises:
        ValueError: If the poll has no source URL, or its file isn't one its
            importer can read.
        OSError: If the file can't be downloaded.
    """
    if not poll.source_url:
        raise ValueError("no source URL stored")
    return READERS[poll.pollster](poll, poll.source_url)


# ── Reading the database ─────────────────────────────────────────────────────


def connect(path: Path, *, is_writable: bool) -> sqlite3.Connection:
    """Open an existing database file, read-only unless told otherwise.

    Raises:
        sqlite3.OperationalError: If the file doesn't exist or can't be opened.
    """
    mode = "rw" if is_writable else "ro"
    connection = sqlite3.connect(
        f"{path.resolve().as_uri()}?mode={mode}", uri=True, isolation_level=None
    )
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _stored_shares(connection: sqlite3.Connection, poll_id: int) -> Shares:
    rows = connection.execute(
        "SELECT region_id, party_id, percentage FROM poll_rows WHERE poll_id = ?",
        (poll_id,),
    )
    return {(region, party): share for region, party, share in rows}


def _stored_bases(connection: sqlite3.Connection, poll_id: int) -> frozenset[BaseRow]:
    rows = connection.execute(
        "SELECT region_id, unweighted_n, weighted_n, kind, split_from_macro"
        " FROM poll_bases WHERE poll_id = ?",
        (poll_id,),
    )
    return frozenset((r, u, w, kind, bool(split)) for r, u, w, kind, split in rows)


def _base_rows(bases: Sequence[PlannedPollBase]) -> frozenset[BaseRow]:
    return frozenset(
        (b.region_id, b.unweighted_n, b.weighted_n, b.kind, b.split_from_macro)
        for b in bases
    )


def stored_polls(
    connection: sqlite3.Connection, poll_ids: Collection[int] = ()
) -> Iterator[StoredPoll]:
    """Yield the stored polls of every pollster in :data:`READERS`, by id.

    Args:
        connection: The database.
        poll_ids: Only these polls, when given.
    """
    party_names = dict(connection.execute("SELECT id, name FROM parties"))
    regions_by_map: dict[int, dict[str, RegionRef]] = defaultdict(dict)
    for map_id, region_id, name, population in connection.execute(
        "SELECT map_id, id, name, population FROM regions"
    ):
        regions_by_map[map_id][name] = RegionRef(region_id, name, population)
    polls = connection.execute(
        "SELECT polls.id, identifier, map_id, fieldwork_start, fieldwork_end,"
        " sample_size, source_url FROM polls"
        " JOIN pollsters ON pollsters.id = polls.pollster_id ORDER BY polls.id"
    ).fetchall()
    for poll_id, pollster, map_id, start, end, sample_size, url in polls:
        if pollster not in READERS or (poll_ids and poll_id not in poll_ids):
            continue
        regions = regions_by_map[map_id]
        yield StoredPoll(
            id=poll_id,
            pollster=pollster,
            fieldwork_start=date.fromisoformat(start),
            fieldwork_end=date.fromisoformat(end),
            sample_size=sample_size,
            source_url=url,
            shares=_stored_shares(connection, poll_id),
            bases=_stored_bases(connection, poll_id),
            region_names={ref.id: ref.name for ref in regions.values()},
            party_names=party_names,
            regions=regions,
        )


# ── Finding faults and planning repairs ──────────────────────────────────────


# These importers look every region's column up by its printed name, so a stray SNP or
# Plaid Cymru share elsewhere is what the pollster published, not a shifted column.
_COLUMNS_FOUND_BY_NAME = frozenset({"find_out_now", "more_in_common"})


def _alignment_problem(
    poll: StoredPoll, regional: Mapping[str, Mapping[str, float]]
) -> str | None:
    if poll.pollster in _COLUMNS_FOUND_BY_NAME:
        return None
    return regional_alignment_problem(regional)


def find_faults(poll: StoredPoll) -> list[str]:
    """Describe what is wrong with a stored poll's rows; empty when nothing is."""
    faults: list[str] = []
    national = poll.national()
    if not national:
        faults.append("no national row")
    elif national_total_problem(national):
        faults.append(f"national row sums to {sum(national.values()):g}")

    regional = poll.regional()
    alignment = _alignment_problem(poll, regional)
    if alignment is not None:
        faults.append(alignment)
    # Northern Ireland is left out: GB polls print the column with no shares.
    counted = {
        poll.region_names[region]
        for region, *_rest in poll.bases
        if region is not None and poll.has_regional_rows
    }
    empty = sorted(
        region
        for region in counted | regional.keys()
        if region != "Northern Ireland" and not any(regional.get(region, {}).values())
    )
    if empty:
        faults.append(f"no shares in {', '.join(empty)}")
    if poll.pollster == "survation" and poll.id in KNOWN_FAULTY_POLLS:
        faults.append("known to leave Restore Britain out of Other")
    return faults


def _source_problem(poll: StoredPoll, source: SourcePoll) -> str | None:
    """Say why a parsed file can't be trusted to repair *poll*, or None."""
    stored = (poll.fieldwork_start, poll.fieldwork_end, poll.sample_size)
    found = (source.fieldwork_start, source.fieldwork_end, source.sample_size)
    if stored != found:
        return "the file is for another poll: {} to {}, sample {}".format(*found)
    if poll.has_regional_rows and not source.regional:
        return "no regional table read"
    # A file with no row for a party falls short by a share nobody can know, so
    # its total proves nothing.
    is_complete = source.national.keys() >= _GB_PARTIES
    # A region with no shares at all wasn't polled. In Northern Ireland most of the
    # vote goes to parties outside these eight, so its total proves nothing.
    published = {
        region: shares
        for region, shares in source.regional.items()
        if region != "Northern Ireland" and any(shares.values())
    }
    return (
        (national_total_problem(source.national) if is_complete else None)
        or _alignment_problem(poll, source.regional)
        or regional_basis_problem(published, source.national)
    )


def _repaired_shares(poll: StoredPoll, source: SourcePoll) -> Shares:
    """Return the poll's rows as the source gives them.

    A stored row for a region the source doesn't cover (Northern Ireland) is
    kept. Within the regions it covers, a party it prints no row for goes.
    """
    party_ids = {name: party for party, name in poll.party_names.items()}
    shares: Shares = {
        (None, party_ids[party]): share for party, share in source.national.items()
    }
    for region, parties in source.regional.items():
        for party, share in parties.items():
            shares[poll.regions[region].id, party_ids[party]] = share
    covered = {None, *(poll.regions[region].id for region in source.regional)}
    kept = {key: s for key, s in poll.shares.items() if key[0] not in covered}
    return kept | shares


def plan_repair(
    poll: StoredPoll, faults: Sequence[str], read: SourceReader = read_source
) -> Repair:
    """Read a faulty poll's source file and work out its repaired rows."""
    try:
        source = read(poll)
        problem = _source_problem(poll, source)
        if problem is not None:
            return Repair(poll, faults, problem=problem)
        bases = plan_poll_bases(source.bases, poll.regions)
    # A pollster's file can break in a parser in any way; one bad file must not
    # stop the rest.
    except Exception as exc:  # noqa: BLE001 - reported against the poll
        return Repair(poll, faults, problem=f"{type(exc).__name__}: {exc}")
    return Repair(poll, faults, _repaired_shares(poll, source), bases)


def plan_removals(
    connection: sqlite3.Connection, poll_ids: Collection[int] = ()
) -> tuple[list[Removal], list[str]]:
    """Find the polls of :data:`POLLS_TO_REMOVE` that are still stored.

    Args:
        connection: The database.
        poll_ids: Only these polls, when given.

    Returns:
        ``(removals, mismatches)``: the polls to delete, and a description of each
        listed id that holds a poll with another source URL.
    """
    removals: list[Removal] = []
    mismatches: list[str] = []
    for poll_id, (url, reason) in POLLS_TO_REMOVE.items():
        if poll_ids and poll_id not in poll_ids:
            continue
        row = connection.execute(
            "SELECT source_url FROM polls WHERE id = ?", (poll_id,)
        ).fetchone()
        if row is None:
            continue
        if row[0] != url:
            mismatches.append(f"poll {poll_id} is from {row[0]}, not {url}")
            continue
        removals += [Removal(p, reason) for p in stored_polls(connection, [poll_id])]
    return removals, mismatches


# ── Reporting ────────────────────────────────────────────────────────────────


def _change_lines(repair: Repair) -> Iterator[str]:
    """Yield one line per region whose rows or bases change."""
    poll = repair.poll
    new = repair.shares or {}
    changes: dict[int | None, list[str]] = defaultdict(list)
    for key in sorted(poll.shares.keys() | new.keys(), key=lambda k: (k[0] or 0, k[1])):
        before, after = poll.shares.get(key), new.get(key)
        if before != after:
            region, party = key
            changes[region].append(
                f"{poll.party_names[party]}"
                f" {'no row' if before is None else format(before, 'g')}"
                f" -> {'no row' if after is None else format(after, 'g')}"
            )
    for region, texts in changes.items():
        name = "National" if region is None else poll.region_names[region]
        total = sum(share for (r, _party), share in new.items() if r == region)
        yield f"    {name}: {'; '.join(texts)} (sum {total:g})"
    new_bases = _base_rows(repair.bases or ())
    if new_bases != poll.bases:
        yield (
            f"    bases: {len(poll.bases)} rows -> {len(new_bases)},"
            f" {len(new_bases - poll.bases)} of them new or changed"
        )


def print_repair(repair: Repair) -> None:
    """Print one poll's faults and its proposed rows, or why there are none."""
    poll = repair.poll
    print(
        f"poll {poll.id} {poll.pollster} {poll.fieldwork_start} to {poll.fieldwork_end}"
    )
    print(f"    fault: {'; '.join(repair.faults)}")
    if repair.problem is not None:
        print(f"    NOT REPAIRED: {repair.problem} ({poll.source_url})")
    elif not repair.is_changed:
        print("    nothing left to do: the source gives the stored rows")
    else:
        for line in _change_lines(repair):
            print(line)


def print_removal(removal: Removal) -> None:
    """Print a poll to be removed, with every row that would go."""
    poll = removal.poll
    print(
        f"poll {poll.id} {poll.pollster} {poll.fieldwork_start} to {poll.fieldwork_end}"
    )
    print(f"    REMOVE: {removal.reason} ({poll.source_url})")
    regions = poll.regional()
    for name, shares in [("National", poll.national()), *sorted(regions.items())]:
        if any(shares.values()):
            listed = "; ".join(f"{party} {share:g}" for party, share in shares.items())
            print(f"    {name}: {listed} (sum {sum(shares.values()):g})")
    empty = sorted(name for name, shares in regions.items() if not any(shares.values()))
    if empty:
        print(f"    only zeros in {', '.join(empty)}")
    print(f"    deletes {len(poll.shares)} rows and {len(poll.bases)} bases")


def _print_summary(repairs: Sequence[Repair], removals: Sequence[Removal]) -> None:
    by_pollster: dict[str, dict[str, list[int]]] = defaultdict(
        lambda: {"to repair": [], "unchanged": [], "not repaired": []}
    )
    for repair in repairs:
        outcome = (
            "not repaired"
            if repair.problem is not None
            else "to repair"
            if repair.is_changed
            else "unchanged"
        )
        by_pollster[repair.poll.pollster][outcome].append(repair.poll.id)
    print("\nSummary")
    for pollster, outcomes in sorted(by_pollster.items()):
        for outcome, ids in outcomes.items():
            if ids:
                print(f"    {pollster}: {len(ids)} {outcome}: {ids}")
    if removals:
        print(f"    {len(removals)} to remove: {[r.poll.id for r in removals]}")


# ── Writing ──────────────────────────────────────────────────────────────────


def _write_shares(connection: sqlite3.Connection, repair: Repair) -> None:
    old, new = repair.poll.shares, repair.shares or {}
    poll_id = repair.poll.id
    connection.executemany(
        "DELETE FROM poll_rows WHERE poll_id = ? AND region_id IS ? AND party_id = ?",
        [(poll_id, *key) for key in old.keys() - new.keys()],
    )
    connection.executemany(
        "UPDATE poll_rows SET percentage = ?"
        " WHERE poll_id = ? AND region_id IS ? AND party_id = ?",
        [
            (share, poll_id, *key)
            for key, share in new.items()
            if key in old and old[key] != share
        ],
    )
    connection.executemany(
        "INSERT INTO poll_rows (poll_id, region_id, party_id, percentage)"
        " VALUES (?, ?, ?, ?)",
        [(poll_id, *key, share) for key, share in new.items() if key not in old],
    )


def _write_bases(connection: sqlite3.Connection, repair: Repair) -> None:
    rows = _base_rows(repair.bases or ())
    if rows == repair.poll.bases:
        return
    connection.execute("DELETE FROM poll_bases WHERE poll_id = ?", (repair.poll.id,))
    connection.executemany(
        "INSERT INTO poll_bases (poll_id, region_id, unweighted_n, weighted_n, kind,"
        " split_from_macro) VALUES (?, ?, ?, ?, ?, ?)",
        [(repair.poll.id, *row) for row in rows],
    )


def _require_unchanged(connection: sqlite3.Connection, poll: StoredPoll) -> None:
    if (
        _stored_shares(connection, poll.id) != poll.shares
        or _stored_bases(connection, poll.id) != poll.bases
    ):
        raise RuntimeError(f"poll {poll.id} changed while it was being read")


def _delete_poll(connection: sqlite3.Connection, poll: StoredPoll) -> None:
    # Anything else that ever comes to refer to a poll makes the last of these fail on
    # its foreign key, which rolls the whole write back.
    connection.execute("DELETE FROM poll_rows WHERE poll_id = ?", (poll.id,))
    connection.execute("DELETE FROM poll_bases WHERE poll_id = ?", (poll.id,))
    deleted = connection.execute(
        "DELETE FROM polls WHERE id = ? AND source_url = ?", (poll.id, poll.source_url)
    )
    if deleted.rowcount != 1:
        raise RuntimeError(f"poll {poll.id} changed while it was being read")


def apply_changes(
    connection: sqlite3.Connection,
    repairs: Sequence[Repair],
    removals: Sequence[Removal] = (),
) -> tuple[int, int]:
    """Write every changed repair and every removal in one transaction.

    Args:
        connection: A writable connection from :func:`connect`.
        repairs: The planned repairs; those with nothing to change are skipped.
        removals: The polls to delete, with their rows and bases.

    Returns:
        ``(repaired, removed)``: how many polls were changed and deleted.

    Raises:
        RuntimeError: If a poll changed since it was planned. Nothing is written.
        sqlite3.IntegrityError: If something else refers to a poll being removed.
            Nothing is written.
    """
    changed = [repair for repair in repairs if repair.is_changed]
    connection.execute("BEGIN IMMEDIATE")
    try:
        for repair in changed:
            _require_unchanged(connection, repair.poll)
            _write_shares(connection, repair)
            _write_bases(connection, repair)
        for removal in removals:
            _require_unchanged(connection, removal.poll)
            _delete_poll(connection, removal.poll)
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")
    return len(changed), len(removals)


def run(
    database: Path,
    *,
    is_apply: bool = False,
    poll_ids: Collection[int] = (),
    read: SourceReader = read_source,
) -> int:
    """Find, plan and print the repairs and removals, and write them when asked.

    Args:
        database: The database file.
        is_apply: Write the changes. Otherwise the file is only read.
        poll_ids: Only look at these polls, when given, and read them again even
            when no fault shows.
        read: How to get a poll's source file; replaced in tests.

    Returns:
        The number of polls repaired or removed; 0 in a dry run.

    Raises:
        RuntimeError: When writing, if an id listed for removal holds another poll, or
            a poll changed since it was planned. Nothing is written.
    """
    mode = "will be written to" if is_apply else "opened read-only"
    print(f"Database: {database.resolve()} ({mode})")
    repairs: list[Repair] = []
    with closing(connect(database, is_writable=False)) as connection:
        removals, mismatches = plan_removals(connection, poll_ids)
        if is_apply and mismatches:
            raise RuntimeError(
                f"nothing written: {'; '.join(mismatches)}, so this isn't the database"
                " the removal list was written for"
            )
        removed_ids = {removal.poll.id for removal in removals}
        for poll in stored_polls(connection, poll_ids):
            if poll.id in removed_ids:
                continue
            faults = find_faults(poll)
            if faults or poll_ids:
                repair = plan_repair(poll, faults or ["none found"], read)
                print_repair(repair)
                repairs.append(repair)
    for removal in removals:
        print_removal(removal)
    for mismatch in mismatches:
        print(f"NOT REMOVED: {mismatch}")
    _print_summary(repairs, removals)
    if not is_apply:
        print("Dry run: nothing written")
        return 0
    with closing(connect(database, is_writable=True)) as connection:
        repaired, removed = apply_changes(connection, repairs, removals)
    print(f"Repaired {repaired} polls and removed {removed} in {database.resolve()}")
    return repaired + removed


def main(argv: list[str] | None = None) -> int:
    """Run the repair; return the process exit code.

    Args:
        argv: Command-line arguments; defaults to ``sys.argv[1:]``.
    """
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--database", type=Path, required=True, help="The SQLite file to repair"
    )
    parser.add_argument(
        "--poll",
        type=int,
        action="append",
        default=[],
        metavar="ID",
        help="Only this poll, read again even if no fault shows; may be repeated",
    )
    parser.add_argument(
        "--apply", action="store_true", help="Write the changes (default: only print)"
    )
    args = parser.parse_args(argv)
    try:
        run(args.database, is_apply=args.apply, poll_ids=args.poll)
    except (sqlite3.Error, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
