import json
from pathlib import Path
from copy import deepcopy
import pytest
from threadrom import engineering_successor_review as sr
from threadrom import engineering_atlas_versions as av
from threadrom import engineering_observations as eo
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.factory.governed_wave_closure import (GovernedCaseAcceptanceEvidence,GovernedWaveAcceptanceEvidence,build_governed_wave_closure_record)

DESIGN = b'''[candidate_geometry]
head_member_grip_fraction_min = 0.4
head_member_grip_fraction_max = 0.6
member_outer_diameter_over_nominal_diameter_min = 3.0
member_outer_diameter_over_nominal_diameter_max = 4.0
clearance_hole_over_nominal_diameter_min = 1.1
clearance_hole_over_nominal_diameter_max = 1.2
[candidate_preload]
reference_preload_n = 15000.0
reference_thread_designation = "M10x1.5"
ratio_min = 0.8
ratio_max = 1.2
[[size_candidates]]
designation = "M10x1.5"
nominal_diameter_mm = 10.0
total_grip_mm = 20.0
bolt_length_mm = 35.0
'''


def write(root,rel,payload):
    p=root/rel; p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(payload if isinstance(payload,bytes) else eo.canonical(payload))
    return eo._sha(p)


@pytest.fixture
def scenario(tmp_path):
    root=tmp_path; wave='TRM-DDOE-001-W06'
    policy=write(root,av.POLICY,b'opaque sealed policy, intentionally not TOML')
    design_sha=write(root,eo.DESIGN_POLICY,DESIGN)
    design,_=sr.ir._load_safe_case_policy(root)
    points=[(0.,0.,0.),(.5,.5,.5)]
    selected=[]; prepared=[]; evidence=[]; vals=[]
    for i,coords in enumerate(points):
        cid=f'new-{i}'; thread='M10x1.5'; material='member_aluminium_en_aw_6082_t6'
        case,_=sr.ir._build_case(design,design['size_candidates'][0],material,coords)
        resolved=sr.ir.resolve_case(case,material_catalog=sr.ir.DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG)
        ch=resolved.case_hash; cr='trm_fem_'+ch[:12]; run=cr+'_cal_01'
        vals.append(sr.ir._engineering_inputs_from_resolved(case_id=cid,resolved=resolved))
        selected.append({'proposal_id':cid,'case_hash':ch,'thread_designation':thread,'member_material_id':material,'normalized_coordinates':list(coords)})
        prepared.append({'case_id':cid,'case_hash':ch,'case_run_id':cr})
        path=f'simulations/staging/phase3_diversified_doe/TRM-DDOE-001/W06/solver_preparation/{cr}/{run}/{av.CERTIFICATE_FILENAME}'
        cert=write(root,path,b'opaque synthetic bytes: must not parse as JSON')
        evidence.append(GovernedCaseAcceptanceEvidence(case_id=cid,case_hash=ch,case_run_id=cr,run_id=run,trial_index=1,acceptance_record=path,certificate_sha256=cert,hard_gate_count=13,accepted_increment_count=20,rotational_moment_equilibrium_status='not_assessed'))
    plan={'wave_id':wave,'holdout_configurations_generated':False,'policy_sha256':design_sha,'selected_cases':selected}
    prep={'schema':'threadrom.phase3_diversified_doe_wave_preparation.v1','record_status':'FINAL','campaign_id':'TRM-DDOE-001','wave_id':wave,'factory_ready':True,'solver_launched':False,'holdouts_accessed':False,'prepared_trial_count':2,'prepared_trials':prepared}
    plan_path=f'docs/phase3_diversified_doe/waves/{wave}/wave_plan.json'
    prep_path='simulations/staging/phase3_diversified_doe/TRM-DDOE-001/W06/w06_trial1_preparation.json'
    closure_path=f'docs/phase3_governed_wave_closure/{wave}.wave_closure.json'
    atlas={'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence','governing_c01_policy_sha256':policy,'distinct_case_count':1,'acceptance_source_count':1,'cases':[{'case_id':'base','case_hash':'a'*64,'case_run_id':'trm_fem_aaaaaaaaaaaa','evidence':[{'path':'simulations/staging/old/cert.json','sha256':'b'*64,'kind':'legacy'}],'dataset_partition':None}]}
    frozen=write(root,av.ATLAS,atlas)
    domain={'schema':'threadrom.rom_supported_domain.v1','record_status':'FINAL','domain_id':'fixture','required_engineering_fields':list(sr.ir.CANONICAL_DA04_FIELDS),'constraints':{'categorical':{k:[v] for k,v in vals[0].items() if isinstance(v,str)},'numeric_ranges':{k:{'minimum':min(v,vals[1][k])-1,'maximum':max(v,vals[1][k])+1} for k,v in vals[0].items() if not isinstance(v,str)},'equalities':[]},'governance':{'domain_expansion_by_admission_forbidden':True}}
    pins={eo.DESIGN_POLICY:design_sha,eo.DOMAIN:write(root,eo.DOMAIN,domain),eo.ADMISSION:write(root,eo.ADMISSION,{'canonical_sample_schema':{'engineering_inputs':{'minimum_semantic_fields':list(sr.ir.CANONICAL_DA04_FIELDS)}}}),eo.TARGET:write(root,eo.TARGET,{'target':{'source_field':eo.FIELD}})}
    def build():
        prep['wave_plan_sha256']=write(root,plan_path,plan)
        prep_sha=write(root,prep_path,prep)
        closure=build_governed_wave_closure_record(evidence=GovernedWaveAcceptanceEvidence(wave_id=wave,authorized_case_count=len(evidence),cases=tuple(evidence)),execution_contract_sha256='1'*64,owner_authorization_sha256='2'*64,preparation_index_sha256=prep_sha)
        sha=write(root,closure_path,closure)
        snapshot,_=av.publish_successor_atlas(repo_root=root,expected_frozen_atlas_sha256=frozen,expected_parent_sha256=frozen,expected_policy_sha256=policy,wave_id=wave,expected_closure_sha256=sha,owner_authorizes_metadata_version_write=True)
        return dict(root=root,frozen_sha=frozen,successor_sha=snapshot.sha256,policy_sha=policy,pins=pins)
    return root,plan,prep,domain,pins,build,plan_path,prep_path


