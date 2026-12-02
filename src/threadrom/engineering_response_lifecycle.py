"""Private growth disposition and gated draft freezing; never an active model registry.
The report SHA is supplied by the caller, not discovered from the directory.
"""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
from threadrom import engineering_response_growth as G
from threadrom import engineering_response_model as M
from threadrom.engineering_owner_registration import publish_exact
from threadrom.engineering_observation_registry import _check_path

H=G.H; T=G.T; S=G.S
FLAGS=('formal_training_authorized','dataset_admission_authorized','production_use_authorized','promotion_authorized','independent_evaluation','solver_launch','active_pointer_changed')
POLICY='paired_endpoint_and_path_improve_no_coverage_loss_no_new_zero_scale_error_v1'

def read_pinned(path,pin,limit=64*1024*1024):
    p=Path(path).absolute();_check_path(p,directory=False)
    H.require(H.digest(pin),'Explicit SHA required')
    with p.open('rb') as f:raw=f.read(limit+1)
    H.require(len(raw)<=limit and sha256(raw).hexdigest()==pin,'Pinned report digest mismatch')
    return json.loads(raw,object_pairs_hook=H.obj,parse_constant=H.bad_constant)

def _index(rows):
    out={r['case_hash']:r for r in rows}
    H.require(len(rows)==len(out) and all(H.digest(k) for k in out),'Duplicate or invalid case ID')
    return out

