"""Original engine, original SQLite registry and real resolver; fixture policy/mesh I/O."""
from pathlib import Path
from types import SimpleNamespace
import json
import shutil
import pytest
from threadrom import engineering_single_case_runner as sr
from threadrom import engineering_single_case as sc
from threadrom.engineering_gateway import _sha, GatewayIntegrityError
from threadrom.engineering_observations import canonical,digest
from threadrom.factory import governed_wave_runner as engine
from threadrom.factory.fem_factory_registry import FemFactoryRegistry,FemFactoryJobState
from threadrom.solver import complete_joint_calculix_transfer as transfer,complete_joint_contact as contact,complete_joint_boundary_regions as boundary,complete_joint_preload as preload
from threadrom.factory import fem_result_extraction as results
from tests.unit.test_engineering_gateway import authority
from tests.unit.test_engineering_preparation import setup
from tests.unit.test_engineering_single_case import prepare

@pytest.fixture
def candidate(prepare,monkeypatch):
    args,calls,*_=prepare
    r=sc.prepare_single_case(**args);root=args['repo_root'];out=args['output_directory']
    enginefile=root/sr.ENGINE;enginefile.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(Path(engine.__file__),enginefile)
    policy=root/sr.RESULT_POLICY;policy.write_bytes(b'fixture result policy')
    monkeypatch.setattr(transfer,'load_complete_joint_calculix_transfer_definition',lambda p:SimpleNamespace(executable_relative_path=Path('tools/ccx.exe')))
    monkeypatch.setattr(contact,'load_complete_joint_contact_definition',lambda p:object())
    monkeypatch.setattr(boundary,'load_complete_joint_boundary_region_definition',lambda p:object())
    monkeypatch.setattr(preload,'load_complete_joint_preload_definition',lambda p:SimpleNamespace(thermal=SimpleNamespace(reference_temperature_c=20.)))
    monkeypatch.setattr(results,'load_fem_result_extraction_policy',lambda p:object())
    return dict(repo_root=root,candidate_directory=out,case=args['case'],expected_receipt_sha256=r['receipt_sha256'],
        nut_mesh_policy_path=args['nut_mesh_policy_path'],expected_result_policy_sha256=_sha(policy),qa_directory=out.parent/'qa',owner_authorizes_isolated_qa_write=True)


def test_original_engine_and_registry(candidate):
    r=sr.verify_single_case_engine_preflight(**candidate);qa=candidate['qa_directory'];assert r['status']==sr.STATUS
    assert r['qa_registry_state']=='prepared' and r['original_engine_preflight_passed'] and not r['solver_launch_authorized']
    assert not list(qa.rglob('fem_run_manifest.json')) and not list(qa.rglob('*.exe'))
    db=next(qa.rglob('*.sqlite3'));rows=FemFactoryRegistry(db).list_jobs()
    assert len(rows)==1 and rows[0].state is FemFactoryJobState.PREPARED and rows[0].lease_owner is None
    assert json.loads((qa/'qa_preflight_receipt.json').read_bytes())==r
    assert _sha(candidate['candidate_directory']/'preparation_receipt.json')==candidate['expected_receipt_sha256']
    with pytest.raises(GatewayIntegrityError,match='Fresh isolated'):sr.verify_single_case_engine_preflight(**candidate)

@pytest.mark.parametrize('which',['receipt','deck','mesh','source','result','engine'])
def test_drift_rejected_before_qa(candidate,which):
    out=candidate['candidate_directory'];root=candidate['repo_root']
    p={'receipt':out/'preparation_receipt.json','deck':next(out.glob('*.inp')),'mesh':out/'joint.msh',
       'source':root/'config/complete_joint_contact.toml','result':root/sr.RESULT_POLICY,'engine':root/sr.ENGINE}[which]
    p.write_bytes(p.read_bytes()+b'changed')
    with pytest.raises(GatewayIntegrityError,match='drift'):sr.verify_single_case_engine_preflight(**candidate)
    assert not candidate['qa_directory'].exists()


def test_no_write_authority(candidate):
    with pytest.raises(GatewayIntegrityError,match='write authority'):sr.verify_single_case_engine_preflight(**dict(candidate,owner_authorizes_isolated_qa_write=False))
    assert not candidate['qa_directory'].exists()


def test_fake_authority_even_if_rehashed(candidate):
    p=candidate['candidate_directory']/'preparation_receipt.json';r=json.loads(p.read_bytes());r['solver_launch_authorized']=True
    raw=canonical(r);p.write_bytes(raw);candidate['expected_receipt_sha256']=digest(raw)
    with pytest.raises(GatewayIntegrityError,match='authority changed'):sr.verify_single_case_engine_preflight(**candidate)
    assert not candidate['qa_directory'].exists()


def test_qa_never_executes(candidate,monkeypatch):
    from threadrom.factory import governed_wave_runner as gw
    original=sr.build_governed_wave_runner;calls=[]
    class Wrapper:
        def __init__(self,runner):self.runner=runner
        def call(self,name,*args):
            calls.append(name);assert name in ('recover_calibration_state','preflight','build_execution_spec')
            return self.runner.call(name,*args)
    monkeypatch.setattr(sr,'build_governed_wave_runner',lambda **kw:Wrapper(original(**kw)))
    sr.verify_single_case_engine_preflight(**candidate)
    assert calls==['recover_calibration_state','preflight','build_execution_spec']
