"""M5H: cached diversified certificate targets, quarantined research observations.
Does not execute FEM, re-extract raw histories, train, or grant admission. Legacy
certificate families remain deferred, even when they have cached target fields.
"""
from pathlib import Path
from collections import Counter
from enum import Enum
import argparse, hashlib, importlib, json, math, re, sys, tempfile

ATLAS='docs/phase3_fem_atlas/atlas.json'
SNAP='docs/phase4/M5G_RECOVERED_PUBLIC_ATLAS_INPUT_SNAPSHOT_v1_1.json'
T7='docs/phase3_rom_dataset_bridge/member_shortening_v1.t7_target_bridge_closure.json'
TARGET='docs/phase3_rom_targets/member_shortening_v1.target_contract.json'
ADMISSION='docs/phase3_rom_dataset_admission/member_shortening_v1.admission_contract.json'
ORACLE='src/threadrom/factory/rom_dataset_holdout_protection.py'
POLICY='config/phase3_production_doe.toml'
APP='src/threadrom/factory/rom_dataset_applicability.py'
DOMAIN='docs/phase3_rom_dataset_admission/member_shortening_v1.supported_domain.json'
OUT='docs/phase4/M5H_CACHED_FEM_TARGET_OBSERVATIONS_v1.json'
PINS={ATLAS:'2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515',SNAP:'1556d4318242e85ca4a713f244fa2be08d93cf11ae40e966b18bfa948c7cbfac',T7:'7e604c14146b5bae902ffa107288328044bae0c3e926bfa51e85b61e5da8f1ad',TARGET:'b8fcf7519e1fe805f5093b9f3a0d01f53b64ba705b118e4d271677895e47a2bf',ADMISSION:'5d7b127345b89327624db560cf03c49fa40346a01491188540ffc797b44f5c11',ORACLE:'7bf599c5e248a9ec722b29c027bf61afdfd304c36a86c4929fb8a382776ce7c2',POLICY:'43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1',APP:'7ae9aaafe2efa8ebcca4cd7ec3dafe19fef7f7e1224a82593f87334e8d401d82',DOMAIN:'8e299508ddff12f92fce4fcae59a2bf034eb91dbffcf0b46db3646a6e0ccfbd6','src/threadrom/factory/fem_result_extraction.py':'657debfbb41a9fdee75d72f03250ca01f4c6f9fdf73224c79d1e58a0f3158b37'}
HEX=re.compile(r'[0-9a-f]{64}\Z')
KIND='DIVERSIFIED_FULL_PHYSICS_ACCEPTED'
DISP='GOVERNED_FULL_PHYSICS_ACCEPTED'
SCHEMA='threadrom.diversified_governed_physics_certificate.v1'
class Block(Exception): pass

def need(ok,reason):
    if not ok: raise Block(reason)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def read(root,rel,expected):
    need(type(rel) is str and type(expected) is str and HEX.fullmatch(expected) is not None,'INVALID_SOURCE_REFERENCE')
    # Resolve both sides: Windows TEMP can use an 8.3 alias or a junction.
    root = Path(root).resolve(strict=True)
    need(root.is_dir(), 'INVALID_REPOSITORY_ROOT')
    p = (root / rel).resolve(strict=True)
    need(p.is_relative_to(root) and p.is_file(), 'SOURCE_OUTSIDE_REPO')
    raw=p.read_bytes();need(digest(raw)==expected,'SOURCE_SHA_MISMATCH');return raw

def ident(row):return tuple(row[k] for k in ('case_id','case_hash','case_run_id'))
def finite(v):return type(v) in (float,int) and math.isfinite(v)
def primary(a):
    matches=[e for e in a['evidence'] if e['path']==a['primary_evidence_path']]
    need(len(matches)==1,'PRIMARY_EVIDENCE_AMBIGUOUS');return matches[0]

