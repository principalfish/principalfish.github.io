"""What a seat's name says about it."""

from __future__ import annotations

import re

# Holyrood's regional list seats, by name.
_LIST_SEAT_RE = re.compile(r"\bList\s+\d+$", re.IGNORECASE)


def is_list_seat(seat_name: str) -> bool:
    """Return True if the seat name ends with 'List <N>' (case-insensitive)."""
    return bool(_LIST_SEAT_RE.search(seat_name))
