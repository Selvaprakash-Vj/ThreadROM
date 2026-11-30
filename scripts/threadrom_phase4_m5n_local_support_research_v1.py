"""Owner-authorized exploratory research fit. Not the frozen member_shortening_v1 release.
Uses only stronger-evidence nonsealed atlas observations; no formal admission or deployment.
Standard-library-only deterministic, predeclared grouped comparison (no hyperparameter search).
"""
from pathlib import Path
from collections import Counter, defaultdict
import argparse, hashlib, importlib, json, math, sys, tempfile

ATLAS='docs/phase3_fem_atlas/atlas.json'
INPUT='docs/phase4/M5G_RECOVERED_PUBLIC_ATLAS_INPUT_SNAPSHOT_v1_1.json'
OBS='docs/phase4/M5K_CONSOLIDATED_TARGET_OBSERVATIONS_v1.json'
DOMAIN='docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json'
ORACLE='src/threadrom/factory/rom_dataset_holdout_protection.py'
APP='src/threadrom/factory/rom_dataset_applicability.py'
POLICY='config/phase3_production_doe.toml'
OUT='docs/phase4/M5L_EXPLORATORY_GROUPED_ROM_v1.json'
PINS={ATLAS:'2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515',INPUT:'1556d4318242e85ca4a713f244fa2be08d93cf11ae40e966b18bfa948c7cbfac',OBS:'0a8a3d712064d108b54bc1ac188cc58a2c300e72255fc052995162acb4c322a1',DOMAIN:'8e299508ddff12f92fce4fcae59a2bf034eb91dbffcf0b46db3646a6e0ccfbd6',ORACLE:'7bf599c5e248a9ec722b29c027bf61afdfd304c36a86c4929fb8a382776ce7c2',APP:'7ae9aaafe2efa8ebcca4cd7ec3dafe19fef7f7e1224a82593f87334e8d401d82',POLICY:'43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1','docs/phase3_rom_targets/member_shortening_v1.target_contract.json':'b8fcf7519e1fe805f5093b9f3a0d01f53b64ba705b118e4d271677895e47a2bf','docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json':'5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11'}
GRADES={'DIVERSIFIED_ATLAS_PINNED_13_RECORDED_GATES':14,'C01_REPLAY_13_GATES_PASS_NOT_NEW_CERTIFICATION':5,'PILOT_ATLAS_PINNED_FULL_PHYSICS_TARGET_REEXTRACTED_NOT_NEW_CERTIFICATION':1,'CALIBRATION_ACCEPTED_TARGET_REEXTRACTED_FULL_PHYSICS_UNVERIFIED':14}
LOW='CALIBRATION_ACCEPTED_TARGET_REEXTRACTED_FULL_PHYSICS_UNVERIFIED'
CATS=('thread_designation','bolt_material_id','nut_material_id','head_member_material_id','nut_member_material_id')
GEOM=('head_member_thickness_mm','nut_member_thickness_mm','member_outer_diameter_mm','member_clearance_hole_diameter_mm')
FRIC=('thread_friction_coefficient','head_bearing_friction_coefficient','nut_bearing_friction_coefficient','member_interface_friction_coefficient')
NUMS=GEOM+FRIC+('target_preload_n','external_axial_load_n')
ALPHA=1.0

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def finite(x): return type(x) in (float,int) and math.isfinite(x)
def canonical(x): return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()
def path(root,rel):
    p=(root/rel).resolve(strict=True); need(p.is_relative_to(root) and p.is_file(),'SOURCE_OUTSIDE_ROOT');return p
def pinned(root,rel,h):
    p=path(root,rel)
    with p.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
    need(actual==h,'SOURCE_SHA_DRIFT: '+rel);return p
def load(root,rel): return json.loads(pinned(root,rel,PINS[rel]).read_bytes())
def identity(r):return tuple(r[k] for k in ('case_id','case_hash','case_run_id'))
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

def row(r):
    q,z,c,g=features(r['engineering_inputs']); y=r['target']['value']
    need(finite(y) and y!=0,'INVALID_TARGET')
    return {'id':r['case_hash'],'q':q,'z':z,'c':c,'g':g,'y':float(y)}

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

def fit(rows):
    need(len(rows)>=5 and len({r['g'] for r in rows})>=3,'INSUFFICIENT_TRAINING_GROUPS')
    ys=[r['y']/r['q'] for r in rows]; centers=[mean([r['z'][i] for r in rows]) for i in range(len(rows[0]['z']))]
    scale=[math.sqrt(mean([(r['z'][i]-v)**2 for r in rows])) for i,v in enumerate(centers)]
    active=[i for i,v in enumerate(scale) if v>1e-12]
    vocab=[sorted({r['c'][i] for r in rows}) for i in range(len(CATS))]
    model={'mean_mm':mean([r['y'] for r in rows]),'effective_compliance':mean(ys),'centers':centers,'scales':scale,'active':active,'vocab':vocab,'alpha':ALPHA}
    X=[design(model,r) for r in rows]; n=len(X[0]);
    A=[[math.fsum(x[i]*x[j] for x in X)+(ALPHA if i==j and i!=0 else 0) for j in range(n)] for i in range(n)]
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

