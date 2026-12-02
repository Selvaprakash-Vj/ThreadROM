"""One R01 trial of the reusable accepted-history growth API. No raw FEM replay."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HEAD='acd41787701295d93dd882f795c9370c78915254'
OWNER_CATALOG='8e773517c2ce0bf0f13e2872d1160f894f82afceb65bc6f6ceeab2b25e09de56'
OWNER_EVIDENCE='f3bb542d439833738c9e7f79f461c64a54a57e270d2b00c5d6512030e1391e24'
PINS={'src/threadrom/engineering_owner_handoff.py': '9352513730f9ad3da8a8b58d55edc6f4b7bb7c32d3e3cae6251dabb29cc583c5', 'src/threadrom/engineering_owner_evidence.py': '0210d0e0ea4dc2808c3f341c9e9f88c3bd689df36b4224ac04f834fb2d3c4e6f', 'src/threadrom/engineering_owner_registration.py': '579eeb219832edc4ed0286957fbdacd3b53a19104b15e02df0f75a7ef391b8b0', 'src/threadrom/engineering_observation_registry.py': 'c9bca94c5e9bfd81920f6f032b9f80807e6ec47b414c7be8faf4aa3c7db3e146', 'src/threadrom/engineering_observations.py': '14099bc59f753d66b3b8700494e8d9fbacd3c9f81a2c689215cbddb99c226928', 'src/threadrom/engineering_response_growth.py': '9b111386eb49223629605c179f1c0fa84ff42d142638b1db20ccb98e8313aa85', 'scripts/threadrom_e3_verify_canonical_response.py': '082353e8cfaa6ba48ff44fa216e440b351817722eea7238753e899197432ed41', 'scripts/threadrom_e3_verify_response_history.py': '3a153f6b559def45b619f2eda9d8061dc16f97e5faca89b5a1c574cfb3fdd713', 'scripts/threadrom_e3_freeze_response_model.py': 'ce82ab23d596bc8c70a01bb48a0738d14906c822e440c902421cf299b50fb1d6'}

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def check(root):
    pins={}
    for rel,h in PINS.items():
        p=root/rel;raw=p.read_bytes();need(sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel);pins[rel]=sha256(raw).hexdigest()
    return pins

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('root','report-directory','registry-directory','r01-report'):ap.add_argument('--'+n,type=Path,required=True)
    for n in ('owner-authorizes-physics-only-exploratory-fit','owner-accepts-unqualified-numerics-and-incomplete-equivalence','owner-authorizes-private-report','owner-confirms-exclusive-window'):ap.add_argument('--'+n,action='store_true')
    a=ap.parse_args();need(all((a.owner_authorizes_physics_only_exploratory_fit,a.owner_accepts_unqualified_numerics_and_incomplete_equivalence,a.owner_authorizes_private_report,a.owner_confirms_exclusive_window)),'Explicit separate research consent required')
    root=a.root.resolve(strict=True);directory=a.report_directory.absolute();registry=a.registry_directory.absolute();rp=a.r01_report.absolute()
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Tracked source changes')
    pins=check(root);sys.path[:0]=[str(root/'src'),str(root/'scripts')]
    import threadrom_e3_verify_canonical_response as V
    import threadrom_e3_screen_responses as S
    import threadrom_e3_verify_response_history as R
    import threadrom_e3_freeze_response_model as F
    from threadrom import engineering_response_growth as G
    from threadrom.case.reference_cases import phase2_certification_case
    from threadrom.engineering_observation_registry import _database_path,_check_path
    from threadrom.engineering_owner_registration import publish_exact
    from threadrom.engineering_gateway import _sha
    import numpy as np
    _check_path(directory,directory=True);_check_path(rp,directory=False)
    need(not directory.resolve().is_relative_to(root) and not root.is_relative_to(directory.resolve()) and not rp.resolve().is_relative_to(root),'Private directory boundary')
    db=_database_path(root,registry);life=root/'docs/phase4/M7_RESEARCH_MODEL_LIFECYCLE_v1.json';_check_path(life,directory=False,missing_leaf=True)
    protected={p:_sha(p) if p.exists() else None for p in (db,life,directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',directory/f'ThreadROM_E3_nested_selection_{F.NESTED}.json',directory/f'ThreadROM_E3_trajectory_review_{F.TRAJECTORY}.json',directory/f'ThreadROM_E3_historical_response_catalog_{V.CATALOG}.json',rp)}
    authority=V.pin_sources(root);need(S.HEAD=='eae0471a2a9ad4541c0678d1e963370890b4a878','Historical loader contract drift');S.HEAD=HEAD
    _,pop,historical_pins=S.load(root,directory)
    C=G.C;model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
    need(model.catalog_sha256==V.CATALOG,'Model population drift')
    b=model._model.endpoint.base;need({r.case_hash:dict(r.inputs) for r in pop.cases}=={r.case_hash:dict(x) for r,x in zip(b.train,b.inputs)},'Anchor population drift')
    bindings,missing=C.bind_anchors(model,C.historical_templates(root,V.DESIGN));need(len(bindings)==20 and not missing,'Historical binding drift')
    session=C.CanonicalResponseSession(root=root,model=model,bindings=bindings,atlas_sha256=V.ATLAS,policy_sha256=V.POLICY,successor_sha256=V.SUCCESSOR,domain_sha256=V.DOMAIN)
    base=phase2_certification_case();case=replace(base,loading=replace(base.loading,target_preload_n=18000.))
    row,ref=G.intake(session,case,registry_directory=registry,catalog_sha256=OWNER_CATALOG,history_path=rp,history_pin=G.H.HistoryPin(**vars(R.PIN)),owner_authorizes_exploratory_fit=True,owner_accepts_unqualified_numerics_and_incomplete_equivalence=True)
    need(ref['owner_evidence_sha256']==OWNER_EVIDENCE and row.case_hash not in bindings,'R01 pin or cohort drift')
    print('PASS: Exact owner evidence, accepted run, certificate, compact response history and physical identity joined.',flush=True)
    print('=== PAIRED GROUP-HELD-OUT MULTI-RESPONSE COMPARISON ===',flush=True)
    report=G.compare(pop,(row,))
    prior=F.read_review(directory,'ThreadROM_E3_trajectory_review',F.TRAJECTORY,'threadrom.e3.response_trajectory_review.v1',G.H)
    old=report['baseline_review'];need(old['support_rows']==prior['support_rows'],'Baseline support replay drift')
    for m in G.T.METHODS:
        v=old['method_summary'][m];p=prior['method_summary'][m];need(v['defined_response_metrics']==p['defined_response_metrics'] and v['zero_scale_nonzero_error_count']==p['zero_scale_nonzero_error_count'] and np.isclose(v['median_group_balanced_path_nmae_percent'],p['median_group_balanced_path_nmae_percent'],rtol=1e-8,atol=1e-10),'Baseline numerical replay drift')
    report.update(owner_scope={'physics_only_exploratory_fit':True,'unqualified_numerics_and_incomplete_equivalence_accepted':True,'private_report_authorized':True,'holdout_access_authorized':False},owner_reference=ref,baseline_model_sha256=V.MODEL,prior_trajectory_sha256=F.TRAJECTORY,source_pins={**pins,**authority},historical_source_pins=historical_pins,numpy_version=np.__version__,baseline_replay_verified=True)
    def intact():
        need(check(root)==pins and V.pin_sources(root)==authority,'Source drift during comparison');session._check_pins()
        need(all((_sha(p) if p.exists() else None)==h for p,h in protected.items()),'Protected snapshot drift')
    intact();raw=G.C.M.encode(report);h=sha256(raw).hexdigest();path=directory/f'ThreadROM_E3_response_growth_{h}.json';replay=publish_exact(path,raw);intact()
    keys=('baseline_rows','challenger_rows','baseline_groups','challenger_groups','baseline_local_covered','challenger_local_covered','baseline_strict_covered','challenger_strict_covered','matched_summary','matched_groups','lost_cases','gained_cases','formal_training_authorized','dataset_admission_authorized','promotion_authorized','production_use_authorized','independent_evaluation','active_pointer_changed','solver_launch')
    receipt={k:report[k] for k in keys};receipt.update(status='PRIVATE_MULTI_RESPONSE_GROWTH_REVIEW_NOT_PROMOTED',report_sha256=h,report_filename=path.name,replay=replay,matched_case_count=len(report['matched_cases']),baseline_replay_verified=True,added_case_in_evaluation=False,raw_artifacts_reverified=False,frozen_candidate_written=False)
    print('RECEIPT_JSON: '+json.dumps(receipt,sort_keys=True,allow_nan=False));print('PRIVATE EXPLORATORY FIT / NO FORMAL ADMISSION / NO SOLVER / NO PROMOTION')

if __name__=='__main__':main()
