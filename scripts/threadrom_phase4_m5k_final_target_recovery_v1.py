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


# M5J: independent historical manifest route, not a Gate-0 assessor bypass.
import tomllib, traceback
from contextlib import redirect_stdout, redirect_stderr
import io

M5I=OUTPUT
M5I_SHA='6eb1ca1e8b45bc1b54ad3cd0cdcae697ee1bb0fa89049769cd412670d41df596'
OUTPUT_J='docs/phase4/M5J_MANIFEST_BOUND_TARGET_OBSERVATIONS_v1.json'
PROPOSAL='docs/phase3_diversified_doe/design_proposal.json'
DDOE='config/phase3_diversified_doe.toml'
CFG_PINS={
 'config/complete_joint_boundary_regions.toml':'f14e0b3b23208ab10c2ea42104cc4e1ad099dc7fa7e34bccb48190d70cad19ff',
 'config/complete_joint_calculix_transfer.toml':'121af0418b5ed9b7970c4b22ebb7f518f09b730444712955f277059622ba3283',
 'config/complete_joint_contact.toml':'20166d76272dce2d2afaecccd1ebae022621c8710d53cc7d33604c0f8a3fd0ac',
 'config/complete_joint_preload.toml':'2e5af364e52552ee3b683414842d8ee2a50d5bdb111a9e7dea2cc00037115da9',
 'config/fem_result_extraction.toml':'0cafea92a4f3d4e1daf14dfb9b14993ece9664e7cfb13ec33e14d9706ad1f428',
}
J_PINS={k:v for k,v in PINS.items() if k!=PREVIOUS}
J_PINS.update(CFG_PINS|{PROPOSAL:'a386da9648af88b5577386efdc16643b0b099fe2614c2bcc18c0e8973d141e1e',DDOE:'6d0e45c109b1ba0a279ec0f06467ea91392760171b9a91bf0467d763896108d9'})
PILOT_CERT='cc97d842aa914cc5ec0ad5c13bf7fc9bf1fa6dc9a2635acfbc94a7f1cc614397'
PILOT_PREP='416a3b5c46a2bf4b4cef85a641f56be09f9cefc61384749d758e118e68e80a77'
PILOT_MANIFEST='b7240a132f2db3796aa34f5f4942b08308e9cee2db1c474f8e06230bc9add4a5'
CAL_GRADE='CALIBRATION_ACCEPTED_TARGET_REEXTRACTED_FULL_PHYSICS_UNVERIFIED'
PILOT_GRADE='PILOT_ATLAS_PINNED_FULL_PHYSICS_TARGET_REEXTRACTED_NOT_NEW_CERTIFICATION'

def path_pin(root,rel,sha,size=None):
    need(type(rel) is str and type(sha) is str and HEX.fullmatch(sha) is not None,'INVALID_ARTIFACT_REFERENCE')
    p=(root/rel).resolve(strict=True)
    need(p.is_relative_to(root) and p.is_file(),'ARTIFACT_OUTSIDE_REPO')
    if size is not None:need(type(size) is int and p.stat().st_size==size,'ARTIFACT_SIZE_DRIFT')
    with p.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    need(actual==sha,'ARTIFACT_SHA_DRIFT')
    return p

def same_trial(tr,run,trial,dt):
    return isinstance(tr,dict) and tr.get('run_id')==run and type(tr.get('trial_index')) is int and tr['trial_index']==trial and finite(tr.get('delta_temperature_c')) and math.isclose(tr['delta_temperature_c'],dt,rel_tol=0,abs_tol=1e-10)

def calibration_route(root,a,e,c):
    trial=c01_identity(a,e,c);run=e['accepted_run_id'];ac=c['accepted_calibration'];dt=ac['accepted_delta_temperature_c']
    need(type(trial) is int and trial>0 and finite(dt),'ACCEPTED_TRIAL_THERMAL_INVALID')
    history=[h for h in c['calibration_history'] if same_trial(h.get('trial'),run,trial,dt)]
    need(len(history)==1,'ACCEPTED_HISTORY_NOT_UNIQUE');h=history[0]
    need(h['evaluation']['decision']['disposition']=='accept','HISTORY_CALIBRATION_NOT_ACCEPTED')
    mp=path_pin(root,h['manifest_relative_path'],h['manifest_sha256'])
    pp=path_pin(root,h['preparation_record_relative_path'],h['preparation_record_sha256'])
    run_dir=(root/a['primary_run_directory']).resolve(strict=True)
    need(mp.parent==pp.parent==run_dir and run_dir.is_relative_to(root) and mp.name=='fem_run_manifest.json','ACCEPTED_ARTIFACT_DIRECTORY_MISMATCH')
    prep=json.loads(pp.read_bytes());pc=prep['case']
    need(prep.get('record_status')=='FINAL' and pc.get('case_id')==a['case_id'] and pc.get('case_hash')==a['case_hash'],'PREPARATION_CASE_MISMATCH')
    base=[pc[k] for k in ('case_run_id','canonical_case_run_id','run_id') if k in pc]
    need(a['case_run_id'] in base,'PREPARATION_BASE_RUN_MISMATCH')
    trs=[prep[k] for k in ('next_trial','trial','trial_1') if k in prep]
    need(any(same_trial(t,run,trial,dt) for t in trs),'PREPARATION_TRIAL_MISMATCH')
    deck=prep['deck'];need(finite(deck.get('delta_temperature_c')) and math.isclose(deck['delta_temperature_c'],dt,abs_tol=1e-10,rel_tol=0),'DECK_THERMAL_MISMATCH')
    mesh_ref=prep.get('prepared_artifacts') or prep.get('certified_prepared_artifacts')
    need(isinstance(mesh_ref,dict),'PREPARATION_MESH_REFERENCE_MISSING')
    mesh=path_pin(root,mesh_ref['mesh_relative_path'],mesh_ref['mesh_sha256'])
    return {'trial':trial,'dt':dt,'manifest':mp,'manifest_sha':h['manifest_sha256'],'preparation':pp,'preparation_sha':h['preparation_record_sha256'],'mesh':mesh,'mesh_sha':mesh_ref['mesh_sha256'],'deck':deck,'dat_sha':h['dat_sha256']}