def bind(a,s,e,cert):
    need(cert.get('schema')==SCHEMA and cert.get('record_status')=='FINAL' and cert.get('disposition')==DISP,'CERTIFICATE_NOT_FINAL_ACCEPTED')
    need(ident(cert)==ident(a)==ident(s),'CASE_IDENTITY_MISMATCH')
    run=e['accepted_run_id'];trial=cert.get('trial_index')
    need(type(run) is str and bool(run) and cert.get('run_id')==run and type(trial) is int and trial>0,'ACCEPTED_EXECUTION_MISMATCH')
    ass=cert['assessment'];need(type(ass) is dict and ident(ass)==ident(a) and ass.get('run_id')==run and ass.get('trial_index')==trial,'ASSESSMENT_IDENTITY_MISMATCH')
    need(ass.get('record_status')=='FINAL','ASSESSMENT_NOT_FINAL')
    need(all(ass.get(k) is True for k in ('calibration_accepted','full_physics_accepted','full_physics_passed','all_hard_gates_passed')),'FULL_PHYSICS_NOT_ESTABLISHED')
    checks=ass['physics_checks'];need(type(checks) is list and all(type(x) is dict for x in checks),'HARD_GATE_SCHEMA')
    hard=[x for x in checks if x.get('kind')=='hard_gate']
    need(len(hard)==13 and len({x['name'] for x in hard})==13 and all(x.get('passed') is True for x in hard) and ass.get('hard_gate_count')==ass.get('hard_gates_passed')==13,'HARD_GATE_MISMATCH')
    need(ass.get('accepted_increment_count')==20,'INCREMENT_COUNT_MISMATCH')
    result=ass['physics_result_evidence']
    need(result.get('extraction_policy_id')=='complete_joint_semantic_results_v1' and type(result.get('return_code')) is int and result['return_code']==0,'EXTRACTION_POLICY_OR_EXIT_MISMATCH')
    need(type(result.get('accepted_increments')) is list and len(result['accepted_increments'])==20,'ACCEPTED_HISTORY_MISMATCH')
    d=result['deformation_state'];y=d['member_shortening_mm'];head=d['head_bearing_mean_uz_mm'];nut=d['nut_bearing_mean_uz_mm']
    need(finite(y) and y!=0 and finite(head) and finite(nut) and math.isclose(y,head-nut,rel_tol=1e-10,abs_tol=1e-12),'TARGET_FORMULA_MISMATCH')
    return {'case_id':a['case_id'],'case_hash':a['case_hash'],'case_run_id':a['case_run_id'],'run_id':run,'trial_index':trial,'engineering_inputs':s['engineering_inputs'],'input_source':s['input_source'],'target':{'response_id':'member_shortening','unit':'mm','value':y,'source_field':'assessment.physics_result_evidence.deformation_state.member_shortening_mm'},'source':{'path':e['path'],'sha256':e['sha256'],'kind':e['kind']},'da10':'PASS_REPLAY','da11':'SOURCE_INSPECTION_ALLOWED','da08':'NOT_EVALUATED_BY_M5H','status':'CACHED_OBSERVATION_QUARANTINED_NOT_ADMITTED'}

def collect(root,atlas,snapshot,oracle,decision,evaluate,domain,reader=read):
    aa=atlas['cases'];ss=snapshot['rows'];need(len(aa)==len(ss)==43,'POPULATION_COUNT_MISMATCH')
    idx={ident(a):a for a in aa};need(len(idx)==43 and len({a['case_hash'] for a in aa})==43 and len({a['case_id'] for a in aa})==43,'ATLAS_DUPLICATE')
    need(set(idx)=={ident(s) for s in ss} and len({ident(s) for s in ss})==43,'SNAPSHOT_IDENTITY_MISMATCH')
    need(Counter(s['da10_replay'] for s in ss)=={'PASS':35,'REJECTED':8},'DA10_COUNTS_MISMATCH')
    out=[];counts=Counter();families=Counter()
    for s in sorted(ss,key=lambda r:r['case_hash']):
        if s['da10_replay']!='PASS':counts['DA10_EXCLUDED']+=1;continue
        a=idx[ident(s)]
        # Never open target-bearing evidence until the exact case passes the live oracle.
        try: d=oracle(repo_root=root,expected_atlas_sha256=PINS[ATLAS],expected_policy_sha256=PINS[POLICY],case_id=a['case_id'],case_hash=a['case_hash'])
        except Exception:raise Block('DA11_ORACLE_FAILED') from None
        need(type(d) is decision,'INVALID_DA11_DECISION')
        if d is not decision.SOURCE_INSPECTION_ALLOWED:counts['DA11_NOT_ALLOWED']+=1;continue
        try:
            need(evaluate(engineering_inputs=s['engineering_inputs'],supported_domain=domain).decision.value=='PASS','DA10_CASE_REPLAY_DRIFT')
            e=primary(a)
            if e['kind']!=KIND:
                families[e['kind'] if e['kind'] in ('PRODUCTION_DOE_ACCEPTED_EVIDENCE','CROSS_SIZE_PHYSICS_CERTIFICATE','INDEPENDENT_GOVERNED_PHYSICS_CERTIFICATE') else 'OTHER_LEGACY_KIND']+=1
                counts['LEGACY_ADAPTER_REQUIRED']+=1;continue
            need(e['disposition']==DISP,'ATLAS_DISPOSITION_MISMATCH')
            cert=json.loads(reader(root,e['path'],e['sha256']))
            out.append(bind(a,s,e,cert));counts['CACHED_BOUND']+=1
        except Block as ex:counts['DEFERRED_'+str(ex)]+=1
        except (KeyError,TypeError,ValueError,OSError):counts['DEFERRED_UNSUPPORTED_SOURCE_SCHEMA_OR_IO']+=1
    need(sum(counts.values())==43,'ACCOUNTING_MISMATCH');return out,dict(sorted(counts.items())),dict(sorted(families.items()))

