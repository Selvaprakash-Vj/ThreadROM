from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import pytest
from threadrom import engineering_portable as P
from threadrom.case.reference_cases import phase2_certification_case
from threadrom.case.serialization import canonical_case_payload,case_sha256
from threadrom.engineering_assessment import analytical_assessment
from test_engineering_response_population import make

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import threadrom_e3_export_portable as X

@pytest.fixture
def bundle(tmp_path):
    report=tmp_path/'reports';report.mkdir();pop=make(report);c=phase2_certification_case();h=case_sha256(c)
    old=pop.cases[0].history.pin;raw=(report/f'ThreadROM_E3_history_{old.case_hash}_{old.report_sha256}.json').read_bytes();doc=json.loads(raw);doc['case_hash']=h
    raw=P.encode(doc);pin=replace(old,case_hash=h,report_sha256=sha256(raw).hexdigest());p=report/f'ThreadROM_E3_history_{h}_{pin.report_sha256}.json';p.write_bytes(raw)
    history=P.H.load_nodal_history(p,pin);row=SimpleNamespace(case_hash=h,history=history);pop=SimpleNamespace(cases=(row,),catalog_sha256='a'*64)
    stage=tmp_path/'export';stage.mkdir();authority={k:'b'*64 for k in ('model_sha256','atlas_sha256','policy_sha256','successor_sha256','domain_sha256')}
    digest,_,_=X.build(ROOT,report,stage,pop,{h:c},authority)
    return stage,digest,c,history

def test_exact_and_isolated(bundle):
    stage,pin,c,hist=bundle;s=P.PortableSession(stage,pin);r=s.query(c,trajectory=True,owner_authorizes_exact_evidence=True)
    assert r['analytical']==analytical_assessment(c)
    assert len(r['exact_fem']['responses'])==192 and all(v['value']==list(hist.query(k).values) for k,v in zip(P.KEYS,r['exact_fem']['responses']))
    assert r['research_rom']['prediction'] is None
    assert X.isolated(stage,pin,['--case-hash',case_sha256(c),'--trajectory','--owner-authorizes-exact-evidence'])==json.loads(P.encode(r))
    assert len(X.isolated(stage,pin,['--list-cases','--owner-authorizes-exact-evidence'])['cases'])==1

def test_no_alias_or_implicit_access(bundle):
    stage,pin,c,_=bundle;s=P.PortableSession(stage,pin)
    assert not s.query(c)['exact_fem']['responses']
    for changed in (replace(c,fastener=replace(c.fastener,bolt_length_mm=c.fastener.bolt_length_mm+5)),replace(c,loading=replace(c.loading,external_axial_load_n=100.))):
        r=s.query(changed,owner_authorizes_exact_evidence=True);assert r['exact_fem']['status']=='NO_EXACT_CLEARED_SNAPSHOT_MATCH' and not r['exact_fem']['responses'] and r['research_rom']['prediction'] is None
    assert not (stage/'simulations').exists() and not (stage/'docs').exists()

def test_tamper(bundle):
    stage,pin,c,_=bundle
    with pytest.raises(ValueError):P.PortableSession(stage,'0'*64)
    p=next((stage/'histories').glob('*.json'));p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError,match='drift'):P.PortableSession(stage,pin)

def test_source_tamper(bundle):
    stage,pin,_,_=bundle;p=stage/'src/threadrom/case/contract.py';p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError,match='drift'):P.PortableSession(stage,pin)

@pytest.mark.parametrize('bad',['extra','missing','boolean','float_starts','bad_enum','nan'])
def test_parse_case(bad):
    c=phase2_certification_case();x=canonical_case_payload(c);assert P.parse_case(x)==c or case_sha256(P.parse_case(x))==case_sha256(c)
    if bad=='extra':x['fastener']['unknown']=1
    if bad=='missing':del x['loading']['external_axial_load_n']
    if bad=='boolean':x['fastener']['bolt_length_mm']=True
    if bad=='float_starts':x['fastener']['starts']=1.5
    if bad=='bad_enum':x['analysis']['fidelity']='unrecognized'
    if bad=='nan':x['loading']['target_preload_n']=float('nan')
    with pytest.raises(ValueError):P.parse_case(x)
