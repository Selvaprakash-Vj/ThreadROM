"""Target-agnostic, deterministic ROM candidate quarantine (Phase 4 M1B-U).

Shape validation is NOT engineering validation or dataset admission. In particular,
no caller-controlled configuration, hash, flag or registry entry may grant training.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from numbers import Real
from typing import Mapping

SNAPSHOT_SCHEMA = "threadrom.rom.quarantined_dataset.v1"
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_RESERVED_CONTEXT = frozenset({
    "admitted", "authorized", "certified", "training_allowed", "holdout_cleared",
    "numeric_certification_passed", "dataset_admission_performed",
})


class ContractShapeError(ValueError):
    """Malformed or inconsistent data shape; not a numerical assessment."""


class TrainingAuthorityMissing(RuntimeError):
    """A governed training release has not been supplied by an approved issuer."""


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ContractShapeError(f"{label} must be a trimmed nonempty string")
    return value


def _sha(value: object, label: str) -> str:
    if not isinstance(value, str) or _HASH.fullmatch(value) is None:
        raise ContractShapeError(f"{label} must be a lowercase SHA256")
    return value


def _finite(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ContractShapeError(f"{label} must be a finite real number")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ContractShapeError(f"{label} cannot be represented as float") from exc
    if not math.isfinite(number):
        raise ContractShapeError(f"{label} must be finite")
    return number


def _digest(payload: object) -> str:
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    ).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class FeatureDefinition:
    name: str
    unit: str

    def __post_init__(self) -> None:
        _text(self.name, "feature name")
        _text(self.unit, "feature unit")


@dataclass(frozen=True, slots=True)
class TargetShape:
    """Trusted-by-construction *shape*, never a training authority.

    The caller must bind this to a real frozen target contract separately.
    Merely constructing a TargetShape or matching a SHA grants no trust.
    """

    target_id: str
    contract_sha256: str
    output_unit: str
    features: tuple[FeatureDefinition, ...]
    require_nonzero_target: bool = False

    def __post_init__(self) -> None:
        _text(self.target_id, "target_id")
        _sha(self.contract_sha256, "contract_sha256")
        _text(self.output_unit, "output_unit")
        if not isinstance(self.features, tuple) or not self.features:
            raise ContractShapeError("features must be a nonempty tuple")
        if not all(isinstance(f, FeatureDefinition) for f in self.features):
            raise ContractShapeError("all features must be FeatureDefinition")
        names = [f.name for f in self.features]
        if len(names) != len(set(names)):
            raise ContractShapeError("duplicate feature names in shape")
        if type(self.require_nonzero_target) is not bool:
            raise ContractShapeError("require_nonzero_target must be bool")


@dataclass(frozen=True, slots=True)
class FeatureValue:
    name: str
    unit: str
    value: float


@dataclass(frozen=True, slots=True)
class Candidate:
    sample_id: str
    target_id: str
    output_unit: str
    target_value: float
    case_id: str
    case_hash: str
    case_run_id: str
    accepted_run_id: str
    trial_index: int
    context: tuple[tuple[str, str], ...]
    features: tuple[FeatureValue, ...]
    target_contract_sha256: str
    source_evidence_sha256: str


@dataclass(frozen=True, slots=True)
class QuarantinedDataset:
    schema: str
    target_id: str
    output_unit: str
    target_contract_sha256: str
    feature_columns: tuple[tuple[str, str], ...]
    samples: tuple[Candidate, ...]
    fingerprint_sha256: str
    status: str = "QUARANTINED_NOT_ADMITTED"
    admitted: bool = False
    partitions_assigned: bool = False
    training_allowed: bool = False


@dataclass(frozen=True, slots=True)
class TargetRegistry:
    """Immutable registry of target shapes. Does not certify any of them."""

    shapes: tuple[TargetShape, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.shapes, tuple) or not self.shapes:
            raise ContractShapeError("registry requires nonempty tuple of shapes")
        if not all(isinstance(s, TargetShape) for s in self.shapes):
            raise ContractShapeError("invalid target shape in registry")
        ids = [s.target_id for s in self.shapes]
        if len(ids) != len(set(ids)):
            raise ContractShapeError("duplicate target_id")

    def resolve(self, target_id: str, contract_sha256: str) -> TargetShape:
        _text(target_id, "target_id")
        _sha(contract_sha256, "target_contract_sha256")
        for shape in self.shapes:
            if shape.target_id == target_id:
                if shape.contract_sha256 != contract_sha256:
                    raise ContractShapeError("target contract SHA mismatch")
                return shape
        raise ContractShapeError("target not in registry")


def normalize_candidate(data: Mapping[str, object], shape: TargetShape) -> Candidate:
    """Validate a candidate against its declared shape, with no I/O or release."""
    if not isinstance(shape, TargetShape):
        raise TypeError("shape must be TargetShape")
    if not isinstance(data, Mapping):
        raise ContractShapeError("candidate must be a mapping")
    fields = {
        "target_id", "output_unit", "target_value", "target_contract_sha256",
        "case_id", "case_hash", "case_run_id", "accepted_run_id",
        "trial_index", "context", "features", "source_evidence_sha256",
    }
    if set(data) != fields:
        raise ContractShapeError(
            f"candidate keys mismatch; missing={sorted(fields - set(data))}; "
            f"extra={sorted(set(data) - fields)}"
        )
    if data["target_id"] != shape.target_id:
        raise ContractShapeError("target identity differs from shape")
    if data["output_unit"] != shape.output_unit:
        raise ContractShapeError("output unit differs from shape")
    if data["target_contract_sha256"] != shape.contract_sha256:
        raise ContractShapeError("target contract SHA differs from shape")
    target_value = _finite(data["target_value"], "target_value")
    if shape.require_nonzero_target and target_value == 0:
        raise ContractShapeError("target value must be nonzero for this shape")

    case_id = _text(data["case_id"], "case_id")
    case_hash = _sha(data["case_hash"], "case_hash")
    case_run_id = _text(data["case_run_id"], "case_run_id")
    accepted_run_id = _text(data["accepted_run_id"], "accepted_run_id")
    trial_index = data["trial_index"]
    if type(trial_index) is not int or trial_index <= 0:
        raise ContractShapeError("trial_index must be positive int")
    evidence_sha = _sha(data["source_evidence_sha256"], "source_evidence_sha256")

    context = data["context"]
    if not isinstance(context, Mapping):
        raise ContractShapeError("context must be a mapping")
    context_pairs = []
    for key, value in context.items():
        name = _text(key, "context key")
        if name.casefold() in _RESERVED_CONTEXT:
            raise ContractShapeError(f"authorization-like context key forbidden: {name}")
        context_pairs.append((name, _text(value, f"context {name}")))
    context_pairs.sort()

    features = data["features"]
    if not isinstance(features, Mapping):
        raise ContractShapeError("features must be a mapping")
    expected = {f.name: f.unit for f in shape.features}
    if set(features) != set(expected):
        raise ContractShapeError("feature names differ from target shape")
    values = []
    for name in sorted(expected):
        item = features[name]
        if not isinstance(item, Mapping) or set(item) != {"value", "unit"}:
            raise ContractShapeError(f"{name} requires exactly value and unit")
        if item["unit"] != expected[name]:
            raise ContractShapeError(f"{name} has incorrect unit")
        values.append(FeatureValue(
            name=name, unit=expected[name], value=_finite(item["value"], name),
        ))

    sample_id = _digest({
        "target_id": shape.target_id,
        "target_contract_sha256": shape.contract_sha256,
        "case_hash": case_hash,
        "case_run_id": case_run_id,
        "accepted_run_id": accepted_run_id,
        "trial_index": trial_index,
        "source_evidence_sha256": evidence_sha,
    })
    return Candidate(
        sample_id=sample_id, target_id=shape.target_id,
        output_unit=shape.output_unit, target_value=target_value,
        case_id=case_id, case_hash=case_hash, case_run_id=case_run_id,
        accepted_run_id=accepted_run_id, trial_index=trial_index,
        context=tuple(context_pairs), features=tuple(values),
        target_contract_sha256=shape.contract_sha256,
        source_evidence_sha256=evidence_sha,
    )


def make_quarantined_dataset(
    rows: tuple[Mapping[str, object], ...] | list[Mapping[str, object]],
    shape: TargetShape,
) -> QuarantinedDataset:
    """Deterministic single-target quarantine; no real admission decisions."""
    if not isinstance(rows, (tuple, list)) or not rows:
        raise ContractShapeError("rows must be nonempty list or tuple")
    samples = tuple(sorted(
        (normalize_candidate(row, shape) for row in rows),
        key=lambda sample: sample.sample_id,
    ))
    identities = [sample.sample_id for sample in samples]
    case_hashes = [sample.case_hash for sample in samples]
    if len(set(identities)) != len(identities):
        raise ContractShapeError("duplicate sample identity")
    if len(set(case_hashes)) != len(case_hashes):
        raise ContractShapeError("multiple rows from same source case")
    feature_columns = tuple(sorted((f.name, f.unit) for f in shape.features))
    digest = _digest({
        "schema": SNAPSHOT_SCHEMA,
        "target_id": shape.target_id,
        "target_contract_sha256": shape.contract_sha256,
        "output_unit": shape.output_unit,
        "feature_columns": feature_columns,
        "samples": [{
            "sample_id": s.sample_id,
            "case_id": s.case_id,
            "case_hash": s.case_hash,
            "case_run_id": s.case_run_id,
            "accepted_run_id": s.accepted_run_id,
            "trial_index": s.trial_index,
            "target_value": s.target_value,
            "output_unit": s.output_unit,
            "context": s.context,
            "features": [(v.name, v.unit, v.value) for v in s.features],
            "source_evidence_sha256": s.source_evidence_sha256,
        } for s in samples],
    })
    return QuarantinedDataset(
        schema=SNAPSHOT_SCHEMA, target_id=shape.target_id,
        output_unit=shape.output_unit,
        target_contract_sha256=shape.contract_sha256,
        feature_columns=feature_columns, samples=samples,
        fingerprint_sha256=digest,
    )


def require_training_release(dataset: QuarantinedDataset) -> None:
    """No in-band flags, synthetic contracts or caller hashes grant training."""
    if not isinstance(dataset, QuarantinedDataset):
        raise TypeError("dataset must be QuarantinedDataset")
    raise TrainingAuthorityMissing(
        "NO_GOVERNED_DA01_DA12_ADMISSION_AND_INDEPENDENT_DATASET_RELEASE"
    )
