"""Retrospective final-state multi-response method screening, not a released ROM.
Uses the existing conservative geometry grouping and local exploratory support.
All transforms/fits are training-fold only; no automatic method selection.
"""
from collections import Counter, defaultdict
import math
import re
import time
import numpy as np
from threadrom import engineering_learning as L
from threadrom import engineering_response_history_v1_1 as H
from threadrom.engineering.metric_thread import calculate_metric_thread_basic_dimensions

METHODS=('category_mean','scaled_category_mean','scaled_nearest','scaled_ridge')
ALPHA=1.0
KEYS=tuple(sorted(H.ResponseKey(r,q,s) for r in H.REGIONS for q in H.UNITS for s in H.STATISTICS))

def scales(x,keys):
    L.features(x)
    m=re.fullmatch(r'M([0-9]+(?:\.[0-9]+)?)x([0-9]+(?:\.[0-9]+)?)',x['thread_designation'])
    H.require(m is not None,'Unsupported ISO metric thread designation')
    d,p=map(float,m.groups());H.require(d>0.938194*p and p>0,'Invalid thread geometry')
    a=calculate_metric_thread_basic_dimensions(nominal_diameter_mm=d,pitch_mm=p).tensile_stress_area_mm2
    h,n,o,c=map(lambda k:float(x[k]),L.GEOM); f=float(x['target_preload_n'])
    ann=math.pi*(o*o-c*c)/4
    out=[]
    for k in keys:
        stress=f/(a if k.region in ('BOLT','NUT') else ann)
        out.append(stress*(h+n) if H.UNITS[k.quantity]=='mm' else stress)
    a=np.asarray(out);H.require(np.all(np.isfinite(a)) and np.all(a>0),'Invalid scaling');return a

def weights(groups):
    count=Counter(groups);return np.array([1/count[g] for g in groups],float)

def _mean(y,w):return np.average(y,axis=0,weights=w)

def distance(x,a):
    return math.sqrt(sum((math.log(float(x[k])/float(a[k]))/math.log(L.PRIMARY))**2 for k in L.POS)+sum(((float(x[k])-float(a[k]))/L.FRICTION_TOL)**2 for k in L.FRIC))

class FoldModel:
    def __init__(self,train,keys):
        self.keys=tuple(keys);self.train=tuple(sorted(train,key=lambda r:r.case_hash));self.inputs=[dict(r.inputs) for r in self.train]
        H.require(len(self.train)>=3 and len({r.group for r in self.train})>=3,'Insufficient training groups')
        self.groups=[r.group for r in self.train];w=weights(self.groups)
        self.y=np.array([[r.history.query(k).values[-1] for k in keys] for r in self.train],float)
        H.require(np.isfinite(self.y).all(),'Nonfinite training target')
        self.s=np.array([scales(x,keys) for x in self.inputs]);self.ys=self.y/self.s
        f=[L.features(x) for x in self.inputs];z=np.array([v[1] for v in f]);self.categories=[v[2] for v in f]
        H.require(all(v[3]==g for v,g in zip(f,self.groups)),'Training group identity drift')
        self.center=_mean(z,w);std=np.sqrt(_mean((z-self.center)**2,w));self.active=std>1e-12;self.std=std[self.active]
        self.vocab=tuple(tuple(sorted({c[i] for c in self.categories})) for i in range(len(L.CATS)))
        X=np.array([self._design(v) for v in f]);root=np.sqrt(w)[:,None]
        pen=np.eye(X.shape[1])*math.sqrt(ALPHA);pen[0,0]=0
        self.coef=np.linalg.lstsq(np.vstack((X*root,pen)),np.vstack((self.ys*root,np.zeros((X.shape[1],len(keys))))),rcond=None)[0]
        H.require(np.isfinite(self.coef).all(),'Nonfinite coefficient')
    def _design(self,f):
        z=np.array(f[1]);cat=f[2]
        return np.array([1.,*((z-self.center)[self.active]/self.std),*(float(cat[i]==v) for i,vals in enumerate(self.vocab) for v in vals[1:])])
    def query(self,x):
        f=L.features(x);strict=L.support(x,self.inputs);local=L.local_geometry_support(x,self.inputs,L.PRIMARY)
        if 'reason' in local:return strict,local,None
        same=[i for i,c in enumerate(self.categories) if c==f[2]]
        close=[i for i in same if 'reason' not in L.local_geometry_support(x,[self.inputs[i]],L.PRIMARY)]
        H.require(bool(close),'Support/neighbor discrepancy')
        nearest=min(close,key=lambda i:(distance(x,self.inputs[i]),self.train[i].case_hash))
        w=weights([self.groups[i] for i in same]);s=scales(x,self.keys)
        pred={'category_mean':_mean(self.y[same],w),'scaled_category_mean':s*_mean(self.ys[same],w),'scaled_nearest':s*self.ys[nearest],'scaled_ridge':s*(self._design(f)@self.coef)}
        H.require(all(np.isfinite(v).all() for v in pred.values()),'Nonfinite prediction')
        return strict,local,pred

