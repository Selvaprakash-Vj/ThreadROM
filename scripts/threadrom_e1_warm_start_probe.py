"""Live analytical fallback probe and opaque calibration dependency inventory.

Uses the preceding verified historical recipe selector. Never parses the bulk
calibration store. Its observed digest is not a trusted source-scope record.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.engineering_gateway import _file, _sha
from threadrom.engineering_preparation import MeshRecipe
from threadrom.engineering_warm_start import PREDICTOR_POLICY, preview_warm_start
from threadrom_e1_preparation_preview_v1_1 import historical_nut_recipe_reference, load_pinned_recipe
from threadrom.meshing.complete_joint_mesh_definition import load_complete_joint_mesh_definition
from threadrom.meshing.complete_joint_surface_classification import load_complete_joint_surface_definition
from threadrom.meshing.surface_classification import load_surface_classification_definition
from threadrom.meshing.nut_surface_classification import load_nut_surface_classification_definition
from threadrom.meshing.mesh_levels import load_mesh_level_policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--expected-fem-atlas-sha256', required=True)
    parser.add_argument('--expected-policy-sha256', required=True)
    parser.add_argument('--expected-mesh-atlas-sha256', required=True)
    parser.add_argument('--historical-recipe-wave', required=True)
    parser.add_argument('--owner-authorizes-read-only-probe', required=True, action='store_true')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    pins = {}
    def load(relative, loader, expected=None):
        value, pin = load_pinned_recipe(root, relative, loader, expected)
        pins[relative] = pin
        return value
    closure = load('docs/phase3_geometry_mesh_atlas/slice1_closure.json',
                   lambda p: json.loads(p.read_text(encoding='utf-8-sig')))
    nut, nut_sha = historical_nut_recipe_reference(args.historical_recipe_wave,
                                                   closure['source_evidence'][args.historical_recipe_wave])
    mesh = load('config/complete_joint_mesh.toml', load_complete_joint_mesh_definition)
    recipe = MeshRecipe(mesh,
        load('config/complete_joint_surface_classification.toml', load_complete_joint_surface_definition),
        load('config/surface_classification.toml', load_surface_classification_definition),
        load('config/nut_surface_classification.toml', load_nut_surface_classification_definition),
        load('config/' + mesh.bolt_mesh_level_policy, load_mesh_level_policy),
        load(nut, load_mesh_level_policy, nut_sha))
    result = preview_warm_start(repo_root=root, case=phase2_certification_case(), recipe=recipe,
        expected_atlas_sha256=args.expected_fem_atlas_sha256,
        expected_policy_sha256=args.expected_policy_sha256,
        expected_mesh_atlas_sha256=args.expected_mesh_atlas_sha256)
    for relative, pin in pins.items():
        if _sha(_file(root, relative)) != pin:
            raise RuntimeError('Recipe source changed during probe')
    print('Gateway route:', result.preparation.gateway.route)
    print('Mesh reuse disposition:', result.preparation.disposition)
    print('Warm-start status:', result.status)
    print('Analytical seed delta T (C):', result.selected_delta_temperature_c)
    print('Learned predictor evaluated:', result.prediction is not None)
    print('Preparation authorized:', result.preparation_authorized)
    print('Solver launch authorized:', result.solver_launch_authorized)
    if result.status != 'ANALYTICAL_ONLY_NO_TRUSTED_CALIBRATION_SCOPE' or result.prediction is not None:
        raise RuntimeError('Unexpected live probe route')
    if result.preparation_authorized or result.solver_launch_authorized:
        raise RuntimeError('Unexpected authorization')
    print('Opaque dependency digests (observed, NOT authority):')
    for relative in ('docs/phase3_calibration_knowledge/observations_v1.json', PREDICTOR_POLICY):
        path = _file(root, relative)
        print(relative, path.stat().st_size, _sha(path))
    print('NO CALIBRATION LABEL PARSE / NO SOLVER / NO DATASET MUTATION / NO MODEL PROMOTION')


if __name__ == '__main__':
    main()
