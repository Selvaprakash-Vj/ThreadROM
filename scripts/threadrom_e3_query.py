"""Private local Engineering Mode query CLI. No network service, solver or fitting.
The connected provider requires the governed repository and compact research reports.
"""
import argparse
from contextlib import redirect_stdout
from dataclasses import asdict,replace
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

HEAD='acd41787701295d93dd882f795c9370c78915254'
SNAPSHOT='c092e7d5cbb6419e36b08262e04ab788cfbd129b205ec09b9c95bfb90cbe942e'
PINS={
 'src/threadrom/engineering_query.py':'ce49f0ba37f8e3c24a7684b0f4739e4ee32f599137f8e1a5bbb44dcde8722396',
 'src/threadrom/engineering_portable.py':'13360ae8ee831c1170dbbc5f5f12f99b805a7bf99f46cf7edc8b01b02cd97a7e',
 'src/threadrom/engineering_screened_assessment.py':'c1bedfa7192a21548553cdfc326b44116ff5fd6e1cb2d1704bcbc499aab50b5e',
 'scripts/threadrom_e3_verify_screened_assessment.py':'741a39d0001dacf3bfcc431172a1cfa2f65d44fa7e03a1d628e84daacfbb96b2',
 'scripts/threadrom_e3_export_portable.py':'db52be71084d77047f0d2c39e0395ee9196337ae5d1c6f1f63e5dbb95480c5d4',
 'scripts/threadrom_e3_verify_engineering_assessment.py':'571467f1f0c70ffc726a9582977954868c2886a275a0f880d77c7a42901a0fe5',
 'scripts/threadrom_e3_verify_canonical_response.py':'082353e8cfaa6ba48ff44fa216e440b351817722eea7238753e899197432ed41',
}
LIMIT=1024*1024

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def safe(p):
    p=Path(p).absolute();need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked path rejected');return p

def check(root):
    result={}
    for rel,h in PINS.items():
        raw=safe(root/rel).read_bytes();need(sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel);result[rel]=sha256(raw).hexdigest()
    return result

def open_sessions(root,directory,snapshot,*,owner_authorizes_exact_evidence,owner_authorizes_research_query):
    """Owner-controlled local session construction. Caller excludes all writers."""
    root=safe(root).resolve(strict=True);directory=safe(directory).resolve(strict=True);snapshot=safe(snapshot).resolve(strict=True)
    need(not directory.is_relative_to(root) and not root.is_relative_to(directory) and not snapshot.is_relative_to(root) and not root.is_relative_to(snapshot),'Private directory boundary')
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Unexpected tracked changes')
    pins=check(root);sys.path[:0]=[str(root/'src'),str(root/'scripts')]
    import threadrom_e3_verify_screened_assessment as G
    import threadrom_e3_verify_engineering_assessment as A
    import threadrom_e3_verify_canonical_response as V
    import threadrom_e3_screen_responses as S
    import threadrom_e3_export_portable as X
    from threadrom import engineering_query as Q
    from threadrom import engineering_screened_assessment as E
    from threadrom import engineering_response_canonical as C
    from threadrom import engineering_portable as P
    authority=V.pin_sources(root);analytical=A.check(root);quality=G.check(root);portable_sources=X.source_bytes(root)
    portable=P.PortableSession(snapshot,SNAPSHOT);screen=None;session=None;bindings={}
    if owner_authorizes_research_query:
        need(S.HEAD=='eae0471a2a9ad4541c0678d1e963370890b4a878','Historical loader drift');S.HEAD=HEAD
        try:_,pop,_=S.load(root,directory)
        finally:S.HEAD='eae0471a2a9ad4541c0678d1e963370890b4a878'
        model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
        bindings,missing=C.bind_anchors(model,C.historical_templates(root,V.DESIGN));need(len(bindings)==20 and not missing,'Canonical anchor binding drift')
        need(portable.catalog_sha256==model.catalog_sha256 and dict(portable.cases())=={h:P.canonical_case_payload(c) for h,c in bindings.items()},'Snapshot/model population mismatch')
        session=C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=V.ATLAS,policy_sha256=V.POLICY,successor_sha256=V.SUCCESSOR,domain_sha256=V.DOMAIN)
        p=model.evaluation_pins;nb=G.read(directory,'ThreadROM_E3_nested_selection',p['nested']);tb=G.read(directory,'ThreadROM_E3_trajectory_review',p['trajectory'])
        screen=E.ScreenedAssessmentSession(session,pop,nested_bytes=nb,trajectory_bytes=tb)
    def verify():
        need(check(root)==pins and V.pin_sources(root)==authority and A.check(root)==analytical and G.check(root)==quality and X.source_bytes(root)==portable_sources,'Source drift during session')
        if session is not None:session._check_pins()
    def query(doc):
        return Q.dispatch(doc,portable=portable,screened=screen,owner_authorizes_exact_evidence=owner_authorizes_exact_evidence,owner_authorizes_research_query=owner_authorizes_research_query)
    verify();return Q,portable,screen,bindings,query,verify

