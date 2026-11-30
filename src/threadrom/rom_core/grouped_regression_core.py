"""M5C reusable numeric-only grouped regression engine.

This module is a *pure math* component, not a governed data loader or authority
issuer. It never opens FEM files, computes membership of protected DA11 holdouts,
assigns train/blind partitions, issues certificates, or deploys models. A
separate, independently approved DA01-DA12 release boundary is required before
any real FEM rows may be passed to a production training service.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

ALG = "deterministic_standardized_ridge_v1"


class RegressionContractError(ValueError):
    """Invalid numeric training shape / leaked validation partition."""


def need(ok: bool, message: str) -> None:
    if not ok:
        raise RegressionContractError("M5C: " + message)


def finite_number(value: object, label: str) -> float:
    need(type(value) in (float, int), label + " must be a nonboolean real")
    result = float(value)
    need(math.isfinite(result), label + " must be finite")
    return result


def _string(value: object, label: str) -> str:
    need(type(value) is str and bool(value) and value == value.strip(), label + " invalid")
    return value


@dataclass(frozen=True, slots=True)
class TrainingRow:
    row_id: str
    group_id: str
    feature_values: tuple[float, ...]
    target_mm: float
    partition: str


@dataclass(frozen=True, slots=True)
class FrozenNumericModel:
    feature_names: tuple[str, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]
    coefficients: tuple[float, ...]
    ridge: float
    fitted_partition: str = "train_only"
    authority: str = "NUMERIC_CORE_NOT_AUTHORIZATION"
    model_deployable: bool = False

    def predict_numeric(self, features: tuple[float, ...]) -> float:
        need(type(features) is tuple and len(features) == len(self.feature_names),
             "prediction feature width mismatch")
        x = tuple(finite_number(value, "prediction feature") for value in features)
        y = self.coefficients[0] + sum(
            self.coefficients[j + 1] * (x[j] - self.means[j]) / self.scales[j]
            for j in range(len(x))
        )
        need(math.isfinite(y), "prediction nonfinite")
        return y


@dataclass(frozen=True, slots=True)
class CandidateSelection:
    model: FrozenNumericModel
    train_metrics: dict
    validation_metrics: dict
    compared_ridges: tuple[tuple[float, float], ...]
    train_count: int
    validation_count: int
    status: str = "NUMERICAL_ONLY_NOT_AUTHORIZED_FOR_REAL_FEM"


def _check_rows(rows: object, partition: str, names: tuple[str, ...]) -> tuple[TrainingRow, ...]:
    need(type(rows) is tuple and bool(rows), partition + " must be a nonempty tuple")
    need(partition in ("train", "validation"), "unsupported partition")
    checked = []
    for row in rows:
        need(type(row) is TrainingRow and row.partition == partition,
             "row partition mismatch; blind/test rows forbidden")
        _string(row.row_id, "row_id")
        _string(row.group_id, "group_id")
        need(type(row.feature_values) is tuple and len(row.feature_values) == len(names),
             "feature count mismatch")
        for val in row.feature_values:
            finite_number(val, "feature")
        finite_number(row.target_mm, "target_mm")
        checked.append(row)
    need(len({r.row_id for r in checked}) == len(checked), "duplicate row_id")
    return tuple(checked)


def _validate_inputs(train: object, validation: object, names: object) -> tuple:
    need(type(names) is tuple and bool(names), "feature_names must be nonempty tuple")
    for name in names:
        _string(name, "feature_name")
        need(name.casefold() not in {"target", "label", "response", "output", "admission", "holdout"},
             "response/authority field as feature")
    need(len(set(names)) == len(names), "duplicate feature names")
    a = _check_rows(train, "train", names)
    b = _check_rows(validation, "validation", names)
    need(len(a) >= len(names) + 2, "insufficient train rows")
    need(not ({r.row_id for r in a} & {r.row_id for r in b}), "row identity leakage")
    need(not ({r.group_id for r in a} & {r.group_id for r in b}), "case group leakage")
    return a, b


def _linear_solve(a: list[list[float]], rhs: list[float]) -> tuple[float, ...]:
    # Deterministic pivoted Gauss-Jordan for small feature counts.
    n = len(rhs)
    aug = [list(row) + [val] for row, val in zip(a, rhs)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda k: (abs(aug[k][col]), -k))
        need(math.isfinite(aug[pivot][col]) and abs(aug[pivot][col]) > 1e-14,
             "singular linear system")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        div = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= div
        for i in range(n):
            if i != col:
                fac = aug[i][col]
                for j in range(col, n + 1):
                    aug[i][j] -= fac * aug[col][j]
    out = tuple(row[-1] for row in aug)
    need(all(math.isfinite(x) for x in out), "nonfinite fitted coefficients")
    return out


def _fit_train_only(train: tuple[TrainingRow, ...], names: tuple[str, ...], ridge: float) -> FrozenNumericModel:
    p = len(names)
    n = len(train)
    means = tuple(math.fsum(r.feature_values[j] for r in train) / n for j in range(p))
    scales = tuple(max(math.sqrt(math.fsum(
        (r.feature_values[j] - means[j]) ** 2 for r in train) / n), 1e-12)
        for j in range(p))
    x = [(1.0,) + tuple((r.feature_values[j] - means[j]) / scales[j] for j in range(p))
         for r in train]
    normal = [[math.fsum(row[i] * row[j] for row in x) for j in range(p + 1)]
              for i in range(p + 1)]
    target = [math.fsum(row[i] * r.target_mm for row, r in zip(x, train))
              for i in range(p + 1)]
    for i in range(1, p + 1):
        normal[i][i] += ridge
    return FrozenNumericModel(names, means, scales, _linear_solve(normal, target), ridge)


def metrics(model: FrozenNumericModel, rows: tuple[TrainingRow, ...]) -> dict:
    errors = tuple(model.predict_numeric(r.feature_values) - r.target_mm for r in rows)
    n = len(errors)
    return {
        "count": n,
        "mae_mm": math.fsum(abs(e) for e in errors) / n,
        "rmse_mm": math.sqrt(math.fsum(e * e for e in errors) / n),
        "max_absolute_error_mm": max(abs(e) for e in errors),
    }


def fit_select_numeric_core(train: tuple[TrainingRow, ...],
                            validation: tuple[TrainingRow, ...],
                            feature_names: tuple[str, ...],
                            *, ridges: tuple[float, ...] = (1e-8, 1e-5, 1e-3, 0.1, 1.0)) -> CandidateSelection:
    """Numerical core only; validation chooses ridge; NO blind/test partition accepted.

    Callers MUST validate authentic admitted release before invoking this core
    in any future production orchestration. This function confers no authority.
    """
    train, validation = _validate_inputs(train, validation, feature_names)
    need(type(ridges) is tuple and bool(ridges), "ridge grid invalid")
    vals = tuple(finite_number(r, "ridge") for r in ridges)
    need(all(0 <= r <= 1e3 for r in vals) and len(set(vals)) == len(vals),
         "ridge grid nonpositive/duplicate/out of range")
    # Fixed lexicographic tiebreaker, deterministic regardless of ridge input order.
    choices = []
    for ridge in sorted(vals):
        model = _fit_train_only(train, feature_names, ridge)
        score = metrics(model, validation)
        choices.append((score["mae_mm"], ridge, model, score))
    winner = min(choices, key=lambda x: (x[0], x[1]))
    return CandidateSelection(
        winner[2], metrics(winner[2], train), winner[3],
        tuple((ridge, score) for score, ridge, _, _ in choices),
        len(train), len(validation),
    )
