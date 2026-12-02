"""Verify separate analytical and ROM results using existing cleared research cases."""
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

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

# Filled with reviewed exact normalized source identities during packaging.
PINS = {'scripts/threadrom_e3_screen_responses.py': '3a2f882408f9a4a0a3b6c7da590fde2ae3ac2cc198a6075c78bfc5c5862dbfe1',
 'scripts/threadrom_e3_verify_canonical_response.py': '082353e8cfaa6ba48ff44fa216e440b351817722eea7238753e899197432ed41',
 'src/threadrom/case/resolver.py': '57f24e7d116c7f7ce7d58e8c2862786c38b071808cf36bc8a765e3a092bb6a5e',
 'src/threadrom/engineering/analytical_bolt_mechanics.py': '5cc6e4d02ced8829b12ff177c6395475b0bf36a0e146c8bab3e587f95b4a0438',
 'src/threadrom/engineering/analytical_bolt_result.py': '2e2241e66e10ad227471ab115c7d045f12ee602e3a1a8a12947ccd41ca81b54d',
 'src/threadrom/engineering/analytical_bolt_validation.py': 'fe944839ac42bc7f88a70f7b27af9fdef6cd49efa6ed31272779422eea661181',
 'src/threadrom/engineering/analytical_compression_cone.py': '890f636f625b97013eb6fdb955d575e59ab23505e868da0ce2a09abf3b58630a',
 'src/threadrom/engineering/analytical_input_summary.py': '7418ac7f010dbcf66db757c2e0a41f2bec38aa0f7e7e38e716825b7329a20163',
 'src/threadrom/engineering/analytical_inputs.py': 'c27d8fff1201522e7c89f5cca651c3b7ad2ee6b77010a1fd4d54c3065bd4f0c9',
 'src/threadrom/engineering/analytical_joint_behaviour.py': '9ef5ebe3fef1c5ed81280f38a8207c9c71040a496027a07f619a5a9025496782',
 'src/threadrom/engineering/analytical_joint_envelope.py': '61053fec384f84f7bc3a8ecf7bf3edaa111919845585dd250f253f2cc8e135f6',
 'src/threadrom/engineering/analytical_joint_input.py': 'b999a420d8c89e55242ad0702ad2b8aec4fc85fdeebcec32aa6391f1d0e32ed6',
 'src/threadrom/engineering/analytical_joint_loader.py': '9a3798e0cdf4a064a45fdb865a6b550889a04119017cf4d7a957a1739fa0adde',
 'src/threadrom/engineering/analytical_joint_result.py': '7a285598cb74844b6f75115bdf4d3bf048c39ab86ba920ec0cc99fa8b3b37362',
 'src/threadrom/engineering/analytical_joint_strength.py': 'f6365fae83883d1c719ed4ec00ccdaf9e1ccaed5d4b8f0f9f0d07f71b3a455ef',
 'src/threadrom/engineering/analytical_joint_validation.py': '90a1dfa8e6dc3a917535b64d502529b2f39d06a4920b39779e40c0bc3af4ff20',
 'src/threadrom/engineering/analytical_member_cone_stack.py': 'e9746d51699457accf3f08b4942167d5dcfcd7d4f77017a8bc91202569374eeb',
 'src/threadrom/engineering/analytical_member_mechanics.py': '7dee08dffac51b6a844ed19c70eb3543a898371a332e4bcee4c544825724d61a',
 'src/threadrom/engineering/analytical_member_result.py': '427fe1141e8eeee7e7763064675daafc1d861f3168f78821844dff008078e89f',
 'src/threadrom/engineering/analytical_member_validation.py': '46f0485e52143e529a5adf9ce12d2f9bf349a1573a88c67a5d2a700faec9d75e',
 'src/threadrom/engineering/analytical_thread_distribution.py': '3b8a7c64e2b3425df30b8eac57a9a60e30c4e662138c1ef3cd75f39fe8269b9e',
 'src/threadrom/engineering/analytical_thread_distribution_result.py': 'ac08822af7724d03afc7affaecfe5e29d9b233c72de515e677efe135f95a84e8',
 'src/threadrom/engineering/analytical_thread_distribution_validation.py': '22d16d7b310e85ee988f4e8b30742c4953c069125de695ca5e7be04735a99dc6',
 'src/threadrom/engineering/analytical_thread_engagement.py': '3f3ab76fe12af9bb61e167e0b4c69193e8abe9e9fd26209c3d979acdc47bb3cf',
 'src/threadrom/engineering/analytical_thread_result.py': '1e1c92a993ba5fae8c3c3f399bffca69c6733373edbc6f9e71d79a8e4a8097fe',
 'src/threadrom/engineering/analytical_thread_stiffness.py': '90b8b0391e6281a424a288dcfb170488f8cd5d380fe28a53fedb5ac3bf99383f',
 'src/threadrom/engineering_assessment.py': '8aa4803dd8ab31f48446fadb48d0c0d7b2ad25f70c691d93f768780b335f5e5d',
 'src/threadrom/factory/analytical_adapter.py': '83c93c2b5a54de90968008bdc8b7e79b70b2b0fafbf4ee0befd83513563851e3',
 'src/threadrom/factory/analytical_profile.py': '7107f471dac95751d780aed68c49f825459c37323d544e63b6f2b8c32e3e8474',
 'src/threadrom/materials/baseline_catalog.py': 'c9879a42d36d908d8f32593b8117249954660afdc43dc64071481e15df55d094',
 'src/threadrom/materials/diversified_candidate_catalog.py': '4740358b5ee9dbc6e3a3ec6ec90bfd81f7d1ac56f260d396c2231df2c78ba932',
 'src/threadrom/materials/resolver.py': 'f720f1a383add5578f8df93b64413e164c44e165af1255a35e3a64ed6a41b397'}

