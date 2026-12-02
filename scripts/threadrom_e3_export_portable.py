"""Export only cleared historical compact reports and solver-independent analytical source."""
import argparse
from dataclasses import asdict,replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import statistics
import os

HEAD='acd41787701295d93dd882f795c9370c78915254'
RUNNER=b'''from pathlib import Path\nimport sys\nroot=Path(__file__).resolve().parent\nsys.path.insert(0,str(root/'src'))\nfrom threadrom.engineering_portable import main\nif __name__=='__main__': main(root)\n'''
# Explicit normalized source pins; no automatic recursive source export.
SOURCE = {'src/threadrom/__init__.py': '0c8bb02d84b8c70e5e4666ee36454472a838a87f0cc50edd646f54d34ea53687', 'src/threadrom/case/__init__.py': '91f28b6ca460395ced8b79c50c14ca08bd1d83a3aab2551be2a0ab6a01dc25ef', 'src/threadrom/case/capabilities.py': 'ecb248d016565393162db2756283e9bf23f28af510167720a4aa7c1f1cc325f3', 'src/threadrom/case/contract.py': '8f795aea2a82837a89ce1b881c77a39dc35635aab472a3e444e13f8e5e60eaff', 'src/threadrom/case/preflight.py': '39b6c41b55aafb0204ae6c338a216b44c0f9297c9a65427e27a66a7aa8971ceb', 'src/threadrom/case/preflight_engine.py': 'e89344c2b51c69104067c3aca70935effe619ff19dac3b3af29e0743235d2ed7', 'src/threadrom/case/preflight_rules.py': '0816e69c565d6695db6694bb2bbd6acc8a0d80ba0e88143b3d855ae9d45b0d7a', 'src/threadrom/case/reference_cases.py': '147725c71c513041ceaba4c7c0ebaf8d9276775facea3eb9907cfaf4cac1c7a1', 'src/threadrom/case/resolution_serialization.py': 'f29727bdc8e35387d0839674d96e7e09be2b954ee8182d94af534644d862f6d4', 'src/threadrom/case/resolved.py': '6a31afa962613f5358f3640c3deb5b5814319356aeba065c49f30ec3ba217b8f', 'src/threadrom/case/resolved_case.py': '143834520422a22088ef6b33a65776c37eb837912a8a8fa11b08954d9ec2da8a', 'src/threadrom/case/resolver.py': '57f24e7d116c7f7ce7d58e8c2862786c38b071808cf36bc8a765e3a092bb6a5e', 'src/threadrom/case/serialization.py': '9ed223ef300f76e404781fc4af305d68406be9b3bb2465f38dd566a969d4becb', 'src/threadrom/case/standard_dimensions.py': 'a99b69ee0741a1de26f44a6fd8b767ea752f5b3ce0ceb4a0ea93d49ad13bd18b', 'src/threadrom/case/standards.py': '9b9966e6ebcfc55ba0d64a85b010f706c9abd662bf2521a3190c7ffec1030f4c', 'src/threadrom/case/variant_capabilities.py': '7e1b3e7b6748721d0a2a504100cc3cdaab9e0d40a95f21b648a4ac875c4a662e', 'src/threadrom/engineering/__init__.py': 'd464cded00b7343fc56efbc91f37b3eef59a78fca785d89e12f6e1338122fc67', 'src/threadrom/engineering/analytical_bolt_mechanics.py': '5cc6e4d02ced8829b12ff177c6395475b0bf36a0e146c8bab3e587f95b4a0438', 'src/threadrom/engineering/analytical_compression_cone.py': '890f636f625b97013eb6fdb955d575e59ab23505e868da0ce2a09abf3b58630a', 'src/threadrom/engineering/analytical_inputs.py': 'c27d8fff1201522e7c89f5cca651c3b7ad2ee6b77010a1fd4d54c3065bd4f0c9', 'src/threadrom/engineering/analytical_joint_behaviour.py': '9ef5ebe3fef1c5ed81280f38a8207c9c71040a496027a07f619a5a9025496782', 'src/threadrom/engineering/analytical_joint_envelope.py': '61053fec384f84f7bc3a8ecf7bf3edaa111919845585dd250f253f2cc8e135f6', 'src/threadrom/engineering/analytical_joint_input.py': 'b999a420d8c89e55242ad0702ad2b8aec4fc85fdeebcec32aa6391f1d0e32ed6', 'src/threadrom/engineering/analytical_joint_result.py': '7a285598cb74844b6f75115bdf4d3bf048c39ab86ba920ec0cc99fa8b3b37362', 'src/threadrom/engineering/analytical_joint_strength.py': 'f6365fae83883d1c719ed4ec00ccdaf9e1ccaed5d4b8f0f9f0d07f71b3a455ef', 'src/threadrom/engineering/analytical_joint_validation.py': '90a1dfa8e6dc3a917535b64d502529b2f39d06a4920b39779e40c0bc3af4ff20', 'src/threadrom/engineering/analytical_member_cone_stack.py': 'e9746d51699457accf3f08b4942167d5dcfcd7d4f77017a8bc91202569374eeb', 'src/threadrom/engineering/analytical_member_mechanics.py': '7dee08dffac51b6a844ed19c70eb3543a898371a332e4bcee4c544825724d61a', 'src/threadrom/engineering/analytical_thread_distribution.py': '3b8a7c64e2b3425df30b8eac57a9a60e30c4e662138c1ef3cd75f39fe8269b9e', 'src/threadrom/engineering/analytical_thread_distribution_validation.py': '22d16d7b310e85ee988f4e8b30742c4953c069125de695ca5e7be04735a99dc6', 'src/threadrom/engineering/analytical_thread_engagement.py': '3f3ab76fe12af9bb61e167e0b4c69193e8abe9e9fd26209c3d979acdc47bb3cf', 'src/threadrom/engineering/analytical_thread_stiffness.py': '90b8b0391e6281a424a288dcfb170488f8cd5d380fe28a53fedb5ac3bf99383f', 'src/threadrom/engineering/metric_thread.py': 'f4f00abbb58dbac1f0922d7d8453a8ef856a7f28a78dbecaee5907c8ac06f7c9', 'src/threadrom/engineering/metric_thread_mechanics.py': 'f9ff45419d2351cb1f0c1f68a33d624469ed14576536bb38a3a87367b1b40c08', 'src/threadrom/engineering_assessment.py': '8aa4803dd8ab31f48446fadb48d0c0d7b2ad25f70c691d93f768780b335f5e5d', 'src/threadrom/engineering_portable.py': '13360ae8ee831c1170dbbc5f5f12f99b805a7bf99f46cf7edc8b01b02cd97a7e', 'src/threadrom/engineering_response_history_v1_1.py': 'cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d', 'src/threadrom/factory/analytical_adapter.py': '83c93c2b5a54de90968008bdc8b7e79b70b2b0fafbf4ee0befd83513563851e3', 'src/threadrom/factory/analytical_profile.py': '7107f471dac95751d780aed68c49f825459c37323d544e63b6f2b8c32e3e8474', 'src/threadrom/materials/__init__.py': '9a13d7cdf7f719ff35024887cbddf3feefde1eac392f14a8bc728a2c637c1f17', 'src/threadrom/materials/baseline_catalog.py': 'c9879a42d36d908d8f32593b8117249954660afdc43dc64071481e15df55d094', 'src/threadrom/materials/catalog.py': 'd45ebcff427267cf1b6ed7bb1b9214f0749bbecae6dd2eb7ddc4f27e15228813', 'src/threadrom/materials/diversified_candidate_catalog.py': '4740358b5ee9dbc6e3a3ec6ec90bfd81f7d1ac56f260d396c2231df2c78ba932', 'src/threadrom/materials/fastener_classes.py': 'b9db06e203d8b1d08463f88ff2b786d1e61f1d684d59803d69a22d075dfc17ea', 'src/threadrom/materials/models.py': 'a6eecc9bfbd13091a6c5d9d8bdfa0cf1c2af4a29bebf591b371c7064d4919023', 'src/threadrom/materials/resolver.py': 'f720f1a383add5578f8df93b64413e164c44e165af1255a35e3a64ed6a41b397'}

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def safe(p):
    p=Path(p).absolute();need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked path rejected');return p