def test_scoped_real_reconstruction_no_label_or_membership(scenario,monkeypatch):
    root,_,_,_,_,build,_,_=scenario
    kwargs=build()
    def forbidden(*args,**kw): raise AssertionError('Forbidden membership query or source read')
    monkeypatch.setattr(eo,'evaluate_member_shortening_holdout_protection',forbidden)
    original=eo._checked_json
    def checked(root,relative,sha):
        assert not relative.endswith(av.CERTIFICATE_FILENAME)
        return original(root,relative,sha)
    monkeypatch.setattr(eo,'_checked_json',checked)
    a=sr._build(**kwargs); assert a==sr._build(**kwargs)
    assert a.new_case_count==a.canonical_input_count==2 and dict(a.applicability_counts)=={'PASS':2}
    packet=json.loads(a.payload)
    assert all(r['source_inspection']=='NOT_AUTHORIZED' and 'target' not in r and 'normalized_coordinates' not in r['engineering_inputs'] for r in packet['cases'])
    assert not a.source_inspection_authorized and not a.training_authorized
    assert packet['independent_source_scope_required'] is True
    assert not (root/'simulations/staging/old/cert.json').exists()


@pytest.mark.parametrize('which',['plan','prep'])
def test_bound_source_drift(scenario,which):
    root,_,_,_,_,build,plan_path,prep_path=scenario
    args=build(); (root/(plan_path if which=='plan' else prep_path)).write_bytes(b'{}')
    with pytest.raises(GatewayIntegrityError): sr._build(**args)


@pytest.mark.parametrize('mutate',[
    lambda p,q:p.update(holdout_configurations_generated=True),
    lambda p,q:q.update(holdouts_accessed=True),
    lambda p,q:q.update(solver_launched=True),
    lambda p,q:q['prepared_trials'][0].update(case_run_id='wrong'),
    lambda p,q:p['selected_cases'][0].update(normalized_coordinates=[.25,0.,0.]),
    lambda p,q:p['selected_cases'].append(deepcopy(p['selected_cases'][0])),
    lambda p,q:q['prepared_trials'].pop(),
])
def test_wrong_semantics_even_with_consistent_byte_pins(scenario,mutate):
    _,plan,prep,_,_,build,_,_=scenario
    mutate(plan,prep); args=build()
    with pytest.raises(GatewayIntegrityError): sr._build(**args)


def test_domain_rejection_not_a_source_grant(scenario):
    root,_,_,domain,pins,build,_,_=scenario
    domain['constraints']['numeric_ranges']['target_preload_n']={'minimum':1,'maximum':2}
    pins[eo.DOMAIN]=write(root,eo.DOMAIN,domain)
    result=sr._build(**build()); assert dict(result.applicability_counts)=={'REJECTED':2}
    assert not result.source_inspection_authorized


def test_private_publication_and_replay(scenario,tmp_path_factory,monkeypatch):
    root,_,_,_,_,build,_,_=scenario
    args=build(); directory=tmp_path_factory.mktemp('review')
    def fixture_build(**kw): return sr._build(**args)
    monkeypatch.setattr(sr,'build_successor_review',fixture_build)
    kw={'repo_root':root,'registry_directory':directory,'owner_authorizes_private_review_write':True}
    result,exists=sr.publish_successor_review(**kw)
    assert not exists and sr.publish_successor_review(**kw)==(result,True)
    path=directory/f'successor_review_{result.sha256}.json'
    assert path.read_bytes()==result.payload and not (directory/'observations_v1.sqlite3').exists()
    path.write_bytes(b'{}')
    with pytest.raises(GatewayIntegrityError): sr.publish_successor_review(**kw)


def test_no_write_without_authority(scenario,tmp_path_factory):
    root,*_=scenario; directory=tmp_path_factory.mktemp('review')
    with pytest.raises(GatewayIntegrityError): sr.publish_successor_review(repo_root=root,registry_directory=directory)
    assert not list(directory.iterdir())