def manifest_files(root,a,e,route):
    m=json.loads(route['manifest'].read_bytes());run=e['accepted_run_id']
    need(m.get('run_id')==run and m.get('case_hash')==a['case_hash'],'MANIFEST_IDENTITY_MISMATCH')
    need(m.get('disposition')=='succeeded' and m.get('job_finished') is True and type(m.get('return_code')) is int and m['return_code']==0,'MANIFEST_NOT_CLEAN_SUCCESS_REQUIRES_ADJUDICATION_ADAPTER')
    need(m.get('accepted_increment_count')==20,'MANIFEST_HISTORY_COUNT_MISMATCH')
    result={}; hashes={}
    for role in ('frd','dat','sta','stdout','input_deck'):
        matches=[x for x in m['artifacts'] if x.get('role')==role]
        need(len(matches)==1,'MANIFEST_ARTIFACT_NOT_UNIQUE_'+role);x=matches[0]
        if role=='input_deck':need(x['sha256']==route['deck']['sha256'],'MANIFEST_DECK_SHA_MISMATCH')
        if role=='dat' and route.get('dat_sha') is not None:need(x['sha256']==route['dat_sha'],'HISTORY_DAT_SHA_MISMATCH')
        p=path_pin(root,x['relative_path'],x['sha256'],x.get('size_bytes'))
        need(p.parent==route['manifest'].parent,'MANIFEST_ARTIFACT_DIRECTORY_MISMATCH')
        if role=='input_deck':need(p==(root/route['deck']['relative_path']).resolve(strict=True),'DECK_PATH_MISMATCH')
        result[role]=p;hashes[role]=x['sha256']
    return result,hashes

def c01_resolved(root,a,mod):
    cases=mod.build_phase3_production_doe(mod.load_phase3_production_doe_policy(root/POLICY)).design_cases
    matches=[r for r in cases if r.case_id==a['case_id'] and r.case_hash==a['case_hash']]
    need(len(matches)==1,'C01_DESIGN_CASE_MISMATCH')
    resolved=mod.resolve_case(matches[0].case);need(resolved.case_hash==a['case_hash'],'C01_RESOLVED_HASH_MISMATCH')
    return resolved

def pilot_route(root,a,e,c,atlas_by_id,cleared,mod,proposal,policy):
    need(e['sha256']==PILOT_CERT and c.get('schema')==SCHEMA and c.get('record_status')=='FINAL' and c.get('disposition')==DISP and ident(c)==ident(a) and c['run_id']==e['accepted_run_id'],'PILOT_CERTIFICATE_IDENTITY_MISMATCH')
    run=e['accepted_run_id'];trial=c['trial_index'];directory=(root/a['primary_run_directory']).resolve(strict=True)
    need(directory.is_relative_to(root),'PILOT_DIRECTORY_OUTSIDE_REPO')
    pp=path_pin(root,(directory/'pilot_adaptive_factory_preflight.json').relative_to(root).as_posix(),PILOT_PREP)
    mp=path_pin(root,(directory/'fem_run_manifest.json').relative_to(root).as_posix(),PILOT_MANIFEST)
    prep=json.loads(pp.read_bytes());tr=prep['next_trial'];dt=tr['delta_temperature_c']
    need(prep['case_hash']==a['case_hash'] and prep['case_run_id']==a['case_run_id'] and type(trial) is int and trial>0 and finite(dt) and same_trial(tr,run,trial,dt),'PILOT_PREPARATION_IDENTITY_MISMATCH')
    reuse=prep['historical_mesh_reuse'];anchor_id=reuse['source_case'];need(anchor_id in atlas_by_id and anchor_id in cleared,'PILOT_MESH_ANCHOR_NOT_CLEARED')
    anchor=atlas_by_id[anchor_id];ae=primary(anchor);need(ae['kind']=='CALIBRATION_ACCEPTED','PILOT_MESH_ANCHOR_SCHEMA')
    ac=json.loads(read(root,ae['path'],ae['sha256']));ar=calibration_route(root,anchor,ae,ac)
    need(ar['mesh_sha']==reuse['mesh_sha256'],'PILOT_HISTORICAL_MESH_HASH_MISMATCH')
    matches=[x for x in proposal['cases'] if x.get('proposal_id')==a['case_id'] and x.get('case_hash')==a['case_hash']]
    need(len(matches)==1,'PILOT_PROPOSAL_IDENTITY_MISMATCH');pr=matches[0]
    sizes=[x for x in policy['size_candidates'] if x['designation']==pr['thread_designation']];need(len(sizes)==1,'PILOT_SIZE_NOT_UNIQUE')
    from threadrom.factory.diversified_doe_design import _build_case
    from threadrom.materials.diversified_candidate_catalog import DIVERSIFIED_CANDIDATE_MATERIAL_CATALOG as catalog
    case,_=_build_case(policy,sizes[0],pr['member_material_id'],tuple(pr['normalized_coordinates']))
    resolved=mod.resolve_case(case,material_catalog=catalog);need(resolved.case_hash==a['case_hash'],'PILOT_RESOLVED_CASE_HASH_MISMATCH')
    route={'trial':trial,'dt':dt,'manifest':mp,'manifest_sha':PILOT_MANIFEST,'preparation':pp,'preparation_sha':PILOT_PREP,'mesh':ar['mesh'],'mesh_sha':ar['mesh_sha'],'deck':prep['deck'],'mesh_anchor_evidence_sha256':ae['sha256']}
    return route,resolved,catalog

