"""
Import party rows into the parties table.

Usage:
    python importers/seed/import_parties.py
    python importers/seed/import_parties.py --dry-run
    python importers/seed/import_parties.py --skip-existing
    python importers/seed/import_parties.py --skip-existing --dry-run

Behavior:
    - Ensures a baseline set of parties exist.
    - Generates short_name using rules:
        - spaces/punctuation removed
        - acronyms where commonly used (e.g. DUP, SDLP, SNP, UUP)
    - Applies party colours for known UK and US parties.
"""

from __future__ import annotations

import argparse
import unicodedata

from sqlalchemy import text

from core.db import Database
from core.schema import Party

PARTY_DEFINITIONS = (
    {"name": "Alba Party", "colour": "#005EB8"},
    {"name": "Alliance", "colour": "#F6CB2F"},
    {"name": "Conservative", "colour": "#0087DC"},
    {"name": "Democratic Unionist Party", "colour": "#D46A4C"},
    {"name": "Green", "colour": "#6AB023"},
    {"name": "Health Concern", "colour": "#00A3A3"},
    {"name": "Labour", "colour": "#E4003B"},
    {"name": "Liberal Democrats", "colour": "#FAA61A"},
    {"name": "Other", "colour": "#808080"},
    {"name": "Others", "colour": "#808080"},
    {"name": "Plaid Cymru", "colour": "#005B54"},
    {"name": "Referendum Party", "colour": "#E5007D"},
    {"name": "Reform UK", "colour": "#12B6CF"},
    {"name": "Respect", "colour": "#8B1E3F"},
    {"name": "SDLP", "colour": "#2AA82C"},
    {"name": "Scottish Greens", "colour": "#63BB46"},
    {"name": "Scottish National Party", "colour": "#FFF95D"},
    {"name": "Sinn Féin", "colour": "#326760"},
    {"name": "UK Independence Party", "colour": "#70147A"},
    {"name": "UK Unionist Party", "colour": "#1F3A93"},
    {"name": "Ulster Popular Unionist Party", "colour": "#B565A7"},
    {"name": "Ulster Unionist Party", "colour": "#48A5EE"},
    # US parties
    {"name": "Democratic", "colour": "#1375E1"},
    {"name": "Republican", "colour": "#E81B23"},
    {"name": "Independent", "colour": "#9B59B6"},
    {"name": "Libertarian", "colour": "#FED105"},
    {"name": "US Green", "colour": "#17AA5C"},
)

ACRONYM_PARTIES = {
    "Democratic Unionist Party",
    "Social Democratic and Labour Party",
    "Scottish National Party",
    "Ulster Unionist Party",
    "SDLP",
}


def generate_short_name(name: str) -> str:
    """Generate a short identifier for a party name.

    Applies the following rules in order:
    - If the name is already all-uppercase and at most 6 characters, return it as-is.
    - If the name is in ``ACRONYM_PARTIES``, return an acronym formed from the
      initial letters of significant words (excluding "and", "of", "the").
    - Otherwise, strip diacritics, remove non-alphanumeric characters, and
      return the result lowercased.

    Args:
        name: The full party name (e.g. ``"Scottish National Party"``).

    Returns:
        A compact short name string (e.g. ``"SNP"`` or ``"labour"``).
    """
    if name.isupper() and len(name) <= 6:
        return name

    if name in ACRONYM_PARTIES:
        words = [
            part for part in name.split() if part.lower() not in {"and", "of", "the"}
        ]
        return "".join(word[0] for word in words if word).upper()

    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = "".join(char for char in normalized if not unicodedata.combining(char))
    compact = "".join(char for char in ascii_name if char.isalnum())
    return compact.lower()


