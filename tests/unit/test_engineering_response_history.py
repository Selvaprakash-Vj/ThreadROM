from dataclasses import replace
from hashlib import sha256
import json
import pytest
from threadrom.engineering_response_history import *


def fixture():
    pin=HistoryPin('0'*64,'1'*64,'trm_fem_0123456789ab_cal_02','2'*64,'3'*64,'4'*64,'5'*64,'6'*64,'7'*64)
    r={'schema':'threadrom.e3.nodal_response_history.v1', **{k:getattr(pin,k) for k in ('case_hash','run_id','certificate_sha256','extractor_sha256','inventory_sha256')},'source_artifact_sha256':{'input_deck':pin.input_deck_sha256,'frd':pin.frd_sha256,'sta':pin.sta_sha256},'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False,'method':EXTRACTION_METHOD,'solid_sets':{reg:{'nodes':4,'elements':1} for reg in REGIONS},'history':[]}
    seq=0
    for step in (1,2):
        fields={}
        for f,qs in FIELDS.items():
            seq+=1
            fields[f]={'sequence':seq,'time':step/2,'sets':{reg:{q:{'min':0,'mean':1,'p95':2,'max':3} for q in qs} for reg in REGIONS}}
        r['history'].append({'step':step,'increment':1,'sta_total_time':step/2,'fields':fields})
    return pin,r


def write(tmp_path,pin,r):
    p=tmp_path/'report.json'; raw=json.dumps(r).encode();p.write_bytes(raw)
    return p,replace(pin,report_sha256=sha256(raw).hexdigest())


def test_valid(tmp_path):
    p,pin=write(tmp_path,*fixture());h=load_nodal_history(p,pin)
    assert len(h.keys)==192 and len(h.checkpoints)==2
    s=h.query(ResponseKey('NUT','von_mises_stress_mpa','max'))
    assert s.values==(3.,3.) and s.unit=='MPa' and not s.training_authorized
    with pytest.raises(TypeError):h._series[s.key]=s
    with pytest.raises(ValueError):h.query(ResponseKey('OTHER','von_mises_stress_mpa','max'))

@pytest.mark.parametrize('bad', ['authority','identity','method','artifact','region','quantity','time','sequence','stat','negative','missing_field','repeat','nonfinite','bool'])
def test_invalid(tmp_path,bad):
    pin,r=fixture();fields=r['history'][0]['fields'];s=fields['STRESS']['sets']['NUT']['von_mises_stress_mpa']
    if bad=='authority':r['training_authorized']=True
    elif bad=='identity':r['case_hash']='f'*64
    elif bad=='method':r['method']='unknown'
    elif bad=='artifact':r['source_artifact_sha256']['frd']='f'*64
    elif bad=='region':del fields['STRESS']['sets']['NUT']
    elif bad=='quantity':del fields['STRESS']['sets']['NUT']['von_mises_stress_mpa']
    elif bad=='time':fields['STRESS']['time']=0.2
    elif bad=='sequence':fields['STRESS']['sequence']=fields['DISP']['sequence']
    elif bad=='stat':s['p95']=4
    elif bad=='negative':s['min']=-1
    elif bad=='missing_field':del fields['DISP']
    elif bad=='repeat':r['history'][1]=r['history'][0]
    elif bad=='nonfinite':s['mean']=float('nan')
    elif bad=='bool':s['mean']=True
    p,pin=write(tmp_path,pin,r)
    with pytest.raises(ValueError):load_nodal_history(p,pin)


def test_drift(tmp_path):
    p,pin=write(tmp_path,*fixture());p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError):load_nodal_history(p,pin)


def test_duplicate(tmp_path):
    p,pin=write(tmp_path,*fixture());raw=p.read_bytes().replace(b'"schema":',b'"schema":"duplicate","schema":',1);p.write_bytes(raw)
    with pytest.raises(ValueError):load_nodal_history(p,replace(pin,report_sha256=sha256(raw).hexdigest()))