def extract_route(root,a,s,e,route,resolved,mod,extract,catalog=None):
    global _GUARD
    files,hashes=manifest_files(root,a,e,route)
    cfg=root/'config';token=a['case_hash'][:16];kwargs={} if catalog is None else {'material_catalog':catalog}
    _GUARD=True
    try:
        # Same public mesh/transfer/contact definitions used by the original C01 and diversified factories.
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            bundle=mod.build_generic_fem_definition_bundle(resolved,mesh_id=f'mesh-{token}',geometry_id=f'geometry-{token}',classification_id=f'classification-{token}',source_mesh_name=route['mesh'].name,transfer_template=mod.load_complete_joint_calculix_transfer_definition(cfg/'complete_joint_calculix_transfer.toml'),contact_template=mod.load_complete_joint_contact_definition(cfg/'complete_joint_contact.toml'),boundary_template=mod.load_complete_joint_boundary_region_definition(cfg/'complete_joint_boundary_regions.toml'),**kwargs)
            if catalog is None:
                bundle=mod.bridge_bundle_to_frozen_production_doe_identity(bundle=bundle,case_hash=a['case_hash'],resolution_hash=resolved.resolution_hash,frozen_case_run_id=a['case_run_id'])
            need(bundle.preparation.identity.run_id==a['case_run_id'],'RECONSTRUCTED_BUNDLE_RUN_MISMATCH')
            mesh_data=mod.read_grouped_complete_joint_mesh(route['mesh'],bundle.transfer)
            result=extract.extract_fem_physics_result_evidence(mesh_data=mesh_data,policy=extract.load_fem_result_extraction_policy(cfg/'fem_result_extraction.toml'),frd_path=files['frd'],sta_path=files['sta'],dat_path=files['dat'],stdout_path=files['stdout'],manifest_path=route['manifest'],contact_pairs=bundle.contact.contact_pairs,thermal_expansion_coefficient_per_c=bundle.preparation.physics.bolt_thermal_expansion_per_c,equivalent_delta_temperature_c=route['dt'])
            y=target_from_result(result)
    finally:_GUARD=False
    provenance={'manifest_path':route['manifest'].relative_to(root).as_posix(),'manifest_sha256':route['manifest_sha'],'preparation_path':route['preparation'].relative_to(root).as_posix(),'preparation_sha256':route['preparation_sha'],'mesh_path':route['mesh'].relative_to(root).as_posix(),'mesh_sha256':route['mesh_sha'],'verified_artifact_sha256':hashes,'extractor_sha256':PINS[EXTRACT],'configuration_pins':CFG_PINS}
    if 'mesh_anchor_evidence_sha256' in route:provenance['mesh_anchor_evidence_sha256']=route['mesh_anchor_evidence_sha256']
    row=row_for(a,s,e,route['trial'],y,CAL_GRADE if catalog is None else PILOT_GRADE,'verified_extractor.deformation_state.member_shortening_mm',provenance)
    row['training_eligibility']='NOT_ADMITTED_FULL_PHYSICS_UNVERIFIED' if catalog is None else 'NOT_ADMITTED_DA08_AND_OTHER_GATES_PENDING'
    return row

def failure_code(exc,root):
    # Report the precise failing stage/location without printing target values or raw data.
    if isinstance(exc,Block):return str(exc)
    if isinstance(exc,KeyError):
        k=str(exc.args[0]);return 'MISSING_FIELD_'+k if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',k) else 'MISSING_FIELD'
    stack=traceback.extract_tb(exc.__traceback__);last=stack[-1] if stack else None
    msg=type(exc).__name__
    if last:msg+='@'+Path(last.filename).name+':'+str(last.lineno)+':'+last.name
    return msg

