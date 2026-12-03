"""Read-only IPC bridge to the reviewed governed Engineering Mode launcher.
No solver or fitting. No fallback to unchecked inference.
"""
import hashlib, json, math, os, queue, subprocess, sys, threading, time
from pathlib import Path

LAUNCHER_SHA='b28077090d44f74bf80955a137d18cc55fbc789875bebc72cba86e40c0592689'
HEAD='f8652ad7499d4af47a8c36880f3c5dc8040442a0'
MODEL='76c885414386652d88f89342e17c0c5fd09011497ca2023d6a7b89ac83df237c'
CATALOG='9e1e71834847f9a6b7434b8a0c57bf0f2c53ad6de20f57f5e8a00ab5d1873189'
PASS='HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED'
LIMIT=4*1024*1024

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def num(x):return type(x) in (float,int) and math.isfinite(x)

def safe(p):
    p=Path(p).absolute()
    need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked provider path rejected')
    return p.resolve(strict=True)

def make_request(P,case,key,tolerance,exploratory):
    P.shape(key,'region quantity statistic')
    k=P.H.ResponseKey(**key)
    need(k in P.KEYS,'Unknown response key')
    need(type(exploratory) is bool,'Invalid exploration mode')
    if tolerance is not None:
        P.shape(tolerance,'unit minimum_groups endpoint_max_absolute_error interior_max_absolute_error')
        need(tolerance['unit']==P.H.UNITS[k.quantity] and type(tolerance['minimum_groups']) is int and tolerance['minimum_groups']>=2,'Invalid tolerance unit or group count')
        need(all(num(tolerance[x]) and tolerance[x]>=0 for x in ('endpoint_max_absolute_error','interior_max_absolute_error')),'Two nonnegative physical-unit tolerances required')
    return {'schema':'threadrom.engineering.query.v1','mode':'connected','case':P.canonical_case_payload(case),'trajectory':True,'exploratory':exploratory,'responses':[{'key':key,'tolerance':tolerance}]}

def validate_result(doc,req,case_hash,model=MODEL,catalog=CATALOG):
    need(doc['schema']=='threadrom.engineering.query_result.v1' and doc['mode']=='connected' and doc['provider_scope']=='CONNECTED_GOVERNED_RESEARCH_ONLY' and doc['case_hash']==case_hash and doc['trajectory'] is True,'Connected provider identity mismatch')
    need(all(doc[k] is False for k in ('production_use_authorized','formal_numerical_qualification','solver_launch_authorized','promotion_authorized')),'Connected result authority drift')
    a=doc['assessment'];r=a['research_rom'];c=r['canonical_disposition'];rows=r['responses']
    need(a['schema']=='threadrom.engineering.screened_assessment.v1' and a['case_hash']==case_hash and r['model_sha256']==model and r['catalog_sha256']==catalog and r['prediction_interval'] is None,'Model/assessment provenance mismatch')
    need(all(r[k] is False for k in ('production_use_authorized','promotion_authorized','formal_numerical_qualification')),'ROM result authority drift')
    need(c is None or ('prediction' not in c and c['case_hash']==case_hash and c['model_sha256']==model),'Raw prediction or identity drift')
    expected=req['responses'][0];need(len(rows)==1 and rows[0]['key']==expected['key'] and rows[0]['tolerance']==expected['tolerance'],'Response identity mismatch')
    row=rows[0];v=row['value'];t=expected['tolerance'];q=row['historical_quality']
    if v is not None:
        need(row['status']==PASS and t is not None and q is not None and row['unit']==t['unit']==q['unit'],'Unscreened prediction rejected')
        need(c is not None and c['status']=='CANONICAL_SUPPORT_RESEARCH_PREDICTION_NOT_QUALIFIED' and c['exploratory_opt_in']==req['exploratory'],'Canonical support mismatch')
        need(q['geometry_groups']>=t['minimum_groups'] and q['endpoint_max_absolute_error']<=t['endpoint_max_absolute_error'] and q['interior_path_max_absolute_error']<=t['interior_max_absolute_error'],'Historical error screen mismatch')
        need(type(v) is list and len(v)==20 and all(num(x) for x in v),'Invalid predicted history')
        need(c['path_grid']==[i/20 for i in range(1,21)],'Prediction grid mismatch')
    else:need(row['status']!=PASS,'Missing screened prediction')
    # Return only the screened ROM view, not a second assessment or raw histories.
    return {'case_hash':case_hash,'research_rom':r,'mode':'connected','trajectory':True,'exploratory':req['exploratory'],'production_use_authorized':False,'formal_numerical_qualification':False}