def source_bytes(root):
    out={}
    for rel,h in SOURCE.items():
        raw=safe(root/rel).read_bytes();need(sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel);out[rel]=raw
    return out

def build(root,directory,stage,pop,bindings,authority):
    from threadrom import engineering_portable as P
    from threadrom.case.serialization import canonical_case_payload,case_sha256
    files=source_bytes(root)|{'query.py':RUNNER}
    rows=[]
    need(len(pop.cases)==len(bindings)>0 and set(bindings)=={r.case_hash for r in pop.cases},'Population binding drift')
    for r in sorted(pop.cases,key=lambda r:r.case_hash):
        h=r.case_hash;c=bindings[h];pin=r.history.pin
        need(case_sha256(c)==h==pin.case_hash,'Case/history identity drift')
        original=f'ThreadROM_E3_history_{h}_{pin.report_sha256}.json'
        raw=P.checked(directory,original,pin.report_sha256)
        path=f'histories/{pin.report_sha256}.json';files[path]=raw
        rows.append({'case':canonical_case_payload(c),'history_pin':asdict(pin),'path':path})
    manifest={'schema':P.SCHEMA,'catalog_sha256':pop.catalog_sha256,**authority,'source_checkpoint':HEAD,'cases':rows,'files':{p:sha256(raw).hexdigest() for p,raw in files.items()},'production_use_authorized':False,'formal_numerical_qualification':False,'training_authorized':False}
    m=P.encode(manifest);digest=sha256(m).hexdigest();files['manifest.json']=m
    for rel,raw in files.items():
        p=stage/rel;p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(raw)
    need(source_bytes(root)=={p:files[p] for p in SOURCE},'Source changed during export')
    return digest,len(files),sum(map(len,files.values()))

