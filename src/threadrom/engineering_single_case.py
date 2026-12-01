"""One-case physical preparation and CAL_01 candidate deck, never a launch.

The caller supplies exact recipe/evidence pins and an isolated fresh output
folder, and serializes against all asset writers. A failed preparation keeps
its scratch artifacts but never publishes a success receipt. No FEM results,
calibration stores, job registry or holdout membership are read here.
"""
from __future__ import annotations

from dataclasses import asdict
import math
from pathlib import Path
import shutil

from threadrom.case.resolver import resolve_case
from threadrom.case.resolution_serialization import resolution_sha256
from threadrom.case.serialization import canonical_case_payload, case_sha256
from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.engineering_atlas_versions import _load_parent
from threadrom.engineering_observation_registry import _check_path
from threadrom.engineering_observations import canonical, digest
from threadrom.engineering_preparation import MESH_ATLAS, MeshRecipe
from threadrom.engineering_request import CATALOG, route_engineering_request
from threadrom.factory.fem_case_preparation import derive_fem_case_preparation
from threadrom.factory.fem_case_geometry import build_fem_case_geometry
from threadrom.factory.fem_case_mesh import generate_fem_case_grouped_mesh
from threadrom.factory.geometry_adapter import build_geometry_definitions
from threadrom.factory.geometry_identity import joint_geometry_bundle_sha256
from threadrom.factory.fem_case_definition_bundle import build_generic_fem_definition_bundle
from threadrom.factory.preload_calibration_campaign import derive_initial_preload_calibration_trial
from threadrom.factory.fem_preload_calibration_deck import write_fem_preload_calibration_trial_deck
from threadrom.geometry.complete_joint_assembly import load_assembly_geometry_validation_policy
from threadrom.meshing.complete_joint_mesh_definition import load_complete_joint_mesh_definition
from threadrom.meshing.complete_joint_surface_classification import load_complete_joint_surface_definition
from threadrom.meshing.surface_classification import load_surface_classification_definition
from threadrom.meshing.nut_surface_classification import load_nut_surface_classification_definition
from threadrom.meshing.mesh_levels import load_mesh_level_policy
from threadrom.meshing.tetrahedral_quality import load_mesh_quality_definition, analyze_tetrahedral_mesh_quality
from threadrom.solver.complete_joint_calculix_transfer import load_complete_joint_calculix_transfer_definition, read_grouped_complete_joint_mesh
from threadrom.solver.complete_joint_contact import load_complete_joint_contact_definition
from threadrom.solver.complete_joint_boundary_regions import load_complete_joint_boundary_region_definition
from threadrom.solver.complete_joint_preload import load_complete_joint_preload_definition

# Paths are recipe roles, not hardcoded product dimensions or DOE cohorts.
LOADERS = {
    'config/complete_joint_mesh.toml': load_complete_joint_mesh_definition,
    'config/complete_joint_surface_classification.toml': load_complete_joint_surface_definition,
    'config/surface_classification.toml': load_surface_classification_definition,
    'config/nut_surface_classification.toml': load_nut_surface_classification_definition,
    'config/assembly_geometry_validation.toml': load_assembly_geometry_validation_policy,
    'config/complete_joint_mesh_quality.toml': load_mesh_quality_definition,
    'config/complete_joint_calculix_transfer.toml': load_complete_joint_calculix_transfer_definition,
    'config/complete_joint_contact.toml': load_complete_joint_contact_definition,
    'config/complete_joint_boundary_regions.toml': load_complete_joint_boundary_region_definition,
    'config/complete_joint_preload.toml': load_complete_joint_preload_definition,
}
STATUS = 'SINGLE_CASE_CAL01_CANDIDATE_PREPARED_EXECUTION_BLOCKED'


def _verify(root, pins):
    for rel, sha in pins.items():
        _require(_digest(sha) and _sha(_file(root, rel)) == sha, 'Preparation source SHA drift: '+rel)


