"""Live pinned historical response population verification, no model fit."""
import argparse, hashlib, importlib.util, json, sys, time
from pathlib import Path
from collections import Counter
from threadrom import engineering_response_population as P
from threadrom import engineering_response_history_v1_1 as H
from threadrom import engineering_learning as L

CATALOG='9e1e71834847f9a6b7434b8a0c57bf0f2c53ad6de20f57f5e8a00ab5d1873189'
HEAD='937b9cef93ee3b4c17e4a777187f037ed1c09d6b'
EXTRACTOR='fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff'
INVENTORY='6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686'
CORE='cf6fa7ee1867e4c8d79f277db99cc191be91748466c29485e49b8487bc61241d'
M5N='48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009'
LEARNING='9fb506056c76639673df23b75f83be9a42dc60ee8a3ac0aa0cb729e0c5289f97'

def check(p,digest):
    H.require(hashlib.sha256(p.read_bytes()).hexdigest()==digest,'Source pin mismatch: '+str(p))

def main(root,directory,approved):
    H.require(approved,'Explicit historical research review authorization required')
    root=root.resolve(strict=True);directory=directory.resolve(strict=True)
    H.require(not directory.is_relative_to(root) and not root.is_relative_to(directory),'Private directory must be separate')
    for mod,rel,pin in ((L,'src/threadrom/engineering_learning.py',LEARNING),(H,'src/threadrom/engineering_response_history_v1_1.py',CORE)):
        p=root/rel;H.require(Path(mod.__file__).resolve()==p.resolve(),'Module origin drift');check(p,pin)
    p=root/'scripts/threadrom_phase4_m5n_local_support_research_v1.py';check(p,M5N)
    spec=importlib.util.spec_from_file_location('e3_population_m5n',p);n=importlib.util.module_from_spec(spec);sys.modules[spec.name]=n;spec.loader.exec_module(n)
    _,_,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified};rows=[r for r in obs['rows'] if r['case_hash'] in ids]
    H.require(len(rows)==len(ids)==20,'Historical cohort drift')
    start=time.perf_counter_ns()
    pop=P.load_population(directory,CATALOG,checkpoint=HEAD,extractor_sha256=EXTRACTOR,inventory_sha256=INVENTORY,core_sha256=CORE,cleared_rows=rows,verified_features=verified)
    elapsed=(time.perf_counter_ns()-start)/1e6
    H.require(len(pop.cases)==20 and len(pop.groups)==16,'Population grouping drift')
    folds=[]
    for g,tr,ev in pop.folds():
        H.require(not ({r.group for r in tr}&{r.group for r in ev}) and all(r.group==g for r in ev),'Geometry leakage');folds.append(len(ev))
    H.require(sum(folds)==20,'Fold accounting drift')
    keys=pop.cases[0].history.keys;matrix=pop.final_matrix(keys)
    H.require(len(matrix)==20 and all(len(row)==192 for row in matrix),'Matrix shape drift')
    print('RECEIPT_JSON: '+json.dumps({'status':'PINNED_MULTI_RESPONSE_POPULATION_VERIFIED_RESEARCH_ONLY','catalog_sha256':CATALOG,'historical_cases':20,'geometry_groups':16,'group_size_histogram':dict(Counter(folds)),'fold_count':len(folds),'evaluation_rows_total':sum(folds),'final_matrix_shape':[20,192],'history_scalar_values':76800,'compact_population_load_ms':elapsed,'new_owner_case_used':False,'raw_artifacts_reverified':False,'training_authorized':False,'formal_numerical_qualification':False,'production_use_authorized':False,'solver_launch':False},sort_keys=True))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--report-directory',type=Path,required=True);ap.add_argument('--owner-authorizes-cleared-historical-review',action='store_true');a=ap.parse_args();main(a.root,a.report_directory,a.owner_authorizes_cleared_historical_review)
