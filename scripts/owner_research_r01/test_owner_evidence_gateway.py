from dataclasses import replace
import json
from pathlib import Path
import pytest
from threadrom import engineering_request as er
from threadrom.engineering_owner_evidence import OwnerEvidencePin, read_owner_evidence
from threadrom.engineering_gateway import ATLAS,POLICY,GatewayIntegrityError
from threadrom.engineering_observations import canonical,digest
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case import CalculationMode,AnalysisFidelity
from test_owner_research_evidence import evidence
import threadrom_owner_research_evidence_v1 as registration

@pytest.fixture
def query(evidence):
    kw,*_=evidence
    receipt=registration.register(**kw); root=kw['root']
    policy=b'fixture policy'; (root/POLICY).parent.mkdir(parents=True,exist_ok=True); (root/POLICY).write_bytes(policy)
    atlas={'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence','governing_c01_policy_sha256':digest(policy),'distinct_case_count':0,'acceptance_source_count':0,'cases':[]}
    path=root/ATLAS;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canonical(atlas))
    pin=OwnerEvidencePin(receipt['case_hash'],receipt['evidence_sha256'])
    args=dict(repo_root=root,case=phase2_certification_case(),expected_atlas_sha256=digest(canonical(atlas)),expected_policy_sha256=digest(policy),expected_successor_sha256=digest(canonical(atlas)),owner_authorizes_research_query=True,owner_evidence_pins=(pin,),owner_evidence_directory=kw['registry_directory'])
    return args,kw['registry_directory']/receipt['evidence_filename'],atlas,evidence[-1]

def test_exact_gateway_snapshot_reuse(query,monkeypatch):
    args,path,atlas,directory=query
    # Compact snapshot is independently useful after raw fields are offline.
    for p in directory.iterdir(): p.unlink()
    monkeypatch.setattr(er,'_research',lambda *a:pytest.fail('ROM loaded'))
    monkeypatch.setattr(er,'preview_warm_start',lambda **a:pytest.fail('FEM prepared'))
    r=er.route_engineering_request(**args)
    assert r.route=='EXACT_OWNER_RESEARCH_EVIDENCE_NOT_NUMERICALLY_QUALIFIED'
    assert r.owner_evidence.member_shortening_mm==.004 and r.owner_evidence.hard_gates_passed==13
    assert not r.owner_evidence.raw_artifacts_reverified and not r.training_authorized and not r.production_prediction_authorized and not r.evidence_search_complete
    assert r.research is None and r.warm_start is None and r==er.route_engineering_request(**args)

def test_consent_required(query):
    args,path,*_=query;path.unlink();args['owner_authorizes_research_query']=False
    r=er.route_engineering_request(**args)
    assert r.route=='OWNER_RESEARCH_EVIDENCE_AUTHORIZATION_REQUIRED' and r.owner_evidence is None

@pytest.mark.parametrize('which',['digest','pending','missing','scope','case','nonfinite','missing_response','gate_count','load'])
def test_bad_record(query,which):
    args,path,*_=query
    if which=='digest': path.write_bytes(path.read_bytes()+b'x')
    elif which=='pending': path.with_name(path.name+'.pending').write_bytes(b'x')
    elif which=='missing': path.unlink()
    else:
        record=json.loads(path.read_bytes())
        if which=='scope':record['training_authorized']=True
        if which=='case':record['case']['fastener']['bolt_length_mm']=35.
        if which=='nonfinite':record['responses']['member_shortening_mm']=-1.
        if which=='missing_response':del record['responses']['member_shortening_mm']
        if which=='gate_count':record['hard_gates_passed']=12
        if which=='load':record['responses']['target_clamp_force_n']=1.
        raw=canonical(record);path.write_bytes(raw);args['owner_evidence_pins']=(OwnerEvidencePin(args['owner_evidence_pins'][0].case_hash,digest(raw)),)
    with pytest.raises((GatewayIntegrityError,FileNotFoundError)):er.route_engineering_request(**args)

def test_protected_atlas_takes_precedence(query,monkeypatch):
    args,path,atlas,_=query
    atlas['cases']=[{'case_id':'protected','case_hash':args['owner_evidence_pins'][0].case_hash,'dataset_partition':'protected'}];atlas['distinct_case_count']=1
    raw=canonical(atlas);(args['repo_root']/ATLAS).write_bytes(raw);args['expected_atlas_sha256']=digest(raw);args['expected_successor_sha256']=digest(raw)
    monkeypatch.setattr(er,'read_owner_evidence',lambda **a:pytest.fail('private read'))
    assert er.route_engineering_request(**args).route=='EVIDENCE_UNAVAILABLE_FOR_RESEARCH'

def test_successor_takes_precedence(query,monkeypatch):
    args,path,atlas,_=query
    monkeypatch.setattr(er,'_load_parent',lambda *a:({'cases':[{'case_hash':args['owner_evidence_pins'][0].case_hash}]},None,[]))
    monkeypatch.setattr(er,'read_owner_evidence',lambda **a:pytest.fail('private read'))
    assert er.route_engineering_request(**args).route=='SUCCESSOR_METADATA_REVIEW_REQUIRED'

def test_different_case_does_not_read(query,monkeypatch):
    args,path,*_=query
    args['case']=replace(args['case'],loading=replace(args['case'].loading,target_preload_n=18000.))
    args['owner_authorizes_research_query']=False
    monkeypatch.setattr(er,'read_owner_evidence',lambda **a:pytest.fail('private read'))
    assert er.route_engineering_request(**args).route=='FEM_REVIEW_REQUIRED_RECIPE_NOT_SUPPLIED'

def test_explicit_rom_not_substituted(query,monkeypatch):
    args,path,*_=query;c=args['case'];args['case']=replace(c,analysis=replace(c.analysis,calculation_mode=CalculationMode.ROM))
    args['owner_authorizes_research_query']=False
    monkeypatch.setattr(er,'read_owner_evidence',lambda **a:pytest.fail('private read'))
    assert er.route_engineering_request(**args).route=='ROM_RESEARCH_AUTHORIZATION_REQUIRED'

def test_duplicate_pin(query):
    args,*_=query;args['owner_evidence_pins']*=2
    with pytest.raises(GatewayIntegrityError):er.route_engineering_request(**args)

def test_missing_successor_pin(query):
    args,*_=query;args['expected_successor_sha256']=None
    with pytest.raises(GatewayIntegrityError):er.route_engineering_request(**args)