class Bridge:
    def __init__(self,root,snapshot,reports,*,exclusive):
        need(exclusive is True,'Explicit exclusive research window required')
        need(os.name=='nt','Live provider activation is supported on the Windows research workstation only')
        self.root=safe(root);snapshot=safe(snapshot);reports=safe(reports)
        need(all(not p.is_relative_to(self.root) and not self.root.is_relative_to(p) for p in (snapshot,reports)),'Private path boundary failure')
        launcher=safe(self.root/'scripts/threadrom_engineering.py')
        need(launcher.is_relative_to(self.root) and hashlib.sha256(launcher.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==LAUNCHER_SHA,'Reviewed launcher fingerprint mismatch')
        head=subprocess.check_output(['git','-C',str(self.root),'rev-parse','HEAD'],text=True,timeout=15).strip()
        need(head==HEAD,'Unexpected research checkpoint')
        # Original engine requires a writer-free window. Check solver processes
        # at activation; this cannot establish absence of other writers.
        ps='@(Get-Process -Name ccx* -ErrorAction SilentlyContinue).Count'
        count=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],text=True,timeout=45).strip()
        need(count=='0','Active CalculiX process or process-count check failed')
        # -I retains the venv dependencies, but excludes script dir: explicitly
        # add the verified script path, then run the reviewed launcher unchanged.
        bootstrap='import runpy,sys; p=sys.argv.pop(1); sys.path.insert(0,str(__import__("pathlib").Path(p).parent)); sys.argv[0]=p; runpy.run_path(p,run_name="__main__")'
        args=[sys.executable,'-I','-B','-u','-c',bootstrap,str(launcher),'--root',str(self.root),'--report-directory',str(reports),'--snapshot-directory',str(snapshot),'--owner-authorizes-exact-evidence','--owner-authorizes-research-query','--owner-confirms-exclusive-window','--stdin-jsonl']
        self._start(args)
    def _start(self,args):
        self.process=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=None)
        self.lines=queue.Queue(maxsize=1);self.closed=False
        def reader():
            try:
                while True:
                    line=self.process.stdout.readline(LIMIT+1)
                    self.lines.put(line,timeout=5)
                    if not line or len(line)>LIMIT:return
            except (OSError,ValueError,queue.Full):return
        self.thread=threading.Thread(target=reader,daemon=True);self.thread.start()
    def query(self,req,case_hash):
        need(not self.closed and self.process.poll() is None,'Connected session closed; restart explicitly after checking terminal output')
        start=time.perf_counter_ns()
        try:
            self.process.stdin.write((json.dumps(req,allow_nan=False)+'\n').encode());self.process.stdin.flush()
            raw=self.lines.get(timeout=180)
            need(raw and len(raw)<=LIMIT and raw.endswith(b'\n'),'Connected worker stopped or returned an incomplete response')
            out=validate_result(json.loads(raw),req,case_hash)
            out['round_trip_ms']=(time.perf_counter_ns()-start)/1e6
            return out
        except Exception as e:
            self.close();raise RuntimeError('Connected query failed; session closed: '+str(e)) from e
    def close(self):
        if self.closed:return
        self.closed=True
        try:self.process.stdin.close()
        except OSError:pass
        try:self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
        self.process.stdout.close()
