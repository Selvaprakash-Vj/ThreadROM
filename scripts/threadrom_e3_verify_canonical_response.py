"""Read-only full-case binding and query audit of the already frozen candidate."""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time

HEAD='eae0471a2a9ad4541c0678d1e963370890b4a878'
MODEL='76c885414386652d88f89342e17c0c5fd09011497ca2023d6a7b89ac83df237c'
CATALOG='9e1e71834847f9a6b7434b8a0c57bf0f2c53ad6de20f57f5e8a00ab5d1873189'
ATLAS='2f491e19c248c13986c195a0161d00ab69c787f34998cb57c2e1b2d172d19515'
POLICY='43032557cb2abead0118362bcfc6a9b2e5246a7d363ca83eef5fcf35054befc1'
SUCCESSOR='f488ffc9fe1d1b4a178a68d8aee78c0a85e2af82081b5d4e18df34bf79ab422b'
DOMAIN='8e299508ddff12f92fce4fcae59a2bf034eb91dbffcf0b46db3646a6e0ccfbd6'
DESIGN='6d0e45c109b1ba0a279ec0f06467ea91392760171b9a91bf0467d763896108d9'
PINS={
 'src/threadrom/factory/rom_dataset_holdout_protection.py':'7bf599c5e248a9ec722b29c027bf61afdfd304c36a86c4929fb8a382776ce7c2',
 'src/threadrom/case/preflight_rules.py':'0816e69c565d6695db6694bb2bbd6acc8a0d80ba0e88143b3d855ae9d45b0d7a',
 'src/threadrom/case/preflight_engine.py':'e89344c2b51c69104067c3aca70935effe619ff19dac3b3af29e0743235d2ed7',
 'scripts/threadrom_e3_screen_responses.py':'3a2f882408f9a4a0a3b6c7da590fde2ae3ac2cc198a6075c78bfc5c5862dbfe1',
 'src/threadrom/engineering_response_canonical.py':'c5deba53d16761fb7728aac5ed768bb6552893773a188fc791678a696ebd3257',
 'src/threadrom/engineering_request.py':'51bcfafcb79ec4ea269906a7fa6e1e46dd99df62aa473e1d4a345183fc8e4177',
 'src/threadrom/engineering_response_model.py':'9c806f166601b40569aa5be42f42cf161a1eb5fafd991b8ae28d8ca36184cdfc',
 'src/threadrom/engineering_response_selection.py':'a34c9aa4e05e45f21c133371446f7113e1d7fb4c0922771cbdaae12d4bb026d8',
 'src/threadrom/engineering_response_screening.py':'60d04eb47b8fbd9f35cb53afc0c85569694bebc7cdde053d1dd93811f82d2ba5',
 'src/threadrom/engineering_response_trajectory.py':'6287354321978347fd59134de8413b9e173bea731ec89f99d7118a2876d4efa3',
 'src/threadrom/engineering_learning.py':'9fb506056c76639673df23b75f83be9a42dc60ee8a3ac0aa0cb729e0c5289f97',
 'src/threadrom/engineering_gateway.py':'b31b186812858b6d1b19e4af0e903cfd446274250c35cb56318e184cc0c7684f',
 'src/threadrom/engineering_atlas_versions.py':'2cd87f5817123bdd6f286316260cffcc9c615e7915607c50f7612046f39a9b07',
 'src/threadrom/factory/rom_dataset_input_resolution.py':'988b076f408800336c43bb3009b40db8bd4a76709c84d299da401fc3c0597284',
 'src/threadrom/factory/rom_dataset_applicability.py':'1310f10ba06e2c505d9b74c5b418c5ccbd0d918882afedf8116350ac4758f827',
 'src/threadrom/case/reference_cases.py':'147725c71c513041ceaba4c7c0ebaf8d9276775facea3eb9907cfaf4cac1c7a1',
}

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def safe(p):
    p=p.absolute()
    need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)), 'Linked path rejected: '+str(p))
    return p

def pin_sources(root):
    actual={}
    for rel,h in PINS.items():
        raw=safe(root/rel).read_bytes();digest=sha256(raw).hexdigest()
        need(len(h)==64 and (digest==h or sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h),'Source pin drift: '+rel)
        actual[rel]=digest
    return actual