def live_j(root):
    root=root.resolve(strict=True);raw={k:read(root,k,v) for k,v in J_PINS.items()};atlas=json.loads(raw[ATLAS]);snap=json.loads(raw[SNAP]);domain=json.loads(raw[DOMAIN]);ss=snap['rows'];aa=atlas['cases'];idx={ident(a):a for a in aa}
    need(len(aa)==len(ss)==len(idx)==43 and len({ident(s) for s in ss})==43 and set(idx)=={ident(s) for s in ss},'POPULATION_IDENTITY_DRIFT')
    need(Counter(s['da10_replay'] for s in ss)=={'PASS':35,'REJECTED':8},'DA10_COUNTS_MISMATCH')
    sys.path.insert(0,str(root/'src'))
    def imp(rel):
        m=importlib.import_module(rel.removeprefix('src/').removesuffix('.py').replace('/','.'));need(Path(m.__file__).resolve()==(root/rel).resolve(),'MODULE_ORIGIN_DRIFT');return m
    oracle=imp(ORACLE);app=imp(APP);allowed={}
    for s in ss:
        if s['da10_replay']!='PASS':continue
        a=idx[ident(s)];decision=oracle.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=PINS[ATLAS],expected_policy_sha256=PINS[POLICY],case_id=a['case_id'],case_hash=a['case_hash'])
        need(type(decision) is oracle.HoldoutProtectionDecision and decision is oracle.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'DA11_CLEARANCE_CHANGED_STOP_BEFORE_SNAPSHOT_READ')
        need(app.evaluate_rom_case_applicability(engineering_inputs=s['engineering_inputs'],supported_domain=domain).decision.value=='PASS','DA10_CASE_REPLAY_DRIFT');allowed[ident(s)]=s
    prev=json.loads(read(root,M5I,M5I_SHA));need(prev['status']=='QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED' and len(prev['rows'])==19,'M5I_STATUS_DRIFT')
    old={ident(r):r for r in prev['rows']};need(len(old)==19 and set(old)<=set(allowed),'M5I_IDENTITY_DRIFT')
    for i,r in old.items():
        e=primary(idx[i]);need(r['source']=={'path':e['path'],'sha256':e['sha256'],'kind':e['kind']} and r['run_id']==e['accepted_run_id'] and r['engineering_inputs']==allowed[i]['engineering_inputs'] and finite(r['target']['value']) and r['target']['value']!=0 and r['target']['unit']=='mm' and r['target']['response_id']=='member_shortening','M5I_ROW_SOURCE_MISMATCH')
        read(root,e['path'],e['sha256'])
    print('PASS: 19 prior observations retained by exact M5I hash and source identity; 35 fresh DA11 clearances and DA10 replays')
    mod=imp(C01);extract=imp(EXTRACT);sys.addaudithook(audit)
    rows=list(old.values());counts=Counter({'M5I_RETAINED':19,'DA10_EXCLUDED':8});diagnostics=Counter();by_id={a['case_id']:a for a in aa};cleared={i[0] for i in allowed};proposal=json.loads(raw[PROPOSAL]);policy=tomllib.loads(raw[DDOE].decode('utf-8-sig'))
    for j,i in enumerate(sorted(set(allowed)-set(old),key=lambda x:x[1]),1):
        s=allowed[i];a=idx[i];e=primary(a);kind=e['kind'];print(f'Recovering {j}/16: {kind}',flush=True)
        try:
            c=json.loads(read(root,e['path'],e['sha256']))
            if kind=='CALIBRATION_ACCEPTED':
                route=calibration_route(root,a,e,c);resolved=c01_resolved(root,a,mod);catalog=None
            elif kind==KIND:
                route,resolved,catalog=pilot_route(root,a,e,c,by_id,cleared,mod,proposal,policy)
            else:raise Block('UNSUPPORTED_REMAINING_EVIDENCE_KIND')
            r=extract_route(root,a,s,e,route,resolved,mod,extract,catalog);rows.append(r);counts['NEW_BOUND']+=1;print('  BOUND:',r['physics_evidence_grade'],flush=True)
        except (Block,KeyError,ValueError,TypeError,OSError,RuntimeError,AttributeError,ImportError) as exc:
            reason=failure_code(exc,root);counts['DEFERRED']+=1;diagnostics[reason]+=1;print('  DEFERRED:',reason,flush=True)
    need(sum(counts.values())==43 and len({ident(r) for r in rows})==len(rows),'ACCOUNTING_DRIFT')
    grades=Counter(r['physics_evidence_grade'] for r in rows);payload={'schema':'threadrom.phase4.m5j.manifest_bound_target_observations.v1','status':'QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','source_pins':J_PINS|{M5I:M5I_SHA},'counts':dict(counts),'deferred_reason_counts':dict(diagnostics),'physics_evidence_grades':dict(grades),'rows':sorted(rows,key=lambda x:x['case_hash']),'governance':{'dataset_admitted':False,'training_authorized':False,'partitions_assigned':False,'numerical_certification_issued':False,'model_deployable':False},'limitation':'Calibration-only recovered targets remain excluded from training pending full physics evidence; no new physics certification or numerical certification. The pilot uses its existing atlas-pinned certificate and historical mesh authority. Prior M5I retained by pinned snapshot, not re-extracted.'}
    h=write_once(root/OUTPUT_J,payload);print('Candidate dispositions:',dict(counts));print('Deferred reasons:',dict(diagnostics));print('Physics evidence grades:',dict(grades));print('TOTAL REAL TARGETS BOUND:',len(rows),'/ 35');print('CALIBRATION-ONLY TARGETS (not full physics):',grades[CAL_GRADE]);print('OUTPUT:',OUTPUT_J);print('SHA256:',h);print('NO SOLVER LAUNCH / NO NEW CERTIFICATION / NO ADMISSION / NO TRAINING')

def self_j():
    self_i()
    with tempfile.TemporaryDirectory() as td:
        root=Path(td).resolve();run_dir=root/'run';run_dir.mkdir();run='R1';case_hash='a'*64;ids={'case_id':'A','case_hash':case_hash,'case_run_id':'R'};a=ids|{'primary_run_directory':'run'};tr={'run_id':run,'trial_index':2,'delta_temperature_c':-42.}
        def save(rel,content):
            p=root/rel;p.write_bytes(content);return digest(content)
        entries=[]
        for role in ('frd','dat','sta','stdout','input_deck'):
            rel='run/'+role;data=role.encode();entries.append({'role':role,'relative_path':rel,'sha256':save(rel,data),'size_bytes':len(data)})
        msh=save('mesh',b'mesh');deck={'relative_path':'run/input_deck','sha256':entries[-1]['sha256'],'delta_temperature_c':-42.}
        prep={'record_status':'FINAL','case':ids,'next_trial':tr,'deck':deck,'prepared_artifacts':{'mesh_relative_path':'mesh','mesh_sha256':msh}}
        psha=save('run/prep.json',json.dumps(prep).encode());man={'run_id':run,'case_hash':case_hash,'disposition':'succeeded','job_finished':True,'return_code':0,'accepted_increment_count':20,'artifacts':entries};msha=save('run/fem_run_manifest.json',json.dumps(man).encode())
        e={'kind':'CALIBRATION_ACCEPTED','accepted_run_id':run,'disposition':'ACCEPTED'};c={'record_status':'FINAL','case':ids,'overall_disposition':'ACCEPTED','accepted_calibration':{'accepted_run_id':run,'accepted_trial_index':2,'accepted_delta_temperature_c':-42.,'decision':{'disposition':'accept'}},'calibration_history':[{'trial':tr,'evaluation':{'decision':{'disposition':'accept'}},'manifest_relative_path':'run/fem_run_manifest.json','manifest_sha256':msha,'preparation_record_relative_path':'run/prep.json','preparation_record_sha256':psha,'dat_sha256':entries[1]['sha256']}]}
        route=calibration_route(root,a,e,c);files,hashes=manifest_files(root,a,e,route);need(set(files)=={'frd','dat','sta','stdout','input_deck'} and len(hashes)==5,'TEST_DIRECT_ROUTE')
        for change in ('bad_hash','duplicate_history','bad_trial','wrong_mesh','bad_artifact'):
            import copy
            bad=copy.deepcopy(c)
            if change=='bad_hash':bad['calibration_history'][0]['manifest_sha256']='0'*64
            elif change=='duplicate_history':bad['calibration_history']*=2
            elif change=='bad_trial':bad['accepted_calibration']['accepted_delta_temperature_c']=-44.
            elif change=='wrong_mesh':(root/'mesh').write_bytes(b'wrong')
            else:(root/'run/frd').write_bytes(b'bad')
            try:manifest_files(root,a,e,calibration_route(root,a,e,bad))
            except Block:pass
            else:raise AssertionError('unsafe direct route accepted '+change)
            (root/'mesh').write_bytes(b'mesh');(root/'run/frd').write_bytes(b'frd')
        need(CAL_GRADE.endswith('FULL_PHYSICS_UNVERIFIED'),'TEST_EVIDENCE_GRADE')
    print('PASS: direct accepted-history, preparation, mesh, manifest, artifact identity and corruption fixtures; calibration-only grade retained')


