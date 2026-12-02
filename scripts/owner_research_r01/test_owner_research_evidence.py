import json
from pathlib import Path
import pytest
import threadrom_owner_research_evidence_v1 as m
from threadrom.factory.diversified_fem_physics_certificate import build_governed_physics_certificate, _canonical
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import canonical_case_payload, case_sha256

@pytest.fixture
def evidence(tmp_path):
    root=tmp_path/'repo';root.mkdir();private=tmp_path/'private';private.mkdir()
    def write(rel,data):
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data if isinstance(data,bytes) else m.canonical(data));return m._sha(p)
    contract=m.build_governed_wave_execution_contract(campaign_id='TRM-OWNER-FIXTURE',wave_token='W01',expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    case=phase2_certification_case();ch=case_sha256(case);cr='trm_fem_'+'a'*12;run=cr+'_cal_02';id={'case_id':'OWNER-R-'+ch[:16],'case_hash':ch,'case_run_id':cr}
    prep_rel=contract.solver_root/cr/(cr+'_cal_01')/'owner_research_trial1_binding.json'
    prep_sha=write(prep_rel,{'schema':'threadrom.engineering.owner_research_trial1_binding.v1','record_status':'FINAL',**id,'case':canonical_case_payload(case),'candidate_receipt_sha256':'1'*64,'research_protocol_sha256':'2'*64})
    idx_sha=write(contract.preparation_index_path,{'schema':'threadrom.engineering.owner_research_preparation_index.v1','campaign_id':contract.campaign_id,'wave_id':contract.wave_id,'prepared_trials':[{**id,'preparation_relative_path':prep_rel.as_posix(),'preparation_sha256':prep_sha}]})
    pins={p:write(p,b'fixture source') for p in m.SOURCE_PATHS}
    auth_sha=write(contract.owner_authorization_path,{'schema':'threadrom.engineering.owner_research_execution_authorization.v1',**id,'campaign_id':contract.campaign_id,'wave_id':contract.wave_id,'bound_artifacts':{'trial1_preparation_sha256':idx_sha,'trial1_binding_sha256':prep_sha,'candidate_receipt_sha256':'1'*64,'research_protocol_sha256':'2'*64,'source_pins':pins},'scope':{**dict.fromkeys(('research_only','owner_authorizes_research_execution','owner_accepts_incomplete_historical_search','owner_confirms_exclusive_window'),True),**dict.fromkeys(('independent_clearance_issued','historical_physical_equivalence_search_complete','historical_source_inspection_authorized','holdout_access_authorized','dataset_admission_authorized','training_authorized','production_promotion_authorized'),False),'maximum_cases':1,'maximum_trial_index':6,'maximum_concurrent_solver_slots':1}})
    directory=root/contract.solver_root/cr/run
    for p in m._artifact_paths(directory,run).values(): write(p.relative_to(root),b'fixture solver artifact')
    a={**id,'run_id':run,'trial_index':2,'record_status':'FINAL','calibration_disposition':'accept','next_trial_run_id':None,'equilibrium_status':'pass','maximum_translational_resultant_n':0.00001,'translational_force_tolerance_n':.001,'rotational_moment_equilibrium_status':'not_assessed','failed_governed_checks':[],**dict.fromkeys(('calibration_accepted','full_physics_accepted','full_physics_passed','all_hard_gates_passed'),True),'physics_checks':[{'kind':'hard_gate','name':f'gate{i}','passed':True} for i in range(13)],'hard_gate_count':13,'hard_gates_passed':13,'accepted_increment_count':20,'calibration_target_force_n':case.loading.target_preload_n,'calibration_mean_force_n':case.loading.target_preload_n-10,'thread_normal_force_n':12000.,'physics_result_evidence':{'accepted_increments':list(range(20)),'extraction_policy_id':'complete_joint_semantic_results_v1','return_code':0,'final_time':1.0,'deformation_state':{'head_bearing_mean_uz_mm':.005,'nut_bearing_mean_uz_mm':.001,'member_shortening_mm':.004,'bolt_mechanical_extension_mm':.03}}}
    cert=build_governed_physics_certificate(repo_root=root,run_dir=directory,**id,run_id=run,trial_index=2,assessment=a,source_paths=m.SOURCE_PATHS)
    cert_rel=(directory/m.CERTIFICATE_FILENAME).relative_to(root)
    cert_sha=write(cert_rel,_canonical(cert))
    completion_rel=contract.campaign_root/'owner_research_completion.json'
    completion={'schema':'threadrom.engineering.owner_research_completion.v1','status':'OWNER_RESEARCH_FULL_PHYSICS_ACCEPTED_NOT_NUMERICALLY_QUALIFIED','campaign_id':contract.campaign_id,'wave_id':contract.wave_id,'case_hash':ch,'case_run_id':cr,'accepted_run_id':run,'accepted_trial_index':2,'trial_count':2,'authorization_sha256':auth_sha,'preparation_index_sha256':idx_sha,'certificate_relative_path':cert_rel.as_posix(),'certificate_sha256':cert_sha,**dict.fromkeys(m.DENIED,False)}
    kw={'root':root,'campaign':contract.campaign_id,'wave':'W01','completion_sha':write(completion_rel,completion),'registry_directory':private,'owner_authorizes_private_write':True}
    return kw,completion_rel,completion,cert_rel,cert,directory

def test_register_and_replay(evidence):
    kw,*_=evidence
    first=m.register(**kw);second=m.register(**kw)
    assert first['evidence_sha256']==second['evidence_sha256'] and not first['already_registered'] and second['already_registered']
    obj=json.loads((kw['registry_directory']/first['evidence_filename']).read_bytes())
    assert obj['responses']['member_shortening_mm']==.004 and not obj['training_authorized'] and obj['hard_gates_passed']==13
    assert not (kw['registry_directory']/'observations_v1.sqlite3').exists()

def test_no_consent(evidence):
    kw,*_=evidence;kw['owner_authorizes_private_write']=False
    with pytest.raises(RuntimeError):m.register(**kw)
    assert not list(kw['registry_directory'].iterdir())

@pytest.mark.parametrize('which',['completion','cert','frd','source','authorization','preparation'])
def test_drift(evidence,which):
    kw,rel,r,cert_rel,cert,dir=evidence;root=kw['root']
    contract=m.build_governed_wave_execution_contract(campaign_id=kw['campaign'],wave_token='W01',expected_owner_authorization_sha256='0'*64,expected_preparation_index_sha256='0'*64,authorized_case_count=1,maximum_concurrent_solver_slots=1,maximum_trial_index=6)
    p={'completion':root/rel,'cert':root/cert_rel,'frd':dir/(r['accepted_run_id']+'.frd'),'source':root/m.SOURCE_PATHS[0],'authorization':root/contract.owner_authorization_path,'preparation':root/contract.preparation_index_path}[which]
    p.write_bytes(p.read_bytes()+b'x')
    with pytest.raises(RuntimeError):m.register(**kw)
    assert not list(kw['registry_directory'].iterdir())

@pytest.mark.parametrize('field',m.DENIED)
def test_denied_scope(evidence,field):
    kw,rel,r,*_=evidence;r[field]=True;raw=m.canonical(r);(kw['root']/rel).write_bytes(raw);kw['completion_sha']=m.digest(raw)
    with pytest.raises(RuntimeError):m.register(**kw)

def test_conflicting_registration(evidence):
    kw,*_=evidence;first=m.register(**kw);p=kw['registry_directory']/first['evidence_filename'];p.write_bytes(b'conflict')
    with pytest.raises(RuntimeError):m.register(**kw)
    assert p.read_bytes()==b'conflict'

def test_interrupted_publication(evidence):
    kw,*_=evidence;first=m.register(**kw);p=kw['registry_directory']/first['evidence_filename'];p.with_name(p.name+'.pending').write_bytes(b'pending')
    with pytest.raises(RuntimeError):m.register(**kw)