def experiment(rows):
    groups=sorted({r['g'] for r in rows});need(len(groups)>=4,'INSUFFICIENT_GEOMETRY_GROUPS_FOR_CV')
    need(len({r['id'] for r in rows})==len(rows),'DUPLICATE_OBSERVATION')
    records=[]
    for g in groups:
        train=[r for r in rows if r['g']!=g]; test=[r for r in rows if r['g']==g]
        need(not ({r['g'] for r in train}&{r['g'] for r in test}),'GROUP_LEAKAGE')
        m=fit(train)
        for r in test:records.append({'id':r['id'],'g':g,'y':r['y'],'pred':predict(m,r)})
    names=('mean_baseline','annular_compliance_baseline','physics_ridge')
    need(len(records)==len(rows),'CV_ACCOUNTING_DRIFT')
    return {'geometry_groups':len(groups),'rows':len(rows),'validation_metrics':{k:metrics(records,k) for k in names},'matched_coverage_metrics':{k:metrics(records,k,True) for k in names},'fold_predictions':records,'exploratory_full_population_fit':fit(rows)}

def select(atlas,snapshot,obs,allowed,verify):
    aa={identity(r):r for r in atlas['cases']}; ss={identity(r):r for r in snapshot['rows']}
    need(len(aa)==len(ss)==43 and set(aa)==set(ss),'ATLAS_SNAPSHOT_IDENTITY_DRIFT')
    need(obs['schema']=='threadrom.phase4.m5k.consolidated_target_observations.v1' and obs['status']=='QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','OBSERVATION_STATUS_DRIFT')
    need(all(obs['governance'].get(k) is False for k in ('dataset_admitted','training_authorized','partitions_assigned','numerical_certification_issued','model_deployable')),'FORMAL_GOVERNANCE_DRIFT')
    rr=obs['rows'];need(len(rr)==34 and len({identity(r) for r in rr})==34 and Counter(r['physics_evidence_grade'] for r in rr)==GRADES,'OBSERVATION_COUNTS_DRIFT')
    need(all(identity(r) in allowed for r in rr),'UNAUTHORIZED_SOURCE_IN_SNAPSHOT')
    result=[]
    for r in sorted(rr,key=lambda v:v['case_hash']):
        i=identity(r);a=aa[i];s=ss[i];es=[e for e in a['evidence'] if e['path']==a['primary_evidence_path']]
        need(len(es)==1,'PRIMARY_SOURCE_AMBIGUOUS');e=es[0]
        need(r['source']=={k:e[k] for k in ('path','sha256','kind')} and r['run_id']==e['accepted_run_id'] and r['engineering_inputs']==s['engineering_inputs'] and r['input_source']==s['input_source'],'OBSERVATION_SOURCE_DRIFT')
        need(r['da10']=='PASS_REPLAY' and r['da11']=='SOURCE_INSPECTION_ALLOWED','ROW_CLEARANCE_DRIFT')
        need(r['target']['response_id']=='member_shortening' and r['target']['unit']=='mm','TARGET_CONTRACT_DRIFT')
        if r['physics_evidence_grade']==LOW:continue
        verify(e['path'],e['sha256']);verify(r['input_source']['path'],r['input_source']['sha256'])
        result.append(row(r))
    need(len(result)==20,'RESEARCH_POPULATION_DRIFT');return result