def isolated(stage,pin,args):
    # No site-packages, inherited PYTHONPATH, repository CWD or external dependencies.
    raw=subprocess.check_output([sys.executable,'-I','-S','-B',str(stage/'query.py'),'--manifest-sha256',pin,*args],cwd=stage)
    return json.loads(raw)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',required=True,type=Path);ap.add_argument('--output-directory',required=True,type=Path);ap.add_argument('--owner-authorizes-private-portable-export',action='store_true');ap.add_argument('--owner-confirms-exclusive-window',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_private_portable_export and a.owner_confirms_exclusive_window,'Explicit owner authorization and exclusive window required')
    root=safe(a.root).resolve(strict=True);directory=safe(a.report_directory).resolve(strict=True);out=safe(a.output_directory)
    need(not out.resolve().is_relative_to(root) and not out.resolve().is_relative_to(directory) and not directory.is_relative_to(out.resolve()),'Private output boundary')
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Unexpected tracked changes')
    source_bytes(root);sys.path[:0]=[str(root/'src'),str(root/'scripts')]
    import threadrom_e3_verify_engineering_assessment as A
    import threadrom_e3_verify_canonical_response as V
    import threadrom_e3_screen_responses as S
    from threadrom import engineering_response_canonical as C
    from threadrom import engineering_portable as P
    from threadrom.case.serialization import canonical_case_payload
    pins=V.pin_sources(root);analytical=A.check(root)
    need(S.HEAD=='eae0471a2a9ad4541c0678d1e963370890b4a878','Historical loader drift');S.HEAD=HEAD
    _,pop,_=S.load(root,directory)
    model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
    bindings,missing=C.bind_anchors(model,C.historical_templates(root,V.DESIGN));need(len(bindings)==20 and not missing and model.catalog_sha256==pop.catalog_sha256,'Binding drift')
    session=C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=V.ATLAS,policy_sha256=V.POLICY,successor_sha256=V.SUCCESSOR,domain_sha256=V.DOMAIN)
    for h,c in sorted(bindings.items()):
        d=C.review_prediction_request(repo_root=root,case=c,expected_atlas_sha256=V.ATLAS,expected_policy_sha256=V.POLICY,material_catalog=C.CATALOG)
        need(d.case_hash==h and d.route==C.EXACT,'Anchor lacks exact live clearance')
    authority={'model_sha256':V.MODEL,'atlas_sha256':V.ATLAS,'policy_sha256':V.POLICY,'successor_sha256':V.SUCCESSOR,'domain_sha256':V.DOMAIN}
    out.mkdir(parents=True,exist_ok=True);stage=Path(tempfile.mkdtemp(prefix='.portable_',dir=out))
    try:
        start=time.perf_counter_ns();digest,count,size=build(root,directory,stage,pop,bindings,authority)
        snap=P.PortableSession(stage,digest);load_ms=(time.perf_counter_ns()-start)/1e6
        for row in pop.cases:
            c=bindings[row.case_hash];r=snap.query(c,trajectory=True,owner_authorizes_exact_evidence=True)
            need(r['case_hash']==row.case_hash and r['exact_fem']['status']=='EXACT_FEM_NODAL_HISTORY_RESEARCH_ONLY','Exact replay drift')
            need(all(v['value']==list(row.history.query(k).values) for k,v in zip(P.KEYS,r['exact_fem']['responses'])),'History parity drift')
        first=sorted(bindings)[0];c=bindings[first];args=['--case-hash',first,'--owner-authorizes-exact-evidence','--trajectory']
        cli=isolated(stage,digest,args);local=snap.query(c,trajectory=True,owner_authorizes_exact_evidence=True)
        need(cli==json.loads(P.encode(local)),'Isolated CLI parity drift')
        need(len(isolated(stage,digest,['--list-cases','--owner-authorizes-exact-evidence'])['cases'])==20,'Isolated listing drift')
        changed=replace(c,loading=replace(c.loading,external_axial_load_n=100.))
        probe=snap.query(changed,owner_authorizes_exact_evidence=True);need(probe['exact_fem']['status']=='NO_EXACT_CLEARED_SNAPSHOT_MATCH' and probe['research_rom']['prediction'] is None,'Novel case incorrectly admitted')
        times=[]
        for _ in range(30):
            start=time.perf_counter_ns();r=snap.query(c,trajectory=True,owner_authorizes_exact_evidence=True);times.append((time.perf_counter_ns()-start)/1e6);need(r==local,'Query drift')
        need(V.pin_sources(root)==pins and A.check(root)==analytical,'Authority source drift');session._check_pins()
        dest=out/f'E3_{digest}'
        if dest.exists():
            need(not dest.is_symlink() and set(str(p.relative_to(dest)).replace('\\','/') for p in dest.rglob('*') if p.is_file())==set(str(p.relative_to(stage)).replace('\\','/') for p in stage.rglob('*') if p.is_file()),'Existing snapshot conflict')
            for p in stage.rglob('*'):
                if p.is_file():need(safe(dest/p.relative_to(stage)).read_bytes()==p.read_bytes(),'Existing snapshot differs')
            replay=True
        else:
            stage.rename(dest);replay=False
        print('RECEIPT_JSON: '+json.dumps({'status':'PRIVATE_PORTABLE_ANALYTICAL_EXACT_EVIDENCE_VERIFIED','manifest_sha256':digest,'directory':str(dest),'files':count,'bytes':size,'anchors':len(bindings),'history_values':len(bindings)*3840,'isolated_python_no_site_packages':True,'exact_history_parity':True,'novel_rom_requires_connected_gateway':True,'private_snapshot_only':True,'export_and_load_ms':load_ms,'warm_trajectory_assessment_median_ms':statistics.median(times),'replay':replay,'production_use_authorized':False,'formal_numerical_qualification':False,'solver_launch':False,'raw_frd_read':False,'promotion':False},sort_keys=True))
    finally:
        if stage.exists():shutil.rmtree(stage)

if __name__=='__main__':main()
