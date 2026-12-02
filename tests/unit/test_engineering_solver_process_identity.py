"""Regression for Adobe false positives and reserved pre-launch capacity."""
from types import SimpleNamespace
import pytest
from threadrom.factory.windows_process_adjudication import (
    WindowsProcessSnapshot, FemProcessStatus, is_calculix_process,
    matches_calculix_run, adjudicate_process_snapshots,
)
from threadrom.factory.diversified_parallel_admission import claim_parallel_factory_slot
from threadrom.factory.fem_factory_registry import FemFactoryRegistry,FemFactoryJobState,FemFactoryPriority

RUN='trm_fem_aaaaaaaaaaaa_cal_01'
CASE='TRM-TEST-A'
ADOBE=WindowsProcessSnapshot(24756,1,r'C:\Program Files\Adobe\Adobe Creative Cloud Experience\CCXProcess.exe','CCXProcess.exe', 'CCXProcess.exe')
SOLVER=WindowsProcessSnapshot(21112,1,r'D:\ThreadROM\tools\calculix\2.23.0\bin\ccx.exe',f'ccx.exe -i {RUN}', 'ccx.exe')
EXECUTOR=WindowsProcessSnapshot(99,1,r'C:\Python\python.exe',f'python run_phase3_production_doe_calibration_trial_case.py --case-id {CASE}', 'python.exe')

def state(*snapshots):
    return adjudicate_process_snapshots(snapshots=snapshots,run_id=RUN,case_id=CASE).status

@pytest.mark.parametrize('snapshot,expected',[(ADOBE,False),(SOLVER,True),
    (WindowsProcessSnapshot(1,0,None,None,'CCX.EXE'),True),
    (WindowsProcessSnapshot(1,0,None,None,'CCXProcess.exe'),False),
    (WindowsProcessSnapshot(1,0,r'C:\bin\ccx_helper.exe',None),False),
    (WindowsProcessSnapshot(1,0,r'C:\bin\CCX.EXE',None),True)])
def test_exact_solver_name(snapshot,expected):
    assert is_calculix_process(snapshot) is expected

def test_run_identity_and_stale_recovery():
    assert state(ADOBE)==FemProcessStatus.NO_MATCH
    assert state(SOLVER)==FemProcessStatus.LIVE_MATCH
    assert state(EXECUTOR)==FemProcessStatus.LIVE_MATCH
    assert not matches_calculix_run(EXECUTOR,RUN)
    assert state(WindowsProcessSnapshot(1,0,None,None,'ccx.exe'))==FemProcessStatus.UNKNOWN
    assert state(WindowsProcessSnapshot(1,0,None,'ccx.exe -i other','ccx.exe'))==FemProcessStatus.NO_MATCH
    assert state(WindowsProcessSnapshot(1,0,ADOBE.executable_path,f'CCXProcess.exe -i {RUN}'))==FemProcessStatus.NO_MATCH
    assert matches_calculix_run(WindowsProcessSnapshot(1,0,None,f'ccx.exe -i "{RUN}"','CCX.EXE'),RUN)

@pytest.fixture
def registry(tmp_path):
    reg=FemFactoryRegistry(tmp_path/'factory.sqlite3');reg.initialize()
    for suffix in ('a','b'):
        reg.register_job(case_id='TRM-TEST-'+suffix.upper(),case_hash=suffix*64,trial_index=1,
            run_id='trm_fem_'+suffix*12+'_cal_01',priority=FemFactoryPriority.BOUNDARY)
        reg.transition_job(case_hash=suffix*64,trial_index=1,new_state=FemFactoryJobState.PREPARED,preparation_record='prep.json')
    return reg

def claim(registry,tmp_path,snapshots,capacity=1):
    return claim_parallel_factory_slot(registry=registry,lock_path=tmp_path/'admission.lock',worker_id='worker',
        lease_seconds=120,maximum_authorized_ccx=capacity,process_query=lambda:snapshots)

