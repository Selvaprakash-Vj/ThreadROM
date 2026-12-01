import json
from copy import deepcopy
import pytest
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError


def write(root, rel, raw):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw if isinstance(raw, bytes) else eo.canonical(raw))
    return eo._sha(p)


@pytest.fixture
def authority(tmp_path):
    root = tmp_path
    fields = eo.CANONICAL_DA04_FIELDS
    values = {k: 'material' if k.endswith('_id') else 'M10x1.5' if k == 'thread_designation' else 1.0 for k in fields}
    values['target_preload_n'] = 15000.0
    values['external_axial_load_n'] = 0.0
    identity = {'case_id': 'synthetic', 'case_hash': 'a'*64, 'case_run_id': 'trm_fem_aaaaaaaaaaaa'}
    run = identity['case_run_id'] + '_cal_01'
    relative = 'simulations/staging/fixture/accepted.json'
    ass = {**identity, 'run_id': run, 'trial_index': 1, 'record_status': 'FINAL',
           **{k: True for k in ('calibration_accepted', 'full_physics_accepted', 'full_physics_passed', 'all_hard_gates_passed')},
           'physics_checks': [{'kind':'hard_gate','name':f'gate-{i}','passed':True} for i in range(13)],
           'hard_gate_count':13,'hard_gates_passed':13,'accepted_increment_count':20,
           'physics_result_evidence': {'accepted_increments': list(range(20)), 'extraction_policy_id': 'complete_joint_semantic_results_v1', 'return_code':0,
               'deformation_state': {'member_shortening_mm':.004, 'head_bearing_mean_uz_mm':.005, 'nut_bearing_mean_uz_mm':.001}}}
    manifest_sha=write(root,'simulations/staging/fixture/fem_run_manifest.json',{'run_id':run,'case_hash':identity['case_hash'],'disposition':'succeeded','return_code':0,'job_finished':True})
    cert = {**identity,'holdout_access_authorized':False,'artifact_sha256':{'manifest':manifest_sha},'schema':eo.CERTIFICATE_SCHEMA,'record_status':'FINAL','disposition':eo.CERTIFICATE_DISPOSITION,'run_id':run,'trial_index':1,'assessment':ass}
    entry = {'path':relative,'sha256':write(root,relative,cert),'kind':eo.KIND,'accepted_run_id':run,'disposition':eo.CERTIFICATE_DISPOSITION}
    row = {**identity,'engineering_inputs':values,'dataset_partition':None,'primary_evidence_path':relative,'evidence':[entry]}
    policy_sha = write(root,eo.POLICY,b''.join(f'[[holdouts.points]]\ncase_id = "sealed-fixture-{i}"\n'.encode() for i in range(6)))
    extractor = 'src/extractor.py'
    extractor_sha = write(root,extractor,b'# fixture')
    pins = {eo.TARGET:write(root,eo.TARGET,{'target':{'source_field':eo.FIELD},'extraction':{'implementation':{'path':extractor,'sha256':extractor_sha}}}),
            eo.ADMISSION:write(root,eo.ADMISSION,{'canonical_sample_schema':{'engineering_inputs':{'minimum_semantic_fields':list(fields)}}}),
            eo.DOMAIN:write(root,eo.DOMAIN,{'schema':'threadrom.rom_supported_domain.v1','record_status':'FINAL','domain_id':'fixture','required_engineering_fields':list(fields),
              'constraints':{'categorical':{k:[v] for k,v in values.items() if isinstance(v,str)},'numeric_ranges':{**{k:{'minimum':0,'maximum':10} for k,v in values.items() if not isinstance(v,str)},'target_preload_n':{'minimum':10000,'maximum':20000}},'equalities':[]},'governance':{'domain_expansion_by_admission_forbidden':True}}),
            eo.DESIGN_POLICY:write(root,eo.DESIGN_POLICY,b'# fixture design policy')}
    atlas = {'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence','governing_c01_policy_sha256':policy_sha,'distinct_case_count':1,'cases':[row]}
    def collect(scope=None):
        atlas['distinct_case_count'] = len(atlas['cases'])
        atlas_sha=write(root,eo.ATLAS,atlas)
        return eo._collect(root,atlas_sha=atlas_sha,policy_sha=policy_sha,pins=pins,case_scope=scope)
    def update_cert():
        entry['sha256']=write(root,relative,cert)
    return root,row,entry,cert,atlas,collect,update_cert


def test_quarantine_and_deterministic( authority):
    _,row,_,_,_,collect,_ = authority
    first=collect(); second=collect()
    assert first==second and first.observation_count==1 and not first.training_authorized and not first.dataset_admission_authorized
    item=json.loads(first.payload)['rows'][0]
    assert item['target']['value']==.004 and item['gates']['DA08_NUMERICAL_CERTIFICATION']=='DEFERRED'
    assert item['case_hash']==row['case_hash']
    assert all(value=='PASS' for key,value in item['gates'].items() if key!='DA08_NUMERICAL_CERTIFICATION')


