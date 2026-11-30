"""M6: deterministic evidence-first expansion planning for the frozen research ROM.
No solver launch, new dataset admission, refit, protected validation or promotion.
Requires exact committed M5O/M5N source and the pinned local research artifacts.
"""
from pathlib import Path
import argparse, hashlib, importlib.util, json, math, sys, tempfile
from collections import Counter

O_NAME='threadrom_phase4_m5o_research_query_interface_v1.py'
O_SHA='e37b3e57b00e0c8608c36ee5ca50b9beff3c5382a7feabd7fcec2f1f8dc8fa79'
OUT='docs/phase4/M6_EXPANSION_DEMO_PLAN_v1.json'
BASE='docs/phase4/M6_RESEARCH_BASELINE_MANIFEST_v1.json'
TARGET='member_shortening_v1'
STRONG={'DIVERSIFIED_ATLAS_PINNED_13_RECORDED_GATES','C01_REPLAY_13_GATES_PASS_NOT_NEW_CERTIFICATION','PILOT_ATLAS_PINNED_FULL_PHYSICS_TARGET_REEXTRACTED_NOT_NEW_CERTIFICATION'}
LOW='CALIBRATION_ACCEPTED_TARGET_REEXTRACTED_FULL_PHYSICS_UNVERIFIED'

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def canonical(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def module(root):
    p=(root/'scripts'/O_NAME).resolve(strict=True)
    need(p.is_relative_to(root) and digest(p)==O_SHA,'M5O_SOURCE_DRIFT')
    spec=importlib.util.spec_from_file_location('threadrom_m6_m5o',p)
    o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
    return o,o.module()

def key(n,x):
    need(type(x) is dict and set(x)==set(n.FIELDS),'QUERY_SCHEMA_MISMATCH')
    n.features(x)
    return tuple(x[k] for k in n.CATS)+tuple(float(x[k]) for k in n.NUMS)

def catalog(n,atlas,snapshot,obs):
    aa={n.identity(r):r for r in atlas['cases']};ss={n.identity(r):r for r in snapshot['rows']}
    need(len(aa)==len(ss)==len(atlas['cases'])==len(snapshot['rows'])==43 and aa.keys()==ss.keys(),'ATLAS_JOIN_DRIFT')
    allowed={i for i,r in ss.items() if r['da10_replay']=='PASS'}
    need(len(allowed)==35,'EXPECTED_35_CLEARED_INPUTS')
    rr=obs['rows'];oo={n.identity(r):r for r in rr}
    need(len(oo)==len(rr)==34 and oo.keys()<=allowed,'OBSERVATION_JOIN_DRIFT')
    need(obs['schema']=='threadrom.phase4.m5k.consolidated_target_observations.v1' and obs['status']=='QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','OBSERVATION_STATUS_DRIFT')
    need(Counter(r['physics_evidence_grade'] for r in rr)==n.GRADES,'EVIDENCE_GRADE_DRIFT')
    out=[]
    for i in sorted(allowed):
        a,s=aa[i],ss[i];x=n.compact(s['engineering_inputs']);k=key(n,x)
        es=[e for e in a['evidence'] if e['path']==a['primary_evidence_path']]
        need(len(es)==1,'PRIMARY_SOURCE_AMBIGUOUS');e=es[0]
        grade='UNRESOLVED_TARGET_PROVENANCE'
        if i in oo:
            r=oo[i]
            need(r['engineering_inputs']==s['engineering_inputs'] and r['input_source']==s['input_source'] and r['source']=={k:e[k] for k in ('path','sha256','kind')} and r['run_id']==e['accepted_run_id'],'SOURCE_JOIN_DRIFT')
            need(r['da10']=='PASS_REPLAY' and r['da11']=='SOURCE_INSPECTION_ALLOWED','ROW_CLEARANCE_DRIFT')
            grade=r['physics_evidence_grade']
        out.append({'key':k,'inputs':x,'case_id':i[0],'case_hash':i[1],'case_run_id':i[2],'source':{k:e[k] for k in ('path','sha256','kind')},'grade':grade})
    need(Counter('strong' if r['grade'] in STRONG else 'low' if r['grade']==LOW else 'unresolved' for r in out)=={'strong':20,'low':14,'unresolved':1},'CATALOG_GRADE_COUNTS_DRIFT')
    return out

def plan_one(o,n,model,anchors,evaluate,cat,request):
    need(type(request) is dict and set(request)=={'target','intent','inputs'},'REQUEST_SCHEMA_MISMATCH')
    t,intent,x=(request[k] for k in ('target','intent','inputs'))
    need(type(t) is str and 0<len(t)<=128 and t.strip()==t and intent in ('RESEARCH_PREDICTION','QUALIFY_CONFIGURATION'),'REQUEST_TARGET_OR_INTENT_INVALID')
    # Full input key only after validation; do not treat proximity as identity.
    try:k=key(n,x)
    except (RuntimeError,ValueError,TypeError,KeyError,OverflowError):
        return {'route':'INPUT_OR_PHYSICS_SCOPE_REVIEW','prediction':None,'matches':[],'reason':'INVALID_OR_UNSUPPORTED_INPUT_SCHEMA'}
    if t!=TARGET:return {'route':'NEW_TARGET_CONTRACT_REVIEW','prediction':None,'matches':[],'reason':'NO_FROZEN_TARGET_ADAPTER'}
    if evaluate(x)!='PASS':return {'route':'DOMAIN_EXTENSION_REVIEW','prediction':None,'matches':[],'reason':'DA10_NOT_PASS'}
    p=o.predict_query(n,x,model,anchors,evaluate,True)
    hits=[{a:b for a,b in r.items() if a not in ('key','inputs')} for r in cat if r['key']==k]
    if len(hits)>1:route='RECONCILE_MULTIPLE_EXACT_EVIDENCE_RECORDS'
    elif hits:
        grade=hits[0]['grade']
        route=('REUSE_STRONGER_EVIDENCE_FOR_RESEARCH_REVIEW' if grade in STRONG else 'REVIEW_EXISTING_CALIBRATION_PHYSICS' if grade==LOW else 'RECOVER_EXISTING_TARGET_PROVENANCE')
    elif intent=='RESEARCH_PREDICTION' and p['status']!='ABSTAIN':route='RETURN_RESEARCH_PREDICTION'
    else:route='GOVERNED_CASE_RESOLUTION_AND_EVIDENCE_SEARCH'
    return {'route':route,'prediction':p,'matches':hits,'reason':'EXACT_PHYSICAL_FIELDS_NOT_CERTIFIED_IDENTITY' if hits else 'NO_EXACT_MATCH_IN_CLEARED_35_CASE_CATALOG','next_action':{'REUSE_STRONGER_EVIDENCE_FOR_RESEARCH_REVIEW':'Verify full case identity and source authority before reuse; DA08 remains separate.','REVIEW_EXISTING_CALIBRATION_PHYSICS':'Review saved physics evidence before considering any new solve.','RECOVER_EXISTING_TARGET_PROVENANCE':'Recover missing preparation lineage; do not invent a hash.','RECONCILE_MULTIPLE_EXACT_EVIDENCE_RECORDS':'Reconcile full case identity, source and mesh provenance.','RETURN_RESEARCH_PREDICTION':'Research only; no calibrated prediction interval.','GOVERNED_CASE_RESOLUTION_AND_EVIDENCE_SEARCH':'Resolve canonical product case and search full governed geometry/mesh and FEM evidence; request explicit authorization only if a real evidence gap remains.'}[route]}

def batch(o,n,model,anchors,evaluate,cat,requests):
    need(type(requests) is list and 1<=len(requests)<=100,'REQUEST_BATCH_SIZE_INVALID')
    result=[];seen=set()
    for request in requests:
        p=plan_one(o,n,model,anchors,evaluate,cat,request)
        # Canonical numeric identity independent of int/float spelling; malformed requests remain distinct JSON records.
        try: qid=sha(canonical([request['target'],request['intent'],key(n,request['inputs'])]))
        except (RuntimeError,ValueError,TypeError,KeyError,OverflowError):qid=sha(canonical(request))
        need(qid not in seen,'DUPLICATE_REQUEST');seen.add(qid)
        result.append({'request_id':qid,'request':request,**p})
    return {'schema':'threadrom.phase4.m6.expansion_plan.v1','status':'RESEARCH_PLANNING_ONLY','counts':dict(Counter(r['route'] for r in result)),'requests':result,'governance':{'solver_launch_authorized':False,'dataset_admission_authorized':False,'retraining_authorized':False,'model_promotion_authorized':False,'protected_validation_access_authorized':False}}

def demo_requests(n,cat,example):
    low=next(r['inputs'] for r in cat if r['grade']==LOW)
    missing=next(r['inputs'] for r in cat if r['grade']=='UNRESOLVED_TARGET_PROVENANCE')
    new=dict(example,target_preload_n=example['target_preload_n']*1.01)
    return [{'target':t,'intent':i,'inputs':x} for t,i,x in [(TARGET,'RESEARCH_PREDICTION',example),(TARGET,'QUALIFY_CONFIGURATION',low),(TARGET,'QUALIFY_CONFIGURATION',missing),(TARGET,'RESEARCH_PREDICTION',new),(TARGET,'QUALIFY_CONFIGURATION',new),(TARGET,'QUALIFY_CONFIGURATION',dict(example,thread_designation='UNSUPPORTED_TEST_THREAD')),('UNREGISTERED_EXAMPLE_TARGET','QUALIFY_CONFIGURATION',example)]]

def immutable(root,rel,payload):
    p=(root/rel).resolve();need(p.is_relative_to(root),'OUTPUT_OUTSIDE_REPO');b=canonical(payload)
    if p.exists():need(p.is_file() and p.read_bytes()==b,'IMMUTABLE_OUTPUT_DRIFT')
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(b)
    side=p.with_name(p.name+'.sha256');s=(sha(b)+'\n').encode()
    if side.exists():need(side.is_file() and side.read_bytes()==s,'SIDECAR_DRIFT')
    else:
        with side.open('xb') as f:f.write(s)
    print('OUTPUT:',rel,'SHA256:',sha(b))

def live(root,approved,requests_path):
    need(approved,'EXPLICIT_OWNER_PLANNING_AUTHORIZATION_REQUIRED');root=root.resolve(strict=True)
    o,n=module(root)
    model,anchors,evaluate,example=o.authorize_and_load(root,n,True)
    # M5O has renewed all 35 DA11 clearances before any target snapshot parse.
    atlas=n.load(root,n.ATLAS);snapshot=n.load(root,n.INPUT);obs=n.load(root,n.OBS)
    cat=catalog(n,atlas,snapshot,obs)
    if requests_path:
        need(requests_path.is_file() and requests_path.stat().st_size<=1_000_000,'REQUEST_FILE_MISSING_OR_TOO_LARGE')
        requests=json.loads(requests_path.read_text(encoding='utf-8-sig'),object_pairs_hook=o.unique,parse_constant=o.bad_constant)
    else:requests=demo_requests(n,cat,example)
    plan=batch(o,n,model,anchors,evaluate,cat,requests)
    # A baseline manifest is a versioned identity, not a promotion or a self-contained backup.
    pins=dict(n.PINS)|{n.FIT_PATH:n.FIT_HASH,n.GATE_OUT:n.M5M_HASH,n.N_OUT:o.N_SHA,'scripts/'+O_NAME:O_SHA,'scripts/'+o.N_SCRIPT:o.N_SCRIPT_SHA}
    for rel,h in pins.items():n.pinned(root,rel,h)
    baseline={'schema':'threadrom.phase4.m6.research_baseline_manifest.v1','version':'research-member-shortening-m5l-v1','status':'FROZEN_RESEARCH_BASELINE_NOT_DEPLOYABLE','dependencies':pins,'fitting_observations':20,'geometry_groups':16,'auxiliary_diagnostic_observations':14,'unresolved_targets':1,'retraining':'NOT_EXECUTED','promotion':'NOT_AUTHORIZED','raw_artifacts_archived':False}
    plan['baseline_sha256']=sha(canonical(baseline));plan['catalog_counts']={'strong':20,'calibration_only':14,'unresolved':1}
    if not requests_path:
        immutable(root,BASE,baseline);immutable(root,OUT,plan)
    print(json.dumps(plan,indent=2,sort_keys=True,allow_nan=False));print('NO SOLVER / NO REFIT / NO FORMAL ADMISSION / NO PROMOTION')

def test():
    from types import SimpleNamespace
    n=SimpleNamespace(CATS=('category',),NUMS=('load',),FIELDS=('category','load'))
    def features(x):need(type(x['category']) is str and type(x['load']) in (int,float) and math.isfinite(x['load']) and x['load']>0,'INVALID')
    n.features=features
    o=SimpleNamespace(predict_query=lambda n,x,*a: {'status':'ABSTAIN'} if x['load']>150 else {'status':'RESEARCH_PREDICTION_NOT_DEPLOYABLE'})
    ev=lambda x:'PASS' if x['category']=='known' else 'REJECTED'
    x={'category':'known','load':100};cat=[{'key':key(n,x),'grade':next(iter(STRONG))}]
    def r(x,mode='QUALIFY_CONFIGURATION',t=TARGET):return {'target':t,'intent':mode,'inputs':x}
    def route(req,c=cat):return plan_one(o,n,None,[],ev,c,req)['route']
    need(route(r(x))=='REUSE_STRONGER_EVIDENCE_FOR_RESEARCH_REVIEW','REUSE_TEST')
    need(route(r(x),[{'key':key(n,x),'grade':LOW}])=='REVIEW_EXISTING_CALIBRATION_PHYSICS','LOW_TEST')
    need(route(r(x),[{'key':key(n,x),'grade':'UNRESOLVED_TARGET_PROVENANCE'}])=='RECOVER_EXISTING_TARGET_PROVENANCE','PROVENANCE_TEST')
    need(route(r(x),cat*2)=='RECONCILE_MULTIPLE_EXACT_EVIDENCE_RECORDS','AMBIGUITY_TEST')
    new=dict(x,load=101)
    need(route(r(new,'RESEARCH_PREDICTION'))=='RETURN_RESEARCH_PREDICTION','PREDICTION_TEST')
    need(route(r(new))=='GOVERNED_CASE_RESOLUTION_AND_EVIDENCE_SEARCH','QUALIFICATION_TEST')
    need(route(r(dict(x,load=200),'RESEARCH_PREDICTION'))=='GOVERNED_CASE_RESOLUTION_AND_EVIDENCE_SEARCH','ABSTAIN_TEST')
    need(route(r(dict(x,category='unknown')))=='DOMAIN_EXTENSION_REVIEW','DOMAIN_TEST')
    need(route(r(x,t='other'))=='NEW_TARGET_CONTRACT_REVIEW','TARGET_TEST')
    need(route(r(dict(x,load=True)))=='INPUT_OR_PHYSICS_SCOPE_REVIEW','INPUT_TEST')
    req=[r(x),r(new)]
    p=batch(o,n,None,[],ev,cat,req);need(p==batch(o,n,None,[],ev,cat,req) and not any(p['governance'].values()),'DETERMINISM_GOVERNANCE_TEST')
    try:batch(o,n,None,[],ev,cat,[r(x),r(dict(x,load=100.0))])
    except RuntimeError as e:need(str(e)=='DUPLICATE_REQUEST','DUPLICATE_TEST')
    else:raise AssertionError('duplicate passed')
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();immutable(root,'test.json',p);immutable(root,'test.json',p)
        try:immutable(root,'test.json',{})
        except RuntimeError:pass
        else:raise AssertionError('overwrite passed')
    try:live(Path('.'),False,None)
    except RuntimeError as e:need(str(e)=='EXPLICIT_OWNER_PLANNING_AUTHORIZATION_REQUIRED','AUTH_TEST')
    else:raise AssertionError('authorization bypass')
    print('PASS: exact evidence routing, weak/provenance distinction, ambiguity, abstention, target/domain extension, invalid and duplicate queries, deterministic plans, immutable output, owner authorization')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--owner-authorizes-expansion-planning',action='store_true');p.add_argument('--requests',type=Path);a=p.parse_args()
    try:
        if a.self_test:test()
        else:
            need(a.root is not None,'ROOT_REQUIRED');live(a.root,a.owner_authorizes_expansion_planning,a.requests)
    except (RuntimeError,ValueError,TypeError,KeyError,OSError) as exc:print('STOP:',exc,file=sys.stderr);sys.exit(1)
