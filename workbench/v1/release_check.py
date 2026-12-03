"""Read-only W7.1 offline application check; not scientific qualification."""
import argparse
import hashlib
import json
import math
import os
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import workbench as W

VERSION = 'W7.1'

def check_package():
    m = json.loads((HERE / 'release_manifest.json').read_bytes())
    W.require(m['version'] == VERSION, 'Release manifest version mismatch')
    for rel, expected in m['files'].items():
        p = W.safe(HERE / rel)
        W.require(p.resolve(strict=True).parent == HERE and W.digest(p) == expected,
                  'Package file fingerprint mismatch: ' + rel)
    W.require(set(m['files']) == {'README.txt','START_HERE.txt','Launch-Workbench.ps1','release_check.py','index.html','workbench.py','rom_bridge.py','spatial.py','export_spatial.py'}, 'Release manifest inventory mismatch')
    return len(m['files'])

def assess_population(P, provider, *, expected_count=20, repetitions=3):
    cases = provider.cases()
    W.require(len(cases) == expected_count and len({h for h,_ in cases}) == expected_count, 'Population count/identity mismatch')
    expected_keys = {tuple(asdict(k)[f] for f in ('region','quantity','statistic')) for k in P.KEYS}
    W.require(len(expected_keys) == 192, 'Response key count mismatch')
    sizes, materials = W.sizing_catalog(), W.material_options()
    parsed = []
    def key(r): return tuple(r['key'][f] for f in ('region','quantity','statistic'))
    for h, payload in cases:
        c = P.parse_case(payload)
        W.geometry_check(c, sizes, materials)
        W.require(P.case_sha256(c) == h, 'Case hash mismatch')
        a = provider.query(c, trajectory=True, owner_authorizes_exact_evidence=True)
        W.require(a['case_hash'] == h and a['snapshot_sha256'] == provider.manifest_sha256 and a['catalog_sha256'] == provider.catalog_sha256, 'Assessment provenance mismatch')
        W.require(all(a[k] is False for k in ('production_use_authorized','formal_numerical_qualification','solver_launch_authorized','design_adequacy_established')), 'Assessment authority mismatch')
        ex = a['exact_fem']
        W.require(ex['status'] == 'EXACT_FEM_NODAL_HISTORY_RESEARCH_ONLY' and ex['source_pin']['case_hash'] == h and ex['raw_artifacts_reverified'] is False, 'Exact evidence scope mismatch')
        W.require(len(ex['checkpoints']) == 20 and len(ex['responses']) == 192 and {key(r) for r in ex['responses']} == expected_keys, 'History shape mismatch')
        grid = [float(cp[2]) for cp in ex['checkpoints']]
        W.require(all(math.isfinite(x) and x > 0 for x in grid) and all(a < b for a,b in zip(grid,grid[1:])) and abs(grid[-1]-1) <= 5e-6, 'Checkpoint grid mismatch')
        W.require(all(r['unit'] == P.H.UNITS[r['key']['quantity']] and len(r['value']) == 20 and all(type(v) in (int,float) and math.isfinite(v) for v in r['value']) for r in ex['responses']), 'History unit/value mismatch')
        W.require(a['research_rom']['prediction'] is None, 'Offline prediction disclosed')
        parsed.append((c,a))
    # No exact evidence without authorization; no match for a novel canonical case.
    c, _ = parsed[0]
    no = provider.query(c,trajectory=True,owner_authorizes_exact_evidence=False)
    W.require(no['exact_fem']['status']=='EXACT_EVIDENCE_NOT_REQUESTED' and not no['exact_fem']['responses'], 'Exact evidence authorization regression')
    novel = replace(c, loading=replace(c.loading,target_preload_n=c.loading.target_preload_n*1.000123))
    W.require(P.case_sha256(novel) not in dict(cases), 'Novel-case probe unexpectedly matches')
    no = provider.query(novel,trajectory=True,owner_authorizes_exact_evidence=True)
    W.require(no['exact_fem']['status']=='NO_EXACT_CLEARED_SNAPSHOT_MATCH' and not no['exact_fem']['responses'] and no['research_rom']['prediction'] is None,'Novel-case abstention regression')
    timings=[]
    for _ in range(repetitions):
        for c, expected in parsed:
            start=time.perf_counter_ns()
            actual=provider.query(c,trajectory=True,owner_authorizes_exact_evidence=True)
            timings.append((time.perf_counter_ns()-start)/1e6)
            W.require(actual==expected, 'Non-reproducible offline assessment')
    timings.sort()
    return {'cases':len(cases),'response_series_per_case':192,'checkpoints_per_case':20,'finite_response_values':len(cases)*192*20,'warm_queries':len(timings),'warm_provider_p50_ms':round(timings[math.ceil(.50*len(timings))-1],3),'warm_provider_p95_ms':round(timings[math.ceil(.95*len(timings))-1],3),'warm_provider_max_ms':round(timings[-1],3),'deterministic_replay':True,'unauthorized_exact_evidence_withheld':True,'novel_case_exact_evidence_withheld':True,'live_rom_benchmarked':False,'raw_fem_reverified':False,'scientific_qualification':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot',type=Path,default=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TRM_Eng'/('E3_'+W.PIN))
    p.add_argument('--owner-authorizes-exact-evidence',action='store_true')
    a=p.parse_args()
    W.require(a.owner_authorizes_exact_evidence,'Explicit owner authorization required')
    n=check_package();print(f'PASS: {n} release file digests',flush=True)
    P,s=W.load(a.snapshot)
    print('PASS: pinned snapshot loaded; read-only offline check',flush=True)
    r=assess_population(P,s)
    print('RELEASE_CHECK_JSON:',json.dumps({'status':'W7_1_OFFLINE_CHECK_PASS','package_files':n,'snapshot_sha256':W.PIN,**r},sort_keys=True,allow_nan=False),flush=True)
    print('NO SOLVER / NO TRAINING / NO LIVE ROM / NO SOURCE MODIFICATION',flush=True)
if __name__=='__main__':main()