def test_scope( authority):
    _,row,_,_,_,collect,_=authority
    assert collect(((row['case_id'],row['case_hash']),)).observation_count==1
    assert collect(()).observation_count==0
    with pytest.raises(GatewayIntegrityError):collect((('unknown','f'*64),))
    with pytest.raises(GatewayIntegrityError):collect(((row['case_id'],row['case_hash']),)*2)


def test_growing_atlas(authority):
    root,row,entry,cert,atlas,collect,_=authority
    baseline=json.loads(collect().payload)['rows'][0]['observation_id']
    other=deepcopy(row); other.update(case_id='new-case',case_hash='b'*64,case_run_id='trm_fem_bbbbbbbbbbbb')
    othercert=deepcopy(cert)
    for value in (othercert,othercert['assessment']):
        value.update({k:other[k] for k in ('case_id','case_hash','case_run_id')},run_id=other['case_run_id']+'_cal_01')
    othercert['artifact_sha256']={'manifest':write(root,'simulations/staging/new/fem_run_manifest.json',{'run_id':othercert['run_id'],'case_hash':other['case_hash'],'disposition':'succeeded','return_code':0,'job_finished':True})}
    path='simulations/staging/new/accepted.json'
    other['primary_evidence_path']=path
    other['evidence']=[{**entry,'path':path,'sha256':write(root,path,othercert),'accepted_run_id':othercert['run_id']}]
    atlas['cases'].append(other)
    result=collect()
    assert result.observation_count==2 and baseline in [r['observation_id'] for r in json.loads(result.payload)['rows']]


def test_no_protected_read(authority):
    root,row,entry,_,_,collect,_=authority
    row['case_id']='sealed-fixture-0'
    (root/entry['path']).unlink()
    assert dict(collect().counts)=={'UNAVAILABLE_FOR_RESEARCH':1}


def test_partition_unavailable(authority):
    root,row,entry,_,_,collect,_=authority
    row['dataset_partition']='fixture'
    (root/entry['path']).unlink()
    assert collect().observation_count==0


def test_out_of_domain_before_read(authority):
    root,row,entry,_,_,collect,_=authority
    row['engineering_inputs']['target_preload_n']=50000
    (root/entry['path']).unlink()
    assert dict(collect().counts)=={'DA10_REJECTED':1}


def test_other_certificate_family(authority):
    root,_,entry,_,_,collect,_=authority
    entry['kind']='CALIBRATION_ONLY'
    (root/entry['path']).unlink()
    assert dict(collect().counts)=={'CERTIFICATE_ADAPTER_REQUIRED':1}


@pytest.mark.parametrize('change',[lambda c:c.update(case_hash='b'*64),lambda c:c['assessment']['physics_checks'][0].update(passed=False),lambda c:c['assessment']['physics_result_evidence']['deformation_state'].update(member_shortening_mm=.003),lambda c:c.update(run_id='wrong'),lambda c:c['assessment'].update(accepted_increment_count=19)])
def test_bad_certificates(authority,change):
    _,_,_,cert,_,collect,update=authority
    change(cert);update()
    with pytest.raises(GatewayIntegrityError):collect()


def test_corruption(authority):
    root,_,entry,_,_,collect,_=authority
    (root/entry['path']).write_bytes(b'{}')
    with pytest.raises(GatewayIntegrityError):collect()


def test_duplicates(authority):
    _,row,_,_,atlas,collect,_=authority
    atlas['cases'].append(deepcopy(row))
    with pytest.raises(GatewayIntegrityError):collect()


def test_resolved_campaign_coordinates_not_physical(authority,monkeypatch):
    from types import SimpleNamespace
    root,row,_,_,_,collect,_=authority
    values=row['engineering_inputs'].copy()
    row['engineering_inputs']={'configuration_status':'NEW_CAMPAIGN_INPUT_ADAPTER_REQUIRED'}
    path='docs/fixture-input.json'; sha=write(root,path,b'{}')
    monkeypatch.setattr(eo,'resolve_rom_engineering_inputs',lambda **kw:SimpleNamespace(case_id=row['case_id'],case_hash=row['case_hash'],policy_sha256=eo._sha(root/eo.DESIGN_POLICY),source_sha256=sha,source_relative_path=path,source_kind='fixture',normalized_coordinates=(.2,.3,.4),engineering_inputs={**values,'normalized_coordinates':[.2,.3,.4]}))
    item=json.loads(collect().payload)['rows'][0]
    assert 'normalized_coordinates' not in item['engineering_inputs']
    assert item['input_source']['campaign_coordinates']==[.2,.3,.4]


