"""M5O: query existing frozen ThreadROM research models, no fit or formal release.
Uses the exact M5N implementation from the same directory. Strict support takes
precedence; primary 1.20 local support is an explicitly experimental opt-in.
No solver, dataset mutation, blind evaluation or deployment authority.
"""
from pathlib import Path
import argparse, hashlib, importlib.util, json, math, sys
from collections import Counter

N_SCRIPT='threadrom_phase4_m5n_local_support_research_v1.py'
N_SCRIPT_SHA='48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009'
N_SHA='f117c7c801c9753c556af83613523db5b27f7d4212796687380db720f15e7988'
MAX_BATCH=100

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def sha_file(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def module():
    p=Path(__file__).resolve().with_name(N_SCRIPT)
    need(p.is_file() and sha_file(p)==N_SCRIPT_SHA,'M5N_SCRIPT_MISSING_OR_SHA_DRIFT')
    spec=importlib.util.spec_from_file_location('threadrom_m5n_pinned',p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,'DUPLICATE_JSON_FIELD');d[k]=v
    return d

def bad_constant(v): raise RuntimeError('NONFINITE_JSON_CONSTANT')

def query_json(p):
    need(p.is_file() and p.stat().st_size<=1_000_000,'QUERY_FILE_MISSING_OR_TOO_LARGE')
    x=json.loads(p.read_text(encoding='utf-8-sig'),object_pairs_hook=unique,parse_constant=bad_constant)
    if type(x) is dict:x=[x]
    need(type(x) is list and 1<=len(x)<=MAX_BATCH,'QUERY_BATCH_SIZE_OR_TYPE_INVALID')
    return x

def authorize_and_load(root,n,approved):
    need(approved,'EXPLICIT_OWNER_RESEARCH_QUERY_AUTHORIZATION_REQUIRED')
    root=root.resolve(strict=True)
    # The existing observation file is byte-verified only, never parsed here.
    for rel,h in n.PINS.items(): n.pinned(root,rel,h)
    n.pinned(root,n.FIT_PATH,n.FIT_HASH)
    n.pinned(root,n.N_OUT,N_SHA)
    # Renew the original source-inspection clearance before opening anchors.
    atlas=n.load(root,n.ATLAS);snap=n.load(root,n.INPUT)
    need(snap['status']=='QUARANTINED_INPUTS_ONLY_NOT_ADMITTED','INPUT_STATUS_DRIFT')
    aa={n.identity(r):r for r in atlas['cases']};ss={n.identity(r):r for r in snap['rows']}
    need(len(aa)==len(ss)==len(atlas['cases'])==len(snap['rows'])==43 and aa.keys()==ss.keys(),'ATLAS_INPUT_IDENTITY_DRIFT')
    need(Counter(r['da10_replay'] for r in ss.values())=={'PASS':35,'REJECTED':8},'DA10_COUNTS_DRIFT')
    sys.path.insert(0,str(root/'src'))
    import importlib
    oracle=importlib.import_module('threadrom.factory.rom_dataset_holdout_protection')
    need(Path(oracle.__file__).resolve()==(root/n.ORACLE).resolve(),'ORACLE_ORIGIN_DRIFT')
    evaluate=n.app_evaluator(root)
    allowed=[]
    for i,r in ss.items():
        if r['da10_replay']!='PASS':continue
        d=oracle.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=n.PINS[n.ATLAS],expected_policy_sha256=n.PINS[n.POLICY],case_id=i[0],case_hash=i[1])
        need(type(d) is oracle.HoldoutProtectionDecision and d is oracle.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'STOP_BEFORE_ANCHOR_ACCESS_DA11_CLEARANCE_CHANGED')
        need(evaluate(r['engineering_inputs'])=='PASS','DA10_CASE_REPLAY_DRIFT')
        allowed.append(n.compact(r['engineering_inputs']))
    need(len(allowed)==35,'CLEARANCE_COUNT_DRIFT')
    p=json.loads(n.pinned(root,n.GATE_OUT,n.M5M_HASH).read_bytes())
    need(p['schema']=='threadrom.phase4.m5m.bounded_research_inference.v1' and p['status']=='RESEARCH_ONLY_NOT_DEPLOYABLE' and p['fit_sha256']==n.FIT_HASH and p['fields']==list(n.FIELDS),'FROZEN_GATE_DRIFT')
    need(p['governance']=={'deployment_authorized':False,'formal_admission':False,'blind_evaluation':False,'numerical_certification':False},'FORMAL_GATE_DRIFT')
    anchors=p['anchors'];model=p['model']
    need(len(anchors)==20 and all(a in allowed and set(a)==set(n.FIELDS) for a in anchors),'ANCHOR_SCOPE_DRIFT')
    need(p['example_query'] in anchors,'EXAMPLE_SCOPE_DRIFT')
    return model,anchors,evaluate,p['example_query']