# M5K: only retry the two outstanding historical exceptions.
M5J_SHA='facbbd3faa65396582178c2f140921545b4dfcfa204840f747676555563ba09e'
OUTPUT_K='docs/phase4/M5K_CONSOLIDATED_TARGET_OBSERVATIONS_v1.json'
ADJ_SOURCE='src/threadrom/factory/fem_run_adjudication.py'
CHECKPOINT='d16ca7212445609bdfa328b502a997df1b8e5849'


def history_record(a,e,c):
    trial=c01_identity(a,e,c);dt=c['accepted_calibration']['accepted_delta_temperature_c']
    matches=[h for h in c['calibration_history'] if same_trial(h.get('trial'),e['accepted_run_id'],trial,dt)]
    need(len(matches)==1,'ACCEPTED_HISTORY_NOT_UNIQUE');return matches[0]


def preparation_reference(root,a,e,c):
    # Resolve a missing path from an existing, authoritative digest. Never
    # select a preparation file merely because its name looks plausible.
    import copy
    c=copy.deepcopy(c);h=history_record(a,e,c)
    if h.get('preparation_record_relative_path'):
        return c
    expected=h.get('preparation_record_sha256');run=e['accepted_run_id']
    refs=[]
    if type(expected) is str and HEX.fullmatch(expected):
        d=(root/a['primary_run_directory']).resolve(strict=True)
        need(d.is_relative_to(root),'PREPARATION_DIR_OUTSIDE_REPO')
        for p in sorted(d.glob('*.json')):
            if 'prepar' not in p.name.lower() or any(x in p.name.lower() for x in ('holdout','sealed','blind')):continue
            p=p.resolve(strict=True)
            if p.parent==d and p.is_file() and p.stat().st_size<=20*1024*1024 and digest(p.read_bytes())==expected:
                refs.append((p.relative_to(root).as_posix(),expected))
    # Explicit root-trial authority is allowed only for the exact accepted run.
    for node in (c,c.get('governance',{}),h):
        r=node.get('root_trial_provenance',{})
        if isinstance(r,dict) and r.get('run_id')==run and r.get('preparation_relative_path') and r.get('preparation_sha256'):
            refs.append((r['preparation_relative_path'],r['preparation_sha256']))
    gov=c.get('governance',{})
    if gov.get('normalization_mode')=='certified_v2_1_prospective_first_shot_zero_solve' and h['trial']['trial_index']==1:
        r=gov.get('prospective_preparation',{})
        if r.get('relative_path') and r.get('sha256'):refs.append((r['relative_path'],r['sha256']))
    candidates=set()
    for rel,sha in refs:
        need(expected is None or expected==sha,'PREPARATION_AUTHORITY_CONFLICT')
        path=path_pin(root,rel,sha)
        need(path.parent==(root/a['primary_run_directory']).resolve(strict=True),'PREPARATION_DIRECTORY_MISMATCH')
        candidates.add((path.relative_to(root).as_posix(),sha))
    need(len(candidates)==1,'MISSING_OR_AMBIGUOUS_PINNED_PREPARATION_REFERENCE')
    h['preparation_record_relative_path'],h['preparation_record_sha256']=candidates.pop()
    return c


def historical_verifier(root):
    import subprocess
    actual=(root/ADJ_SOURCE).resolve(strict=True)
    need(actual.is_relative_to(root),'ADJUDICATOR_OUTSIDE_REPO')
    proc=subprocess.run(['git','-C',str(root),'cat-file','blob',CHECKPOINT+':'+ADJ_SOURCE],capture_output=True,check=False)
    need(proc.returncode==0,'ADJUDICATOR_HISTORICAL_GIT_BLOB_UNAVAILABLE')
    raw=actual.read_bytes();need(raw==proc.stdout,'ADJUDICATOR_HISTORICAL_SOURCE_DRIFT')
    m=importlib.import_module('threadrom.factory.fem_run_adjudication')
    need(Path(m.__file__).resolve()==actual,'ADJUDICATOR_MODULE_ORIGIN_DRIFT')
    return m.verify_fem_run_adjudication,digest(raw)