def test_manifest_drift(authority):
    root,_,_,_,_,collect,_=authority
    (root/'simulations/staging/fixture/fem_run_manifest.json').write_bytes(b'{}')
    with pytest.raises(GatewayIntegrityError):collect()


@pytest.mark.parametrize('missing', ['case_id','case_hash','case_run_id','run_id','trial_index','record_status'])
def test_incomplete_nested_identity_deferred(authority, missing):
    _,_,_,cert,_,collect,update = authority
    del cert['assessment'][missing]
    update()
    result=collect()
    assert result.observation_count==0
    assert dict(result.counts)=={'DEFERRED_INCOMPLETE_ASSESSMENT_IDENTITY':1}
    assert json.loads(result.payload)['rows']==[]
    assert not result.training_authorized and not result.dataset_admission_authorized


@pytest.mark.parametrize('conflicting', ['case_id','case_hash','case_run_id','run_id','trial_index','record_status'])
def test_partial_identity_conflict_is_fatal(authority, conflicting):
    _,_,_,cert,_,collect,update=authority
    missing='case_id' if conflicting!='case_id' else 'case_hash'
    del cert['assessment'][missing]
    cert['assessment'][conflicting]='conflict'
    update()
    with pytest.raises(GatewayIntegrityError, match='Assessment identity mismatch'):
        collect()


def test_incomplete_nested_identity_does_not_bypass_outer_binding(authority):
    _,_,_,cert,_,collect,update=authority
    del cert['assessment']['case_id']
    cert['case_hash']='c'*64
    update()
    with pytest.raises(GatewayIntegrityError, match='Certificate case identity mismatch'):
        collect()


def test_incomplete_nested_identity_does_not_bypass_digest(authority):
    root,_,entry,cert,_,collect,_=authority
    del cert['assessment']['case_id']
    # Alter the source but deliberately keep the original atlas pin.
    write(root,entry['path'],cert)
    with pytest.raises(GatewayIntegrityError, match='Source SHA mismatch'):
        collect()


def test_incomplete_record_does_not_abort_valid_neighbor(authority):
    root,row,entry,cert,atlas,collect,update=authority
    original_id=json.loads(collect().payload)['rows'][0]['observation_id']
    other=deepcopy(row); other.update(case_id='legacy-case',case_hash='0'*64,case_run_id='trm_fem_000000000000')
    othercert=deepcopy(cert)
    for value in (othercert,othercert['assessment']):
        value.update({k:other[k] for k in ('case_id','case_hash','case_run_id')},run_id=other['case_run_id']+'_cal_01')
    del othercert['assessment']['case_run_id']
    path='simulations/staging/legacy/accepted.json'
    other['primary_evidence_path']=path
    other['evidence']=[{**entry,'path':path,'sha256':write(root,path,othercert),'accepted_run_id':othercert['run_id']}]
    atlas['cases'].append(other)
    batch=collect()
    assert batch==collect() and batch.observation_count==1
    assert dict(batch.counts)=={'DEFERRED_INCOMPLETE_ASSESSMENT_IDENTITY':1,'QUARANTINED_CACHED_OBSERVATION':1}
    assert json.loads(batch.payload)['rows'][0]['observation_id']==original_id
    assert not batch.training_authorized and not batch.dataset_admission_authorized


def test_original_certificate_writer_accepts_nonduplicated_assessment_identity(authority):
    from threadrom.factory.diversified_fem_physics_certificate import build_governed_physics_certificate, _artifact_paths
    root,row,entry,cert,_,collect,_=authority
    run=cert['run_id']
    run_dir=(root/entry['path']).parent
    for name,p in _artifact_paths(run_dir,run).items():
        if name!='manifest': p.write_bytes(b'synthetic artifact')
    write(root,'source.py',b'# synthetic producer fixture')
    assessment={'calibration_disposition':'accept','next_trial_run_id':None,
                'equilibrium_status':'pass','full_physics_passed':True,
                'accepted_increment_count':20,'physics_checks':[{'name':'synthetic','kind':'hard_gate','passed':True}],
                'failed_governed_checks':[],'maximum_translational_resultant_n':0.,
                'translational_force_tolerance_n':.001,'rotational_moment_equilibrium_status':'not_assessed'}
    produced=build_governed_physics_certificate(repo_root=root,run_dir=run_dir,
        case_id=row['case_id'],case_hash=row['case_hash'],case_run_id=row['case_run_id'],run_id=run,
        trial_index=1,assessment=assessment,source_paths=('source.py',))
    assert 'case_id' not in produced['assessment']
    entry['sha256']=write(root,entry['path'],produced)
    result=collect()
    assert result.observation_count==0
    assert dict(result.counts)=={'DEFERRED_INCOMPLETE_ASSESSMENT_IDENTITY':1}