def write_once(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();h=digest(raw);side=Path(str(path)+'.sha256')
    if path.exists() or side.exists():need(path.is_file() and side.is_file() and path.read_bytes()==raw and side.read_text('ascii').strip()==h,'OUTPUT_CONFLICT')
    else:
        with path.open('xb') as f:f.write(raw)
        with side.open('x',encoding='ascii') as f:f.write(h+'\n')
    return h

def live(root):
    root=root.resolve(strict=True);p={k:read(root,k,v) for k,v in PINS.items()}
    t7=json.loads(p[T7]);need(t7['bridge_proof']['canonical_bridge_sha256']=='ef8d3341379b9ca542277040cc76590b941f63d8acefabec330c0437436f2a4f','T7_BRIDGE_DIGEST_DRIFT')
    snap=json.loads(p[SNAP]);need(snap['status']=='QUARANTINED_INPUTS_ONLY_NOT_ADMITTED','INPUT_SNAPSHOT_STATUS_DRIFT')
    sys.path.insert(0,str(root/'src'))
    def imp(rel,name):
        m=importlib.import_module(name);need(Path(m.__file__).resolve()==(root/rel).resolve(),'MODULE_ORIGIN_DRIFT');return m
    o=imp(ORACLE,'threadrom.factory.rom_dataset_holdout_protection');a=imp(APP,'threadrom.factory.rom_dataset_applicability')
    print('PASS: M5G, corrected T7, atlas, target, extractor and DA10/DA11 pins')
    rows,counts,families=collect(root,json.loads(p[ATLAS]),snap,o.evaluate_member_shortening_holdout_protection,o.HoldoutProtectionDecision,a.evaluate_rom_case_applicability,json.loads(p[DOMAIN]))
    print('Candidate dispositions:',counts);print('Deferred legacy families:',families)
    need(bool(rows),'NO_CACHED_TARGETS_BOUND')
    payload={'schema':'threadrom.phase4.m5h.cached_target_observations.v1','status':'QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','source_pins':PINS,'counts':counts,'legacy_families':families,'rows':rows,'governance':{'dataset_admitted':False,'training_authorized':False,'partitions_assigned':False,'numerical_certification_issued':False,'model_deployable':False},'limitation':'Cached diversified certificate assessment only; not a replay of the full T7 payload or independent DA05/06 certification. Legacy evidence requires separate source adapters.'}
    h=write_once(root/OUT,payload);print('BOUND REAL CACHED TARGETS:',len(rows));print('OUTPUT:',OUT);print('SHA256:',h);print('NO SOLVER / NO RAW REEXTRACTION / NO ADMISSION / NO TRAINING')

def self_test():
    import copy
    ids={'case_id':'A','case_hash':'a'*64,'case_run_id':'R'};e={'accepted_run_id':'R1','path':'fixture.json','sha256':'b'*64,'kind':KIND,'disposition':DISP};a=ids|{'primary_evidence_path':e['path'],'evidence':[e]};s=ids|{'engineering_inputs':{},'input_source':{},'da10_replay':'PASS'}
    ass=ids|{'run_id':'R1','trial_index':1,'record_status':'FINAL','calibration_accepted':True,'full_physics_accepted':True,'full_physics_passed':True,'all_hard_gates_passed':True,'hard_gate_count':13,'hard_gates_passed':13,'accepted_increment_count':20,'physics_checks':[{'name':str(i),'kind':'hard_gate','passed':True} for i in range(13)],'physics_result_evidence':{'extraction_policy_id':'complete_joint_semantic_results_v1','return_code':0,'accepted_increments':list(range(20)),'deformation_state':{'head_bearing_mean_uz_mm':0.02,'nut_bearing_mean_uz_mm':0.01,'member_shortening_mm':0.01}}}
    cert=ids|{'schema':SCHEMA,'record_status':'FINAL','disposition':DISP,'run_id':'R1','trial_index':1,'assessment':ass};need(bind(a,s,e,cert)['target']['value']==.01,'TEST_BIND')
    for change in ('case_hash','run_id','record_status','formula','gate','history'):
        c=copy.deepcopy(cert)
        if change in ('case_hash','run_id','record_status'):c[change]='wrong'
        elif change=='formula':c['assessment']['physics_result_evidence']['deformation_state']['member_shortening_mm']=.02
        elif change=='gate':c['assessment']['physics_checks'][0]['passed']=False
        else:c['assessment']['physics_result_evidence']['accepted_increments']=[]
        try:bind(a,s,e,c)
        except Block:pass
        else:raise AssertionError(change)
    class D(Enum):SOURCE_INSPECTION_ALLOWED=1;DENIED=2
    aa=[];ss=[]
    for i in range(43):
        identity={'case_id':str(i),'case_hash':f'{i:064x}','case_run_id':f'run{i}'}
        aa.append(a|identity);ss.append(s|identity|{'da10_replay':'PASS' if i<35 else 'REJECTED'})
    def forbidden(*args):raise AssertionError('target source opened after denial')
    rows,counts,_=collect(Path('.'),{'cases':aa},{'rows':ss},lambda **kw:D.DENIED,D,None,None,forbidden)
    need(not rows and counts=={'DA10_EXCLUDED':8,'DA11_NOT_ALLOWED':35},'TEST_DENIAL')
    # Mixed population: bind one genuine-shaped fixture; defer other families
    # without opening their target sources or the eight DA10-excluded rows.
    from types import SimpleNamespace
    aa[0]=a|{k:aa[0][k] for k in ('case_id','case_hash','case_run_id')}
    fixture=copy.deepcopy(cert);fixture.update(dict(zip(('case_id','case_hash','case_run_id'),ident(aa[0]))));fixture['assessment'].update(dict(zip(('case_id','case_hash','case_run_id'),ident(aa[0]))))
    for i in range(1,43):aa[i]=aa[i]|{'evidence':[e|{'kind':'PRODUCTION_DOE_ACCEPTED_EVIDENCE'}]}
    calls=[]
    def source_reader(*args):calls.append(args);return json.dumps(fixture).encode()
    rows,counts,_=collect(Path('.'),{'cases':aa},{'rows':ss},lambda **kw:D.SOURCE_INSPECTION_ALLOWED,D,lambda **kw:SimpleNamespace(decision=SimpleNamespace(value='PASS')),{},source_reader)
    need(len(rows)==len(calls)==1 and counts=={'CACHED_BOUND':1,'DA10_EXCLUDED':8,'LEGACY_ADAPTER_REQUIRED':34},'TEST_MIXED_POPULATION')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'test.json';need(write_once(p,{'x':1})==write_once(p,{'x':1}),'TEST_WRITE')
        source=Path(td)/'source.json';source.write_bytes(b'{}');need(read(Path(td),'source.json',digest(b'{}'))==b'{}','TEST_PIN')
        # Reproduce an unresolved root alias on any OS without needing symlink privileges.
        child = Path(td)/'nested'; child.mkdir()
        alias = child/'..'
        need(read(alias,'source.json',digest(b'{}'))==b'{}','TEST_ROOT_ALIAS')
        # Verify canonicalizing the root has not relaxed traversal protection.
        try:read(child,'../source.json',digest(b'{}'))
        except Block as exc:need(str(exc)=='SOURCE_OUTSIDE_REPO','TEST_ESCAPE_REASON')
        else:raise AssertionError('outside source accepted')
        try:read(child,str(source.resolve()),digest(b'{}'))
        except Block as exc:need(str(exc)=='SOURCE_OUTSIDE_REPO','TEST_ABSOLUTE_ESCAPE_REASON')
        else:raise AssertionError('outside absolute source accepted')
        # Exercise a symlink alias and an escaping symlink if supported by the host.
        link = child/'alias'
        try:link.symlink_to(Path(td).resolve(),target_is_directory=True)
        except (OSError,NotImplementedError):print('NOTE: optional symlink fixture unavailable on this host')
        else:
            need(read(link,'source.json',digest(b'{}'))==b'{}','TEST_SYMLINK_ROOT_ALIAS')
            try:read(child,'alias/source.json',digest(b'{}'))
            except Block as exc:need(str(exc)=='SOURCE_OUTSIDE_REPO','TEST_SYMLINK_ESCAPE_REASON')
            else:raise AssertionError('escaping symlink accepted')
        try:read(Path(td),'source.json','0'*64)
        except Block:pass
        else:raise AssertionError('hash mismatch accepted')
    print('PASS: cached target formula, exact identities, hard gates, history, denial-before-read, mixed population, source pins and write-once fixtures')
    print('PASS: canonical root aliases and outside-root traversal rejection')

# M5I: preserve M5H and extend through known historical evidence families.
from dataclasses import asdict, is_dataclass
from unittest.mock import patch
import os

PREVIOUS=OUT
OUTPUT='docs/phase4/M5I_REAL_FEM_TARGET_OBSERVATIONS_v1.json'
C01='src/threadrom/factory/production_doe_c01_physics.py'
ASSESS='src/threadrom/factory/adaptive_fem_physics_assessment.py'
EXTRACT='src/threadrom/factory/fem_result_extraction.py'
PINS.update({PREVIOUS:'1f0e9ea28f3f27c3d101a09cbdbd80c3869470c1852947e758397bba56febe36',C01:'5814b2392aae161726ac6c092cb1e3111d974a0e67b269590db2781b0c9093c2',ASSESS:'038b941351f9f4c4c501ec98f5e195b6e2b310b6accc0ad316a733b6dc16c2c5'})

def target_from_result(r):
    if is_dataclass(r):
        d=r.deformation_state
        d=asdict(d) if is_dataclass(d) else d
        rc=r.return_code; hist=r.accepted_increments; policy=r.extraction_policy_id
    else:
        d=r['deformation_state'];rc=r['return_code'];hist=r['accepted_increments'];policy=r['extraction_policy_id']
    need(type(rc) is int and rc==0 and policy=='complete_joint_semantic_results_v1','EXTRACTION_POLICY_OR_EXIT_MISMATCH')
    need(isinstance(hist,(tuple,list)) and len(hist)==20,'ACCEPTED_HISTORY_MISMATCH')
    y=d['member_shortening_mm']; h=d['head_bearing_mean_uz_mm'];n=d['nut_bearing_mean_uz_mm']
    need(all(finite(v) for v in (y,h,n)) and y!=0 and math.isclose(y,h-n,rel_tol=1e-10,abs_tol=1e-12),'TARGET_FORMULA_MISMATCH')
    return y

def row_for(a,s,e,trial,y,grade,field,extra=None):
    need(ident(a)==ident(s) and type(trial) is int and trial>0,'ROW_IDENTITY_MISMATCH')
    return {'case_id':a['case_id'],'case_hash':a['case_hash'],'case_run_id':a['case_run_id'],'run_id':e['accepted_run_id'],'trial_index':trial,'engineering_inputs':s['engineering_inputs'],'input_source':s['input_source'],'target':{'response_id':'member_shortening','unit':'mm','value':y,'source_field':field},'source':{'path':e['path'],'sha256':e['sha256'],'kind':e['kind']},'da10':'PASS_REPLAY','da11':'SOURCE_INSPECTION_ALLOWED','da08':'NOT_EVALUATED_BY_M5I','status':'RESEARCH_OBSERVATION_QUARANTINED_NOT_ADMITTED','physics_evidence_grade':grade,'replay_provenance':extra or {}}

def cross_bind(a,s,e,c):
    need(e['kind']=='CROSS_SIZE_PHYSICS_CERTIFIED','CROSS_KIND')
    need(c['case_hash']==a['case_hash'] and c['case_run_id']==a['case_run_id'] and c['sentinel_id']==a['case_id'],'CROSS_CASE_MISMATCH')
    need(c['accepted_run_id']==e['accepted_run_id'] and c['overall_disposition']==e['disposition'],'CROSS_EXECUTION_MISMATCH')
    checks=c['physics_acceptance']['checks'];hard=[x for x in checks if x['kind']=='hard_gate']
    need(len(hard)==13 and len({x['name'] for x in hard})==13 and all(x['passed'] is True for x in hard),'CROSS_HARD_GATES_NOT_VERIFIED')
    return row_for(a,s,e,c['accepted_trial_index'],target_from_result(c['physics_result_evidence']),'ATLAS_PINNED_CROSS_SIZE_13_RECORDED_GATES','physics_result_evidence.deformation_state.member_shortening_mm')

def c01_identity(a,e,c):
    need(c.get('record_status')=='FINAL','C01_NOT_FINAL')
    if e['kind']=='CALIBRATION_ACCEPTED':
        need(ident(c['case'])==ident(a) and c['overall_disposition']==e['disposition'],'C01_CASE_MISMATCH')
        ac=c['accepted_calibration'];need(ac['accepted_run_id']==e['accepted_run_id'] and ac['decision']['disposition']=='accept','C01_CALIBRATION_MISMATCH')
        return ac['accepted_trial_index']
    need(e['kind']=='13_HARD_GATES_CERTIFIED' and ident(c)==ident(a) and c['run_id']==e['accepted_run_id'] and c['disposition']==e['disposition']=='GOVERNED_13_HARD_GATES_CERTIFIED' and c['governed_hard_gates_passed']==13,'C01_CERTIFICATE_MISMATCH')
    return c['trial_index']

# This guard is defense in depth around the reviewed read-only Python replay,
# not an operating-system sandbox. Only active while invoking the assessor.
_GUARD=False

def audit(event,args):
    if not _GUARD:return
    if event=='open':
        _,mode,flags=args
        if (isinstance(mode,str) and any(x in mode for x in 'wax+')) or (isinstance(flags,int) and flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)):
            raise Block('REPLAY_WRITE_FORBIDDEN')
    if event in ('subprocess.Popen','os.system','os.startfile','os.startfile/2','os.exec','os.spawn','os.posix_spawn','os.remove','os.rename','os.mkdir','os.rmdir','os.link','os.symlink','os.chmod','os.truncate','shutil.copyfile','shutil.rmtree'):
        raise Block('REPLAY_MUTATION_OR_LAUNCH_FORBIDDEN')

