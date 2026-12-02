"""Read-only response-specific quality evidence audit at the reviewed E3 checkpoint."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HEAD='acd41787701295d93dd882f795c9370c78915254'
PINS={
 'scripts/threadrom_e3_verify_canonical_response.py':'082353e8cfaa6ba48ff44fa216e440b351817722eea7238753e899197432ed41',
 'scripts/threadrom_e3_screen_responses.py':'3a2f882408f9a4a0a3b6c7da590fde2ae3ac2cc198a6075c78bfc5c5862dbfe1',
 'scripts/threadrom_e3_freeze_response_model.py':'ce82ab23d596bc8c70a01bb48a0738d14906c822e440c902421cf299b50fb1d6',
}

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True,type=Path);ap.add_argument('--report-directory',required=True,type=Path);ap.add_argument('--owner-authorizes-cleared-historical-review',action='store_true');a=ap.parse_args()
    need(a.owner_authorizes_cleared_historical_review,'Explicit cleared research review required')
    root=a.root.resolve(strict=True);directory=a.report_directory.absolute()
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==HEAD,'Unexpected checkpoint')
    need(not subprocess.check_output(['git','-C',str(root),'diff','HEAD','--name-only','-z']),'Unexpected tracked source changes')
    for rel,h in PINS.items():
        p=root/rel;need(all(not q.is_symlink() and not getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents)),'Linked source path')
        need(hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h,'Source drift: '+rel)
    sys.path.insert(0,str(root/'src'));sys.path.insert(0,str(root/'scripts'))
    import threadrom_e3_verify_canonical_response as V
    import threadrom_e3_screen_responses as S
    import threadrom_e3_freeze_response_model as F
    from threadrom import engineering_response_quality as Q
    from threadrom import engineering_response_model as M
    pins=V.pin_sources(root)
    need(S.HEAD=='eae0471a2a9ad4541c0678d1e963370890b4a878','Historical loader contract drift')
    # The historical loader's HEAD check is bound to the previously reviewed
    # checkpoint. This wrapper pins its reviewed successor and all old source
    # digests explicitly; only the in-process expected HEAD is advanced.
    # No historical source, reports, catalog or authority rules are changed.
    S.HEAD=HEAD
    _,pop,_=S.load(root,directory)
    model=M.load(directory/f'ThreadROM_E3_frozen_response_candidate_{V.MODEL}.json',V.MODEL)
    need(model.catalog_sha256==pop.catalog_sha256==F.CATALOG and model.evaluation_pins=={'nested':F.NESTED,'trajectory':F.TRAJECTORY},'Frozen model/evaluation binding drift')
    b=model._model.endpoint.base
    need({r.case_hash:(dict(r.inputs),r.group) for r in pop.cases}=={r.case_hash:(x,g) for r,x,g in zip(b.train,b.inputs,b.groups)},'Model population drift')
    n=F.read_review(directory,'ThreadROM_E3_nested_selection',F.NESTED,Q.SCHEMAS[0],M.H)
    t=F.read_review(directory,'ThreadROM_E3_trajectory_review',F.TRAJECTORY,Q.SCHEMAS[1],M.H)
    quality=Q.QualityProfile(pop,n,t)
    output=[]
    for cat,support in quality.strata():
        rows,groups=quality.counts(cat,support)
        stats=[]
        for k in Q.N.KEYS:
            if k.statistic=='p95' and k.quantity in ('von_mises_stress_mpa','displacement_magnitude_mm','EZZ_reported_total_strain'):
                rec=quality.lookup(k,cat,support)
                stats.append({'region':k.region,'quantity':k.quantity,**asdict(rec)})
        output.append({'category':dict(zip(Q.L.CATS,cat)),'support':support,'rows':rows,'geometry_groups':groups,'selected_p95':stats})
        print('STRATUM:',cat[0],cat[3],support,'| rows:',rows,'| groups:',groups,flush=True)
    need(sum(x['rows'] for x in output)==n['local_covered'],'Quality row accounting drift')
    need(V.pin_sources(root)==pins,'Authority/source drift during audit')
    # No private file writes. Full per-key metrics available through lookup().
    print('RECEIPT_JSON: '+json.dumps({'status':'MATCHED_HISTORICAL_RESPONSE_QUALITY_AUDITED_RESEARCH_ONLY','model_sha256':model.sha256,'catalog_sha256':pop.catalog_sha256,'evaluation_pins':model.evaluation_pins,'rows':len(pop.cases),'covered_rows':n['local_covered'],'strict_heldout_coverage':n['strict_covered'],'strata_count':len(output),'strata':output,'strata_with_at_least_three_groups':sum(x['geometry_groups']>=3 for x in output),'three_group_count_is_descriptive_only':True,'prediction_intervals':False,'independent_evaluation':False,'production_use_authorized':False,'formal_training_authorized':False,'promotion_authorized':False,'solver_launch':False,'raw_frd_read':False},sort_keys=True,allow_nan=False))
    print('READ ONLY / NO REFIT / NO SOLVER / NO RAW FRD / NO PROMOTION')
if __name__=='__main__':main()
