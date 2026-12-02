"""Bounded real-FEM growth replay on the existing cleared M5L population.
No new evidence admission, formal training, promotion, new solver or holdout access.
Outer group folds are reused historical evidence, not independent validation.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import time

SOURCE = {
    'src/threadrom/engineering_learning.py': '9fb506056c76639673df23b75f83be9a42dc60ee8a3ac0aa0cb729e0c5289f97',
    'scripts/threadrom_phase4_m5n_local_support_research_v1.py': '48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009',
    'scripts/threadrom_phase4_m5o_research_query_interface_v1.py': 'e37b3e57b00e0c8608c36ee5ca50b9beff3c5382a7feabd7fcec2f1f8dc8fa79',
}
BASE_GROUPS = 8
ALPHA = 1.0


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def pin(root, rel, expected):
    p = root / rel
    require(p.resolve(strict=True).is_relative_to(root) and p.is_file(), 'Unsafe source: '+rel)
    raw = p.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, 'Source SHA mismatch: '+rel)
    return p


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def growth_review(L, records):
    rows = L._rows(records)
    groups = sorted({r['g'] for r in rows})
    require(len(groups) >= BASE_GROUPS + 2, 'Insufficient geometry groups')
    old_scores, new_scores, folds = [], [], []
    strict_old, strict_new = 0, 0
    for g in groups:
        evaluation = [r for r in rows if r['g'] == g]
        grown = [r for r in rows if r['g'] != g]
        # Fixed, label-free ordering, defined before the live replay.
        training_groups = sorted({r['g'] for r in grown})
        base_groups = set(training_groups[:BASE_GROUPS])
        base = [r for r in grown if r['g'] in base_groups]
        L._disjoint(base, evaluation)
        L._disjoint(grown, evaluation)
        require({r['id'] for r in base} < {r['id'] for r in grown}, 'Not append-only growth')
        m0, m1 = L.fit(base, ALPHA), L.fit(grown, ALPHA)
        old_scores.extend(L._score(base, evaluation, m0))
        new_scores.extend(L._score(grown, evaluation, m1))
        for population, m, side in ((base, m0, 0), (grown, m1, 1)):
            anchors = [r['inputs'] for r in population]
            supported = sum(L.support(r['inputs'], anchors) in ('OBSERVED_INPUT','PAIRWISE_INTERPOLATION') and
                            (L.predict(m,r)['physics_ridge'] or 0) > 0 for r in evaluation)
            if side == 0: strict_old += supported
            else: strict_new += supported
        folds.append({'evaluation_group':g,'base_groups':sorted(base_groups),
                      'grown_groups':training_groups,'base_rows':len(base),'grown_rows':len(grown),
                      'evaluation_rows':len(evaluation),
                      'base_fit_sha256':L.sha(L.canonical(m0)), 'grown_fit_sha256':L.sha(L.canonical(m1))})
    require(len(old_scores)==len(new_scores)==len(rows),'Fold accounting mismatch')
    c=L._compare(old_scores,new_scores)
    c.pop('disposition')  # Synthetic helper's status is not real research authority.
    c['disposition'] = ('EXPLORATORY_GROWTH_IMPROVEMENT_ON_REUSED_POPULATION' if not c['reasons'] else
                        'RETAIN_BASELINE_OR_INSUFFICIENT_EVIDENCE')
    return {'schema':'threadrom.engineering.real_research_growth_review.v1',
            'status':'REAL_FEM_RESEARCH_GROWTH_REPLAY_NOT_PROMOTED',
            'population_sha256':L._population_sha(rows),'rows':len(rows),'geometry_groups':len(groups),
            'policy':{'evaluation':'outer_leave_one_geometry_group_out',
                      'base_groups_per_fold':BASE_GROUPS,'grown_groups_per_fold':len(groups)-1,
                      'base_group_order':'lexicographic geometry SHA256, excludes outer group',
                      'ridge_alpha_both':ALPHA,'local_ratio':L.PRIMARY,'friction_tolerance':L.FRICTION_TOL,
                      'evaluation_reused_historical_population':True,'independent':False},
            'folds':folds,'strict_covered':{'baseline':strict_old,'grown':strict_new},
            'comparison':c,'new_observations_admitted':0,'formal_training_authorized':False,
            'production_use_authorized':False,'promotion_authorized':False,'active_pointer_changed':False}


def timing(o,n,model,anchors,evaluate,example):
    # Timings include input applicability and strict research support, not
    # full canonical gateway, initial file load, Python startup or rendering.
    samples=[]
    initial=None
    for _ in range(31):
        start=time.perf_counter_ns()
        p=o.predict_query(n,example,model,anchors,evaluate,False)
        samples.append((time.perf_counter_ns()-start)/1e6)
        require(p['status']=='RESEARCH_PREDICTION_NOT_DEPLOYABLE','Observed query failed')
        if initial is None: initial=p
        require(p==initial,'Non-deterministic query')
    return {'scope':'loaded frozen M5O compact-input strict research query; observed anchor; excludes startup, loading, full canonical gateway and rendering',
            'first_ms':samples[0],'warm_median_ms':statistics.median(samples[1:]),
            'warm_max_ms':max(samples[1:]),'warm_queries':30,'member_shortening_mm':initial['member_shortening_mm'],
            'support':initial['support']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--owner-authorizes-existing-population-research-fit',required=True,action='store_true')
    args=parser.parse_args()
    root=args.root.resolve(strict=True)
    L=module(pin(root,'src/threadrom/engineering_learning.py',SOURCE['src/threadrom/engineering_learning.py']),'growth_math')
    o=module(pin(root,'scripts/threadrom_phase4_m5o_research_query_interface_v1.py',SOURCE['scripts/threadrom_phase4_m5o_research_query_interface_v1.py']),'growth_m5o')
    n=o.module()
    require(Path(n.__file__).resolve()==pin(root,'scripts/threadrom_phase4_m5n_local_support_research_v1.py',SOURCE['scripts/threadrom_phase4_m5n_local_support_research_v1.py']).resolve(),'M5N origin mismatch')
    start=time.perf_counter_ns()
    model,anchors,evaluate,example=o.authorize_and_load(root,n,True)
    load_ms=(time.perf_counter_ns()-start)/1e6
    _,_,obs,verified=n.verified_population(root,True)
    ids={r['id'] for r in verified}
    selected=[r for r in obs['rows'] if r['case_hash'] in ids]
    records=[{'id':r['case_hash'],'inputs':n.compact(r['engineering_inputs']),'target_mm':r['target']['value']} for r in selected]
    rows=L._rows(records)
    require(len(rows)==20 and len({r['g'] for r in rows})==16,'Frozen population count drift')
    require([{k:v for k,v in r.items() if k!='inputs'} for r in rows]==verified,'M5L row parity mismatch')
    require([r['inputs'] for r in rows]==anchors,'Frozen anchor parity mismatch')
    require(n.equivalent(L.fit(rows,ALPHA),model),'Frozen model replay mismatch')
    report=growth_review(L,records)
    require(report==growth_review(L,list(reversed(records))),'Growth replay mismatch')
    speed=timing(o,n,model,anchors,evaluate,example)
    speed['verified_model_load_ms']=load_ms
    for rel,h in SOURCE.items():pin(root,rel,h)
    for rel,h in {**n.PINS,n.FIT_PATH:n.FIT_HASH,n.GATE_OUT:n.M5M_HASH,n.N_OUT:o.N_SHA}.items():n.pinned(root,rel,h)
    # Emit aggregate results only, no raw row labels, no file writes.
    report_sha=L.sha(L.canonical(report))
    out={k:v for k,v in report.items() if k!='folds'}
    out.update({'review_sha256':report_sha,'fold_count':len(report['folds']),
                'replay_equal':True,'timing':speed,'new_owner_case_used':False,
                'solver_launch_authorized':False,'dataset_admission_authorized':False})
    print('RECEIPT_JSON: '+json.dumps(out,sort_keys=True,allow_nan=False))
    print('NO NEW DATA / NO FORMAL TRAINING / NO PROMOTION / NO SOLVER / NO FILE WRITES')

if __name__=='__main__':
    main()
