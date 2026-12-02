from dataclasses import asdict,replace
import pytest
from threadrom import engineering_query as Q
from threadrom import engineering_portable as P
from test_engineering_portable import bundle
from test_engineering_screened_assessment import screen,evidence,setup,fitted,K,local

def row(t=None):return {'key':asdict(K),'tolerance':t}
def tol():return {'unit':'MPa','minimum_groups':2,'endpoint_max_absolute_error':1e9,'interior_max_absolute_error':1e9}

def test_offline(bundle):
    stage,pin,c,hist=bundle;s=P.PortableSession(stage,pin);doc=Q.request(c,mode='offline',trajectory=True,responses=[row()]);r=Q.dispatch(doc,portable=s,owner_authorizes_exact_evidence=True)
    assert r['assessment']==s.query(c,keys=(K,),trajectory=True,owner_authorizes_exact_evidence=True)
    assert not Q.dispatch(doc,portable=s)['assessment']['exact_fem']['responses']
    assert not r['production_use_authorized']

def test_connected(screen):
    s,c=screen;case=local(c[0]);doc=Q.request(case,mode='connected',exploratory=True,trajectory=True,responses=[row(tol())]);r=Q.dispatch(doc,screened=s,owner_authorizes_research_query=True)
    a=r['assessment']['research_rom']['responses'][0];assert a['status']=='HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED' and len(a['value'])==20
    assert Q.dispatch(doc,screened=s)['assessment']['research_rom']['responses'][0]['value'] is None
    assert not r['production_use_authorized']

def test_no_fallback(bundle,screen):
    stage,pin,c,_=bundle;p=P.PortableSession(stage,pin);s,_=screen
    with pytest.raises(ValueError,match='Connected governed'):Q.dispatch(Q.request(c,mode='connected'),portable=p)
    with pytest.raises(ValueError,match='Offline snapshot'):Q.dispatch(Q.request(c,mode='offline'),screened=s)

@pytest.mark.parametrize('bad',['extra','duplicate','unit','offline_tol','offline_explore','bool','unknown_mode','bad_key','empty'])
def test_invalid(bundle,bad):
    stage,pin,c,_=bundle;s=P.PortableSession(stage,pin);d=Q.request(c,mode='offline',responses=[row()])
    if bad=='extra':d['owner_authorizes_exact_evidence']=True
    if bad=='duplicate':d['responses'].append(row())
    if bad=='unit':d['responses']=[row(tol()|{'unit':'mm'})]
    if bad=='offline_tol':d['responses']=[row(tol())]
    if bad=='offline_explore':d['exploratory']=True
    if bad=='bool':d['trajectory']=1
    if bad=='unknown_mode':d['mode']='automatic'
    if bad=='bad_key':d['responses'][0]['key']['region']='UNKNOWN'
    if bad=='empty':d['responses']=[]
    with pytest.raises(ValueError):Q.dispatch(d,portable=s)
