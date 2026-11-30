"""M2D: bind frozen diversified DOE design inputs to M2C case provenance.

Only a quarantined candidate-input view. Case identity matching is NOT proof of
solver-deck parity, DA08 numerical certification or DA01-DA12 admission.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from threadrom.rom_core.features import compile_feature_contract
from threadrom.rom_core.feature_projection import (
    compile_projection_contract, project_canonical_engineering_inputs,
)
from threadrom.rom_core.source_lineage import (
    SourceLineageError, require, pinned_json,
)
from threadrom.rom_v1.member_shortening_source_lineage import load_m12_candidates

# Source pin comes from the original frozen Phase 3 DOE design, not calculated
# from the calibration/preparation records or from the names of the cases.
PROPOSAL_PATH = "docs/phase3_diversified_doe/design_proposal.json"
PROPOSAL_SHA256 = "a386da9648af88b5577386efdc16643b0b099fe2614c2bcc18c0e8973d141e1e"

# Feature names and source-schema paths are target-specific; no material or
# bolt-size values are encoded. The target-neutral M2B projector does the work.
# Unit authority here is explicitly limited to named fields of the frozen DOE
# schema; an independently signed unit schema/deck-parity claim is NOT made.
FIELDS = (
    ("bolt_length_mm", ("fastener", "bolt_length_mm"), "mm", "numeric"),
    ("bolt_material_id", ("fastener", "bolt_material_id"), "1", "categorical"),
    ("nut_material_id", ("fastener", "nut_material_id"), "1", "categorical"),
    ("thread_designation", ("fastener", "thread_designation"), "1", "categorical"),
    ("target_preload_n", ("loading", "target_preload_n"), "N", "numeric"),
    ("external_axial_load_n", ("loading", "external_axial_load_n"), "N", "numeric"),
    ("head_bearing_friction", ("interfaces", "head_bearing_friction_coefficient"), "1", "numeric"),
    ("nut_bearing_friction", ("interfaces", "nut_bearing_friction_coefficient"), "1", "numeric"),
    ("thread_friction", ("interfaces", "thread_friction_coefficient"), "1", "numeric"),
    ("member_interface_friction", ("interfaces", "member_interface_friction_coefficient"), "1", "numeric"),
    ("head_thickness_mm", ("layers", "head_side_member", "thickness_mm"), "mm", "numeric"),
    ("nut_thickness_mm", ("layers", "nut_side_member", "thickness_mm"), "mm", "numeric"),
    ("head_outer_diameter_mm", ("layers", "head_side_member", "outer_diameter_mm"), "mm", "numeric"),
    ("nut_outer_diameter_mm", ("layers", "nut_side_member", "outer_diameter_mm"), "mm", "numeric"),
    ("head_hole_diameter_mm", ("layers", "head_side_member", "clearance_hole_diameter_mm"), "mm", "numeric"),
    ("nut_hole_diameter_mm", ("layers", "nut_side_member", "clearance_hole_diameter_mm"), "mm", "numeric"),
    ("head_member_material_id", ("layers", "head_side_member", "material_id"), "1", "categorical"),
    ("nut_member_material_id", ("layers", "nut_side_member", "material_id"), "1", "categorical"),
)


@dataclass(frozen=True, slots=True)
class PhysicalCase:
    case_id: str
    case_hash: str
    source_run_id: str
    proposal_sha256: str
    input_snapshot_sha256: str
    engineering_inputs: tuple[tuple[str, object, str], ...]
    status: str = "QUARANTINED_DESIGN_PROPOSAL_INPUTS_ONLY"
    solver_deck_parity_verified: bool = False
    numerical_certification_issued: bool = False
    dataset_admitted: bool = False
    training_authorized: bool = False


def _get(obj: object, parts: tuple[str, ...]) -> object:
    for part in parts:
        require(type(obj) is dict and part in obj,
                "missing DOE engineering input " + ".".join(parts))
        obj = obj[part]
    return obj


def _scalar(value: object, unit: str, kind: str, name: str, source_key: str) -> object:
    if kind == "numeric":
        require(type(value) in (int, float) and math.isfinite(float(value)),
                "invalid numerical DOE input " + name)
        require((unit == "mm" and source_key.endswith("_mm")) or
                (unit == "N" and source_key.endswith("_n")) or
                (unit == "1" and source_key.endswith("_friction_coefficient")),
                "source-name unit convention mismatch " + name)
        x = float(value)
        require(x >= 0.0, "negative physical DOE quantity " + name)
        if "friction" in name:
            require(x <= 1.0, "friction coefficient out of range")
        if "preload" in name or "length_mm" in name or "thickness_mm" in name or "diameter_mm" in name:
            require(x > 0.0, "required positive physical DOE quantity " + name)
        return x
    require(kind == "categorical" and unit == "1" and type(value) is str and
            bool(value) and value.strip() == value,
            "invalid categorical DOE input " + name)
    return value


def bind_proposal_case(proposal: Mapping[str, object], binding: object,
                       proposal_sha256: str) -> PhysicalCase:
    """Bind proposal product_case to already-verified M2C run identity.

    Deliberately does not purport to prove that the exact values reached the
    original generated solver deck; that requires a separate deck-input check.
    """
    require(type(proposal) is dict and type(proposal.get("cases")) is list,
            "frozen DOE proposal cases missing")
    require(type(proposal_sha256) is str and len(proposal_sha256) == 64,
            "proposal digest absent")
    for flag in ("admitted", "training_authorized", "source_mesh_verified"):
        require(getattr(binding, flag, None) is (flag == "source_mesh_verified"),
                "M2C provenance is not verified and quarantined")
    matches = [r for r in proposal["cases"] if type(r) is dict and
               r.get("case_hash") == binding.case_hash]
    require(len(matches) == 1, "frozen DOE case identity missing or duplicated")
    record = matches[0]
    require(record.get("proposal_id") == binding.case_id,
            "DOE proposal case ID mismatch")
    require(record.get("preparation_run_id") == binding.source_run_id.rsplit("_cal_", 1)[0]
            and binding.source_run_id.endswith("_cal_02"),
            "DOE proposal and accepted preparation run disagree")
    require(record.get("dataset_admission_status") == "NOT_EVALUATED" and
            record.get("fem_execution_authorized") is False,
            "proposal must remain non-authorizing")
    pc = record.get("product_case")
    require(type(pc) is dict and pc.get("schema_version") == 1,
            "missing supported product_case schema")
    require(pc.get("fastener", {}).get("thread_designation") ==
            record.get("thread_designation"), "thread identity mismatch")
    layers = _get(pc, ("members", "layers"))
    require(type(layers) is list and len(layers) == 2 and
            all(type(l) is dict for l in layers), "expected two named DOE member layers")
    by_name = {layer.get("layer_id"): layer for layer in layers}
    require(len(by_name) == 2 and set(by_name) ==
            {"head_side_member", "nut_side_member"}, "layer identities ambiguous")
    require(by_name["head_side_member"].get("material_id") ==
            by_name["nut_side_member"].get("material_id") ==
            record.get("member_material_id"), "proposal member material mismatch")
    # No solver/calibration results or normalization coordinates enter the tree.
    source = {**pc, "layers": by_name}
    cells = []
    for name, path, unit, kind in FIELDS:
        v = _scalar(_get(source, path), unit, kind, name, path[-1])
        cells.append((name, v, unit))
    payload = json.dumps(cells, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return PhysicalCase(binding.case_id, binding.case_hash, binding.source_run_id,
                        proposal_sha256, digest, tuple(cells))


def load_candidate_physical_cases(root: Path) -> tuple[PhysicalCase, ...]:
    doc = pinned_json(root, PROPOSAL_PATH, PROPOSAL_SHA256)
    bindings = load_m12_candidates(root)  # selected by frozen cohort review
    return tuple(bind_proposal_case(doc.object, b, doc.sha256) for b in bindings)


def provisional_feature_projection(cases: tuple[PhysicalCase, ...]):
    """Exercise real-valued M2A/M2B projection, strictly *not* model fitting.

    Categorical vocabulary here describes only currently quarantined source
    records; it is not an approved inference-domain or trained vocabulary.
    """
    require(type(cases) is tuple and bool(cases), "no quarantined physical cases")
    require(len({c.case_hash for c in cases}) == len(cases), "duplicate physical case")
    data = [dict((n, (v, unit)) for n, v, unit in c.engineering_inputs)
            for c in cases]
    fields = []
    for name, _, unit, kind in FIELDS:
        f = {"name": name, "kind": kind, "unit": unit}
        if kind == "categorical":
            f["vocabulary"] = sorted({d[name][0] for d in data})
        fields.append(f)
    fc = compile_feature_contract({
        "schema": "threadrom.rom.feature_contract.v1",
        "target_id": "member_shortening_v1", "version": "m2d_provisional_v1",
        "features": fields,
    })
    projection = compile_projection_contract(fc, {
        "schema": "threadrom.rom.feature_projection.v1",
        "target_id": fc.target_id, "version": "m2d_provisional_v1",
        "feature_contract_sha256": fc.sha256,
        "bindings": [{"feature_name": name, "source_path": [name]}
                     for name, _, _, _ in FIELDS],
    })
    records = [{"row_id": c.case_hash, "engineering_inputs": {
        name: {"value": v, "unit": unit} for name, v, unit in c.engineering_inputs
    }} for c in cases]
    batch = project_canonical_engineering_inputs(fc, projection, records)
    require(not batch.training_authorized and not batch.admission_performed and
            not batch.partitions_assigned and not batch.feature_matrix.training_authorized,
            "quarantined feature release attempted")
    return fc, projection, batch