def timing(session,case,trajectory,count):
    import numpy as np
    values=[];first=None
    for _ in range(count):
        t=time.perf_counter_ns();r=session.query(case,owner_authorizes_research_query=True,trajectory=trajectory);values.append((time.perf_counter_ns()-t)/1e6)
        need(r['status']=='CANONICAL_SUPPORT_RESEARCH_PREDICTION_NOT_QUALIFIED','Benchmark support drift')
        if first is None:first=r
        else:need(r==first,'Benchmark replay drift')
    return {'queries':count,'median_ms':float(np.median(values)),'p95_ms':float(np.percentile(values,95)),'max_ms':max(values)}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',required=True,type=Path);ap.add_argument('--owner-authorizes-cleared-historical-review',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_cleared_historical_review,'Explicit read-only research authorization required')
    root=safe(a.root).resolve(strict=True);directory=safe(a.report_directory).resolve(strict=True)
    need(directory.is_dir() and not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private directory boundary')
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    pins=pin_sources(root)
    sys.path.insert(0,str(root/'src'))
    from threadrom import engineering_response_canonical as C
    from threadrom.case.preflight_engine import preflight_case
    from threadrom.case.preflight import PreflightTarget
    need(Path(C.__file__).resolve()==(root/'src/threadrom/engineering_response_canonical.py').resolve(),'Adapter origin drift')
    # Renew the exact historical research clearances using the verified loader.
    p=root/'scripts/threadrom_e3_screen_responses.py';spec=importlib.util.spec_from_file_location('e3_canonical_screen_loader',p);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    _,pop,_=m.load(root,directory)
    start=time.perf_counter_ns()
    model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{MODEL}.json',MODEL)
    load_ms=(time.perf_counter_ns()-start)/1e6
    b=model._model.endpoint.base
    need(model.catalog_sha256==CATALOG and len(b.train)==len(pop.cases)==20 and len(pop.groups)==16,'Model population drift')
    need({r.case_hash:dict(r.inputs) for r in pop.cases}=={r.case_hash:dict(x) for r,x in zip(b.train,b.inputs)},'Model input population drift')
    start=time.perf_counter_ns()
    bindings,missing=C.bind_anchors(model,C.historical_templates(root,DESIGN))
    session=C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=ATLAS,policy_sha256=POLICY,successor_sha256=SUCCESSOR,domain_sha256=DOMAIN)
    bind_ms=(time.perf_counter_ns()-start)/1e6
    print('BOUND_CANONICAL_ANCHORS:',len(bindings),'UNBOUND:',len(missing),flush=True)
    supported=[];blocked=Counter();lengths={};backend=Counter();prediction_materials=Counter()
    for h,c in sorted(bindings.items()):
        lengths.setdefault(c.fastener.thread_designation,set()).add(c.fastener.bolt_length_mm)
        fem=preflight_case(c,PreflightTarget.FEM,material_catalog=C.CATALOG)
        material=c.members.layers[0].material_id
        backend['PASS' if fem.can_proceed else 'BLOCKED']+=1
        if not fem.can_proceed:
            need(tuple(f.code.value for f in fem.blocking_findings)==('fem_elastic_model_supported',),'Unexpected legacy FEM blocker')
        r=session.query(c,owner_authorizes_research_query=True)
        if r['prediction'] is None:blocked[r['reason']]+=1;continue
        need(r['strict_canonical_support']=='OBSERVED_INPUT' and r['prediction']==model.query(C._project(c))['prediction'],'Anchor query parity drift')
        supported.append(c);prediction_materials[material]+=1
    probes={'unsupported_changed_length':None,'local_only':None,'external_load':'NOT_TESTED','trajectory_endpoint_parity':None}
    endpoint_timing=trajectory_timing=None
    if supported:
        example=supported[0]
        e=session.query(example,owner_authorizes_research_query=True);h=session.query(example,owner_authorizes_research_query=True,trajectory=True)
        need(len(e['prediction'])==192 and len(h['prediction'])==20 and all(len(row)==192 for row in h['prediction']) and e['prediction']==h['prediction'][-1],'Endpoint parity drift')
        probes['trajectory_endpoint_parity']=True
        # An alternative length with identical compact input must never pass the
        # canonical support guard. Only test feasible, different omitted fields.
        for c in supported:
            for delta in (5.,10.):
                alt=replace(c,fastener=replace(c.fastener,bolt_length_mm=c.fastener.bolt_length_mm+delta))
                if not preflight_case(alt,PreflightTarget.FEM,material_catalog=C.CATALOG).can_proceed:continue
                need(C._project(alt)==C._project(c),'Changed length altered compact input')
                r=session.query(alt,owner_authorizes_research_query=True,exploratory=True)
                need(r['prediction'] is None,'Unsupported bolt length accepted')
                probes['unsupported_changed_length']={'result':'ABSTAIN','reason':r['reason'],'compact_input_unchanged':True};break
            if probes['unsupported_changed_length'] is not None:break
        for c in supported:
            for factor in (.99,1.01,.97,1.03):
                v=replace(c,loading=replace(c.loading,target_preload_n=c.loading.target_preload_n*factor))
                x=C._project(v)
                if model.query(x)['status']!='ABSTAIN' or model.query(x,exploratory=True)['status']!='RESEARCH_PREDICTION':continue
                strict=session.query(v,owner_authorizes_research_query=True)
                local=session.query(v,owner_authorizes_research_query=True,exploratory=True)
                need(strict['prediction'] is None,'Strict local-only probe did not abstain')
                if local['prediction'] is not None:
                    probes['local_only']={'default':'ABSTAIN','opt_in':local['status'],'canonical_support':local['canonical_local_support']['support']};break
            if probes['local_only'] is not None:break
        external=replace(example,loading=replace(example.loading,external_axial_load_n=100.))
        need(session.query(external,owner_authorizes_research_query=True,exploratory=True)['prediction'] is None,'External load not blocked');probes['external_load']='ABSTAIN'
        endpoint_timing=timing(session,example,False,30);trajectory_timing=timing(session,example,True,20)
    need(all(probes[k] is not None for k in ('unsupported_changed_length','local_only','trajectory_endpoint_parity')) and probes['external_load']=='ABSTAIN','Required support probes incomplete')
    need(len(bindings)==20 and not missing and len(supported)==20 and not blocked,'Historical prediction accessibility incomplete')
    need(backend=={'PASS':9,'BLOCKED':11},'Legacy FEM preflight behavior drift')
    need(prediction_materials=={'steel_member':9,'member_aluminium_en_aw_6082_t6':11},'Material coverage drift')
    need(pin_sources(root)==pins,'Source changed during audit')
    session._check_pins()
    receipt={'status':'PREDICTION_AND_FEM_BOUNDARIES_SEPARATED_RESEARCH_ONLY','legacy_fem_preflight':dict(backend),'prediction_supported_by_member_material':dict(prediction_materials),'model_sha256':MODEL,'catalog_sha256':CATALOG,'model_anchor_count':20,'full_case_bindings':len(bindings),'unbound_count':len(missing),'supported_observed_cases':len(supported),'bound_but_blocked':dict(blocked),'bound_bolt_lengths_mm':{k:sorted(v) for k,v in sorted(lengths.items())},'model_load_ms':load_ms,'binding_session_ms':bind_ms,'probes':probes,'endpoint_timing':endpoint_timing,'trajectory_timing':trajectory_timing,'timing_scope':'loaded canonical research adapter; includes dedicated resolution/evidence gateway, metadata fingerprint checks, full-case compatibility, original DA10, compact model and result keys; excludes startup, session construction and rendering','full_input_model_fit':False,'strict_geometry_heldout_coverage_preexisting':0,'raw_frd_read':False,'formal_training_authorized':False,'formal_numerical_qualification':False,'production_use_authorized':False,'promotion_authorized':False,'solver_launch':False}
    print('RECEIPT_JSON: '+json.dumps(receipt,sort_keys=True,allow_nan=False));print('READ ONLY / NO REFIT / NO SOLVER / NO RAW FRD / NO PROMOTION')
if __name__=='__main__':main()
