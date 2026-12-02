import copy
import importlib.util
from pathlib import Path
import pytest
from threadrom import engineering_learning as L

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('growth_review', ROOT/'scripts/threadrom_research_growth_review.py')
R=importlib.util.module_from_spec(spec); spec.loader.exec_module(R)


def records():
    return L._fixture_rows(range(16))


def test_real_math_replay_and_accounting():
    rows=records(); r=R.growth_review(L,rows)
    assert r==R.growth_review(L,rows[::-1])
    assert r['rows']==32 and r['geometry_groups']==16 and len(r['folds'])==16
    assert sum(f['evaluation_rows'] for f in r['folds'])==32
    assert r['comparison']['baseline']['rows']==r['comparison']['candidate']['rows']==32
    assert all(len(f['base_groups'])==8 and len(f['grown_groups'])==15 for f in r['folds'])
    assert all(set(f['base_groups'])<set(f['grown_groups']) and f['evaluation_group'] not in f['grown_groups'] for f in r['folds'])
    assert r['new_observations_admitted']==0 and not r['promotion_authorized'] and not r['formal_training_authorized']


def test_outer_label_does_not_change_fits():
    rows=records();r=R.growth_review(L,rows)
    g=r['folds'][0]['evaluation_group']
    altered=copy.deepcopy(rows)
    for row in altered:
        if L.features(row['inputs'])[3]==g: row['target_mm']*=2
    s=R.growth_review(L,altered)
    assert r['folds'][0]==s['folds'][0]
    assert r['population_sha256']!=s['population_sha256']


def test_reject_short_or_duplicate_population():
    with pytest.raises(RuntimeError,match='Insufficient geometry'):R.growth_review(L,L._fixture_rows(range(8)))
    rows=records()
    with pytest.raises(RuntimeError,match='DUPLICATE_ROW'):R.growth_review(L,rows+[rows[0]])


def test_source_pins():
    for rel,h in R.SOURCE.items(): R.pin(ROOT,rel,h)
    with pytest.raises(RuntimeError,match='Source SHA mismatch'):R.pin(ROOT,next(iter(R.SOURCE)),'0'*64)


def test_timing_contract():
    class O:
        def predict_query(self,n,x,model,anchors,evaluate,local):
            assert local is False
            return {'status':'RESEARCH_PREDICTION_NOT_DEPLOYABLE','member_shortening_mm':.003,'support':'OBSERVED_INPUT'}
    t=R.timing(O(),None,None,None,None,None)
    assert t['warm_queries']==30 and t['warm_median_ms']>=0
    class Bad:
        def predict_query(self,*args): return {'status':'ABSTAIN'}
    with pytest.raises(RuntimeError,match='Observed query failed'):R.timing(Bad(),None,None,None,None,None)
