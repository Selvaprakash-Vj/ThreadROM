"""Target-neutral, immutable DA08-style paired-force numerical review primitives.

This module does not issue engineering certificates, admit data, or train models.
Its caller supplies the frozen target/metric tolerance and force grid.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping


class NumericalDecisionError(ValueError):
    """Untrusted/incomplete numerical evidence or frozen-contract drift."""


def need(condition: bool, why: str) -> None:
    if not condition:
        raise NumericalDecisionError(why)


def finite_number(value: object, field: str) -> float:
    need(type(value) in (float, int), f"{field}: must be an actual number")
    x = float(value)
    need(math.isfinite(x), f"{field}: nonfinite value")
    return x


@dataclass(frozen=True)
class MetricOutcome:
    metric: str
    tolerance: float
    point_verdicts: tuple[str, ...]
    upper_relative_bounds: tuple[float | None, ...]


@dataclass(frozen=True)
class NumericalReview:
    status: str
    metrics: tuple[MetricOutcome, ...]
    all_points_supported: bool
    governing_supported: bool
    screening_supported: bool
    reasons: tuple[str, ...]


def review_comparisons(
    metrics: Mapping[str, object], *,
    tolerances: Mapping[str, float],
    target: str,
    forces_kn: tuple[float, ...],
    governing_forces_kn: tuple[float, ...],
) -> NumericalReview:
    """Recalculate point verdicts from uncertainty bounds; never trust stored PASS.

    Only a *review* state results. A numerical check does not create the
    independent governance authority required to issue DA08 certification.
    """
    need(type(metrics) is dict, "metrics must be a mapping")
    need(type(tolerances) is dict and bool(tolerances), "tolerances not provided")
    need(set(metrics) == set(tolerances), "metric population differs from contract")
    need(target in tolerances, "target not in frozen metric contract")
    need(bool(forces_kn) and len(set(forces_kn)) == len(forces_kn), "invalid force grid")
    need(set(governing_forces_kn).issubset(set(forces_kn)), "invalid governing force grid")
    need(bool(governing_forces_kn), "missing governing forces")
    need(all(math.isfinite(float(x)) for x in forces_kn), "nonfinite force grid")

    evaluations: list[MetricOutcome] = []
    governing_fail: list[str] = []
    screening_fail: list[str] = []
    any_rejection_governing = False
    any_rejection_screening = False
    any_missing_governing = False
    any_indeterminate_governing = False

    for metric in sorted(tolerances):
        tol = finite_number(tolerances[metric], f"{metric}.expected_tolerance")
        need(0 < tol < 1, f"{metric}: invalid frozen tolerance")
        data = metrics[metric]
        need(type(data) is dict, f"{metric}: invalid evidence")
        observed_tol = finite_number(data.get("tolerance"), f"{metric}.tolerance")
        need(abs(observed_tol - tol) <= 1e-12, f"{metric}: frozen tolerance changed")
        points = data.get("comparison_points")
        need(type(points) is list and len(points) == len(forces_kn), f"{metric}: force point population changed")
        statuses: list[str] = []
        uppers: list[float | None] = []
        for i, (point, expected_force) in enumerate(zip(points, forces_kn, strict=True)):
            need(type(point) is dict, f"{metric}[{i}]: invalid point")
            force = finite_number(point.get("force_kn"), f"{metric}[{i}].force_kn")
            need(abs(force - expected_force) <= 1e-9, f"{metric}[{i}]: frozen force grid drift")
            governing = expected_force in governing_forces_kn
            need(type(point.get("governing")) is bool and point["governing"] is governing,
                 f"{metric}[{i}]: governing flag drift")
            recorded = point.get("point_verdict")
            if recorded is None:
                need(point.get("status") == "OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN",
                     f"{metric}[{i}]: missing comparison lacks out-of-domain status")
                need("relative_difference_band" not in point or point["relative_difference_band"] is None,
                     f"{metric}[{i}]: missing comparison has unexpected numeric band")
                status, upper = "out_of_domain", None
            else:
                need(recorded in ("support", "reject", "indeterminate"),
                     f"{metric}[{i}]: invalid recorded verdict")
                band = point.get("relative_difference_band")
                need(type(band) is dict, f"{metric}[{i}]: missing comparison bounds")
                low = finite_number(band.get("lower_relative_difference"), f"{metric}[{i}].lower")
                high = finite_number(band.get("upper_relative_difference"), f"{metric}[{i}].upper")
                need(0 <= low <= high, f"{metric}[{i}]: inconsistent uncertainty band")
                expected = "support" if high <= tol else "reject" if low > tol else "indeterminate"
                need(recorded == expected, f"{metric}[{i}]: stored verdict disagrees with bounds")
                status, upper = recorded, high

            statuses.append(status)
            uppers.append(upper)
            if status != "support":
                reason = f"{metric}@{expected_force:g}kN:{status}"
                if governing:
                    governing_fail.append(reason)
                    any_rejection_governing |= status == "reject"
                    any_missing_governing |= status == "out_of_domain"
                    any_indeterminate_governing |= status == "indeterminate"
                else:
                    screening_fail.append(reason)
                    any_rejection_screening |= status == "reject"
        evaluations.append(MetricOutcome(metric, tol, tuple(statuses), tuple(uppers)))

    if any_rejection_governing:
        state = "BLOCK_GOVERNING_REJECTION"
    elif any_missing_governing or any_indeterminate_governing:
        state = "DEFER_GOVERNING_COMPARISON"
    elif screening_fail:
        state = "HOLD_SCREENING_EXCEPTION"
    elif governing_fail:
        state = "DEFER_GOVERNING_COMPARISON"
    else:
        state = "READY_FOR_AUTHORIZED_FORMAL_REVIEW_ONLY"
    all_support = not governing_fail and not screening_fail
    return NumericalReview(
        status=state, metrics=tuple(evaluations),
        all_points_supported=all_support,
        governing_supported=not governing_fail,
        screening_supported=not screening_fail,
        reasons=tuple(governing_fail + screening_fail),
    )
