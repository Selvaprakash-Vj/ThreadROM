"""Nested grouped research selection with family-wise physical guards.
No deployment authority; no modification to the screened model implementation.
"""
from collections import Counter
import time
import numpy as np
from threadrom import engineering_response_screening as S
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_learning as L

KEYS=S.KEYS
FAMILIES=tuple((r,q) for r in H.REGIONS for q in sorted(H.UNITS))
INDICES={f:tuple(KEYS.index(H.ResponseKey(*f,s)) for s in H.STATISTICS) for f in FAMILIES}
# Fixed prior ordering for exact score ties. No tuning on outer evaluation labels.
ORDER=('scaled_category_mean','scaled_nearest','category_mean','scaled_ridge')
DEFAULT=ORDER[0]
MIN_INNER_GROUPS=3

def valid(f,values):
    a=np.asarray(values,dtype=float)
    if a.shape!=(4,) or not np.isfinite(a).all():return False
    lo,mean,p95,hi=a
    # No assumption that mean is less than P95.
    tol=1e-12*max(1.,abs(lo),abs(hi))
    if not (lo<=hi and lo-tol<=mean<=hi+tol and lo-tol<=p95<=hi+tol):return False
    return not (f[1] in ('von_mises_stress_mpa','displacement_magnitude_mm') and lo<0)

def guarded(f,pred,method):
    ix=list(INDICES[f]);v=pred[method][ix]
    if valid(f,v):return v,method
    # Use a complete family from the fixed scaled-mean baseline; no clipping or sorting.
    v=pred[DEFAULT][ix]
    H.require(valid(f,v),'No physically ordered fallback for '+str(f))
    return v,DEFAULT

def truth(r):
    y=np.array([r.history.query(k).values[-1] for k in KEYS],float)
    H.require(np.isfinite(y).all() and all(valid(f,y[list(INDICES[f])]) for f in FAMILIES),'Inconsistent source response family')
    return y

def choose(train):
    """All selection labels come from inner held-out groups of the outer training set."""
    train=tuple(sorted(train,key=lambda r:r.case_hash));groups=sorted({r.group for r in train})
    H.require(len(groups)>=4,'Insufficient nested training geometry groups')
    records=[]
    for g in groups:
        inner=tuple(r for r in train if r.group!=g);held=tuple(r for r in train if r.group==g)
        H.require(not ({r.group for r in inner}&{r.group for r in held}),'Inner geometry leakage')
        model=S.FoldModel(inner,KEYS)
        for r in held:
            H.require(L.features(r.inputs)[3]==r.group,'Inner identity drift')
            _,_,p=model.query(dict(r.inputs))
            if p is not None:records.append((r.group,truth(r),p))
    count=len({r[0] for r in records});selected={};scores={}
    for f in FAMILIES:
        ix=list(INDICES[f]);vals={}
        if count>=MIN_INNER_GROUPS:
            g=[r[0] for r in records];y=np.array([r[1][ix] for r in records]);w=S.weights(g)
            den=np.average(np.abs(y),axis=0,weights=w);usable=den>0
            # A zero truth scale has no normalized score. Reject nonzero predicted error on such columns.
            for m in ORDER:
                p=np.array([guarded(f,r[2],m)[0] for r in records]);mae=np.average(np.abs(p-y),axis=0,weights=w)
                vals[m]=float(np.mean(mae[usable]/den[usable])) if usable.any() and not np.any(mae[~usable]>0) else None
        possible=[m for m in ORDER if vals.get(m) is not None]
        selected[f]=min(possible,key=lambda m:(vals[m],ORDER.index(m))) if possible else DEFAULT
        scores[f]=vals
    return selected,scores,{'inner_covered_rows':len(records),'inner_covered_groups':count,'inner_total_groups':len(groups)}

class SelectedModel:
    def __init__(self,train):
        self.selection,self.scores,self.selection_scope=choose(train)
        self.base=S.FoldModel(train,KEYS)
    def query(self,x):
        strict,local,p=self.base.query(x)
        if p is None:return strict,local,None,None,0
        result=np.empty(len(KEYS));fallbacks=0
        for f in FAMILIES:
            v,used=guarded(f,p,self.selection[f]);result[list(INDICES[f])]=v
            fallbacks+=used!=self.selection[f]
        H.require(S.violations(KEYS,result)=={'unordered_statistic_sets':0,'negative_nonnegative_statistics':0},'Selected bundle constraint violation')
        return strict,local,result,p,fallbacks

