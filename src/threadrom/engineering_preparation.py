"""Read-only E1 preparation preview using the canonical factory recipe.

This is not a preparation authorization, a mesh-quality assessment, an
exhaustive evidence search, or an instruction to start a solver.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path

from threadrom.case.contract import ThreadROMCase
from threadrom.case.resolver import resolve_case
from threadrom.case.resolution_serialization import resolution_sha256
from threadrom.engineering_gateway import (
    ATLAS, POLICY, GatewayDecision, _digest, _file, _require, _sha,
    plan_fem_request,
)
from threadrom.factory.geometry_mesh_atlas import load_geometry_mesh_atlas
from threadrom.factory.geometry_mesh_reuse import (
    GEOMETRY_GENERATION_ID, MESH_GENERATION_ID, GeometryMeshReuseIdentity,
    derive_geometry_mesh_reuse_identity, resolve_geometry_mesh_reuse,
)
from threadrom.factory.preload_calibration_seed import derive_analytical_thermal_preload_seed_v2
from threadrom.materials.baseline_catalog import BASELINE_MATERIAL_CATALOG
from threadrom.materials.catalog import MaterialCatalog
from threadrom.meshing.complete_joint_mesh_definition import CompleteJointMeshDefinition
from threadrom.meshing.complete_joint_surface_classification import CompleteJointSurfaceClassificationDefinition
from threadrom.meshing.surface_classification import SurfaceClassificationDefinition
from threadrom.meshing.nut_surface_classification import NutSurfaceClassificationDefinition
from threadrom.meshing.mesh_levels import MeshLevelPolicy
from threadrom.meshing.complete_joint_local_refinement import CompleteJointLocalRefinementPolicy

MESH_ATLAS = "docs/phase3_geometry_mesh_atlas/atlas.json"


@dataclass(frozen=True)
class MeshRecipe:
    """Explicit caller-selected factory recipe; never infer fidelity from a case match."""
    mesh_template: CompleteJointMeshDefinition
    joint_classification_template: CompleteJointSurfaceClassificationDefinition
    bolt_classification_template: SurfaceClassificationDefinition
    nut_classification_template: NutSurfaceClassificationDefinition
    bolt_mesh_level_policy: MeshLevelPolicy
    nut_mesh_level_policy: MeshLevelPolicy
    local_refinement_policy: CompleteJointLocalRefinementPolicy | None = None


@dataclass(frozen=True)
class VerifiedAsset:
    relative_path: str
    sha256: str


@dataclass(frozen=True)
class PreparationPreview:
    gateway: GatewayDecision
    disposition: str
    identity: GeometryMeshReuseIdentity | None = None
    geometry: VerifiedAsset | None = None
    mesh: VerifiedAsset | None = None
    mesh_atlas_sha256: str | None = None
    analytical_delta_temperature_c: float | None = None
    learned_warm_start_evaluated: bool = False
    mesh_quality_verified: bool = False
    evidence_search_complete: bool = False
    preparation_authorized: bool = False
    solver_launch_authorized: bool = False


def _asset(root: Path, record: dict, expected_id: str, id_key: str,
           generation: str) -> VerifiedAsset:
    _require(isinstance(record, dict) and record.get(id_key) == expected_id
             and record.get("generation_id") == generation,
             "Reusable asset identity/generation mismatch")
    path, digest = record.get("canonical_artifact_path"), record.get("artifact_sha256")
    paths = record.get("artifact_paths")
    _require(isinstance(path, str) and path.startswith("simulations/")
             and isinstance(paths, list) and path in paths and _digest(digest),
             "Invalid reusable artifact reference")
    file = _file(root, path)
    _require(file.stat().st_size > 0 and _sha(file) == digest,
             "Reusable artifact SHA drift or empty artifact")
    return VerifiedAsset(path, digest)


def preview_fem_preparation(*, repo_root: Path, case: ThreadROMCase,
                            recipe: MeshRecipe, expected_atlas_sha256: str,
                            expected_policy_sha256: str,
                            expected_mesh_atlas_sha256: str,
                            material_catalog: MaterialCatalog = BASELINE_MATERIAL_CATALOG) -> PreparationPreview:
    """Resolve existing evidence first; preview CAD/mesh and analytical seed on a miss.

    No protected outcome or calibration observation store is read. An atlas
    miss remains a miss, not proof of absent FEM evidence. Asset bytes are
    verified, not certified for quality or use. Revalidate at execution time.
    """
    root = Path(repo_root).resolve(strict=True)
    gateway = plan_fem_request(repo_root=root, case=case,
                               expected_atlas_sha256=expected_atlas_sha256,
                               expected_policy_sha256=expected_policy_sha256,
                               material_catalog=material_catalog)
    if gateway.route != "NO_EXACT_ATLAS_MATCH_FURTHER_SEARCH_REQUIRED":
        return PreparationPreview(gateway, "NOT_NEEDED_OR_BLOCKED")
    _require(isinstance(recipe, MeshRecipe), "Explicit factory recipe required")
    _require(_digest(expected_mesh_atlas_sha256), "Trusted mesh atlas digest required")
    atlas_path = _file(root, MESH_ATLAS)
    _require(_sha(atlas_path) == expected_mesh_atlas_sha256, "Mesh atlas SHA drift")
    atlas = load_geometry_mesh_atlas(atlas_path)
    resolved = resolve_case(case, material_catalog=material_catalog)
    _require(resolved.case_hash == gateway.case_hash and
             resolution_sha256(resolved) == gateway.resolution_hash,
             "Gateway/preparation identity drift")
    identity = derive_geometry_mesh_reuse_identity(
        resolved, mesh_template=recipe.mesh_template,
        joint_classification_template=recipe.joint_classification_template,
        bolt_classification_template=recipe.bolt_classification_template,
        nut_classification_template=recipe.nut_classification_template,
        bolt_mesh_level_policy=recipe.bolt_mesh_level_policy,
        nut_mesh_level_policy=recipe.nut_mesh_level_policy,
        local_refinement_policy=recipe.local_refinement_policy,
    )
    reuse = resolve_geometry_mesh_reuse(atlas, identity)
    geometry = None if reuse.geometry_record is None else _asset(
        root, reuse.geometry_record, identity.geometry_id, "geometry_id", GEOMETRY_GENERATION_ID)
    mesh = None if reuse.mesh_record is None else _asset(
        root, reuse.mesh_record, identity.mesh_id, "mesh_id", MESH_GENERATION_ID)
    seed = derive_analytical_thermal_preload_seed_v2(resolved, material_catalog=material_catalog)
    delta = seed.predicted_delta_temperature_c
    _require(math.isfinite(delta) and delta < 0, "Invalid analytical preload seed")
    _require(_sha(atlas_path) == expected_mesh_atlas_sha256 and
             _sha(_file(root, ATLAS)) == expected_atlas_sha256 and
             _sha(_file(root, POLICY)) == expected_policy_sha256,
             "Authority changed during preparation preview")
    return PreparationPreview(gateway, reuse.disposition, identity, geometry, mesh,
                              expected_mesh_atlas_sha256, delta)
