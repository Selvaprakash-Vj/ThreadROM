"""Resume exactly the four blocked C01 histories, using cleared metadata and immutable reports."""
from __future__ import annotations
import argparse, json, re, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace

LEGACY_SHA='a50cd04f77476f7eb59c3d4a951d1bc51b36cd20b60ea9237b96b0ef2ff6ca27'
CATALOG_SHA='1dfc89e5c8315c91dbaf76d26a71eab6ee64455570688cae264479dbfcecd0b4'
CORE_SHA='cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d'
BLOCKED={'D-INT-013':'0390537674178f7761b27927ff5b1cb34a04c8617fcd34544dd03339b079f175','D-INT-015':'34fffb87e0f7128da9bd5d642859037079999bccb2bcf0f336b3e179f8fb8ce0','D-INT-014':'941ce23d715ccb2243dfbcda088c86d64877ea8a0da5cd295256f704f79e87f7','D-INT-016':'c74956ffff17fe376f5ebe7e48b91eb5661c914cbd327a03a62f8d40a1cc4e27'}
RUN=re.compile(r'trm_fem_[0-9a-f]{12}_cal_(?:[0-9]{2}|01_wsv21_rfobs1)\Z')

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def helpers(root, downloads):
    import hashlib,importlib.util
    p=downloads/'threadrom_e3_legacy_response_batch_v1.py'
    need(not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==LEGACY_SHA,'Legacy source drift')
    spec=importlib.util.spec_from_file_location('e3_resume_legacy',p);l=importlib.util.module_from_spec(spec);sys.modules[spec.name]=l;spec.loader.exec_module(l)
    b=l.helpers();ex,inv,old=b.load_helpers(root)
    core=b.load_module(Path(__file__).absolute().with_name('threadrom_e3_response_history_v1_1.py'),CORE_SHA,'e3_resume_core')
    return l,b,ex,inv,old,core

def revised_identity(r):
    base=r['case_run_id'];trial=r['trial_index'];run=r['run_id']
    need(re.fullmatch(r'trm_fem_[0-9a-f]{12}',base) is not None,'Invalid canonical run ID')
    need(type(trial) is int and trial==1 and run==base+'_cal_01_wsv21_rfobs1','Unsupported revised C01 run ID: '+str(run))
    return run

def bind_revision(l,b,root,a,r):
    need(r['case_id'] in BLOCKED and r['case_hash']==BLOCKED[r['case_id']] and r['physics_evidence_grade']==l.C01,'Unexpected revision cohort')
    revised_identity(r)
    need(all(a[k]==r[k] for k in ('case_id','case_hash','case_run_id')),'Atlas identity drift')
    # Existing verified manifest/path/artifact checks remain unchanged; only the
    # allowed naming vocabulary expands for this explicitly cleared cohort.
    return l.legacy_plan(SimpleNamespace(**(vars(b)|{'RUN':RUN})),root,a,r)

def load_row(b,core,directory,x):
    name=x['report_filename'];need(name==f'ThreadROM_E3_history_{x["case_hash"]}_{x["report_sha256"]}.json','Report filename drift')
    p=x['source_artifact_sha256'];pin=core.HistoryPin(x['report_sha256'],x['case_hash'],x['run_id'],x['certificate_sha256'],b.EXTRACTOR,b.INVENTORY,p['input_deck'],p['frd'],p['sta'])
    h=core.load_nodal_history(b.checked(directory/name),pin)
    need(len(h.keys)==x['response_series']==192 and len(h.checkpoints)==x['increments']==20 and x['scalar_values']==3840,'History count drift')
    return h

