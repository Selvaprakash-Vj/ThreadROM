"""E1 integration against actual factory identity and seed functions, synthetic assets."""
from dataclasses import replace
import json
import pytest
from threadrom.case.resolver import resolve_case
from threadrom.engineering_gateway import ATLAS, POLICY, GatewayIntegrityError
from threadrom.engineering_preparation import MESH_ATLAS, MeshRecipe, preview_fem_preparation
from threadrom.factory.geometry_mesh_atlas import new_geometry_mesh_atlas, register_geometry_asset, register_mesh_asset
from threadrom.factory.geometry_mesh_reuse import GEOMETRY_GENERATION_ID, MESH_GENERATION_ID
from threadrom.meshing.complete_joint_mesh_definition import CompleteJointMeshDefinition
from threadrom.meshing.complete_joint_surface_classification import CompleteJointSurfaceClassificationDefinition
from threadrom.meshing.surface_classification import SurfaceClassificationDefinition
from threadrom.meshing.nut_surface_classification import NutSurfaceClassificationDefinition
from threadrom.meshing.mesh_levels import MeshLevelPolicy, MeshLevelFactors
from tests.unit.test_engineering_gateway import authority, write


@pytest.fixture
def setup(authority):
    root, case, atlas, row, _, _ = authority
    # Keep one registered case; use a different load as the miss.
    candidate = replace(case, loading=replace(case.loading, target_preload_n=15000.0))
    atlas_sha = write(root, ATLAS, json.dumps(atlas).encode())
    import hashlib
    policy_sha = hashlib.sha256((root / POLICY).read_bytes()).hexdigest()
    mesh = CompleteJointMeshDefinition('m','a','g','c',2,6,1,4.1,False,False,'medium','b','n',4,1,1,1)
    joint = CompleteJointSurfaceClassificationDefinition('c','a','g',.01,.01,(),(),4,6)
    bolt = SurfaceClassificationDefinition('m','g',.01,'top','bearing','sides','thread','tip','transition',1,1,1,1,1)
    nut = NutSurfaceClassificationDefinition('m','g',.01,.01,'lower','upper','hex','internal','transition',1,1,1,1)
    levels = MeshLevelPolicy('p','m','g',(MeshLevelFactors('medium',.8,.2,.3),))
    recipe = MeshRecipe(mesh,joint,bolt,nut,levels,levels)
    assets = new_geometry_mesh_atlas()
    def run(c=candidate, r=recipe, pin=None):
        sha = write(root,MESH_ATLAS,json.dumps(assets).encode())
        return preview_fem_preparation(repo_root=root,case=c,recipe=r,
            expected_atlas_sha256=atlas_sha, expected_policy_sha256=policy_sha,
            expected_mesh_atlas_sha256=pin or sha)
    def register(ident, with_mesh=True):
        gp = 'simulations/staging/fixture/joint.step'
        mp = 'simulations/staging/fixture/joint.msh'
        register_geometry_asset(assets,geometry_id=ident.geometry_id,identity_sha256=ident.geometry_identity_sha256,
            generation_id=GEOMETRY_GENERATION_ID,artifact_path=gp,artifact_sha256=write(root,gp,b'fixture cad'),source_case_id='fixture')
        if with_mesh:
            register_mesh_asset(assets,mesh_id=ident.mesh_id,geometry_id=ident.geometry_id,identity_sha256=ident.mesh_identity_sha256,
                generation_id=MESH_GENERATION_ID,artifact_path=mp,artifact_sha256=write(root,mp,b'fixture mesh'),source_case_id='fixture')
        return gp,mp
    return root,case,candidate,recipe,assets,run,register


def test_real_identity_and_seed(setup):
    *_, run, register = setup
    p = run()
    assert p.disposition == 'GENERATE_GEOMETRY_AND_MESH'
    assert p.identity.mesh_id.startswith('mesh-')
    assert p.analytical_delta_temperature_c < 0
    assert not p.preparation_authorized and not p.solver_launch_authorized
    assert not p.evidence_search_complete and not p.learned_warm_start_evaluated