def adjudication_check(root,a,e,c,route,verify,source_sha):
    h=history_record(a,e,c);se=h.get('solver_evidence',{})
    need(se.get('evidence_kind')=='ADJUDICATED_COMPLETED_SOLUTION_EVIDENCE' and se.get('solver_outcome_adjudicated') is True and se.get('completed_solution_evidence_verified') is True and se.get('solver_success_verified') is False,'ADJUDICATION_NOT_GOVERNED_BY_ACCEPTED_HISTORY')
    p=path_pin(root,se['adjudication_relative_path'],se['adjudication_sha256']);need(p.parent==route['manifest'].parent,'ADJUDICATION_DIRECTORY_MISMATCH')
    j=json.loads(p.read_bytes());m=json.loads(route['manifest'].read_bytes())
    need(j.get('original_manifest_sha256')==route['manifest_sha'] and j.get('run_id')==e['accepted_run_id'] and j.get('case_hash')==a['case_hash'] and j.get('disposition')=='completed_solution_evidence_accepted','ADJUDICATION_IDENTITY_MISMATCH')
    need(m.get('disposition')=='failed' and m.get('failure_category')=='solver_reported_error' and m.get('return_code')==0 and m.get('job_finished') is True and m.get('accepted_increment_count')==20,'ADJUDICATED_MANIFEST_SCOPE_MISMATCH')
    reason=j['adjudication_reason'];need(type(reason) is str and bool(reason.strip()),'ADJUDICATION_REASON_MISSING')
    global _GUARD
    _GUARD=True
    try:
        v=verify(project_root=root,adjudication_path=p,manifest_path=route['manifest'],expected_run_id=e['accepted_run_id'],expected_case_hash=a['case_hash'],expected_final_step=20,expected_checkpoint_step_time=0.05,adjudication_reason=reason)
    finally:_GUARD=False
    need(v.disposition.value=='completed_solution_evidence_accepted' and v.original_manifest_sha256==route['manifest_sha'] and v.run_id==e['accepted_run_id'] and v.case_hash==a['case_hash'] and v.return_code==0 and v.job_finished is True and v.accepted_increment_count==20,'ADJUDICATION_REPLAY_MISMATCH')
    return {'path':p.relative_to(root).as_posix(),'sha256':se['adjudication_sha256'],'verifier_sha256':source_sha,'original_manifest_disposition':'failed','original_failure_category':'solver_reported_error','adjudication_disposition':v.disposition.value}


# Reuse the exact artifact checks from M5J, including original manifest bytes.
# Only the clean-success branch is extended, and only with a verified receipt.
def manifest_files_k(root,a,e,route):
    m=json.loads(route['manifest'].read_bytes());run=e['accepted_run_id']
    need(m.get('run_id')==run and m.get('case_hash')==a['case_hash'],'MANIFEST_IDENTITY_MISMATCH')
    need(m.get('job_finished') is True and type(m.get('return_code')) is int and m['return_code']==0,'MANIFEST_COMPLETION_NOT_ESTABLISHED')
    need(m.get('disposition')=='succeeded' or (m.get('disposition')=='failed' and m.get('failure_category')=='solver_reported_error' and route.get('verified_adjudication',{}).get('adjudication_disposition')=='completed_solution_evidence_accepted'),'MANIFEST_COMPLETION_NOT_GOVERNED')
    need(m.get('accepted_increment_count')==20,'MANIFEST_HISTORY_COUNT_MISMATCH')
    result={}; hashes={}
    for role in ('frd','dat','sta','stdout','input_deck'):
        matches=[x for x in m['artifacts'] if x.get('role')==role]
        need(len(matches)==1,'MANIFEST_ARTIFACT_NOT_UNIQUE_'+role);x=matches[0]
        if role=='input_deck':need(x['sha256']==route['deck']['sha256'],'MANIFEST_DECK_SHA_MISMATCH')
        if role=='dat' and route.get('dat_sha') is not None:need(x['sha256']==route['dat_sha'],'HISTORY_DAT_SHA_MISMATCH')
        p=path_pin(root,x['relative_path'],x['sha256'],x.get('size_bytes'))
        need(p.parent==route['manifest'].parent,'MANIFEST_ARTIFACT_DIRECTORY_MISMATCH')
        if role=='input_deck':need(p==(root/route['deck']['relative_path']).resolve(strict=True),'DECK_PATH_MISMATCH')
        result[role]=p;hashes[role]=x['sha256']
    return result,hashes