def live(root,directory,downloads,approved):
    need(approved,'Explicit historical extraction authorization required')
    l,b,ex,inv,old,core=helpers(root,downloads)
    root=b.checked(root,directory=True);directory=b.checked(directory,directory=True)
    need(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Report directory must be outside repository')
    def checkpoint():
        need(inv.git(root,'rev-parse','HEAD').decode().strip()==b.HEAD,'Unexpected checkpoint')
        need(not inv.git(root,'status','--porcelain','--untracked-files=no'),'Unexpected tracked changes')
    checkpoint();sys.path.insert(0,str(root/'src'))
    n=b.load_module(root/'scripts/threadrom_phase4_m5n_local_support_research_v1.py',b.M5N,'e3_resume_m5n')
    atlas,_,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified};rows=[r for r in obs['rows'] if r['case_hash'] in ids];need(len(rows)==20,'Historical cohort drift')
    lookup={r['case_hash']:r for r in rows};aa={n.identity(r):r for r in atlas['cases']}
    prior=json.loads(b.pin_bytes(directory/f'ThreadROM_E3_historical_response_catalog_{CATALOG_SHA}.json',CATALOG_SHA))
    need(prior['schema']=='threadrom.e3.historical_response_catalog.v1' and prior['source_checkpoint']==b.HEAD and prior['previous_batch_sha256']==l.PREVIOUS_SHA,'Previous catalog identity drift')
    need(all(prior[k] is False for k in ('formal_numerical_qualification','training_authorized','production_use_authorized')),'Catalog authority drift')
    need((prior['extractor_sha256'],prior['inventory_sha256'],prior['response_core_sha256'])==(b.EXTRACTOR,b.INVENTORY,b.CORE),'Previous implementation drift')
    need(len(prior['blocked'])==4 and {r['case_id']:r['case_hash'] for r in prior['blocked']}==BLOCKED and all(r['reason']=='Unsupported run identity' for r in prior['blocked']),'Previous blocked cohort drift')
    result=prior['reports'];need(len(result)==16 and len({x['case_hash'] for x in result})==16 and {x['case_hash'] for x in result}==set(lookup)-set(BLOCKED.values()),'Previous completed cohort drift')
    initial={x['case_hash']:x for x in l.read_previous(b,old,directory,rows)}
    for x in result:
        r=lookup[x['case_hash']]
        need(all(x[k]==r[k] for k in ('case_id','case_hash','run_id','engineering_inputs','input_source','physics_evidence_grade')) and x['certificate_sha256']==r['source']['sha256'] and x['source_kind']==r['source']['kind'],'Previous row binding drift')
        if x['case_hash'] in initial:need(x==initial[x['case_hash']],'Previous diversified report binding drift')
        else:
            # Provenance-only check; no FRD content read.
            p=l.legacy_plan(b,root,aa[n.identity(r)],r)
            need(x['source_artifact_sha256']==p['pins'] and x['manifest_sha256']==p['manifest_sha256'],'Previous legacy binding drift')
        load_row(b,core,directory,x)
    print('PASS: 16 prior compact histories verified; no prior FRD content reread.',flush=True)
    plans=[];blocked=[]
    for case,h in sorted(BLOCKED.items()):
        r=lookup[h];print('CLEARED IDENTITY:',case,r['run_id'],'trial',r['trial_index'],flush=True)
        try:plans.append(bind_revision(l,b,root,aa[n.identity(r)],r))
        except (RuntimeError,ValueError,OSError,KeyError,TypeError) as err:
            blocked.append({'case_id':case,'case_hash':h,'reason':str(err)});print('BLOCKED PLAN:',str(err),flush=True)
    need(len({p['paths']['frd'] for p in plans})==len(plans),'Duplicate FRD path')
    print('BOUND_REVISED_PLANS:',len(plans),'FRD_BYTES:',sum(p['paths']['frd'].stat().st_size for p in plans),flush=True)
    for p in plans:
        checkpoint();print('EXTRACT:',p['case_id'],p['run_id'],flush=True)
        try:
            b.pin_bytes(p['manifest'],p['manifest_sha256']);report=b.extract(p,ex,inv,core);b.pin_bytes(p['manifest'],p['manifest_sha256'])
            x=b.publish(directory,p,report,core);x.pop('replay');x.update({k:p[k] for k in ('source_kind','physics_evidence_grade','manifest_sha256')});result.append(x);print('PASS:',x['report_sha256'],flush=True)
        except (RuntimeError,ValueError,OSError,KeyError,TypeError) as err:
            blocked.append({'case_id':p['case_id'],'case_hash':p['case_hash'],'reason':str(err)});print('BLOCKED:',str(err),flush=True)
    checkpoint();need(len(result)+len(blocked)==20 and len({x['case_hash'] for x in result+blocked})==20,'Final accounting drift')
    payload=prior|{'schema':'threadrom.e3.historical_response_catalog.v1_1','predecessor_catalog_sha256':CATALOG_SHA,'response_core_sha256':CORE_SHA,'reports':sorted(result,key=lambda r:r['case_hash']),'blocked':sorted(blocked,key=lambda r:r['case_hash'])}
    out,sha=l.publish_catalog(b,directory,payload)
    print('RECEIPT_JSON:',json.dumps({'status':'HISTORICAL_RESPONSE_CATALOG_COMPLETE' if not blocked else 'HISTORICAL_RESPONSE_CATALOG_PARTIAL','historical_cases':len(result),'prior_cases_reused':16,'revised_cases_recovered':len(result)-16,'scalar_values':3840*len(result),'blocked':blocked,'catalog_filename':out.name,'catalog_sha256':sha,'response_core_sha256':CORE_SHA,'training_authorized':False,'solver_launch':False},sort_keys=True),flush=True)
    print('NO SOLVER / NO TRAINING / NO SIMULATION DATA DELETION / PRIVATE REPORTS ONLY',flush=True)
    return 3 if blocked else 0