def review(pop):
    H.require(len(pop.groups)>=5 and len({r.case_hash for r in pop.cases})==len(pop.cases),'Invalid population')
    rows=[];folds=[];covered=[];example=None
    for g,tr,ev in pop.folds():
        H.require(g not in {r.group for r in tr} and all(r.group==g for r in ev),'Outer leakage')
        model=SelectedModel(tr)
        folds.append({'outer_group':g,'training_groups':sorted({r.group for r in tr}),**model.selection_scope,'family_selection':[{'region':f[0],'quantity':f[1],'method':model.selection[f],'inner_scores':model.scores[f]} for f in FAMILIES]})
        for r in ev:
            H.require(L.features(r.inputs)[3]==r.group,'Outer identity drift')
            strict,local,v,p,n=model.query(dict(r.inputs));rows.append({'case_hash':r.case_hash,'group':g,'strict_support':strict,'local_support':local,'fallback_families':n})
            if v is not None:
                covered.append({'case_hash':r.case_hash,'group':g,'truth':truth(r).tolist(),'predictions':{**{m:a.tolist() for m,a in p.items()},'nested_guarded':v.tolist()}})
                if example is None:example=(model,dict(r.inputs))
    H.require(len(rows)==len(pop.cases) and len({r['case_hash'] for r in rows})==len(rows),'Outer accounting drift')
    methods=(*S.METHODS,'nested_guarded');per=[];summary={}
    if covered:
        y=np.array([r['truth'] for r in covered]);groups=[r['group'] for r in covered];ps={m:np.array([r['predictions'][m] for r in covered]) for m in methods}
        for i,k in enumerate(KEYS):per.append({'region':k.region,'quantity':k.quantity,'statistic':k.statistic,'unit':H.UNITS[k.quantity],'metrics':{m:S.metrics(y[:,i],ps[m][:,i],groups) for m in methods}})
        for m in methods:
            vals=[r['metrics'][m]['group_balanced_nmae_percent'] for r in per];vals=[v for v in vals if v is not None];diag=Counter()
            for v in ps[m]:diag.update(S.violations(KEYS,v))
            summary[m]={'median_group_balanced_nmae_percent':float(np.median(vals)) if vals else None,'defined_response_metrics':len(vals),'constraint_diagnostics':dict(diag),'beats_scaled_mean_responses':sum(r['metrics'][m]['group_balanced_mae']<r['metrics'][DEFAULT]['group_balanced_mae'] for r in per)}
    return {'schema':'threadrom.e3.nested_response_selection.v1','catalog_sha256':pop.catalog_sha256,'rows':len(rows),'geometry_groups':len(pop.groups),'local_covered':len(covered),'strict_covered':sum(r['strict_support'] in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') for r in rows),'axis_extrapolation_count':sum(bool(r['local_support'].get('outside_axis_fields')) for r in rows if 'reason' not in r['local_support']),'fallback_family_count':sum(r['fallback_families'] for r in rows),'selection_counts':dict(Counter(f['method'] for fold in folds for f in fold['family_selection'])),'folds':folds,'support_rows':rows,'predictions':covered,'per_response':per,'method_summary':summary,'policy':{'selection':'nested LOGO per region and quantity, mean of defined group-balanced inner NMAEs for four statistics','minimum_inner_covered_groups':MIN_INNER_GROUPS,'default':DEFAULT,'fallback':'complete scaled mean family; reject if invalid','independent':False,'compact_features_exclude_bolt_length':True},'formal_training_authorized':False,'production_use_authorized':False,'promotion_authorized':False,'new_owner_case_used':False},example

def benchmark(example,count=100):
    if example is None:return None
    m,x=example;times=[]
    for _ in range(count):
        t=time.perf_counter_ns();_,_,v,_,_=m.query(x);times.append((time.perf_counter_ns()-t)/1e6);H.require(v is not None,'Benchmark drift')
    return {'queries':count,'median_ms':float(np.median(times)),'p95_ms':float(np.percentile(times,95)),'max_ms':max(times),'scope':'loaded outer fold, compact input, four model computations, family selection and guard; no full gateway or rendering'}