def predict_query(n,x,model,anchors,evaluate,local=False):
    strict=n.infer(x,model,anchors,evaluate)
    common={'target':'member_shortening_v1','unit':'mm','production_use_authorized':False,'prediction_interval':None}
    if strict['status']!='ABSTAIN':
        return common|strict|{'mode':'STRICT_RESEARCH','evidence_note':'Observed input or pairwise interpolation; no independent validation or certified uncertainty.'}
    if not local or strict['reason']!='OUTSIDE_OBSERVED_SEGMENTS':
        return common|strict|{'mode':'STRICT_RESEARCH','next_action':'CHECK_INPUT_OR_REQUEST_GOVERNED_FEM_REVIEW'}
    p=n.near_infer(x,model,anchors,evaluate,n.PRIMARY)
    if 'reason' in p:
        return common|p|{'status':'ABSTAIN','mode':'LOCAL_RESEARCH_1.20','next_action':'CHECK_INPUT_OR_REQUEST_GOVERNED_FEM_REVIEW'}
    return common|{k:v for k,v in p.items() if k!='pred'}|{'member_shortening_mm':p['pred']['physics_ridge'],'mode':'LOCAL_RESEARCH_1.20','evidence_note':'Experimental local proximity, may extrapolate. No independent blind validation or calibrated prediction interval.'}

def demo(n,model,anchors,evaluate,example):
    base=predict_query(n,example,model,anchors,evaluate,True)
    need(base['status']=='RESEARCH_PREDICTION_NOT_DEPLOYABLE','OBSERVED_QUERY_REPLAY_FAILED')
    local_case=None
    # Prospective smoke inputs only, not claims of new FEM measurements.
    for a in anchors:
        for k in n.GEOM+('target_preload_n',):
            for factor in (1.01,0.99,1.03,0.97):
                x=dict(a);x[k]*=factor
                p=predict_query(n,x,model,anchors,evaluate,True)
                if p['status']=='EXPLORATORY_LOCAL_PREDICTION_NOT_DEPLOYABLE':
                    local_case={'query':x,'strict':predict_query(n,x,model,anchors,evaluate,False),'local':p};break
            if local_case:break
        if local_case:break
    novel=dict(example,thread_designation='UNSUPPORTED_TEST_THREAD')
    rejection=predict_query(n,novel,model,anchors,evaluate,True)
    need(rejection['status']=='ABSTAIN','UNKNOWN_CATEGORY_GUARD_FAILED')
    return {'status':'RESEARCH_INTERFACE_SMOKE_TEST','observed':{'query':example,'result':base},'local_only_example':local_case,'unsupported':rejection,'note':'No new FEM label or independent accuracy evaluation.'}