def live(root,approved):
    need(approved,'EXPLICIT_OWNER_RESEARCH_FIT_AUTHORIZATION_REQUIRED')
    root=root.resolve(strict=True)
    for rel,h in PINS.items():
        if rel!=OBS:pinned(root,rel,h)
    atlas=load(root,ATLAS);snap=load(root,INPUT);domain=load(root,DOMAIN)
    need(snap['status']=='QUARANTINED_INPUTS_ONLY_NOT_ADMITTED','INPUT_STATUS_DRIFT')
    aa={identity(a):a for a in atlas['cases']}; ss={identity(s):s for s in snap['rows']}
    need(len(atlas['cases'])==len(snap['rows'])==len(aa)==len(ss)==43 and set(aa)==set(ss),'INPUT_IDENTITY_DRIFT')
    need(Counter(s['da10_replay'] for s in ss.values())=={'PASS':35,'REJECTED':8},'DA10_COUNTS_DRIFT')
    sys.path.insert(0,str(root/'src'))
    def imp(rel):
        m=importlib.import_module(rel.removeprefix('src/').removesuffix('.py').replace('/','.'));need(Path(m.__file__).resolve()==(root/rel).resolve(),'MODULE_ORIGIN_DRIFT');return m
    o=imp(ORACLE);a=imp(APP);allowed=set()
    for i,s in ss.items():
        if s['da10_replay']!='PASS':continue
        d=o.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=PINS[ATLAS],expected_policy_sha256=PINS[POLICY],case_id=i[0],case_hash=i[1])
        need(type(d) is o.HoldoutProtectionDecision and d is o.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'STOP_BEFORE_TARGET_SNAPSHOT_DA11_CLEARANCE_CHANGED')
        need(a.evaluate_rom_case_applicability(engineering_inputs=s['engineering_inputs'],supported_domain=domain).decision.value=='PASS','DA10_CASE_REPLAY_DRIFT');allowed.add(i)
    need(len(allowed)==35,'CLEARANCE_COUNT_DRIFT');print('PASS: 35 fresh source-inspection clearances; pinned DA10 replay')
    obs=load(root,OBS);rows=select(atlas,snap,obs,allowed,lambda rel,h:pinned(root,rel,h))
    print('PASS: 20 stronger-evidence observations selected; 14 calibration-only excluded; 1 unresolved excluded')
    ex=experiment(rows)
    payload={'schema':'threadrom.phase4.m5l.exploratory_grouped_rom.v1','status':'OWNER_AUTHORIZED_EXPLORATORY_FIT_NOT_ADMITTED_NOT_DEPLOYABLE','source_pins':PINS,'script_sha256':sha(Path(__file__).read_bytes()),'method':{'group':'thread designation + four geometry dimensions rounded to 9 significant digits; excludes load, friction and materials','validation':'leave-one-geometry-group-out; all preprocessing train-fold only; not blind','q':'target preload * total member thickness / annular cross-sectional area; N/mm; fitted effective compliance is not independently measured modulus','numeric_features':['log(total thickness/outer diameter)','hole/outer diameter','thickness asymmetry']+list(FRIC),'categorical_features':list(CATS),'fixed_ridge_penalty':ALPHA,'novel_category':'abstain for ridge; baseline comparisons also reported on matched subset','model_selection':'none; predeclared alternatives, all-data fit is research candidate only'},'excluded_calibration_only':14,'unresolved':1,'experiment':ex,'governance':{'formal_training_authorized':False,'dataset_admitted':False,'blind_evaluation_performed':False,'deployment_authorized':False,'numerical_certification_issued':False,'owner_exploratory_fit_requested':True}}
    raw=canonical(payload); h=sha(raw); out=root/OUT; side=Path(str(out)+'.sha256')
    need(out.parent.resolve().is_relative_to(root),'OUTPUT_OUTSIDE_ROOT')
    if out.exists() or side.exists():need(out.is_file() and side.is_file() and out.read_bytes()==raw and side.read_text('ascii').strip()==h,'OUTPUT_CONFLICT')
    else:
        with out.open('xb') as f:f.write(raw)
        with side.open('x',encoding='ascii') as f:f.write(h+'\n')
    print('REAL EXPLORATORY FIT COMPLETED:',ex['rows'],'rows;',ex['geometry_groups'],'geometry groups')
    for k,m in ex['validation_metrics'].items():print(k,':',json.dumps(m,sort_keys=True))
    print('MATCHED COVERAGE:',json.dumps(ex['matched_coverage_metrics'],sort_keys=True))
    print('OUTPUT:',OUT);print('SHA256:',h);print('NO FORMAL ADMISSION / NO BLIND EVALUATION / NO DEPLOYMENT / NO SOLVER')

def self_test():
    rs=[]
    for i in range(8):
        for j in range(2):
            x=dict(zip(CATS,['M10x1.5','steel','steel','member_steel','member_steel']))
            x.update(dict(zip(NUMS,[5+i,7,30+i,11,.12,.12,.12,.12,10000+2000*j,0])))
            q,z,c,g=features(x);rs.append({'id':str(i)+'_'+str(j),'q':q,'z':z,'c':c,'g':g,'y':q*2e-6})
    e=experiment(rs);need(e['geometry_groups']==8 and e['validation_metrics']['physics_ridge']['n']==16 and e['validation_metrics']['physics_ridge']['mae_mm']<1e-12,'FIXTURE_FIT')
    need(e==experiment(rs),'NONDETERMINISTIC_FIXTURE')
    m=fit(rs);novel=dict(rs[0],c=('M99x1',)+rs[0]['c'][1:]);need(predict(m,novel)['physics_ridge'] is None,'NOVEL_CATEGORY_NOT_BLOCKED')
    try:experiment(rs+[rs[0]])
    except RuntimeError as err:need(str(err)=='DUPLICATE_OBSERVATION','WRONG_DUPLICATE_ERROR')
    else:raise AssertionError('duplicate accepted')
    try:live(Path('.'),False)
    except RuntimeError as err:need(str(err)=='EXPLICIT_OWNER_RESEARCH_FIT_AUTHORIZATION_REQUIRED','AUTHORIZATION_TEST')
    else:raise AssertionError('unauthorized fit accepted')
    # Exercise exact live selection schema with no genuine observations.
    a=[];s=[];r=[];clear=set();verified=[]
    grade_list=[g for g,n in GRADES.items() for _ in range(n)]
    for i in range(43):
        ids={'case_id':f'fixture-{i}','case_hash':f'{i:064x}','case_run_id':f'run-{i}'}
        x=dict(zip(CATS,['M10x1.5','steel','steel','member_steel','member_steel']))
        x.update(dict(zip(NUMS,[5+i/10,7,30+i/10,11,.12,.12,.12,.12,10000,0])))
        src={'path':f'fixture/input-{i}.json','sha256':'a'*64,'kind':'INPUT'}
        e={'path':f'fixture/target-{i}.json','sha256':'b'*64,'kind':'EVIDENCE','accepted_run_id':f'run-{i}-01'}
        a.append(ids|{'evidence':[e],'primary_evidence_path':e['path']})
        s.append(ids|{'engineering_inputs':x,'input_source':src})
        if i<35:clear.add(identity(ids))
        if i<34:r.append(ids|{'source':{k:e[k] for k in ('path','sha256','kind')},'run_id':e['accepted_run_id'],'engineering_inputs':x,'input_source':src,'da10':'PASS_REPLAY','da11':'SOURCE_INSPECTION_ALLOWED','target':{'response_id':'member_shortening','unit':'mm','value':.001 if grade_list[i]!=LOW else 99999},'physics_evidence_grade':grade_list[i]})
    obs={'schema':'threadrom.phase4.m5k.consolidated_target_observations.v1','status':'QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','governance':{k:False for k in ('dataset_admitted','training_authorized','partitions_assigned','numerical_certification_issued','model_deployable')},'rows':r}
    chosen=select({'cases':a},{'rows':s},obs,clear,lambda p,h:verified.append(p))
    need(len(chosen)==20 and len(verified)==40 and all(v['y']==.001 for v in chosen),'CALIBRATION_ONLY_LEAKAGE')
    try:select({'cases':a},{'rows':s},obs,clear-{identity(r[0])},lambda p,h:None)
    except RuntimeError as err:need(str(err)=='UNAUTHORIZED_SOURCE_IN_SNAPSHOT','CLEARANCE_TEST')
    else:raise AssertionError('unauthorized row accepted')
    print('PASS: 34-row source-bound selection fixture; calibration-only rows excluded and unauthorized source rejected')
    print('PASS: deterministic grouped fit, load-related grouping, train-fold features, unseen-category abstention, duplicate rejection, explicit owner authorization')
    print('No live FEM labels, repo or policy used in fixture test')