def audit(Q,portable,screen,bindings,query,verify):
    from threadrom.case.reference_cases import phase2_certification_case
    from threadrom import engineering_screened_assessment as E
    need(screen is not None and len(bindings)==20,'Audit requires connected owner authorization')
    for h,c in sorted(bindings.items()):
        d=Q.request(c,mode='offline',trajectory=True);r=query(d)
        need(r['case_hash']==h and r['assessment']==portable.query(c,trajectory=True,owner_authorizes_exact_evidence=True),'Offline query parity drift')
        need(r['assessment']['exact_fem']['status']=='EXACT_FEM_NODAL_HISTORY_RESEARCH_ONLY','Offline evidence unavailable')
    key=Q.H.ResponseKey('BOLT','von_mises_stress_mpa','p95');t=E.ErrorTolerance('MPa',2,1e6,1e6)
    rows=[{'key':asdict(key),'tolerance':asdict(t)}]
    base=phase2_certification_case();r01=replace(base,loading=replace(base.loading,target_preload_n=18000.))
    need(Q.P.case_sha256(r01)=='1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c','R01 identity drift')
    d=Q.request(r01,mode='connected',trajectory=True,exploratory=True,responses=rows);r=query(d)
    direct=screen.query(r01,requests={key:t},trajectory=True,exploratory=True,owner_authorizes_research_query=True)
    need(r['assessment']==direct,'Connected screen parity drift')
    def record(v):return v['assessment']['research_rom']['responses'][0]
    need(record(r)['status']=='HISTORICAL_ERROR_SCREEN_MET_NOT_VALIDATED' and len(record(r)['value'])==20,'Exploratory diagnostic response drift')
    need(record(query(d|{'exploratory':False}))['value'] is None,'Strict prediction leaked')
    need(record(query(d|{'responses':[{'key':asdict(key),'tolerance':None}]}))['value'] is None,'No-tolerance prediction leaked')
    ext=replace(r01,loading=replace(r01.loading,external_axial_load_n=100.));service=query(Q.request(ext,mode='connected',exploratory=True,responses=rows))
    need(record(service)['value'] is None and service['assessment']['analytical']['assessment'] is not None,'Service-load boundary drift')
    observed=bindings[sorted(bindings)[0]];off=Q.request(observed,mode='offline',trajectory=True)
    novel=query(Q.request(r01,mode='offline',trajectory=True));need(not novel['assessment']['exact_fem']['responses'] and novel['assessment']['research_rom']['prediction'] is None,'Offline novel result leak')
    broad=[{'key':asdict(k),'tolerance':{'unit':Q.H.UNITS[k.quantity],'minimum_groups':2,'endpoint_max_absolute_error':1e6,'interior_max_absolute_error':1e6}} for k in Q.P.KEYS]
    full=d|{'responses':broad}
    def timing(doc):
        expected=query(doc);times=[]
        for _ in range(20):
            start=time.perf_counter_ns();actual=query(doc);verify();json.dumps(actual,sort_keys=True,allow_nan=False);times.append((time.perf_counter_ns()-start)/1e6);need(actual==expected,'Query replay drift')
        return {'median_ms':statistics.median(times),'max_ms':max(times),'queries':len(times)}
    return {'status':'LOCAL_ENGINEERING_QUERY_CONTRACT_VERIFIED_RESEARCH_ONLY','snapshot_sha256':SNAPSHOT,'observed_exact_parity_cases':len(bindings),'connected_screen_parity':True,'strict_r01_abstain':True,'missing_tolerance_withheld':True,'offline_novel_abstain':True,'analytical_service_load_preserved':True,'diagnostic_tolerances_not_design_criteria':True,'offline_trajectory':timing(off),'connected_trajectory':timing(full),'timing_scope':'loaded local dispatch, all 192 response series, source/authority recheck and JSON serialization; excludes startup, session construction, IPC and rendering','production_use_authorized':False,'promotion_authorized':False,'formal_numerical_qualification':False,'solver_launch':False,'refit':False,'raw_frd_read':False}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',required=True,type=Path);ap.add_argument('--snapshot-directory',required=True,type=Path);ap.add_argument('--owner-authorizes-exact-evidence',action='store_true');ap.add_argument('--owner-authorizes-research-query',action='store_true');ap.add_argument('--owner-confirms-exclusive-window',action='store_true')
    mode=ap.add_mutually_exclusive_group(required=True);mode.add_argument('--audit',action='store_true');mode.add_argument('--request-json',type=Path);mode.add_argument('--stdin-jsonl',action='store_true');a=ap.parse_args()
    need(a.owner_confirms_exclusive_window,'Exclusive owner-controlled window required')
    if a.audit:need(a.owner_authorizes_exact_evidence and a.owner_authorizes_research_query,'Audit requires both owner authorizations')
    start=time.perf_counter_ns()
    with redirect_stdout(sys.stderr):Q,p,s,b,query,verify=open_sessions(a.root,a.report_directory,a.snapshot_directory,owner_authorizes_exact_evidence=a.owner_authorizes_exact_evidence,owner_authorizes_research_query=a.owner_authorizes_research_query)
    startup=(time.perf_counter_ns()-start)/1e6
    def emit(obj):print(json.dumps(obj,sort_keys=True,allow_nan=False),flush=True)
    if a.audit:
        r=audit(Q,p,s,b,query,verify);verify();r['session_construction_ms']=startup;print('RECEIPT_JSON: '+json.dumps(r,sort_keys=True,allow_nan=False));return
    if a.request_json:
        with safe(a.request_json).open('rb') as f:raw=f.read(LIMIT+1)
        need(len(raw)<=LIMIT,'Request too large');r=query(Q.P.decode(raw));verify();emit(r);return
    while True:
        raw=sys.stdin.buffer.readline(LIMIT+1)
        if not raw:break
        need(len(raw)<=LIMIT,'Request too large')
        # Fail closed on malformed requests or authority drift; no automatic fallback.
        r=query(Q.P.decode(raw));verify();emit(r)

if __name__=='__main__':main()
