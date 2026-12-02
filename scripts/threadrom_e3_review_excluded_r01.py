"""Read-only retrospective transfer check on R01, excluded from the frozen E3 fit.
Not a blind or independent test; no refit, promotion, or change of support policy.
"""
import argparse
from dataclasses import replace
from pathlib import Path
import hashlib
import json
import math
import sys

import threadrom_e3_verify_canonical_response as V
import threadrom_e3_screen_responses as S
import threadrom_e3_verify_response_history as R
from threadrom import engineering_response_canonical as C
from threadrom import engineering_response_history as H
from threadrom.case.reference_cases import phase2_certification_case


EXTRA_PINS = {'scripts/threadrom_e3_verify_response_history.py': '3a153f6b559def45b619f2eda9d8061dc16f97e5faca89b5a1c574cfb3fdd713', 'src/threadrom/engineering_response_history.py': 'de4b66a83a5e7f5963f28dd27377aafeae2635328121f9ced97c11f3ebef2892'}

def compare(history, response_keys, endpoint, trajectory):
    V.need(len(response_keys)==192 and {tuple(k) for k in response_keys}=={(k.region,k.quantity,k.statistic,H.UNITS[k.quantity]) for k in history.keys},'Response key scope drift')
    V.need(len(endpoint)==192 and len(trajectory)==20 and all(len(r)==192 for r in trajectory),'Prediction shape drift')
    V.need(trajectory[-1]==endpoint,'Endpoint parity drift')
    V.need(len(history.checkpoints)==20 and all(abs(t[2]-g)<=5e-6 for t,g in zip(history.checkpoints,C.M.T.GRID)),'History grid drift')
    selected=[]
    for i,(region,quantity,stat,unit) in enumerate(response_keys):
        V.need(unit==H.UNITS[quantity],'Response unit drift')
        key=H.ResponseKey(region,quantity,stat)
        truth=history.query(key).values
        prediction=[r[i] for r in trajectory]
        V.need(all(math.isfinite(x) for x in (*truth,*prediction,endpoint[i])),'Nonfinite comparison')
        if stat=='p95' and quantity in ('von_mises_stress_mpa','displacement_magnitude_mm','EZZ_reported_total_strain'):
            selected.append(dict(region=region,quantity=quantity,unit=unit,statistic=stat,fem_final=truth[-1],prediction_final=endpoint[i],absolute_final_error=abs(endpoint[i]-truth[-1]),interior_path_mae=sum(abs(a-b) for a,b in zip(truth[:-1],prediction[:-1]))/19))
    V.need(len(selected)==12,'Missing selected response')
    return selected


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--report-directory',type=Path,required=True)
    ap.add_argument('--r01-report',type=Path,required=True)
    ap.add_argument('--owner-authorizes-retrospective-research-review',action='store_true')
    a=ap.parse_args()
    V.need(a.owner_authorizes_retrospective_research_review,'Explicit research review authorization required')
    root=V.safe(a.root).resolve(strict=True);directory=V.safe(a.report_directory).resolve(strict=True)
    rp=V.safe(a.r01_report).resolve(strict=True)
    V.need(not rp.is_relative_to(root) and directory.is_dir() and not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private report boundary')
    pins=V.pin_sources(root)
    for rel,expected in EXTRA_PINS.items():
        raw=V.safe(root/rel).read_bytes()
        V.need(hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==expected,'R01 review dependency drift: '+rel)
    _,pop,_=S.load(root,directory)
    model=C.M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
    V.need(model.catalog_sha256==V.CATALOG,'Model catalog mismatch')
    b=model._model.endpoint.base
    V.need({r.case_hash:dict(r.inputs) for r in pop.cases}=={r.case_hash:dict(x) for r,x in zip(b.train,b.inputs)},'Model population drift')
    bound,missing=C.bind_anchors(model,C.historical_templates(root,V.DESIGN))
    V.need(len(bound)==20 and not missing,'Historical case binding drift')
    session=C.CanonicalResponseSession(root=root,model=model,bindings=bound,atlas_sha256=V.ATLAS,policy_sha256=V.POLICY,successor_sha256=V.SUCCESSOR,domain_sha256=V.DOMAIN)
    base=phase2_certification_case()
    case=replace(base,loading=replace(base.loading,target_preload_n=18000.0))
    case_hash=C.case_sha256(case)
    V.need(case_hash==R.PIN.case_hash and case_hash not in bound,'R01 identity or E3 membership drift')
    x=C._project(case);group=C.M.L.features(x)[3]
    strict=session.query(case,owner_authorizes_research_query=True)
    exploratory=session.query(case,owner_authorizes_research_query=True,exploratory=True)
    out=dict(status='R01_EXCLUDED_CASE_RETROSPECTIVE_REVIEW_RESEARCH_ONLY',case_hash=case_hash,model_sha256=model.sha256,catalog_sha256=model.catalog_sha256,case_in_e3_fit=False,geometry_group_in_e3_fit=group in pop.groups,matching_geometry_group_cases=sum(r.group==group for r in pop.cases),strict_status=strict['status'],strict_reason=strict['reason'],strict_support=strict['strict_canonical_support'],exploratory_status=exploratory['status'],exploratory_reason=exploratory['reason'],local_support=exploratory['canonical_local_support'],comparison=None,independent_evaluation=False,blind_evaluation=False,formal_training_authorized=False,production_use_authorized=False,promotion_authorized=False,solver_launch=False,raw_artifacts_reverified=False)
    if exploratory['prediction'] is not None:
        trajectory=session.query(case,owner_authorizes_research_query=True,exploratory=True,trajectory=True)
        V.need(trajectory['response_keys']==exploratory['response_keys'],'Trajectory response identity drift')
        if strict['prediction'] is not None: V.need(strict['prediction']==exploratory['prediction'],'Strict/exploratory parity drift')
        # Predictions are evaluated without opening R01 targets first. This is
        # still retrospective because R01 results were already known to us.
        history=H.load_nodal_history(rp,R.PIN)
        out['comparison']=dict(mode='STRICT' if strict['prediction'] is not None else 'EXPLICIT_EXPLORATORY_ONLY',report_sha256=R.PIN.report_sha256,selected_p95=compare(history,exploratory['response_keys'],exploratory['prediction'],trajectory['prediction']))
    else:
        V.need(strict['prediction'] is None,'Inconsistent policy abstention')
        out['comparison_disposition']='ABSTAIN_NO_ERROR_COMPUTED'
    session._check_pins();V.need(V.pin_sources(root)==pins,'Source drift during review')
    print('RECEIPT_JSON: '+json.dumps(out,sort_keys=True,allow_nan=False))
    print('READ ONLY / NO REFIT / NO SOLVER / NO RAW FRD / NO PROMOTION')

if __name__=='__main__':main()
