"""Target-neutral M2B: declared canonical input -> quarantined feature matrix.

This code is a pure shape/projection adapter. It does not inspect FEM files,
assert engineering-source authenticity, evaluate DA08/DA01-DA12, assign data
partitions, fit model parameters, or authorize training/inference.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Mapping

from threadrom.rom_core.features import (
    FeatureContract, FeatureContractError, FeatureMatrix,
    encode_quarantined_features, require_feature_training_authority,
)

_SEGMENT = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
# Defense-in-depth. These names cannot appear in a source path or anywhere
# in the supplied engineering-input tree; source authenticity is still NOT proven.
_RESERVED = frozenset({
    "target", "target_value", "targets", "label", "labels", "response",
    "responses", "result", "results", "output", "outputs", "prediction",
    "predictions", "holdout", "holdout_membership", "partition", "partitions",
    "admission", "admitted", "certified", "certification", "authorization",
    "authorized", "training", "training_allowed", "training_authorized",
    "numeric_certification_passed", "dataset_admission_performed",
})


class FeatureProjectionError(FeatureContractError):
    """Invalid projection schema, source-input structure or unit."""


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise FeatureProjectionError(message)


def _name(value: object, label: str) -> str:
    _require(type(value) is str and _SEGMENT.fullmatch(value) is not None,
             label + " must be a safe identifier")
    _require(value.casefold() not in _RESERVED,
             label + " uses a forbidden response/authority key")
    return value


def _digest(obj: object) -> str:
    encoded = json.dumps(obj, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class ProjectionBinding:
    feature_name: str
    source_path: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProjectionContract:
    schema: str
    target_id: str
    version: str
    feature_contract_sha256: str
    bindings: tuple[ProjectionBinding, ...]
    sha256: str


@dataclass(frozen=True, slots=True)
class ProjectedFeatureBatch:
    projection_sha256: str
    source_snapshot_sha256: str
    feature_matrix: FeatureMatrix
    fingerprint_sha256: str
    status: str = "QUARANTINED_CANONICAL_INPUT_PROJECTION_ONLY"
    training_authorized: bool = False
    admission_performed: bool = False
    partitions_assigned: bool = False


def compile_projection_contract(
    feature_contract: FeatureContract, spec: Mapping[str, object],
) -> ProjectionContract:
    """Bind an M2A feature contract to declared source *paths*, not values."""
    _require(type(feature_contract) is FeatureContract, "expected M2A FeatureContract")
    _require(isinstance(spec, Mapping) and set(spec) == {
        "schema", "target_id", "version", "feature_contract_sha256", "bindings",
    }, "projection contract has unexpected or missing keys")
    _require(spec["schema"] == "threadrom.rom.feature_projection.v1",
             "unsupported projection schema")
    _require(spec["target_id"] == feature_contract.target_id,
             "target id mismatched to feature contract")
    _require(spec["feature_contract_sha256"] == feature_contract.sha256,
             "feature-contract SHA mismatch")
    version = spec["version"]
    _require(type(version) is str and _VERSION.fullmatch(version) is not None,
             "invalid projection version")
    supplied = spec["bindings"]
    _require(type(supplied) is list and bool(supplied),
             "bindings must be a nonempty list")
    mapping: dict[str, tuple[str, ...]] = {}
    used_paths: set[tuple[str, ...]] = set()
    for raw in supplied:
        _require(isinstance(raw, Mapping) and set(raw) == {"feature_name", "source_path"},
                 "binding requires only feature_name and source_path")
        feature = _name(raw["feature_name"], "feature_name")
        _require(feature not in mapping, "duplicate feature binding")
        path = raw["source_path"]
        _require(type(path) is list and bool(path), "source_path must be nonempty list")
        path_tuple = tuple(_name(part, "source_path segment") for part in path)
        _require(path_tuple not in used_paths, "source path reused across features")
        used_paths.add(path_tuple)
        mapping[feature] = path_tuple
    expected = {field.name for field in feature_contract.fields}
    _require(set(mapping) == expected, "projection binding set differs from feature contract")
    bindings = tuple(ProjectionBinding(field.name, mapping[field.name])
                     for field in feature_contract.fields)
    canonical = {
        "schema": spec["schema"], "target_id": feature_contract.target_id,
        "version": version, "feature_contract_sha256": feature_contract.sha256,
        "bindings": [{"feature_name": b.feature_name, "source_path": list(b.source_path)}
                     for b in bindings],
    }
    return ProjectionContract(spec["schema"], feature_contract.target_id,
                              version, feature_contract.sha256, bindings,
                              _digest(canonical))


def _validate_input_tree(obj: object, *, level: int = 0) -> None:
    # Strictly canonical, JSON-compatible, mapping-only namespace. Check every
    # key, not merely those selected by the feature projection.
    _require(level <= 20, "engineering-input nesting exceeds safe depth")
    _require(isinstance(obj, Mapping), "engineering_inputs must be a mapping tree")
    for key, value in obj.items():
        _name(key, "engineering-input key")
        if isinstance(value, Mapping):
            if set(value) == {"value", "unit"}:
                _require(type(value["unit"]) is str and value["unit"].strip() != "",
                         "engineering input requires nonempty canonical unit")
                v = value["value"]
                _require(type(v) in (str, int, float),
                         "engineering input value must be str or numerical")
                # Full numeric validity is verified by M2A, for projected cells.
                if type(v) is str:
                    _require(v.strip() == v and bool(v),
                             "engineering input string cannot be blank")
            else:
                _validate_input_tree(value, level=level + 1)
        else:
            raise FeatureProjectionError("engineering input leaves require value and unit")


def _get_cell(root: Mapping[str, object], path: tuple[str, ...]) -> Mapping[str, object]:
    node: object = root
    for part in path:
        _require(isinstance(node, Mapping) and part in node,
                 "missing canonical engineering input: " + ".".join(path))
        node = node[part]
    _require(isinstance(node, Mapping) and set(node) == {"value", "unit"},
             "projected path must end in an explicit value/unit leaf")
    return node


def project_canonical_engineering_inputs(
    feature_contract: FeatureContract,
    projection: ProjectionContract,
    records: list[Mapping[str, object]],
) -> ProjectedFeatureBatch:
    """Project *untrusted/quarantined* canonical inputs into an M2A matrix.

    Does not establish source lineage; the real FEM canonical-input adapter
    must later prove its own provenance and bind sample identities explicitly.
    """
    _require(type(feature_contract) is FeatureContract and
             type(projection) is ProjectionContract,
             "expected immutable feature and projection contracts")
    _require(projection.target_id == feature_contract.target_id and
             projection.feature_contract_sha256 == feature_contract.sha256,
             "projection not bound to feature contract")
    _require(type(records) is list and bool(records), "records must be nonempty list")
    observations: list[dict[str, object]] = []
    seen: set[str] = set()
    canonical_sources = []
    for record in records:
        _require(isinstance(record, Mapping) and set(record) == {
            "row_id", "engineering_inputs",
        }, "source record may contain only row_id and engineering_inputs")
        rid = record["row_id"]
        _require(type(rid) is str and bool(rid) and rid.strip() == rid,
                 "row_id must be nonempty trimmed string")
        _require(rid not in seen, "duplicate source row identity")
        seen.add(rid)
        inp = record["engineering_inputs"]
        _validate_input_tree(inp)
        values = {}
        for binding in projection.bindings:
            cell = _get_cell(inp, binding.source_path)
            values[binding.feature_name] = {"value": cell["value"], "unit": cell["unit"]}
        observations.append({"row_id": rid, "values": values})
        canonical_sources.append({"row_id": rid, "projected_values": values})
    matrix = encode_quarantined_features(feature_contract, observations)
    source_sha = _digest(sorted(canonical_sources, key=lambda row: row["row_id"]))
    return ProjectedFeatureBatch(
        projection.sha256, source_sha, matrix,
        _digest({"projection_sha256": projection.sha256,
                 "source_snapshot_sha256": source_sha,
                 "matrix_sha256": matrix.sha256}),
    )


def require_projection_training_authority(batch: ProjectedFeatureBatch) -> None:
    """Fail closed, even if the caller supplies forged state flags."""
    if type(batch) is not ProjectedFeatureBatch:
        raise TypeError("Expected ProjectedFeatureBatch")
    require_feature_training_authority(batch.feature_matrix)