def verified_population(root,approved):
    need(approved,'EXPLICIT_OWNER_RESEARCH_FIT_AUTHORIZATION_REQUIRED')
    root=root.resolve(strict=True)
    for rel,h in PINS.items():
        if rel!=OBS:pinned(root,rel,h)
    atlas=load(root,ATLAS);snap=load(root,INPUT);domain=load(root,DOMAIN)
    need(snap['status']=='QUARANTINED_INPUTS_ONLY_NOT_ADMITTED','INPUT_STATUS_DRIFT')
    aa={identity(a):a for a in atlas['cases']}; ss={identity(s):s for s in snap['rows']}
    need(len(atlas['cases'])==len(snap['rows'])==len(aa)==len(ss)==43 and set(aa)==set(ss),'INPUT_IDENTITY_DRIFT')
    need(Counter(s['da10_replay'] for s in ss.values())=={'PASS':35,'REJECTED':8},'DA10_COUNTS_DRIFT')
    sys.path.insert(0,str(root/'src'))
    def imp(rel):
        m=importlib.import_module(rel.removeprefix('src/').removesuffix('.py').replace('/','.'));need(Path(m.__file__).resolve()==(root/rel).resolve(),'MODULE_ORIGIN_DRIFT');return m
    o=imp(ORACLE);a=imp(APP);allowed=set()
    for i,s in ss.items():
        if s['da10_replay']!='PASS':continue
        d=o.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=PINS[ATLAS],expected_policy_sha256=PINS[POLICY],case_id=i[0],case_hash=i[1])
        need(type(d) is o.HoldoutProtectionDecision and d is o.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'STOP_BEFORE_TARGET_SNAPSHOT_DA11_CLEARANCE_CHANGED')
        need(a.evaluate_rom_case_applicability(engineering_inputs=s['engineering_inputs'],supported_domain=domain).decision.value=='PASS','DA10_CASE_REPLAY_DRIFT');allowed.add(i)
    need(len(allowed)==35,'CLEARANCE_COUNT_DRIFT');print('PASS: 35 fresh source-inspection clearances; pinned DA10 replay')
    obs=load(root,OBS);rows=select(atlas,snap,obs,allowed,lambda rel,h:pinned(root,rel,h))
    print('PASS: 20 stronger-evidence observations selected; 14 calibration-only excluded; 1 unresolved excluded')
    return atlas,snap,obs,rows

# M5M: separate bounded research inference. No certified gateway modifications.
FIT_PATH=OUT
FIT_HASH='2850b217a2bf07f11870e2b3f0931e2523d0135ab9e5c7853192bed097e455bb'
FIT_SCRIPT_HASH='c5c7cc07f486151d4caebe4ea57175f701b33fb88c9908a0dac55378b012876b'
GATE_OUT='docs/phase4/M5M_BOUNDED_RESEARCH_INFERENCE_v1.json'
FIELDS=CATS+NUMS

def compact(x):return {k:x[k] for k in FIELDS}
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

def infer(x,model,anchors,evaluate):
    try:
        need(type(x) is dict and set(x)==set(FIELDS),'QUERY_SCHEMA_MISMATCH')
        q,z,c,g=features(x)
    except (RuntimeError,ValueError,TypeError,KeyError,OverflowError) as e:
        return {'status':'ABSTAIN','reason':str(e)}
    if evaluate(x)!='PASS':return {'status':'ABSTAIN','reason':'DA10_NOT_PASS'}
    s=support(x,anchors)
    if s not in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION'):return {'status':'ABSTAIN','reason':s}
    y=predict(model,{'q':q,'z':z,'c':c,'g':g})['physics_ridge']
    if y is None or y<=0:return {'status':'ABSTAIN','reason':'UNSUPPORTED_OR_NONPOSITIVE_PREDICTION'}
    return {'status':'RESEARCH_PREDICTION_NOT_DEPLOYABLE','support':s,'member_shortening_mm':y}

