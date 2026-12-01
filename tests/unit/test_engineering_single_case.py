"""Real canonical routing and numerical quality gate; synthetic artifact I/O."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
import pytest
from threadrom import engineering_single_case as sc
from threadrom.engineering_gateway import _sha, GatewayIntegrityError
from threadrom.engineering_preparation import MESH_ATLAS
from threadrom.case.serialization import case_sha256
from threadrom.factory.preload_calibration_seed import derive_analytical_thermal_preload_seed_v2
from threadrom.meshing import tetrahedral_quality as tq
from tests.unit.test_engineering_gateway import authority,write
from tests.unit.test_engineering_preparation import setup


@pytest.fixture
def prepare(setup,tmp_path_factory,monkeypatch):
    root,base,candidate,recipe,assets,run,register=setup
    recipe=replace(recipe,mesh_template=replace(recipe.mesh_template,bolt_mesh_level_policy='b.toml'));original=run(r=recipe);register(original.identity);run(r=recipe)
    private=tmp_path_factory.mktemp('single')
    nut='config/n.toml';bolt='config/b.toml'
    values={
        'config/complete_joint_mesh.toml':recipe.mesh_template,
        'config/complete_joint_surface_classification.toml':recipe.joint_classification_template,
        'config/surface_classification.toml':recipe.bolt_classification_template,
        'config/nut_surface_classification.toml':recipe.nut_classification_template,
        'config/assembly_geometry_validation.toml':object(),
        'config/complete_joint_mesh_quality.toml':tq.MeshQualityDefinition('m','g',1e-8,.1,10.,False,(0.,50.,100.),(.2,.5)),
        'config/complete_joint_calculix_transfer.toml':object(),
        'config/complete_joint_contact.toml':object(),
        'config/complete_joint_boundary_regions.toml':object(),
        'config/complete_joint_preload.toml':SimpleNamespace(thermal=SimpleNamespace(reference_temperature_c=20.)),
    }
    pins={rel:write(root,rel,rel.encode()) for rel in (*values,nut,bolt)}
    monkeypatch.setattr(sc,'LOADERS',{rel:(lambda p,v=v:v) for rel,v in values.items()})
    monkeypatch.setattr(sc,'load_mesh_level_policy',lambda p:recipe.bolt_mesh_level_policy if p.name=='b.toml' else recipe.nut_mesh_level_policy)
    points=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]])
    tetra=np.array([[0,1,2,3]],dtype=np.int64)
    monkeypatch.setattr(tq,'_load_tetrahedral_mesh',lambda path:(points,tetra))
    calls=[]
    def bundle(resolved,**kwargs):
        calls.append('bundle')
        return SimpleNamespace(preparation=sc.derive_fem_case_preparation(resolved),calibration_seed=derive_analytical_thermal_preload_seed_v2(resolved,material_catalog=sc.CATALOG),transfer=object())
    def parse(path,transfer):
        calls.append('parse');return object()
    def deck(*,trial,input_path,**kwargs):
        calls.append('deck');input_path.write_bytes(b'fixture candidate deck')
        return SimpleNamespace(trial_index=1,trial_run_id=trial.run_id,delta_temperature_c=trial.delta_temperature_c,checkpoint_count=20,size_bytes=input_path.stat().st_size,sha256=_sha(input_path))
    monkeypatch.setattr(sc,'build_generic_fem_definition_bundle',bundle)
    monkeypatch.setattr(sc,'read_grouped_complete_joint_mesh',parse)
    monkeypatch.setattr(sc,'write_fem_preload_calibration_trial_deck',deck)
    def geometry(resolved,*,artifact_root,validation_policy):
        calls.append('geometry');p=artifact_root/'built.step';p.write_bytes(b'generated CAD')
        return SimpleNamespace(case_hash=resolved.case_hash,run_id=sc.derive_fem_case_preparation(resolved).identity.run_id,geometry=sc.build_geometry_definitions(resolved),step_path=p)
    def mesh(resolved,geometry,*,artifact_root,**kwargs):
        calls.append('mesh');p=artifact_root/'built.msh';p.write_bytes(b'generated mesh')
        return SimpleNamespace(case_hash=resolved.case_hash,run_id=sc.derive_fem_case_preparation(resolved).identity.run_id,msh_path=p,definitions=SimpleNamespace(mesh_id=original.identity.mesh_id,joint_geometry_id=original.identity.geometry_id,classification_sha256=original.identity.classification_sha256))
    monkeypatch.setattr(sc,'build_fem_case_geometry',geometry)
    monkeypatch.setattr(sc,'generate_fem_case_grouped_mesh',mesh)
    args=dict(repo_root=root,case=candidate,expected_case_hash=case_sha256(candidate),expected_atlas_sha256=_sha(root/sc.ATLAS),
        expected_policy_sha256=_sha(root/sc.POLICY),expected_successor_sha256=_sha(root/sc.ATLAS),expected_mesh_atlas_sha256=_sha(root/MESH_ATLAS),recipe_source_pins=pins,nut_mesh_policy_path=nut,
        output_directory=private/'new',owner_authorizes_preparation_write=True)
    return args,calls,base,assets,run,register


def test_reuse_to_candidate(prepare):
    args,calls,*_=prepare;r=sc.prepare_single_case(**args);out=args['output_directory']
    assert r['status']==sc.STATUS and r['reuse_disposition']=='REUSE_GEOMETRY_AND_MESH' and r['mesh_quality_verified']
    assert r['tetrahedron_count']==1 and r['checkpoint_count']==20 and r['delta_temperature_c']<0
    assert calls==['bundle','parse','deck'] and not r['solver_launch_authorized']
    p=out/'preparation_receipt.json';receipt=json.loads(p.read_bytes());assert _sha(p)==r['receipt_sha256']
    for rel,sha in receipt['assets'].items(): assert _sha(out/rel)==sha
    assert not receipt['mesh_convergence_certified'] and not receipt['physics_acceptance_certified']
    with pytest.raises(GatewayIntegrityError,match='Fresh isolated'):sc.prepare_single_case(**args)


@pytest.mark.parametrize('which',[0,1])
def test_missing_generation(prepare,which):
    args,calls,_,assets,run,register=prepare
    # Remove the existing mesh; optionally remove geometry as well.
    assets['meshes'].clear()
    if which: assets['geometries'].clear()
    run();args['expected_mesh_atlas_sha256']=_sha(args['repo_root']/MESH_ATLAS)
    with pytest.raises(GatewayIntegrityError,match='generation not authorized'):sc.prepare_single_case(**args)
    assert not args['output_directory'].exists()
    r=sc.prepare_single_case(**dict(args,owner_authorizes_missing_asset_generation=True))
    assert calls==(['geometry'] if which else [])+['mesh','bundle','parse','deck']
    assert r['reuse_disposition']==('GENERATE_GEOMETRY_AND_MESH' if which else 'REUSE_GEOMETRY_GENERATE_MESH')


def test_bad_quality_no_success(prepare,monkeypatch):
    args,calls,*_=prepare
    monkeypatch.setattr(tq,'_load_tetrahedral_mesh',lambda p:(np.zeros((4,3)),np.array([[0,1,2,3]],dtype=np.int64)))
    with pytest.raises(RuntimeError,match='degenerate'):sc.prepare_single_case(**args)
    assert not calls and not (args['output_directory']/'preparation_receipt.json').exists()


def test_pin_drift_before_write(prepare):
    args,calls,*_=prepare;p=args['repo_root']/'config/complete_joint_contact.toml';p.write_bytes(b'changed')
    with pytest.raises(GatewayIntegrityError,match='source SHA drift'):sc.prepare_single_case(**args)
    assert not calls and not args['output_directory'].exists()


def test_no_write_authority(prepare):
    args,calls,*_=prepare
    with pytest.raises(GatewayIntegrityError,match='write authorization'):sc.prepare_single_case(**dict(args,owner_authorizes_preparation_write=False))
    assert not calls and not args['output_directory'].exists()


def test_wrong_case_hash(prepare):
    args,calls,*_=prepare
    with pytest.raises(GatewayIntegrityError,match='Canonical request'):sc.prepare_single_case(**dict(args,expected_case_hash='a'*64))
    assert not calls and not args['output_directory'].exists()


def test_exact_case_blocked(prepare):
    args,calls,base,*_=prepare
    with pytest.raises(GatewayIntegrityError,match='does not permit'):sc.prepare_single_case(**dict(args,case=base,expected_case_hash=case_sha256(base)))
    assert not calls and not args['output_directory'].exists()


def test_inside_repository_blocked(prepare):
    args,calls,*_=prepare
    with pytest.raises(GatewayIntegrityError,match='outside repository'):sc.prepare_single_case(**dict(args,output_directory=args['repo_root']/'fresh'))
    assert not calls


def test_post_deck_drift_no_receipt(prepare,monkeypatch):
    args,calls,*_=prepare;original=sc.write_fem_preload_calibration_trial_deck
    def modified(**kw):
        r=original(**kw);(args['repo_root']/'config/complete_joint_contact.toml').write_bytes(b'drift');return r
    monkeypatch.setattr(sc,'write_fem_preload_calibration_trial_deck',modified)
    with pytest.raises(GatewayIntegrityError,match='source SHA drift'):sc.prepare_single_case(**args)
    assert not (args['output_directory']/'preparation_receipt.json').exists()


def test_deck_failure_no_receipt(prepare,monkeypatch):
    args,calls,*_=prepare
    def fail(**kw):raise RuntimeError('deck failure')
    monkeypatch.setattr(sc,'write_fem_preload_calibration_trial_deck',fail)
    with pytest.raises(RuntimeError,match='deck failure'):sc.prepare_single_case(**args)
    assert not (args['output_directory']/'preparation_receipt.json').exists()