def self_test(root,downloads):
    l,b,ex,inv,old,core=helpers(root,downloads)
    l.self_test(b,root)
    case,h=next(iter(BLOCKED.items()));base='trm_fem_0123456789ab';run=base+'_cal_01_wsv21_rfobs1'
    with tempfile.TemporaryDirectory() as td:
        d=Path(td).resolve();rd=d/run;rd.mkdir();cert=d/'certificate.json';cert.write_bytes(b'{}');art=[]
        for role,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]:
            p=rd/(run+ext);p.write_bytes(role.encode());art.append({'role':role,'relative_path':p.relative_to(d).as_posix(),'size_bytes':p.stat().st_size,'sha256':b.sha(p.read_bytes())})
        m={'case_hash':h,'run_id':run,'job_name':run,'disposition':'succeeded','job_finished':True,'return_code':0,'accepted_increment_count':20,'artifacts':art};mp=rd/'fem_run_manifest.json';mp.write_bytes(b.canonical(m))
        r={'case_id':case,'case_hash':h,'case_run_id':base,'trial_index':1,'run_id':run,'source':{'path':cert.name,'kind':'13_HARD_GATES_CERTIFIED','sha256':b.sha(cert.read_bytes())},'physics_evidence_grade':l.C01,'replay_provenance':{'hard_gate_count':13,'hard_gates_passed':13,'deck_sha256':art[0]['sha256'],'manifest_path':mp.relative_to(d).as_posix(),'manifest_sha256':b.sha(mp.read_bytes())},'engineering_inputs':{},'input_source':{}}
        a={k:r[k] for k in ('case_id','case_hash','case_run_id')}|{'primary_run_directory':run};p=bind_revision(l,b,d,a,r)
        need(p['run_id']==run,'Revised identity not retained')
        def rejects(fn):
            try:fn()
            except (RuntimeError,ValueError):return
            raise AssertionError('Expected rejection')
        for bad in (base+'_cal_02_wsv21_rfobs1',run+'_extra','../'+run,'trm_fem_111111111111_cal_01_wsv21_rfobs1'):
            rejects(lambda:bind_revision(l,b,d,a,r|{'run_id':bad}))
        rejects(lambda:bind_revision(l,b,d,a,r|{'trial_index':2}))
        rejects(lambda:bind_revision(l,b,d,a,r|{'case_hash':'a'*64}))
        pins=p['pins'];report={'schema':'threadrom.e3.nodal_response_history.v1','case_hash':h,'run_id':run,'certificate_sha256':p['certificate_sha256'],'source_artifact_sha256':pins,'extractor_sha256':b.EXTRACTOR,'inventory_sha256':b.INVENTORY,'solid_sets':{reg:{'nodes':4,'elements':1} for reg in core.REGIONS},'history':[],'method':core.EXTRACTION_METHOD,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False}
        seq=0
        for i in range(1,21):
            fs={}
            for f,qs in core.FIELDS.items():
                seq+=1;fs[f]={'sequence':seq,'time':i/20,'sets':{reg:{q:{'min':0,'mean':1,'p95':2,'max':3} for q in qs} for reg in core.REGIONS}}
            report['history'].append({'step':i,'increment':1,'sta_total_time':i/20,'fields':fs})
        x=b.publish(d,p,report,core);need(len(load_row(b,core,d,x).keys)==192,'Revised history load failure');need(b.publish(d,p,report,core)['replay'],'Revised replay failure')
        rejects(lambda:load_row(b,old,d,x))
        # Even with a new report digest, unknown identity is not valid.
        for bad in (run+'_extra','../'+run):
            pp=p|{'run_id':bad};rejects(lambda:b.publish(d,pp,report|{'run_id':bad},core))
    print('PASS: revised C01 binding, wrong case/trial/suffix rejection, revised report read/publication/replay, old reader unchanged.')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True,type=Path);ap.add_argument('--downloads',required=True,type=Path);ap.add_argument('--report-directory',type=Path);ap.add_argument('--self-test',action='store_true');ap.add_argument('--owner-authorizes-cleared-historical-extraction',action='store_true');a=ap.parse_args()
    if a.self_test:self_test(a.root,a.downloads)
    else:
        need(a.report_directory is not None,'Report directory required');sys.exit(live(a.root,a.report_directory,a.downloads,a.owner_authorizes_cleared_historical_extraction))
