"""M5E: bounded, source-bound real engineering INPUT catalog (no FEM target access).

Builds an expandable feature schema by reusing ThreadROM M2A/M2B. It neither
opens response data nor assigns data partitions, certifies/adopts any sample,
trains a model or grants inference authority. Category expansion changes the
schema hash, so old models cannot silently claim new materials or bolt sizes.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import re
from typing import Any, Sequence

from threadrom.rom_core.features import compile_feature_contract
from threadrom.rom_core.feature_projection import (
    compile_projection_contract, project_canonical_engineering_inputs,
)

SHA_RE = re.compile(r"[a-f0-9]{64}\Z")
VERSION = "m5e_source_inputs_v1"

class ResearchInputError(ValueError):
    pass

def require(ok: bool, why: str) -> None:
    if not ok:
        raise ResearchInputError("M5E: " + why)

def sha(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

@dataclass(frozen=True, slots=True)
class InputCatalog:
    target_id: str
    case_count: int
    declared_feature_count: int
    encoded_column_count: int
    canonical_column_names: tuple[str, ...]
    input_feature_contract_sha256: str
    projection_contract_sha256: str
    source_input_snapshot_sha256: str
    feature_matrix_sha256: str
    source_case_commitment_sha256: str
    categorical_vocabularies: tuple[tuple[str, tuple[str, ...]], ...]
    constant_column_count: int
    training_case_requirement: int
    model_core_minimum_train_rows: int
    frozen_sample_budget_compatible: bool
    status: str = "AUTHENTIC_DESIGN_INPUTS_QUARANTINED_LABELS_NOT_BOUND"
    target_labels_accessed: bool = False
    holdout_membership_accessed: bool = False
    dataset_admitted: bool = False
    training_authorized: bool = False
    model_deployable: bool = False

def _text(v: Any, label: str) -> str:
    require(type(v) is str and bool(v) and v == v.strip(), label + " must be trimmed string")
    return v

def _field_spec(fields: tuple) -> tuple[tuple[str, str, str], ...]:
    require(type(fields) is tuple and bool(fields), "field recipe must be nonempty tuple")
    out: list[tuple[str, str, str]] = []
    for item in fields:
        require(type(item) is tuple and len(item) == 4,
                "expected (name, source_path, unit, kind) field")
        name, path, unit, kind = item
        _text(name, "feature name")
        require(type(path) is tuple and all(type(p) is str and p for p in path),
                "source path malformed")
        _text(unit, "feature unit")
        require(kind in ("numeric", "categorical"), "unsupported feature kind")
        require(kind != "categorical" or unit == "1", "categorical unit must be 1")
        out.append((name, unit, kind))
    require(len({x[0] for x in out}) == len(out), "duplicate field recipe name")
    return tuple(out)

def build_catalog(cases: tuple, fields: tuple, *, target_id: str,
                  minimum_training_cases: int) -> InputCatalog:
    """Use only already bound M2D PhysicalCase-like immutable input observations.

    Callers must obtain authentic PhysicalCase objects through the independently
    pinned M2C/M2D source readers. This function DOES NOT confer authenticity
    or holdout clearance on objects constructed by an untrusted caller.
    """
    require(type(cases) is tuple and bool(cases), "input cases missing")
    require(type(minimum_training_cases) is int and minimum_training_cases > 0,
            "minimum training case budget invalid")
    _text(target_id, "target id")
    recipe = _field_spec(fields)
    expected_names = tuple(n for n, _, _ in recipe)
    uniq_hashes: set[str] = set()
    uniq_run_ids: set[str] = set()
    proposal_shas: set[str] = set()
    records: list[dict] = []
    provenance: list[dict] = []
    cats: dict[str, set[str]] = {n: set() for n, _, k in recipe if k == "categorical"}
    for case in cases:
        require(getattr(case, "status", None) == "QUARANTINED_DESIGN_PROPOSAL_INPUTS_ONLY",
                "case is not M2D quarantined-design input")
        for f in ("solver_deck_parity_verified", "numerical_certification_issued",
                  "dataset_admitted", "training_authorized"):
            require(getattr(case, f, None) is False, "unexpected authority in physical input")
        case_hash = getattr(case, "case_hash", None)
        require(type(case_hash) is str and SHA_RE.fullmatch(case_hash) is not None,
                "case hash invalid")
        require(case_hash not in uniq_hashes, "duplicate source case")
        uniq_hashes.add(case_hash)
        case_id = _text(getattr(case, "case_id", None), "case id")
        source_run = _text(getattr(case, "source_run_id", None), "source run id")
        require(source_run not in uniq_run_ids, "duplicate accepted run")
        uniq_run_ids.add(source_run)
        proposal_sha = getattr(case, "proposal_sha256", None)
        snapshot_sha = getattr(case, "input_snapshot_sha256", None)
        require(type(proposal_sha) is str and SHA_RE.fullmatch(proposal_sha) is not None,
                "proposal SHA invalid")
        require(type(snapshot_sha) is str and SHA_RE.fullmatch(snapshot_sha) is not None,
                "input snapshot SHA invalid")
        proposal_shas.add(proposal_sha)
        cells = getattr(case, "engineering_inputs", None)
        require(type(cells) is tuple and len(cells) == len(recipe), "engineering input fields drift")
        require(tuple((v[0], v[2]) for v in cells) == tuple((n, u) for n, u, _ in recipe),
                "input field order or unit mismatch")
        require(sha(list(cells)) == snapshot_sha, "M2D canonical input digest mismatch")
        input_tree: dict[str, dict] = {}
        for (name, val, unit), (_, _, kind) in zip(cells, recipe):
            if kind == "numeric":
                require(type(val) in (float, int) and math.isfinite(float(val)),
                        "nonfinite/bool numeric engineering input")
            else:
                _text(val, "categorical engineering input")
                cats[name].add(val)
            input_tree[name] = {"value": val, "unit": unit}
        records.append({"row_id": case_hash, "engineering_inputs": input_tree})
        provenance.append({"case_id": case_id, "case_hash": case_hash,
                           "source_run_id": source_run, "proposal_sha": proposal_sha,
                           "input_snapshot_sha": snapshot_sha})
    require(len(proposal_shas) == 1, "mixed proposal revisions require separate catalogs")
    # Sorted observed vocabularies define an immutable, versioned input schema;
    # a new size/material must generate a new schema/model, not a silent fallback.
    feature_spec = []
    for name, unit, kind in recipe:
        field = {"name": name, "unit": unit, "kind": kind}
        if kind == "categorical":
            field["vocabulary"] = sorted(cats[name])
        feature_spec.append(field)
    contract = compile_feature_contract({
        "schema": "threadrom.rom.feature_contract.v1", "target_id": target_id,
        "version": VERSION, "features": feature_spec,
    })
    projection = compile_projection_contract(contract, {
        "schema": "threadrom.rom.feature_projection.v1", "target_id": target_id,
        "version": VERSION, "feature_contract_sha256": contract.sha256,
        "bindings": [{"feature_name": n, "source_path": [n]} for n in expected_names],
    })
    batch = project_canonical_engineering_inputs(contract, projection, records)
    require(not batch.training_authorized and not batch.admission_performed
            and not batch.partitions_assigned and not batch.feature_matrix.training_authorized,
            "quarantine authority changed")
    require(batch.feature_matrix.row_ids == tuple(sorted(uniq_hashes)),
            "projected row identities drift")
    width = len(contract.column_names)
    matrix = batch.feature_matrix.values
    constant_count = sum(all(row[j] == matrix[0][j] for row in matrix)
                         for j in range(width))
    return InputCatalog(
        target_id=target_id, case_count=len(cases), declared_feature_count=len(recipe),
        encoded_column_count=width,
        canonical_column_names=contract.column_names,
        input_feature_contract_sha256=contract.sha256,
        projection_contract_sha256=projection.sha256,
        source_input_snapshot_sha256=batch.source_snapshot_sha256,
        feature_matrix_sha256=batch.feature_matrix.sha256,
        source_case_commitment_sha256=sha(sorted(provenance, key=lambda x: x["case_hash"])),
        categorical_vocabularies=tuple((name, tuple(sorted(vals))) for name, vals in sorted(cats.items())),
        constant_column_count=constant_count,
        training_case_requirement=minimum_training_cases,
        model_core_minimum_train_rows=width + 2,
        frozen_sample_budget_compatible=(width + 2 <= minimum_training_cases),
    )
