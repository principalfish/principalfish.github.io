"""Create Holyrood constituency seats from committed source data.

Seat geometry is not stored in the database — the site renders from the committed
``electionmaps/data/maps/map-{11,12}.topo.json`` — so the DB only needs the seat
*structure*: each constituency's name and its electoral region.

That constituency -> region mapping has no other clean upstream source (the
boundary GeoJSON carries names but no region, and the election results carry
neither), so it is committed as genuine source data at
``inputs/holyrood/constituency_regions.json`` (canonical full region
names). This importer reads only that file — it never reads the render-tree
TopoJSON, so the rebuild is not circular.

Existing rows are kept: seats come from ``get_or_create_region`` /
``get_or_create_seat``, so running this against a populated database duplicates
nothing, and a from-scratch run creates the 73 constituency seats per map. The 56
list seats are created by ``import_holyrood_elections.py`` at import time.

A seat stored in a different region from the file's stays there unless ``--refresh``
is given, which moves it and keeps its id. All the moves are one transaction.
``--dry-run`` lists what would be created and moved, and writes nothing.

Usage:
    python importers/results/holyrood/import_holyrood_seats.py [--refresh] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from core.db import Database
from core.schema import Map, Region, Seat

SOURCE_FILE = (
    Path(__file__).resolve().parents[3]
    / "inputs"
    / "holyrood"
    / "constituency_regions.json"
)


def ensure_map(db: Database, map_id: int, name: str) -> Map:
    """Return the Holyrood map with ``map_id``, creating it with that id if absent.

    Mirrors the fixed-id map creation used by the US importers so a from-scratch
    rebuild lands the map at its expected id (never deletes an existing map).

    Args:
        db: Target database.
        map_id: Fixed primary key for the map.
        name: Map display name.

    Returns:
        The existing or newly created Map.
    """
    existing = db.get_map(map_id)
    if existing is not None:
        return existing
    with db.session() as session:
        session.add(Map(id=map_id, name=name, parliament="holyrood"))
    result = db.get_map(map_id)
    assert result is not None
    return result


def import_map_seats(
    db: Database, map_id: int, name: str, seats: dict[str, str]
) -> int:
    """Create the constituency regions + seats for one Holyrood map.

    Args:
        db: Target database.
        map_id: Fixed primary key for the map.
        name: Map display name.
        seats: Mapping of constituency name -> canonical region name.

    Returns:
        The number of constituency seats ensured.
    """
    holyrood_map = ensure_map(db, map_id, name)
    region_ids: dict[str, int] = {}
    for seat_name, region_name in seats.items():
        if region_name not in region_ids:
            region_ids[region_name] = db.get_or_create_region(
                holyrood_map.id, region_name
            ).id
        db.get_or_create_seat(
            holyrood_map.id, seat_name, region_id=region_ids[region_name]
        )
    return len(seats)


@dataclass(frozen=True, slots=True)
class SeatMove:
    """A stored seat whose region differs from the source file's.

    Attributes:
        map_id: The seat's map.
        seat_id: The stored seat.
        seat_name: The constituency.
        old_region: The region it is stored in, or None if it has none.
        new_region: The region the file gives it.
    """

    map_id: int
    seat_id: int
    seat_name: str
    old_region: str | None
    new_region: str

    def __str__(self) -> str:
        """One line for the run's output."""
        return (
            f"seat {self.seat_id} (map {self.map_id}) {self.seat_name}: "
            f"{self.old_region or 'no region'} -> {self.new_region}"
        )


def find_moves(db: Database, map_id: int, seats: Mapping[str, str]) -> list[SeatMove]:
    """Find a map's stored seats that are not in the file's region. Writes nothing.

    Args:
        db: Database to read.
        map_id: Primary key of the map.
        seats: Mapping of constituency name -> canonical region name.

    Returns:
        The seats to move, by name. Seats the file does not name are left out.
    """
    region_names = {region.id: region.name for region in db.get_regions_for_map(map_id)}
    moves = []
    for seat in db.get_seats_for_map(map_id):
        new_region = seats.get(seat.seat_name)
        old_region = (
            region_names.get(seat.region_id) if seat.region_id is not None else None
        )
        if new_region is not None and new_region != old_region:
            moves.append(
                SeatMove(map_id, seat.id, seat.seat_name, old_region, new_region)
            )
    return moves


def move_seats(db: Database, moves: Iterable[SeatMove]) -> None:
    """Put each seat in its new region, keeping its id.

    One transaction: if any move fails, none is made.

    Args:
        db: Target database.
        moves: The moves from :func:`find_moves`. Their new regions must exist.
    """
    with db.session() as session:
        for move in moves:
            region_id = session.execute(
                select(Region.id).where(
                    Region.map_id == move.map_id, Region.name == move.new_region
                )
            ).scalar_one()
            session.get_one(Seat, move.seat_id).region_id = region_id


def preview_map_seats(
    db: Database, map_id: int, name: str, seats: Mapping[str, str]
) -> str:
    """Describe what :func:`import_map_seats` would create. Writes nothing.

    Args:
        db: Database to read.
        map_id: Fixed primary key for the map.
        name: Map display name.
        seats: Mapping of constituency name -> canonical region name.

    Returns:
        One line for the run's output.
    """
    regions = {region.name for region in db.get_regions_for_map(map_id)}
    stored = {seat.seat_name for seat in db.get_seats_for_map(map_id)}
    new_map = "the map, " if db.get_map(map_id) is None else ""
    return (
        f"map {map_id} ({name}): would create {new_map}"
        f"{len(set(seats.values()) - regions)} regions and "
        f"{len(seats.keys() - stored)} constituency seats"
    )


def main() -> None:
    """Seed Holyrood constituency seats for every map in the source file."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help=(
            "Move stored seats to the region the source file gives them, keeping "
            "their ids; without it they stay where they are"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "List what would be created, and every seat --refresh would move, "
            "without writing to the database"
        ),
    )
    args = parser.parse_args()

    data = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))

    db = Database()
    if args.dry_run:
        # Connecting would create a missing file.
        if not Path(db.config.database_path).is_file():
            raise SystemExit(f"No database at {db.config.database_path}")
    else:
        db.create_tables()

    moves: list[SeatMove] = []
    for map_id_text, entry in data.items():
        map_id, name, seats = int(map_id_text), entry["name"], entry["seats"]
        if args.dry_run:
            print(preview_map_seats(db, map_id, name, seats))
        else:
            count = import_map_seats(db, map_id, name, seats)
            print(f"map {map_id} ({name}): {count} constituency seats ensured")
        moves += find_moves(db, map_id, seats)

    if args.refresh and not args.dry_run:
        move_seats(db, moves)
        print(f"{len(moves)} seats moved to another region")
    elif args.refresh:
        print(f"{len(moves)} seats would move to another region")
    else:
        print(f"{len(moves)} seats are in another region; --refresh moves them")
    for move in moves:
        print(f"  {move}")
    if args.dry_run:
        print("Dry run: nothing was written")


if __name__ == "__main__":
    main()
