"""Owner-authorized local diagnostic using an explicitly selected historical recipe.

Current mesh atlas SHA is an observed snapshot pin only, not a certified authority.
No protected policy parsing, CAD generation, meshing, solver launch or mutation.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.engineering_gateway import _digest, _file, _sha
from threadrom.engineering_preparation import MESH_ATLAS, MeshRecipe, preview_fem_preparation
from threadrom.meshing.complete_joint_mesh_definition import load_complete_joint_mesh_definition
from threadrom.meshing.complete_joint_surface_classification import load_complete_joint_surface_definition
from threadrom.meshing.surface_classification import load_surface_classification_definition
from threadrom.meshing.nut_surface_classification import load_nut_surface_classification_definition
from threadrom.meshing.mesh_levels import load_mesh_level_policy


def historical_nut_recipe_reference(wave: str, history: dict) -> tuple[str, str]:
    """Validate the closure reference against the historical builder layout.

    This is a diagnostic recipe selector, not a general factory path contract.
    Actual bytes are checked by load() before and after the canonical loader.
    """
    match = re.fullmatch(r"(TRM-DDOE-[0-9]+)-(W[0-9]+)", wave)
    if match is None or not isinstance(history, dict):
        raise RuntimeError("Invalid historical recipe wave or record")
    campaign, wave_dir = match.groups()
    expected_path = (
        f"simulations/staging/phase3_diversified_doe/{campaign}/{wave_dir}/"
        f"{wave_dir.lower()}_targeted_nut_mesh_levels.toml"
    )
    relative = history.get("nut_mesh_policy_path")
    digest = history.get("nut_mesh_policy_sha256")
    if relative != expected_path or not _digest(digest):
        raise RuntimeError("Invalid historical nut mesh policy reference")
    return relative, digest


def load_pinned_recipe(root: Path, relative: str, loader, expected=None):
    """Read only a contained, non-linked file, with an optional trusted pin."""
    if expected is not None and not _digest(expected):
        raise RuntimeError("Invalid recipe SHA256 pin")
    p = _file(root, relative)
    pin = _sha(p)
    if expected is not None and pin != expected:
        raise RuntimeError("Historical recipe source SHA drift: " + relative)
    value = loader(p)
    if _sha(_file(root, relative)) != pin:
        raise RuntimeError("Recipe source changed during load: " + relative)
    return value, pin


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--expected-fem-atlas-sha256',required=True)
    parser.add_argument('--expected-policy-sha256',required=True)
    parser.add_argument('--historical-recipe-wave',required=True)
    parser.add_argument('--owner-authorizes-read-only-preview',action='store_true',required=True)
    args=parser.parse_args()
    root=args.root.resolve(strict=True)
    pins={}
    def load(relative, loader, expected=None):
        value,pin=load_pinned_recipe(root,relative,loader,expected)
        pins[relative]=pin
        return value
    def config(relative,loader,expected=None):
        if not relative.startswith('config/'):
            raise RuntimeError('Recipe file outside configuration directory')
        return load(relative,loader,expected)
    closure=load('docs/phase3_geometry_mesh_atlas/slice1_closure.json',
                 lambda p:json.loads(p.read_text(encoding='utf-8-sig')))
    history=closure['source_evidence'][args.historical_recipe_wave]
    nut_path,nut_pin=historical_nut_recipe_reference(args.historical_recipe_wave,history)
    mesh=config('config/complete_joint_mesh.toml',load_complete_joint_mesh_definition)
    recipe=MeshRecipe(mesh,
        config('config/complete_joint_surface_classification.toml',load_complete_joint_surface_definition),
        config('config/surface_classification.toml',load_surface_classification_definition),
        config('config/nut_surface_classification.toml',load_nut_surface_classification_definition),
        config('config/'+mesh.bolt_mesh_level_policy,load_mesh_level_policy),
        load(nut_path,load_mesh_level_policy,nut_pin))
    mesh_pin=_sha(_file(root,MESH_ATLAS))
    print('Snapshot scope: observed local mesh atlas and historical recipe; NOT launch authority')
    print('Mesh atlas observed SHA256:',mesh_pin)
    print('Recipe source hashes:',json.dumps(pins,sort_keys=True))
    result=preview_fem_preparation(repo_root=root,case=phase2_certification_case(),recipe=recipe,
        expected_atlas_sha256=args.expected_fem_atlas_sha256,expected_policy_sha256=args.expected_policy_sha256,
        expected_mesh_atlas_sha256=mesh_pin)
    for relative,pin in pins.items():
        if _sha(_file(root,relative))!=pin:
            raise RuntimeError('Recipe source changed during preview: '+relative)
    print('Gateway route:',result.gateway.route)
    print('Mesh reuse disposition:',result.disposition)
    print('Canonical case SHA256:',result.gateway.case_hash)
    print('Geometry recipe SHA256:',result.identity.geometry_identity_sha256 if result.identity else None)
    print('Mesh recipe SHA256:',result.identity.mesh_identity_sha256 if result.identity else None)
    print('Geometry artifact bytes verified:',result.geometry is not None)
    print('Mesh artifact bytes verified:',result.mesh is not None)
    print('Analytical seed delta T (C):',result.analytical_delta_temperature_c)
    print('Learned warm start evaluated:',result.learned_warm_start_evaluated)
    print('Mesh quality verified:',result.mesh_quality_verified)
    print('Evidence search complete:',result.evidence_search_complete)
    print('Preparation authorized:',result.preparation_authorized)
    print('Solver launch authorized:',result.solver_launch_authorized)
    if result.preparation_authorized or result.solver_launch_authorized:
        raise RuntimeError('Unexpected authorization')
    print('NO CAD / NO MESH GENERATION / NO SOLVER / NO DATASET MUTATION')

if __name__=='__main__':
    main()
