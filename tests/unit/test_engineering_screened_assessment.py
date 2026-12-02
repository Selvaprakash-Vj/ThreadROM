from dataclasses import replace
from types import MappingProxyType
import json
from hashlib import sha256
import pytest
from threadrom import engineering_screened_assessment as G
from threadrom import engineering_response_canonical as C
from threadrom import engineering_response_population as P
from threadrom import engineering_response_selection as N
from threadrom import engineering_response_trajectory as T
from test_engineering_response_screening import History
from test_engineering_response_trajectory import History as TrajectoryHistory
from test_engineering_response_canonical import setup, fitted

@pytest.fixture(scope='module')
def evidence(fitted):
    _,cases=fitted
    rows=[]
    for c in cases:
        x=C._project(c);rows.append(P.ResponseCase(C.case_sha256(c),C.M.L.features(x)[3],MappingProxyType(x),TrajectoryHistory(History(x))))
    p=P.ResponsePopulation('a'*64,tuple(rows));n,_=N.review(p);t,_=T.evaluate(p)
    nb=C.M.encode(n);tb=C.M.encode(t);doc,_=C.M.freeze(p,evaluation_pins={'nested':sha256(nb).hexdigest(),'trajectory':sha256(tb).hexdigest()},accuracy={},source_pins={'fixture':'d'*64});raw=C.M.encode(doc)
    return p,nb,tb,C.M.FrozenModel(json.loads(raw),sha256(raw).hexdigest())

@pytest.fixture
def screen(setup,evidence):
    _,cases,session,b,_,_=setup;p,nb,tb,m=evidence
    return G.ScreenedAssessmentSession(session(m,b),p,nested_bytes=nb,trajectory_bytes=tb),cases

K=G.H.ResponseKey('BOLT','von_mises_stress_mpa','p95')
K2=G.H.ResponseKey('BOLT','displacement_magnitude_mm','p95')

def req(t=1e9,path=None):return {K:G.ErrorTolerance('MPa',2,t,path)}

def record(r):return r['research_rom']['responses'][0]

def test_observed_no_pooled_error(screen):
    s,c=screen;r=s.query(c[0],requests=req(),owner_authorizes_research_query=True)
    a=record(r);assert a['status']=='INSUFFICIENT_MATCHED_HISTORICAL_EVIDENCE' and a['value'] is None and a['historical_quality'] is None
    assert r['analytical']['assessment'] is not None and 'prediction' not in r['research_rom']['canonical_disposition']

def local(c):return replace(c,loading=replace(c.loading,target_preload_n=c.loading.target_preload_n*.99))

def test_local_screen(screen):
    s,c=screen;case=local(c[0]);r=s.query(case,requests={**req(),K2:None},owner_authorizes_research_query=True,exploratory=True)
    a={x['key']['quantity']:x for x in r['research_rom']['responses']};assert a[K.quantity]['status']=='HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED' and a[K.quantity]['value'] is not None
    assert a[K2.quantity]['value'] is None and a[K2.quantity]['status']=='EXPLICIT_ERROR_TOLERANCE_REQUIRED'
    assert a[K.quantity]['historical_quality']['geometry_groups']>=2 and not r['production_use_authorized']
    raw=s._session.query(case,owner_authorizes_research_query=True,exploratory=True);assert a[K.quantity]['value']==raw['prediction'][G.KEYS.index(K)]

def test_trajectory_requires_two_tolerances(screen):
    s,c=screen;case=local(c[0]);kw=dict(owner_authorizes_research_query=True,exploratory=True,trajectory=True)
    assert record(s.query(case,requests=req(),**kw))['status']=='EXPLICIT_INTERIOR_ERROR_TOLERANCE_REQUIRED'
    a=record(s.query(case,requests=req(path=1e9),**kw));assert len(a['value'])==20
    assert a['value'][-1]==record(s.query(case,requests=req(),owner_authorizes_research_query=True,exploratory=True))['value']
    assert record(s.query(case,requests=req(path=0),**kw))['value'] is None

def test_gate_and_analytical_independence(screen):
    s,c=screen
    for case,auth in ((local(c[0]),True),(c[0],False),(replace(c[0],loading=replace(c[0].loading,external_axial_load_n=100.)),True)):
        r=s.query(case,requests=req(),owner_authorizes_research_query=auth);assert record(r)['status']=='ROM_APPLICABILITY_ABSTAIN' and r['analytical']['assessment'] is not None

def test_bad_tolerance(screen):
    s,c=screen
    for t in (G.ErrorTolerance('mm',2,1.),G.ErrorTolerance('MPa',1,1.),G.ErrorTolerance('MPa',2,float('nan'))):
        with pytest.raises(ValueError):s.query(c[0],requests={K:t})

def test_pins(setup,evidence):
    _,cases,session,b,_,_=setup;p,nb,tb,m=evidence
    with pytest.raises(ValueError,match='digest mismatch'):G.ScreenedAssessmentSession(session(m,b),p,nested_bytes=nb+b' ',trajectory_bytes=tb)
    s=G.ScreenedAssessmentSession(session(m,b),p,nested_bytes=nb,trajectory_bytes=tb);s._model_sha='bad'
    with pytest.raises(ValueError,match='binding drift'):s.query(cases[0])

def test_default_no_tolerances(screen):
    s,c=screen;r=s.query(c[0],owner_authorizes_research_query=True);assert len(r['research_rom']['responses'])==192 and all(x['value'] is None for x in r['research_rom']['responses'])
