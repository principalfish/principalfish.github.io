"""Import Scottish Parliament (Holyrood) election results into the database.

Imports constituency results (73 FPTP seats) and regional list results
(56 d'Hondt seats, 7 per region) for the 2011, 2016, 2021 and 2026 elections.

Data files are expected in inputs/holyrood/:
    holyrood-2011.json    — 2011 constituency results
    holyrood-2016.json    — 2016 constituency results
    holyrood-2021.json    — 2021 constituency results
    holyrood-2026.json    — 2026 constituency results
    holyrood-2011-list.json  — 2011 regional list vote totals + seat allocation
    holyrood-2016-list.json  — 2016 regional list vote totals + seat allocation
    holyrood-2021-list.json  — 2021 regional list vote totals + seat allocation
    holyrood-2026-list.json  — 2026 regional list vote totals + seat allocation
    holyrood-2021-2026boundaries.json, holyrood-2021-2026boundaries-list.json
        — the 2021 result recast on the 2026 boundaries; no seat allocation, so
          the list seats are worked out here

The recast is Chris Hanretty's published estimate; data/docs/database.md has the
source. The 2026 files are committed and corrected to official figures, which
holyrood-2026-sources.json records.

Constituency file format (same as Westminster election files):
    {
      "Constituency Name": {
        "seatInfo": {
          "current": "snp",
          "electorate": 12345
        },
        "partyInfo": {
          "snp": {"total": 5678, "name": "Candidate Name"},
          "labour": {"total": 3456, "name": "Candidate Name"},
          ...
        }
      }
    }

List file format:
    {
      "Central Scotland": {
        "regionVotes": {"snp": 45000, "labour": 20000, ...},
        "seats": {"snp": 3, "labour": 2, ...},
        "constituencySeatsWon": {"snp": 9, "labour": 0, ...}
      },
      ...
    }

Usage:
    python importers/results/holyrood/import_holyrood_elections.py
    python importers/results/holyrood/import_holyrood_elections.py --only-year 2021
    python importers/results/holyrood/import_holyrood_elections.py --skip-existing
    python importers/results/holyrood/import_holyrood_elections.py --only-remapped --refresh
    python importers/results/holyrood/import_holyrood_elections.py --refresh --dry-run
    python importers/results/holyrood/import_holyrood_elections.py --notes-only
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select

from core.db import Database
from core.schema import Election, ElectionType, Map, Party

# ── Constants ─────────────────────────────────────────────────────────────────

MAP_NAME_CANDIDATES = ("Scottish Parliament Constituencies 2021",)

FILES_DIR = Path(__file__).resolve().parents[3] / "inputs" / "holyrood"

LIST_SEATS_PER_REGION = 7

WIKIPEDIA_SOURCE_NOTE = "Sources: Wikipedia, ONS (edited)."

# Maps party key (lowercase, no punctuation) → canonical full party name in DB
PARTY_KEY_TO_NAME: dict[str, str] = {
    "alba": "Alba Party",
    "conservative": "Conservative",
    "green": "Scottish Greens",
    "scottishgreens": "Scottish Greens",
    "labour": "Labour",
    "libdems": "Liberal Democrats",
    "liberaldemocrats": "Liberal Democrats",
    "other": "Other",
    "others": "Others",
    "reform": "Reform UK",
    "snp": "Scottish National Party",
    "scottishnationalparty": "Scottish National Party",
}


# ── Dataclasses ───────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ElectionSpec:
    """Specification for a single Holyrood election import.

    Attributes:
        year: Calendar year of the election.
        name: Human-readable election name stored in the database.
        constituency_file: JSON file name for FPTP constituency results.
        list_file: JSON file name for regional list vote totals / seat allocation.
        election_date: ISO date string for the election date.
        comparison_election_name: Name of the previous election for comparison,
            or None for the earliest election.
        source_note: Credit for the results and the map, shown under the map.
        map_name: Name of the map the election's seats belong to.
    """

    year: int
    name: str
    constituency_file: str
    list_file: str
    election_date: str
    comparison_election_name: str | None
    source_note: str
    map_name: str = "Scottish Parliament Constituencies 2021"


# Maps constituency names as they appear in the JSON files → canonical ONS seat names.
# Add entries here when the scraper output doesn't match the boundary names exactly.
SEAT_NAME_ALIASES: dict[str, str] = {
    "Orkney": "Orkney Islands",
    "Shetland": "Shetland Islands",
}

ELECTION_SPECS: tuple[ElectionSpec, ...] = (
    ElectionSpec(
        year=2011,
        name="2011 Scottish Parliament Election",
        constituency_file="holyrood-2011.json",
        list_file="holyrood-2011-list.json",
        election_date="2011-05-05",
        comparison_election_name=None,
        source_note=WIKIPEDIA_SOURCE_NOTE,
    ),
    ElectionSpec(
        year=2016,
        name="2016 Scottish Parliament Election",
        constituency_file="holyrood-2016.json",
        list_file="holyrood-2016-list.json",
        election_date="2016-05-05",
        comparison_election_name="2011 Scottish Parliament Election",
        source_note=WIKIPEDIA_SOURCE_NOTE,
    ),
    ElectionSpec(
        year=2021,
        name="2021 Scottish Parliament Election",
        constituency_file="holyrood-2021.json",
        list_file="holyrood-2021-list.json",
        election_date="2021-05-06",
        comparison_election_name="2016 Scottish Parliament Election",
        source_note=WIKIPEDIA_SOURCE_NOTE,
    ),
    # 2026 is the first election fought on the new boundaries, so it lives on
    # the 2026 map alongside the remapped 2021 baseline below rather than on
    # the 2021 map the earlier elections use.
    ElectionSpec(
        year=2026,
        name="2026 Scottish Parliament Election",
        constituency_file="holyrood-2026.json",
        list_file="holyrood-2026-list.json",
        election_date="2026-05-07",
        comparison_election_name="2021 Scottish Parliament Election (2026 Boundaries)",
        source_note=(
            "Sources: Scottish Parliament, returning officers, "
            "Boundaries Scotland (edited)."
        ),
        map_name="Scottish Parliament Constituencies 2026",
    ),
)

# Election specs for 2021 results remapped onto 2026 boundaries.
# Only imported when --include-remapped or --only-remapped is passed.
REMAPPED_ELECTION_SPECS: tuple[ElectionSpec, ...] = (
    ElectionSpec(
        year=2021,
        name="2021 Scottish Parliament Election (2026 Boundaries)",
        constituency_file="holyrood-2021-2026boundaries.json",
        list_file="holyrood-2021-2026boundaries-list.json",
        election_date="2021-05-06",
        comparison_election_name=None,
        source_note=(
            "2021 votes on the 2026 boundaries: estimate by Chris Hanretty. "
            "Map: Boundaries Scotland (edited)."
        ),
        map_name="Scottish Parliament Constituencies 2026",
    ),
)


@dataclass
class ImportStats:
    """Accumulated counters for a single election import pass."""

    seats_seen: int = 0
    seats_matched: int = 0
    seats_unmatched: int = 0
    electorates_updated: int = 0
    votes_inserted: int = 0
    list_regions_seen: int = 0
    list_seats_inserted: int = 0


# ── Helpers ───────────────────────────────────────────────────────────────────


def normalize_name(value: str) -> str:
    """Lowercase and strip non-alphanumeric characters for fuzzy matching."""
    value = value.lower().replace("&", "and").replace("'", "")
    return re.sub(r"[^a-z0-9]", "", value)


def normalize_party_key(party_key: str) -> str:
    """Normalise a party key for consistent lookup."""
    return normalize_name(party_key)


def humanize_party_name(party_key: str) -> str:
    """Return a display name for an unknown party key."""
    key = normalize_party_key(party_key)
    if key in PARTY_KEY_TO_NAME:
        return PARTY_KEY_TO_NAME[key]
    return " ".join(part.title() for part in re.split(r"[_\-\s]+", party_key) if part)


def ensure_party(db: Database, cache: dict[str, Party], party_key: str) -> Party:
    """Return or create the Party record for a party key."""
    normalized_key = normalize_party_key(party_key)
    if normalized_key in cache:
        return cache[normalized_key]
    party_name = PARTY_KEY_TO_NAME.get(normalized_key, humanize_party_name(party_key))
    existing = db.get_party_by_name(party_name)
    if existing is None:
        existing = db.add_party(party_name)
    cache[normalized_key] = existing
    return existing


def pick_winner_key(current_key: str, party_info: dict[str, Any]) -> str:
    """Determine winning party key from seatInfo.current and partyInfo votes."""
    target = normalize_party_key(current_key)
    for key in party_info:
        if normalize_party_key(key) == target:
            return key
    return max(
        party_info.items(),
        key=lambda item: item[1].get("total", 0) if isinstance(item[1], dict) else 0,
    )[0]


def dhondt_allocate(
    regional_votes: dict[str, int],
    constituency_seats_won: dict[str, int],
    total_list_seats: int,
) -> dict[str, int]:
    """Allocate regional list seats using the d'Hondt method.

    Each party's quotient at each round is:
        quotient = votes / (seats_already_won + 1)
    where seats_already_won includes constituency seats won in the region.

    Args:
        regional_votes: Mapping of party_key → list vote total for the region.
        constituency_seats_won: Mapping of party_key → number of constituency
            seats won within this region.
        total_list_seats: Number of list seats to allocate (normally 7).

    Returns:
        Mapping of party_key → list seats awarded in this region.
    """
    list_seats: dict[str, int] = dict.fromkeys(regional_votes, 0)
    total_seats: dict[str, int] = dict(constituency_seats_won)

    for _ in range(total_list_seats):
        best_party = max(
            regional_votes,
            key=lambda p: regional_votes[p] / (total_seats.get(p, 0) + 1),
        )
        list_seats[best_party] = list_seats.get(best_party, 0) + 1
        total_seats[best_party] = total_seats.get(best_party, 0) + 1

    return {p: s for p, s in list_seats.items() if s > 0}


# ── Preview ───────────────────────────────────────────────────────────────────

# One vote row: seat, party, candidate, vote total and whether it is the winner's.
type VoteRow = tuple[str, str | None, str | None, float | None, bool]


def _seats_by_party(rows: Mapping[VoteRow, int]) -> str:
    seats: Counter[str] = Counter()
    for (_seat, party, _candidate, _total, elected), count in rows.items():
        if elected:
            seats[party or "No party"] += count
    return ", ".join(f"{party} {count}" for party, count in seats.most_common())


def preview_election(
    db: Database,
    election_name: str,
    map_id: int,
    planned: Counter[VoteRow],
    *,
    skip_existing: bool,
    refresh: bool,
) -> None:
    """Print how the votes in the files differ from the stored ones. Writes nothing.

    Args:
        db: Database to read.
        election_name: Name of the stored election, which may not exist yet.
        map_id: The map the election's seats belong to.
        planned: The vote rows an import would insert.
        skip_existing: Whether the import would skip an election that has votes.
        refresh: Whether the import would replace the votes of one that has them.
    """
    parties = {party.id: party.name for party in db.get_all_parties()}
    for name in sorted({row[1] for row in planned if row[1]} - set(parties.values())):
        print(f"  Would create party: {name}")
    seat_names = {seat.id: seat.seat_name for seat in db.get_seats_for_map(map_id)}
    new_seats = {row[0] for row in planned} - set(seat_names.values())
    if new_seats:
        print(f"  Would create {len(new_seats)} seats")

    print(f"  In the files: {planned.total()} votes; seats {_seats_by_party(planned)}")
    election = db.get_election_by_name(election_name)
    if election is None:
        print(f"  Would create election: {election_name}")
        return
    stored: Counter[VoteRow] = Counter(
        (
            seat_names.get(vote.seat_id, f"seat {vote.seat_id}"),
            parties[vote.party_id] if vote.party_id is not None else None,
            vote.candidate_name,
            vote.vote_total,
            vote.elected,
        )
        for vote in db.get_votes_for_election(election.id)
    )
    print(
        f"  Stored as election {election.id}: {stored.total()} votes; "
        f"seats {_seats_by_party(stored)}"
    )
    if not stored:
        print("  Would add the votes, keeping the election's id")
        return
    winners = Counter({row[:2]: n for row, n in planned.items() if row[4]})
    old_winners = Counter({row[:2]: n for row, n in stored.items() if row[4]})
    print(
        f"  Votes stored but not in the files: {(stored - planned).total()}; in the "
        f"files but not stored: {(planned - stored).total()}. "
        f"Seats with a new winner: {(winners - old_winners).total()}"
    )
    if refresh:
        print("  Would replace the stored votes, keeping the election's id")
    elif skip_existing:
        print("  Would skip it, because it has votes")
    else:
        print("  Would stop here: it has votes, so it needs --refresh")


def preview_source_note(
    db: Database, election_name: str, source_note: str, *, refresh: bool
) -> None:
    """Print whether an import would change an election's note. Writes nothing.

    Args:
        db: Database to read.
        election_name: Name of the stored election, which may not exist yet.
        source_note: The note an import would store.
        refresh: Whether the import would replace the votes of one that has them.
    """
    election = db.get_election_by_name(election_name)
    if election is not None and election.source_note == source_note:
        print("  Source note: no change")
    elif (
        election is not None and not refresh and db.get_votes_for_election(election.id)
    ):
        print("  Source note: differs, but only --refresh would change it")
    else:
        print(f"  Would set the source note: {source_note}")


# ── Import functions ──────────────────────────────────────────────────────────


def import_constituency_results(
    db: Database,
    spec: ElectionSpec,
    holyrood_map: Map,
    party_cache: dict[str, Party],
    dry_run: bool,
    skip_existing: bool,
    refresh: bool = False,
) -> ImportStats:
    """Import FPTP constituency results for one election.

    Creates an Election of type ``holyrood_general`` and inserts Vote rows. The
    spec's source note is stored on that election.

    When ``refresh`` is ``True`` and the election already has votes, the
    existing election row is reused (preserving its id and links) and its
    votes are cleared before re-insertion rather than raising.

    Args:
        db: An open ``Database`` session used for all inserts.
        spec: The election specification to import.
        holyrood_map: The map the election's seats belong to.
        party_cache: Shared cache of ``Party`` rows keyed by party key.
        dry_run: When ``True``, write nothing and print what would change.
        skip_existing: When ``True``, skip an election that already has votes.
        refresh: When ``True``, reuse an existing election and clear its
            votes before re-inserting instead of raising.

    Returns:
        Import statistics for this election.
    """
    from datetime import date

    data_file = FILES_DIR / spec.constituency_file
    if not data_file.exists():
        raise FileNotFoundError(
            f"Constituency data file not found: {data_file}\n"
            "This file is committed to the repository — check it out."
        )

    with data_file.open(encoding="utf-8") as f:
        election_data: dict[str, Any] = json.load(f)

    # Build seat lookup caches
    map_seats = db.get_seats_for_map(holyrood_map.id)
    seats_by_name = {seat.seat_name: seat for seat in map_seats}
    seats_by_norm = {normalize_name(seat.seat_name): seat for seat in map_seats}

    stats = ImportStats()

    existing_election = db.get_election_by_name(spec.name)
    if existing_election is not None and not dry_run:
        existing_votes = db.get_votes_for_election(existing_election.id)
        if existing_votes:
            if refresh:
                cleared = db.clear_votes_for_election(existing_election.id)
                print(f"  Refreshing '{spec.name}': cleared {cleared} existing votes.")
            elif skip_existing:
                print(
                    f"  Skipping '{spec.name}' — already has {len(existing_votes)} votes."
                )
                return stats
            else:
                raise RuntimeError(
                    f"Election '{spec.name}' already has {len(existing_votes)} votes. "
                    "Use --skip-existing to skip."
                )

    election: Election | None = None
    if not dry_run:
        if existing_election is None:
            election_date_obj = date.fromisoformat(spec.election_date)
            election = db.add_election(
                holyrood_map.id,
                spec.year,
                spec.name,
                ElectionType.holyrood_general,
                election_date=election_date_obj,
            )
            print(f"  Created election: {election.name}")
        else:
            election = existing_election
            print(f"  Reusing empty existing election: {election.name}")
        if election.source_note != spec.source_note:
            with db.session() as session:
                stored = session.get_one(Election, election.id)
                stored.source_note = spec.source_note
            print(f"  Set the source note: {spec.source_note}")

    unknown_seats: list[str] = []
    planned: Counter[VoteRow] = Counter()
    electorate_changes = 0

    for seat_name, seat_payload in election_data.items():
        stats.seats_seen += 1
        canonical_name = SEAT_NAME_ALIASES.get(seat_name, seat_name)
        seat = seats_by_name.get(canonical_name) or seats_by_norm.get(
            normalize_name(canonical_name)
        )

        if seat is None:
            stats.seats_unmatched += 1
            unknown_seats.append(seat_name)
            continue

        stats.seats_matched += 1
        seat_info = seat_payload.get("seatInfo", {})
        party_info = seat_payload.get("partyInfo", {})
        electorate = seat_info.get("electorate")

        # Only write an electorate we actually have. Maps are shared between
        # elections (map 12 carries both 2026 and the remapped 2021 baseline),
        # so writing None for a source file that omits the figure would wipe a
        # value another election had supplied.
        if dry_run:
            electorate_changes += (
                electorate is not None and int(electorate) != seat.electorate
            )
        elif electorate is not None:
            db.set_seat_electorate(seat.id, int(electorate))
            stats.electorates_updated += 1

        current_key = seat_info.get("current", "")
        winner_key = pick_winner_key(current_key, party_info) if party_info else ""

        for party_key, candidate_data in party_info.items():
            if not isinstance(candidate_data, dict):
                continue
            vote_total = candidate_data.get("total")
            candidate_name = candidate_data.get("name")
            elected = party_key == winner_key

            total = float(vote_total) if vote_total is not None else None
            if dry_run:
                party_name = humanize_party_name(party_key)
                planned[
                    (seat.seat_name, party_name, candidate_name, total, elected)
                ] += 1
                continue

            assert election is not None
            db.add_vote(
                election.id,
                seat.id,
                party_id=ensure_party(db, party_cache, party_key).id,
                candidate_name=candidate_name,
                vote_total=total,
                elected=elected,
            )
            stats.votes_inserted += 1

    if dry_run:
        if electorate_changes:
            print(f"  Would change the electorate of {electorate_changes} seats")
        preview_election(
            db,
            spec.name,
            holyrood_map.id,
            planned,
            skip_existing=skip_existing,
            refresh=refresh,
        )
        preview_source_note(db, spec.name, spec.source_note, refresh=refresh)

    if unknown_seats:
        print(f"  WARNING: {len(unknown_seats)} unmatched seats:")
        for s in unknown_seats[:10]:
            print(f"    - {s}")
        if len(unknown_seats) > 10:
            print(f"    ... and {len(unknown_seats) - 10} more")

    return stats


def import_list_results(
    db: Database,
    spec: ElectionSpec,
    holyrood_map: Map,
    constituency_election_id: int | None,
    party_cache: dict[str, Party],
    dry_run: bool,
    skip_existing: bool,
    refresh: bool = False,
) -> ImportStats:
    """Import regional list results for one election.

    Creates an Election of type ``holyrood_list`` linked to the constituency
    election, then inserts one Seat row per list MSP slot (named
    "<Region> List <N>") and creates Vote rows.

    If the list file does not exist, prints a warning and returns empty stats
    rather than raising an error, so constituency import can still succeed.

    When ``refresh`` is ``True`` and the list election already has votes, the
    existing election row is reused (preserving its id and links) and its
    votes are cleared before re-insertion rather than raising.

    Args:
        db: An open ``Database`` session used for all inserts.
        spec: The election specification to import.
        holyrood_map: The map the election's seats belong to.
        constituency_election_id: Id of the linked constituency election, or
            None when unavailable.
        party_cache: Shared cache of ``Party`` rows keyed by party key.
        dry_run: When ``True``, write nothing and print what would change.
        skip_existing: When ``True``, skip an election that already has votes.
        refresh: When ``True``, reuse an existing election and clear its
            votes before re-inserting instead of raising.

    Returns:
        Import statistics for this election.
    """
    from datetime import date

    stats = ImportStats()
    list_name = f"{spec.name} (List)"
    data_file = FILES_DIR / spec.list_file

    if not data_file.exists():
        print(f"  List file not found ({data_file.name}) — skipping list seat import.")
        return stats

    with data_file.open(encoding="utf-8") as f:
        list_data: dict[str, Any] = json.load(f)

    existing_election = db.get_election_by_name(list_name)
    if existing_election is not None and not dry_run:
        existing_votes = db.get_votes_for_election(existing_election.id)
        if existing_votes:
            if refresh:
                cleared = db.clear_votes_for_election(existing_election.id)
                print(f"  Refreshing '{list_name}': cleared {cleared} existing votes.")
            elif skip_existing:
                print(
                    f"  Skipping '{list_name}' — already has {len(existing_votes)} votes."
                )
                return stats
            else:
                raise RuntimeError(
                    f"Election '{list_name}' already has {len(existing_votes)} votes. "
                    "Use --skip-existing to skip."
                )

    list_election: Election | None = None
    if not dry_run:
        if existing_election is None:
            election_date_obj = date.fromisoformat(spec.election_date)
            list_election = db.add_election(
                holyrood_map.id,
                spec.year,
                list_name,
                ElectionType.holyrood_list,
                parent_election_id=constituency_election_id,
                election_date=election_date_obj,
            )
            print(f"  Created list election: {list_election.name}")
        else:
            list_election = existing_election

    planned: Counter[VoteRow] = Counter()
    regions = db.get_regions_for_map(holyrood_map.id)
    regions_by_norm = {normalize_name(r.name): r for r in regions}

    for region_name, region_data in list_data.items():
        stats.list_regions_seen += 1
        norm_region = normalize_name(region_name)
        region = regions_by_norm.get(norm_region)
        if region is None:
            print(
                f"  WARNING: Region '{region_name}' not found in DB — skipping list seats."
            )
            continue

        region_votes: dict[str, int] = region_data.get("regionVotes", {})
        # Use provided seat allocation if present; otherwise compute via d'Hondt
        seat_allocation: dict[str, int] = region_data.get("seats", {})
        if not seat_allocation and region_votes:
            constituency_seats_won: dict[str, int] = region_data.get(
                "constituencySeatsWon", {}
            )
            seat_allocation = dhondt_allocate(
                {normalize_party_key(p): v for p, v in region_votes.items()},
                {normalize_party_key(p): v for p, v in constituency_seats_won.items()},
                LIST_SEATS_PER_REGION,
            )

        # Normalise region_votes keys once for consistent lookup below.
        norm_region_votes: dict[str, int] = {
            normalize_party_key(k): v for k, v in region_votes.items()
        }

        # Create list seat rows named "<Region> List 1" ... "<Region> List 7"
        slot = 1
        for party_key, seats_won in seat_allocation.items():
            for _ in range(seats_won):
                seat_name = f"{region_name} List {slot}"
                slot += 1
                norm_winner_key = normalize_party_key(party_key)
                if dry_run:
                    for norm_key, vote_total in norm_region_votes.items():
                        party_name = humanize_party_name(norm_key)
                        elected = norm_key == norm_winner_key
                        planned[
                            (seat_name, party_name, None, float(vote_total), elected)
                        ] += 1
                    continue

                assert list_election is not None
                # Ensure the seat exists (created on first encounter);
                # get_or_create_seat reuses an existing row so a refresh
                # never duplicates list seats.
                list_seat = db.get_or_create_seat(
                    holyrood_map.id,
                    seat_name,
                    region_id=region.id,
                    # No geometry for list seats
                )

                # Store ALL parties' regional votes on every list seat so the
                # front-end can show complete regional list vote totals.
                # elected=True only for the party that won this specific slot.
                for norm_key, vote_total in norm_region_votes.items():
                    vote_party = ensure_party(db, party_cache, norm_key)
                    db.add_vote(
                        list_election.id,
                        list_seat.id,
                        party_id=vote_party.id,
                        vote_total=float(vote_total),
                        elected=norm_key == norm_winner_key,
                    )
                stats.list_seats_inserted += 1

    if dry_run:
        preview_election(
            db,
            list_name,
            holyrood_map.id,
            planned,
            skip_existing=skip_existing,
            refresh=refresh,
        )

    return stats


def write_source_notes(
    db: Database, specs: Sequence[ElectionSpec], *, dry_run: bool
) -> None:
    """Write only the source notes of ``specs``' stored constituency elections.

    Prints old and new where they differ. All the notes are written together or, on
    any error, none.

    Args:
        db: Database holding the elections.
        specs: The elections to write notes for.
        dry_run: Print the changes without making them.

    Raises:
        ValueError: If any of the elections is not in the database.
    """
    with db.session() as session:
        stored = {
            election.name: election
            for election in session.scalars(
                select(Election).where(
                    Election.name.in_([spec.name for spec in specs]),
                    Election.type == ElectionType.holyrood_general,
                )
            )
        }
        missing = [spec.name for spec in specs if spec.name not in stored]
        if missing:
            raise ValueError(
                f"Not in the database: {', '.join(missing)}. No notes were written."
            )
        for spec in specs:
            election = stored[spec.name]
            if election.source_note == spec.source_note:
                print(f"{spec.name}: no change")
                continue
            print(spec.name)
            print(f"  old: {election.source_note}\n  new: {spec.source_note}")
            if not dry_run:
                election.source_note = spec.source_note

    if dry_run:
        print("Dry-run mode: no database writes")


# ── Main ──────────────────────────────────────────────────────────────────────


def main() -> None:
    """Entry point for the Holyrood election import script."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only-year",
        type=int,
        action="append",
        choices=[
            2011,
            2016,
            2021,
            2026,
        ],  # applies to base specs; remapped specs also filtered by year
        help="Restrict import to one or more years (can be provided multiple times)",
    )
    remapped_group = parser.add_mutually_exclusive_group()
    remapped_group.add_argument(
        "--include-remapped",
        action="store_true",
        help="Also import the 2021 result recast on the 2026 boundaries",
    )
    remapped_group.add_argument(
        "--only-remapped",
        action="store_true",
        help="Import only the 2021 result recast on the 2026 boundaries",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip elections that already contain votes",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help=(
            "Reuse an existing election row and clear its votes before "
            "re-inserting, preserving the election id and its links"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print how the files differ from the stored results, and write nothing",
    )
    parser.add_argument(
        "--notes-only",
        action="store_true",
        help=(
            "Write only the source notes of elections already in the database; "
            "import nothing"
        ),
    )
    args = parser.parse_args()
    if args.notes_only and (args.refresh or args.skip_existing):
        parser.error("--notes-only cannot be used with --refresh or --skip-existing")

    available = () if args.only_remapped else ELECTION_SPECS
    if args.include_remapped or args.only_remapped:
        available += REMAPPED_ELECTION_SPECS
    specs = [s for s in available if args.only_year is None or s.year in args.only_year]
    if not specs:
        raise ValueError("No elections selected to import")

    db = Database()
    if args.dry_run or args.notes_only:
        # Connecting would create a missing file.
        if not Path(db.config.database_path).is_file():
            raise SystemExit(f"No database at {db.config.database_path}")
    else:
        db.create_tables()

    if args.notes_only:
        write_source_notes(db, specs, dry_run=args.dry_run)
        return

    # Build a cache of map objects keyed by name
    map_cache: dict[str, Map] = {}
    for spec in specs:
        if spec.map_name not in map_cache:
            m = db.get_map_by_name(spec.map_name)
            # Also try legacy name candidates for the 2021 map
            if m is None and spec.map_name == "Scottish Parliament Constituencies 2021":
                for candidate in MAP_NAME_CANDIDATES:
                    m = db.get_map_by_name(candidate)
                    if m is not None:
                        break
            if m is None:
                raise ValueError(
                    f"Map '{spec.map_name}' not found. "
                    "Run the corresponding import_holyrood_*_boundaries.py script first."
                )
            map_cache[spec.map_name] = m

    party_cache: dict[str, Party] = {}
    overall = ImportStats()

    for spec in specs:
        holyrood_map = map_cache[spec.map_name]
        print(f"Using map: {holyrood_map.name}")
        print(f"\n=== {spec.name} ({spec.year}) ===")

        # Constituency seats
        stats = import_constituency_results(
            db,
            spec,
            holyrood_map,
            party_cache,
            args.dry_run,
            args.skip_existing,
            args.refresh,
        )

        print(
            f"  Constituency seats: {stats.seats_matched}/{stats.seats_seen} matched, "
            f"{stats.votes_inserted} votes inserted"
        )

        # Get the constituency election id for linking list election
        constituency_election_id: int | None = None
        if not args.dry_run:
            ce = db.get_election_by_name(spec.name)
            constituency_election_id = ce.id if ce else None

        # List seats
        list_stats = import_list_results(
            db,
            spec,
            holyrood_map,
            constituency_election_id,
            party_cache,
            args.dry_run,
            args.skip_existing,
            args.refresh,
        )
        print(
            f"  List seats: {list_stats.list_regions_seen} regions, "
            f"{list_stats.list_seats_inserted} list seats inserted"
        )

        overall.seats_seen += stats.seats_seen
        overall.seats_matched += stats.seats_matched
        overall.seats_unmatched += stats.seats_unmatched
        overall.votes_inserted += stats.votes_inserted
        overall.list_seats_inserted += list_stats.list_seats_inserted

    print("\n=== Overall Summary ===")
    print(f"Constituency seats processed: {overall.seats_seen}")
    print(f"Matched: {overall.seats_matched} | Unmatched: {overall.seats_unmatched}")
    print(f"Votes inserted: {overall.votes_inserted}")
    print(f"List seats inserted: {overall.list_seats_inserted}")
    if args.dry_run:
        print("Dry-run mode: no database writes")


if __name__ == "__main__":
    main()