def _load(root, pins, nut_path):
    _require(isinstance(pins, dict) and isinstance(nut_path, str) and
             nut_path.startswith(('config/', 'simulations/staging/', 'simulations/archive/')) and
             nut_path.endswith('.toml'), 'Invalid explicit recipe selection')
    _require(set(LOADERS) <= set(pins), 'Missing preparation policy pins')
    mesh_path='config/complete_joint_mesh.toml'
    _verify(root, {mesh_path:pins[mesh_path]})
    mesh=LOADERS[mesh_path](_file(root,mesh_path))
    bolt_path = 'config/'+mesh.bolt_mesh_level_policy
    _require(bolt_path.endswith('.toml') and set(pins) == set(LOADERS) | {bolt_path, nut_path}, 'Unexpected or missing mesh recipe roles')
    _verify(root, pins)
    p = {rel: loader(_file(root, rel)) for rel, loader in LOADERS.items() if rel!=mesh_path}
    p[mesh_path]=mesh
    recipe = MeshRecipe(mesh, p['config/complete_joint_surface_classification.toml'],
        p['config/surface_classification.toml'], p['config/nut_surface_classification.toml'],
        load_mesh_level_policy(_file(root, bolt_path)), load_mesh_level_policy(_file(root, nut_path)))
    _verify(root, pins)
    return recipe, p


def _asset(root, asset, target):
    source = _file(root, asset.relative_path)
    _require(_sha(source) == asset.sha256, 'Reuse source changed before copy')
    with source.open('rb') as src, target.open('xb') as dst:
        shutil.copyfileobj(src, dst, 8*1024*1024)
    _require(_sha(target) == asset.sha256 and _sha(source) == asset.sha256, 'Reuse copy/source drift')


def _fresh_output(root, output):
    output = Path(output)
    _require(output.is_absolute() and '..' not in output.parts, 'Absolute output path required')
    _check_path(output, directory=True, missing_leaf=True)
    _require(not output.exists() and not output.is_relative_to(root) and not root.is_relative_to(output),
             'Fresh isolated output directory outside repository required')
    return output


def _generated_file(output, path):
    path = Path(path)
    _check_path(path, directory=False)
    _require(path.resolve(strict=True).is_relative_to(output.resolve(strict=True)) and path.stat().st_size>0,
             'Generated asset is outside preparation scope or empty')
    return path