def test_load_change_reuses_verified_mesh(setup):
    _,_,candidate,_,_,run,register = setup
    p = run(); register(p.identity)
    q = run(replace(candidate,loading=replace(candidate.loading,target_preload_n=12000.0)))
    assert p.gateway.case_hash != q.gateway.case_hash
    assert p.identity == q.identity
    assert q.disposition == 'REUSE_GEOMETRY_AND_MESH'
    assert q.geometry and q.mesh and not q.mesh_quality_verified
    assert q.analytical_delta_temperature_c == pytest.approx(.8*p.analytical_delta_temperature_c)


def test_geometry_only(setup):
    *_,run,register = setup
    register(run().identity,False)
    q = run()
    assert q.disposition == 'REUSE_GEOMETRY_GENERATE_MESH' and q.geometry and not q.mesh


def test_recipe_change_requires_new_mesh(setup):
    _,_,_,recipe,_,run,register = setup
    p=run(); register(p.identity)
    q=run(r=replace(recipe,mesh_template=replace(recipe.mesh_template,algorithm_3d=4)))
    assert q.identity.geometry_id==p.identity.geometry_id
    assert q.identity.mesh_id!=p.identity.mesh_id
    assert q.disposition=='REUSE_GEOMETRY_GENERATE_MESH'


def test_existing_evidence_short_circuits(setup):
    _,case,_,_,_,run,_ = setup
    q=run(case,pin='0'*64)
    assert q.gateway.route=='EXACT_REGISTERED_EVIDENCE_VERIFIED_FOR_REVIEW'
    assert q.identity is None and q.analytical_delta_temperature_c is None


def test_invalid_short_circuits(setup):
    _,case,_,_,_,run,_=setup
    q=run(replace(case,fastener=replace(case.fastener,bolt_length_mm=1)))
    assert q.gateway.route=='FEM_PREFLIGHT_BLOCKED' and q.identity is None


def test_corrupt_mesh_stops(setup):
    root,*_,run,register=setup
    _,mp=register(run().identity)
    (root/mp).write_bytes(b'changed')
    with pytest.raises(GatewayIntegrityError,match='artifact SHA'):
        run()


def test_generation_mismatch_stops(setup):
    _,_,_,_,assets,run,register=setup
    p=run();register(p.identity)
    assets['geometries'][p.identity.geometry_id]['generation_id']='different'
    with pytest.raises(GatewayIntegrityError,match='generation'):
        run()


def test_mesh_atlas_pin_stops(setup):
    *_,run,_=setup
    with pytest.raises(GatewayIntegrityError,match='Mesh atlas SHA'):
        run(pin='0'*64)


def test_protected_short_circuits(setup):
    root,case,_,recipe,_,_,_=setup
    import hashlib
    atlas=json.loads((root/ATLAS).read_bytes())
    atlas['cases'][0]['dataset_partition']='fixture'
    pin=write(root,ATLAS,json.dumps(atlas).encode())
    p=preview_fem_preparation(repo_root=root,case=case,recipe=recipe,
        expected_atlas_sha256=pin,expected_policy_sha256=hashlib.sha256((root/POLICY).read_bytes()).hexdigest(),
        expected_mesh_atlas_sha256='0'*64)
    assert p.gateway.route=='EVIDENCE_UNAVAILABLE_FOR_RESEARCH' and p.identity is None


def test_unsafe_asset_path_stops(setup):
    _,_,_,_,assets,run,register=setup
    p=run();register(p.identity)
    rec=assets['geometries'][p.identity.geometry_id]
    rec['canonical_artifact_path']='simulations/../../outside.step'
    rec['artifact_paths']=[rec['canonical_artifact_path']]
    with pytest.raises(GatewayIntegrityError,match='Unsafe'):
        run()
