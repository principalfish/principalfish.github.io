"""The error budget stored with a run: the size of every error behind its ranges.

Westminster and Holyrood store the same fields for each party, nationally and by region,
so the console shows both with the same pages. What differs between them, the polls
behind an average and how its sampling error arises, is each parliament's own.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from models.support.monte_carlo import (
    ErrorScales,
    FloatArray,
    SimulationInputs,
    centring_sd_ratio,
    share_scale_array,
)
from models.support.uncertainty import UncertaintyConfig


def applied_sd(raw: FloatArray, weights: FloatArray) -> FloatArray:
    """SD of an error once centred so that the parties' errors sum to zero."""
    return raw * np.nan_to_num(centring_sd_ratio(raw, weights), nan=0.0)


@dataclass(frozen=True, slots=True, eq=False)
class SystematicSds:
    """The systematic errors as applied, and the shares they fall on.

    Attributes:
        region_weights: Each region's part of the baseline turnout, shape (R,).
        region_mean: The projected share in each region in percent, shape (R, K).
        mean: The projected national share, shape (K,).
        national_by_region: SD of the national error in each region, shape (R, K).
        national: SD of its effect on the national share, shape (K,).
        regional_by_region: SD of the regional error in each region, shape (R, K).
        regional: SD of its effect on the national share, shape (K,). The regions'
            errors are independent, so they largely cancel out.
    """

    region_weights: FloatArray
    region_mean: FloatArray
    mean: FloatArray
    national_by_region: FloatArray
    national: FloatArray
    regional_by_region: FloatArray
    regional: FloatArray

    @classmethod
    def of(
        cls, inputs: SimulationInputs, scales: ErrorScales, projected: FloatArray
    ) -> SystematicSds:
        """Work them out from a run's scales and its central shares, shape (N, K)."""
        turnouts = np.bincount(inputs.seat_region, weights=inputs.seat_turnout)
        region_weights = turnouts / turnouts.sum()
        region_mean = np.stack(
            [
                np.average(
                    projected[inputs.seat_region == r],
                    axis=0,
                    weights=inputs.seat_turnout[inputs.seat_region == r],
                )
                for r in range(inputs.region_count)
            ]
        )
        regional = applied_sd(scales.regional_systematic_sd, scales.regional_weight)
        # Each region applies a masked/recentred copy of the SAME national draw.
        # Average its linear transforms before squaring, rather than treating
        # regions as independent and shrinking the national uncertainty.
        transform = (
            np.eye(inputs.party_count)[np.newaxis] * scales.national_reach[:, :, None]
        )
        transform -= (
            scales.national_region_weight[:, :, None]
            * scales.national_reach[:, None, :]
        )
        national_transform = np.einsum("r,rkj->kj", region_weights, transform)
        return cls(
            region_weights=region_weights,
            region_mean=region_mean,
            mean=np.average(projected, axis=0, weights=inputs.seat_turnout),
            national_by_region=applied_sd(
                scales.national_reach * scales.national_sd,
                scales.national_region_weight,
            ),
            national=np.sqrt(
                (national_transform**2 * scales.national_sd**2).sum(axis=1)
            ),
            regional_by_region=regional,
            regional=np.sqrt((region_weights[:, None] ** 2 * regional**2).sum(axis=0)),
        )


def error_row(
    k: int,
    *,
    config: UncertaintyConfig,
    national_average: FloatArray,
    reference: FloatArray,
    average: float,
    baseline: float,
    swing: float,
    sampling_source: str,
    sampling_sd: float,
    sampling_exact: bool,
    national_raw_sd: float,
    national_sd: float,
    systematic_raw_sd: float | None,
    systematic_sd: float,
    centring_weight: float,
    polled: bool,
    fallback: bool,
    eligible: bool,
) -> dict[str, object]:
    """Return one party's stored errors, nationally or in one region.

    ``*_raw_sd`` describes a systematic error before centring and ``*_sd`` the error
    as applied. ``combined_sd`` and the swing band concern the shared polling error
    only: not the seat error, the swing type, clamping or renormalisation.

    Args:
        k: The party's index.
        config: The settings.
        national_average: Every party's national average in percent, shape (K,).
        reference: Every party's projected share here, shape (K,), which sizes the
            reference seat error.
        average: The party's average here.
        baseline: Its share here at the last election.
        swing: Its central swing here.
        sampling_source: Which polls the sampling error comes from.
        sampling_sd: The sampling error as applied.
        sampling_exact: Whether that is exactly the polls' own sampling error.
        national_raw_sd: The national error before centring.
        national_sd: The national error as applied here.
        systematic_raw_sd: The regional error before centring; None nationally.
        systematic_sd: The regional error as applied here.
        centring_weight: The party's part in absorbing the others' errors.
        polled: Whether the party gets polling errors here.
        fallback: Whether the region uses the national average.
        eligible: Whether the party has a random swing type here.
    """
    regional_sd = math.hypot(sampling_sd, systematic_sd)
    combined_sd = math.hypot(national_sd, regional_sd)
    seat_raw = config.sigma_seat * share_scale_array(reference, config)
    return {
        "poll_average": average,
        "baseline_share": baseline,
        "swing": swing,
        "sampling_source": sampling_source,
        "sampling_sd": sampling_sd,
        "sampling_exact": sampling_exact,
        "share_scale": float(share_scale_array(np.array([average]), config)[0]),
        "national_share_scale": float(share_scale_array(national_average, config)[k]),
        "national_raw_sd": national_raw_sd,
        "national_sd": national_sd,
        "regional_systematic_raw_sd": systematic_raw_sd,
        "regional_systematic_sd": systematic_sd,
        "regional_sd": regional_sd,
        "combined_sd": combined_sd,
        "seat_reference_share": float(reference[k]),
        "seat_raw_sd": float(seat_raw[k]),
        "seat_sd": float(applied_sd(seat_raw, reference / reference.sum())[k]),
        "centring_weight": centring_weight,
        "polled": polled,
        "fallback": fallback,
        "lambda_eligible": eligible,
        "sampling_variance_fraction": (
            sampling_sd**2 / combined_sd**2 if combined_sd > 0 else 0.0
        ),
        "swing_interval": [
            swing - config.z * combined_sd,
            swing + config.z * combined_sd,
        ],
    }