def test(n):
    n.test_n()
    a=dict(zip(n.CATS,['M10x1.5','steel','steel','member_steel','member_steel']));a.update(dict(zip(n.NUMS,[5,7,30,11,.12,.12,.12,.12,10000,0])))
    anchors=[dict(a,head_member_thickness_mm=5+i/2,target_preload_n=10000+1000*j) for i in range(5) for j in range(2)]
    rows=[]
    for i,x in enumerate(anchors):
        q,z,c,g=n.features(x);rows.append({'id':str(i),'q':q,'z':z,'c':c,'g':g,'y':q*2e-6})
    m=n.fit(rows);ok=lambda x:'PASS';x=dict(a,member_outer_diameter_mm=30.1)
    need(predict_query(n,a,m,anchors,ok,True)['mode']=='STRICT_RESEARCH','STRICT_PRECEDENCE')
    need(predict_query(n,x,m,anchors,ok,False)['status']=='ABSTAIN','STRICT_OPT_IN_GUARD')
    p=predict_query(n,x,m,anchors,ok,True);need(p['status']=='EXPLORATORY_LOCAL_PREDICTION_NOT_DEPLOYABLE' and p['support']=='LOCAL_RANGE_EXTRAPOLATION' and p['prediction_interval'] is None,'LOCAL_QUERY_GUARD')
    for bad in (dict(a,target_preload_n=100000),dict(a,thread_designation='unknown'),dict(a,external_axial_load_n=1),dict(a,extra=1),dict(a,head_member_thickness_mm=True)):
        need(predict_query(n,bad,m,anchors,ok,True)['status']=='ABSTAIN','BAD_QUERY_ACCEPTED')
    need(predict_query(n,x,m,anchors,lambda x:'REJECTED',True)['status']=='ABSTAIN','DA10_VETO')
    need(demo(n,m,anchors,ok,a)['local_only_example'] is not None,'DEMO_LOCAL_PATH')
    try:unique([('x',1),('x',2)])
    except RuntimeError:pass
    else:raise AssertionError('duplicate JSON accepted')
    try:authorize_and_load(Path('.'),n,False)
    except RuntimeError as e:need(str(e)=='EXPLICIT_OWNER_RESEARCH_QUERY_AUTHORIZATION_REQUIRED','AUTHORIZATION_TEST')
    else:raise AssertionError('missing owner approval accepted')
    print('PASS: strict-first routing, opt-in local query, explicit extrapolation, abstention, DA10 veto, prospective smoke case, duplicate JSON and authorization')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--owner-authorizes-research-query',action='store_true');p.add_argument('--local-research',action='store_true')
    modes=p.add_mutually_exclusive_group();modes.add_argument('--demo',action='store_true');modes.add_argument('--example',action='store_true');modes.add_argument('--query',type=Path)
    a=p.parse_args();n=module()
    if a.self_test:test(n);return
    need(a.root is not None and (a.demo or a.example or a.query is not None),'ROOT_AND_QUERY_MODE_REQUIRED')
    m,anchors,evaluate,example=authorize_and_load(a.root,n,a.owner_authorizes_research_query)
    if a.example: out=example
    elif a.demo:
        need(a.local_research,'DEMO_REQUIRES_EXPLICIT_LOCAL_RESEARCH_OPT_IN');out=demo(n,m,anchors,evaluate,example)
    else:
        queries=query_json(a.query);r=[predict_query(n,x,m,anchors,evaluate,a.local_research) for x in queries]
        out={'status':'RESEARCH_ONLY_NOT_DEPLOYABLE','total':len(r),'predicted':sum(x['status']!='ABSTAIN' for x in r),'abstentions':dict(Counter(x['reason'] for x in r if x['status']=='ABSTAIN')),'results':r}
    if not a.example: out['source_verification']={'frozen_artifact_pins_verified':True,'fresh_DA11_source_clearances':35,'frozen_anchors':20}
    print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))

if __name__=='__main__':
    try:main()
    except (RuntimeError,ValueError,TypeError,KeyError,OSError) as exc:
        print('STOP:',exc,file=sys.stderr);sys.exit(1)
