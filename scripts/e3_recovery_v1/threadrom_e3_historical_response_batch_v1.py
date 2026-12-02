"""E3 research-only response extraction for the previously cleared diversified cohort.
No solver, model fit, protected source search, or repo mutation. One pass per FRD.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, io, json, math, os, re, stat, sys, tempfile
from pathlib import Path

HEAD='937b9cef93ee3b4c17e4a777187f037ed1c09d6b'
EXTRACTOR='fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff'
INVENTORY='6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686'
M5N='48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009'
M5H='0370c9b05b877a451539e2fbcd10875352a5e5478d5fdd7526ac91cde6c4bc91'
CORE='de4b66a83a5e7f5963f28dd27377aafeae2635328121f9ced97c11f3ebef2892'
GRADE='DIVERSIFIED_ATLAS_PINNED_13_RECORDED_GATES'
REGIONS={'BOLT','NUT','HEAD_SIDE_MEMBER','NUT_SIDE_MEMBER'}
HEX=re.compile(r'[0-9a-f]{64}\Z')
RUN=re.compile(r'trm_fem_[0-9a-f]{12}_cal_[0-9]{2}\Z')

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def canonical(obj): return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def checked(p, directory=False, missing=False):
    p=Path(p).absolute()
    for node in (*reversed(p.parents),p):
        try: s=node.lstat()
        except FileNotFoundError:
            need(missing and node==p,'Missing path: '+str(node));continue
        need(not stat.S_ISLNK(s.st_mode) and not (getattr(s,'st_file_attributes',0)&0x400),'Linked path: '+str(node))
        need(stat.S_ISDIR(s.st_mode) if node!=p or directory else stat.S_ISREG(s.st_mode),'Unexpected path type: '+str(node))
    return p

def relative(root,rel):
    p=Path(rel)
    need(not p.is_absolute() and not p.drive and '..' not in p.parts and ':' not in str(p),'Unsafe relative source path')
    return checked(root/p)

def pin_bytes(p,h):
    need(type(h) is str and HEX.fullmatch(h) is not None,'Malformed digest')
    raw=checked(p).read_bytes();need(sha(raw)==h,'Source digest mismatch: '+p.name);return raw

def load_module(p,h,name):
    pin_bytes(p,h)
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m

def load_helpers(root):
    base=Path(__file__).absolute().parent
    ex=load_module(base/'threadrom_e3_nodal_response_history_v1.py',EXTRACTOR,'e3_batch_extractor')
    inv=load_module(base/'threadrom_e3_evidence_inventory_v1.py',INVENTORY,'e3_batch_inventory')
    core=load_module(root/'src/threadrom/engineering_response_history.py',CORE,'e3_batch_core')
    return ex,inv,core

def plan(root,n,h):
    atlas,snapshot,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified}; need(len(ids)==20,'Stronger-evidence cohort drift')
    selected=[r for r in obs['rows'] if r['case_hash'] in ids and r['physics_evidence_grade']==GRADE]
    need(len(selected)==14 and len({r['case_hash'] for r in selected})==14,'Diversified cohort drift')
    aa={n.identity(r):r for r in atlas['cases']};ss={n.identity(r):r for r in snapshot['rows']}
    plans=[]
    for r in sorted(selected,key=lambda r:r['case_hash']):
        i=n.identity(r);a=aa[i];s=ss[i];e=h.primary(a)
        need(e['kind']==h.KIND and r['source']=={k:e[k] for k in ('path','sha256','kind')},'Certificate source binding drift')
        p=relative(root,e['path']);cert=json.loads(pin_bytes(p,e['sha256']))
        bound=h.bind(a,s,e,cert)
        run=bound['run_id'];need(RUN.fullmatch(run) is not None and run==r['run_id'],'Accepted run mismatch')
        need(p.name=='diversified_governed_physics_certificate.json' and p.parent.name==run,'Unsupported certificate placement')
        need(math.isclose(bound['target']['value'],r['target']['value'],rel_tol=1e-10,abs_tol=1e-12),'Existing target mismatch')
        pins={k:cert['artifact_sha256'][k] for k in ('input_deck','frd','sta')}
        need(all(type(v) is str and HEX.fullmatch(v) is not None for v in pins.values()),'Malformed artifact pin')
        paths={k:p.parent/(run+ext) for k,ext in [('input_deck','.inp'),('frd','.frd'),('sta','.sta')]}
        plans.append({'case_hash':r['case_hash'],'case_id':r['case_id'],'run_id':run,'certificate':p,'certificate_sha256':e['sha256'],'pins':pins,'paths':paths,'engineering_inputs':r['engineering_inputs'],'input_source':r['input_source']})
    need(len({p['paths']['frd'] for p in plans})==len(plans),'Duplicate FRD path')
    return plans

def extract(p,ex,inv,core):
    # Reverify the bound certificate before and after the extraction.
    pin_bytes(p['certificate'],p['certificate_sha256'])
    paths=p['paths'];pins=p['pins']
    raw=pin_bytes(paths['sta'],pins['sta']);pairs=inv.accepted_pairs(raw)
    rows=[m.groups() for line in raw.decode('ascii').splitlines() if (m:=inv.STA_RE.fullmatch(line))]
    times={(int(r[0]),int(r[1])):float(r[4].replace('D','E').replace('d','e')) for r in rows}
    ts=[times[k] for k in sorted(times)]
    need(set(times)==pairs and len(ts)==20 and all(math.isfinite(v) and v>0 for v in ts) and all(a<b for a,b in zip(ts,ts[1:])) and abs(ts[-1]-1)<5e-6,'Unsupported accepted history')
    with checked(paths['input_deck']).open('rb') as f: digest,regions,counts=ex.deck_regions(f)
    need(digest==pins['input_deck'],'Deck digest mismatch');need(set(regions)==REGIONS,'Unsupported region names')
    with checked(paths['frd']).open('rb',buffering=4*1024*1024) as f:digest,history=ex.frd_history(f,regions,times)
    need(digest==pins['frd'],'FRD digest mismatch')
    pin_bytes(p['certificate'],p['certificate_sha256'])
    return {'schema':'threadrom.e3.nodal_response_history.v1','case_hash':p['case_hash'],'run_id':p['run_id'],'certificate_sha256':p['certificate_sha256'],'source_artifact_sha256':pins,'extractor_sha256':EXTRACTOR,'inventory_sha256':INVENTORY,'solid_sets':{k:{'nodes':len(v),'elements':counts[k]} for k,v in regions.items()},'history':history,'method':core.EXTRACTION_METHOD,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False}

def publish(directory,p,report,core):
    raw=canonical(report);digest=sha(raw);name=f'ThreadROM_E3_history_{p["case_hash"]}_{digest}.json'
    dest=checked(directory/name,missing=True);pending=checked(dest.with_name(dest.name+'.pending'),missing=True)
    pin=core.HistoryPin(digest,p['case_hash'],p['run_id'],p['certificate_sha256'],EXTRACTOR,INVENTORY,p['pins']['input_deck'],p['pins']['frd'],p['pins']['sta'])
    existed=dest.exists()
    if existed: need(dest.read_bytes()==raw,'Conflicting existing report')
    if pending.exists():need(pending.read_bytes()==raw,'Conflicting pending report; preserve it')
    elif not existed:
        with pending.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    source=dest if existed else pending
    h=core.load_nodal_history(source,pin);need(len(h.keys)==192 and len(h.checkpoints)==20,'Response interface accounting drift')
    if not existed:os.link(pending,dest)
    need(dest.read_bytes()==raw,'Publication drift')
    if pending.exists():need(pending.read_bytes()==raw,'Pending drift');pending.unlink()
    return {'case_hash':p['case_hash'],'case_id':p['case_id'],'run_id':p['run_id'],'certificate_sha256':p['certificate_sha256'],'source_artifact_sha256':p['pins'],'engineering_inputs':p['engineering_inputs'],'input_source':p['input_source'],'report_filename':name,'report_sha256':digest,'response_series':192,'increments':20,'scalar_values':3840,'replay':existed}

def live(root,directory,approved):
    need(approved,'Explicit research-only historical extraction authorization required')
    root=checked(root,directory=True);directory=checked(directory,directory=True)
    need(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Report directory must be separate from repo')
    ex,inv,core=load_helpers(root)
    def checkpoint():
        need(inv.git(root,'rev-parse','HEAD').decode().strip()==HEAD,'Unexpected checkpoint')
        need(not inv.git(root,'status','--porcelain','--untracked-files=no'),'Unexpected tracked worktree changes')
    checkpoint();sys.path.insert(0,str(root/'src'))
    n=load_module(root/'scripts/threadrom_phase4_m5n_local_support_research_v1.py',M5N,'e3_batch_m5n')
    h=load_module(root/'scripts/threadrom_phase4_m5h_cached_target_binding_v1_1.py',M5H,'e3_batch_m5h')
    plans=plan(root,n,h)
    print('PASS: 14 diversified certificates bound; six other stronger-evidence cases deferred; no additional raw-source discovery.',flush=True)
    sizes=[];unavailable=0
    for p in plans:
        try:sizes.append(checked(p['paths']['frd']).stat().st_size)
        except (RuntimeError,OSError):unavailable+=1
    print('AVAILABLE_FRD_BYTES_TO_READ:',sum(sizes),'UNAVAILABLE_FRD_PATHS:',unavailable,flush=True)
    results=[];blocked=[]
    for i,p in enumerate(plans,1):
        checkpoint();print(f'CASE {i}/{len(plans)} | {p["case_id"]} | {p["run_id"]}',flush=True)
        try:
            r=extract(p,ex,inv,core);row=publish(directory,p,r,core);results.append(row)
            print('PASS:',row['report_sha256'],flush=True)
        except (RuntimeError,ValueError,OSError,KeyError,TypeError) as err:
            blocked.append({'case_hash':p['case_hash'],'case_id':p['case_id'],'run_id':p['run_id'],'reason':str(err)});print('BLOCKED:',str(err),flush=True)
    checkpoint()
    # Replay status is execution metadata, not content identity.
    report={'schema':'threadrom.e3.historical_response_batch.v1','source_checkpoint':HEAD,'source_grade':GRADE,'stronger_evidence_rows':20,'planned_cases':14,'legacy_cases_deferred':6,'extractor_sha256':EXTRACTOR,'inventory_sha256':INVENTORY,'response_core_sha256':CORE,'reports':[{k:v for k,v in r.items() if k!='replay'} for r in results],'blocked':blocked,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False}
    raw=canonical(report);digest=sha(raw);out=checked(directory/f'ThreadROM_E3_historical_response_batch_{digest}.json',missing=True);pending=checked(out.with_name(out.name+'.pending'),missing=True)
    if out.exists():need(out.read_bytes()==raw,'Conflicting batch report')
    if pending.exists():need(pending.read_bytes()==raw,'Conflicting pending batch report')
    elif not out.exists():
        with pending.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if not out.exists():os.link(pending,out)
    need(out.read_bytes()==raw,'Batch publication drift')
    if pending.exists():need(pending.read_bytes()==raw,'Pending batch drift');pending.unlink()
    print('RECEIPT_JSON:',json.dumps({'status':'HISTORICAL_RESPONSE_BATCH_COMPLETE' if len(results)==14 else 'HISTORICAL_RESPONSE_BATCH_PARTIAL_BLOCKED','complete_cases':len(results),'planned_cases':14,'deferred_legacy_cases':6,'blocked_cases':blocked,'response_series_per_case':192,'scalar_values_total':3840*len(results),'report_directory':str(directory),'batch_filename':out.name,'batch_sha256':digest,'formal_numerical_qualification':False,'training_authorized':False,'solver_launch':False},sort_keys=True),flush=True)
    print('NO SOLVER / NO TRAINING / NO DELETION / PRIVATE RESEARCH REPORTS ONLY',flush=True)
    return 0 if len(results)==14 else 3

def self_test(root):
    ex,inv,core=load_helpers(root);ex.self_test()
    with tempfile.TemporaryDirectory() as td:
        d=Path(td).resolve();deck=b'*NODE\n'+b''.join(f'{i},0,0,0\n'.encode() for i in range(1,17))
        for k,r in enumerate(sorted(REGIONS)):deck+=f'*ELEMENT, TYPE=C3D4, ELSET={r}\n{k+1}, {4*k+1},{4*k+2},{4*k+3},{4*k+4}\n'.encode()
        frd=b'';sta=b'';seq=0
        for i in range(1,21):
            t=i/20;sta+=f'{i} 1 1 3 {t:.8f} 0.05 0.05\n'.encode()
            for name,vals in [('DISP',[3,4,0]),('STRESS',[100,0,0,0,0,0]),('TOSTRAIN',[.001,0,0,0,0,0])]:
                seq+=1;frd+=f'    1PSTEP {seq} 1 {i}\n'.encode()+b'  100CL     '+f'{t:12.5E}\n'.encode()+f' -4 {name} {len(ex.SCHEMAS[name])}\n'.encode()+b''.join(f' -5 {c}\n'.encode() for c in ex.SCHEMAS[name])+b''.join(f' -1{j:10d}'.encode()+b''.join(f'{v: .5E}'.encode() for v in vals)+b'\n' for j in range(1,17))+b' -3\n'
        paths={};pins={}
        for k,raw in [('input_deck',deck),('sta',sta),('frd',frd)]:paths[k]=d/k;paths[k].write_bytes(raw);pins[k]=sha(raw)
        cert=d/'cert.json';cert.write_bytes(b'{}');p={'certificate':cert,'certificate_sha256':sha(b'{}'),'case_hash':'a'*64,'case_id':'synthetic','run_id':'trm_fem_0123456789ab_cal_02','paths':paths,'pins':pins,'engineering_inputs':{},'input_source':{}}
        report=extract(p,ex,inv,core);row=publish(d,p,report,core);need(not row['replay'],'Unexpected replay');need(publish(d,p,report,core)['replay'],'Replay failed')
        paths['frd'].write_bytes(frd+b'\n')
        try:extract(p,ex,inv,core)
        except RuntimeError as err:need('FRD digest mismatch' in str(err),'Wrong digest rejection')
        else:raise AssertionError('Changed FRD accepted')
        try:relative(d,'../escape')
        except RuntimeError:pass
        else:raise AssertionError('Unsafe path accepted')
    print('PASS: synthetic 20-increment extraction, 192-series interface, immutable publication/replay, digest drift and path rejection.')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',type=Path);ap.add_argument('--self-test',action='store_true');ap.add_argument('--owner-authorizes-cleared-historical-extraction',action='store_true');a=ap.parse_args()
    if a.self_test:self_test(a.root)
    else:
        need(a.report_directory is not None,'Explicit report directory required');sys.exit(live(a.root,a.report_directory,a.owner_authorizes_cleared_historical_extraction))