def violations(keys,v):
    """Diagnostic only; do not silently clip or repair unconstrained models."""
    lookup={k:float(x) for k,x in zip(keys,v)};bad=0;negative=0
    for r in H.REGIONS:
        for q in H.UNITS:
            a=[lookup.get(H.ResponseKey(r,q,s)) for s in H.STATISTICS]
            if all(x is not None for x in a):
                lo,mean,p95,hi=a;tol=1e-12*max(1.,abs(lo),abs(hi),abs(mean),abs(p95))
                if lo>mean+tol or lo>p95+tol or mean>hi+tol or p95>hi+tol:bad+=1
            if q in ('von_mises_stress_mpa','displacement_magnitude_mm'):
                negative+=sum(x is not None and x<0 for x in a)
    return {'unordered_statistic_sets':bad,'negative_nonnegative_statistics':negative}

def metrics(y,p,groups):
    e=np.abs(p-y);w=weights(groups);a=_mean(e,w);den=_mean(np.abs(y),w)
    return {'mae':float(e.mean()),'rmse':float(np.sqrt(np.mean(e**2))),'group_balanced_mae':float(a),'group_balanced_nmae_percent':float(100*a/den) if den>0 else None,'max_absolute_error':float(e.max())}

def review(pop,keys=KEYS):
    keys=tuple(keys);H.require(len(keys)>0 and len(set(keys))==len(keys) and set(keys)<=set(KEYS),'Invalid keys')
    H.require(len(pop.cases)==len({r.case_hash for r in pop.cases}) and len(pop.groups)>=4,'Invalid cohort')
    allrows=[];covered=[];timing_example=None
    for g,tr,ev in pop.folds():
        H.require(not ({r.group for r in tr}&{r.group for r in ev}) and all(r.group==g for r in ev),'Geometry leakage')
        model=FoldModel(tr,keys)
        for r in ev:
            H.require(L.features(r.inputs)[3]==r.group,'Evaluation geometry drift')
            strict,local,pred=model.query(dict(r.inputs));allrows.append({'case_hash':r.case_hash,'group':r.group,'strict_support':strict,'local_support':local})
            if pred is None:continue
            y=np.array([r.history.query(k).values[-1] for k in keys],float);H.require(np.isfinite(y).all(),'Nonfinite held-out target')
            covered.append((r,y,pred))
            if timing_example is None:timing_example=(model,dict(r.inputs))
    H.require(len(allrows)==len(pop.cases) and len({r['case_hash'] for r in allrows})==len(allrows),'Fold accounting drift')
    per=[];checks={m:Counter() for m in METHODS}
    if covered:
        y=np.array([v[1] for v in covered]);groups=[v[0].group for v in covered];ps={m:np.array([v[2][m] for v in covered]) for m in METHODS}
        for m in METHODS:
            for v in ps[m]:checks[m].update(violations(keys,v))
        for i,k in enumerate(keys):
            per.append({'region':k.region,'quantity':k.quantity,'statistic':k.statistic,'unit':H.UNITS[k.quantity],'metrics':{m:metrics(y[:,i],ps[m][:,i],groups) for m in METHODS}})
    # Count comparisons, never select a deployable method from these outer folds.
    summary={}
    for m in METHODS:
        vals=[r['metrics'][m]['group_balanced_nmae_percent'] for r in per];vals=[v for v in vals if v is not None]
        summary[m]={'median_group_balanced_nmae_percent_across_responses':float(np.median(vals)) if vals else None,'defined_response_metrics':len(vals),'beats_unscaled_mean_responses':sum(r['metrics'][m]['group_balanced_mae']<r['metrics']['category_mean']['group_balanced_mae'] for r in per),'constraint_diagnostics':dict(checks[m])}
    result={'schema':'threadrom.e3.multi_response_screening.v1','catalog_sha256':pop.catalog_sha256,'rows':len(allrows),'geometry_groups':len(pop.groups),'response_count':len(keys),'local_covered':len(covered),'strict_geometric_support_count':sum(r['strict_support'] in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') for r in allrows),'axis_extrapolation_count':sum(bool(r['local_support'].get('outside_axis_fields')) for r in allrows if 'reason' not in r['local_support']),'support_rows':allrows,'response_key_order':[{'region':k.region,'quantity':k.quantity,'statistic':k.statistic,'unit':H.UNITS[k.quantity]} for k in keys],'supported_fold_predictions':[{'case_hash':r.case_hash,'group':r.group,'truth':y.tolist(),'predictions':{m:p[m].tolist() for m in METHODS}} for r,y,p in covered],'method_summary':summary,'per_response':per,'policy':{'alpha':ALPHA,'local_ratio':L.PRIMARY,'friction_tolerance':L.FRICTION_TOL,'group_weight':'inverse within-training-group count','evaluation':'outer LOGO, fixed methods, common local exploratory support','scaling':'F / tensile stress area (bolt,nut) or annulus area (members); multiply by stack length for displacement; empirical strain scale, not a constitutive prediction','compact_features_exclude_bolt_length':True,'independent':False},'formal_training_authorized':False,'production_use_authorized':False,'promotion_authorized':False,'new_owner_case_used':False}
    return result,timing_example

def benchmark(example,count=100):
    if example is None:return None
    model,x=example;times=[]
    for _ in range(count):
        t=time.perf_counter_ns();_,_,p=model.query(x);times.append((time.perf_counter_ns()-t)/1e6);H.require(p is not None,'Benchmark support drift')
    return {'queries':count,'median_ms':float(np.median(times)),'p95_ms':float(np.percentile(times,95)),'max_ms':max(times),'scope':'loaded held-out fold; compact input and support checks, four candidate bundles; excludes startup, canonical gateway and rendering; exploratory only'}
