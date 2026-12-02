"""Extend the pinned E3 historical response catalog using existing replay provenance.
Research only. No raw discovery, solver, training, or repository writes.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, os, sys, tempfile
from pathlib import Path

BATCH_SHA='4d733542d50e493346c11d692199271532c55dd5033b7f642dfae29155d0f432'
PREVIOUS_SHA='84fb6e663fb3e98bb63771bc6cae4c08b147aef63b1f52ff71c4f9d87c943be5'
C01='C01_REPLAY_13_GATES_PASS_NOT_NEW_CERTIFICATION'
PILOT='PILOT_ATLAS_PINNED_FULL_PHYSICS_TARGET_REEXTRACTED_NOT_NEW_CERTIFICATION'


def need(ok,msg):
    if not ok: raise RuntimeError(msg)


def helpers():
    path=Path(__file__).absolute().with_name('threadrom_e3_historical_response_batch_v1.py')
    need(not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==BATCH_SHA,'Batch source drift')
    spec=importlib.util.spec_from_file_location('e3_legacy_batch',path)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    return mod


def legacy_plan(b,root,a,r):
    grade=r['physics_evidence_grade'];source=r['source'];pr=r['replay_provenance']
    need(grade in (C01,PILOT),'Unsupported historical grade')
    run=r['run_id'];need(b.RUN.fullmatch(run) is not None,'Unsupported run identity')
    cert=b.relative(root,source['path']);b.pin_bytes(cert,source['sha256'])
    if grade==C01:
        need(source['kind'] in ('CALIBRATION_ACCEPTED','13_HARD_GATES_CERTIFIED') and pr['hard_gate_count']==13 and pr['hard_gates_passed']==13,'C01 acceptance provenance missing')
        deck_pin=pr['deck_sha256']
    else:
        need(source['kind']=='DIVERSIFIED_FULL_PHYSICS_ACCEPTED' and cert.name=='diversified_governed_physics_certificate.json','Pilot certificate family unsupported')
        deck_pin=pr['verified_artifact_sha256']['input_deck']
    mp=b.relative(root,pr['manifest_path']);raw=b.pin_bytes(mp,pr['manifest_sha256']);m=json.loads(raw)
    need(mp.name=='fem_run_manifest.json' and mp.parent.name==run and mp.parent==b.checked(root/a['primary_run_directory'],directory=True),'Manifest placement drift')
    need(m['case_hash']==r['case_hash'] and m['run_id']==run and m['job_name']==run,'Manifest identity drift')
    need(m['disposition']=='succeeded' and m['job_finished'] is True and type(m['return_code']) is int and m['return_code']==0 and m.get('failure_category') is None and m.get('failure_message') is None and m['accepted_increment_count']==20,'Manifest completion unsupported')
    pins={};paths={}
    for role,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]:
        found=[x for x in m['artifacts'] if x.get('role')==role];need(len(found)==1,'Ambiguous manifest role: '+role);x=found[0]
        p=b.relative(root,x['relative_path']);need(p==mp.parent/(run+ext),'Artifact placement drift')
        need(type(x['size_bytes']) is int and x['size_bytes']>0 and p.stat().st_size==x['size_bytes'],'Artifact size drift')
        need(b.HEX.fullmatch(x['sha256']) is not None,'Invalid artifact pin')
        pins[role]=x['sha256'];paths[role]=p
    need(pins['input_deck']==deck_pin,'Replay deck fingerprint mismatch')
    if grade==PILOT:need(all(pr['verified_artifact_sha256'][k]==v for k,v in pins.items()),'Pilot replay artifact drift')
    return {'case_id':r['case_id'],'case_hash':r['case_hash'],'run_id':run,'certificate':cert,'certificate_sha256':source['sha256'],'paths':paths,'pins':pins,'engineering_inputs':r['engineering_inputs'],'input_source':r['input_source'],'manifest':mp,'manifest_sha256':pr['manifest_sha256'],'source_kind':source['kind'],'physics_evidence_grade':grade}


def read_previous(b,core,directory,rows):
    path=directory/f'ThreadROM_E3_historical_response_batch_{PREVIOUS_SHA}.json'
    old=json.loads(b.pin_bytes(path,PREVIOUS_SHA))
    need(old['schema']=='threadrom.e3.historical_response_batch.v1' and old['source_checkpoint']==b.HEAD and old['source_grade']==b.GRADE and old['planned_cases']==14 and not old['blocked'],'Prior batch status drift')
    need(all(old[k] is False for k in ('formal_numerical_qualification','training_authorized','production_use_authorized')),'Prior batch authority drift')
    need(old['extractor_sha256']==b.EXTRACTOR and old['inventory_sha256']==b.INVENTORY and old['response_core_sha256']==b.CORE,'Prior batch implementation drift')
    expected={r['case_hash']:r for r in rows if r['physics_evidence_grade']==b.GRADE}
    need(len(expected)==len(old['reports'])==14 and {r['case_hash'] for r in old['reports']}==set(expected),'Prior batch cohort drift')
    result=[]
    for x in old['reports']:
        r=expected[x['case_hash']]
        need(all(x[k]==r[k] for k in ('case_id','case_hash','run_id','engineering_inputs','input_source')) and x['certificate_sha256']==r['source']['sha256'],'Prior row binding drift')
        name=x['report_filename'];need(name==f'ThreadROM_E3_history_{x["case_hash"]}_{x["report_sha256"]}.json','Prior report filename drift')
        p=x['source_artifact_sha256'];pin=core.HistoryPin(x['report_sha256'],x['case_hash'],x['run_id'],x['certificate_sha256'],b.EXTRACTOR,b.INVENTORY,p['input_deck'],p['frd'],p['sta'])
        history=core.load_nodal_history(b.checked(directory/name),pin)
        need(len(history.keys)==x['response_series']==192 and len(history.checkpoints)==x['increments']==20 and x['scalar_values']==3840,'Prior history accounting drift')
        result.append(x|{'physics_evidence_grade':r['physics_evidence_grade'],'source_kind':r['source']['kind']})
    return result


def publish_catalog(b,directory,payload):
    raw=b.canonical(payload);sha=b.sha(raw);out=b.checked(directory/f'ThreadROM_E3_historical_response_catalog_{sha}.json',missing=True);pending=b.checked(out.with_name(out.name+'.pending'),missing=True)
    if out.exists():need(out.read_bytes()==raw,'Catalog conflict')
    if pending.exists():need(pending.read_bytes()==raw,'Pending catalog conflict')
    elif not out.exists():
        with pending.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if not out.exists():os.link(pending,out)
    need(out.read_bytes()==raw,'Catalog publication drift')
    if pending.exists():need(pending.read_bytes()==raw,'Pending catalog drift');pending.unlink()
    return out,sha


def live(b,root,directory,approved):
    need(approved,'Explicit historical extraction authorization required')
    root=b.checked(root,directory=True);directory=b.checked(directory,directory=True)
    need(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Report directory must be outside repository')
    ex,inv,core=b.load_helpers(root)
    def checkpoint():
        need(inv.git(root,'rev-parse','HEAD').decode().strip()==b.HEAD,'Unexpected checkpoint')
        need(not inv.git(root,'status','--porcelain','--untracked-files=no'),'Unexpected tracked changes')
    checkpoint();sys.path.insert(0,str(root/'src'))
    n=b.load_module(root/'scripts/threadrom_phase4_m5n_local_support_research_v1.py',b.M5N,'e3_legacy_m5n')
    atlas,snapshot,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified};rows=[r for r in obs['rows'] if r['case_hash'] in ids];need(len(rows)==20,'Historical cohort drift')
    result=read_previous(b,core,directory,rows)
    print('PASS: 14 compact histories verified and reused; no prior FRD reread.',flush=True)
    selected=[r for r in rows if r['physics_evidence_grade']!=b.GRADE]
    need(sum(r['physics_evidence_grade']==C01 for r in selected)==5 and sum(r['physics_evidence_grade']==PILOT for r in selected)==1 and len(selected)==6,'Legacy population drift')
    aa={n.identity(r):r for r in atlas['cases']};blocked=[];plans=[]
    for r in sorted(selected,key=lambda x:x['case_hash']):
        try:plans.append(legacy_plan(b,root,aa[n.identity(r)],r))
        except (RuntimeError,ValueError,OSError,KeyError,TypeError) as err:
            blocked.append({'case_hash':r['case_hash'],'case_id':r['case_id'],'reason':str(err)});print('BLOCKED PLAN:',r['case_id'],str(err),flush=True)
    need(len({p['paths']['frd'] for p in plans})==len(plans),'Duplicate legacy FRD path')
    print('BOUND_LEGACY_PLANS:',len(plans),'FRD_BYTES:',sum(p['paths']['frd'].stat().st_size for p in plans),flush=True)
    for p in plans:
        checkpoint();print('EXTRACT:',p['case_id'],p['run_id'],flush=True)
        try:
            b.pin_bytes(p['manifest'],p['manifest_sha256']);report=b.extract(p,ex,inv,core);b.pin_bytes(p['manifest'],p['manifest_sha256'])
            x=b.publish(directory,p,report,core);x.pop('replay');x.update({k:p[k] for k in ('source_kind','physics_evidence_grade','manifest_sha256')});result.append(x);print('PASS:',x['report_sha256'],flush=True)
        except (RuntimeError,ValueError,OSError,KeyError,TypeError) as err:
            blocked.append({'case_hash':p['case_hash'],'case_id':p['case_id'],'reason':str(err)});print('BLOCKED:',str(err),flush=True)
    checkpoint();need(len(result)+len(blocked)==20 and len({x['case_hash'] for x in result+blocked})==20,'Catalog accounting drift')
    payload={'schema':'threadrom.e3.historical_response_catalog.v1','source_checkpoint':b.HEAD,'previous_batch_sha256':PREVIOUS_SHA,'reports':sorted(result,key=lambda r:r['case_hash']),'blocked':sorted(blocked,key=lambda r:r['case_hash']),'extractor_sha256':b.EXTRACTOR,'inventory_sha256':b.INVENTORY,'response_core_sha256':b.CORE,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False,'limitation':'Existing cleared historical evidence; legacy source SHA identifies atlas primary evidence, not new certification. Correlated load histories.'}
    out,sha=publish_catalog(b,directory,payload)
    print('RECEIPT_JSON:',json.dumps({'status':'HISTORICAL_RESPONSE_CATALOG_COMPLETE' if not blocked else 'HISTORICAL_RESPONSE_CATALOG_PARTIAL','previous_cases_reused':14,'legacy_cases_recovered':len(result)-14,'historical_cases':len(result),'blocked':blocked,'scalar_values':3840*len(result),'catalog_filename':out.name,'catalog_sha256':sha,'training_authorized':False,'solver_launch':False},sort_keys=True),flush=True)
    return 3 if blocked else 0


def self_test(b,root):
    b.self_test(root)
    with tempfile.TemporaryDirectory() as td:
        d=Path(td).resolve();run='trm_fem_0123456789ab_cal_02';rd=d/run;rd.mkdir();cert=d/'certificate.json';cert.write_bytes(b'{}');art=[]
        for role,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]:
            p=rd/(run+ext);p.write_bytes(role.encode());art.append({'role':role,'relative_path':p.relative_to(d).as_posix(),'size_bytes':p.stat().st_size,'sha256':b.sha(p.read_bytes())})
        m={'case_hash':'a'*64,'run_id':run,'job_name':run,'disposition':'succeeded','job_finished':True,'return_code':0,'accepted_increment_count':20,'artifacts':art};mp=rd/'fem_run_manifest.json';mp.write_bytes(b.canonical(m))
        r={'case_id':'synthetic','case_hash':'a'*64,'run_id':run,'source':{'path':cert.name,'kind':'CALIBRATION_ACCEPTED','sha256':b.sha(cert.read_bytes())},'physics_evidence_grade':C01,'replay_provenance':{'hard_gate_count':13,'hard_gates_passed':13,'deck_sha256':art[0]['sha256'],'manifest_path':mp.relative_to(d).as_posix(),'manifest_sha256':b.sha(mp.read_bytes())},'engineering_inputs':{},'input_source':{}}
        a={'primary_run_directory':run};p=legacy_plan(b,d,a,r);need(p['pins']['frd']==art[1]['sha256'],'Legacy pin test')
        def rejects(fn):
            try:fn()
            except (RuntimeError,ValueError):return
            raise AssertionError('Expected rejection')
        pilot=r|{'physics_evidence_grade':PILOT,'source':r['source']|{'kind':'DIVERSIFIED_FULL_PHYSICS_ACCEPTED'},'replay_provenance':r['replay_provenance']|{'verified_artifact_sha256':{x['role']:x['sha256'] for x in art}}}
        pilot_cert=d/'diversified_governed_physics_certificate.json';pilot_cert.write_bytes(cert.read_bytes());pilot['source']['path']=pilot_cert.name
        need(legacy_plan(b,d,a,pilot)['pins']==p['pins'],'Pilot binding test')
        pilot['replay_provenance']['verified_artifact_sha256']['frd']='b'*64;rejects(lambda:legacy_plan(b,d,a,pilot))
        r['replay_provenance']['deck_sha256']='b'*64;rejects(lambda:legacy_plan(b,d,a,r));r['replay_provenance']['deck_sha256']=art[0]['sha256']
        mp.write_bytes(mp.read_bytes()+b' ');rejects(lambda:legacy_plan(b,d,a,r))
        first=publish_catalog(b,d,{'reports':[]});need(first==publish_catalog(b,d,{'reports':[]}),'Catalog replay mismatch')
        print('PASS: C01 and pilot manifest binding, mismatched artifact rejection, manifest drift rejection, catalog publication/replay.')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',type=Path);ap.add_argument('--self-test',action='store_true');ap.add_argument('--owner-authorizes-cleared-historical-extraction',action='store_true');a=ap.parse_args();b=helpers()
    if a.self_test:self_test(b,a.root)
    else:
        need(a.report_directory is not None,'Report directory required');sys.exit(live(b,a.root,a.report_directory,a.owner_authorizes_cleared_historical_extraction))
