from dataclasses import replace
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
import json
from hashlib import sha256
import numpy as np
import pytest
from threadrom import engineering_response_canonical as C
from threadrom.engineering_gateway import GatewayIntegrityError
from threadrom.case import CalculationMode, AnalysisFidelity
from threadrom.case.reference_cases import phase2_certification_case
from threadrom import engineering_response_population as P
from test_engineering_response_screening import History
from test_engineering_response_trajectory import History as TrajectoryHistory

def model_fixture(mixed=False):
    base=phase2_certification_case();cases=[];rows=[]
    for i in range(6):
        c=replace(base,members=replace(base.members,layers=tuple(replace(l,outer_diameter_mm=30.+i*.25) for l in base.members.layers)),loading=replace(base.loading,target_preload_n=18000.+100*i))
        if mixed and i==5:c=replace(c,fastener=replace(c.fastener,bolt_length_mm=35.))
        x=C._project(c);cases.append(c);rows.append(P.ResponseCase(C.case_sha256(c),C.M.L.features(x)[3],MappingProxyType(x),TrajectoryHistory(History(x))))
    pop=P.ResponsePopulation('a'*64,tuple(rows));doc,_=C.M.freeze(pop,evaluation_pins={'nested':'b'*64,'trajectory':'c'*64},accuracy={},source_pins={'fixture':'d'*64});raw=C.M.encode(doc)
    return C.M.FrozenModel(json.loads(raw),sha256(raw).hexdigest()),cases

@pytest.fixture(scope='module')
def fitted():return model_fixture()

@pytest.fixture
def setup(tmp_path,monkeypatch,fitted):
    model,cases=fitted;root=tmp_path;calls=[];pins={}
    for rel in (C.ATLAS,C.POLICY,C.DOMAIN):
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('{}');pins[rel]=C._sha(p)
    monkeypatch.setattr(C,'_load_parent',lambda *a:({'cases':[]},'fake',[]))
    def gateway(**kw):
        c=kw['case'];calls.append(c);return SimpleNamespace(route=C.MISS,case_hash=C.case_sha256(c))
    monkeypatch.setattr(C,'review_prediction_request',gateway)
    monkeypatch.setattr(C,'evaluate_rom_case_applicability',lambda **kw:SimpleNamespace(passed=True))
    def session(model,bindings):return C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=pins[C.ATLAS],policy_sha256=pins[C.POLICY],successor_sha256='e'*64,domain_sha256=pins[C.DOMAIN])
    bindings,missing=C.bind_anchors(model,[cases[0]])
    assert len(bindings)==6 and not missing
    return model,cases,session,bindings,calls,root

def test_exact_binding_and_parity(setup):
    model,cases,session,b,calls,_=setup;s=session(model,b);c=cases[0];r=s.query(c,owner_authorizes_research_query=True)
    assert r['status']=='CANONICAL_SUPPORT_RESEARCH_PREDICTION_NOT_QUALIFIED' and r['strict_canonical_support']=='OBSERVED_INPUT'
    assert r['compatible_anchor_count']==6 and r['prediction']==model.query(C._project(c))['prediction']
    h=s.query(c,owner_authorizes_research_query=True,trajectory=True);assert h['prediction'][-1]==r['prediction'] and not h['full_input_model_fit'] and not h['production_use_authorized']

def test_pairwise_and_local_optin(setup):
    m,cs,session,b,_,_=setup;s=session(m,b);a,c=cs[:2]
    v=replace(a,members=replace(a.members,layers=tuple(replace(l,outer_diameter_mm=(l.outer_diameter_mm+k.outer_diameter_mm)/2) for l,k in zip(a.members.layers,c.members.layers))),loading=replace(a.loading,target_preload_n=(a.loading.target_preload_n+c.loading.target_preload_n)/2))
    assert s.query(v,owner_authorizes_research_query=True)['strict_canonical_support']=='PAIRWISE_INTERPOLATION'
    off=replace(a,loading=replace(a.loading,target_preload_n=a.loading.target_preload_n*.99))
    assert s.query(off,owner_authorizes_research_query=True)['prediction'] is None
    assert s.query(off,owner_authorizes_research_query=True,exploratory=True)['prediction'] is not None

@pytest.mark.parametrize('change',[lambda c:replace(c,fastener=replace(c.fastener,bolt_length_mm=35.)),lambda c:replace(c,members=replace(c.members,layers=(replace(c.members.layers[0],layer_id='other'),c.members.layers[1])))])
def test_omitted_alias_blocked(setup,change):
    m,cs,session,b,_,_=setup;c=change(cs[0]);assert C._project(c)==C._project(cs[0])
    r=session(m,b).query(c,owner_authorizes_research_query=True,exploratory=True);assert r['reason']=='NO_FULL_CASE_COMPATIBLE_SUPPORT_ANCHOR' and r['prediction'] is None