def replay_c01(root,a,s,e,c,mod,physics,extract):
    global _GUARD
    trial=c01_identity(a,e,c);need(type(trial) is int and trial>0,'C01_TRIAL_INVALID')
    run=e['accepted_run_id']; real_assess=physics.assess_verified_completed_fem;real_extract=extract.extract_fem_physics_result_evidence
    need(mod.assess_verified_completed_fem is real_assess and physics.extract_fem_physics_result_evidence is real_extract,'C01_FUNCTION_ORIGIN_DRIFT')
    capture=[];contexts=[]
    def checked_assess(**kw):
        need(not contexts and kw['expected_run_id']==run and kw['expected_case_hash']==a['case_hash'],'C01_REPLAY_WRONG_RUN')
        manifest=Path(kw['manifest_path']).resolve(strict=True)
        need(manifest.is_relative_to(root) and manifest.parent== (root/a['primary_run_directory']).resolve(strict=True),'C01_MANIFEST_LOCATION_MISMATCH')
        contexts.append({'manifest_path':manifest.relative_to(root).as_posix(),'manifest_sha256':digest(manifest.read_bytes()),'deck_sha256':kw['expected_deck_sha256']})
        return real_assess(**kw)
    def checked_extract(**kw):
        need(len(contexts)==1 and not capture,'C01_EXTRACTION_CONTEXT_MISMATCH')
        result=real_extract(**kw);capture.append(target_from_result(result));return result
    with patch.object(mod,'assess_verified_completed_fem',checked_assess),patch.object(physics,'extract_fem_physics_result_evidence',checked_extract):
        _GUARD=True
        try:report=mod.assess_c01_saved_trial(repo_root=root,case_id=a['case_id'])
        finally:_GUARD=False
    need(len(contexts)==len(capture)==1 and report['case_id']==a['case_id'] and report['run_id']==run and report['trial_index']==trial,'C01_REPLAY_IDENTITY_MISMATCH')
    hard=[x for x in report['physics_checks'] if x['kind']=='hard_gate']
    passed=len(hard)==13 and len({x['name'] for x in hard})==13 and all(x['passed'] is True for x in hard) and not report['failed_governed_checks'] and report['equilibrium_status']=='pass' and report['physics_gates']=='PASS_PENDING_INDEPENDENT_CERTIFICATION'
    grade='C01_REPLAY_13_GATES_PASS_NOT_NEW_CERTIFICATION' if passed else 'C01_REPLAY_PHYSICS_NOT_FULLY_PASSED_EXCLUDE_FROM_TRAINING'
    if e['kind']=='13_HARD_GATES_CERTIFIED':need(passed,'C01_CERTIFIED_PHYSICS_REPLAY_MISMATCH')
    return row_for(a,s,e,trial,capture[0],grade,'verified_extractor.deformation_state.member_shortening_mm',contexts[0]|{'assessor_sha256':PINS[C01],'physics_assessor_sha256':PINS[ASSESS],'extractor_sha256':PINS[EXTRACT],'hard_gate_count':len(hard),'hard_gates_passed':sum(x['passed'] is True for x in hard)})

