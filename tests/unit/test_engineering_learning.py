import copy
import hashlib
import importlib.util
from pathlib import Path

import pytest
from threadrom import engineering_learning as L
from threadrom.rom_v1.independent_release_ingress_v1 import (
    train_from_real_release, ReleaseNotAuthorized,
)

ROOT=Path(__file__).resolve().parents[2]


def legacy(name, expected):
    p=ROOT/'scripts'/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
    spec=importlib.util.spec_from_file_location('legacy_fixture_'+name[:-3],p)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def populations():
    return (L._fixture_rows(range(0,16,2)),L._fixture_rows(range(0,24,2)),L._fixture_rows((3,7,11,15)))


def test_frozen_m5l_parity():
    m=legacy('threadrom_phase4_m5l_exploratory_rom_v1.py','c5c7cc07f486151d4caebe4ea57175f701b33fb88c9908a0dac55378b012876b')
    rows=L._rows(populations()[0]); assert all(L.features(r['inputs'])==m.features(r['inputs']) for r in rows)
    assert L.fit(rows,1.0)==m.fit(rows)
    for r in rows: assert L.predict(L.fit(rows,1.0),r)==m.predict(m.fit(rows),r)


def test_frozen_m5n_support_parity():
    m=legacy('threadrom_phase4_m5n_local_support_research_v1.py','48270bf70a6e3359e553ec05a6074c5f198cc1429dc4d1a73d843453c4293009')
    a,_,b=populations(); anchors=[r['inputs'] for r in a]
    queries=[r['inputs'] for r in a+b]
    queries += [dict(queries[0],thread_designation='unseen'),dict(queries[0],target_preload_n=1e6),dict(queries[0],thread_friction_coefficient=.5)]
    for q in queries:
        assert L.local_geometry_support(q,anchors,1.2)==m.local_geometry_support(q,anchors,1.2)


def test_growth_and_replay():
    r=L.run_synthetic_growth_demo(); assert r==L.run_synthetic_growth_demo()
    assert r['parent']['content']['row_count']==16 and r['candidate']['content']['row_count']==24
    assert r['added_rows']==8 and r['added_groups']==4
    assert r['candidate']['content']['parent_model_sha256']==r['parent']['model_sha256']
    for m in (r['parent'],r['candidate']): assert m['model_sha256']==L.sha(L.canonical(m['content']))
    assert r['comparison']['common_rows']==8 and r['comparison']['common_groups']==4
    assert r['comparison']['disposition']=='SYNTHETIC_IMPROVEMENT_OBSERVED'
    assert not r['active_pointer_changed'] and not r['promotion_authorized']


def test_order_invariance():
    a,b,c=populations(); assert L._growth(a,b,c)==L._growth(a[::-1],b[::-1],c[::-1])


def test_evaluation_labels_cannot_change_fit_or_selection():
    a,b,c=populations(); r=L._growth(a,b,c)
    for row in c: row['target_mm']*=2
    s=L._growth(a,b,c)
    assert r['parent']==s['parent'] and r['candidate']==s['candidate'] and r['selection']==s['selection']
    assert r['evaluation_sha256']!=s['evaluation_sha256']


def test_leakage_and_population_mutation():
    a,b,c=populations()
    with pytest.raises(RuntimeError,match='ROW_LEAKAGE'): L._growth(a,b,c+[b[0]])
    with pytest.raises(RuntimeError,match='GEOMETRY_LEAKAGE'): L._growth(a,b,c+[dict(b[0],id='new-id')])
    with pytest.raises(RuntimeError,match='NOT_APPEND_ONLY'): L._growth(a,b[1:],c)
    b=copy.deepcopy(b); b[0]['target_mm']*=2
    with pytest.raises(RuntimeError,match='NOT_APPEND_ONLY'): L._growth(a,b,c)


def test_bad_records():
    a,_,_=populations()
    with pytest.raises(RuntimeError,match='DUPLICATE_ROW'): L._rows(a+[a[0]])
    with pytest.raises(RuntimeError,match='INVALID_TARGET'): L._rows([dict(a[0],target_mm=float('nan'))])
    with pytest.raises(RuntimeError,match='OUTSIDE_EXPLORATORY_PHYSICS_SCOPE'): L._rows([dict(a[0],inputs=dict(a[0]['inputs'],external_axial_load_n=1))])
    with pytest.raises(RuntimeError,match='INVALID_ALPHA'): L.fit(L._rows(a),0)


def test_paired_coverage_regression_and_truth_checks():
    a,b,c=map(L._rows,populations()); rr=L._score(a,c,L.fit(a,1.0))
    s=copy.deepcopy(rr); s[0]['pred']['physics_ridge']=None; s[0]['reason']='test_abstention'
    assert 'BASELINE_COVERAGE_LOST' in L._compare(rr,s)['reasons']
    s=copy.deepcopy(rr)
    for r in s: r['pred']['physics_ridge']=10*r['y']
    assert 'REGRESSION_mae_mm' in L._compare(rr,s)['reasons']
    assert 'NO_MEASURABLE_IMPROVEMENT' in L._compare(rr,rr)['reasons']
    s=copy.deepcopy(rr); s[0]['y']*=2
    with pytest.raises(RuntimeError,match='EVALUATION_TRUTH_DRIFT'): L._compare(rr,s)
    with pytest.raises(RuntimeError,match='EVALUATION_IDENTITY_DRIFT'): L._compare(rr,rr[:-1])


def test_selection_support_and_fold_preprocessing():
    a,b,_=map(L._rows,populations())
    g=b[0]['g']; t=[r for r in b if r['g']!=g]; m=L.fit(t,.1)
    assert m['centers']==[L.mean([r['z'][i] for r in t]) for i in range(7)]
    with pytest.raises(RuntimeError,match='INSUFFICIENT_SELECTION_GROUPS'): L._select_alpha(a[:2])
    assert L._select_alpha(b)[0] in L.RIDGES


def test_real_release_remains_blocked():
    result=L.run_synthetic_growth_demo()
    with pytest.raises(ReleaseNotAuthorized): train_from_real_release(result)
    with pytest.raises(ReleaseNotAuthorized): train_from_real_release(result,approved=True)
    assert not result['real_fem_training_authorized']
