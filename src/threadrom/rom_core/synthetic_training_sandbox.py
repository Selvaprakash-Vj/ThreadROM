"""ThreadROM Phase4 M5A: deterministic SYNTHETIC-ONLY regression sandbox.

No imports from FEM, acceptance/admission, holdouts, source evidence or inference
routing. This code is not a production ROM trainer or an authorization boundary.
The only runnable experiment generates its own synthetic samples internally.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass

SCHEMA = "threadrom.phase4.synthetic_training_sandbox.v1"
TARGET = "synthetic_fixture_member_shortening_mm"
FEATURES = (
    "diameter_mm", "preload_kn", "member_thickness_mm", "member_modulus_gpa",
)
STATUS = "SYNTHETIC_ONLY_NOT_DEPLOYABLE"


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError("SYNTHETIC SANDBOX: " + why)


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def sha256(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class Sample:
    sample_id: str
    group_id: str
    features: tuple[float, ...]
    value: float


@dataclass(frozen=True)
class DemoModel:
    names: tuple[str, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]
    weights: tuple[float, ...]  # intercept + standardized feature weights
    fit_partition: str = "synthetic_train_only"
    status: str = STATUS

    def predict_synthetic(self, features: tuple[float, ...]) -> float:
        require(self.status == STATUS and self.fit_partition == "synthetic_train_only",
                "model not a synthetic fixture")
        require(type(features) is tuple and len(features) == len(self.names),
                "synthetic vector width mismatch")
        vals = [_number(x) for x in features]
        return self.weights[0] + sum(
            self.weights[i + 1] * (vals[i] - self.means[i]) / self.scales[i]
            for i in range(len(vals))
        )


def _number(value: object) -> float:
    require(type(value) in (float, int), "value must be a real number")
    x = float(value)
    require(math.isfinite(x), "nonfinite value")
    return x


def make_internal_fixture() -> tuple[Sample, ...]:
    """Internal educational data; no live FEM data or externally supplied rows."""
    data: list[Sample] = []
    for group in range(24):
        for repeat in range(4):
            diameter = float((8, 10, 12, 14)[group % 4])
            preload = float(12 + 5 * (group % 5) + 2 * repeat)
            thickness = float(8 + 2 * ((group // 3) % 5) + repeat / 4)
            modulus = float(70 + 140 * ((group + repeat) % 2))
            # Exactly linear toy relationship, small deterministic wiggle.
            y = (0.08 + 0.0008 * preload - 0.001 * thickness
                 + 0.0005 * (12 - diameter) + 0.0001 * (210 - modulus)
                 + 0.00004 * ((group + 3 * repeat) % 3 - 1))
            data.append(Sample(
                sample_id=f"SYN_{group:02d}_{repeat}",
                group_id=f"SYN_GROUP_{group:02d}",
                features=(diameter, preload, thickness, modulus),
                value=y,
            ))
    return tuple(data)


def partitions(data: tuple[Sample, ...]) -> dict[str, tuple[Sample, ...]]:
    require(type(data) is tuple and bool(data), "empty synthetic fixture")
    require(len({s.sample_id for s in data}) == len(data), "duplicate sample IDs")
    grouped: dict[str, list[Sample]] = {}
    for s in data:
        require(type(s) is Sample and len(s.features) == len(FEATURES),
                "invalid sample width")
        tuple(_number(x) for x in s.features)
        _number(s.value)
        grouped.setdefault(s.group_id, []).append(s)
    require(len(grouped) == 24 and all(len(rows) == 4 for rows in grouped.values()),
            "expected 24 independent synthetic case groups of four")
    result = {"train": [], "validation": [], "synthetic_test": []}
    for gid in sorted(grouped):
        suffix = int(gid.rsplit("_", 1)[-1])
        require(gid == f"SYN_GROUP_{suffix:02d}" and 0 <= suffix < 24,
                "unexpected synthetic group name")
        partition = ("train" if suffix % 6 < 4 else
                     "validation" if suffix % 6 == 4 else "synthetic_test")
        result[partition].extend(grouped[gid])
    result = {key: tuple(rows) for key, rows in result.items()}
    groups = [set(s.group_id for s in rows) for rows in result.values()]
    require(all(groups) and not any(groups[i] & groups[j]
                                    for i in range(3) for j in range(i + 1, 3)),
            "partition group leakage")
    return result


def _linear_solve(a: list[list[float]], b: list[float]) -> tuple[float, ...]:
    """Gaussian elimination with partial pivoting (5 coefficients, no dependencies)."""
    n = len(b)
    require(len(a) == n and all(len(row) == n for row in a), "invalid linear system")
    augmented = [list(row) + [rhs] for row, rhs in zip(a, b)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda i: abs(augmented[i][col]))
        require(abs(augmented[pivot][col]) > 1e-12, "singular synthetic system")
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        div = augmented[col][col]
        for j in range(col, n + 1):
            augmented[col][j] /= div
        for i in range(n):
            if i == col:
                continue
            factor = augmented[i][col]
            for j in range(col, n + 1):
                augmented[i][j] -= factor * augmented[col][j]
    return tuple(augmented[i][-1] for i in range(n))


def fit_internal_synthetic(train: tuple[Sample, ...], ridge: float = 1e-8) -> DemoModel:
    """Synthetic train partition only; never receives real case rows by design."""
    require(type(train) is tuple and len(train) >= len(FEATURES) + 1,
            "insufficient synthetic training samples")
    require(all(type(s) is Sample and s.sample_id.startswith("SYN_") and
                s.group_id.startswith("SYN_GROUP_") for s in train),
            "real or unrecognized training samples forbidden")
    require(type(ridge) is float and 0 <= ridge <= 1.0, "invalid ridge strength")
    p = len(FEATURES)
    means = tuple(sum(s.features[i] for s in train) / len(train) for i in range(p))
    scales = tuple(max(math.sqrt(sum((s.features[i] - means[i]) ** 2 for s in train) /
                                      len(train)), 1e-12) for i in range(p))
    augmented = [
        (1.0,) + tuple((s.features[i] - means[i]) / scales[i] for i in range(p))
        for s in train
    ]
    normal = [[sum(row[i] * row[j] for row in augmented)
               for j in range(p + 1)] for i in range(p + 1)]
    target = [sum(row[i] * s.value for row, s in zip(augmented, train))
              for i in range(p + 1)]
    for i in range(1, p + 1):
        normal[i][i] += ridge
    model = DemoModel(FEATURES, means, scales, _linear_solve(normal, target))
    require(all(math.isfinite(x) for x in model.weights), "invalid fitted weights")
    return model


def evaluate(model: DemoModel, samples: tuple[Sample, ...]) -> dict:
    require(type(samples) is tuple and bool(samples), "empty synthetic evaluation")
    errors = [model.predict_synthetic(s.features) - s.value for s in samples]
    return {
        "count": len(errors),
        "mae_mm": sum(abs(e) for e in errors) / len(errors),
        "rmse_mm": math.sqrt(sum(e * e for e in errors) / len(errors)),
        "max_absolute_error_mm": max(abs(e) for e in errors),
    }


def run_internal_synthetic_demo() -> dict:
    """The sole end-to-end entrypoint. Cannot be fed actual FEM datasets."""
    samples = make_internal_fixture()
    parts = partitions(samples)
    train = parts["train"]
    model = fit_internal_synthetic(train)
    group_lists = {name: sorted({s.group_id for s in rows}) for name, rows in parts.items()}
    sample_lists = {name: [s.sample_id for s in rows] for name, rows in parts.items()}
    training_payload = [{"id": s.sample_id, "x": list(s.features), "y": s.value} for s in train]
    manifest = {
        "schema": SCHEMA,
        "status": STATUS,
        "target_id": TARGET,
        "feature_columns": list(FEATURES),
        "source": "internal_deterministic_synthetic_fixture_only",
        "source_case_count": 0,
        "governed_fem_rows": 0,
        "training_authorized": False,
        "dataset_admitted": False,
        "model_deployable": False,
        "formal_da08_certificates_issued": 0,
        "real_holdouts_accessed": False,
        "partition_method": "grouped_synthetic_only_by_case_group",
        "partition_groups": group_lists,
        "partition_sample_ids": sample_lists,
        "training_rows_sha256": sha256(training_payload),
        "preprocessing_fit_on": "synthetic_train_partition_only",
        "preprocessing": {
            "mean": list(model.means),
            "scale": list(model.scales),
        },
        "algorithm": "pure_python_ridge_linear_regression_synthetic_demo",
        "ridge_strength": 1e-8,
        "intercept_and_coefficients": list(model.weights),
        "metrics": {name: evaluate(model, rows) for name, rows in parts.items()},
    }
    # Evaluation is not a tuning loop. The synthetic test partition is inspected
    # once, using a fixed training algorithm and hyperparameter declared above.
    return manifest
