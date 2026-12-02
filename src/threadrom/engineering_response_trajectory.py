"""Research-only trajectory prediction on the recorded normalized solver path.
Not a mapping from time to actual clamp force, service load, or physical time.
The final-state nested predictor and its support policy remain unchanged.
"""
from collections import Counter
import time
import numpy as np
from threadrom import engineering_response_selection as N
from threadrom import engineering_response_screening as S
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_learning as L

GRID=np.arange(1,21,dtype=float)/20
METHODS=('linear_endpoint','scaled_history_mean','guarded_shape_correction')

def history(r):
    t=np.array([p[2] for p in r.history.checkpoints],float)
    H.require(t.shape==GRID.shape and np.allclose(t,GRID,atol=5e-6,rtol=0),'Unsupported recorded path grid')
    y=np.array([r.history.query(k).values for k in N.KEYS],float).T
    H.require(y.shape==(20,len(N.KEYS)) and np.isfinite(y).all(),'Invalid history matrix')
    H.require(all(N.valid(f,row[list(N.INDICES[f])]) for row in y for f in N.FAMILIES),'Inconsistent source history')
    return y

class TrajectoryModel:
    def __init__(self,train):
        self.train=tuple(sorted(train,key=lambda r:r.case_hash))
        self.endpoint=N.SelectedModel(self.train)
        bycat={}
        for r in self.train:
            x=dict(r.inputs);cat=L.features(x)[2];y=history(r)/S.scales(x,N.KEYS)
            bycat.setdefault(cat,[]).append((r.group,y))
        self.templates={}
        for cat,rows in bycat.items():
            w=S.weights([r[0] for r in rows]);avg=np.average(np.array([r[1] for r in rows]),axis=0,weights=w)
            self.templates[cat]=avg
    def query(self,x):
        strict,local,final,_,_=self.endpoint.query(x)
        if final is None:return strict,local,None,0
        s=S.scales(x,N.KEYS);mean=self.templates[L.features(x)[2]]*s
        linear=GRID[:,None]*final
        corrected=linear+mean-GRID[:,None]*mean[-1]
        # Enforce exact endpoint identity; correction is defined to be zero there.
        corrected[-1]=final
        fallback=0
        for f in N.FAMILIES:
            ix=list(N.INDICES[f])
            # Replace entire trajectory family, not individual samples; preserves endpoint.
            if not all(N.valid(f,v) for v in corrected[:,ix]):
                corrected[:,ix]=linear[:,ix];fallback+=1
        pred=dict(zip(METHODS,(linear,mean,corrected)))
        H.require(all(N.valid(f,v[list(N.INDICES[f])]) for a in pred.values() for v in a for f in N.FAMILIES),'Invalid predicted history family')
        return strict,local,pred,fallback

def evaluate(pop):
    rows=[];covered=[];example=None
    for g,tr,ev in pop.folds():
        H.require(g not in {r.group for r in tr} and all(r.group==g for r in ev),'Geometry leakage')
        model=TrajectoryModel(tr)
        for r in ev:
            x=dict(r.inputs);H.require(L.features(x)[3]==g,'Group drift')
            strict,local,p,n=model.query(x)
            rows.append({'case_hash':r.case_hash,'group':g,'strict_support':strict,'local_support':local,'fallback_families':n})
            if p is not None:
                covered.append({'case_hash':r.case_hash,'group':g,'truth':history(r).tolist(),'predictions':{k:v.tolist() for k,v in p.items()}})
                if example is None:example=(model,x)
    H.require(len(rows)==len(pop.cases)==len({r['case_hash'] for r in rows}),'Fold accounting drift')
    per=[];summary={}
    if covered:
        y=np.array([r['truth'] for r in covered])[:,:-1,:];groups=[r['group'] for r in covered];w=S.weights(groups)
        den=np.average(np.mean(np.abs(y),axis=1),axis=0,weights=w)
        for m in METHODS:
            p=np.array([r['predictions'][m] for r in covered])[:,:-1,:];a=np.average(np.mean(np.abs(p-y),axis=1),axis=0,weights=w)
            vals=[float(100*v/d) if d>0 else None for v,d in zip(a,den)]
            summary[m]={'median_group_balanced_path_nmae_percent':float(np.median([v for v in vals if v is not None])) if any(v is not None for v in vals) else None,'defined_response_metrics':sum(v is not None for v in vals),'zero_scale_nonzero_error_count':sum(bool(d==0 and v>0) for d,v in zip(den,a))}
            per.append({'method':m,'metrics':[{'region':k.region,'quantity':k.quantity,'statistic':k.statistic,'unit':H.UNITS[k.quantity],'group_balanced_path_mae':float(v),'group_balanced_path_nmae_percent':n} for k,v,n in zip(N.KEYS,a,vals)]})
    return {'schema':'threadrom.e3.response_trajectory_review.v1','catalog_sha256':pop.catalog_sha256,'rows':len(rows),'geometry_groups':len(pop.groups),'local_covered':len(covered),'strict_covered':sum(r['strict_support'] in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') for r in rows),'axis_extrapolation_count':sum(bool(r['local_support'].get('outside_axis_fields')) for r in rows if 'reason' not in r['local_support']),'fallback_family_count':sum(r['fallback_families'] for r in rows),'grid':GRID.tolist(),'evaluated_interior_checkpoints':19,'response_count':len(N.KEYS),'method_summary':summary,'per_response':per,'support_rows':rows,'predictions':covered,'policy':{'time':'normalized recorded solver-path coordinate, not physical time or actual clamp force','evaluation':'geometry-held-out, fixed methods, group-balanced mean absolute error across 19 recorded pre-final checkpoints','shape_correction':'category-specific group-balanced scaled history residual from linear endpoint; complete trajectory-family fallback','independent':False,'compact_features_exclude_bolt_length':True},'formal_training_authorized':False,'production_use_authorized':False,'promotion_authorized':False,'new_owner_case_used':False},example

def benchmark(example,count=30):
    if example is None:return None
    m,x=example;times=[]
    for _ in range(count):
        t=time.perf_counter_ns();_,_,p,_=m.query(x);times.append((time.perf_counter_ns()-t)/1e6);H.require(p is not None,'Benchmark drift')
    return {'queries':count,'median_ms':float(np.median(times)),'p95_ms':float(np.percentile(times,95)),'max_ms':max(times),'scope':'loaded held-out fold; three complete 20x192 trajectories, compact support, endpoint selection and guards; excludes startup, canonical gateway and rendering'}
