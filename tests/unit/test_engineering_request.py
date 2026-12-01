"""Actual gateway, geometry reuse and M5O numerical inference; synthetic model authority."""
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import sys
import pytest
from threadrom import engineering_request as er
from threadrom.case import CalculationMode
from threadrom.case.serialization import canonical_case_payload,case_sha256
from threadrom.engineering_gateway import ATLAS,POLICY,GatewayIntegrityError,_sha
from threadrom.engineering_preparation import MESH_ATLAS
from tests.unit.test_engineering_gateway import authority,write
from tests.unit.test_engineering_preparation import setup

ROOT=Path(__file__).resolve().parents[2]

def load_script(relative):
    path=ROOT/relative
    spec=importlib.util.spec_from_file_location('fixture_script',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

@pytest.fixture
def scenario(setup):
    root,base,candidate,recipe,assets,run,register=setup
    p=run();register(p.identity);run()
    args=dict(repo_root=root,case=candidate,recipe=recipe,expected_atlas_sha256=_sha(root/ATLAS),
              expected_policy_sha256=_sha(root/POLICY),expected_mesh_atlas_sha256=_sha(root/MESH_ATLAS))
    return args,base


def test_actual_fem_preview_and_replay(scenario):
    args,_=scenario; r=er.route_engineering_request(**args)
    assert r.route=='FEM_PREPARATION_REVIEW_REQUIRED' and r.warm_start.preparation.disposition=='REUSE_GEOMETRY_AND_MESH'
    assert r.warm_start.selected_delta_temperature_c<0 and not r.solver_launch_authorized and not r.evidence_search_complete
    assert r==er.route_engineering_request(**args)


def test_exact_no_prepare(scenario):
    args,base=scenario
    r=er.route_engineering_request(**dict(args,case=base,expected_mesh_atlas_sha256='0'*64))
    assert r.route==er.EXACT and r.warm_start is None


def test_protected_no_research_or_fallback(scenario,monkeypatch):
    args,base=scenario;root=args['repo_root'];a=json.loads((root/ATLAS).read_bytes());a['cases'][0]['dataset_partition']='protected'
    args['expected_atlas_sha256']=write(root,ATLAS,json.dumps(a).encode())
    monkeypatch.setattr(er,'_research',lambda *a:pytest.fail('research opened'))
    r=er.route_engineering_request(**dict(args,case=base,owner_authorizes_research_query=True))
    assert r.route=='EVIDENCE_UNAVAILABLE_FOR_RESEARCH' and r.warm_start is None


def test_successor_metadata_stops_before_research(scenario,monkeypatch):
    args,_=scenario; candidate=args['case'];root=args['repo_root'];rel='fixture.json';sha=write(root,rel,b'fixture lineage')
    monkeypatch.setattr(er,'_load_parent',lambda *a:({'cases':[{'case_hash':case_sha256(candidate)}]},rel,[(rel,sha)]))
    monkeypatch.setattr(er,'_research',lambda *a:pytest.fail('research opened'))
    r=er.route_engineering_request(**dict(args,expected_successor_sha256='a'*64,owner_authorizes_research_query=True))
    assert r.route=='SUCCESSOR_METADATA_REVIEW_REQUIRED' and r.warm_start is None


def test_explicit_fem_never_queries_model(scenario,monkeypatch):
    args,_=scenario;c=args['case'];args['case']=replace(c,analysis=replace(c.analysis,calculation_mode=CalculationMode.FEM))
    monkeypatch.setattr(er,'_research',lambda *a:pytest.fail('research opened'))
    assert er.route_engineering_request(**dict(args,owner_authorizes_research_query=True)).warm_start is not None


def test_explicit_rom_never_prepares(scenario):
    args,_=scenario;c=args['case'];args['case']=replace(c,analysis=replace(c.analysis,calculation_mode=CalculationMode.ROM))
    r=er.route_engineering_request(**args)
    assert r.route=='ROM_RESEARCH_AUTHORIZATION_REQUIRED' and r.warm_start is None


def test_integrity_failure_not_fallback(scenario,monkeypatch):
    args,_=scenario
    def fail(*a):raise GatewayIntegrityError('research pin drift')
    monkeypatch.setattr(er,'_research',fail)
    with pytest.raises(GatewayIntegrityError,match='research pin drift'):er.route_engineering_request(**dict(args,owner_authorizes_research_query=True))


@pytest.fixture
def model(scenario):
    args,base=scenario; m=load_script(er.M5O);n=m.module();assert er.M5O_SHA==_sha(ROOT/er.M5O)
    cases=[]
    for i in range(3):
        for load in (12000.,18000.):
            c=replace(base,members=replace(base.members,layers=tuple(replace(l,outer_diameter_mm=30.+i) for l in base.members.layers)),loading=replace(base.loading,target_preload_n=load))
            cases.append(c)
    anchors=[er._project(c) for c in cases]; rows=[];snapshot={'rows':[]}
    for c,x in zip(cases,anchors):
        q,z,cat,g=n.features(x);h=case_sha256(c)
        rows.append({'id':h,'q':q,'z':z,'c':cat,'g':g,'y':q*2e-6})
        snapshot['rows'].append({'case_hash':h,'da10_replay':'PASS','engineering_inputs':x})
    return args,m,n,n.fit(rows),anchors,lambda x:'PASS',snapshot


def test_real_strict_prediction_and_abstention(model):
    args,m,n,fit,anchors,evaluate,snapshot=model;c=args['case'];x=er._project(c)
    r=er._compatible_prediction(c,x,m,n,fit,anchors,evaluate,snapshot)
    assert r.support=='PAIRWISE_INTERPOLATION' and r.member_shortening_mm>0 and r.compatible_anchor_count==6
    assert not r.production_use_authorized and r.prediction_interval is None
    c=replace(c,fastener=replace(c.fastener,bolt_length_mm=35.0));x=er._project(c)
    assert er._compatible_prediction(c,x,m,n,fit,anchors,evaluate,snapshot).reason=='NO_FULL_CASE_COMPATIBLE_SUPPORT_ANCHOR'


def test_no_local_extrapolation(model):
    args,m,n,fit,anchors,evaluate,snapshot=model;c=args['case'];c=replace(c,loading=replace(c.loading,target_preload_n=19000.))
    assert er._compatible_prediction(c,er._project(c),m,n,fit,anchors,evaluate,snapshot).status=='ABSTAIN'


def test_da10_veto(model):
    args,m,n,fit,anchors,_,snapshot=model;c=args['case']
    assert er._compatible_prediction(c,er._project(c),m,n,fit,anchors,lambda x:'REJECTED',snapshot).reason=='DA10_NOT_PASS'


def test_prediction_route_not_preparation(model,monkeypatch):
    args,m,n,fit,anchors,evaluate,snapshot=model
    monkeypatch.setattr(er,'_research',lambda root,c,*a:er._compatible_prediction(c,er._project(c),m,n,fit,anchors,evaluate,snapshot))
    r=er.route_engineering_request(**dict(args,owner_authorizes_research_query=True))
    assert r.route=='STRICT_RESEARCH_PREDICTION_NOT_DEPLOYABLE' and r.warm_start is None


def test_abstention_routes_to_real_fem_preview(scenario,monkeypatch):
    args,_=scenario
    monkeypatch.setattr(er,'_research',lambda *a:er.ResearchResult('ABSTAIN','fixture'))
    r=er.route_engineering_request(**dict(args,owner_authorizes_research_query=True))
    assert r.route=='FEM_PREPARATION_REVIEW_REQUIRED' and r.research.status=='ABSTAIN' and r.warm_start is not None


def test_canonical_json_roundtrip(scenario,monkeypatch):
    args,_=scenario;monkeypatch.syspath_prepend(str(ROOT/'scripts')); cli=load_script('scripts/threadrom_e1_engineering_request.py')
    case=args['case'];p=args['repo_root']/'input.json';p.write_text(json.dumps(canonical_case_payload(case)))
    assert cli.read_case(p)==case
    bad=canonical_case_payload(case);bad['fastener']['starts']=True;p.write_text(json.dumps(bad))
    with pytest.raises(GatewayIntegrityError):cli.read_case(p)


def test_rom_intent_preserves_physical_anchor_matching(model):
    args,m,n,fit,anchors,evaluate,snapshot=model;c=args['case']
    c=replace(c,analysis=replace(c.analysis,calculation_mode=CalculationMode.ROM))
    assert er._compatible_prediction(c,er._project(c),m,n,fit,anchors,evaluate,snapshot).support=='PAIRWISE_INTERPOLATION'


def test_certification_never_uses_research(scenario,monkeypatch):
    from threadrom.case import AnalysisFidelity
    args,_=scenario;c=args['case'];args['case']=replace(c,analysis=replace(c.analysis,calculation_mode=CalculationMode.ROM,fidelity=AnalysisFidelity.CERTIFICATION))
    monkeypatch.setattr(er,'_research',lambda *a:pytest.fail('research opened'))
    assert er.route_engineering_request(**dict(args,owner_authorizes_research_query=True)).route=='ROM_CERTIFICATION_NOT_AUTHORIZED'


def test_real_successor_lineage_and_exact_case(tmp_path,monkeypatch):
    from threadrom import engineering_atlas_versions as av
    from threadrom.factory.governed_wave_closure import (GovernedCaseAcceptanceEvidence,GovernedWaveAcceptanceEvidence,build_governed_wave_closure_record)
    from threadrom.case.reference_cases import phase2_certification_case
    root=tmp_path;case=phase2_certification_case();h=case_sha256(case);cr='trm_fem_'+h[:12];run=cr+'_cal_01';wave='TRM-DDOE-001-W06'
    policy=write(root,POLICY,b'opaque synthetic policy')
    frozen=write(root,ATLAS,av.canonical({'schema_version':1,'atlas_name':'threadrom_phase3_accepted_fem_evidence','governing_c01_policy_sha256':policy,'distinct_case_count':0,'acceptance_source_count':0,'cases':[]}))
    path=f'simulations/staging/phase3_diversified_doe/TRM-DDOE-001/W06/solver_preparation/{cr}/{run}/{av.CERTIFICATE_FILENAME}'
    cert=write(root,path,b'opaque certificate must not be parsed')
    evidence=GovernedCaseAcceptanceEvidence(case_id='new',case_hash=h,case_run_id=cr,run_id=run,trial_index=1,acceptance_record=path,certificate_sha256=cert,hard_gate_count=13,accepted_increment_count=20,rotational_moment_equilibrium_status='not_assessed')
    closure=build_governed_wave_closure_record(evidence=GovernedWaveAcceptanceEvidence(wave_id=wave,authorized_case_count=1,cases=(evidence,)),execution_contract_sha256='1'*64,owner_authorization_sha256='2'*64,preparation_index_sha256='3'*64)
    sha=write(root,f'docs/phase3_governed_wave_closure/{wave}.wave_closure.json',av.canonical(closure))
    version,_=av.publish_successor_atlas(repo_root=root,expected_frozen_atlas_sha256=frozen,expected_parent_sha256=frozen,expected_policy_sha256=policy,wave_id=wave,expected_closure_sha256=sha,owner_authorizes_metadata_version_write=True)
    monkeypatch.setattr(er,'_research',lambda *a:pytest.fail('research opened'))
    args=dict(repo_root=root,case=case,expected_atlas_sha256=frozen,expected_policy_sha256=policy,expected_successor_sha256=version.sha256,owner_authorizes_research_query=True)
    r=er.route_engineering_request(**args)
    assert r.route=='SUCCESSOR_METADATA_REVIEW_REQUIRED' and r.research is None and r.warm_start is None
    (root/path).write_bytes(b'changed')
    with pytest.raises(GatewayIntegrityError):er.route_engineering_request(**args)


from tests.unit.test_engineering_warm_start import scenario as warm_scenario


def test_actual_cleared_learned_warm_start(warm_scenario):
    _,args,*_=warm_scenario
    r=er.route_engineering_request(**args)
    assert r.route=='FEM_PREPARATION_REVIEW_REQUIRED' and r.warm_start.status=='PREDICTOR_EVALUATED'
    assert r.warm_start.verified_observation_count==2
    assert r.warm_start.selected_delta_temperature_c==pytest.approx(r.warm_start.preparation.analytical_delta_temperature_c*1.1)
    assert not r.solver_launch_authorized
