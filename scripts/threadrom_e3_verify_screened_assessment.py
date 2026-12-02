"""Read-only live audit of screened assessment. Diagnostic tolerances are NOT design criteria."""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

HEAD='acd41787701295d93dd882f795c9370c78915254'
PINS={'scripts/threadrom_e3_verify_engineering_assessment.py':'571467f1f0c70ffc726a9582977954868c2886a275a0f880d77c7a42901a0fe5',
      'scripts/threadrom_e3_verify_canonical_response.py':'082353e8cfaa6ba48ff44fa216e440b351817722eea7238753e899197432ed41',
      'src/threadrom/engineering_response_quality.py':'c1855c04f7a636350482620e1a1ed05b9d1bda740305824d1720110a6b690382'}

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def safe(p):
    p=p.absolute();need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked path rejected');return p

def check(root):
    actual={}
    for rel,h in PINS.items():
        raw=safe(root/rel).read_bytes();need(sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel);actual[rel]=sha256(raw).hexdigest()
    return actual

def read(directory,prefix,pin):
    need(len(pin)==64 and all(c in '0123456789abcdef' for c in pin),'Invalid evaluation pin')
    with safe(directory/f'{prefix}_{pin}.json').open('rb') as f:raw=f.read(64*1024*1024+1)
    need(len(raw)<=64*1024*1024 and sha256(raw).hexdigest()==pin,'Evaluation report drift');return raw

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',required=True,type=Path);ap.add_argument('--owner-authorizes-cleared-historical-review',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_cleared_historical_review,'Explicit cleared research review required')
    root=safe(a.root).resolve(strict=True);directory=safe(a.report_directory).resolve(strict=True)
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Unexpected tracked changes')
    pins=check(root);sys.path[:0]=[str(root/'src'),str(root/'scripts')]
    import threadrom_e3_verify_engineering_assessment as A
    import threadrom_e3_verify_canonical_response as V
    import threadrom_e3_screen_responses as S
    from threadrom import engineering_screened_assessment as G
    from threadrom import engineering_response_canonical as C
    from threadrom.case.reference_cases import phase2_certification_case
    import numpy as np
    authority=V.pin_sources(root);analytical=A.check(root)
    need(S.HEAD=='eae0471a2a9ad4541c0678d1e963370890b4a878','Historical loader contract drift');S.HEAD=HEAD
    _,pop,_=S.load(root,directory)
    model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
    bindings,missing=C.bind_anchors(model,C.historical_templates(root,V.DESIGN));need(len(bindings)==20 and not missing,'Canonical anchor binding drift')
    session=C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=V.ATLAS,policy_sha256=V.POLICY,successor_sha256=V.SUCCESSOR,domain_sha256=V.DOMAIN)
    p=model.evaluation_pins;nb=read(directory,'ThreadROM_E3_nested_selection',p['nested']);tb=read(directory,'ThreadROM_E3_trajectory_review',p['trajectory'])
    start=time.perf_counter_ns();screen=G.ScreenedAssessmentSession(session,pop,nested_bytes=nb,trajectory_bytes=tb);profile_ms=(time.perf_counter_ns()-start)/1e6
    # Intentionally permissive diagnostic values to exercise cohort screening,
    # NOT engineering accuracy requirements or recommended design tolerances.
    broad={k:G.ErrorTolerance(G.H.UNITS[k.quantity],2,1e6,1e6) for k in G.KEYS}
    zero={k:G.ErrorTolerance(G.H.UNITS[k.quantity],2,0.,0.) for k in G.KEYS}
    def counts(r):return dict(Counter(x['status'] for x in r['research_rom']['responses']))
    def released(r):return sum(x['value'] is not None for x in r['research_rom']['responses'])
    def parity(r,c,trajectory):
        raw=session.query(c,owner_authorizes_research_query=True,exploratory=True,trajectory=trajectory)
        for k,x in zip(G.KEYS,r['research_rom']['responses']):
            if x['value'] is not None:
                i=G.KEYS.index(k);expected=[v[i] for v in raw['prediction']] if trajectory else raw['prediction'][i];need(x['value']==expected,'Released prediction parity drift')
    anchor_counts=Counter()
    for h,c in sorted(bindings.items()):
        r=screen.query(c,requests=broad,owner_authorizes_research_query=True);need(r['case_hash']==h and r['research_rom']['support_class']=='OBSERVED_INPUT','Observed support drift')
        need(released(r)==0 and all(x['status']=='INSUFFICIENT_MATCHED_HISTORICAL_EVIDENCE' for x in r['research_rom']['responses']),'Observed input incorrectly assigned held-out error evidence');anchor_counts.update(counts(r))
    base=phase2_certification_case();r01=replace(base,loading=replace(base.loading,target_preload_n=18000.))
    need(C.case_sha256(r01)=='1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c','R01 identity drift')
    strict=screen.query(r01,requests=broad,owner_authorizes_research_query=True);need(released(strict)==0,'Strict R01 unexpectedly released')
    opt=dict(owner_authorizes_research_query=True,exploratory=True)
    r=screen.query(r01,requests=broad,**opt);t=screen.query(r01,requests=broad,trajectory=True,**opt);z=screen.query(r01,requests=zero,trajectory=True,**opt);default=screen.query(r01,**opt)
    need(r['research_rom']['support_class']=='LOCAL_RANGE_EXTRAPOLATION','R01 support drift');need(released(default)==0 and released(z)<=released(t)<=released(r),'Screen ordering drift');parity(r,r01,False);parity(t,r01,True)
    ext=replace(base,loading=replace(base.loading,external_axial_load_n=100.));service=screen.query(ext,requests=broad,**opt);need(released(service)==0 and service['analytical']['assessment'] is not None,'Analytical independence drift')
    times=[]
    for _ in range(20):
        start=time.perf_counter_ns();v=screen.query(r01,requests=broad,trajectory=True,**opt);times.append((time.perf_counter_ns()-start)/1e6);need(v==t,'Query replay drift')
    need(check(root)==pins and A.check(root)==analytical and V.pin_sources(root)==authority,'Source drift during audit');session._check_pins()
    print('RECEIPT_JSON: '+json.dumps({'status':'RESPONSE_LEVEL_HISTORICAL_SCREEN_AUDITED_RESEARCH_ONLY','model_sha256':model.sha256,'evaluation_pins':p,'canonical_observed_anchors':len(bindings),'observed_response_dispositions':dict(anchor_counts),'quality_strata':len(screen._quality.strata()),'profile_construction_ms':profile_ms,'r01_strict':counts(strict),'r01_exploratory_endpoint':counts(r),'r01_exploratory_trajectory':counts(t),'r01_zero_tolerance_trajectory':counts(z),'r01_no_tolerance':counts(default),'r01_matched_group_count':screen._quality.counts(C.M.L.features(C._project(r01))[2],r['research_rom']['support_class'])[1],'diagnostic_tolerances_not_design_criteria':True,'analytical_service_load_preserved':True,'timing':{'queries':len(times),'median_ms':float(np.median(times)),'p95_ms':float(np.percentile(times,95)),'max_ms':max(times),'scope':'loaded screened trajectory assessment; excludes profile construction, startup, rendering'},'independent_evaluation':False,'prediction_intervals':False,'formal_training_authorized':False,'production_use_authorized':False,'promotion_authorized':False,'solver_launch':False,'raw_frd_read':False},sort_keys=True,allow_nan=False))
    print('READ ONLY / NO REFIT / NO SOLVER / NO RAW FRD / NO PROMOTION')
if __name__=='__main__':main()
