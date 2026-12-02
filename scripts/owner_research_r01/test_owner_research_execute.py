from pathlib import Path
import sys
import pytest
from tests.unit.test_engineering_single_case_runner import candidate,prepare,setup,authority
from threadrom import engineering_single_case_runner as sr
from threadrom.factory.fem_factory_registry import FemFactoryJobState
sys.path.insert(0,str(Path(__file__).resolve().parent))
import threadrom_e1_owner_research_execute_v1 as x

@pytest.fixture
def args(candidate):
    root=candidate['repo_root']; case=candidate['case'];out=candidate['candidate_directory']
    r,files,resolved,bundle,trial,mesh=sr._read_candidate(root,out,case,candidate['expected_receipt_sha256'],candidate['nut_mesh_policy_path'],candidate['expected_result_policy_sha256'])
    return dict(root=root,case=case,receipt=r,files=files,resolved=resolved,bundle=bundle,trial=trial,mesh_data=mesh,candidate_pin=candidate['expected_receipt_sha256'],protocol_pin='a'*64,source_pins={},executable_pin='b'*64,path_counts={'matching_candidate_identity_count':0,'scan_has_exclusions':False},owner_authorizes_execution=True,owner_accepts_incomplete_historical_search=True,owner_confirms_exclusive_window=True)

def prep(args):
    runner,context,registry,contract,auth,index,binding=x.prepare_execution(**args)
    return dict(root=args['root'],runner=runner,context=context,registry=registry,contract=contract,auth_path=auth,index_path=index,prep_path=binding,verify=lambda:None,process_count=lambda:0)

@pytest.mark.parametrize('flag',['owner_authorizes_execution','owner_accepts_incomplete_historical_search','owner_confirms_exclusive_window'])
def test_owner_flags(args,flag):
    with pytest.raises(RuntimeError,match='Explicit owner'):x.prepare_execution(**dict(args,**{flag:False}))

@pytest.mark.parametrize('counts',[{'matching_candidate_identity_count':1,'scan_has_exclusions':False},{'matching_candidate_identity_count':0,'scan_has_exclusions':True}])
def test_inventory(args,counts):
    with pytest.raises(RuntimeError,match='inventory'):x.prepare_execution(**dict(args,path_counts=counts))

def test_real_engine_preflight(args):
    v=prep(args); assert v['registry'].list_jobs()[0].state is FemFactoryJobState.PREPARED
    assert v['contract'].maximum_trial_index==6 and v['contract'].maximum_concurrent_solver_slots==1
    assert not list((args['root']/v['contract'].campaign_root).rglob('fem_run_manifest.json'))
    with pytest.raises(RuntimeError,match='Existing research campaign'):prep(args)

def test_running_block(args):
    v=prep(args);v['process_count']=lambda:1
    with pytest.raises(RuntimeError,match='Another CalculiX'):x.execute_prepared(**v)
    assert not (args['root']/v['contract'].campaign_root/'owner_research_execution_started.json').exists()

def test_auth_drift(args):
    v=prep(args);v['auth_path'].write_bytes(b'changed')
    with pytest.raises(RuntimeError,match='binding drift'):x.execute_prepared(**v)

def test_failed_execute_no_retry(args):
    v=prep(args);calls=[]
    class Failure:
        def call(self,name,contexts):calls.append(name);raise RuntimeError('simulated solver failure')
    v['runner']=Failure()
    with pytest.raises(RuntimeError,match='simulated solver failure'):x.execute_prepared(**v)
    assert calls==['execute']
    assert (args['root']/v['contract'].campaign_root/'owner_research_execution_started.json').exists()
    with pytest.raises(RuntimeError,match='Existing publication'):x.execute_prepared(**v)
    assert calls==['execute']

def test_success_receipt(args,monkeypatch):
    from threadrom.factory import diversified_fem_physics_certificate as certmod
    v=prep(args);ctx=v['context'];root=args['root'];registry=v['registry'];run=ctx['trial1'].run_id
    directory=root/v['contract'].solver_root/ctx['case_run_id']/run
    cert=directory/certmod.CERTIFICATE_FILENAME
    class Success:
        def call(self,name,contexts):
            assert name=='execute' and contexts==[ctx]
            # Simulate the worker and acceptance; actual numerical execution is not exercised here.
            registry.transition_job(case_hash=ctx['case_hash'],trial_index=1,new_state=FemFactoryJobState.RUNNING)
            manifest=directory/'fem_run_manifest.json';manifest.write_bytes(b'fixture manifest')
            registry.transition_job(case_hash=ctx['case_hash'],trial_index=1,new_state=FemFactoryJobState.SOLVED,manifest_path=manifest.relative_to(root).as_posix())
            cert.write_bytes(b'fixture cert')
            registry.transition_job(case_hash=ctx['case_hash'],trial_index=1,new_state=FemFactoryJobState.ACCEPTED,acceptance_record=cert.relative_to(root).as_posix())
            return 0
    v['runner']=Success();monkeypatch.setattr(certmod,'recover_governed_physics_certificate',lambda **kw:{'fixture':True})
    r=x.execute_prepared(**v);assert r['status']=='OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED' and not r['training_authorized'] and r['trial_count']==1


def test_formal_authorizer_not_granted(args):
    from threadrom.factory.governed_wave_owner_authorization import load_and_verify_wave_owner_authorization,GovernedWaveAuthorizationError
    v=prep(args)
    with pytest.raises(GovernedWaveAuthorizationError):
        load_and_verify_wave_owner_authorization(repository_root=args['root'],contract=v['contract'])