def assess(report):
    """Recalculate paired metrics from saved predictions, not just receipt scalars."""
    r=report
    H.require(r['schema']=='threadrom.e3.response_growth_review.v1' and all(r[k] is False for k in FLAGS),'Growth authority/schema mismatch')
    ids=set(r['evaluation_cases']);added=set(r['added_cases']);H.require(len(ids)==len(r['evaluation_cases'])==r['baseline_rows'] and len(added)==len(r['added_cases'])>0 and not ids&added and r['challenger_rows']==len(ids|added) and all(H.digest(k) for k in ids|added),'Growth cohort mismatch')
    a,b=r['baseline_review'],r['challenger_review'];supports=[_index(v['support_rows']) for v in (a,b)];tables=[_index(v['predictions']) for v in (a,b)]
    for i,(doc,ss,tt) in enumerate(zip((a,b),supports,tables)):
        H.require(doc['schema']=='threadrom.e3.response_trajectory_review.v1' and doc['catalog_sha256']==r['catalog_sha256'] and doc['grid']==T.GRID.tolist() and doc['response_count']==len(T.N.KEYS) and doc['evaluated_interior_checkpoints']==19 and all(doc[k] is False for k in ('formal_training_authorized','production_use_authorized','promotion_authorized')),'Review contract mismatch')
        H.require(set(ss)==ids and set(tt)=={k for k,v in ss.items() if 'reason' not in v['local_support']},'Review coverage drift')
        prefix=('baseline','challenger')[i];H.require(len(tt)==doc['local_covered']==r[prefix+'_local_covered'] and sum(v['strict_support'] in G.STRICT for v in ss.values())==doc['strict_covered']==r[prefix+'_strict_covered'],'Coverage count drift')
    groups={k:v['group'] for k,v in supports[0].items()};H.require(all(H.digest(g) for g in groups.values()) and all(supports[1][k]['group']==g for k,g in groups.items()) and len(set(groups.values()))==r['baseline_groups'],'Geometry identity drift')
    seen=set()
    for f in r['folds']:
        g=f['group'];ev={k for k,v in groups.items() if v==g};base=set(f['baseline_training']);chall=set(f['challenger_training']);H.require(g not in seen and bool(ev) and set(f['evaluation'])==ev and base==ids-ev and base<=chall<=base|added,'Fold exclusion drift');seen.add(g)
    H.require(seen==set(groups.values()),'Fold accounting drift')
    H.require(all(sum(k not in f['challenger_training'] for f in r['folds'])<=1 for k in added),'Added-case fold exclusion drift')
    x,y=tables;common=sorted(set(x)&set(y));H.require(bool(common) and common==r['matched_cases'] and sorted(set(x)-set(y))==r['lost_cases'] and sorted(set(y)-set(x))==r['gained_cases'],'Paired case drift')
    gs=[groups[k] for k in common];H.require(len(set(gs))==r['matched_groups'],'Matched group drift')
    def matrix(v):
        q=np.asarray(v);H.require(q.shape==(20,len(T.N.KEYS)) and q.dtype.kind in 'fiu' and np.isfinite(q).all(),'Invalid comparison matrix');return q.astype(float)
    truth=np.array([matrix(x[k]['truth']) for k in common]);H.require(all(x[k]['group']==y[k]['group']==groups[k] and np.array_equal(matrix(x[k]['truth']),matrix(y[k]['truth'])) for k in common),'Paired truth drift')
    weights=S.weights(gs);de=np.average(np.abs(truth[:,-1]),axis=0,weights=weights);dp=np.average(np.mean(np.abs(truth[:,:-1]),axis=1),axis=0,weights=weights)
    summary={};errors={}
    for label,table in zip(('baseline','challenger'),tables):
        p=np.array([matrix(table[k]['predictions']['guarded_shape_correction']) for k in common]);H.require(all(T.N.valid(f,v[list(T.N.INDICES[f])]) for q in p for v in q for f in T.N.FAMILIES),'Inconsistent candidate response')
        e=np.average(np.abs(p[:,-1]-truth[:,-1]),axis=0,weights=weights);d=np.average(np.mean(np.abs(p[:,:-1]-truth[:,:-1]),axis=1),axis=0,weights=weights);errors[label]=(e,d)
        z={}
        for name,err,den in (('endpoint',e,de),('path',d,dp)):
            vals=100*err[den>0]/den[den>0];H.require(len(vals)>0,'No normalized response evidence')
            z[name+'_median_nmae_percent']=float(np.median(vals));z[name+'_zero_scale_nonzero_error_count']=int(np.sum((den==0)&(err>0)))
        H.require(set(z)==set(r['matched_summary'][label]) and all(np.isclose(v,r['matched_summary'][label][k],rtol=1e-10,atol=1e-12) for k,v in z.items()),'Reported metric drift');summary[label]=z
    reasons=[];a,b=summary['baseline'],summary['challenger']
    if r['lost_cases']:reasons.append('LOCAL_COVERAGE_LOSS')
    if r['challenger_strict_covered']<r['baseline_strict_covered']:reasons.append('STRICT_COVERAGE_LOSS')
    for name in ('endpoint','path'):
        k=name+'_median_nmae_percent'
        if not b[k]<a[k]-1e-10:reasons.append(name.upper()+'_AGGREGATE_NOT_IMPROVED')
        k=name+'_zero_scale_nonzero_error_count'
        if b[k]>a[k]:reasons.append(name.upper()+'_ZERO_SCALE_ERROR_INCREASED')
    return {'policy':POLICY,'disposition':'RETAIN_BASELINE' if reasons else 'ELIGIBLE_FOR_PRIVATE_DRAFT_ONLY','reasons':reasons,'matched_cases':len(common),'matched_groups':len(set(gs)),'matched_summary':summary,'endpoint_responses_worsened':int(np.sum(errors['challenger'][0]>errors['baseline'][0]+1e-12)),'path_responses_worsened':int(np.sum(errors['challenger'][1]>errors['baseline'][1]+1e-12)),**{k:False for k in FLAGS}}

