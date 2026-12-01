"""Pure member-shortening learning math and a synthetic-only growth demonstration.

The numeric formulation is extracted from frozen M5L/M5N (parity tested).
No repository, registry, candidate manifest, FEM response or protected policy loader.
Numeric functions confer no data admission or deployment authority. The only
orchestrated entry point generates its own synthetic observations. A future real
release must enter via the independently approved DA01–DA12 ingress.
"""
from collections import defaultdict, Counter
import hashlib
import json
import math

CATS=('thread_designation','bolt_material_id','nut_material_id','head_member_material_id','nut_member_material_id')
GEOM=('head_member_thickness_mm','nut_member_thickness_mm','member_outer_diameter_mm','member_clearance_hole_diameter_mm')
FRIC=('thread_friction_coefficient','head_bearing_friction_coefficient','nut_bearing_friction_coefficient','member_interface_friction_coefficient')
NUMS=GEOM+FRIC+('target_preload_n','external_axial_load_n')
FIELDS=CATS+NUMS
POS=GEOM+('target_preload_n',)
RATIOS=(1.10,1.20,1.30)
FRICTION_TOL=0.02
PRIMARY=1.20
RIDGES=(0.1,1.0)

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def finite(x): return type(x) in (float,int) and math.isfinite(x)

def canonical(x): return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def sha(b): return hashlib.sha256(b).hexdigest()

def mean(x):return math.fsum(x)/len(x)

def features(x):
    need(all(type(x[k]) is str and x[k].strip()==x[k] and x[k] for k in CATS),'INVALID_CATEGORICAL_FEATURE')
    need(all(finite(x[k]) for k in NUMS),'INVALID_NUMERIC_FEATURE')
    h,n,d,c=(float(x[k]) for k in GEOM); f=float(x['target_preload_n'])
    need(h>0 and n>0 and d>c>0 and f>0 and x['external_axial_load_n']==0 and all(0<=x[k]<=1 for k in FRIC),'OUTSIDE_EXPLORATORY_PHYSICS_SCOPE')
    area=math.pi*(d*d-c*c)/4
    q=f*(h+n)/area
    z=[math.log((h+n)/d),c/d,(h-n)/(h+n)] + [float(x[k]) for k in FRIC]
    need(finite(q) and q>0 and all(finite(v) for v in z),'INVALID_DERIVED_FEATURE')
    # Conservative geometry grouping: no material, load or friction in group key.
    # Significant-digit rounding makes numerically equivalent geometry stay together.
    g=sha(canonical([x['thread_designation']]+[format(float(x[k]),'.9g') for k in GEOM]))
    return q,z,tuple(x[k] for k in CATS),g

def solve(a,b):
    # Pivoted Gaussian elimination for small regularized normal equations.
    m=[list(x)+[v] for x,v in zip(a,b)]; n=len(b)
    for i in range(n):
        p=max(range(i,n),key=lambda j:abs(m[j][i]));m[i],m[p]=m[p],m[i]
        v=m[i][i];need(abs(v)>1e-14,'SINGULAR_FIT');m[i]=[x/v for x in m[i]]
        for j in range(n):
            if j!=i:
                k=m[j][i];m[j]=[x-k*y for x,y in zip(m[j],m[i])]
    return [r[-1] for r in m]

def fit(rows, alpha):
    need(finite(alpha) and 0 < alpha <= 1000, "INVALID_ALPHA")
    need(len(rows)>=5 and len({r['g'] for r in rows})>=3,'INSUFFICIENT_TRAINING_GROUPS')
    ys=[r['y']/r['q'] for r in rows]; centers=[mean([r['z'][i] for r in rows]) for i in range(len(rows[0]['z']))]
    scale=[math.sqrt(mean([(r['z'][i]-v)**2 for r in rows])) for i,v in enumerate(centers)]
    active=[i for i,v in enumerate(scale) if v>1e-12]
    vocab=[sorted({r['c'][i] for r in rows}) for i in range(len(CATS))]
    model={'mean_mm':mean([r['y'] for r in rows]),'effective_compliance':mean(ys),'centers':centers,'scales':scale,'active':active,'vocab':vocab,'alpha':alpha}
    X=[design(model,r) for r in rows]; n=len(X[0]);
    A=[[math.fsum(x[i]*x[j] for x in X)+(alpha if i==j and i!=0 else 0) for j in range(n)] for i in range(n)]
    B=[math.fsum(x[i]*y for x,y in zip(X,ys)) for i in range(n)]
    model['coef']=solve(A,B);need(all(finite(v) for v in model['coef']),'NONFINITE_COEFFICIENT');return model

def design(m,r):
    return [1.0]+[(r['z'][i]-m['centers'][i])/m['scales'][i] for i in m['active']]+[float(r['c'][i]==v) for i,values in enumerate(m['vocab']) for v in values[1:]]

