"""The Westminster swing rule: how a seat moves when its region moves.

A seat with baseline share p⁰, in a region that had P⁰ and swings by Δ, can move
*flat* (by Δ, like every other seat) or in *proportion* to its own strength (by
``Δ·p⁰/P⁰``). The proportional fraction f mixes the two::

    seat's swing = Δ + f·(Δ·p⁰/P⁰ − Δ)        f = 0: flat, f = 1: proportional

The central projection, the simulation, the calibration, the historical validation
and the console's seat breakdown all take it from here, so they cannot disagree.
Each step takes plain floats or numpy arrays that broadcast together. Shares and
swings are in percentage points.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]


def proportional_swing[Points: (float, FloatArray)](
    seat_baseline: Points, regional_baseline: Points, regional_swing: Points
) -> Points:
    """Return ``Δ·p⁰/P⁰``: the regional swing scaled by the seat's strength.

    Args:
        seat_baseline: The party's baseline share in the seat, p⁰.
        regional_baseline: Its baseline share in the region, P⁰; must not be 0.
        regional_swing: The region's swing, Δ.
    """
    return regional_swing * seat_baseline / regional_baseline


def proportional_swing_where(
    applies: BoolArray,
    seat_baseline: FloatArray,
    regional_baseline: FloatArray,
    regional_swing: FloatArray,
) -> FloatArray:
    """Return :func:`proportional_swing` where *applies*, else the flat swing.

    A party that must stay flat whatever its fraction ("Others", or one too small in
    the region for the ratio to mean anything) is left out of *applies*; only there
    may its regional baseline be 0. An overflow gives a non-finite swing, unwarned.
    """
    safe_baseline = np.where(applies, regional_baseline, 1.0)
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        scaled = proportional_swing(seat_baseline, safe_baseline, regional_swing)
    swing: FloatArray = np.where(applies, scaled, regional_swing)
    return swing


def swing_beyond_flat[Points: (float, FloatArray)](
    regional_swing: Points, proportional: Points, fraction: Points | float
) -> Points:
    """Return ``f·(Δ·p⁰/P⁰ − Δ)``: how far the seat's swing departs from Δ.

    Args:
        regional_swing: The region's swing, Δ.
        proportional: The seat's fully proportional swing
            (:func:`proportional_swing`).
        fraction: The proportional fraction, f.
    """
    return (proportional - regional_swing) * fraction


def share_after_swing[Points: (float, FloatArray)](
    seat_baseline: Points,
    regional_swing: Points,
    proportional: Points,
    fraction: Points | float,
) -> Points:
    """Return the seat's share after its swing, before clamping or renormalising.

    ``(p⁰ + Δ) + f·(Δ·p⁰/P⁰ − Δ)``, added in that order so that f = 0 gives exactly
    ``p⁰ + Δ``. Arrays may give *fraction* extra leading axes, such as one per
    simulation; the result is a new array.

    Args:
        seat_baseline: The party's baseline share in the seat, p⁰.
        regional_swing: The region's swing, Δ.
        proportional: The seat's fully proportional swing
            (:func:`proportional_swing`).
        fraction: The proportional fraction, f.
    """
    share = swing_beyond_flat(regional_swing, proportional, fraction)
    # In place for arrays: a batch of simulations is large, so one array, not two.
    share += seat_baseline + regional_swing
    return share