def review(root,directory,*,growth_sha256,model_sha256,owner_authorizes_private_receipt=False):
    H.require(owner_authorizes_private_receipt is True and H.digest(growth_sha256) and H.digest(model_sha256),'Explicit receipt authorization and pins required')
    root=Path(root).resolve(strict=True);directory=Path(directory).absolute();_check_path(directory,directory=True);directory=directory.resolve(strict=True)
    H.require(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private directory boundary')
    report=read_pinned(directory/f'ThreadROM_E3_response_growth_{growth_sha256}.json',growth_sha256)
    model=M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{model_sha256}.json',model_sha256)
    H.require(report['baseline_model_sha256']==model_sha256 and report['catalog_sha256']==model.catalog_sha256 and set(report['evaluation_cases'])=={r.case_hash for r in model._model.endpoint.base.train} and report['baseline_replay_verified'] is True,'Baseline identity drift')
    result=assess(report);result.update(schema='threadrom.e3.private_growth_disposition.v1',growth_sha256=growth_sha256,baseline_model_sha256=model_sha256,candidate_written=False,refit_performed=False)
    raw=M.encode(result);digest=sha256(raw).hexdigest();path=directory/f'ThreadROM_E3_growth_disposition_{digest}.json';replay=publish_exact(path,raw)
    return result,digest,replay

def freeze_private_draft(root,directory,base,additions,*,growth_sha256,model_sha256,source_pins,owner_authorizes_private_fit=False,owner_confirms_exclusive_window=False):
    """Eligible growth only: replay, then freeze a NON-serving draft envelope.
    Caller must supply the already cleared base and rows returned by G.intake.
    The envelope is deliberately incompatible with the serving model loader.
    """
    H.require(owner_authorizes_private_fit is True and owner_confirms_exclusive_window is True,'Explicit private draft consent required')
    H.require(H.digest(growth_sha256) and H.digest(model_sha256),'Explicit growth/model pins required')
    root=Path(root).resolve(strict=True);directory=Path(directory).absolute();_check_path(directory,directory=True);directory=directory.resolve(strict=True)
    H.require(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private directory boundary')
    r=read_pinned(directory/f'ThreadROM_E3_response_growth_{growth_sha256}.json',growth_sha256)
    model=M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{model_sha256}.json',model_sha256)
    H.require(r['baseline_model_sha256']==model_sha256 and r['catalog_sha256']==model.catalog_sha256==base.catalog_sha256 and r['baseline_replay_verified'] is True,'Baseline identity drift')
    b=model._model.endpoint.base
    H.require({row.case_hash:dict(row.inputs) for row in base.cases}=={row.case_hash:dict(x) for row,x in zip(b.train,b.inputs)},'Baseline inputs drift')
    result=assess(r)
    if result['disposition']=='RETAIN_BASELINE':return dict(result,candidate_written=False,refit_performed=False)
    additions=tuple(additions);replayed=G.compare(base,additions)
    H.require(all(r.get(k)==v for k,v in replayed.items()),'Growth numerical replay drift')
    H.require(isinstance(source_pins,dict) and bool(source_pins),'Missing source provenance')
    for rel,pin in source_pins.items():
        p=Path(rel);H.require(not p.is_absolute() and '..' not in p.parts and not p.drive and H.digest(pin),'Invalid source pin');p=root/p;_check_path(p,directory=False);H.require(sha256(p.read_bytes()).hexdigest()==pin,'Source drift')
    pop=G.P.ResponsePopulation(base.catalog_sha256,tuple(sorted((*base.cases,*additions),key=lambda q:q.case_hash)))
    # These are baseline evidence pins for the temporary numerical reconstruction,
    # not challenger quality evidence. Strip them from the serialized numerical state.
    d,original=M.freeze(pop,evaluation_pins=model.evaluation_pins,accuracy={'scope':'private draft; no challenger quality profile or independent validation'},source_pins=source_pins)
    draft=M.FrozenModel(d,sha256(M.encode(d)).hexdigest())
    for row in pop.cases:
        x=dict(row.inputs);e=draft.query(x);t=draft.query(x,trajectory=True)
        H.require(np.array_equal(e['prediction'],original.endpoint.query(x)[2]) and np.array_equal(t['prediction'],original.query(x)[2]['guarded_shape_correction']) and np.array_equal(e['prediction'],t['prediction'][-1]),'Draft numerical roundtrip drift')
    for k in ('schema','evaluation_pins','accuracy'):d.pop(k)
    d['baseline_catalog_sha256']=d.pop('catalog_sha256')
    envelope={'schema':'threadrom.e3.private_growth_draft.v1','baseline_model_sha256':model_sha256,'growth_review_sha256':growth_sha256,'baseline_evaluation_pins':model.evaluation_pins,'disposition':result,'numerical_state':d,'serving_authorized':False,'quality_profile_available':False,**{k:False for k in FLAGS}}
    raw=M.encode(envelope);H.require(len(raw)<=M.LIMIT,'Draft size limit');digest=sha256(raw).hexdigest();path=directory/f'ThreadROM_E3_private_growth_draft_{digest}.json';replay=publish_exact(path,raw)
    return dict(result,candidate_written=True,refit_performed=True,draft_sha256=digest,draft_replay=replay,serving_authorized=False)
