import json
from hashlib import sha256
from pathlib import Path
import pytest
from threadrom import engineering_response_population as P
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_learning as L


def make(tmp_path, bad=None):
    rows=[];verified=[];reports=[]
    for i in range(3):
        x=dict(zip(L.CATS,['M10x1.5','steel','steel','member_steel','member_steel']))
        x.update(dict(zip(L.NUMS,[5+(i==2),7,30,11,.12,.12,.12,.12,10000+2000*i,0])))
        g=L.features(x)[3];case=f'{i+1:064x}';run=f'trm_fem_{i+1:012x}_cal_01';src={'sha256':'a'*64,'kind':'fixture'}
        r={'case_id':str(i),'case_hash':case,'run_id':run,'engineering_inputs':x,'input_source':{'sha256':'b'*64},'physics_evidence_grade':'fixture','source':src}
        rows.append(r);verified.append({'id':case,'g':g})
        pins={'input_deck':'c'*64,'frd':'d'*64,'sta':'e'*64}
        doc={'schema':'threadrom.e3.nodal_response_history.v1','case_hash':case,'run_id':run,'certificate_sha256':src['sha256'],'source_artifact_sha256':pins,'extractor_sha256':'1'*64,'inventory_sha256':'2'*64,'method':H.EXTRACTION_METHOD,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False,'solid_sets':{reg:{'nodes':4,'elements':1} for reg in H.REGIONS},'history':[]}
        for step in range(1,21):
            fields={f:{'sequence':3*(step-1)+j+1,'time':step/20,'sets':{reg:{q:{'min':0,'mean':i+1,'p95':i+2,'max':i+3} for q in qs} for reg in H.REGIONS}} for j,(f,qs) in enumerate(H.FIELDS.items())}
            doc['history'].append({'step':step,'increment':1,'sta_total_time':step/20,'fields':fields})
        raw=json.dumps(doc).encode();h=sha256(raw).hexdigest();name=f'ThreadROM_E3_history_{case}_{h}.json';(tmp_path/name).write_bytes(raw)
        reports.append({k:v for k,v in r.items() if k!='source'}|{'certificate_sha256':src['sha256'],'source_kind':src['kind'],'source_artifact_sha256':pins,'report_sha256':h,'report_filename':name,'increments':20,'response_series':192,'scalar_values':3840})
    c={'schema':'threadrom.e3.historical_response_catalog.v1_1','source_checkpoint':'fixture','blocked':[],'reports':reports,'extractor_sha256':'1'*64,'inventory_sha256':'2'*64,'response_core_sha256':'3'*64,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False}
    if bad=='input':reports[0]['engineering_inputs']=dict(reports[0]['engineering_inputs'],target_preload_n=42)
    if bad=='group':verified[0]['g']='4'*64
    if bad=='authority':c['training_authorized']=True
    if bad=='duplicate':reports[1]=reports[0]
    if bad=='blocked':c['blocked']=[{}]
    if bad=='file':(tmp_path/reports[0]['report_filename']).write_bytes(b'changed')
    if bad=='manifest':reports[0]['manifest_sha256']='5'*64
    if bad=='count':reports[0]['increments']=19
    raw=json.dumps(c).encode();h=sha256(raw).hexdigest();(tmp_path/f'ThreadROM_E3_historical_response_catalog_{h}.json').write_bytes(raw if bad!='catalog' else raw+b' ')
    return P.load_population(tmp_path,h,checkpoint='fixture',extractor_sha256='1'*64,inventory_sha256='2'*64,core_sha256='3'*64,cleared_rows=rows,verified_features=verified)


def test_grouped(tmp_path):
    p=make(tmp_path);assert len(p.cases)==3 and len(p.groups)==2
    assert sorted(len(ev) for _,_,ev in p.folds())==[1,2]
    for g,tr,ev in p.folds():assert not ({r.group for r in tr}&{r.group for r in ev}) and all(len(r.history.checkpoints)==20 for r in ev)
    k=H.ResponseKey('BOLT','von_mises_stress_mpa','mean');assert p.final_matrix([k])==((1.,),(2.,),(3.,))
    with pytest.raises(TypeError):p.cases[0].inputs['target_preload_n']=0
    with pytest.raises(ValueError):p.final_matrix([k,k])

@pytest.mark.parametrize('bad',['input','group','authority','duplicate','blocked','file','manifest','count','catalog'])
def test_reject(tmp_path,bad):
    with pytest.raises(ValueError):make(tmp_path,bad)