def live_i(root):
    root=root.resolve(strict=True)
    # Verify M5H bytes only AFTER fresh clearance for its entire possible population.
    raw={k:read(root,k,v) for k,v in PINS.items() if k!=PREVIOUS}
    atlas=json.loads(raw[ATLAS]);snap=json.loads(raw[SNAP]);domain=json.loads(raw[DOMAIN]);ss=snap['rows'];aa=atlas['cases'];idx={ident(a):a for a in aa}
    need(len(aa)==len(ss)==len(idx)==43 and len({ident(s) for s in ss})==43 and set(idx)=={ident(s) for s in ss},'POPULATION_IDENTITY_DRIFT')
    need(Counter(s['da10_replay'] for s in ss)=={'PASS':35,'REJECTED':8},'DA10_COUNTS_MISMATCH')
    sys.path.insert(0,str(root/'src'))
    def imp(rel):
        name=rel.removeprefix('src/').removesuffix('.py').replace('/','.')
        m=importlib.import_module(name);need(Path(m.__file__).resolve()==(root/rel).resolve(),'MODULE_ORIGIN_DRIFT');return m
    oracle=imp(ORACLE);app=imp(APP)
    allowed=[]
    for s in ss:
        if s['da10_replay']!='PASS':continue
        a=idx[ident(s)];decision=oracle.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=PINS[ATLAS],expected_policy_sha256=PINS[POLICY],case_id=a['case_id'],case_hash=a['case_hash'])
        need(type(decision) is oracle.HoldoutProtectionDecision and decision is oracle.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'DA11_CLEARANCE_CHANGED_STOP_BEFORE_SNAPSHOT_READ')
        need(app.evaluate_rom_case_applicability(engineering_inputs=s['engineering_inputs'],supported_domain=domain).decision.value=='PASS','DA10_CASE_REPLAY_DRIFT')
        allowed.append(s)
    prev=json.loads(read(root,PREVIOUS,PINS[PREVIOUS]));need(prev['status']=='QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED' and len(prev['rows'])==14,'M5H_STATUS_DRIFT')
    byid={ident(s):s for s in allowed};old={ident(r):r for r in prev['rows']};need(len(old)==14 and set(old)<=set(byid),'M5H_IDENTITY_DRIFT')
    for i,r in old.items():
        a=idx[i];s=byid[i];e=primary(a)
        need(r==bind(a,s,e,json.loads(read(root,e['path'],e['sha256']))),'M5H_REPLAY_DRIFT')
    print('PASS: 14/14 original cached observations replayed; 35 fresh DA11 source clearances and DA10 replays')
    mod=imp(C01);physics=imp(ASSESS);extract=imp(EXTRACT)
    sys.addaudithook(audit)
    rows=[r|{'physics_evidence_grade':'DIVERSIFIED_ATLAS_PINNED_13_RECORDED_GATES'} for r in old.values()];counts=Counter({'M5H_RETAINED':14,'DA10_EXCLUDED':8});families=Counter()
    for s in sorted(allowed,key=lambda x:x['case_hash']):
        i=ident(s)
        if i in old:continue
        a=idx[i];e=primary(a);kind=e['kind'];families[kind]+=1
        print('Recovering remaining candidate',sum(families.values()),'/ 21:',kind,flush=True)
        try:
            c=json.loads(read(root,e['path'],e['sha256']))
            if kind==KIND:r=bind(a,s,e,c)|{'physics_evidence_grade':'DIVERSIFIED_ATLAS_PINNED_13_RECORDED_GATES'}
            elif kind=='CROSS_SIZE_PHYSICS_CERTIFIED':r=cross_bind(a,s,e,c)
            elif kind in ('CALIBRATION_ACCEPTED','13_HARD_GATES_CERTIFIED'):r=replay_c01(root,a,s,e,c,mod,physics,extract)
            else:raise Block('UNSUPPORTED_ATLAS_KIND')
            rows.append(r);counts['NEW_BOUND']+=1;print('  BOUND:',r['physics_evidence_grade'],flush=True)
        except Block as exc:counts['DEFERRED_'+str(exc)]+=1;print('  DEFERRED:',str(exc),flush=True)
        except KeyError as exc:
            key=str(exc.args[0]);reason='MISSING_FIELD_'+key if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',key) else 'MISSING_FIELD';counts['DEFERRED_'+reason]+=1;print('  DEFERRED:',reason,flush=True)
        except (ValueError,TypeError,OSError,RuntimeError,AttributeError) as exc:counts['DEFERRED_'+type(exc).__name__]+=1;print('  DEFERRED:',type(exc).__name__,flush=True)
    need(sum(counts.values())==43 and len({ident(r) for r in rows})==len(rows),'ACCOUNTING_DRIFT')
    grades=Counter(r['physics_evidence_grade'] for r in rows)
    payload={'schema':'threadrom.phase4.m5i.real_fem_target_observations.v1','status':'QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','source_pins':PINS,'counts':dict(counts),'remaining_source_families':dict(families),'physics_evidence_grades':dict(grades),'rows':sorted(rows,key=lambda x:x['case_hash']),'governance':{'dataset_admitted':False,'training_authorized':False,'partitions_assigned':False,'numerical_certification_issued':False,'model_deployable':False},'limitation':'Historical cached and deterministic saved-run extraction observations only. DA08, separate training release and blind validation remain unresolved. Physics-failed rows excluded from any future training.'}
    h=write_once(root/OUTPUT,payload);print('Candidate dispositions:',dict(counts));print('Physics evidence grades:',dict(grades));print('TOTAL REAL TARGETS BOUND:',len(rows),'/ 35');print('OUTPUT:',OUTPUT);print('SHA256:',h);print('NO SOLVER LAUNCH / NO NEW CERTIFICATION / NO ADMISSION / NO TRAINING')