def predict(m,r):
    support=all(v in m['vocab'][i] for i,v in enumerate(r['c']))
    # Novel categorical levels abstain, rather than silently using baseline coding.
    ridge=r['q']*math.fsum(a*b for a,b in zip(m['coef'],design(m,r))) if support else None
    p={'mean_baseline':m['mean_mm'],'annular_compliance_baseline':r['q']*m['effective_compliance'],'physics_ridge':ridge}
    need(all(v is None or finite(v) for v in p.values()),'NONFINITE_PREDICTION');return p

def metrics(records,model,common=False):
    chosen=[r for r in records if r['pred'][model] is not None and (not common or r['pred']['physics_ridge'] is not None)]
    if not chosen:return {'n':0,'mae_mm':None,'rmse_mm':None,'median_absolute_relative_error_percent':None,'max_absolute_relative_error_percent':None,'group_balanced_mae_mm':None}
    errors=[abs(r['pred'][model]-r['y']) for r in chosen]; rel=sorted(100*e/abs(r['y']) for e,r in zip(errors,chosen)); k=len(rel); gs=defaultdict(list)
    for e,r in zip(errors,chosen):gs[r['g']].append(e)
    return {'n':k,'mae_mm':mean(errors),'rmse_mm':math.sqrt(mean([x*x for x in errors])),'median_absolute_relative_error_percent':(rel[(k-1)//2]+rel[k//2])/2,'max_absolute_relative_error_percent':max(rel),'group_balanced_mae_mm':mean([mean(x) for x in gs.values()])}

def support(x,anchors):
    # Closed union of observed pairwise segments in original physical space,
    # restricted to identical joint categorical tuple. No box extrapolation.
    features(x)
    same=[a for a in anchors if all(a[k]==x[k] for k in CATS)]
    if not same:return 'UNOBSERVED_CATEGORY_COMBINATION'
    scale=[max(1.,abs(float(x[k])),*(abs(float(a[k])) for a in same)) for k in NUMS]
    def v(a):return [float(a[k])/s for k,s in zip(NUMS,scale)]
    p=v(x); vv=[v(a) for a in same]; tol=1e-10
    for a in vv:
        if max(abs(i-j) for i,j in zip(p,a))<=tol:return 'OBSERVED_INPUT'
    for i,a in enumerate(vv):
        for b in vv[i+1:]:
            d=[j-k for j,k in zip(b,a)]; den=math.fsum(t*t for t in d)
            if den<=tol*tol:continue
            t=math.fsum((j-k)*l for j,k,l in zip(p,a,d))/den
            if 0<=t<=1 and max(abs(j-(k+t*l)) for j,k,l in zip(p,a,d))<=tol:return 'PAIRWISE_INTERPOLATION'
    return 'OUTSIDE_OBSERVED_SEGMENTS'

def local_geometry_support(x,anchors,ratio):
    """One same-category anchor must satisfy every bound; no box mixing.
    Ratio is symmetric: max(x/a,a/x). Friction tolerance is absolute.
    Proximity is NOT proof of interpolation or numerical accuracy.
    """
    features(x);need(ratio in RATIOS,'UNDECLARED_PROXIMITY_TIER')
    same=[a for a in anchors if all(a[k]==x[k] for k in CATS)]
    if not same:return {'reason':'UNOBSERVED_CATEGORY_COMBINATION'}
    def gap(a):
        d=max(max(float(x[k])/float(a[k]),float(a[k])/float(x[k])) for k in POS)
        f=max(abs(float(x[k])-float(a[k])) for k in FRIC)
        return d,f
    pairs=[gap(a) for a in same]
    feasible=[(d,f) for d,f in pairs if f<=FRICTION_TOL+1e-12]
    if not feasible:return {'reason':'FRICTION_PROXIMITY_EXCEEDED'}
    d,f=min(feasible)
    if d>ratio+1e-12:return {'reason':'GEOMETRY_OR_LOAD_PROXIMITY_EXCEEDED','nearest_ratio':d}
    # Full numeric range of category-specific training anchors, not a convex hull.
    outside=[k for k in NUMS if float(x[k])<min(float(a[k]) for a in same)-1e-10*max(1.,abs(float(x[k]))) or float(x[k])>max(float(a[k]) for a in same)+1e-10*max(1.,abs(float(x[k])))]
    exact=support(x,anchors)
    label=exact if exact in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') else ('LOCAL_RANGE_EXTRAPOLATION' if outside else 'LOCAL_WITHIN_AXIS_RANGES_NOT_PROVEN_INTERPOLATION')
    return {'support':label,'nearest_ratio':d,'nearest_friction_difference':f,'outside_axis_fields':outside}


def _rows(records):
    """Numerical conversion, not an authority check; internal synthetic orchestration only."""
    need(isinstance(records, (list, tuple)) and bool(records), 'EMPTY_POPULATION')
    result=[]
    for r in records:
        need(type(r) is dict and set(r)=={'id','inputs','target_mm'}, 'INVALID_ROW_SCHEMA')
        need(type(r['id']) is str and bool(r['id']) and r['id']==r['id'].strip(), 'INVALID_ROW_ID')
        x=r['inputs']; y=r['target_mm']
        need(type(x) is dict and set(x)==set(FIELDS), 'INVALID_INPUT_SCHEMA')
        need(finite(y) and y!=0, 'INVALID_TARGET')
        q,z,c,g=features(x)
        result.append(dict(id=r['id'],q=q,z=z,c=c,g=g,y=float(y),inputs=dict(x)))
    need(len({r['id'] for r in result})==len(result), 'DUPLICATE_ROW')
    return sorted(result,key=lambda r:r['id'])


def _disjoint(train,evaluation):
    need(not ({r['id'] for r in train}&{r['id'] for r in evaluation}), 'ROW_LEAKAGE')
    need(not ({r['g'] for r in train}&{r['g'] for r in evaluation}), 'GEOMETRY_LEAKAGE')


def _score(train,evaluation,model):
    _disjoint(train,evaluation)
    anchors=[r['inputs'] for r in train]
    result=[]
    for r in evaluation:
        s=local_geometry_support(r['inputs'],anchors,PRIMARY)
        reason=s.get('reason')
        pred=None
        if not reason:
            pred=predict(model,r)['physics_ridge']
            if pred is None or pred<=0:
                reason='UNSUPPORTED_OR_NONPOSITIVE_PREDICTION'; pred=None
        result.append({'id':r['id'],'g':r['g'],'y':r['y'],
                       'pred':{'physics_ridge':pred},'reason':reason,
                       'outside_axis_fields':s.get('outside_axis_fields',[])})
    return result


def _coverage(records):
    return {r['id'] for r in records if r['pred']['physics_ridge'] is not None}


def _summary(records):
    covered=_coverage(records)
    return {'rows':len(records),'covered':len(covered),
            'covered_geometry_groups':len({r['g'] for r in records if r['id'] in covered}),
            'metrics':metrics(records,'physics_ridge'),
            'abstentions':dict(Counter(r['reason'] for r in records if r['reason'])),
            'axis_extrapolation_count':sum(bool(r['outside_axis_fields']) for r in records if r['id'] in covered)}


def _select_alpha(train):
    """Select only on training-side LOGO; reject non-comparable coverage."""
    groups=sorted({r['g'] for r in train})
    need(len(groups)>=4, 'INSUFFICIENT_SELECTION_GROUPS')
    scored={}
    for alpha in RIDGES:
        records=[]
        for g in groups:
            a=[r for r in train if r['g']!=g]; b=[r for r in train if r['g']==g]
            records.extend(_score(a,b,fit(a,alpha)))
        scored[alpha]=records
    coverage=[_coverage(scored[a]) for a in RIDGES]
    need(all(c==coverage[0] for c in coverage), 'SELECTION_COVERAGE_NOT_COMPARABLE')
    need(len({r['g'] for r in scored[RIDGES[0]] if r['id'] in coverage[0]})>=4,
         'INSUFFICIENT_SELECTION_SUPPORT')
    summaries={str(a):_summary(scored[a]) for a in RIDGES}
    winner=min(RIDGES,key=lambda a:(summaries[str(a)]['metrics']['group_balanced_mae_mm'],a))
    return winner,summaries


def _compare(base,candidate):
    """Paired same-truth evaluation; never a promotion decision."""
    a={r['id']:r for r in base}; b={r['id']:r for r in candidate}
    need(len(a)==len(base) and len(b)==len(candidate) and a.keys()==b.keys() and bool(a), 'EVALUATION_IDENTITY_DRIFT')
    need(all(a[k]['g']==b[k]['g'] and a[k]['y']==b[k]['y'] for k in a),'EVALUATION_TRUTH_DRIFT')
    for r in base+candidate:
        p=r['pred']['physics_ridge']
        need(p is None or (finite(p) and p>0), 'INVALID_PAIRED_PREDICTION')
    ac,bc=_coverage(base),_coverage(candidate); common=sorted(ac&bc)
    am=metrics([a[k] for k in common],'physics_ridge')
    bm=metrics([b[k] for k in common],'physics_ridge')
    groups=len({a[k]['g'] for k in common}); reasons=[]
    if ac-bc: reasons.append('BASELINE_COVERAGE_LOST')
    if groups<4: reasons.append('INSUFFICIENT_COMMON_GROUPS')
    for k in ('mae_mm','rmse_mm','group_balanced_mae_mm','max_absolute_relative_error_percent'):
        if am[k] is None or bm[k] is None: reasons.append('MISSING_METRIC_'+k)
        elif bm[k]>am[k]+max(1e-14,abs(am[k])*1e-10): reasons.append('REGRESSION_'+k)
    if not reasons and not (bm['group_balanced_mae_mm']<am['group_balanced_mae_mm']-max(1e-14,abs(am['group_balanced_mae_mm'])*1e-10) or bc-ac):
        reasons.append('NO_MEASURABLE_IMPROVEMENT')
    return {'baseline':_summary(base),'candidate':_summary(candidate),'common_rows':len(common),
            'common_groups':groups,'lost_coverage':len(ac-bc),'new_coverage':len(bc-ac),
            'baseline_common_metrics':am,'candidate_common_metrics':bm,'reasons':reasons,
            'disposition':'SYNTHETIC_IMPROVEMENT_OBSERVED' if not reasons else 'RETAIN_SYNTHETIC_BASELINE',
            'promotion_authorized':False}


def _population_sha(rows):
    return sha(canonical([{'id':r['id'],'inputs':r['inputs'],'target_mm':r['y']} for r in rows]))


def _growth(base_records, grown_records, evaluation_records):
    """Internal math-only lifecycle; deliberately has no real-data ingress."""
    base, grown, evaluation=map(_rows,(base_records,grown_records,evaluation_records))
    old={r['id']:r for r in base}; new={r['id']:r for r in grown}
    need(old.keys()<new.keys() and all(new[k]==v for k,v in old.items()),'NOT_APPEND_ONLY_GROWTH')
    _disjoint(grown,evaluation)
    parent=fit(base,1.0)
    alpha,selection=_select_alpha(grown)
    candidate=fit(grown,alpha)
    # Fixed evaluation is not consulted by fitting or ridge selection.
    comparison=_compare(_score(base,evaluation,parent),_score(grown,evaluation,candidate))
    policy={'ridge_grid':list(RIDGES),'selection':'training_side_LOGO_group_balanced_MAE',
            'local_ratio':PRIMARY,'friction_tolerance':FRICTION_TOL,
            'evaluation':'fixed_disjoint_geometry_groups','grouping':'M5L_9sig_v1',
            'minimum_common_groups':4,'algorithm':'M5L_physics_ridge_M5N_local_support_parameterized_v1','scope':'SYNTHETIC_MATH_ONLY_NO_DA10_CERTIFICATION'}
    policy_sha=sha(canonical(policy))
    def artifact(rows,model,parent_id):
        content={'schema':'threadrom.synthetic_growth_model.v1','dataset_sha256':_population_sha(rows),
                 'row_count':len(rows),'group_count':len({r['g'] for r in rows}),
                 'parent_model_sha256':parent_id,'policy_sha256':policy_sha,
                 'model':model,'anchors':[r['inputs'] for r in rows],
                 'deployable':False}
        return {'model_sha256':sha(canonical(content)),'content':content}
    parent_artifact=artifact(base,parent,None)
    candidate_artifact=artifact(grown,candidate,parent_artifact['model_sha256'])
    return {'status':'SYNTHETIC_GROWTH_EVALUATED_NOT_PROMOTED','policy':policy,'policy_sha256':policy_sha,
            'parent':parent_artifact,'candidate':candidate_artifact,
            'evaluation_sha256':_population_sha(evaluation),'selection':selection,'comparison':comparison,
            'added_rows':len(grown)-len(base),'added_groups':len({r['g'] for r in grown}-{r['g'] for r in base}),
            'real_fem_training_authorized':False,'dataset_admission_authorized':False,
            'promotion_authorized':False,'active_pointer_changed':False}


def _fixture_rows(indices):
    result=[]
    for i in indices:
        for j in range(2):
            x=dict(zip(CATS,('synthetic_thread','synthetic_bolt','synthetic_nut','synthetic_member','synthetic_member')))
            x.update(dict(zip(NUMS,(5+i*.12,7+i*.035,30+i*.16,11+i*.025,.12,.12,.12,.12,10000+200*j,0))))
            q,z,_,_=features(x)
            # Known deterministic synthetic compliance law, not FEM data.
            y=q*(2e-6+3e-7*z[0]+2e-7*z[1]+1e-7*z[2])
            result.append({'id':f'synthetic-{i}-{j}','inputs':x,'target_mm':y})
    return result


def run_synthetic_growth_demo():
    """No inputs accepted. No private data reads, no artifact writes."""
    base=_fixture_rows(range(0,16,2))
    grown=_fixture_rows(range(0,24,2))
    evaluation=_fixture_rows((3,7,11,15))
    return _growth(base,grown,evaluation)