def extract_route_k(root,a,s,e,route,resolved,mod,extract,catalog=None):
    global _GUARD
    files,hashes=manifest_files_k(root,a,e,route)
    cfg=root/'config';token=a['case_hash'][:16];kwargs={} if catalog is None else {'material_catalog':catalog}
    _GUARD=True
    try:
        # Same public mesh/transfer/contact definitions used by the original C01 and diversified factories.
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            bundle=mod.build_generic_fem_definition_bundle(resolved,mesh_id=f'mesh-{token}',geometry_id=f'geometry-{token}',classification_id=f'classification-{token}',source_mesh_name=route['mesh'].name,transfer_template=mod.load_complete_joint_calculix_transfer_definition(cfg/'complete_joint_calculix_transfer.toml'),contact_template=mod.load_complete_joint_contact_definition(cfg/'complete_joint_contact.toml'),boundary_template=mod.load_complete_joint_boundary_region_definition(cfg/'complete_joint_boundary_regions.toml'),**kwargs)
            if catalog is None:
                bundle=mod.bridge_bundle_to_frozen_production_doe_identity(bundle=bundle,case_hash=a['case_hash'],resolution_hash=resolved.resolution_hash,frozen_case_run_id=a['case_run_id'])
            need(bundle.preparation.identity.run_id==a['case_run_id'],'RECONSTRUCTED_BUNDLE_RUN_MISMATCH')
            mesh_data=mod.read_grouped_complete_joint_mesh(route['mesh'],bundle.transfer)
            result=extract.extract_fem_physics_result_evidence(mesh_data=mesh_data,policy=extract.load_fem_result_extraction_policy(cfg/'fem_result_extraction.toml'),frd_path=files['frd'],sta_path=files['sta'],dat_path=files['dat'],stdout_path=files['stdout'],manifest_path=route['manifest'],contact_pairs=bundle.contact.contact_pairs,thermal_expansion_coefficient_per_c=bundle.preparation.physics.bolt_thermal_expansion_per_c,equivalent_delta_temperature_c=route['dt'])
            y=target_from_result(result)
    finally:_GUARD=False
    provenance={'manifest_path':route['manifest'].relative_to(root).as_posix(),'manifest_sha256':route['manifest_sha'],'preparation_path':route['preparation'].relative_to(root).as_posix(),'preparation_sha256':route['preparation_sha'],'mesh_path':route['mesh'].relative_to(root).as_posix(),'mesh_sha256':route['mesh_sha'],'verified_artifact_sha256':hashes,'extractor_sha256':PINS[EXTRACT],'configuration_pins':CFG_PINS}
    if 'verified_adjudication' in route:provenance['verified_adjudication']=route['verified_adjudication']
    row=row_for(a,s,e,route['trial'],y,CAL_GRADE if catalog is None else PILOT_GRADE,'verified_extractor.deformation_state.member_shortening_mm',provenance)
    row['training_eligibility']='NOT_ADMITTED_FULL_PHYSICS_UNVERIFIED' if catalog is None else 'NOT_ADMITTED_DA08_AND_OTHER_GATES_PENDING'
    return row

def live_k(root):
    root=root.resolve(strict=True);raw={k:read(root,k,v) for k,v in J_PINS.items()};atlas=json.loads(raw[ATLAS]);snap=json.loads(raw[SNAP]);domain=json.loads(raw[DOMAIN]);ss=snap['rows'];aa=atlas['cases'];idx={ident(a):a for a in aa}
    need(len(aa)==len(ss)==len(idx)==43 and len({ident(s) for s in ss})==43 and set(idx)=={ident(s) for s in ss},'POPULATION_IDENTITY_DRIFT')
    need(Counter(s['da10_replay'] for s in ss)=={'PASS':35,'REJECTED':8},'DA10_COUNTS_MISMATCH')
    sys.path.insert(0,str(root/'src'))
    def imp(rel):
        m=importlib.import_module(rel.removeprefix('src/').removesuffix('.py').replace('/','.'));need(Path(m.__file__).resolve()==(root/rel).resolve(),'MODULE_ORIGIN_DRIFT');return m
    oracle=imp(ORACLE);app=imp(APP);allowed={}
    for s in ss:
        if s['da10_replay']!='PASS':continue
        a=idx[ident(s)];decision=oracle.evaluate_member_shortening_holdout_protection(repo_root=root,expected_atlas_sha256=PINS[ATLAS],expected_policy_sha256=PINS[POLICY],case_id=a['case_id'],case_hash=a['case_hash'])
        need(type(decision) is oracle.HoldoutProtectionDecision and decision is oracle.HoldoutProtectionDecision.SOURCE_INSPECTION_ALLOWED,'DA11_CLEARANCE_CHANGED_STOP_BEFORE_SNAPSHOT_READ')
        need(app.evaluate_rom_case_applicability(engineering_inputs=s['engineering_inputs'],supported_domain=domain).decision.value=='PASS','DA10_CASE_REPLAY_DRIFT');allowed[ident(s)]=s
    prev=json.loads(read(root,OUTPUT_J,M5J_SHA));need(prev['status']=='QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED' and len(prev['rows'])==33,'M5J_STATUS_DRIFT')
    old={ident(r):r for r in prev['rows']};need(len(old)==33 and set(old)<=set(allowed),'M5J_IDENTITY_DRIFT')
    for i,r in old.items():
        e=primary(idx[i]);need(r['source']=={'path':e['path'],'sha256':e['sha256'],'kind':e['kind']} and r['run_id']==e['accepted_run_id'] and r['engineering_inputs']==allowed[i]['engineering_inputs'] and finite(r['target']['value']) and r['target']['value']!=0 and r['target']['unit']=='mm' and r['target']['response_id']=='member_shortening','M5J_ROW_SOURCE_MISMATCH')
        read(root,e['path'],e['sha256'])
    need(Counter(r['physics_evidence_grade'] for r in old.values())[CAL_GRADE]==13,'M5J_CALIBRATION_GRADE_DRIFT')
    print('PASS: 33 prior observations retained; fresh DA11 clearance and DA10 replay')
    mod=imp(C01);extract=imp(EXTRACT);sys.addaudithook(audit)
    rows=list(old.values());counts=Counter({'M5J_RETAINED':33,'DA10_EXCLUDED':8});diagnostics=Counter()
    for j,i in enumerate(sorted(set(allowed)-set(old),key=lambda x:x[1]),1):
        a=idx[i];s=allowed[i];e=primary(a);stage='source';print(f'RECOVER EXCEPTION {j}/2',flush=True)
        try:
            need(e['kind']=='CALIBRATION_ACCEPTED','UNEXPECTED_REMAINING_EVIDENCE_KIND');c=json.loads(read(root,e['path'],e['sha256']))
            stage='preparation_reference';c=preparation_reference(root,a,e,c)
            stage='accepted_route';route=calibration_route(root,a,e,c)
            stage='manifest_completion';m=json.loads(route['manifest'].read_bytes())
            if m.get('disposition')!='succeeded':
                stage='historical_adjudication';verify,sha=historical_verifier(root);route['verified_adjudication']=adjudication_check(root,a,e,c,route,verify,sha)
                print('PASS: existing solver-outcome adjudication replayed; original manifest unchanged')
            stage='extract';r=extract_route_k(root,a,s,e,route,c01_resolved(root,a,mod),mod,extract)
            rows.append(r);counts['NEW_BOUND']+=1;print('BOUND:',r['physics_evidence_grade'],flush=True)
        except (Block,KeyError,ValueError,TypeError,OSError,RuntimeError,AttributeError,ImportError) as exc:
            reason=stage+':'+failure_code(exc,root);counts['DEFERRED']+=1;diagnostics[reason]+=1;print('DEFERRED:',reason,flush=True)
            if stage=='preparation_reference':
                print('Accepted history field names:',[sorted(h) for h in c.get('calibration_history',[]) if isinstance(h,dict)]);print('Governance field names:',sorted(c.get('governance',{})))
    need(sum(counts.values())==43 and len({ident(r) for r in rows})==len(rows),'ACCOUNTING_DRIFT')
    grades=Counter(r['physics_evidence_grade'] for r in rows)
    payload={'schema':'threadrom.phase4.m5k.consolidated_target_observations.v1','status':'QUARANTINED_RESEARCH_OBSERVATIONS_NOT_ADMITTED','source_pins':J_PINS|{OUTPUT_J:M5J_SHA},'counts':dict(counts),'deferred_reason_counts':dict(diagnostics),'physics_evidence_grades':dict(grades),'rows':sorted(rows,key=lambda x:x['case_hash']),'governance':{'dataset_admitted':False,'training_authorized':False,'partitions_assigned':False,'numerical_certification_issued':False,'model_deployable':False},'limitation':'Historical calibration-only targets are not full-physics accepted. No certification, training or blind evaluation.'}
    h=write_once(root/OUTPUT_K,payload);print('COUNTS:',dict(counts));print('DEFERRED:',dict(diagnostics));print('GRADES:',dict(grades));print('TOTAL REAL TARGETS:',len(rows),'/ 35');print('CALIBRATION-ONLY:',grades[CAL_GRADE]);print('OUTPUT:',OUTPUT_K);print('SHA256:',h);print('NO SOLVER / NO NEW CERTIFICATION / NO ADMISSION / NO TRAINING')