def self_i():
    self_test()
    from types import SimpleNamespace
    from dataclasses import dataclass
    @dataclass
    class Deform:
        member_shortening_mm:float=.01
        head_bearing_mean_uz_mm:float=.02
        nut_bearing_mean_uz_mm:float=.01
    @dataclass
    class Result:
        deformation_state:Deform
        return_code:int=0
        accepted_increments:tuple=tuple(range(20))
        extraction_policy_id:str='complete_joint_semantic_results_v1'
    need(target_from_result(Result(Deform()))==.01,'TEST_TYPED_RESULT')
    ids={'case_id':'A','case_hash':'a'*64,'case_run_id':'R'};a=ids|{'primary_run_directory':'run'};s=ids|{'engineering_inputs':{},'input_source':{}};e={'kind':'CALIBRATION_ACCEPTED','accepted_run_id':'R1','path':'fixture.json','sha256':'b'*64,'disposition':'ACCEPTED'};c={'record_status':'FINAL','case':ids,'overall_disposition':'ACCEPTED','accepted_calibration':{'accepted_run_id':'R1','accepted_trial_index':1,'decision':{'disposition':'accept'}}}
    need(c01_identity(a,e,c)==1,'TEST_C01_IDENTITY')
    with tempfile.TemporaryDirectory() as td:
        root=Path(td).resolve();(root/'run').mkdir();manifest=root/'run'/'manifest.json';manifest.write_text('{}')
        ext=SimpleNamespace(extract_fem_physics_result_evidence=lambda **kw:Result(Deform()))
        phy=SimpleNamespace(extract_fem_physics_result_evidence=ext.extract_fem_physics_result_evidence)
        def assessor(**kw):return phy.extract_fem_physics_result_evidence()
        phy.assess_verified_completed_fem=assessor
        mod=SimpleNamespace(assess_verified_completed_fem=assessor)
        def saved(**kw):
            mod.assess_verified_completed_fem(expected_run_id='R1',expected_case_hash='a'*64,manifest_path=manifest,expected_deck_sha256='c'*64)
            return {'case_id':'A','run_id':'R1','trial_index':1,'physics_checks':[{'kind':'hard_gate','name':str(i),'passed':True} for i in range(13)],'failed_governed_checks':[],'equilibrium_status':'pass','physics_gates':'PASS_PENDING_INDEPENDENT_CERTIFICATION'}
        mod.assess_c01_saved_trial=saved
        sys.addaudithook(audit)
        r=replay_c01(root,a,s,e,c,mod,phy,ext);need(r['target']['value']==.01 and r['physics_evidence_grade'].startswith('C01_REPLAY_13'),'TEST_REPLAY')
        need(mod.assess_verified_completed_fem is assessor,'TEST_RESTORE')
        wrong=c|{'accepted_calibration':c['accepted_calibration']|{'accepted_run_id':'wrong'}}
        try:replay_c01(root,a,s,e,wrong,mod,phy,ext)
        except Block:pass
        else:raise AssertionError('wrong run accepted')
        def forbidden(**kw): (root/'forbidden').write_text('x')
        mod.assess_c01_saved_trial=forbidden
        try:replay_c01(root,a,s,e,c,mod,phy,ext)
        except Block as ex:need(str(ex)=='REPLAY_WRITE_FORBIDDEN','TEST_WRITE_GUARD')
        else:raise AssertionError('write not blocked')
        need(not (root/'forbidden').exists() and mod.assess_verified_completed_fem is assessor,'TEST_RESTORE_AFTER_EXCEPTION')
    print('PASS: typed extractor result, legacy identity, capture/restoration, read-only replay write guard')

if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--root',type=Path);g.add_argument('--self-test',action='store_true');args=p.parse_args()
    try:
        if args.self_test:self_i()
        else:live_i(args.root)
    except (Block,KeyError,TypeError,ValueError,OSError,ImportError,RuntimeError) as e:
        print('STOP: M5I',str(e) if isinstance(e,Block) else type(e).__name__);sys.exit(1)
