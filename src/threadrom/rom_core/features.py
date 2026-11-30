"""ROM M2A: versioned, target-neutral, stateless feature encoding.

No FEM access, source admission, model fit, training, partition assignment,
or inference. Every observation carries explicit canonical units and an exact
schema identity. Normalization/standardization must be fitted only on a future
independently authorized training partition, never here.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Mapping

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_ALLOWED_KINDS = frozenset(("numeric", "categorical"))


class FeatureContractError(ValueError):
    """A schema, identity, unit, or feature value violates the declared contract."""


class TrainingNotAuthorized(RuntimeError):
    """M2A is a quarantine-only encoder, not an admission authority."""


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise FeatureContractError(message)


def _text(v: object, name: str, pattern: re.Pattern[str] | None = None) -> str:
    _require(type(v) is str and bool(v) and v.strip() == v,
             name + " must be a nonempty trimmed string")
    if pattern is not None:
        _require(bool(pattern.fullmatch(v)), name + " invalid identifier")
    return v


def _finite(v: object, field: str) -> float:
    _require(type(v) in (int, float), field + " must be numeric (not bool)")
    x = float(v)
    _require(math.isfinite(x), field + " must be finite")
    # Canonicalize negative zero for stable fingerprints.
    return 0.0 if x == 0.0 else x


def _hash(obj: object) -> str:
    payload = json.dumps(obj, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class FeatureField:
    name: str
    kind: str
    unit: str
    vocabulary: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None


@dataclass(frozen=True, slots=True)
class FeatureContract:
    schema: str
    target_id: str
    version: str
    fields: tuple[FeatureField, ...]
    column_names: tuple[str, ...]
    sha256: str


@dataclass(frozen=True, slots=True)
class FeatureMatrix:
    target_id: str
    feature_contract_sha256: str
    row_ids: tuple[str, ...]
    column_names: tuple[str, ...]
    values: tuple[tuple[float, ...], ...]
    sha256: str
    status: str = "QUARANTINED_FEATURES_ONLY"
    dataset_admitted: bool = False
    partition_assigned: bool = False
    training_authorized: bool = False


def compile_feature_contract(spec: Mapping[str, object]) -> FeatureContract:
    """Compile a strict declarative feature schema; never grants authority."""
    _require(isinstance(spec, Mapping), "contract must be a mapping")
    _require(set(spec) == {"schema", "target_id", "version", "features"},
             "unknown or missing contract keys (including authorization fields)")
    _require(spec["schema"] == "threadrom.rom.feature_contract.v1",
             "unknown feature contract schema")
    target_id = _text(spec["target_id"], "target_id", _VERSION)
    version = _text(spec["version"], "version", _VERSION)
    raw_fields = spec["features"]
    _require(type(raw_fields) is list and bool(raw_fields),
             "features must be a nonempty list")
    fields: list[FeatureField] = []
    names: set[str] = set()
    column_names: list[str] = []
    for raw in raw_fields:
        _require(isinstance(raw, Mapping), "feature must be a mapping")
        _require({"name", "kind", "unit"}.issubset(raw),
                 "feature requires name, kind, unit")
        name = _text(raw["name"], "feature.name", _NAME)
        _require(name not in names, "duplicate feature name: " + name)
        names.add(name)
        kind = _text(raw["kind"], "feature.kind")
        _require(kind in _ALLOWED_KINDS, "unsupported feature.kind: " + kind)
        unit = _text(raw["unit"], "feature.unit")
        if kind == "numeric":
            _require(set(raw) <= {"name", "kind", "unit", "minimum", "maximum"},
                     "unsupported numeric feature properties")
            low = None if "minimum" not in raw else _finite(raw["minimum"], name + ".minimum")
            high = None if "maximum" not in raw else _finite(raw["maximum"], name + ".maximum")
            _require(low is None or high is None or low <= high,
                     "minimum exceeds maximum for " + name)
            field = FeatureField(name, kind, unit, minimum=low, maximum=high)
            column_names.append(name + "[" + unit + "]")
        else:
            _require(set(raw) == {"name", "kind", "unit", "vocabulary"},
                     "categorical feature requires explicit vocabulary")
            _require(unit == "1", "categorical unit must be '1'")
            vocab = raw["vocabulary"]
            _require(type(vocab) is list and bool(vocab),
                     "categorical vocabulary must be nonempty list")
            vocabulary = tuple(_text(v, name + ".vocabulary") for v in vocab)
            _require(len(set(vocabulary)) == len(vocabulary),
                     "duplicate categorical option in " + name)
            field = FeatureField(name, kind, unit, vocabulary=vocabulary)
            column_names.extend(name + "=" + v for v in vocabulary)
        fields.append(field)
    _require(len(set(column_names)) == len(column_names),
             "generated feature column collision")
    canonical = {
        "schema": spec["schema"], "target_id": target_id,
        "version": version,
        "features": [{
            "name": f.name, "kind": f.kind, "unit": f.unit,
            **({"minimum": f.minimum} if f.minimum is not None else {}),
            **({"maximum": f.maximum} if f.maximum is not None else {}),
            **({"vocabulary": list(f.vocabulary)} if f.kind == "categorical" else {}),
        } for f in fields],
    }
    return FeatureContract(
        schema="threadrom.rom.feature_contract.v1", target_id=target_id,
        version=version, fields=tuple(fields),
        column_names=tuple(column_names), sha256=_hash(canonical),
    )


def encode_quarantined_features(
    contract: FeatureContract, observations: list[Mapping[str, object]],
) -> FeatureMatrix:
    """Stateless exact-unit encoding of quarantined observations.

    Input records: {'row_id': str, 'values': {feature_name:
    {'value': number|string, 'unit': canonical_unit}}}. No targets, approvals,
    partitions, fitted statistics, or holdout membership may be supplied.
    """
    _require(type(contract) is FeatureContract, "invalid feature contract")
    _require(type(observations) is list and bool(observations),
             "observations must be nonempty list")
    compiled: list[tuple[str, tuple[float, ...]]] = []
    seen: set[str] = set()
    required = {f.name for f in contract.fields}
    for record in observations:
        _require(isinstance(record, Mapping) and set(record) == {"row_id", "values"},
                 "observation must contain only row_id and values")
        row_id = _text(record["row_id"], "row_id")
        _require(row_id not in seen, "duplicate row ID")
        seen.add(row_id)
        values = record["values"]
        _require(isinstance(values, Mapping) and set(values) == required,
                 "feature names do not exactly match contract")
        result: list[float] = []
        for field in contract.fields:
            cell = values[field.name]
            _require(isinstance(cell, Mapping) and set(cell) == {"value", "unit"},
                     "feature cell must contain only value and unit")
            _require(cell["unit"] == field.unit,
                     "unit mismatch for " + field.name)
            if field.kind == "numeric":
                x = _finite(cell["value"], field.name)
                _require(field.minimum is None or x >= field.minimum,
                         "below minimum: " + field.name)
                _require(field.maximum is None or x <= field.maximum,
                         "above maximum: " + field.name)
                result.append(x)
            else:
                category = _text(cell["value"], field.name + ".category")
                _require(category in field.vocabulary,
                         "unknown category in " + field.name)
                result.extend(1.0 if v == category else 0.0
                              for v in field.vocabulary)
        compiled.append((row_id, tuple(result)))
    compiled.sort(key=lambda item: item[0])
    ids = tuple(x[0] for x in compiled)
    rows = tuple(x[1] for x in compiled)
    return FeatureMatrix(
        target_id=contract.target_id, feature_contract_sha256=contract.sha256,
        row_ids=ids, column_names=contract.column_names,
        values=rows,
        sha256=_hash({"contract_sha256": contract.sha256,
                      "row_ids": ids, "columns": contract.column_names,
                      "values": rows}),
    )


def require_feature_training_authority(matrix: FeatureMatrix) -> None:
    if type(matrix) is not FeatureMatrix:
        raise TypeError("Expected FeatureMatrix")
    raise TrainingNotAuthorized(
        "M2A_FEATURE_MATRIX_IS_QUARANTINED_NOT_DA01_DA12_ADMITTED"
    )