@pytest.mark.parametrize('change',[lambda c:replace(c,fastener=replace(c.fastener,bolt_property_class='10.9')),lambda c:replace(c,fastener=replace(c.fastener,nut_standard='alternative'))])
def test_invalid_fastener_preflight_veto(setup,change,monkeypatch):
    from threadrom.case.preflight_engine import preflight_case
    from threadrom.case.preflight import PreflightTarget
    m,cs,session,b,_,_=setup;s=session(m,b);c=change(cs[0])
    def gate(**kw):
        q=kw['case'];report=preflight_case(q,PreflightTarget.RESOLUTION,material_catalog=C.CATALOG)
        assert not report.can_proceed
        return SimpleNamespace(case_hash=C.case_sha256(q),route='RESOLUTION_PREFLIGHT_BLOCKED')
    monkeypatch.setattr(C,'review_prediction_request',gate)
    assert s.query(c,owner_authorizes_research_query=True,exploratory=True)['reason']=='EXISTING_GATEWAY_VETO'

def test_unequal_members(setup):
    m,cs,session,b,_,_=setup;c=cs[0];c=replace(c,members=replace(c.members,layers=(replace(c.members.layers[0],outer_diameter_mm=31.),c.members.layers[1])))
    assert session(m,b).query(c,owner_authorizes_research_query=True)['reason']=='FULL_CASE_NOT_REPRESENTABLE'

def test_missing_or_mixed_category_abstains(setup):
    m,cs,session,b,_,_=setup;v=dict(b);v.pop(C.case_sha256(cs[-1]));assert session(m,v).query(cs[0],owner_authorizes_research_query=True)['reason']=='MIXED_OR_UNBOUND_OMITTED_FIELDS_IN_CATEGORY'
    mixed,rows=model_fixture(True);bound,missing=C.bind_anchors(mixed,[rows[0],rows[-1]]);assert len(bound)==6 and not missing
    assert session(mixed,bound).query(rows[0],owner_authorizes_research_query=True)['reason']=='MIXED_OR_UNBOUND_OMITTED_FIELDS_IN_CATEGORY'

def test_veto_normalized_alias(setup,monkeypatch):
    m,cs,session,b,calls,_=setup;s=session(m,b);c=replace(cs[0],analysis=replace(cs[0].analysis,calculation_mode=CalculationMode.ROM))
    def gate(**kw):
        q=kw['case'];calls.append(q);return SimpleNamespace(case_hash=C.case_sha256(q),route='EVIDENCE_UNAVAILABLE_FOR_RESEARCH' if q.analysis==C.AnalysisSelection() else C.MISS)
    monkeypatch.setattr(C,'review_prediction_request',gate)
    assert s.query(c,owner_authorizes_research_query=True)['reason']=='EXISTING_GATEWAY_VETO' and len(calls)==2

def test_authorization_and_intent(setup):
    m,cs,session,b,calls,_=setup;s=session(m,b);c=cs[0]
    assert s.query(c)['reason']=='RESEARCH_AUTHORIZATION_REQUIRED'
    for a in (replace(c.analysis,calculation_mode=CalculationMode.FEM),replace(c.analysis,fidelity=AnalysisFidelity.CERTIFICATION)):
        assert s.query(replace(c,analysis=a),owner_authorizes_research_query=True)['prediction'] is None
    assert not calls

def test_preload_scope(setup):
    m,cs,session,b,_,_=setup;c=cs[0];s=session(m,b)
    assert s.query(replace(c,loading=replace(c.loading,external_axial_load_n=100.)),owner_authorizes_research_query=True)['reason']=='OUTSIDE_PRELOAD_ONLY_SCOPE'

def test_scope_and_successor_veto(setup,monkeypatch):
    m,cs,session,b,_,_=setup;s=session(m,b)
    monkeypatch.setattr(C,'evaluate_rom_case_applicability',lambda **kw:SimpleNamespace(passed=False))
    assert s.query(cs[0],owner_authorizes_research_query=True)['reason']=='ORIGINAL_PHYSICAL_SCOPE_NOT_PASSED'
    s._registered=frozenset([C.case_sha256(cs[0])]);assert s.query(cs[0],owner_authorizes_research_query=True)['reason']=='SUCCESSOR_METADATA_REVIEW_REQUIRED'

def test_authority_drift(setup):
    m,cs,session,b,_,root=setup;s=session(m,b);(root/C.DOMAIN).write_text('changed')
    with pytest.raises(GatewayIntegrityError,match='authority drift'):s.query(cs[0],owner_authorizes_research_query=True)

def test_binding_wrong_hash(setup):
    m,cs,session,b,_,_=setup;v=dict(b);v[C.case_sha256(cs[0])]=cs[-1]
    with pytest.raises(GatewayIntegrityError,match='Invalid binding'):session(m,v)