def check(root):
    result={}
    for rel,h in PINS.items():
        p=root/rel
        need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked source path')
        raw=p.read_bytes();actual=sha256(raw).hexdigest()
        need(len(h)==64 and sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel)
        result[rel]=actual
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',required=True,type=Path);ap.add_argument('--owner-authorizes-cleared-historical-review',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_cleared_historical_review,'Explicit historical research review required')
    root=a.root.resolve(strict=True);directory=a.report_directory.absolute()
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Unexpected tracked source changes')
    pins=check(root)
    sys.path[:0]=[str(root/'src'),str(root/'scripts')]
    import threadrom_e3_verify_canonical_response as V
    import threadrom_e3_screen_responses as S
    from threadrom import engineering_response_canonical as C
    from threadrom import engineering_assessment as E
    from threadrom.case.reference_cases import phase2_certification_case
    import numpy as np
    authority=V.pin_sources(root)
    need(S.HEAD=='eae0471a2a9ad4541c0678d1e963370890b4a878','Historical loader contract drift')
    # Advance only the in-process expected HEAD of the pinned historical loader.
    S.HEAD=HEAD
    _,pop,_=S.load(root,directory)
    model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
    b=model._model.endpoint.base
    need(model.catalog_sha256==pop.catalog_sha256==V.CATALOG and {r.case_hash:dict(r.inputs) for r in pop.cases}=={r.case_hash:dict(x) for r,x in zip(b.train,b.inputs)},'Model population drift')
    bindings,missing=C.bind_anchors(model,C.historical_templates(root,V.DESIGN))
    need(len(bindings)==20 and not missing,'Canonical anchor binding drift')
    session=C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=V.ATLAS,policy_sha256=V.POLICY,successor_sha256=V.SUCCESSOR,domain_sha256=V.DOMAIN)
    counts=Counter();examples={};blocked=[]
    for h,c in sorted(bindings.items()):
        r=E.engineering_assessment(c,response_session=session,owner_authorizes_research_query=True)
        need(r['case_hash']==h and not r['production_use_authorized'] and not r['solver_launch_authorized'],'Assessment authority drift')
        need(r['research_rom']==session.query(c,owner_authorizes_research_query=True),'ROM parity drift')
        need(r['research_rom']['prediction'] is not None,'Observed ROM anchor blocked')
        material=c.members.layers[0].material_id
        if r['analytical']['assessment'] is None:
            blocked.append({'case_hash':h,'reason':r['analytical']['reason']});continue
        counts[material]+=1
        examples.setdefault(material,c)
    need(set(examples)=={'steel_member','member_aluminium_en_aw_6082_t6'},'Missing material screening examples')
    def bench(c,trajectory,n):
        times=[];first=None
        for _ in range(n):
            start=time.perf_counter_ns();r=E.engineering_assessment(c,response_session=session,owner_authorizes_research_query=True,trajectory=trajectory);times.append((time.perf_counter_ns()-start)/1e6)
            if first is None:first=r
            else:need(r==first,'Assessment replay drift')
        need(first['analytical']['assessment'] is not None and first['research_rom']['prediction'] is not None,'Benchmark disposition drift')
        return {'queries':n,'median_ms':float(np.median(times)),'p95_ms':float(np.percentile(times,95)),'max_ms':max(times)}
    reference=phase2_certification_case();service=[]
    for f in (0.,10000.,100000.):
        c=replace(reference,loading=replace(reference.loading,external_axial_load_n=f));r=E.engineering_assessment(c,response_session=session,owner_authorizes_research_query=True);aa=r['analytical']['assessment'];need(aa is not None,'Reference analytical screening failed')
        state=aa['axial_state'];strength=aa['bolt_nominal_strength_reference'];member=aa['bulk_member_compression_reference'];thread=aa['elastic_thread_load_reference']
        if f>0:need(r['research_rom']['prediction'] is None,'Service-load ROM scope violated')
        need(abs(state['bolt_force_n']-state['member_compression_force_n']-f)<1e-8,'Force equilibrium drift')
        service.append({'external_axial_load_n':f,'regime':state['regime'],'bolt_force_n':state['bolt_force_n'],'remaining_clamp_n':state['member_compression_force_n'],'separation_load_n':state['separation_load_n'],'joint_opening_mm':state['joint_opening_mm'],'bolt_stiffness_n_per_mm':state['bolt_stiffness_n_per_mm'],'member_stiffness_n_per_mm':state['member_stiffness_n_per_mm'],'nominal_bolt_stress_mpa':strength['highest_nominal_tensile_stress_mpa'],'proof_utilisation':strength['proof_utilisation'],'head_mean_bearing_pressure_mpa':member['head_mean_bearing_pressure_mpa'],'first_turn_load_share':thread['first_turn_load_share'],'rom_status':r['research_rom']['status']})
    timings={m:{'endpoint':bench(c,False,30),'trajectory':bench(c,True,20)} for m,c in examples.items()}
    need(check(root)==pins and V.pin_sources(root)==authority,'Source drift during audit');session._check_pins()
    print('RECEIPT_JSON: '+json.dumps({'status':'COMBINED_ANALYTICAL_AND_ROM_SCREENING_VERIFIED_RESEARCH_ONLY','model_sha256':model.sha256,'canonical_anchors':len(bindings),'analytical_supported_by_material':dict(counts),'analytical_blocked':blocked,'reference_service_probes':service,'timings':timings,'timing_scope':'loaded canonical session plus analytical result construction and separate ROM bundle; no startup, rendering or quality screen','formal_training_authorized':False,'production_use_authorized':False,'design_adequacy_established':False,'solver_launch':False,'raw_frd_read':False},sort_keys=True,allow_nan=False))
    print('READ ONLY / NO REFIT / NO SOLVER / NO RAW FRD / NO PROMOTION')
if __name__=='__main__':main()