def test_adobe_does_not_block_real_registry_claim(registry,tmp_path):
    result=claim(registry,tmp_path,(ADOBE,)); assert result.reason=='CLAIMED' and result.occupied_slots==1
    assert result.claim is not None

def test_real_solver_blocks_single_slot(registry,tmp_path):
    result=claim(registry,tmp_path,(ADOBE,SOLVER)); assert result.reason=='CAPACITY_FULL' and result.claim is None
    assert result.occupied_slots==1

def test_hidden_solver_path_still_blocks(registry,tmp_path):
    result=claim(registry,tmp_path,(WindowsProcessSnapshot(1,0,None,None,'ccx.exe'),)); assert result.reason=='CAPACITY_FULL'

def test_prelaunch_executor_still_reserves_slot(registry,tmp_path):
    first=claim(registry,tmp_path,());assert first.claim is not None
    # Whether a or b is claimed, match its case as a live executor.
    job=registry.get_job(case_hash=first.claim.case_hash,trial_index=1)
    worker=WindowsProcessSnapshot(99,1,EXECUTOR.executable_path,f'python run_phase3_production_doe_calibration_trial_case.py --case-id {job.case_id}')
    second=claim(registry,tmp_path,(ADOBE,worker)); assert second.reason=='CAPACITY_FULL' and second.occupied_slots==1

def test_visible_same_run_not_double_counted(registry,tmp_path):
    first=claim(registry,tmp_path,());assert first.claim is not None
    solver=WindowsProcessSnapshot(1,0,SOLVER.executable_path,f'ccx.exe -i {first.claim.run_id}')
    second=claim(registry,tmp_path,(ADOBE,solver),2)
    assert second.reason=='CLAIMED' and second.occupied_slots==2

def test_process_query_failure_never_claims(registry,tmp_path):
    def fail():raise RuntimeError('unavailable process table')
    with pytest.raises(RuntimeError,match='unavailable'):
        claim_parallel_factory_slot(registry=registry,lock_path=tmp_path/'lock',worker_id='worker',lease_seconds=120,maximum_authorized_ccx=1,process_query=fail)
    assert len(registry.list_jobs(state=FemFactoryJobState.PREPARED))==2


def test_cim_name_fallback(monkeypatch):
    import json
    import threadrom.factory.windows_process_adjudication as module
    monkeypatch.setattr(module,'os',SimpleNamespace(name='nt'))
    monkeypatch.setattr(module.shutil,'which',lambda _: 'powershell.exe')
    def run(args,**kwargs):
        assert 'ParentProcessId,Name,' in args[-1]
        return SimpleNamespace(returncode=0,stderr='',stdout=json.dumps([
            {'ProcessId':21112,'ParentProcessId':1,'Name':'ccx.exe','ExecutablePath':None,'CommandLine':None},
            {'ProcessId':24756,'ParentProcessId':1,'Name':'CCXProcess.exe','ExecutablePath':ADOBE.executable_path,'CommandLine':None}]))
    monkeypatch.setattr(module.subprocess,'run',run)
    snapshots=module.query_windows_processes()
    assert [is_calculix_process(s) for s in snapshots]==[True,False]

@pytest.mark.parametrize('stdout',['','[]','{"ProcessId":1,"ParentProcessId":0}'])
def test_incomplete_cim_observation_fails_closed(monkeypatch,stdout):
    import threadrom.factory.windows_process_adjudication as module
    monkeypatch.setattr(module,'os',SimpleNamespace(name='nt'))
    monkeypatch.setattr(module.shutil,'which',lambda _: 'powershell.exe')
    monkeypatch.setattr(module.subprocess,'run',lambda *a,**kw:SimpleNamespace(returncode=0,stderr='',stdout=stdout))
    assert module.adjudicate_live_fem_processes(run_id=RUN,case_id=CASE).status==FemProcessStatus.UNKNOWN
