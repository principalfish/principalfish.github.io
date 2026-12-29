"""How the uncertainty pages format stored numbers."""

from __future__ import annotations

import math


def fmt(value: object, spec: str = ".2f") -> str:
    """Format a report number, or "-" for anything that is not one.

    The report is a file; a hand-edited or truncated value must not stop the
    page rendering.
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        return "-"
    if not math.isfinite(value):
        return "-"
    result = format(value, spec)
    # A value that rounds to zero reads as "0.00", never "-0.00".
    if result.startswith("-") and float(result) == 0:
        return result.removeprefix("-")
    return result


def round_display(value: object) -> object:
    """Round nested diagnostic values for display without changing stored data."""
    if isinstance(value, float):
        return (round(value, 2) or 0.0) if math.isfinite(value) else "-"
    if isinstance(value, dict):
        return {key: round_display(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [round_display(item) for item in value]
    return value