def upsert_party(
    db: Database,
    name: str,
    short_name: str,
    colour: str | None,
    dry_run: bool,
    skip_existing: bool,
) -> str:
    """Insert or update a single party row in the database.

    Looks up the party by ``name``. If it does not exist, creates it. If it
    exists and ``skip_existing`` is ``False``, updates ``short_name`` and
    ``colour`` when they differ from the stored values. All writes are skipped
    when ``dry_run`` is ``True``; a descriptive preview string is returned
    instead.

    Args:
        db: Active ``Database`` instance used for queries and writes.
        name: Full party name, used as the lookup key (e.g. ``"Labour"``).
        short_name: Computed short identifier to store (e.g. ``"labour"``).
        colour: Hex colour string for the party (e.g. ``"#E4003B"``), or
            ``None`` if no colour is defined.
        dry_run: If ``True``, skip all database writes and return a preview
            message prefixed with ``[dry-run]``.
        skip_existing: If ``True``, leave existing rows untouched and return
            a ``"skipped existing"`` message.

    Returns:
        A human-readable status string describing the action taken or
        previewed, e.g. ``"created: Labour ..."``, ``"updated: Labour ..."``,
        ``"skipped existing: Labour"``, or ``"unchanged: Labour"``.
    """
    existing = db.get_party_by_name(name)

    if existing is None:
        if dry_run:
            return (
                f"[dry-run] would create: {name} "
                f"(short_name={short_name!r}, colour={colour!r})"
            )
        db.add_party(name=name, short_name=short_name, colour=colour)
        return f"created: {name} (short_name={short_name!r}, colour={colour!r})"

    if skip_existing:
        return f"skipped existing: {name}"

    needs_short_name_update = existing.short_name != short_name
    needs_colour_update = existing.colour != colour
    if needs_short_name_update or needs_colour_update:
        if dry_run:
            changes: list[str] = []
            if needs_short_name_update:
                changes.append(f"short_name {existing.short_name!r} -> {short_name!r}")
            if needs_colour_update:
                changes.append(f"colour {existing.colour!r} -> {colour!r}")
            return f"[dry-run] would update: {name} ({', '.join(changes)})"

        with db.session() as session:
            db_party = session.get(Party, existing.id)
            if db_party is not None:
                db_party.short_name = short_name
                db_party.colour = colour

        changes = []
        if needs_short_name_update:
            changes.append(f"short_name {existing.short_name!r} -> {short_name!r}")
        if needs_colour_update:
            changes.append(f"colour {existing.colour!r} -> {colour!r}")
        return f"updated: {name} ({', '.join(changes)})"

    return f"unchanged: {name}"


def drop_long_name_column(db: Database, dry_run: bool) -> None:
    """Remove the obsolete ``long_name`` column from the ``parties`` table.

    SQLite does not support ``ALTER TABLE ... IF EXISTS`` / ``DROP COLUMN IF
    EXISTS``, so the column's presence is checked via ``PRAGMA table_info``
    first; the ``DROP COLUMN`` (SQLite 3.35+) only runs when it exists. The
    operation is idempotent.

    Args:
        db: Active ``Database`` instance whose engine is used for the DDL
            statement.
        dry_run: If ``True``, print the would-be SQL without executing it.
    """
    with db.engine.begin() as connection:
        columns = [
            row[1] for row in connection.execute(text("PRAGMA table_info(parties)"))
        ]
        if "long_name" not in columns:
            print("- parties.long_name already absent, skipping")
            return
        if dry_run:
            print("- [dry-run] would run: ALTER TABLE parties DROP COLUMN long_name")
            return
        connection.execute(text("ALTER TABLE parties DROP COLUMN long_name"))
    print("- removed obsolete column: parties.long_name")


def main() -> None:
    """Entry point for the party import script.

    Parses command-line arguments, initialises the database, runs schema
    cleanup (dropping the obsolete ``long_name`` column), then upserts every
    entry in ``PARTY_DEFINITIONS``. Prints a per-party status line and a
    summary of created/updated/unchanged counts on completion.

    CLI flags:
        --dry-run: Preview all inserts and updates without writing to the DB.
        --skip-existing: Leave existing party rows untouched; only insert new
            ones.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview inserts/updates without writing",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip existing parties instead of updating them",
    )
    args = parser.parse_args()

    db = Database()
    db.create_tables()

    print("Applying schema cleanup...")
    drop_long_name_column(db, args.dry_run)

    created = 0
    updated = 0
    unchanged = 0

    print("Importing parties...")
    for party in PARTY_DEFINITIONS:
        name = party["name"]
        colour = party.get("colour")
        short_name = generate_short_name(name)
        result = upsert_party(
            db, name, short_name, colour, args.dry_run, args.skip_existing
        )
        print(f"- {result}")

        if "created:" in result or "would create:" in result:
            created += 1
        elif "updated:" in result or "would update:" in result:
            updated += 1
        else:
            unchanged += 1

    print("\n--- Party Import Summary ---")
    print(f"Created: {created}")
    print(f"Updated: {updated}")
    print(f"Unchanged: {unchanged}")
    if args.dry_run:
        print("Dry-run mode: no database writes")


if __name__ == "__main__":
    main()