def prepare_single_case(*, repo_root: Path, case, expected_case_hash: str,
                        expected_atlas_sha256: str, expected_policy_sha256: str,
                        expected_successor_sha256: str, expected_mesh_atlas_sha256: str,
                        recipe_source_pins: dict[str, str], nut_mesh_policy_path: str,
                        output_directory: Path, owner_authorizes_preparation_write: bool=False,
                        owner_authorizes_missing_asset_generation: bool=False):
    """Materialize a fresh private CAL_01 candidate from a canonical product case.

    This is not a prepared factory job, numerical certificate, launch authority,
    cross-campaign duplicate clearance or proof that no FEM evidence exists.
    Only analytical Trial-1 is used: no unscoped learned calibration reads.
    """
    _require(owner_authorizes_preparation_write is True and type(owner_authorizes_missing_asset_generation) is bool,
             'Explicit preparation write authorization required')
    root = Path(repo_root).resolve(strict=True)
    output = _fresh_output(root, output_directory)
    _require(_digest(expected_case_hash) and case_sha256(case)==expected_case_hash, 'Canonical request SHA mismatch')
    _require(_digest(expected_successor_sha256), 'Explicit successor or frozen atlas identity required')
    recipe, policies = _load(root, recipe_source_pins, nut_mesh_policy_path)
    successor = None if expected_successor_sha256==expected_atlas_sha256 else expected_successor_sha256
    result = route_engineering_request(repo_root=root, case=case, expected_atlas_sha256=expected_atlas_sha256,
        expected_policy_sha256=expected_policy_sha256, expected_successor_sha256=successor,
        recipe=recipe, expected_mesh_atlas_sha256=expected_mesh_atlas_sha256)
    _require(result.route=='FEM_PREPARATION_REVIEW_REQUIRED' and result.warm_start is not None and
             result.research is None and not result.solver_launch_authorized, 'Request does not permit FEM preparation')
    w = result.warm_start; p = w.preparation; ident = p.identity
    _require(ident is not None and w.status=='ANALYTICAL_ONLY_NO_TRUSTED_CALIBRATION_SCOPE' and
             p.disposition in ('REUSE_GEOMETRY_AND_MESH','REUSE_GEOMETRY_GENERATE_MESH','GENERATE_GEOMETRY_AND_MESH') and
             (p.geometry is not None)==(p.disposition!='GENERATE_GEOMETRY_AND_MESH') and
             (p.mesh is not None)==(p.disposition=='REUSE_GEOMETRY_AND_MESH'), 'Invalid preparation disposition')
    _require(p.disposition=='REUSE_GEOMETRY_AND_MESH' or owner_authorizes_missing_asset_generation is True,
             'Missing CAD/mesh generation not authorized')
    resolved = resolve_case(case, material_catalog=CATALOG)
    prep = derive_fem_case_preparation(resolved)
    _require(resolved.case_hash==expected_case_hash and resolution_sha256(resolved)==result.gateway.resolution_hash,
             'Resolved request drift')
    lineage=[]
    if successor is not None:
        _,_,lineage=_load_parent(root,successor,expected_atlas_sha256,expected_policy_sha256)
    pins={**recipe_source_pins, ATLAS:expected_atlas_sha256, POLICY:expected_policy_sha256,
          MESH_ATLAS:expected_mesh_atlas_sha256, **dict(lineage)}
    for asset in (p.geometry,p.mesh):
        if asset is not None: pins[asset.relative_path]=asset.sha256
    _verify(root,pins)
    # Exclusive directory creation; no existing job or artifact is overwritten.
    output.mkdir(exist_ok=False)
    geometry = build_geometry_definitions(resolved)
    if p.geometry is not None:
        step=output/'joint.step'; _asset(root,p.geometry,step)
    else:
        a=build_fem_case_geometry(resolved,artifact_root=output,
            validation_policy=policies['config/assembly_geometry_validation.toml'])
        _require(a.case_hash==expected_case_hash and a.run_id==prep.identity.run_id, 'Generated geometry identity drift')
        geometry=a.geometry;step=_generated_file(output,a.step_path)
    _require(joint_geometry_bundle_sha256(resolved,geometry)==ident.geometry_identity_sha256, 'Geometry identity drift')
    if p.mesh is not None:
        mesh=output/'joint.msh';_asset(root,p.mesh,mesh)
    else:
        a=generate_fem_case_grouped_mesh(resolved,geometry,step_path=step,artifact_root=output,
            mesh_template=recipe.mesh_template,joint_classification_template=recipe.joint_classification_template,
            bolt_classification_template=recipe.bolt_classification_template,nut_classification_template=recipe.nut_classification_template,
            bolt_mesh_level_policy=recipe.bolt_mesh_level_policy,nut_mesh_level_policy=recipe.nut_mesh_level_policy,
            local_refinement_policy=recipe.local_refinement_policy)
        _require(a.case_hash==expected_case_hash and a.run_id==prep.identity.run_id and a.definitions.mesh_id==ident.mesh_id and
                 a.definitions.joint_geometry_id==ident.geometry_id and a.definitions.classification_sha256==ident.classification_sha256,
                 'Generated mesh identity drift')
        mesh=_generated_file(output,a.msh_path)
    assets_before={str(x.relative_to(output).as_posix()):_sha(x) for x in (step,mesh)}
    # The original quality gate is required for reused as well as generated meshes.
    quality=analyze_tetrahedral_mesh_quality(mesh,policies['config/complete_joint_mesh_quality.toml'])
    _require(quality.degenerate_count==0 and quality.node_count>0 and quality.tetrahedron_count>0 and
             all(math.isfinite(x) for x in (quality.minimum_volume_mm3,quality.minimum_mean_ratio,quality.maximum_edge_ratio)),
             'Invalid mesh quality receipt')
    bundle=build_generic_fem_definition_bundle(resolved,mesh_id=ident.mesh_id,geometry_id=ident.geometry_id,
        classification_id=ident.classification_id,source_mesh_name=mesh.name,
        transfer_template=policies['config/complete_joint_calculix_transfer.toml'],
        contact_template=policies['config/complete_joint_contact.toml'],boundary_template=policies['config/complete_joint_boundary_regions.toml'],
        material_catalog=CATALOG)
    _require(bundle.preparation==prep and bundle.calibration_seed.predicted_delta_temperature_c==w.selected_delta_temperature_c,
             'CAL_01 identity or seed drift')
    mesh_data=read_grouped_complete_joint_mesh(mesh,bundle.transfer)
    trial=derive_initial_preload_calibration_trial(seed=bundle.calibration_seed,case_run_id=prep.identity.run_id)
    deck_path=output/(trial.run_id+'.candidate.inp')
    deck=write_fem_preload_calibration_trial_deck(mesh_data=mesh_data,bundle=bundle,trial=trial,
        reference_temperature_c=policies['config/complete_joint_preload.toml'].thermal.reference_temperature_c,input_path=deck_path)
    _require(deck.trial_index==1 and deck.trial_run_id==trial.run_id and deck.delta_temperature_c==trial.delta_temperature_c and
             deck.checkpoint_count==20 and deck_path.is_file() and deck.size_bytes==deck_path.stat().st_size>0 and
             _sha(deck_path)==deck.sha256, 'Invalid CAL_01 candidate deck receipt')
    _verify(root,pins)
    for rel,sha in assets_before.items(): _require(_sha(output/rel)==sha,'Staged physical asset drift')
    payload={'schema':'threadrom.engineering.single_case_preparation.v1','status':STATUS,
        'case':canonical_case_payload(case),'case_hash':expected_case_hash,'resolution_hash':result.gateway.resolution_hash,
        'case_run_id':prep.identity.run_id,'trial_run_id':trial.run_id,'geometry_mesh_identity':asdict(ident),
        'reuse_disposition':p.disposition,'source_pins':dict(sorted(pins.items())),
        'assets':{**assets_before,deck_path.name:deck.sha256},'mesh_quality':asdict(quality),
        'delta_temperature_c':trial.delta_temperature_c,'checkpoint_count':deck.checkpoint_count,'warm_start_status':w.status,
        'evidence_search_complete':False,'mesh_convergence_certified':False,'physics_acceptance_certified':False,
        'solver_launch_authorized':False,'dataset_admission_authorized':False,'training_authorized':False,
        'production_promotion_authorized':False}
    raw=canonical(payload);receipt=output/'preparation_receipt.json'
    # Atomic success marker; interrupted work never becomes a prepared job.
    import os
    pending=output/'preparation_receipt.pending'
    with pending.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.link(pending,receipt);pending.unlink()
    _require(_sha(receipt)==digest(raw),'Published receipt SHA drift')
    return {'status':STATUS,'case_hash':expected_case_hash,'resolution_hash':result.gateway.resolution_hash,
        'case_run_id':prep.identity.run_id,'trial_run_id':trial.run_id,'reuse_disposition':p.disposition,
        'mesh_quality_verified':True,'node_count':quality.node_count,'tetrahedron_count':quality.tetrahedron_count,
        'minimum_mean_ratio':quality.minimum_mean_ratio,'maximum_edge_ratio':quality.maximum_edge_ratio,
        'deck_sha256':deck.sha256,'deck_size_bytes':deck.size_bytes,'delta_temperature_c':trial.delta_temperature_c,
        'checkpoint_count':deck.checkpoint_count,'receipt_sha256':digest(raw),'output_directory':str(output),
        'solver_launch_authorized':False,'training_authorized':False,'evidence_search_complete':False}