def self_k():
    self_j()
    from types import SimpleNamespace
    with tempfile.TemporaryDirectory() as td:
        root=Path(td).resolve();d=root/'run';d.mkdir();ids={'case_id':'A','case_hash':'a'*64,'case_run_id':'R'};a=ids|{'primary_run_directory':'run'};e={'kind':'CALIBRATION_ACCEPTED','accepted_run_id':'R1','disposition':'ACCEPTED'};p=d/'preparation.json';p.write_text('{}');ps=digest(p.read_bytes());tr={'run_id':'R1','trial_index':1,'delta_temperature_c':-42.};c={'record_status':'FINAL','case':ids,'overall_disposition':'ACCEPTED','accepted_calibration':{'accepted_run_id':'R1','accepted_trial_index':1,'accepted_delta_temperature_c':-42.,'decision':{'disposition':'accept'}},'calibration_history':[{'trial':tr,'preparation_record_sha256':ps}]}
        v=preparation_reference(root,a,e,c);need(history_record(a,e,v)['preparation_record_relative_path']=='run/preparation.json','TEST_PREP_PATH_RECOVERY');need('preparation_record_relative_path' not in history_record(a,e,c),'TEST_NO_MUTATION')
        p.write_text('changed')
        try:preparation_reference(root,a,e,c)
        except Block:pass
        else:raise AssertionError('bad preparation accepted')
        manifest=d/'fem_run_manifest.json';manifest.write_text(json.dumps({'disposition':'failed','failure_category':'solver_reported_error','return_code':0,'job_finished':True,'accepted_increment_count':20}));ms=digest(manifest.read_bytes());route={'manifest':manifest,'manifest_sha':ms};adj=d/'fem_run_adjudication.json';adj.write_text(json.dumps({'original_manifest_sha256':ms,'run_id':'R1','case_hash':'a'*64,'disposition':'completed_solution_evidence_accepted','adjudication_reason':'fixture'}));ase=digest(adj.read_bytes());c['calibration_history'][0]['solver_evidence']={'evidence_kind':'ADJUDICATED_COMPLETED_SOLUTION_EVIDENCE','solver_outcome_adjudicated':True,'completed_solution_evidence_verified':True,'solver_success_verified':False,'adjudication_relative_path':'run/fem_run_adjudication.json','adjudication_sha256':ase}
        def verify(**kw):
            need(kw['expected_final_step']==20 and kw['expected_checkpoint_step_time']==.05,'TEST_VERIFIER_ARGS');return SimpleNamespace(disposition=SimpleNamespace(value='completed_solution_evidence_accepted'),original_manifest_sha256=ms,run_id='R1',case_hash='a'*64,return_code=0,job_finished=True,accepted_increment_count=20)
        receipt=adjudication_check(root,a,e,c,route,verify,'b'*64);need(receipt['original_manifest_disposition']=='failed' and digest(manifest.read_bytes())==ms,'TEST_ADJ_ORIGINAL_PRESERVED')
        c['calibration_history'][0]['solver_evidence']['solver_outcome_adjudicated']=False
        try:adjudication_check(root,a,e,c,route,verify,'b'*64)
        except Block:pass
        else:raise AssertionError('unadjudicated failed run accepted')
    print('PASS: missing preparation path recovery by pinned digest; verified adjudication receipt; original failed manifest retained; negative fixtures')

if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--root',type=Path);g.add_argument('--self-test',action='store_true');args=p.parse_args()
    try:
        if args.self_test:self_k()
        else:live_k(args.root)
    except (Block,KeyError,TypeError,ValueError,OSError,ImportError,RuntimeError,AttributeError) as e:
        print('STOP: M5K',failure_code(e,Path.cwd()));sys.exit(1)
