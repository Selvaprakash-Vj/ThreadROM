"""Freeze one private research candidate from the exact cleared historical population.
Preserve retrospective evaluation receipts; never publish an active pointer.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import uuid

CATALOG='9e1e71834847f9a6b7434b8a0c57bf0f2c53ad6de20f57f5e8a00ab5d1873189'
NESTED='f251d28ce185de6aa0aec765d740d45db0fa7b6362b191a665558d7bd26f396d'
TRAJECTORY='d58b885372f1c0ab223c1bd68328008bd0690969f89adb5020c6818c2708bed5'
PINS={
 'scripts/threadrom_e3_screen_responses.py':'3a2f882408f9a4a0a3b6c7da590fde2ae3ac2cc198a6075c78bfc5c5862dbfe1',
 'src/threadrom/engineering_response_screening.py':'60d04eb47b8fbd9f35cb53afc0c85569694bebc7cdde053d1dd93811f82d2ba5',
 'src/threadrom/engineering_response_selection.py':'a34c9aa4e05e45f21c133371446f7113e1d7fb4c0922771cbdaae12d4bb026d8',
 'src/threadrom/engineering_response_trajectory.py':'6287354321978347fd59134de8413b9e173bea731ec89f99d7118a2876d4efa3',
}

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def safe(p):
    p=p.absolute()
    for q in (p,*p.parents):need(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)(),'Linked path rejected: '+str(q))
    return p

def read_review(directory,prefix,digest,schema,H):
    p=safe(directory/f'{prefix}_{digest}.json');need(p.is_file(),'Missing evaluation report')
    with p.open('rb') as f:raw=f.read(64*1024*1024+1)
    need(len(raw)<=64*1024*1024 and sha(raw)==digest,'Evaluation report digest drift')
    d=json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant)
    need(d['schema']==schema and d['catalog_sha256']==CATALOG and d['rows']==20 and d['geometry_groups']==16 and d['local_covered']==16 and d['strict_covered']==0,'Evaluation cohort drift')
    need(all(d[k] is False for k in ('formal_training_authorized','production_use_authorized','promotion_authorized','new_owner_case_used')),'Evaluation authority drift')
    return d

def publish(directory,raw):
    h=sha(raw);p=safe(directory/f'ThreadROM_E3_frozen_response_candidate_{h}.json');replay=p.exists()
    if not replay:
        t=safe(directory/f'.frozen_{uuid.uuid4().hex}.pending')
        with t.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.link(t,p)
        except FileExistsError:need(p.is_file() and not p.is_symlink() and p.read_bytes()==raw,'Publication conflict')
        need(p.read_bytes()==raw,'Publication readback drift');t.unlink()
    else:need(p.is_file() and p.read_bytes()==raw,'Existing candidate conflict')
    return p,h,replay

def timing(model,x,trajectory,count):
    import numpy as np
    values=[]
    for _ in range(count):
        t=time.perf_counter_ns();r=model.query(x,trajectory=trajectory);values.append((time.perf_counter_ns()-t)/1e6)
        need(r['status']=='RESEARCH_PREDICTION','Timing support drift')
    return {'queries':count,'median_ms':float(np.median(values)),'p95_ms':float(np.percentile(values,95)),'max_ms':max(values)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--report-directory',type=Path,required=True);ap.add_argument('--owner-authorizes-historical-response-exploratory-fit',action='store_true');ap.add_argument('--owner-authorizes-private-candidate-write',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_historical_response_exploratory_fit and a.owner_authorizes_private_candidate_write,'Explicit private research authorization required')
    root=safe(a.root);directory=safe(a.report_directory);need(directory.is_dir() and not directory.resolve().is_relative_to(root.resolve()) and not root.resolve().is_relative_to(directory.resolve()),'Private directory boundary')
    pins={}
    for rel,h in PINS.items():
        raw=safe(root/rel).read_bytes();need(sha(raw)==h or sha(raw.replace(b'\r\n',b'\n'))==h,'Source drift: '+rel);pins[rel]={'expected':h,'actual':sha(raw)}
    p=root/'scripts/threadrom_e3_screen_responses.py';spec=importlib.util.spec_from_file_location('e3_freeze_screen_loader',p);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    S,pop,old=m.load(root,directory)
    from threadrom import engineering_response_model as M
    import numpy as np
    for module,rel in ((M,'src/threadrom/engineering_response_model.py'),(M.N,'src/threadrom/engineering_response_selection.py'),(M.T,'src/threadrom/engineering_response_trajectory.py')):
        need(Path(module.__file__).resolve()==(root/rel).resolve(),'Module origin drift: '+rel);pins.setdefault(rel,{'actual':sha(safe(root/rel).read_bytes())})
    n=read_review(directory,'ThreadROM_E3_nested_selection',NESTED,'threadrom.e3.nested_response_selection.v1',M.H)
    t=read_review(directory,'ThreadROM_E3_trajectory_review',TRAJECTORY,'threadrom.e3.response_trajectory_review.v1',M.H)
    need(n['method_summary']['nested_guarded']['constraint_diagnostics']=={'negative_nonnegative_statistics':0,'unordered_statistic_sets':0},'Endpoint consistency not verified')
    accuracy={'scope':'retrospective geometry-held-out exploratory support; not independent, not prediction intervals','local_covered':16,'strict_covered':0,'axis_extrapolation_count':9,'endpoint_summary':n['method_summary']['nested_guarded'],'trajectory_summary':t['method_summary']['guarded_shape_correction'],'endpoint_per_response':[{'region':r['region'],'quantity':r['quantity'],'statistic':r['statistic'],'unit':r['unit'],'metrics':r['metrics']['nested_guarded']} for r in n['per_response']],'trajectory_per_response':next(r['metrics'] for r in t['per_response'] if r['method']=='guarded_shape_correction')}
    d,original=M.freeze(pop,evaluation_pins={'nested':NESTED,'trajectory':TRAJECTORY},accuracy=accuracy,source_pins={**old,**pins})
    raw=M.encode(d);need(len(raw)<=M.LIMIT,'Candidate size limit')
    # Verify an in-memory reconstruction before publishing private bytes.
    draft=M.FrozenModel(json.loads(raw),sha(raw));checks=0
    for r in pop.cases:
        x=dict(r.inputs);e=draft.query(x);h=draft.query(x,trajectory=True)
        need(np.array_equal(e['prediction'],original.endpoint.query(x)[2]) and np.array_equal(h['prediction'],original.query(x)[2]['guarded_shape_correction']) and np.array_equal(e['prediction'],h['prediction'][-1]),'Frozen candidate round-trip drift');checks+=1
    p,h,replay=publish(directory,raw)
    start=time.perf_counter_ns();model=M.load(p,h);load_ms=(time.perf_counter_ns()-start)/1e6
    x=dict(pop.cases[0].inputs);need(model.query(x)==draft.query(x),'Disk reload query drift')
    # Find a strictly unsupported but locally supported compact query; no FEM truth is implied.
    probe=None
    for r in pop.cases:
        for factor in (.99,1.01,.97,1.03):
            v=dict(r.inputs);v['target_preload_n']*=factor
            if model.query(v)['status']=='ABSTAIN' and model.query(v,exploratory=True)['status']=='RESEARCH_PREDICTION':probe=v;break
        if probe is not None:break
    need(probe is not None,'No local-only opt-in probe found')
    bad=dict(x,thread_designation='M999x9');need(model.query(bad,exploratory=True)['status']=='ABSTAIN','Unknown category not rejected')
    receipt={'status':'FROZEN_PRIVATE_MULTI_RESPONSE_CANDIDATE_VERIFIED_NOT_PROMOTED','model_filename':p.name,'model_sha256':h,'artifact_bytes':len(raw),'artifact_replay':replay,'catalog_sha256':CATALOG,'evaluation_pins':d['evaluation_pins'],'anchors':len(pop.cases),'geometry_groups':len(pop.groups),'roundtrip_anchor_cases':checks,'endpoint_statistics':192,'trajectory_values':3840,'default_local_only_probe':'ABSTAIN','explicit_exploratory_probe':'RESEARCH_PREDICTION','unknown_category':'ABSTAIN','verified_model_load_ms':load_ms,'endpoint_timing':timing(model,x,False,100),'trajectory_timing':timing(model,x,True,30),'timing_scope':'loaded frozen full-population model, observed compact anchor, includes support checks and result list construction; no canonical gateway, startup or rendering','accuracy_scope':accuracy['scope'],'strict_heldout_coverage':0,'formal_training_authorized':False,'production_use_authorized':False,'promotion_authorized':False,'active_pointer_changed':False,'solver_launch':False}
    print('RECEIPT_JSON: '+json.dumps(receipt,sort_keys=True,allow_nan=False));print('PRIVATE RESEARCH CANDIDATE / NO FORMAL ADMISSION / NO PROMOTION / NO SOLVER')
if __name__=='__main__':main()
