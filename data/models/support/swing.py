"""The Westminster and Holyrood swing rule: how a seat moves when its region moves.

A seat with baseline share p⁰, in a region that had P⁰ and swings by Δ, can move
*flat* (by Δ, like every other seat) or in *proportion* to its own strength (by
``Δ·p⁰/P⁰``). The proportional fraction f mixes the two::

    seat's swing = Δ + f·(Δ·p⁰/P⁰ − Δ)        f = 0: flat, f = 1: proportional

A party that rises, or falls only a little, moves flat. One that falls a long way
loses more where it was strong: f grows with the fraction of its regional share that
it lost (:func:`fall_fraction`, :func:`proportional_fraction`). That is the centre: the
Westminster and Holyrood simulations add a random error of its own for each party
(:func:`swing_type_spread`, :func:`total_fraction`).

Westminster's central projection, simulation, historical validation and seat breakdown
in the console apply the rule. Its calibration uses the same formula to measure how
proportional past swings were. Holyrood's constituencies follow it too, in the
projection and in the simulation. Each step takes plain floats or numpy arrays that
broadcast together. Shares and swings are in percentage points.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

# Limits on the proportional fraction once its random error is added. A little outside
# 0 to 1, because past swings were: parties have gained most where they were weak, and
# lost more than in proportion where they were strong.
MIN_FRACTION: Final = -0.25
MAX_FRACTION: Final = 1.5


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

    A party that must stay flat whatever its fraction, such as "Others", is left out
    of *applies*; only there may its regional baseline be 0. An overflow gives a
    non-finite swing, unwarned.
    """
    safe_baseline = np.where(applies, regional_baseline, 1.0)
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        scaled = proportional_swing(seat_baseline, safe_baseline, regional_swing)
    swing: FloatArray = np.where(applies, scaled, regional_swing)
    return swing


def fall_fraction(
    applies: BoolArray, regional_baseline: FloatArray, regional_swing: FloatArray
) -> FloatArray:
    """Return the fraction of its regional baseline share that each party loses.

    ``−Δ/P⁰``, no higher than 1; 0 for a party that rises and wherever *applies* is
    false. Only there may the regional baseline be 0.
    """
    falls = applies & (regional_swing < 0)
    safe_baseline = np.where(falls, regional_baseline, 1.0)
    with np.errstate(over="ignore"):
        lost = -regional_swing / safe_baseline
    fraction: FloatArray = np.where(falls, np.minimum(lost, 1.0), 0.0)
    return fraction


def proportional_fraction(fall: FloatArray, start: float, full: float) -> FloatArray:
    """Return f for a party that lost *fall* of its regional share.

    0 up to *start*, 1 from *full*, and a straight line between. As a fall cannot pass
    1, a *start* of 1 keeps every party flat.

    Args:
        fall: The fraction lost (:func:`fall_fraction`).
        start: The largest fall that is still flat.
        full: The smallest fall that is fully proportional; above *start*.
    """
    fraction: FloatArray = np.clip((fall - start) / (full - start), 0.0, 1.0)
    return fraction


def swing_type_spread(
    applies: BoolArray, regional_swing: FloatArray, fall: float, rise: float
) -> FloatArray:
    """Return the SD of the random error in each party's proportional fraction.

    Args:
        applies: Where a party has a random error; elsewhere the SD is 0.
        regional_swing: The region's swing, Δ.
        fall: The SD for a party that falls.
        rise: The SD for a party that rises (or stands still, when the fraction has no
            effect).
    """
    spread: FloatArray = np.where(
        applies, np.where(regional_swing < 0, fall, rise), 0.0
    )
    return spread


def total_fraction(rule: FloatArray, random: FloatArray) -> FloatArray:
    """Return f with its random error, kept in [MIN_FRACTION, MAX_FRACTION].

    Args:
        rule: The fraction the size of the fall gives (:func:`proportional_fraction`).
        random: The random error; 0 leaves *rule* unchanged.
    """
    fraction: FloatArray = np.clip(rule + random, MIN_FRACTION, MAX_FRACTION)
    return fraction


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
