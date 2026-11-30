"""M7: immutable research model lineage, controlled challenger fit and paired regression review.
No new dataset admission, protected validation, solver launch or automatic model promotion.
Requires exact M6/M5O/M5N implementation and the existing owner-research baseline.
"""
from pathlib import Path
import argparse, hashlib, importlib.util, json, math, sys, tempfile

M6_NAME='threadrom_phase4_m6_expansion_planner_v1.py'
M6_SHA='5d78d3a7ce32a7a31bc5f16832dc9e3bc3d240bc63146d78e71e80f2ced38d23'
BASE='docs/phase4/M6_RESEARCH_BASELINE_MANIFEST_v1.json'
BASE_SHA='05a8902b09dbac153c6b36fcae9d929c845bfb08061ef52ca767c41fcf8d72a9'
PLAN='docs/phase4/M6_EXPANSION_DEMO_PLAN_v1.json'
PLAN_SHA='1058f622966ecdee303dd5b19ab661b88ade51088dff0383252549d1c907053e'
OUT='docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json'
CHALLENGER_ALPHA=0.1
TARGET='member_shortening_v1'

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def canonical(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(root,rel,h):
    need(type(rel) is str and type(h) is str and len(h)==64,'INVALID_PIN')
    p=(root/rel).resolve(strict=True)
    need(p.is_relative_to(root) and p.is_file() and digest(p)==h,'SOURCE_DRIFT: '+rel)
    return p

def load_module(p,h):
    need(p.is_file() and digest(p)==h,'MODULE_SHA_DRIFT')
    spec=importlib.util.spec_from_file_location('threadrom_m7_m6',p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def fit_alpha(n,rows,alpha):
    need(type(alpha) in (float,int) and math.isfinite(alpha) and alpha>0,'INVALID_ALPHA')
    old=n.ALPHA
    try:
        n.ALPHA=alpha
        m=n.fit(rows)
        need(m['alpha']==alpha,'ALPHA_BINDING_DRIFT')
        return m
    finally:n.ALPHA=old

def folds_for(n,rows,alpha):
    groups=sorted({r['g'] for r in rows});need(len(groups)>=4,'INSUFFICIENT_GROUPS')
    need(len({r['id'] for r in rows})==len(rows),'DUPLICATE_ROW')
    folds=[]
    for g in groups:
        tr=[r for r in rows if r['g']!=g];te=[r for r in rows if r['g']==g]
        need(not ({r['g'] for r in tr}&{r['g'] for r in te}),'GEOMETRY_LEAKAGE')
        folds.append((tr,te,fit_alpha(n,tr,alpha)))
    return folds

def comparison(n,base,candidate):
    """Paired regression review on a fixed evaluation population. Never promotion authority."""
    def index(rows):
        m={r['id']:r for r in rows};need(len(m)==len(rows),'DUPLICATE_EVALUATION_ROW');return m
    a=index(base);b=index(candidate);need(a.keys()==b.keys() and len(a)>0,'EVALUATION_POPULATION_DRIFT')
    for i in a:
        need(a[i]['g']==b[i]['g'] and a[i]['y']==b[i]['y'],'EVALUATION_TRUTH_DRIFT')
    def covered(r):
        p=r['pred']['physics_ridge'];need(p is None or (type(p) in (int,float) and math.isfinite(p) and p>0),'INVALID_PREDICTION')
        return p is not None
    ac={i for i in a if covered(a[i])};bc={i for i in b if covered(b[i])};common=sorted(ac&bc)
    am=n.metrics([a[i] for i in common],'physics_ridge');bm=n.metrics([b[i] for i in common],'physics_ridge')
    groups=len({a[i]['g'] for i in common})
    reasons=[]
    if ac-bc:reasons.append('BASELINE_COVERAGE_LOST')
    if groups<4:reasons.append('INSUFFICIENT_COMMON_GEOMETRY_GROUPS')
    for k in ('mae_mm','rmse_mm','group_balanced_mae_mm','max_absolute_relative_error_percent'):
        if am[k] is None or bm[k] is None:reasons.append('MISSING_METRIC_'+k)
        elif bm[k]>am[k]+max(1e-14,abs(am[k])*1e-10):reasons.append('REGRESSION_'+k)
    return {'evaluation_rows':len(a),'baseline_covered':len(ac),'candidate_covered':len(bc),'common_covered':len(common),'common_geometry_groups':groups,'lost_baseline_coverage':len(ac-bc),'new_coverage':len(bc-ac),'baseline_common_metrics':am,'candidate_common_metrics':bm,'review_reasons':reasons,'review_disposition':'NO_OBSERVED_REGRESSION_ON_REUSED_BENCHMARK' if not reasons else 'RETAIN_BASELINE_REGRESSION_OR_INSUFFICIENT_EVIDENCE','promotion_authorized':False}

def build(root,approved):
    need(approved,'EXPLICIT_OWNER_CHALLENGER_AUTHORIZATION_REQUIRED');root=root.resolve(strict=True)
    m6=load_module(pin(root,'scripts/'+M6_NAME,M6_SHA),M6_SHA)
    o,n=m6.module(root)
    manifest=json.loads(pin(root,BASE,BASE_SHA).read_bytes());plan=json.loads(pin(root,PLAN,PLAN_SHA).read_bytes())
    pins=dict(n.PINS)|{n.FIT_PATH:n.FIT_HASH,n.GATE_OUT:n.M5M_HASH,n.N_OUT:o.N_SHA,'scripts/'+m6.O_NAME:m6.O_SHA,'scripts/'+o.N_SCRIPT:o.N_SCRIPT_SHA}
    need(manifest=={'schema':'threadrom.phase4.m6.research_baseline_manifest.v1','version':'research-member-shortening-m5l-v1','status':'FROZEN_RESEARCH_BASELINE_NOT_DEPLOYABLE','dependencies':pins,'fitting_observations':20,'geometry_groups':16,'auxiliary_diagnostic_observations':14,'unresolved_targets':1,'retraining':'NOT_EXECUTED','promotion':'NOT_AUTHORIZED','raw_artifacts_archived':False},'BASELINE_MANIFEST_DRIFT')
    need(plan['baseline_sha256']==BASE_SHA and plan['status']=='RESEARCH_PLANNING_ONLY' and len(plan['requests'])==7 and all(v is False for v in plan['governance'].values()),'EXPANSION_PLAN_DRIFT')
    # Hash-only checks before the case-bound oracle clears access to labels.
    for rel,h in pins.items():pin(root,rel,h)
    model,anchors,evaluate,example=o.authorize_and_load(root,n,True)
    atlas,snap,obs,rows=n.verified_population(root,True)
    frozen=json.loads(pin(root,n.FIT_PATH,n.FIT_HASH).read_bytes());ex=frozen['experiment']
    need(n.equivalent(ex,n.experiment(rows)) and n.equivalent(model,ex['exploratory_full_population_fit']),'BASELINE_FIT_REPLAY_DRIFT')
    need(len(rows)==20 and len({r['g'] for r in rows})==16 and n.ALPHA==1.0,'BASELINE_POPULATION_OR_ALPHA_DRIFT')
    inputs={r['case_hash']:n.compact(r['engineering_inputs']) for r in obs['rows'] if r['case_hash'] in {v['id'] for v in rows}}
    need([inputs[r['id']] for r in rows]==anchors,'BASELINE_ANCHOR_DRIFT')
    old=json.loads(pin(root,n.N_OUT,o.N_SHA).read_bytes())
    baseline=n.score(rows,inputs,folds_for(n,rows,1.0),evaluate)
    need(n.equivalent(baseline,old['grouped_experiment']),'BASELINE_SUPPORT_REPLAY_DRIFT')
    print('PASS: M6 lineage, 20-row fit and M5N grouped benchmark replayed')
    candidate=n.score(rows,inputs,folds_for(n,rows,CHALLENGER_ALPHA),evaluate)
    cmodel=fit_alpha(n,rows,CHALLENGER_ALPHA)
    need(n.ALPHA==1.0,'BASELINE_CONFIGURATION_MUTATED')
    review={t:comparison(n,baseline[t]['records'],candidate[t]['records']) for t in baseline}
    primary=review[str(n.PRIMARY)]
    # No policy selection from this reused benchmark; active pointer stays frozen.
    dataset={'source_sha256':n.PINS[n.OBS],'rows':len(rows),'geometry_groups':len({r['g'] for r in rows}),'ordered_training_case_hashes':[r['id'] for r in rows],'selection':'M5L stronger-evidence selection only; 14 calibration-only and one unresolved excluded'}
    candidate_content={'parent_manifest_sha256':BASE_SHA,'dataset_sha256':sha(canonical(dataset)),'target':TARGET,'alpha':CHALLENGER_ALPHA,'model':cmodel,'support_policy':'M5N unchanged; primary 1.20; local extrapolation possible','code_sha256':digest(Path(__file__).resolve())}
    identity=sha(canonical(candidate_content))
    record={'schema':'threadrom.phase4.m7.research_model_lifecycle.v1','status':'RESEARCH_CHALLENGER_EVALUATED_NOT_PROMOTED','active_research_version':manifest['version'],'active_research_manifest_sha256':BASE_SHA,'rollback_reference':{'version':manifest['version'],'manifest_sha256':BASE_SHA,'fit_sha256':n.FIT_HASH,'strict_gateway_sha256':n.M5M_HASH},'dataset':dataset,'dataset_sha256':sha(canonical(dataset)),'candidate_id':identity,'candidate':candidate_content,'benchmark':{'type':'REUSED_LEAVE_ONE_GEOMETRY_GROUP_OUT','independent':False,'primary_ratio':n.PRIMARY,'comparisons':review,'candidate_scores':{t:{k:v for k,v in s.items() if k!='records'} for t,s in candidate.items()},'primary_review_disposition':primary['review_disposition']},'growth':{'new_observations_admitted':0,'status':'NEW_EVIDENCE_INGRESS_NOT_AUTHORIZED','future_requirement':'case-bound qualified observations and a frozen new-data evaluation protocol'},'governance':{'solver_launch_authorized':False,'formal_admission_authorized':False,'protected_validation_access_authorized':False,'production_use_authorized':False,'promotion_authorized':False,'active_pointer_changed':False}}
    # Re-verify exact baseline dependencies before persisting a separate record.
    for rel,h in pins.items():pin(root,rel,h)
    pin(root,BASE,BASE_SHA);pin(root,PLAN,PLAN_SHA)
    m6.immutable(root,OUT,record)
    print('BASELINE ACTIVE:',manifest['version']);print('CANDIDATE:',identity);print('PRIMARY PAIRED REVIEW:',json.dumps(primary,sort_keys=True,allow_nan=False))
    print('NO NEW DATA / NO SOLVER / NO FORMAL ADMISSION / NO BLIND EVALUATION / NO PROMOTION')

def test():
    m6=load_module(Path(__file__).resolve().with_name(M6_NAME),M6_SHA)
    m6.test()
    # Load exact neighboring M5N via M5O; no live repo or labels.
    import importlib.util
    p=Path(__file__).resolve().with_name(m6.O_NAME);need(digest(p)==m6.O_SHA,'M5O_TEST_SOURCE_DRIFT')
    spec=importlib.util.spec_from_file_location('m7_fixture_m5o',p);o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o);n=o.module()
    rows=[];inputs={}
    x=dict(zip(n.CATS,['M10x1.5','steel','steel','member_steel','member_steel']));x.update(dict(zip(n.NUMS,[5,7,30,11,.12,.12,.12,.12,10000,0])))
    for i in range(8):
        a=dict(x,head_member_thickness_mm=5+i*.1,target_preload_n=10000+i*10);q,z,c,g=n.features(a);rid=str(i);rows.append({'id':rid,'q':q,'z':z,'c':c,'g':g,'y':q*(2e-6+1e-7*z[0])});inputs[rid]=a
    ev=lambda x:'PASS';a=n.score(rows,inputs,folds_for(n,rows,1.0),ev);b=n.score(rows,inputs,folds_for(n,rows,CHALLENGER_ALPHA),ev)
    need(n.ALPHA==1.0 and b==n.score(rows,inputs,folds_for(n,rows,CHALLENGER_ALPHA),ev),'DETERMINISM_OR_ALPHA_RESTORE')
    rr=a['1.2']['records'];same=comparison(n,rr,rr);need(same['review_disposition']=='NO_OBSERVED_REGRESSION_ON_REUSED_BENCHMARK' and not same['promotion_authorized'],'IDENTICAL_REVIEW')
    import copy
    bad=copy.deepcopy(rr);bad[0]['pred']['physics_ridge']=None
    need('BASELINE_COVERAGE_LOST' in comparison(n,rr,bad)['review_reasons'],'COVERAGE_GAMING')
    worse=copy.deepcopy(rr)
    for r in worse:r['pred']['physics_ridge']=r['y']*10
    need('REGRESSION_mae_mm' in comparison(n,rr,worse)['review_reasons'],'REGRESSION_NOT_REJECTED')
    for invalid in (rr[:-1],rr+[rr[0]], [dict(r,y=r['y']*2) for r in rr]):
        try:comparison(n,rr,invalid)
        except RuntimeError:pass
        else:raise AssertionError('benchmark identity or truth drift accepted')
    try:build(Path('.'),False)
    except RuntimeError as e:need(str(e)=='EXPLICIT_OWNER_CHALLENGER_AUTHORIZATION_REQUIRED','AUTH_TEST')
    else:raise AssertionError('authorization bypass')
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();m6.immutable(root,'test.json',same);m6.immutable(root,'test.json',same)
        try:m6.immutable(root,'test.json',{})
        except RuntimeError:pass
        else:raise AssertionError('overwrite allowed')
    print('PASS: deterministic challenger refit, alpha restoration, paired coverage and regression gates, evaluation identity/truth checks, no promotion, immutable output, explicit authorization')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--owner-authorizes-research-challenger',action='store_true');a=p.parse_args()
    try:
        if a.self_test:test()
        else:need(a.root is not None,'ROOT_REQUIRED');build(a.root,a.owner_authorizes_research_challenger)
    except (RuntimeError,ValueError,TypeError,KeyError,OSError) as exc:print('STOP:',exc,file=sys.stderr);sys.exit(1)