def equivalent(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(equivalent(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(equivalent(x,y) for x,y in zip(a,b))
    if isinstance(a,float):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-14)
    return a==b

def app_evaluator(root):
    pinned(root,APP,PINS[APP]); domain=load(root,DOMAIN)
    sys.path.insert(0,str(root/'src'))
    m=importlib.import_module('threadrom.factory.rom_dataset_applicability')
    need(Path(m.__file__).resolve()==(root/APP).resolve(),'MODULE_ORIGIN_DRIFT')
    return lambda x:m.evaluate_rom_case_applicability(engineering_inputs=x,supported_domain=domain).decision.value

def build(root,approved):
    atlas,snap,obs,rows=verified_population(root,approved)
    root=root.resolve(strict=True)
    frozen=json.loads(pinned(root,FIT_PATH,FIT_HASH).read_bytes())
    need(frozen['schema']=='threadrom.phase4.m5l.exploratory_grouped_rom.v1' and frozen['status']=='OWNER_AUTHORIZED_EXPLORATORY_FIT_NOT_ADMITTED_NOT_DEPLOYABLE','FIT_STATUS_DRIFT')
    need(frozen['source_pins']==PINS and frozen['script_sha256']==FIT_SCRIPT_HASH,'FIT_PROVENANCE_DRIFT')
    need(all(frozen['governance'][k] is False for k in ('formal_training_authorized','dataset_admitted','blind_evaluation_performed','deployment_authorized','numerical_certification_issued')),'FIT_AUTHORITY_DRIFT')
    ex=frozen['experiment']; need(equivalent(ex,experiment(rows)),'FIT_REPLAY_DRIFT')
    print('PASS: frozen M5L coefficients and grouped predictions replayed')
    model=ex['exploratory_full_population_fit']; ids={r['id'] for r in rows}
    inputs={r['case_hash']:compact(r['engineering_inputs']) for r in obs['rows'] if r['case_hash'] in ids}
    need(set(inputs)==ids,'ANCHOR_IDENTITY_DRIFT');anchors=[inputs[r['id']] for r in rows]
    evaluate=app_evaluator(root)
    results=[infer(x,model,anchors,evaluate) for x in anchors]
    counts=Counter(r['status'] for r in results)
    # Re-evaluate the exact grouped experiment with the NEW support policy.
    # No test geometry contributes to its fold model or support anchors.
    cv=[]
    for g in sorted({r['g'] for r in rows}):
        train=[r for r in rows if r['g']!=g]; test=[r for r in rows if r['g']==g];m=fit(train); aa=[inputs[r['id']] for r in train]
        for r in test:
            p=infer(inputs[r['id']],m,aa,evaluate)
            cv.append({'id':r['id'],'g':g,'y':r['y'],'pred':{'physics_ridge':p.get('member_shortening_mm')},'reason':p.get('reason')})
    cm=metrics(cv,'physics_ridge'); print('BOUNDED GROUPED COVERAGE:',cm['n'],'/',len(rows));print('BOUNDED GROUPED METRICS:',json.dumps(cm,sort_keys=True));print('CV ABSTENTIONS:',dict(Counter(r['reason'] for r in cv if r['reason'])))
    novel=dict(anchors[0],thread_designation='UNSUPPORTED_TEST_THREAD');need(infer(novel,model,anchors,lambda x:'PASS')['status']=='ABSTAIN','NOVEL_GUARD_FAILED')
    extreme=dict(anchors[0],target_preload_n=max(a['target_preload_n'] for a in anchors)*10);need(infer(extreme,model,anchors,lambda x:'PASS')['status']=='ABSTAIN','EXTRAPOLATION_GUARD_FAILED')
    print('OBSERVED-INPUT INFERENCE:',dict(counts));print('PASS: unknown category and overload abstention')
    payload={'schema':'threadrom.phase4.m5m.bounded_research_inference.v1','status':'RESEARCH_ONLY_NOT_DEPLOYABLE','fit_sha256':FIT_HASH,'model':model,'anchors':anchors,'fields':list(FIELDS),'support_policy':'identical categorical tuple; observed input or pairwise convex segment in physical numeric features; DA10 PASS; positive predicted shortening','bounded_grouped_validation':cm,'cv_abstentions':dict(Counter(r['reason'] for r in cv if r['reason'])),'observed_input_counts':dict(counts),'example_query':anchors[0],'governance':{'deployment_authorized':False,'formal_admission':False,'blind_evaluation':False,'numerical_certification':False}}
    raw=canonical(payload); h=sha(raw);out=root/GATE_OUT;side=Path(str(out)+'.sha256');need(out.parent.resolve().is_relative_to(root),'OUTPUT_OUTSIDE_ROOT')
    if out.exists() or side.exists():need(out.is_file() and side.is_file() and out.read_bytes()==raw and side.read_text('ascii').strip()==h,'OUTPUT_CONFLICT')
    else:
        with out.open('xb') as f:f.write(raw)
        with side.open('x',encoding='ascii') as f:f.write(h+'\n')
    print('OUTPUT:',GATE_OUT); print('SHA256:',h); print('NO PRODUCTION DEPLOYMENT / NO FORMAL ADMISSION / NO BLIND EVALUATION / NO SOLVER')

def query(root,query_path,digest,approved):
    need(approved,'EXPLICIT_OWNER_RESEARCH_INFERENCE_AUTHORIZATION_REQUIRED');root=root.resolve(strict=True)
    need(isinstance(digest,str) and len(digest)==64,'EXACT_GATE_ARTIFACT_HASH_REQUIRED')
    p=json.loads(pinned(root,GATE_OUT,digest).read_bytes());need(p['schema']=='threadrom.phase4.m5m.bounded_research_inference.v1' and p['status']=='RESEARCH_ONLY_NOT_DEPLOYABLE' and p['fit_sha256']==FIT_HASH and p['fields']==list(FIELDS) and all(v is False for v in p['governance'].values()),'GATE_ARTIFACT_DRIFT')
    x=p['example_query'] if query_path=='EXAMPLE' else json.loads(Path(query_path).read_bytes())
    print(json.dumps(infer(x,p['model'],p['anchors'],app_evaluator(root)),sort_keys=True))

def test_m5m():
    self_test()
    a=dict(zip(CATS,['M10x1.5','steel','steel','member_steel','member_steel']));a.update(dict(zip(NUMS,[5,7,30,11,.12,.12,.12,.12,10000,0])))
    anchors=[dict(a,head_member_thickness_mm=5+i,target_preload_n=10000+1000*j) for i in range(5) for j in range(2)]
    rs=[]
    for i,x in enumerate(anchors):
        q,z,c,g=features(x);rs.append({'id':str(i),'q':q,'z':z,'c':c,'g':g,'y':q*2e-6})
    m=fit(rs);ok=lambda x:'PASS';mid=dict(a,target_preload_n=10500)
    need(infer(a,m,anchors,ok)['support']=='OBSERVED_INPUT','ANCHOR_TEST')
    need(infer(mid,m,anchors,ok)['support']=='PAIRWISE_INTERPOLATION','INTERPOLATION_TEST')
    for x in (dict(a,target_preload_n=9999),dict(a,thread_designation='unknown'),dict(a,external_axial_load_n=1),dict(a,head_member_thickness_mm=True),dict(a,extra=1),dict(a,head_member_thickness_mm=5.1,member_outer_diameter_mm=30.1)):
        need(infer(x,m,anchors,ok)['status']=='ABSTAIN','ABSTENTION_TEST')
    need(infer(a,m,anchors,lambda x:'REJECTED')['status']=='ABSTAIN','DA10_TEST')
    need(equivalent(experiment(rs),experiment(rs)) and not equivalent({'a':1.},{'a':2.}),'REPLAY_TEST')
    print('PASS: exact anchor, interpolation, category, extrapolation, malformed query, DA10 veto and model replay fixtures')


# M5N: evaluate a distinct, explicitly exploratory local-support policy.
# The strict M5M gateway is untouched. No promotion or tuning from these results.
M5M_HASH='fec9fad462eb9ce224d3f7ada2c52ad64f6951b5d01c8c38e386e746e67abe61'
N_OUT='docs/phase4/M5N_LOCAL_SUPPORT_RESEARCH_EXPERIMENT_v1.json'
RATIOS=(1.10,1.20,1.30)
PRIMARY=1.20
FRICTION_TOL=0.02
POS=GEOM+('target_preload_n',)
MODELS=('mean_baseline','annular_compliance_baseline','physics_ridge')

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

def near_infer(x,m,anchors,evaluate,ratio):
    try:
        need(type(x) is dict and set(x)==set(FIELDS),'QUERY_SCHEMA_MISMATCH')
        q,z,c,g=features(x)
    except (RuntimeError,ValueError,TypeError,KeyError,OverflowError) as e:
        return {'reason':'INVALID_QUERY'}
    if evaluate(x)!='PASS':return {'reason':'DA10_NOT_PASS'}
    s=local_geometry_support(x,anchors,ratio)
    if 'reason' in s:return s
    pred=predict(m,{'q':q,'z':z,'c':c,'g':g})
    if pred['physics_ridge'] is None or pred['physics_ridge']<=0:return {'reason':'UNSUPPORTED_OR_NONPOSITIVE_PREDICTION'}
    return s|{'pred':pred,'status':'EXPLORATORY_LOCAL_PREDICTION_NOT_DEPLOYABLE'}

def score(rows,inputs,folds,evaluate):
    results={str(t):[] for t in RATIOS}
    for train,test,m in folds:
        anchors=[inputs[r['id']] for r in train]
        for r in test:
            for t in RATIOS:
                p=near_infer(inputs[r['id']],m,anchors,evaluate,t)
                results[str(t)].append({'id':r['id'],'g':r['g'],'y':r['y'],'pred':p.get('pred',dict.fromkeys(MODELS)),'reason':p.get('reason'),'support':p.get('support'),'nearest_ratio':p.get('nearest_ratio'),'outside_axis_fields':p.get('outside_axis_fields',[])})
    out={}
    for t,rr in results.items():
        need(len(rr)==len(rows) and len({r['id'] for r in rr})==len(rows),'EVALUATION_ACCOUNTING_DRIFT')
        accepted=[r for r in rr if r['reason'] is None]
        out[t]={'total':len(rows),'predicted':len(accepted),'coverage_fraction':len(accepted)/len(rows) if rows else None,'matched_metrics':{k:metrics(rr,k,True) for k in MODELS},'support_counts':dict(Counter(r['support'] for r in accepted)),'abstentions':dict(Counter(r['reason'] for r in rr if r['reason'])),'range_extrapolation_count':sum(bool(r['outside_axis_fields']) for r in accepted),'records':rr}
    need(out['1.1']['predicted']<=out['1.2']['predicted']<=out['1.3']['predicted'],'COVERAGE_MONOTONICITY_DRIFT')
    return out

def aux_rows(root,atlas,snap,obs,strong):
    aa={identity(r):r for r in atlas['cases']};ss={identity(r):r for r in snap['rows']}
    weak=[];inputs={};strong_ids={r['id'] for r in strong};strong_groups={r['g'] for r in strong}
    for r in sorted(obs['rows'],key=lambda r:r['case_hash']):
        if r['physics_evidence_grade']!=LOW:continue
        i=identity(r);a=aa[i];s=ss[i];e=[v for v in a['evidence'] if v['path']==a['primary_evidence_path']]
        need(len(e)==1,'AUX_PRIMARY_SOURCE_AMBIGUOUS');e=e[0]
        need(r['source']=={k:e[k] for k in ('path','sha256','kind')} and r['run_id']==e['accepted_run_id'] and r['engineering_inputs']==s['engineering_inputs'] and r['input_source']==s['input_source'],'AUX_SOURCE_DRIFT')
        need(r['da10']=='PASS_REPLAY' and r['da11']=='SOURCE_INSPECTION_ALLOWED' and r['target']['response_id']=='member_shortening' and r['target']['unit']=='mm','AUX_CONTRACT_DRIFT')
        pinned(root,e['path'],e['sha256']);pinned(root,r['input_source']['path'],r['input_source']['sha256'])
        rr=row(r);need(rr['id'] not in strong_ids,'AUX_TRAIN_ID_LEAKAGE');weak.append(rr);inputs[rr['id']]=compact(r['engineering_inputs'])
    need(len(weak)==14 and len(inputs)==14,'AUX_COUNT_DRIFT')
    return weak,inputs,strong_groups

def write_n(root,payload):
    raw=canonical(payload); h=sha(raw);out=root/N_OUT;side=Path(str(out)+'.sha256')
    need(out.parent.resolve().is_relative_to(root),'OUTPUT_OUTSIDE_ROOT')
    if out.exists() or side.exists():need(out.is_file() and side.is_file() and out.read_bytes()==raw and side.read_text('ascii').strip()==h,'OUTPUT_CONFLICT')
    else:
        with out.open('xb') as f:f.write(raw)
        with side.open('x',encoding='ascii') as f:f.write(h+'\n')
    return h

def run_n(root,approved):
    need(approved,'EXPLICIT_OWNER_LOCAL_RESEARCH_AUTHORIZATION_REQUIRED');root=root.resolve(strict=True)
    atlas,snap,obs,rows=verified_population(root,approved)
    frozen=json.loads(pinned(root,FIT_PATH,FIT_HASH).read_bytes());gate=json.loads(pinned(root,GATE_OUT,M5M_HASH).read_bytes())
    need(frozen['schema']=='threadrom.phase4.m5l.exploratory_grouped_rom.v1' and frozen['status']=='OWNER_AUTHORIZED_EXPLORATORY_FIT_NOT_ADMITTED_NOT_DEPLOYABLE' and frozen['source_pins']==PINS and frozen['script_sha256']==FIT_SCRIPT_HASH,'FIT_AUTHORITY_DRIFT')
    need(all(frozen['governance'][k] is False for k in ('formal_training_authorized','dataset_admitted','blind_evaluation_performed','deployment_authorized','numerical_certification_issued')),'FIT_AUTHORITY_DRIFT')
    ex=frozen['experiment'];need(equivalent(ex,experiment(rows)),'FIT_REPLAY_DRIFT')
    model=ex['exploratory_full_population_fit'];ids={r['id'] for r in rows};inputs={r['case_hash']:compact(r['engineering_inputs']) for r in obs['rows'] if r['case_hash'] in ids}
    need(set(inputs)==ids and gate['schema']=='threadrom.phase4.m5m.bounded_research_inference.v1' and gate['status']=='RESEARCH_ONLY_NOT_DEPLOYABLE' and gate['fit_sha256']==FIT_HASH and gate['fields']==list(FIELDS) and all(v is False for v in gate['governance'].values()) and equivalent(gate['model'],model) and gate['anchors']==[inputs[r['id']] for r in rows] and gate['bounded_grouped_validation']['n']==0,'M5M_AUTHORITY_DRIFT')
    print('PASS: M5L frozen fit replay and exact M5M strict gateway verified (unchanged)')
    evaluate=app_evaluator(root)
    folds=[]
    for g in sorted({r['g'] for r in rows}):
        train=[r for r in rows if r['g']!=g];test=[r for r in rows if r['g']==g];folds.append((train,test,fit(train)))
    cv=score(rows,inputs,folds,evaluate)
    weak,aux,strong_groups=aux_rows(root,atlas,snap,obs,rows);all_inputs=inputs|aux
    # No weak row participates in fitting, scaling, anchors, or threshold selection.
    novel=[r for r in weak if r['g'] not in strong_groups];overlap=[r for r in weak if r['g'] in strong_groups]
    challenges={k:score(sub,all_inputs,[(rows,sub,model)],evaluate) for k,sub in [('novel_geometry',novel),('overlapping_geometry',overlap)]}
    def report(name,data):
        for t,r in data.items():
            summary={k:v for k,v in r.items() if k!='records'}
            print(name,'ratio',t,json.dumps(summary,sort_keys=True,allow_nan=False))
    report('GROUPED_RESEARCH_CV',cv)
    for k,data in challenges.items():report('CALIBRATION_ONLY_DIAGNOSTIC_'+k.upper(),data)
    payload={'schema':'threadrom.phase4.m5n.local_support_research_experiment.v1','status':'EXPLORATORY_SUPPORT_EXPERIMENT_NOT_DEPLOYABLE','source_pins':PINS|{FIT_PATH:FIT_HASH,GATE_OUT:M5M_HASH},'method':{'same_complete_category_tuple':True,'one_anchor_all_positive_dimensions_and_load_max_symmetric_ratio':list(RATIOS),'primary_predeclared_ratio':PRIMARY,'friction_absolute_tolerance':FRICTION_TOL,'external_load_scope':'zero','DA10_required':True,'strict_M5M_unchanged':True,'local_extrapolation_possible':True,'no_policy_selected_or_promoted':True,'cv_reuses_M5L_data_not_independent':True,'auxiliary_labels_not_full_physics_verified':True},'strong_rows':len(rows),'geometry_groups':len(folds),'weak_diagnostic_rows':len(weak),'weak_novel_geometry_rows':len(novel),'weak_overlapping_geometry_rows':len(overlap),'grouped_experiment':cv,'calibration_only_diagnostic':challenges,'governance':{'formal_admission':False,'blind_evaluation':False,'deployment_authorized':False,'numerical_certification':False}}
    h=write_n(root,payload);print('OUTPUT:',N_OUT);print('SHA256:',h);print('NO SOLVER / NO FORMAL ADMISSION / NO BLIND EVALUATION / NO POLICY PROMOTION')

def test_n():
    test_m5m()
    a=dict(zip(CATS,['M10x1.5','steel','steel','member_steel','member_steel']));a.update(dict(zip(NUMS,[5,7,30,11,.12,.12,.12,.12,10000,0])))
    anchors=[dict(a,head_member_thickness_mm=5+i/2,target_preload_n=10000+1000*j) for i in range(5) for j in range(2)]
    rs=[];inputs={}
    for i,x in enumerate(anchors):
        q,z,c,g=features(x);r={'id':str(i),'q':q,'z':z,'c':c,'g':g,'y':q*2e-6};rs.append(r);inputs[r['id']]=x
    m=fit(rs);ok=lambda x:'PASS';near=dict(a,head_member_thickness_mm=5.1,member_outer_diameter_mm=30.1)
    need(infer(near,m,anchors,ok)['status']=='ABSTAIN','STRICT_POLICY_MUTATED')
    p=near_infer(near,m,anchors,ok,PRIMARY);need(p['support']=='LOCAL_RANGE_EXTRAPOLATION' and 'member_outer_diameter_mm' in p['outside_axis_fields'],'LOCAL_EXTRAPOLATION_NOT_LABELLED')
    need(near_infer(dict(a,target_preload_n=20000),m,anchors,ok,PRIMARY)['reason']=='GEOMETRY_OR_LOAD_PROXIMITY_EXCEEDED','LOAD_GUARD')
    need(near_infer(dict(a,thread_friction_coefficient=.2),m,anchors,ok,PRIMARY)['reason']=='FRICTION_PROXIMITY_EXCEEDED','FRICTION_GUARD')
    need(near_infer(dict(a,thread_designation='unknown'),m,anchors,ok,PRIMARY)['reason']=='UNOBSERVED_CATEGORY_COMBINATION','CATEGORY_GUARD')
    need(near_infer(a,m,anchors,lambda x:'REJECTED',PRIMARY)['reason']=='DA10_NOT_PASS','DA10_GUARD')
    # A query within individual ranges but not close to any single anchor is rejected.
    p1=dict(a,head_member_thickness_mm=5,target_preload_n=15000);p2=dict(a,head_member_thickness_mm=8,target_preload_n=10000)
    need('reason' in local_geometry_support(a,[p1,p2],PRIMARY),'MIXED_ANCHOR_LEAKAGE')
    folds=[]
    for g in sorted({r['g'] for r in rs}):
        tr=[r for r in rs if r['g']!=g];te=[r for r in rs if r['g']==g];folds.append((tr,te,fit(tr)))
    cv=score(rs,inputs,folds,ok);need(cv==score(rs,inputs,folds,ok) and cv['1.2']['predicted']>0,'GROUPED_PROXIMITY_REPLAY')
    need(score([],inputs,[(rs,[],m)],ok)['1.2']['coverage_fraction'] is None,'EMPTY_DIAGNOSTIC_TEST')
    try:run_n(Path('.'),False)
    except RuntimeError as err:need(str(err)=='EXPLICIT_OWNER_LOCAL_RESEARCH_AUTHORIZATION_REQUIRED','AUTHORIZATION_TEST')
    else:raise AssertionError('unauthorized experiment accepted')
    print('PASS: strict policy unchanged; local extrapolation explicit; one-anchor bounds; load, friction, category and DA10 vetoes; deterministic grouped coverage; empty cohort and authorization fixtures')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--owner-authorizes-local-research-experiment',action='store_true');args=p.parse_args()
    if args.self_test:test_n()
    else:run_n(args.root,args.owner_authorizes_local_research_experiment)
