"""The real runner-up of a seat whose "Others" total comes second.

Small parties and independents share one "Others" total, so a seat where that total
is second would show a majority over several candidates added together. Where the
individual vote rows or the source file's published majority show who was really
second, the seat gains two keys: ``m``, the majority in votes, and ``ru``, the
runner-up's party id. Every other seat is left without them: either its party rows
already give the right answer, or there is nothing reliable to correct them with.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from importers.results.westminster.import_general_elections import ELECTION_SPECS


def source_results_path(election_name: str, source_dir: Path) -> Path | None:
    """Return the file a Westminster general election was imported from.

    Args:
        election_name: The election's name in the database.
        source_dir: Directory holding the source files.

    Returns:
        The file's path, whether or not it exists, or ``None`` when the election is
        not one the importer knows.
    """
    for spec in ELECTION_SPECS:
        if spec.name == election_name:
            return source_dir / spec.filename
    return None


def load_source_majorities(path: Path) -> dict[str, int]:
    """Read each seat's published majority from a general election source file.

    Args:
        path: The source file (see :func:`source_results_path`).

    Returns:
        ``{seat_name: majority}``, without the seats that have none.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    seats: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return {
        name: seat["seatInfo"]["majority"]
        for name, seat in seats.items()
        if seat["seatInfo"].get("majority") is not None
    }


def runner_up_fields(
    seat_label: str,
    winner_id: int | None,
    party_rows: Sequence[Sequence[Any]],
    others_votes: Sequence[float],
    others_id: int,
    source_majority: int | None,
) -> dict[str, int]:
    """Return ``m`` and ``ru`` for a seat where they correct the party rows.

    Only a seat won by its first row, with Others second, can need them. When its
    Others candidates have their own vote rows, the best of them is compared with the
    next party. Otherwise the source majority gives the runner-up's votes. When they
    equal the Others total, Others is one candidate and the rows are already right.
    When they match the next party exactly or lie between it and the Others total, they
    say who was second. Any other source majority is reported as a ``WARNING`` and not
    used.

    Args:
        seat_label: The seat's name for the warning.
        winner_id: The seat's winning party id, or ``None`` when it has no winner.
        party_rows: The seat's ``[party_id, votes, ...]`` rows, most votes first.
        others_votes: The votes of each separate vote row counted in Others.
        others_id: Party id of Others.
        source_majority: The published majority, or ``None`` when there is none.

    Returns:
        ``{"m": majority, "ru": party_id}``, or an empty dict when Others is a single
        candidate or nothing shows who was second.
    """
    if (
        len(party_rows) < 2
        or party_rows[0][0] != winner_id
        or party_rows[1][0] != others_id
    ):
        return {}
    winner_votes = party_rows[0][1]
    others_total = party_rows[1][1]
    next_id, next_votes = party_rows[2][:2] if len(party_rows) > 2 else (None, 0)

    if len(others_votes) > 1:
        best_others = max(others_votes)
        runner_up_votes = max(best_others, next_votes)
        if runner_up_votes == others_total:
            return {}
        runner_up_id = others_id if best_others >= next_votes else next_id
        return {"m": round(winner_votes - runner_up_votes), "ru": runner_up_id}

    if source_majority is None:
        return {}
    runner_up_votes = winner_votes - source_majority
    if runner_up_votes == others_total:
        return {}
    if next_id is not None and runner_up_votes == next_votes:
        return {"m": source_majority, "ru": next_id}
    if next_votes < runner_up_votes < others_total:
        return {"m": source_majority, "ru": others_id}
    print(
        f"WARNING: {seat_label}: the source majority {source_majority} does not fit "
        f"the votes (winner {winner_votes}, Others {others_total}, next party "
        f"{next_votes}), so the runner-up is not exported"
    )
    return {}
